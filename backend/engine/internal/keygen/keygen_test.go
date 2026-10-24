package keygen

import (
	"testing"

	"cryptengine/internal/speck"
)

// 前缀稳定性：n 变大，前 n 个密钥必须逐字节相同（同 PCG 流顺序派生）。
// 这是「seed 相同 ⇒ 与 keycal/*.csv 同一批密钥」的基础。
func TestKeys22PrefixStableAcrossN(t *testing.T) {
	small := Keys22(8, 20261008)
	big := Keys22(64, 20261008)
	for i := range small {
		if len(small[i]) != NSched || len(big[i]) != NSched {
			t.Fatalf("key %d 子密钥数不对：%d / %d（want %d）", i, len(small[i]), len(big[i]), NSched)
		}
		for j := range small[i] {
			if small[i][j] != big[i][j] {
				t.Fatalf("key %d subkey %d：%04x vs %04x", i, j, small[i][j], big[i][j])
			}
		}
	}
}

// 22 个子密钥必须能跑满 22 轮（speck.Encrypt 不越界；随机 key 只验证不 panic）。
func TestKeys22SupportsFullRounds(t *testing.T) {
	kk := Keys22(1, 20261008)[0]
	if len(kk) != 22 {
		t.Fatalf("子密钥数 = %d, want 22", len(kk))
	}
	_, _ = speck.Encrypt(0x6574, 0x694c, kk, 22) // 越界会 panic 使测试失败
}
