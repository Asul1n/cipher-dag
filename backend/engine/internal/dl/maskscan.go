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

// MaskScan 一趟 2^32 用 Gram 技巧（实验库 mask_gram.py 思路）同时算：
// 32 个单比特掩码 C(e_k)=s_k/2^32、496 个两比特掩码 C(e_k⊕e_l)=G_kl/2^32、
// 以及调用方给的额外掩码（≤256，供前端随机采样高权重掩码）。
// z 的第 k 位 = 输出差分 packed 的第 k 位。每状态 496 次上三角乘加，
// 12 核实测预计 5-10 分钟（numpy 版 27 分钟）。
func MaskScan(dx, dy uint16, rounds int, extra []uint32, prog Progress) (singles, pairs, extras []MaskRow) {
	var s [32]int64
	var g [32][32]int64
	exSums := make([]int64, len(extra))
	done := 0
	var mu sync.Mutex
	var wg sync.WaitGroup
	for c := 0; c < chunksX; c++ {
		wg.Add(1)
		go func(c int) {
			defer wg.Done()
			var ls [32]int64
			var lg [32][32]int64
			lex := make([]int64, len(extra))
			base := uint16(c << 12)
			for xi := 0; xi < 4096; xi++ {
				x := base + uint16(xi)
				for yy := 0; yy < 65536; yy++ {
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
			for k := 0; k < 32; k++ {
				s[k] += ls[k]
				for l := k + 1; l < 32; l++ {
					g[k][l] += lg[k][l]
				}
			}
			for i, v := range lex {
				exSums[i] += v
			}
			done++
			if prog != nil {
				prog(done, chunksX)
			}
			mu.Unlock()
		}(c)
	}
	wg.Wait()
	singles = make([]MaskRow, 32)
	for k := range singles {
		singles[k] = MaskRow{Mask: 1 << k, C: float64(s[k]) / 4294967296.0}
	}
	pairs = make([]MaskRow, 0, 496)
	for k := 0; k < 32; k++ {
		for l := k + 1; l < 32; l++ {
			pairs = append(pairs, MaskRow{Mask: 1<<k | 1<<l, C: float64(g[k][l]) / 4294967296.0})
		}
	}
	extras = make([]MaskRow, len(extra))
	for i, m := range extra {
		extras[i] = MaskRow{Mask: m, C: float64(exSums[i]) / 4294967296.0}
	}
	return singles, pairs, extras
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
