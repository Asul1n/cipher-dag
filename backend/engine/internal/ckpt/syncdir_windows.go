//go:build windows

package ckpt

// syncDir 在 Windows 上为空操作：FlushFileBuffers 不支持只读打开的目录句柄。
func syncDir(string) error {
	return nil
}
