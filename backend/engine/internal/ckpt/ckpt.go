// Package ckpt 提供引擎的 chunk 级断点文件：flock 防并发、原子写、节流 flush。
//
// 文件结构：{version, subcommand, params_hash, units: {unitKey: <内核自定义状态>}}。
// 每个内核把「已完成 chunk + 部分计数/求和」序列化成自己的状态结构，按 unitKey 存取。
package ckpt

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"sync"
	"time"
)

const Version = 1

// flushInterval：两次落盘的最小间隔。硬杀最多丢 ~500ms 的 chunk 进度。
const flushInterval = 500 * time.Millisecond

type fileData struct {
	Version    int                        `json:"version"`
	Subcommand string                     `json:"subcommand"`
	ParamsHash string                     `json:"params_hash"`
	Units      map[string]json.RawMessage `json:"units"`
}

// Store 是一个作业的检查点。路径为空时为 no-op（直接跑 CLI 无断点）。
type Store struct {
	path    string
	lock    *os.File
	data    fileData
	mu      sync.Mutex
	flushMu sync.Mutex // 串行化磁盘原子写盘，避免旧快照晚于新快照覆盖目标文件
	dirty   bool
	ver     uint64 // 每次 Save 递增；Flush 仅在落盘成功且无并发新写入时清除 dirty
	last    time.Time
	removed bool

	// Corrupt 表示文件存在但无法解析：调用方应提示并从头开始。
	Corrupt bool
}

// Open 打开（或创建）检查点并取得独占锁。paramsHash 不匹配时返回错误。
func Open(path, subcommand, paramsHash string) (*Store, error) {
	if path == "" {
		return &Store{}, nil
	}
	st := &Store{path: path, data: fileData{
		Version: Version, Subcommand: subcommand, ParamsHash: paramsHash,
		Units: map[string]json.RawMessage{},
	}}
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return nil, err
	}
	lf, err := os.OpenFile(path+".lock", os.O_CREATE|os.O_RDWR, 0o644)
	if err != nil {
		return nil, err
	}
	if err := lockExclusive(lf); err != nil {
		_ = lf.Close()
		return nil, fmt.Errorf("检查点被占用（可能有旧进程仍在运行）：%w", err)
	}
	st.lock = lf

	if raw, err := os.ReadFile(path); err == nil {
		var d fileData
		if err := json.Unmarshal(raw, &d); err != nil {
			st.Corrupt = true
		} else if d.Version != Version || d.Subcommand != subcommand {
			st.Close()
			return nil, fmt.Errorf("检查点与当前作业不匹配（%s/%s）", d.Subcommand, subcommand)
		} else if d.ParamsHash != paramsHash {
			st.Close()
			return nil, fmt.Errorf("检查点参数哈希不匹配")
		} else {
			st.data = d
			if st.data.Units == nil {
				st.data.Units = map[string]json.RawMessage{}
			}
		}
	}
	st.last = time.Now()
	return st, nil
}

// Enabled 为 false 时所有操作都是 no-op。
func (s *Store) Enabled() bool { return s != nil && s.path != "" }

// Load 把 unitKey 的状态反序列化到 v；不存在或损坏返回 false。
func (s *Store) Load(key string, v any) bool {
	if !s.Enabled() {
		return false
	}
	s.mu.Lock()
	raw, ok := s.data.Units[key]
	s.mu.Unlock()
	return ok && json.Unmarshal(raw, v) == nil
}

// Save 写入 unitKey 的状态；按 flushInterval 节流落盘，Close/Remove 时强制 flush。
func (s *Store) Save(key string, v any) {
	if !s.Enabled() {
		return
	}
	raw, err := json.Marshal(v)
	if err != nil {
		return
	}
	s.mu.Lock()
	if s.removed {
		s.mu.Unlock()
		return
	}
	s.data.Units[key] = raw
	s.dirty = true
	s.ver++
	due := time.Since(s.last) >= flushInterval
	s.mu.Unlock()
	if due {
		_ = s.Flush()
	}
}

// writeFileAtomic 执行 POSIX 崩溃安全原子写盘：CreateTemp → Write → f.Sync → Close → Rename → dir.Sync。
func writeFileAtomic(target string, data []byte) error {
	dir := filepath.Dir(target)
	f, err := os.CreateTemp(dir, ".ckpt-*.tmp")
	if err != nil {
		return err
	}
	tmpPath := f.Name()
	defer func() {
		if tmpPath != "" {
			_ = os.Remove(tmpPath)
		}
	}()
	if _, err := f.Write(data); err != nil {
		_ = f.Close()
		return err
	}
	if err := f.Sync(); err != nil {
		_ = f.Close()
		return err
	}
	if err := f.Close(); err != nil {
		return err
	}
	if err := os.Rename(tmpPath, target); err != nil {
		return err
	}
	tmpPath = ""
	d, err := os.Open(dir)
	if err != nil {
		return err
	}
	defer d.Close()
	return d.Sync()
}

// Flush 原子写整个检查点（仅在落盘成功且期间无新写入时清除 dirty）。
func (s *Store) Flush() error {
	if !s.Enabled() {
		return nil
	}
	s.flushMu.Lock()
	defer s.flushMu.Unlock()

	s.mu.Lock()
	if s.removed || !s.dirty {
		s.mu.Unlock()
		return nil
	}
	flushedVer := s.ver
	raw, err := json.Marshal(s.data)
	s.mu.Unlock()
	if err != nil {
		return err
	}
	if err := writeFileAtomic(s.path, raw); err != nil {
		return err
	}
	s.mu.Lock()
	s.last = time.Now()
	if s.ver == flushedVer {
		s.dirty = false
	}
	s.mu.Unlock()
	return nil
}

// Close 落盘并释放锁。可在 Remove 之后安全调用（不会重建文件）。
func (s *Store) Close() {
	if !s.Enabled() {
		return
	}
	_ = s.Flush()
	if s.lock != nil {
		_ = unlock(s.lock)
		_ = s.lock.Close()
		s.lock = nil
	}
}

// Remove 删除检查点与锁文件（作业成功后调用）。
func (s *Store) Remove() {
	if !s.Enabled() {
		return
	}
	s.mu.Lock()
	s.removed = true
	s.mu.Unlock()
	_ = os.Remove(s.path)
	if s.lock != nil {
		_ = unlock(s.lock)
		_ = s.lock.Close()
		s.lock = nil
	}
	_ = os.Remove(s.path + ".lock")
	_ = os.Remove(s.path + ".tmp")
}
