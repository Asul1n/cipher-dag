package ckpt

import (
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"
)

type state struct {
	Done [16]bool   `json:"done"`
	Eq   [16]uint64 `json:"eq"`
}

func TestSaveLoadRoundTrip(t *testing.T) {
	path := filepath.Join(t.TempDir(), "job.ckpt.json")
	s, err := Open(path, "correlate", "hash-1")
	if err != nil {
		t.Fatal(err)
	}
	if s.Corrupt {
		t.Fatal("fresh store should not be corrupt")
	}
	var st state
	st.Done[0], st.Eq[0] = true, 42
	s.Save("scan", &st)
	s.Close() // flush + 释放锁

	s2, err := Open(path, "correlate", "hash-1")
	if err != nil {
		t.Fatal(err)
	}
	var got state
	if !s2.Load("scan", &got) {
		t.Fatal("expected saved unit")
	}
	if !got.Done[0] || got.Eq[0] != 42 {
		t.Fatalf("got %+v", got)
	}
	s2.Close()
}

func TestHashMismatchRejected(t *testing.T) {
	path := filepath.Join(t.TempDir(), "job.ckpt.json")
	s, _ := Open(path, "correlate", "hash-1")
	s.Save("scan", &state{})
	s.Close()
	if _, err := Open(path, "correlate", "hash-2"); err == nil {
		t.Fatal("hash mismatch should fail")
	}
	if _, err := Open(path, "three-cut", "hash-1"); err == nil {
		t.Fatal("subcommand mismatch should fail")
	}
}

func TestLockPreventsSecondWriter(t *testing.T) {
	path := filepath.Join(t.TempDir(), "job.ckpt.json")
	s, _ := Open(path, "correlate", "h")
	if _, err := Open(path, "correlate", "h"); err == nil {
		t.Fatal("second open should be locked")
	}
	s.Close()
}

func TestCorruptFileStartsFresh(t *testing.T) {
	path := filepath.Join(t.TempDir(), "job.ckpt.json")
	if err := os.WriteFile(path, []byte("{not json"), 0o644); err != nil {
		t.Fatal(err)
	}
	s, err := Open(path, "correlate", "h")
	if err != nil {
		t.Fatal(err)
	}
	if !s.Corrupt {
		t.Fatal("corrupt flag expected")
	}
	s.Close()
}

func TestRemoveDeletesCheckpoint(t *testing.T) {
	path := filepath.Join(t.TempDir(), "job.ckpt.json")
	s, _ := Open(path, "correlate", "h")
	s.Save("scan", &state{})
	s.Remove()
	if _, err := os.Stat(path); !os.IsNotExist(err) {
		t.Fatal("checkpoint should be gone")
	}
	s.Close()
	if _, err := os.Stat(path); !os.IsNotExist(err) {
		t.Fatal("Close must not recreate")
	}
}

func TestFlushLeavesNoTempFilesAndPreservesDirtyOnError(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "job.ckpt.json")
	s, err := Open(path, "correlate", "h")
	if err != nil {
		t.Fatal(err)
	}
	var st state
	st.Done[0], st.Eq[0] = true, 99
	s.Save("scan", &st)
	if err := s.Flush(); err != nil {
		t.Fatal(err)
	}
	// 确认目录中没有残留 .tmp 文件
	entries, err := os.ReadDir(dir)
	if err != nil {
		t.Fatal(err)
	}
	for _, e := range entries {
		if strings.HasSuffix(e.Name(), ".tmp") {
			t.Fatalf("unexpected temp file left behind: %s", e.Name())
		}
	}
	// 模拟目标路径变成目录导致 Rename 失败：dirty 必须保持 true 以便重试
	s.Save("scan", &state{Done: [16]bool{true, true}})
	origPath := s.path
	s.path = dir // Rename 到已存在非空目录会失败
	if err := s.Flush(); err == nil {
		t.Fatal("expected flush error when target is a directory")
	}
	s.mu.Lock()
	stillDirty := s.dirty
	s.mu.Unlock()
	if !stillDirty {
		t.Fatal("dirty flag must remain true after failed Flush")
	}
	s.path = origPath
	s.Close()
}

func TestConcurrentSaveAndFlushRaceFree(t *testing.T) {
	path := filepath.Join(t.TempDir(), "job.ckpt.json")
	s, err := Open(path, "correlate", "h")
	if err != nil {
		t.Fatal(err)
	}
	var wg sync.WaitGroup
	for i := 0; i < 8; i++ {
		wg.Add(1)
		go func(id int) {
			defer wg.Done()
			for j := 0; j < 20; j++ {
				var st state
				st.Done[id] = true
				st.Eq[id] = uint64(j)
				s.Save("scan", &st)
				_ = s.Flush()
			}
		}(i)
	}
	wg.Wait()
	s.Close()
}
