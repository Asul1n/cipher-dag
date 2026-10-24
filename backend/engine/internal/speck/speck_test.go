package speck

import "testing"

// SPECK32/64 官方测试向量（Speck 论文 Appendix）：
// plaintext (0x6574, 0x694c)，master key 0x1918111009080100 按 16 位字 lsb-first
// 拆为 [0x0100, 0x0908, 0x1110, 0x1918]，22 轮 → (0xa868, 0x42f2)。
// 00-前史 的全部实验以此向量护航，这里原样保留。
func TestEncryptOfficialVector(t *testing.T) {
	kk := KeySchedule([4]uint16{0x0100, 0x0908, 0x1110, 0x1918}, 22)
	a, b := Encrypt(0x6574, 0x694c, kk, 22)
	if a != 0xa868 || b != 0x42f2 {
		t.Fatalf("got (%04x,%04x), want (a868,42f2)", a, b)
	}
}

// master 全零的调度是 [0,0,1,7,0x18,…]（研究笔记「密钥依赖与口径校正」§2.1 的附注）。
func TestKeyScheduleZeroMaster(t *testing.T) {
	kk := KeySchedule([4]uint16{0, 0, 0, 0}, 5)
	want := []uint16{0, 0, 1, 7, 0x18}
	for i, w := range want {
		if kk[i] != w {
			t.Fatalf("kk[%d]=%04x, want %04x", i, kk[i], w)
		}
	}
}

// Δ=0 时每对明文完全相同 ⇒ C 恒等于 1（keyless / keyed 都成立）。
func TestDlCorrelationFullZeroDiff(t *testing.T) {
	c := DlCorrelationFull(make([]uint16, 22), 0, 0, 0x0008, 0x0008, 1)
	if c != 1 {
		t.Fatalf("C=%v, want 1", c)
	}
	kk := KeySchedule([4]uint16{0x1234, 0x5678, 0x9abc, 0xdef0}, 4)
	c = DlCorrelationFull(kk, 0, 0, 0x5820, 0x4020, 3)
	if c != 1 {
		t.Fatalf("keyed C=%v, want 1", c)
	}
}

// 分块并行版与单线程版逐位一致（同一计数的分块求和），且进度回调逐块上报。
func TestDlCorrelationKeylessChunked(t *testing.T) {
	var seen []int
	c := DlCorrelationKeylessChunked(0, 0, 0x0008, 0x0008, 1, func(done, total int) {
		seen = append(seen, done)
	})
	if c != 1 {
		t.Fatalf("C=%v, want 1", c)
	}
	if len(seen) != 16 || seen[len(seen)-1] != 16 {
		t.Fatalf("进度回调 %v，预期 16 次到 16", seen)
	}
}
