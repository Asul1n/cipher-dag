package dl

import (
	"math/bits"
	"sort"
	"sync"

	"cryptengine/internal/speck"
)

// MaskRow 掩码相关度。Mask 打包：单比特 = 1<<k；两比特 = 两位置或。
type MaskRow struct {
	Mask uint32  `json:"mask"`
	C    float64 `json:"c"`
}

// MaskChunkState 是 MaskScan 的 chunk 级断点状态：每块保存 s/g/extra 的部分和。
type MaskChunkState struct {
	Done [chunksX]bool          `json:"done"`
	S    [chunksX][32]int64     `json:"s"`
	G    [chunksX][32][32]int64 `json:"g"`
	Ex   [chunksX][]int64       `json:"ex"`
}

// MaskScanState 与 MaskScan 同口径，但支持断点：已完成的 chunk 跳过，
// 部分和从 st 读取；每完成一块调用 save。
func MaskScanState(dx, dy uint16, rounds int, extra []uint32,
	st *MaskChunkState, save func(), prog Progress) (singles, pairs, extras []MaskRow) {
	return maskScanStateRange(dx, dy, rounds, extra, 4096, 65536, st, save, prog)
}

func maskScanStateRange(dx, dy uint16, rounds int, extra []uint32,
	xPerChunk, yCount int, st *MaskChunkState, save func(), prog Progress) (singles, pairs, extras []MaskRow) {
	if st == nil {
		st = &MaskChunkState{}
	}
	bad := false
	for c := 0; c < chunksX; c++ {
		if st.Done[c] && len(st.Ex[c]) != len(extra) {
			bad = true
			break
		}
	}
	if bad {
		*st = MaskChunkState{}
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
			var ls [32]int64
			var lg [32][32]int64
			lex := make([]int64, len(extra))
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
					z := Pack(a1^a2, b1^b2)
					for k := 0; k < 32; k++ {
						uk := int64(1 - 2*int((z>>k)&1))
						ls[k] += uk
						for l := k + 1; l < 32; l++ {
							lg[k][l] += uk * int64(1-2*int((z>>l)&1))
						}
					}
					for ei, m := range extra {
						if bits.OnesCount32(z&m)&1 == 0 {
							lex[ei]++
						} else {
							lex[ei]--
						}
					}
				}
			}
			mu.Lock()
			st.S[c] = ls
			st.G[c] = lg
			st.Ex[c] = lex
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
	var s [32]int64
	var g [32][32]int64
	exSums := make([]int64, len(extra))
	for c := 0; c < chunksX; c++ {
		for k := 0; k < 32; k++ {
			s[k] += st.S[c][k]
			for l := k + 1; l < 32; l++ {
				g[k][l] += st.G[c][k][l]
			}
		}
		for i, v := range st.Ex[c] {
			exSums[i] += v
		}
	}
	singles = make([]MaskRow, 32)
	for k := range singles {
		singles[k] = MaskRow{Mask: 1 << k, C: float64(s[k]) / totalStates}
	}
	pairs = make([]MaskRow, 0, 496)
	for k := 0; k < 32; k++ {
		for l := k + 1; l < 32; l++ {
			pairs = append(pairs, MaskRow{Mask: 1<<k | 1<<l, C: float64(g[k][l]) / totalStates})
		}
	}
	extras = make([]MaskRow, len(extra))
	for i, m := range extra {
		extras[i] = MaskRow{Mask: m, C: float64(exSums[i]) / totalStates}
	}
	return singles, pairs, extras
}

// MaskScan 一趟 2^32 用 Gram 技巧（实验库 mask_gram.py 思路）同时算：
// 32 个单比特掩码 C(e_k)=s_k/2^32、496 个两比特掩码 C(e_k⊕e_l)=G_kl/2^32、
// 以及调用方给的额外掩码（≤256，供前端随机采样高权重掩码）。
func MaskScan(dx, dy uint16, rounds int, extra []uint32, prog Progress) (singles, pairs, extras []MaskRow) {
	return MaskScanState(dx, dy, rounds, extra, &MaskChunkState{}, nil, prog)
}

// SortByAbsDesc 就地按 |C| 降序排（输出用）。
func SortByAbsDesc(rows []MaskRow) {
	sort.Slice(rows, func(i, j int) bool {
		ci, cj := rows[i].C, rows[j].C
		if ci < 0 {
			ci = -ci
		}
		if cj < 0 {
			cj = -cj
		}
		return ci > cj
	})
}
