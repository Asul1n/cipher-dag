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
	if testing.Short() {
		t.Skip("full 2^32 scan skipped in -short mode")
	}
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
	if testing.Short() {
		t.Skip("full 2^32 scan skipped in -short mode")
	}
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

// 断点状态：全部完成时直接求和；丢掉后 8 块后续跑，结果仍与完整运行逐位一致。
func TestCorrChunkStateResumeMatchesFull(t *testing.T) {
	if testing.Short() {
		t.Skip("full 2^32 scan skipped in -short mode")
	}
	const da, db, ma, mb, r = uint16(0x0211), uint16(0x0a04), uint16(0x0008), uint16(0x0008), 1
	ref := DlCorrelationKeylessChunked(da, db, ma, mb, r, nil)

	var st CorrChunkState
	got := DlCorrelationChunkedState(make([]uint16, 22), da, db, ma, mb, r, &st, nil, nil)
	if got != ref {
		t.Fatalf("首跑 C=%v，期望 %v", got, ref)
	}
	// 全部完成：不应再计算，直接求和
	if got2 := DlCorrelationChunkedState(make([]uint16, 22), da, db, ma, mb, r, &st, nil, nil); got2 != ref {
		t.Fatalf("全完成续跑 C=%v，期望 %v", got2, ref)
	}
	// 模拟中断：后 8 块没落盘
	for c := 8; c < 16; c++ {
		st.Done[c] = false
		st.Eq[c] = 0
	}
	if got3 := DlCorrelationChunkedState(make([]uint16, 22), da, db, ma, mb, r, &st, nil, nil); got3 != ref {
		t.Fatalf("中断后续跑 C=%v，期望 %v", got3, ref)
	}
}
