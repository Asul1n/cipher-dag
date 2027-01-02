//go:build !windows

package ckpt

import (
	"errors"
	"os"
	"syscall"
)

// syncDir 将目录项元数据刷盘（POSIX 崩溃安全语义）。
// 对不支持目录 fsync 的文件系统（EINVAL/ENOSYS）静默跳过。
func syncDir(dir string) error {
	d, err := os.Open(dir)
	if err != nil {
		return err
	}
	defer d.Close()
	if err := d.Sync(); err != nil {
		if errors.Is(err, syscall.EINVAL) || errors.Is(err, syscall.ENOSYS) {
			return nil
		}
		return err
	}
	return nil
}
