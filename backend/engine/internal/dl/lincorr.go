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

// LinCorr 一趟 2^32 同时算全部 μ 的 q（keyless r 轮正向置换）。
// μ/λ 均为打包 32 位。K 个 μ 时每状态多做 K 次 popcount。
func LinCorr(mus []uint32, lam uint32, rounds int, prog Progress) []LinRow {
	k := len(mus)
	sums := make([]int64, k)
	done := 0
	var mu sync.Mutex
	var wg sync.WaitGroup
	for c := 0; c < chunksX; c++ {
		wg.Add(1)
		go func(c int) {
			defer wg.Done()
			local := make([]int64, k)
			base := uint16(c << 12)
			for xi := 0; xi < 4096; xi++ {
				x := base + uint16(xi)
				for yy := 0; yy < 65536; yy++ {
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
			for i, v := range local {
				sums[i] += v
			}
			done++
			if prog != nil {
				prog(done, chunksX)
			}
			mu.Unlock()
		}(c)
	}
	wg.Wait()
	rows := make([]LinRow, k)
	for i, m := range mus {
		rows[i] = LinRow{Mu: m, Q: float64(sums[i]) / 4294967296.0}
	}
	return rows
}
