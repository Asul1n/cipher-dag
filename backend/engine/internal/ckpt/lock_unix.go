//go:build !windows

package ckpt

import (
	"os"
	"syscall"
)

// lockExclusive 取得非阻塞独占锁；已被占用时立即报错。
func lockExclusive(f *os.File) error {
	return syscall.Flock(int(f.Fd()), syscall.LOCK_EX|syscall.LOCK_NB)
}

func unlock(f *os.File) error {
	err := syscall.Flock(int(f.Fd()), syscall.LOCK_UN)
	_ = f.Close()
	return err
}
