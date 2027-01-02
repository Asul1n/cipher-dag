// Package dl —— SPECK32 DL 研究内核：δ 分布、线性相关、Gram 掩码扫描。
// 打包约定（全引擎统一）：packed = (y<<16)|x。
package dl

import (
	"math"
	"math/rand/v2"
	"sort"
	"sync"

	"cryptengine/internal/speck"
)

// Progress 进度回调：done/total 个工作块完成。可为 nil。
type Progress func(done, total int)

// Pack 把 (x 侧, y 侧) 两个 16 位字打包成 32 位。
func Pack(x, y uint16) uint32 { return uint32(x) | uint32(y)<<16 }

// Unpack 拆包。低 16 位 x 侧，高 16 位 y 侧。
func Unpack(p uint32) (x, y uint16) { return uint16(p), uint16(p >> 16) }

// DeltaRow 第 rounds 轮边界差分 δ 的精确计数。Delta 打包同上。
type DeltaRow struct {
	Delta uint32  `json:"delta"`
	Count uint64  `json:"count"`
	Prob  float64 `json:"prob"` // Count / 2^32
}

// chunksX 把 65536 个 x 值切成 16 片（每片 4096×65536 = 2^28 状态）。
const chunksX = 16

// sampleCandidates 2^20 随机抽样定候选（样本数 ≥ sampleMin 的 δ），
// 与实验库 branches_threshold.py 同思路：Pr ≥ 2^-threshold 的 δ 漏检概率可忽略。
func sampleCandidates(dx, dy uint16, rounds int, sampleMin uint32) []uint32 {
	const ns = 1 << 20
	r := rand.New(rand.NewPCG(20261024, 0x9e3779b97f4a7c15))
	counts := make(map[uint32]uint32, 1024)
	for i := 0; i < ns; i++ {
		x, y := uint16(r.Uint32()), uint16(r.Uint32())
		a1, b1 := x, y
		a2, b2 := x^dx, y^dy
		for j := 0; j < rounds; j++ {
			a1, b1 = speck.Round(a1, b1)
			a2, b2 = speck.Round(a2, b2)
		}
		counts[Pack(a1^a2, b1^b2)]++
	}
	out := make([]uint32, 0, 256)
	for d, c := range counts {
		if c >= sampleMin {
			out = append(out, d)
		}
	}
	return out
}

// DeltaChunkState 是 DeltaCount 的 chunk 级断点状态：每块保存逐候选计数。
type DeltaChunkState struct {
	Done   [chunksX]bool     `json:"done"`
	Counts [chunksX][]uint64 `json:"counts"`
}

// DeltaCountState 与 DeltaCount 同口径，但支持断点：已完成的 chunk 跳过，
// 部分计数从 st 读取；每完成一块调用 save。
func DeltaCountState(dx, dy uint16, rounds int, candidates []uint32,
	st *DeltaChunkState, save func(), prog Progress) []DeltaRow {
	return deltaCountStateRange(dx, dy, rounds, candidates, 4096, 65536, st, save, prog)
}

// deltaCountStateRange 支持自定义每块扫描宽度（生产 4096×65536 = 2^32；单测传小范围实现秒级 -race 验证）。
func deltaCountStateRange(dx, dy uint16, rounds int, candidates []uint32,
	xPerChunk, yCount int, st *DeltaChunkState, save func(), prog Progress) []DeltaRow {
	if st == nil {
		st = &DeltaChunkState{}
	}
	bad := false
	for c := 0; c < chunksX; c++ {
		// 仅校验已完成分片的长度；未完成分片为 nil（长度 0）属正常半程断点，不得清空进度。
		if st.Done[c] && len(st.Counts[c]) != len(candidates) {
			bad = true
			break
		}
	}
	if bad {
		*st = DeltaChunkState{}
	}
	candIdx := make(map[uint32]int, len(candidates))
	for i, d := range candidates {
		candIdx[d] = i
	}
	done, computed := 0, 0
	for c := 0; c < chunksX; c++ {
		if st.Done[c] {
			done++
		}
	}
	var mu sync.Mutex
	var wg sync.WaitGroup
	for c := 0; c < chunksX; c++ {
		if st.Done[c] {
			continue
		}
		computed++
		wg.Add(1)
		go func(c int) {
			defer wg.Done()
			local := make([]uint64, len(candidates))
			base := uint16(c << 12)
			for xi := 0; xi < xPerChunk; xi++ {
				x := base + uint16(xi)
				for yy := 0; yy < yCount; yy++ {
					y := uint16(yy)
					a1, b1 := x, y
					a2, b2 := x^dx, y^dy
					for i := 0; i < rounds; i++ {
						a1, b1 = speck.Round(a1, b1)
						a2, b2 = speck.Round(a2, b2)
					}
					if idx, ok := candIdx[Pack(a1^a2, b1^b2)]; ok {
						local[idx]++
					}
				}
			}
			mu.Lock()
			st.Counts[c] = local
			st.Done[c] = true
			done++
			if save != nil {
				save()
			}
			if prog != nil {
				prog(done, chunksX)
			}
			mu.Unlock()
		}(c)
	}
	wg.Wait()
	if computed == 0 && prog != nil {
		prog(chunksX, chunksX)
	}
	totalStates := float64(chunksX) * float64(xPerChunk) * float64(yCount)
	counts := make([]uint64, len(candidates))
	for c := 0; c < chunksX; c++ {
		for i, v := range st.Counts[c] {
			counts[i] += v
		}
	}
	rows := make([]DeltaRow, len(candidates))
	for i, d := range candidates {
		rows[i] = DeltaRow{Delta: d, Count: counts[i], Prob: float64(counts[i]) / totalStates}
	}
	return rows
}

// DeltaCount 全 2^32 精确统计给定候选 δ 集合在第 rounds 轮边界的计数（keyless）。
func DeltaCount(dx, dy uint16, rounds int, candidates []uint32, prog Progress) []DeltaRow {
	return DeltaCountState(dx, dy, rounds, candidates, &DeltaChunkState{}, nil, prog)
}

// SampleCandidates 抽样候选阶段（按 2 的指数 threshold），供 CLI 单独调用以报告候选数。
func SampleCandidates(dx, dy uint16, rounds int, threshold float64) []uint32 {
	// ns=2^20 抽样下 Pr≥2^-threshold 的期望样本数 = 2^(20-threshold)；
	// sampleMin 取其 1/8（≥9σ 裕量），下限 8。
	// 防止负数 / NaN / 超大 threshold 导致位移溢出为 0 触发除零 panic。
	var sampleMin uint32 = 8
	if !math.IsNaN(threshold) && !math.IsInf(threshold, 0) {
		if threshold < 0 {
			threshold = 0
		}
		if threshold < 14 {
			sampleMin = uint32((1 << 17) >> uint(threshold))
			if sampleMin < 8 {
				sampleMin = 8
			}
		}
	}
	return sampleCandidates(dx, dy, rounds, sampleMin)
}

// DeltaDist 抽样定候选 + 全量精确计数，返回按 Count 降序的前 topk 条。
// threshold 为 2 的指数（10 ⇒ 只保 Pr≥2^-10 的 δ）。
func DeltaDist(dx, dy uint16, rounds, topk int, threshold float64, prog Progress) []DeltaRow {
	cands := SampleCandidates(dx, dy, rounds, threshold)
	rows := DeltaCount(dx, dy, rounds, cands, prog)
	sort.Slice(rows, func(i, j int) bool { return rows[i].Count > rows[j].Count })
	if len(rows) > topk {
		rows = rows[:topk]
	}
	return rows
}
