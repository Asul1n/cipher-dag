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

// unlock 仅释放独占锁，文件句柄由调用方 Store.Close/Remove 唯一负责关闭。
func unlock(f *os.File) error {
	return syscall.Flock(int(f.Fd()), syscall.LOCK_UN)
}
