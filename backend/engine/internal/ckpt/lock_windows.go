//go:build windows

package ckpt

import "os"

// Windows 上没有 flock：这里退化为「不加锁」。断点续跑本身仍然可用，
// 但同一检查点不允许被两个进程同时使用（由调度脚本保证）。
func lockExclusive(f *os.File) error { return nil }

func unlock(f *os.File) error { return f.Close() }
