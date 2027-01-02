package dl

import (
	"math"
	"sync/atomic"
	"testing"
)

// Δ=0 ⇒ 唯一 δ=0，count=2^32。
func TestDeltaCountZeroDiff(t *testing.T) {
	if testing.Short() {
		t.Skip("full 2^32 scan skipped in -short mode")
	}
	rows := DeltaCount(0, 0, 3, []uint32{0}, nil)
	if len(rows) != 1 || rows[0].Delta != 0 || rows[0].Count != 1<<32 {
		t.Fatalf("rows=%+v", rows)
	}
	if math.Abs(rows[0].Prob-1) > 1e-12 {
		t.Fatalf("Prob=%v", rows[0].Prob)
	}
}

// 抽样候选阶段：Δ=0 时候选就是 {0}。
func TestSampleCandidatesZeroDiff(t *testing.T) {
	c := sampleCandidates(0, 0, 2, 4)
	if len(c) != 1 || c[0] != 0 {
		t.Fatalf("candidates=%v", c)
	}
}

// 异常 threshold（负数、超大值、NaN、Inf）绝不能触发整数除零 panic。
func TestSampleCandidatesThresholdBounds(t *testing.T) {
	for _, th := range []float64{-10, -1, 0, 10, 20, 64, 1000, math.NaN(), math.Inf(1), math.Inf(-1)} {
		got := SampleCandidates(0, 0, 1, th)
		if len(got) != 1 || got[0] != 0 {
			t.Fatalf("threshold=%v got=%v", th, got)
		}
	}
}

// μ=0, λ=0 ⇒ 每个状态贡献 +1 ⇒ q 恒为 1。
func TestLinCorrZeroMasks(t *testing.T) {
	if testing.Short() {
		t.Skip("full 2^32 scan skipped in -short mode")
	}
	rows := LinCorr([]uint32{0}, 0, 4, nil)
	if len(rows) != 1 || math.Abs(rows[0].Q-1) > 1e-12 {
		t.Fatalf("rows=%+v", rows)
	}
}

// Δ=0 ⇒ 输出差分全 0 ⇒ 所有单比特/两比特掩码 C=1。
func TestMaskScanZeroDiff(t *testing.T) {
	if testing.Short() {
		t.Skip("full 2^32 scan skipped in -short mode")
	}
	singles, pairs, _ := MaskScan(0, 0, 2, nil, nil)
	if len(singles) != 32 || len(pairs) != 496 {
		t.Fatalf("len=%d/%d", len(singles), len(pairs))
	}
	for _, r := range singles {
		if math.Abs(r.C-1) > 1e-12 {
			t.Fatalf("single mask %08x C=%v", r.Mask, r.C)
		}
	}
	for _, r := range pairs {
		if math.Abs(r.C-1) > 1e-12 {
			t.Fatalf("pair mask %08x C=%v", r.Mask, r.C)
		}
	}
}

// 打包约定自检：(mx,my)=(0008,0008) ⇒ packed 0x00080008。
func TestPackConvention(t *testing.T) {
	if got := Pack(0x0008, 0x0008); got != 0x00080008 {
		t.Fatalf("Pack=%08x", got)
	}
	if mx, my := Unpack(0x60207020); mx != 0x7020 || my != 0x6020 {
		t.Fatalf("Unpack=%04x/%04x", mx, my)
	}
}

func TestDeltaCountStateResume(t *testing.T) {
	if testing.Short() {
		t.Skip("full 2^32 scan skipped in -short mode")
	}
	cands := []uint32{0x80008000, 0x81028100}
	full := DeltaCount(0x0211, 0x0a04, 1, cands, nil)
	var st DeltaChunkState
	got := DeltaCountState(0x0211, 0x0a04, 1, cands, &st, nil, nil)
	for i := range full {
		if full[i] != got[i] {
			t.Fatalf("首跑 row %d: %+v != %+v", i, got[i], full[i])
		}
	}
	for c := 8; c < chunksX; c++ {
		st.Done[c] = false
		st.Counts[c] = nil
	}
	var saveCalls atomic.Int32
	got2 := DeltaCountState(0x0211, 0x0a04, 1, cands, &st, func() { saveCalls.Add(1) }, nil)
	if saveCalls.Load() != 8 {
		t.Fatalf("续跑应跳过前 8 块，仅执行 8 次 save，实际 %d", saveCalls.Load())
	}
	for i := range full {
		if full[i] != got2[i] {
			t.Fatalf("续跑 row %d: %+v != %+v", i, got2[i], full[i])
		}
	}
}

func TestLinCorrStateResume(t *testing.T) {
	if testing.Short() {
		t.Skip("full 2^32 scan skipped in -short mode")
	}
	mus := []uint32{0x00020000, 0x00020001}
	lam := uint32(0x00040004)
	full := LinCorr(mus, lam, 1, nil)
	var st LinChunkState
	got := LinCorrState(mus, lam, 1, &st, nil, nil)
	for i := range full {
		if full[i] != got[i] {
			t.Fatalf("首跑 row %d: %+v != %+v", i, got[i], full[i])
		}
	}
	for c := 8; c < chunksX; c++ {
		st.Done[c] = false
		st.Sums[c] = nil
	}
	var saveCalls atomic.Int32
	got2 := LinCorrState(mus, lam, 1, &st, func() { saveCalls.Add(1) }, nil)
	if saveCalls.Load() != 8 {
		t.Fatalf("续跑应跳过前 8 块，仅执行 8 次 save，实际 %d", saveCalls.Load())
	}
	for i := range full {
		if full[i] != got2[i] {
			t.Fatalf("续跑 row %d: %+v != %+v", i, got2[i], full[i])
		}
	}
}

// ---------- 快速 -short 行为断言测试（毫秒级 + -race 全覆盖）----------

func TestDeltaCountStateResumeSkipsCompletedChunks(t *testing.T) {
	cands := []uint32{0x80008000, 0x81028100}
	var st DeltaChunkState
	full := deltaCountStateRange(0x0211, 0x0a04, 1, cands, 4, 64, &st, nil, nil)

	// 使用非连续完成掩码（奇数块已完成、偶数块未完成），同时覆盖并发 done++ 竞态场景
	for c := 0; c < chunksX; c += 2 {
		st.Done[c] = false
		st.Counts[c] = nil
	}
	var saveCalls atomic.Int32
	var lastDone int
	got := deltaCountStateRange(0x0211, 0x0a04, 1, cands, 4, 64, &st, func() {
		saveCalls.Add(1)
	}, func(done, total int) {
		if done <= lastDone || total != chunksX {
			t.Errorf("progress not monotonic: done=%d prev=%d total=%d", done, lastDone, total)
		}
		lastDone = done
	})
	if saveCalls.Load() != 8 || lastDone != chunksX {
		t.Fatalf("续跑必须跳过已完成的 8 块且进度达 %d（save=%d, lastDone=%d）", chunksX, saveCalls.Load(), lastDone)
	}
	for i := range full {
		if full[i] != got[i] {
			t.Fatalf("row %d mismatch: %+v != %+v", i, got[i], full[i])
		}
	}
}

func TestLinCorrStateResumeSkipsCompletedChunks(t *testing.T) {
	mus := []uint32{0x00020000, 0x00020001}
	lam := uint32(0x00040004)
	var st LinChunkState
	full := linCorrStateRange(mus, lam, 1, 4, 64, &st, nil, nil)

	// 非连续完成掩码（奇数块已完成、偶数块未完成）
	for c := 0; c < chunksX; c += 2 {
		st.Done[c] = false
		st.Sums[c] = nil
	}
	var saveCalls atomic.Int32
	var lastDone int
	got := linCorrStateRange(mus, lam, 1, 4, 64, &st, func() {
		saveCalls.Add(1)
	}, func(done, total int) {
		if done <= lastDone || total != chunksX {
			t.Errorf("progress not monotonic: done=%d prev=%d total=%d", done, lastDone, total)
		}
		lastDone = done
	})
	if saveCalls.Load() != 8 || lastDone != chunksX {
		t.Fatalf("续跑必须跳过已完成的 8 块且进度达 %d（save=%d, lastDone=%d）", chunksX, saveCalls.Load(), lastDone)
	}
	for i := range full {
		if full[i] != got[i] {
			t.Fatalf("row %d mismatch: %+v != %+v", i, got[i], full[i])
		}
	}
}

func TestMaskScanStateResumeSkipsCompletedChunks(t *testing.T) {
	extra := []uint32{0x00080008, 0x70206020}
	var st MaskChunkState
	sFull, pFull, eFull := maskScanStateRange(0x0211, 0x0a04, 1, extra, 2, 32, &st, nil, nil)

	// 非连续完成掩码 + 清空未完成块的 S/G/Ex，确保确实重算而非复用残留值
	for c := 0; c < chunksX; c += 2 {
		st.Done[c] = false
		st.S[c] = [32]int64{}
		st.G[c] = [32][32]int64{}
		st.Ex[c] = nil
	}
	var saveCalls atomic.Int32
	var lastDone int
	sGot, pGot, eGot := maskScanStateRange(0x0211, 0x0a04, 1, extra, 2, 32, &st, func() {
		saveCalls.Add(1)
	}, func(done, total int) {
		if done <= lastDone || total != chunksX {
			t.Errorf("progress not monotonic: done=%d prev=%d total=%d", done, lastDone, total)
		}
		lastDone = done
	})
	if saveCalls.Load() != 8 || lastDone != chunksX {
		t.Fatalf("续跑必须跳过已完成的 8 块且进度达 %d（save=%d, lastDone=%d）", chunksX, saveCalls.Load(), lastDone)
	}
	for i := range sFull {
		if sFull[i] != sGot[i] {
			t.Fatalf("single %d mismatch: %+v != %+v", i, sGot[i], sFull[i])
		}
	}
	for i := range pFull {
		if pFull[i] != pGot[i] {
			t.Fatalf("pair %d mismatch: %+v != %+v", i, pGot[i], pFull[i])
		}
	}
	for i := range eFull {
		if eFull[i] != eGot[i] {
			t.Fatalf("extra %d mismatch: %+v != %+v", i, eGot[i], eFull[i])
		}
	}
}

// 全完成时 MaskScanState 不再计算，直接用各 chunk 部分和组装。
func TestMaskScanStateAllDoneAssembles(t *testing.T) {
	var st MaskChunkState
	for c := 0; c < chunksX; c++ {
		st.Done[c] = true
		st.S[c][0] = 1
	}
	singles, pairs, extras := MaskScanState(0, 0, 2, nil, &st, nil, nil)
	if len(singles) != 32 || len(pairs) != 496 || len(extras) != 0 {
		t.Fatalf("len=%d/%d/%d", len(singles), len(pairs), len(extras))
	}
	if math.Abs(singles[0].C-float64(chunksX)/4294967296.0) > 1e-15 {
		t.Fatalf("single[0]=%v", singles[0].C)
	}
}
