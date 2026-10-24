// Package keygen 可复现地生成 SPECK32 随机 master key 的密钥表（NSched=22 个子密钥）。
// PCG 派生方式与研究库 keycal/internal/keygen 逐字节一致：同 seed ⇒ 同一批密钥，
// 因此 100-key 结果可与 keycal/*.csv 直接对拍（研究侧种子 20261008）。
package keygen

import (
	"math/rand/v2"

	"cryptengine/internal/speck"
)

const NSched = 22

func Keys22(n int, seed uint64) [][]uint16 {
	r := rand.New(rand.NewPCG(seed, seed^0x9e3779b97f4a7c15))
	keys := make([][]uint16, n)
	for i := range keys {
		master := [4]uint16{
			uint16(r.Uint32()), uint16(r.Uint32()),
			uint16(r.Uint32()), uint16(r.Uint32()),
		}
		keys[i] = speck.KeySchedule(master, NSched)
	}
	return keys
}
