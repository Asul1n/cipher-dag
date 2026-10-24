package dl

import (
	"math"
	"testing"
)

// Δ=0 ⇒ 唯一 δ=0，count=2^32。
func TestDeltaCountZeroDiff(t *testing.T) {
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

// μ=0, λ=0 ⇒ 每个状态贡献 +1 ⇒ q 恒为 1。
func TestLinCorrZeroMasks(t *testing.T) {
	rows := LinCorr([]uint32{0}, 0, 4, nil)
	if len(rows) != 1 || math.Abs(rows[0].Q-1) > 1e-12 {
		t.Fatalf("rows=%+v", rows)
	}
}

// Δ=0 ⇒ 输出差分全 0 ⇒ 所有单比特/两比特掩码 C=1。
func TestMaskScanZeroDiff(t *testing.T) {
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
