package dl

import (
	"math/bits"
	"sync"

	"cryptengine/internal/speck"
)

// LinRow 线性相关 q(μ) = 2^-32 Σ_x (-1)^{μ·x ⊕ λ·E_r(x)}（keyless）。
type LinRow struct {
	Mu uint32  `json:"mu"`
	Q  float64 `json:"q"`
}

// LinChunkState 是 LinCorr 的 chunk 级断点状态：每块保存逐 μ 的 ±1 和。
type LinChunkState struct {
	Done [chunksX]bool    `json:"done"`
	Sums [chunksX][]int64 `json:"sums"`
}

// LinCorrState 与 LinCorr 同口径，但支持断点：已完成的 chunk 跳过，
// 部分和从 st 读取；每完成一块调用 save。
func LinCorrState(mus []uint32, lam uint32, rounds int,
	st *LinChunkState, save func(), prog Progress) []LinRow {
	return linCorrStateRange(mus, lam, rounds, 4096, 65536, st, save, prog)
}

func linCorrStateRange(mus []uint32, lam uint32, rounds int,
	xPerChunk, yCount int, st *LinChunkState, save func(), prog Progress) []LinRow {
	if st == nil {
		st = &LinChunkState{}
	}
	bad := false
	for c := 0; c < chunksX; c++ {
		if st.Done[c] && len(st.Sums[c]) != len(mus) {
			bad = true
			break
		}
	}
	if bad {
		*st = LinChunkState{}
	}
	k := len(mus)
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
			local := make([]int64, k)
			base := uint16(c << 12)
			for xi := 0; xi < xPerChunk; xi++ {
				x := base + uint16(xi)
				for yy := 0; yy < yCount; yy++ {
					y := uint16(yy)
					in := Pack(x, y)
					a, b := x, y
					for i := 0; i < rounds; i++ {
						a, b = speck.Round(a, b)
					}
					fp := bits.OnesCount32(Pack(a, b)&lam) & 1
					for mi, m := range mus {
						if bits.OnesCount32(in&m)&1 == fp {
							local[mi]++
						} else {
							local[mi]--
						}
					}
				}
			}
			mu.Lock()
			st.Sums[c] = local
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
	sums := make([]int64, k)
	for c := 0; c < chunksX; c++ {
		for i, v := range st.Sums[c] {
			sums[i] += v
		}
	}
	rows := make([]LinRow, k)
	for i, m := range mus {
		rows[i] = LinRow{Mu: m, Q: float64(sums[i]) / totalStates}
	}
	return rows
}

// LinCorr 一趟 2^32 同时算全部 μ 的 q（keyless r 轮正向置换）。
// μ/λ 均为打包 32 位。K 个 μ 时每状态多做 K 次 popcount。
func LinCorr(mus []uint32, lam uint32, rounds int, prog Progress) []LinRow {
	return LinCorrState(mus, lam, rounds, &LinChunkState{}, nil, prog)
}
