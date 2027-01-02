// Package speck 实现 Speck32 原语与 DL 相关度内核。
// 移植自实验库 00-前史/speck（轮函数、密钥调度、全枚举相关度逐字保留，
// 官方测试向量护航），数值口径与 keycal/*.csv 及全部复现报告一致。
package speck

import (
	"math"
	"math/bits"
	"sync"
)

func rol(x uint16, t int) uint16 { return (x << t) | (x >> (16 - t)) }
func ror(x uint16, t int) uint16 { return (x >> t) | (x << (16 - t)) }

// Round 无密钥单轮：t = ROTR(a,7) ⊞ b ; a' = t ; b' = ROTL(b,2) ⊕ t。
func Round(a, b uint16) (uint16, uint16) {
	t := uint16((uint32(ror(a, 7)) + uint32(b)) & 0xffff)
	return t, rol(b, 2) ^ t
}

// KeySchedule 从 4 字 master key 派生 nsub 个轮密钥：
// mid = (ror(l[i],7) + kk[i]) ^ i ; kk[i+1] = mid ^ rol(kk[i],2) ; l[i+3] = mid。
func KeySchedule(master [4]uint16, nsub int) []uint16 {
	kk := make([]uint16, nsub)
	l := make([]uint16, nsub+3)
	kk[0] = master[0]
	l[0], l[1], l[2] = master[1], master[2], master[3]
	for i := 0; i+1 < nsub; i++ {
		mid := uint16((uint32(ror(l[i], 7))+uint32(kk[i]))&0xffff) ^ uint16(i)
		kk[i+1] = mid ^ rol(kk[i], 2)
		l[i+3] = mid
	}
	return kk
}

// Encrypt 以 kk 为轮密钥跑 r 轮（keyless 传全零表）。
func Encrypt(a, b uint16, kk []uint16, r int) (uint16, uint16) {
	for i := 0; i < r; i++ {
		a = ror(a, 7)
		a = uint16((uint32(a)+uint32(b))&0xffff) ^ kk[i]
		b = rol(b, 2) ^ a
	}
	return a, b
}

func maskParity(value, mask uint16) int { return bits.OnesCount16(value&mask) & 1 }

// DlCorrelationFull 全 2^32 精确 DL 相关度：
// C = E_x[(-1)^{λ·(E_r(x) ⊕ E_r(x⊕Δ))}]。单核 9 轮实测约 62 s。
func DlCorrelationFull(kk []uint16, da, db, ma, mb uint16, r int) float64 {
	var eq uint64
	for xa := 0; xa < 0x10000; xa++ {
		ua := uint16(xa)
		for xb := 0; xb < 0x10000; xb++ {
			ub := uint16(xb)
			a1, b1 := Encrypt(ua, ub, kk, r)
			a2, b2 := Encrypt(ua^da, ub^db, kk, r)
			if maskParity(a1^a2, ma)^maskParity(b1^b2, mb) == 0 {
				eq++
			}
		}
	}
	return 2*float64(eq)/4294967296.0 - 1
}

// DlCorrelationKeyless 无密钥（轮密钥全 0，非物理变体，仅参照与三切中段用）。
func DlCorrelationKeyless(da, db, ma, mb uint16, r int) float64 {
	return DlCorrelationFull(make([]uint16, 22), da, db, ma, mb, r)
}

// CorrChunkState 是 keyless/keyed 相关度扫描的 chunk 级断点状态。
type CorrChunkState struct {
	Done [16]bool   `json:"done"`
	Eq   [16]uint64 `json:"eq"`
}

// DlCorrelationChunkedState 与 DlCorrelationKeylessChunked 同口径，但支持断点：
// 已完成的 chunk 跳过，部分 eq 从 st 读取；每完成一块调用 save（在锁内，可安全序列化）。
// kk 为轮密钥表（keyless 传全 0）。
func DlCorrelationChunkedState(kk []uint16, da, db, ma, mb uint16, r int,
	st *CorrChunkState, save func(), prog func(done, total int)) float64 {
	const chunks = 16
	if st == nil {
		st = &CorrChunkState{}
	}
	var mu sync.Mutex
	var wg sync.WaitGroup
	done := 0
	for c := 0; c < chunks; c++ {
		if st.Done[c] {
			done++
		}
	}
	for c := 0; c < chunks; c++ {
		if st.Done[c] {
			continue
		}
		wg.Add(1)
		go func(c int) {
			defer wg.Done()
			var eq uint64
			lo := c << 12
			for xa := lo; xa < lo+4096; xa++ {
				ua := uint16(xa)
				for xb := 0; xb < 0x10000; xb++ {
					ub := uint16(xb)
					a1, b1 := Encrypt(ua, ub, kk, r)
					a2, b2 := Encrypt(ua^da, ub^db, kk, r)
					if maskParity(a1^a2, ma)^maskParity(b1^b2, mb) == 0 {
						eq++
					}
				}
			}
			mu.Lock()
			st.Eq[c] = eq
			st.Done[c] = true
			done++
			if save != nil {
				save()
			}
			if prog != nil {
				prog(done, chunks)
			}
			mu.Unlock()
		}(c)
	}
	wg.Wait()
	var eq uint64
	for c := 0; c < chunks; c++ {
		eq += st.Eq[c]
	}
	return 2*float64(eq)/4294967296.0 - 1
}

// DlCorrelationKeylessChunked 分块并行版 keyless 枚举：x 高 4 位切成 16 块，
// 各 goroutine 累计部分 eq 计数、逐块上报进度，合计与 DlCorrelationKeyless
// 逐位一致（同一计数的分块求和）。单配置实测提速约 8×，且进度条可动。
func DlCorrelationKeylessChunked(da, db, ma, mb uint16, r int, prog func(done, total int)) float64 {
	return DlCorrelationChunkedState(make([]uint16, 22), da, db, ma, mb, r,
		&CorrChunkState{}, nil, prog)
}

// MeanStd 返回均值与（总体）标准差。
func MeanStd(xs []float64) (mean, std float64) {
	for _, x := range xs {
		mean += x
	}
	mean /= float64(len(xs))
	for _, x := range xs {
		std += (x - mean) * (x - mean)
	}
	std /= float64(len(xs))
	return mean, math.Sqrt(std)
}
