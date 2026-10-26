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
	"syscall"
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
	dirty   bool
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
	if err := syscall.Flock(int(lf.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); err != nil {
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
	due := time.Since(s.last) >= flushInterval
	s.mu.Unlock()
	if due {
		_ = s.Flush()
	}
}

// Flush 原子写整个检查点（tmp + rename）。
func (s *Store) Flush() error {
	if !s.Enabled() {
		return nil
	}
	s.mu.Lock()
	if s.removed || !s.dirty {
		s.mu.Unlock()
		return nil
	}
	raw, err := json.Marshal(s.data)
	s.dirty = false
	s.last = time.Now()
	s.mu.Unlock()
	if err != nil {
		return err
	}
	tmp := s.path + ".tmp"
	if err := os.WriteFile(tmp, raw, 0o644); err != nil {
		return err
	}
	return os.Rename(tmp, s.path)
}

// Close 落盘并释放锁。可在 Remove 之后安全调用（不会重建文件）。
func (s *Store) Close() {
	if !s.Enabled() {
		return
	}
	_ = s.Flush()
	if s.lock != nil {
		_ = syscall.Flock(int(s.lock.Fd()), syscall.LOCK_UN)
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
		_ = syscall.Flock(int(s.lock.Fd()), syscall.LOCK_UN)
		_ = s.lock.Close()
		s.lock = nil
	}
	_ = os.Remove(s.path + ".lock")
	_ = os.Remove(s.path + ".tmp")
}
