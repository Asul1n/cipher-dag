# Phase 2：Go 计算引擎 + DL 研究 API 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 `backend/engine/` 建成 SPECK32 DL 研究的 Go 计算引擎（5 个子命令，stdin JSON / stdout NDJSON 协议），Python 侧提供 runner 封装、通用作业表与 `/dl-research/*` API，并以研究侧基准数值逐位对拍验收。

**Architecture:** Go 引擎移植研究库的 speck 原语（00-前史/speck，keyed 轮函数+密钥调度）与 keygen（PCG 种子派生，与 keycal CSV 同批密钥），内核层实现全枚举相关度 / δ 分布 / 线性相关 / Gram 掩码扫描 / 三切编排；FastAPI 以子进程调引擎、进程内作业表限单作业。

**Tech Stack:** Go 1.24（标准库 only）+ FastAPI + pytest（`--strict-markers`，新增 `slow` 标记）。

**规格依据:** `docs/superpowers/specs/2026-10-24-dl-distinguisher-research-integration-design.md` §2、§4、§5、§7、§8。

**关键口径（全计划统一）:** 打包 32 位值 = `(y<<16)|x`（x 低 16 位、y 高 16 位）——与研究库 δ 打包一致。掩码 (mx,my) 打包为 `(my<<16)|mx`。keyless = 轮密钥全 0（非物理变体，仅参照）。keyed 默认 seed=20261008、n=100。

**验收锚点数值（来自研究笔记，全部硬编码进测试）:** 8 轮 keyless `2800/0010`+`0008/0008` = 2^-4.8276；9 轮 `2800/0010`+`5820/4020` = 2^-6.8295；10 轮 `0211/0a04`+`7020/6020` = 2^-10.7868；keyed 100-key 8 轮 `2800/0010`+`5820/4020` 均值 2^-4.8916；前史 keyindep C1 `8100/8102`→`0008/0008` r=3 任意 key |C|=0.968994141；δ 分布 `0211/0a04` r=4 首名 `8100/8102` Pr=2^-7；q(`0000/0002`→`7020/6020`, r=2) = 0.5 **精确**（研究侧 lin_fixout 的 0.503906 是 2^12 抽样估计，与本精确值差 0.29σ，一致）；C11 keyless `0211/0a04`+`7020/6020` = 2^-16.7948；掩码 8 轮 `0211/0a04` 最优 `(0008,0008)` = 2^-6.649。

**工作目录:** 仓库根 `/home/asuka/CryptoPlatform/`；Go 在 `backend/engine/`；pytest 在 `backend/`（`pythonpath=app`，测试 import 用 `app.` 前缀）。

---

### Task 1: Go 模块 + speck 原语 + keygen 移植

**Files:**
- Create: `backend/engine/go.mod`
- Create: `backend/engine/internal/speck/speck.go`
- Create: `backend/engine/internal/speck/speck_test.go`
- Create: `backend/engine/internal/keygen/keygen.go`
- Create: `backend/engine/internal/keygen/keygen_test.go`
- Create: `backend/engine/build.sh`

- [ ] **Step 1: 初始化模块与构建脚本**

`backend/engine/go.mod`:

```go
module cryptengine

go 1.24
```

`backend/engine/build.sh`:

```bash
#!/usr/bin/env bash
# 构建 DL 研究计算引擎。产物 bin/engine 由后端 services/dl_engine/runner.py 调起。
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p bin
go build -o bin/engine ./cmd/engine
echo "built: $(pwd)/bin/engine"
```

```bash
chmod +x backend/engine/build.sh
```

- [ ] **Step 2: 写 speck 失败测试**

`backend/engine/internal/speck/speck_test.go`（标准测试向量 + 研究笔记里的已知调度性质）:

```go
package speck

import "testing"

// SPECK32/64 官方测试向量（Speck 论文 Appendix）：
// plaintext (0x6574, 0x694c)，key (1918 1110 0908 0100)，22 轮 → (0xa868, 0x42f2)。
// 00-前史 的全部实验以此向量护航，这里原样保留。
func TestEncryptOfficialVector(t *testing.T) {
	kk := KeySchedule([4]uint16{0x1918, 0x1110, 0x0908, 0x0100}, 22)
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
```

- [ ] **Step 3: 运行确认失败**

Run: `cd backend/engine && go test ./internal/speck/`
Expected: FAIL（KeySchedule/Encrypt 未定义，编译错误）

- [ ] **Step 4: 实现 speck.go**

`backend/engine/internal/speck/speck.go`（自研究库 00-前史/speck/speck.go 移植，轮函数/调度/相关度逐字保留，仅去掉本引擎用不到的 Samples/Keys）:

```go
// Package speck 实现 Speck32 原语与 DL 相关度内核。
// 移植自实验库 00-前史/speck（轮函数、密钥调度、全枚举相关度逐字保留，
// 官方测试向量护航），数值口径与 keycal/*.csv 及全部复现报告一致。
package speck

import "math/bits"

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
	return mean, sqrt(std)
}
```

`sqrt` 没定义——改用 `math.Sqrt`，import 行改为 `import ("math"; "math/bits")`，函数末行 `return mean, math.Sqrt(std)`。

- [ ] **Step 5: 运行 speck 测试确认通过**

Run: `go test ./internal/speck/ -run 'TestEncrypt|TestKeySchedule|TestDlCorrelation' -v`
Expected: 3 个测试 PASS（TestDlCorrelationFullZeroDiff 各跑 2 趟 2^32×1/3 轮，约 30-60 s）

- [ ] **Step 6: 写 keygen 失败测试**

`backend/engine/internal/keygen/keygen_test.go`（自研究库 keygen_test.go 移植，断言换成自包含形式）:

```go
package keygen

import (
	"testing"

	"cryptengine/internal/speck"
)

// 前缀稳定性：n 变大，前 n 个密钥必须逐字节相同（同 PCG 流顺序派生）。
// 这是「seed 相同 ⇒ 与 keycal/*.csv 同一批密钥」的基础。
func TestKeys22PrefixStableAcrossN(t *testing.T) {
	small := Keys22(8, 20261008)
	big := Keys22(64, 20261008)
	for i := range small {
		if len(small[i]) != NSched || len(big[i]) != NSched {
			t.Fatalf("key %d 子密钥数不对：%d / %d（want %d）", i, len(small[i]), len(big[i]), NSched)
		}
		for j := range small[i] {
			if small[i][j] != big[i][j] {
				t.Fatalf("key %d subkey %d：%04x vs %04x", i, j, small[i][j], big[i][j])
			}
		}
	}
}

// 22 个子密钥必须能跑满 22 轮（speck.Encrypt 不越界；随机 key 只验证不 panic）。
func TestKeys22SupportsFullRounds(t *testing.T) {
	kk := Keys22(1, 20261008)[0]
	if len(kk) != 22 {
		t.Fatalf("子密钥数 = %d, want 22", len(kk))
	}
	_, _ = speck.Encrypt(0x6574, 0x694c, kk, 22) // 越界会 panic 使测试失败
}
```

- [ ] **Step 7: 实现 keygen.go**

`backend/engine/internal/keygen/keygen.go`:

```go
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
```

- [ ] **Step 8: 运行全部 Go 测试确认通过**

Run: `go test ./... `
Expected: speck 3 个 + keygen 2 个全 PASS

- [ ] **Step 9: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add backend/engine/go.mod backend/engine/build.sh backend/engine/internal/
git commit -m "feat(engine): Go 模块骨架——speck 原语与 keygen 移植（官方向量护航）"
```

---

### Task 2: dl 内核（δ 分布 / 线性相关 / Gram 掩码扫描）

**Files:**
- Create: `backend/engine/internal/dl/delta.go`
- Create: `backend/engine/internal/dl/lincorr.go`
- Create: `backend/engine/internal/dl/maskscan.go`
- Create: `backend/engine/internal/dl/dl_test.go`

- [ ] **Step 1: 写失败测试（快速恒等式，全枚举的正确性由 Task 7 验收对拍兜底）**

`backend/engine/internal/dl/dl_test.go`:

```go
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
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend/engine && go test ./internal/dl/`
Expected: FAIL（编译错误：DeltaCount 等未定义）

- [ ] **Step 3: 实现三个内核**

`backend/engine/internal/dl/delta.go`:

```go
// Package dl —— SPECK32 DL 研究内核：δ 分布、线性相关、Gram 掩码扫描。
// 打包约定（全引擎统一）：packed = (y<<16)|x。
package dl

import (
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

// DeltaCount 全 2^32 精确统计给定候选 δ 集合在第 rounds 轮边界的计数（keyless）。
func DeltaCount(dx, dy uint16, rounds int, candidates []uint32, prog Progress) []DeltaRow {
	candIdx := make(map[uint32]int, len(candidates))
	for i, d := range candidates {
		candIdx[d] = i
	}
	counts := make([]uint64, len(candidates))
	done := 0
	var mu sync.Mutex
	var wg sync.WaitGroup
	for c := 0; c < chunksX; c++ {
		wg.Add(1)
		go func(c int) {
			defer wg.Done()
			local := make([]uint64, len(candidates))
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
					if idx, ok := candIdx[Pack(a1^a2, b1^b2)]; ok {
						local[idx]++
					}
				}
			}
			mu.Lock()
			for i, v := range local {
				counts[i] += v
			}
			done++
			if prog != nil {
				prog(done, chunksX)
			}
			mu.Unlock()
		}(c)
	}
	wg.Wait()
	rows := make([]DeltaRow, len(candidates))
	for i, d := range candidates {
		rows[i] = DeltaRow{Delta: d, Count: counts[i], Prob: float64(counts[i]) / 4294967296.0}
	}
	return rows
}

// DeltaDist 抽样定候选 + 全量精确计数，返回按 Count 降序的前 topk 条。
// threshold 为 2 的指数（10 ⇒ 只保 Pr≥2^-10 的 δ）。
func DeltaDist(dx, dy uint16, rounds, topk int, threshold float64, prog Progress) []DeltaRow {
	// ns=2^20 抽样下 Pr≥2^-threshold 的期望样本数 = 2^(20-threshold)；
	// sampleMin 取其 1/8（≥9σ 裕量），下限 8。
	sampleMin := uint32(1 << 17 / (1 << uint(threshold)))
	if sampleMin < 8 {
		sampleMin = 8
	}
	cands := sampleCandidates(dx, dy, rounds, sampleMin)
	rows := DeltaCount(dx, dy, rounds, cands, prog)
	sort.Slice(rows, func(i, j int) bool { return rows[i].Count > rows[j].Count })
	if len(rows) > topk {
		rows = rows[:topk]
	}
	return rows
}
```

`backend/engine/internal/dl/lincorr.go`:

```go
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
```

`backend/engine/internal/dl/maskscan.go`:

```go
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
```

- [ ] **Step 4: 运行测试确认通过**

Run: `go test ./internal/dl/ -v`
Expected: 5 个测试 PASS（Δ=0 恒等式各需 2-3 趟 2^32，合计约 2-4 分钟）

- [ ] **Step 5: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add backend/engine/internal/dl/
git commit -m "feat(engine): dl 内核——δ 分布精确计数 / 线性相关 / Gram 掩码扫描"
```

---

### Task 3: engine CLI（协议 + 5 子命令 + 三切编排）

**Files:**
- Create: `backend/engine/cmd/engine/main.go`
- Test: 数值对拍放 Task 7（全枚举无法快测）；本任务测试为参数解析单测
- Create: `backend/engine/cmd/engine/params_test.go`

- [ ] **Step 1: 写参数解析失败测试**

`backend/engine/cmd/engine/params_test.go`:

```go
package main

import (
	"encoding/json"
	"strings"
	"testing"
)

func TestParseHex16(t *testing.T) {
	for _, c := range []struct {
		in string
		ok bool
		v  uint16
	}{
		{"0211", true, 0x0211}, {"ffff", true, 0xffff},
		{"", false, 0}, {"12345", false, 0}, {"xyz", false, 0},
	} {
		v, err := parseHex16(c.in)
		if c.ok && err != nil {
			t.Fatalf("parseHex16(%q) 意外失败: %v", c.in, err)
		}
		if !c.ok && err == nil {
			t.Fatalf("parseHex16(%q) 应失败", c.in)
		}
		if c.ok && v != c.v {
			t.Fatalf("parseHex16(%q)=%04x want %04x", c.in, v, c.v)
		}
	}
}

func TestParseHex32List(t *testing.T) {
	in := `["00020000","60207020"]`
	var ss []string
	if err := json.NewDecoder(strings.NewReader(in)).Decode(&ss); err != nil {
		t.Fatal(err)
	}
	vs, err := parseHex32List(ss)
	if err != nil {
		t.Fatal(err)
	}
	if len(vs) != 2 || vs[0] != 0x00020000 || vs[1] != 0x60207020 {
		t.Fatalf("vs=%08x", vs)
	}
	if _, err := parseHex32List([]string{"12345"}); err == nil {
		t.Fatal("5 位 hex 应失败")
	}
}

// 三切组合生成：len(deltas)×len(mus) 且 (δ,μ) 顺序确定（δ 外层 μ 内层）。
func TestThreeCutCombos(t *testing.T) {
 combos := threeCutCombos([]uint32{1, 2}, []uint32{10, 20, 30})
 if len(combos) != 6 {
  t.Fatalf("len=%d", len(combos))
 }
 if combos[0].di != 0 || combos[0].mi != 0 || combos[1].mi != 1 || combos[2].di != 1 {
  t.Fatalf("combos=%+v", combos)
 }
}
```

- [ ] **Step 2: 运行确认失败**

Run: `go test ./cmd/engine/`
Expected: FAIL（main 包符号未定义）

- [ ] **Step 3: 实现 main.go**

`backend/engine/cmd/engine/main.go`:

```go
// engine —— SPECK32 DL 研究计算引擎 CLI。
//
// 协议：参数从 stdin 读一行 JSON；stdout 逐行输出 NDJSON 事件（flush 即时）：
//   {"type":"stage","name":"p"|"q"|"b"|"c_total"|"keyed"|"scan"}   阶段切换
//   {"type":"progress","done":n,"total":m}                          阶段内进度
//   {"type":"key_done","i":k,"corr":c}                              keyed 逐 key
//   {"type":"result", ...命令专属字段...}                            最后一条
//   {"type":"error","message":"..."} 后跟退出码 1
//
// 子命令：correlate | delta-dist | lin-corr | mask-scan | three-cut
package main

import (
	"encoding/json"
	"fmt"
	"io"
	"math"
	"os"
	"runtime"
	"sort"
	"strconv"
	"sync"
	"time"

	"cryptengine/internal/dl"
	"cryptengine/internal/keygen"
	"cryptengine/internal/speck"
)

const defaultSeed = 20261008

// ---------- 事件输出 ----------

type eventWriter struct {
	mu  sync.Mutex
	enc *json.Encoder
}

func (w *eventWriter) emit(v any) {
	w.mu.Lock()
	_ = w.enc.Encode(v)
	w.mu.Unlock()
}

func (w *eventWriter) progress() dl.Progress {
	return func(done, total int) {
		w.emit(map[string]any{"type": "progress", "done": done, "total": total})
	}
}

func fatalf(w *eventWriter, format string, args ...any) {
	w.emit(map[string]any{"type": "error", "message": fmt.Sprintf(format, args...)})
	os.Exit(1)
}

// ---------- 参数与解析 ----------

func parseHex16(s string) (uint16, error) {
	v, err := strconv.ParseUint(s, 16, 16)
	if err != nil {
		return 0, fmt.Errorf("bad hex16 %q", s)
	}
	return uint16(v), nil
}

func parseHex32(s string) (uint32, error) {
	v, err := strconv.ParseUint(s, 16, 32)
	if err != nil {
		return 0, fmt.Errorf("bad hex32 %q", s)
	}
	return uint32(v), nil
}

func parseHex32List(ss []string) ([]uint32, error) {
	out := make([]uint32, len(ss))
	for i, s := range ss {
		v, err := parseHex32(s)
		if err != nil {
			return nil, err
		}
		out[i] = v
	}
	return out, nil
}

func hex32(v uint32) string { return fmt.Sprintf("%08x", v) }

func power2(c float64) any {
	if c == 0 || math.IsNaN(c) || math.IsInf(c, 0) {
		return nil
	}
	return fmt.Sprintf("2^%.4f", math.Log2(math.Abs(c)))
}

func clampJobs(j int) int {
	if j <= 0 {
		j = runtime.NumCPU()
	}
	if j > 12 {
		j = 12
	}
	return j
}

// ---------- correlate ----------

type correlateParams struct {
	Dx    string `json:"dx"` // hex4
	Dy    string `json:"dy"`
	Mx    string `json:"mx"`
	My    string `json:"my"`
	Rounds int   `json:"rounds"`
	Mode   string `json:"mode"` // keyless（默认）| keyed
	N      int    `json:"n"`    // keyed key 数，默认 100
	Seed   uint64 `json:"seed"` // 默认 20261008
}

func runCorrelate(w *eventWriter, p correlateParams) {
	dx, err1 := parseHex16(p.Dx)
	dy, err2 := parseHex16(p.Dy)
	mx, err3 := parseHex16(p.Mx)
	my, err4 := parseHex16(p.My)
	if err1 != nil || err2 != nil || err3 != nil || err4 != nil {
		fatalf(w, "correlate 参数必须是 1-4 位十六进制")
	}
	if p.Rounds < 1 || p.Rounds > 12 {
		fatalf(w, "rounds 必须在 1..12")
	}
	if p.Mode == "" {
		p.Mode = "keyless"
	}
	t0 := time.Now()
	if p.Mode == "keyless" {
		c := speck.DlCorrelationKeyless(dx, dy, mx, my, p.Rounds)
		w.emit(map[string]any{"type": "result", "mode": "keyless", "corr": c,
			"power2": power2(c), "elapsed_sec": time.Since(t0).Seconds()})
		return
	}
	if p.Mode != "keyed" {
		fatalf(w, "mode 必须是 keyless 或 keyed")
	}
	if p.N <= 0 {
		p.N = 100
	}
	if p.Seed == 0 {
		p.Seed = defaultSeed
	}
	keys := keygen.Keys22(p.N, p.Seed)
	corrs := make([]float64, p.N)
	var mu sync.Mutex
	done := 0
	var wg sync.WaitGroup
	sem := make(chan struct{}, clampJobs(0))
	for i := range keys {
		wg.Add(1)
		sem <- struct{}{}
		go func(i int) {
			defer wg.Done()
			defer func() { <-sem }()
			c := speck.DlCorrelationFull(keys[i], dx, dy, mx, my, p.Rounds)
			mu.Lock()
			corrs[i] = c
			done++
			w.emit(map[string]any{"type": "key_done", "i": i, "corr": c})
			w.emit(map[string]any{"type": "progress", "done": done, "total": p.N})
			mu.Unlock()
		}(i)
	}
	wg.Wait()
	mean, std := speck.MeanStd(corrs)
	lo, hi := corrs[0], corrs[0]
	for _, c := range corrs {
		if c < lo {
			lo = c
		}
		if c > hi {
			hi = c
		}
	}
	keyRows := make([]map[string]any, p.N)
	for i, c := range corrs {
		keyRows[i] = map[string]any{"i": i, "corr": c}
	}
	w.emit(map[string]any{"type": "result", "mode": "keyed", "n": p.N, "seed": p.Seed,
		"keys": keyRows, "mean": mean, "power2": power2(mean), "std": std,
		"se": std / math.Sqrt(float64(p.N)), "min": lo, "max": hi,
		"elapsed_sec": time.Since(t0).Seconds()})
}

// ---------- delta-dist ----------

type deltaDistParams struct {
	Dx        string  `json:"dx"`
	Dy        string  `json:"dy"`
	Rounds    int     `json:"rounds"`
	TopK      int     `json:"topk"`
	Threshold float64 `json:"threshold"` // 2 的指数，默认 10
}

func runDeltaDist(w *eventWriter, p deltaDistParams) {
	dx, err1 := parseHex16(p.Dx)
	dy, err2 := parseHex16(p.Dy)
	if err1 != nil || err2 != nil {
		fatalf(w, "delta-dist 参数必须是 1-4 位十六进制")
	}
	if p.Rounds < 1 || p.Rounds > 12 {
		fatalf(w, "rounds 必须在 1..12")
	}
	if p.TopK <= 0 {
		p.TopK = 64
	}
	if p.Threshold <= 0 {
		p.Threshold = 10
	}
	t0 := time.Now()
	w.emit(map[string]any{"type": "stage", "name": "sample"})
	w.emit(map[string]any{"type": "stage", "name": "count"})
	rows := dl.DeltaDist(dx, dy, p.Rounds, p.TopK, p.Threshold, w.progress())
	out := make([]map[string]any, len(rows))
	for i, r := range rows {
		out[i] = map[string]any{"delta": hex32(r.Delta), "count": r.Count, "prob": r.Prob}
	}
	w.emit(map[string]any{"type": "result", "rows": out, "elapsed_sec": time.Since(t0).Seconds()})
}

// ---------- lin-corr ----------

type linCorrParams struct {
	Mus    []string `json:"mus"` // hex8 打包列表
	Lam    string   `json:"lam"` // hex8
	Rounds int      `json:"rounds"`
}

func runLinCorr(w *eventWriter, p linCorrParams) {
	if len(p.Mus) == 0 || len(p.Mus) > 256 {
		fatalf(w, "mus 数量须在 1..256")
	}
	lam, err := parseHex32(p.Lam)
	if err != nil {
		fatalf(w, "lam 必须是 1-8 位十六进制")
	}
	mus, err := parseHex32List(p.Mus)
	if err != nil {
		fatalf(w, "mus 含非法 hex8")
	}
	if p.Rounds < 1 || p.Rounds > 12 {
		fatalf(w, "rounds 必须在 1..12")
	}
	t0 := time.Now()
	w.emit(map[string]any{"type": "stage", "name": "scan"})
	rows := dl.LinCorr(mus, lam, p.Rounds, w.progress())
	out := make([]map[string]any, len(rows))
	for i, r := range rows {
		out[i] = map[string]any{"mu": hex32(r.Mu), "q": r.Q}
	}
	w.emit(map[string]any{"type": "result", "rows": out, "elapsed_sec": time.Since(t0).Seconds()})
}

// ---------- mask-scan ----------

type maskScanParams struct {
	Dx     string   `json:"dx"`
	Dy     string   `json:"dy"`
	Rounds int      `json:"rounds"`
	Extra  []string `json:"extra"` // 额外掩码 hex8，≤256
}

func runMaskScan(w *eventWriter, p maskScanParams) {
	dx, err1 := parseHex16(p.Dx)
	dy, err2 := parseHex16(p.Dy)
	if err1 != nil || err2 != nil {
		fatalf(w, "mask-scan 参数必须是 1-4 位十六进制")
	}
	if p.Rounds < 1 || p.Rounds > 12 {
		fatalf(w, "rounds 必须在 1..12")
	}
	if len(p.Extra) > 256 {
		fatalf(w, "extra 掩码最多 256 个")
	}
	extra, err := parseHex32List(p.Extra)
	if err != nil {
		fatalf(w, "extra 含非法 hex8")
	}
	t0 := time.Now()
	w.emit(map[string]any{"type": "stage", "name": "scan"})
	singles, pairs, extras := dl.MaskScan(dx, dy, p.Rounds, extra, w.progress())
	dl.SortByAbsDesc(singles)
	dl.SortByAbsDesc(pairs)
	dl.SortByAbsDesc(extras)
	mk := func(rows []dl.MaskRow) []map[string]any {
		out := make([]map[string]any, len(rows))
		for i, r := range rows {
			out[i] = map[string]any{"mask": hex32(r.Mask), "c": r.C, "power2": power2(r.C)}
		}
		return out
	}
	w.emit(map[string]any{"type": "result",
		"singles": mk(singles), "pairs": mk(pairs), "extras": mk(extras),
		"elapsed_sec": time.Since(t0).Seconds()})
}

// ---------- three-cut ----------

type pairIdx struct{ di, mi int }

func threeCutCombos(deltas, mus []uint32) []pairIdx {
	out := make([]pairIdx, 0, len(deltas)*len(mus))
	for di := range deltas {
		for mi := range mus {
			out = append(out, pairIdx{di, mi})
		}
	}
	return out
}

type threeCutParams struct {
	Dx     string   `json:"dx"` // Δ_in hex4
	Dy     string   `json:"dy"`
	Lam    string   `json:"lam"` // λ_out hex8 打包
	R1     int      `json:"r1"`
	Rm     int      `json:"rm"`
	R2     int      `json:"r2"`
	Deltas []string `json:"deltas"` // hex8 打包；空则自动 DeltaDist top64
	Mus    []string `json:"mus"`    // hex8 打包；必填非空
	Mode   string   `json:"mode"`   // keyless（默认）| keyed
	N      int      `json:"n"`
	Seed   uint64   `json:"seed"`
	TopK   int      `json:"topK"` // keyed 时按 keyless |c| 预选的对数，默认 10
}

type threeCutRow struct {
	Delta string  `json:"delta"`
	Mu    string  `json:"mu"`
	P     float64 `json:"p"`
	B     float64 `json:"b"`
	Q     float64 `json:"q"`
	C     float64 `json:"c"` // p·b·q²
}

func runThreeCut(w *eventWriter, p threeCutParams) {
	dx, err1 := parseHex16(p.Dx)
	dy, err2 := parseHex16(p.Dy)
	if err1 != nil || err2 != nil {
		fatalf(w, "three-cut 输入差分必须是 1-4 位十六进制")
	}
	lam, err := parseHex32(p.Lam)
	if err != nil {
		fatalf(w, "lam 必须是 1-8 位十六进制")
	}
	if p.R1 < 1 || p.Rm < 1 || p.R2 < 1 || p.R1+p.Rm+p.R2 > 12 {
		fatalf(w, "r1/rm/r2 必须 ≥1 且总和 ≤12")
	}
	if len(p.Mus) == 0 || len(p.Mus) > 256 {
		fatalf(w, "mus 必填且 ≤256 个")
	}
	mus, err := parseHex32List(p.Mus)
	if err != nil {
		fatalf(w, "mus 含非法 hex8")
	}
	if p.Mode == "" {
		p.Mode = "keyless"
	}
	if p.Mode != "keyless" && p.Mode != "keyed" {
		fatalf(w, "mode 必须是 keyless 或 keyed")
	}
	if p.N <= 0 {
		p.N = 100
	}
	if p.Seed == 0 {
		p.Seed = defaultSeed
	}
	if p.TopK <= 0 {
		p.TopK = 10
	}
	t0 := time.Now()
	total := p.R1 + p.Rm + p.R2

	// 阶段 p：δ 与其精确概率
	w.emit(map[string]any{"type": "stage", "name": "p"})
	var deltas []uint32
	var pRows []dl.DeltaRow
	if len(p.Deltas) > 0 {
		ds, err := parseHex32List(p.Deltas)
		if err != nil {
			fatalf(w, "deltas 含非法 hex8")
		}
		deltas = ds
		pRows = dl.DeltaCount(dx, dy, p.R1, ds, w.progress())
	} else {
		pRows = dl.DeltaDist(dx, dy, p.R1, 64, 10, w.progress())
		deltas = make([]uint32, len(pRows))
		for i, r := range pRows {
			deltas[i] = r.Delta
		}
	}
	prob := make(map[uint32]float64, len(pRows))
	for _, r := range pRows {
		prob[r.Delta] = r.Prob
	}

	// 阶段 q：μ → λ 相关系
	w.emit(map[string]any{"type": "stage", "name": "q"})
	qRows := dl.LinCorr(mus, lam, p.R2, w.progress())
	qval := make(map[uint32]float64, len(qRows))
	for _, r := range qRows {
		qval[r.Mu] = r.Q
	}

	// 阶段 b：每个 (δ,μ) 的中段 keyless 相关度（去重后并行）
	w.emit(map[string]any{"type": "stage", "name": "b"})
	combos := threeCutCombos(deltas, mus)
	bVal := make([]float64, len(combos))
	{
		sem := make(chan struct{}, clampJobs(0))
		var wg sync.WaitGroup
		var mu sync.Mutex
		done := 0
		for ci := range combos {
			wg.Add(1)
			sem <- struct{}{}
			go func(ci int) {
				defer wg.Done()
				defer func() { <-sem }()
				dlx, dly := dl.Unpack(deltas[combos[ci].di])
				mx, my := dl.Unpack(mus[combos[ci].mi])
				b := speck.DlCorrelationKeyless(dlx, dly, mx, my, p.Rm)
				mu.Lock()
				bVal[ci] = b
				done++
				w.emit(map[string]any{"type": "progress", "done": done, "total": len(combos)})
				mu.Unlock()
			}(ci)
		}
		wg.Wait()
	}
	rows := make([]threeCutRow, len(combos))
	for ci, cb := range combos {
		pp := prob[deltas[cb.di]]
		q := qval[mus[cb.mi]]
		rows[ci] = threeCutRow{
			Delta: hex32(deltas[cb.di]), Mu: hex32(mus[cb.mi]),
			P: pp, B: bVal[ci], Q: q, C: pp * bVal[ci] * q * q,
		}
	}

	// 阶段 c_total：整段 keyless 真值
	w.emit(map[string]any{"type": "stage", "name": "c_total"})
	lamX, lamY := dl.Unpack(lam)
	cTotal := speck.DlCorrelationKeyless(dx, dy, lamX, lamY, total)

	result := map[string]any{
		"c_total_keyless": cTotal, "power2": power2(cTotal),
		"rows": rows, "elapsed_sec": time.Since(t0).Seconds(),
	}

	// 阶段 keyed：按 |c| 预选 topK 对，只对这些对跑 keyed b；再跑 keyed C_total。
	if p.Mode == "keyed" {
		w.emit(map[string]any{"type": "stage", "name": "keyed"})
		order := make([]int, len(rows))
		for i := range order {
			order[i] = i
		}
		sort.Slice(order, func(a, b int) bool {
			ca, cb := math.Abs(rows[order[a]].C), math.Abs(rows[order[b]].C)
			return ca > cb
		})
		if len(order) > p.TopK {
			order = order[:p.TopK]
		}
		keys := keygen.Keys22(p.N, p.Seed)
		type keyAgg struct {
			delta, mu string
			sum, sumSq float64
			cnt       int
		}
		aggs := make([]keyAgg, len(order))
		for oi, ri := range order {
			aggs[oi].delta, aggs[oi].mu = rows[ri].Delta, rows[ri].Mu
		}
		sem := make(chan struct{}, clampJobs(0))
		var wg sync.WaitGroup
		var mu sync.Mutex
		done := 0
		tasks := len(order) * p.N
		for oi, ri := range order {
			for ki := 0; ki < p.N; ki++ {
				wg.Add(1)
				sem <- struct{}{}
				go func(oi, ri, ki int) {
					defer wg.Done()
					defer func() { <-sem }()
					dlx, dly := dl.Unpack(deltas[combos[ri].di])
					mx, my := dl.Unpack(mus[combos[ri].mi])
					c := speck.DlCorrelationFull(keys[ki], dlx, dly, mx, my, p.Rm)
					mu.Lock()
					aggs[oi].sum += c
					aggs[oi].sumSq += c * c
					aggs[oi].cnt++
					done++
					if done%25 == 0 || done == tasks {
						w.emit(map[string]any{"type": "progress", "done": done, "total": tasks})
					}
					mu.Unlock()
				}(oi, ri, ki)
			}
		}
		wg.Wait()
		outKey := make([]map[string]any, len(aggs))
		for i, a := range aggs {
			mean := a.sum / float64(a.cnt)
			std := math.Sqrt(a.sumSq/float64(a.cnt) - mean*mean)
			ri := order[i]
			outKey[i] = map[string]any{
				"delta": a.delta, "mu": a.mu,
				"b_mean": mean, "b_std": std,
				"c_keyed": rows[ri].P * mean * rows[ri].Q * rows[ri].Q,
			}
		}
		// keyed C_total（整段，逐 key 全枚举）
		corrs := make([]float64, p.N)
		for i := range keys {
			wg.Add(1)
			sem <- struct{}{}
			go func(i int) {
				defer wg.Done()
				defer func() { <-sem }()
				c := speck.DlCorrelationFull(keys[i], dx, dy, lamX, lamY, total)
				mu.Lock()
				corrs[i] = c
				w.emit(map[string]any{"type": "key_done", "i": i, "corr": c})
				mu.Unlock()
			}(i)
		}
		wg.Wait()
		mean, std := speck.MeanStd(corrs)
		result["keyed"] = map[string]any{
			"n": p.N, "seed": p.Seed,
			"c_total_mean": mean, "power2": power2(mean), "std": std,
			"top_rows": outKey,
		}
	}
	result["type"] = "result"
	w.emit(result)
}
```

（`main` 函数在 Step 4 追加；`io` import 在 Step 4 的 main 里用到，此处已一并列入。）

- [ ] **Step 4: main 函数与子命令分发（追加到 main.go 末尾）**

```go
func main() {
	w := &eventWriter{enc: json.NewEncoder(os.Stdout)}
	if len(os.Args) != 2 {
		fatalf(w, "用法: engine <subcommand>，参数经 stdin 传 JSON")
	}
	var run func(*eventWriter, json.RawMessage)
	switch os.Args[1] {
	case "correlate":
		run = func(w *eventWriter, raw json.RawMessage) {
			var p correlateParams
			if err := json.Unmarshal(raw, &p); err != nil {
				fatalf(w, "参数 JSON 解析失败: %v", err)
			}
			runCorrelate(w, p)
		}
	case "delta-dist":
		run = func(w *eventWriter, raw json.RawMessage) {
			var p deltaDistParams
			if err := json.Unmarshal(raw, &p); err != nil {
				fatalf(w, "参数 JSON 解析失败: %v", err)
			}
			runDeltaDist(w, p)
		}
	case "lin-corr":
		run = func(w *eventWriter, raw json.RawMessage) {
			var p linCorrParams
			if err := json.Unmarshal(raw, &p); err != nil {
				fatalf(w, "参数 JSON 解析失败: %v", err)
			}
			runLinCorr(w, p)
		}
	case "mask-scan":
		run = func(w *eventWriter, raw json.RawMessage) {
			var p maskScanParams
			if err := json.Unmarshal(raw, &p); err != nil {
				fatalf(w, "参数 JSON 解析失败: %v", err)
			}
			runMaskScan(w, p)
		}
	case "three-cut":
		run = func(w *eventWriter, raw json.RawMessage) {
			var p threeCutParams
			if err := json.Unmarshal(raw, &p); err != nil {
				fatalf(w, "参数 JSON 解析失败: %v", err)
			}
			runThreeCut(w, p)
		}
	default:
		fatalf(w, "未知子命令 %q", os.Args[1])
	}
	raw, err := io.ReadAll(os.Stdin)
	if err != nil {
		fatalf(w, "读 stdin 失败: %v", err)
	}
	run(w, raw)
}
```

import 需补 `"io"`；`run` 变量类型统一为 `func(*eventWriter, json.RawMessage)`。

- [ ] **Step 5: 测试 + 构建**

Run: `go test ./... && ./build.sh`
Expected: 全部测试 PASS；`bin/engine` 生成。

手工冒烟（1 轮 keyless，约 15-25 s）:

```bash
echo '{"dx":"0000","dy":"0000","mx":"0001","my":"0000","rounds":1}' | ./bin/engine correlate
```

Expected: 最后一行 `{"type":"result",...,"corr":1,...}`（Δ=0 ⇒ C=1）。

```bash
echo '{"dx":"0211","dy":"0a04","mus":["00020000"],"lam":"60207020","rounds":2}' | ./bin/engine lin-corr
```

Expected: q = 0.5 精确（F–I top 对 μ=0000/0002，r₂=2；研究侧 lin_fixout 的 0.503906 为 2^12 抽样估计，与精确值 0.5 差 0.29σ，一致）。

- [ ] **Step 6: Commit**

先建 `backend/engine/.gitignore`（内容一行：`bin/`），再提交：

```bash
cd /home/asuka/CryptoPlatform && git add backend/engine/cmd/ backend/engine/.gitignore
git commit -m "feat(engine): engine CLI——correlate/delta-dist/lin-corr/mask-scan/three-cut 五子命令"
```

---

### Task 4: Python runner 封装

**Files:**
- Create: `backend/app/services/dl_engine/__init__.py`（空文件）
- Create: `backend/app/services/dl_engine/runner.py`
- Test: `backend/tests/test_dl_engine_runner.py`

- [ ] **Step 1: 写失败测试**

`backend/tests/test_dl_engine_runner.py`:

```python
# backend/tests/test_dl_engine_runner.py
"""runner：子进程封装的 NDJSON 协议解析 / 错误传播 / 缺二进制引导。"""
import json
import os
import stat
import textwrap

import pytest

from app.services.dl_engine import runner


@pytest.fixture
def stub_engine(tmp_path, monkeypatch):
    """生成一个假 engine 脚本：按 params 分支输出事件流。"""
    stub = tmp_path / "engine"
    stub.write_text(
        "#!/usr/bin/env python3\n"
        + textwrap.dedent(
            """
            import json, sys
            params = json.loads(sys.stdin.readline())
            if params.get("boom"):
                print(json.dumps({"type": "error", "message": "炸了"}), flush=True)
                sys.exit(1)
            if params.get("crash"):
                print("panic: boom", file=sys.stderr)
                sys.exit(2)
            print(json.dumps({"type": "progress", "done": 1, "total": 2}), flush=True)
            print(json.dumps({"type": "result", "corr": 0.5}), flush=True)
            """
        ).strip()
    )
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("CRYPT_ENGINE_BIN", str(stub))
    return stub


def test_happy_path_forwards_events_and_returns_result(stub_engine):
    events = []
    res = runner.run_engine("correlate", {"dx": "0211"}, on_event=events.append)
    assert res["corr"] == 0.5
    assert events[0]["type"] == "progress"
    assert events[-1]["type"] == "result"


def test_error_event_raises_engine_error(stub_engine):
    with pytest.raises(runner.EngineError, match="炸了"):
        runner.run_engine("correlate", {"boom": True})


def test_nonzero_exit_without_error_event_raises_with_stderr(stub_engine):
    with pytest.raises(runner.EngineError, match="panic: boom"):
        runner.run_engine("correlate", {"crash": True})


def test_missing_binary_raises_not_built(tmp_path, monkeypatch):
    monkeypatch.setenv("CRYPT_ENGINE_BIN", str(tmp_path / "nope"))
    with pytest.raises(runner.EngineNotBuiltError, match="build.sh"):
        runner.run_engine("correlate", {})
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && python -m pytest tests/test_dl_engine_runner.py -q`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 实现 runner.py**

`backend/app/services/dl_engine/runner.py`:

```python
# backend/app/services/dl_engine/runner.py
"""Go 计算引擎子进程封装。

协议（backend/engine/cmd/engine/main.go 的注释是唯一权威）：
  参数经 stdin 传一行 JSON；stdout 逐行 NDJSON：
    {"type":"stage","name":...} / {"type":"progress","done":n,"total":m}
    {"type":"key_done",...} / {"type":"result",...}（最后一条）
    {"type":"error","message":...}（随后退出码 1）
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any, Callable, Dict, Optional

_DEFAULT_BIN = Path(__file__).resolve().parents[3] / "engine" / "bin" / "engine"
_STDERR_TAIL = 2048


class EngineError(RuntimeError):
    """引擎执行失败（error 事件 / 非零退出 / 输出无 result）。"""


class EngineNotBuiltError(EngineError):
    """引擎二进制不存在——需要先构建。"""


def engine_bin() -> str:
    return os.environ.get("CRYPT_ENGINE_BIN") or str(_DEFAULT_BIN)


def engine_available() -> bool:
    return os.access(engine_bin(), os.X_OK)


def run_engine(subcommand: str, params: Dict[str, Any],
               on_event: Optional[Callable[[Dict[str, Any]], None]] = None,
               timeout_s: Optional[float] = None) -> Dict[str, Any]:
    """同步跑一个引擎子命令，返回 result 事件的负载。"""
    bin_path = engine_bin()
    if not os.access(bin_path, os.X_OK):
        raise EngineNotBuiltError(
            f"计算引擎未构建（{bin_path} 不存在）：请在 backend/engine/ 下执行 ./build.sh")

    proc = subprocess.Popen(
        [bin_path, subcommand],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True)
    try:
        assert proc.stdin is not None
        proc.stdin.write(json.dumps(params) + "\n")
        proc.stdin.close()

        result: Optional[Dict[str, Any]] = None
        assert proc.stdout is not None
        for line in proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                evt = json.loads(line)
            except json.JSONDecodeError:
                continue  # 引擎的非 JSON 输出一律忽略
            if on_event is not None:
                on_event(evt)
            etype = evt.get("type")
            if etype == "result":
                result = evt
            elif etype == "error":
                proc.kill()
                raise EngineError(str(evt.get("message", "引擎错误")))
        rc = proc.wait(timeout=timeout_s)
    finally:
        if proc.poll() is None:
            proc.kill()
        stderr_tail = (proc.stderr.read()[-_STDERR_TAIL:] if proc.stderr else "")

    if rc != 0:
        raise EngineError(f"引擎退出码 {rc}：{stderr_tail or '（无 stderr）'}")
    if result is None:
        raise EngineError(f"引擎未输出 result 事件：{stderr_tail or '（无 stderr）'}")
    return result
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/test_dl_engine_runner.py -q`
Expected: 4 个 PASS

- [ ] **Step 5: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add backend/app/services/dl_engine/ backend/tests/test_dl_engine_runner.py
git commit -m "feat(dl-research): 引擎 runner——子进程封装与 NDJSON 协议解析"
```

---

### Task 5: 作业表泛化（job_registry）

**Files:**
- Create: `backend/app/services/job_registry.py`
- Modify: `backend/app/services/dl_decomposition/jobs.py`（改为兼容 re-export）
- Modify: `backend/app/api/dl_decomp_router.py:14`（import 改指向 job_registry）

- [ ] **Step 1: 创建 job_registry.py**

内容 = 现有 `dl_decomposition/jobs.py` 全文（先 Read 再复制），仅改模块 docstring:

```python
# backend/app/services/job_registry.py
"""进程内作业表（DL 分解与 DL 研究共用，刻意保持最小）。

- 同时只允许 1 个重计算作业（引擎/穷举吃满 CPU，并发没有收益）
- 结果留在内存，进程重启即丢（设计文档 §7 列为已知限制）
"""
```

其余 `BusyError` / `_JOBS` / `_LOCK` / `_SEM` / `reset` / `get` / `_set` / `start` 逐字保留。

- [ ] **Step 2: dl_decomposition/jobs.py 改为 re-export shim**

```python
# backend/app/services/dl_decomposition/jobs.py
"""兼容层：作业表已泛化到 services.job_registry，旧导入路径保持可用。"""
from services.job_registry import (  # noqa: F401
    BusyError,
    get,
    reset,
    start,
)
```

- [ ] **Step 3: dl_decomp_router.py 换 import**

第 14 行 `from services.dl_decomposition import jobs` 改为 `from services import job_registry as jobs`（router 内其余用法不变）。

- [ ] **Step 4: 回归测试**

Run: `cd backend && python -m pytest tests/test_dl_decomp_jobs.py tests/test_dl_decomp_api.py -q`
Expected: 全部 PASS（旧测试经 shim 走新表）

- [ ] **Step 5: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add backend/app/services/job_registry.py backend/app/services/dl_decomposition/jobs.py backend/app/api/dl_decomp_router.py
git commit -m "refactor(dl-research): 作业表泛化为 job_registry，DL 分解走兼容 re-export"
```

---

### Task 6: 文献基线数据 + dl_research_router

**Files:**
- Create: `backend/app/data/dl_baselines.json`
- Create: `backend/app/api/dl_research_router.py`
- Modify: `backend/app/api/main_router.py`（注册 + import）
- Test: `backend/tests/test_dl_research_api.py`

- [ ] **Step 1: 写基线 JSON**

`backend/app/data/dl_baselines.json`（数值出处：区分器改进成果汇总 §1–§2、SPECK32区分器文献综述）:

```json
{
  "cipher": "Speck-32",
  "note": "文献基线与我方已发表配置。value_power2 为相关度绝对值的 log2；keyed 均为 100 随机 master key 精确均值口径（Niu 明写 100；Bellini 未写明）。",
  "entries": [
    {
      "rounds": 8,
      "kind": "literature",
      "source": "Lv–Jin–Cui (LJC)",
      "config": {"dx": "0040", "dy": "0000", "mx": "7020", "my": "6020"},
      "value_power2": -5.4865,
      "note": "文献最强 8 轮 DL"
    },
    {
      "rounds": 8,
      "kind": "ours",
      "source": "我方（100-key 均值，seed=20261008）",
      "config": {"dx": "2800", "dy": "0010", "mx": "5820", "my": "4020"},
      "value_power2": -4.8916,
      "note": "对 LJC 1.51×，99/100 key 更好；换掩码本身 +1.61×"
    },
    {
      "rounds": 8,
      "kind": "calibration",
      "source": "Niu CRYPTO 2022 Table 7",
      "config": {"dx": "0211", "dy": "0a04", "mx": "0008", "my": "0008"},
      "value_power2": -6.8945,
      "note": "校准参照：我方管线复现 Niu 实验值 2^-6.87（1.017×）"
    },
    {
      "rounds": 9,
      "kind": "literature",
      "source": "Bellini et al.",
      "config": {"dx": null, "dy": null, "mx": null, "my": null},
      "value_power2": -7.30,
      "note": "文献最强 9 轮；配置未在我们的综述中转录全（Bellini 未写明 key 数）"
    },
    {
      "rounds": 9,
      "kind": "ours",
      "source": "我方（100-key 均值）",
      "config": {"dx": "2800", "dy": "0010", "mx": "5820", "my": "4020"},
      "value_power2": -7.5748,
      "note": "对 Bellini 0.804×（落后约 20%）"
    },
    {
      "rounds": 10,
      "kind": "literature",
      "source": "Lv–Jin–Cui",
      "config": {"dx": "0211", "dy": "0a04", "mx": "5820", "my": "4020"},
      "value_power2": -11.58,
      "note": "文献最强 10 轮"
    },
    {
      "rounds": 10,
      "kind": "ours",
      "source": "我方（100-key 均值）",
      "config": {"dx": "0211", "dy": "0a04", "mx": "7020", "my": "6020"},
      "value_power2": -11.5504,
      "note": "直比 1.021×；扣管线校准 0.912×（两个数都要看）"
    },
    {
      "rounds": 11,
      "kind": "literature",
      "source": "Gong ASIACRYPT 2025（沙漏重分解）",
      "config": {"dx": null, "dy": null, "mx": null, "my": null},
      "value_power2": -15.83,
      "note": "11 轮，4R LC ε=2^-4 口径"
    },
    {
      "rounds": 11,
      "kind": "ours",
      "source": "我方三切 F–I（100-key C11）",
      "config": {"dx": "0211", "dy": "0a04", "mx": "7020", "my": "6020"},
      "value_power2": -19.294,
      "note": "3+6+2 切分；top10 聚合 Σ=2^-20.193（同号，53.6%）"
    }
  ]
}
```

- [ ] **Step 2: 写失败测试**

`backend/tests/test_dl_research_api.py`:

```python
# backend/tests/test_dl_research_api.py
"""/dl-research/*：参数校验、作业启动/查询、基线端点。引擎被 stub 掉（不依赖 Go）。"""
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import job_registry

client = TestClient(app)


@pytest.fixture(autouse=True)
def _clean_jobs():
    job_registry.reset()
    yield
    job_registry.reset()


def _wait_done(job_id, timeout=10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        st = client.get(f"/dl-research/jobs/{job_id}").json()
        if st["status"] in ("done", "error"):
            return st
        time.sleep(0.05)
    raise AssertionError("作业超时未完成")


def test_baselines_endpoint_shape():
    res = client.get("/dl-research/baselines")
    assert res.status_code == 200
    body = res.json()
    assert body["cipher"] == "Speck-32"
    kinds = {e["kind"] for e in body["entries"]}
    assert {"literature", "ours", "calibration"} <= kinds
    for e in body["entries"]:
        assert set(e) >= {"rounds", "kind", "source", "value_power2"}
        assert e["rounds"] in (8, 9, 10, 11)


def test_correlate_rejects_bad_hex():
    res = client.post("/dl-research/correlate", json={
        "inputDiff": {"x": "zz", "y": "0a04"},
        "mask": {"x": "0008", "y": "0008"}, "rounds": 8})
    assert res.status_code == 400


def test_correlate_rejects_bad_rounds():
    res = client.post("/dl-research/correlate", json={
        "inputDiff": {"x": "0211", "y": "0a04"},
        "mask": {"x": "0008", "y": "0008"}, "rounds": 13})
    assert res.status_code == 400


def test_correlate_rejects_bad_mode():
    res = client.post("/dl-research/correlate", json={
        "inputDiff": {"x": "0211", "y": "0a04"},
        "mask": {"x": "0008", "y": "0008"}, "rounds": 8, "mode": "fast"})
    assert res.status_code == 400


def test_three_cut_rejects_combo_over_500(monkeypatch):
    # 各列表 ≤256（不触发明细校验），但组合 100×100=10000 > 500
    res = client.post("/dl-research/three-cut", json={
        "inputDiff": {"x": "0211", "y": "0a04"},
        "lam": "60207020", "r1": 3, "rm": 6, "r2": 2,
        "mus": [f"{i:08x}" for i in range(100)],
        "deltas": [f"{i:08x}" for i in range(100)]})
    assert res.status_code == 400
    assert "500" in res.json()["detail"]


def test_correlate_job_roundtrip(monkeypatch):
    from app.api import dl_research_router as router

    def fake_run(subcommand, params, on_event=None, timeout_s=None):
        if on_event:
            on_event({"type": "progress", "done": 1, "total": 2})
        return {"type": "result", "corr": 0.25, "power2": "2^-2.0"}

    monkeypatch.setattr(router, "run_engine", fake_run)
    res = client.post("/dl-research/correlate", json={
        "inputDiff": {"x": "2800", "y": "0010"},
        "mask": {"x": "5820", "y": "4020"},
        "rounds": 8, "mode": "keyed", "n": 100})
    assert res.status_code == 200
    st = _wait_done(res.json()["job_id"])
    assert st["status"] == "done"
    assert st["result"]["corr"] == 0.25


def test_job_not_found():
    assert client.get("/dl-research/jobs/nope").status_code == 404
```

- [ ] **Step 3: 运行确认失败**

Run: `cd backend && python -m pytest tests/test_dl_research_api.py -q`
Expected: FAIL（路由不存在，404）

- [ ] **Step 4: 实现 dl_research_router.py**

`backend/app/api/dl_research_router.py`:

```python
# backend/app/api/dl_research_router.py
"""DL 区分器研究：引擎作业（correlate/mask-scan/three-cut/delta-dist/lin-corr）+ 文献基线。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, Body, HTTPException

from services import job_registry as jobs
from services.dl_engine.runner import run_engine
from .dl_decomp_router import _parse_hex4

router = APIRouter(tags=["dl-research"])

_BASELINES_PATH = Path(__file__).resolve().parents[1] / "data" / "dl_baselines.json"
MAX_COMBOS = 500
MAX_N_KEYS = 1000
_HEX8_LEN = 8


def _parse_hex8_list(values: Any, field: str, required: bool) -> list[str]:
    if values is None:
        if required:
            raise HTTPException(status_code=400, detail=f"{field} 必填")
        return []
    if not isinstance(values, list) or not values:
        raise HTTPException(status_code=400, detail=f"{field} 必须是非空列表")
    if len(values) > 256:
        raise HTTPException(status_code=400, detail=f"{field} 最多 256 个")
    out = []
    for v in values:
        if not isinstance(v, str) or len(v) > _HEX8_LEN or not all(c in "0123456789abcdefABCDEF" for c in v):
            raise HTTPException(status_code=400, detail=f"{field} 含非法 hex8：{v!r}")
        out.append(v)
    return out


def _parse_rounds(value: Any, lo: int = 1, hi: int = 12) -> int:
    if not isinstance(value, int) or not (lo <= value <= hi):
        raise HTTPException(status_code=400, detail=f"rounds 必须是 {lo}..{hi} 的整数")
    return value


def _start_job(subcommand: str, params: Dict[str, Any]) -> Dict[str, str]:
    def runner_cb(progress_cb):
        def on_event(evt: Dict[str, Any]) -> None:
            if evt.get("type") == "progress":
                done, total = evt.get("done", 0), evt.get("total", 1)
                progress_cb(done, total)

        return run_engine(subcommand, params, on_event=on_event)

    try:
        job_id = jobs.start(runner_cb, {"subcommand": subcommand, **params})
    except jobs.BusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"job_id": job_id}


@router.get("/dl-research/baselines")
async def get_baselines():
    with open(_BASELINES_PATH, encoding="utf-8") as f:
        return json.load(f)


@router.get("/dl-research/jobs/{job_id}")
async def get_job(job_id: str):
    st = jobs.get(job_id)
    if st is None:
        raise HTTPException(status_code=404, detail="作业不存在或已随进程重启丢失")
    return {"status": st["status"], "progress": st["progress"],
            "result": st["result"], "error": st["error"]}


@router.post("/dl-research/correlate")
async def start_correlate(payload: dict = Body(...)):
    diff = payload.get("inputDiff") or {}
    mask = payload.get("mask") or {}
    dx = _parse_hex4(diff.get("x"), "inputDiff.x")
    dy = _parse_hex4(diff.get("y"), "inputDiff.y")
    mx = _parse_hex4(mask.get("x"), "mask.x")
    my = _parse_hex4(mask.get("y"), "mask.y")
    rounds = _parse_rounds(payload.get("rounds"))
    mode = payload.get("mode", "keyless")
    if mode not in ("keyless", "keyed"):
        raise HTTPException(status_code=400, detail="mode 必须是 keyless 或 keyed")
    n = payload.get("n", 100)
    if not isinstance(n, int) or not (1 <= n <= MAX_N_KEYS):
        raise HTTPException(status_code=400, detail=f"n 必须是 1..{MAX_N_KEYS} 的整数")
    params = {"dx": f"{dx:04x}", "dy": f"{dy:04x}", "mx": f"{mx:04x}", "my": f"{my:04x}",
              "rounds": rounds, "mode": mode, "n": n}
    if payload.get("seed"):
        params["seed"] = payload["seed"]
    return _start_job("correlate", params)


@router.post("/dl-research/delta-dist")
async def start_delta_dist(payload: dict = Body(...)):
    diff = payload.get("inputDiff") or {}
    dx = _parse_hex4(diff.get("x"), "inputDiff.x")
    dy = _parse_hex4(diff.get("y"), "inputDiff.y")
    rounds = _parse_rounds(payload.get("rounds"))
    params: Dict[str, Any] = {"dx": f"{dx:04x}", "dy": f"{dy:04x}", "rounds": rounds}
    if payload.get("topk"):
        params["topk"] = payload["topk"]
    if payload.get("threshold"):
        params["threshold"] = payload["threshold"]
    return _start_job("delta-dist", params)


@router.post("/dl-research/lin-corr")
async def start_lin_corr(payload: dict = Body(...)):
    mus = _parse_hex8_list(payload.get("mus"), "mus", required=True)
    lam = payload.get("lam")
    if not isinstance(lam, str) or len(lam) > _HEX8_LEN or not all(c in "0123456789abcdefABCDEF" for c in lam):
        raise HTTPException(status_code=400, detail="lam 必须是 1-8 位十六进制字符串")
    rounds = _parse_rounds(payload.get("rounds"))
    return _start_job("lin-corr", {"mus": mus, "lam": lam, "rounds": rounds})


@router.post("/dl-research/mask-scan")
async def start_mask_scan(payload: dict = Body(...)):
    diff = payload.get("inputDiff") or {}
    dx = _parse_hex4(diff.get("x"), "inputDiff.x")
    dy = _parse_hex4(diff.get("y"), "inputDiff.y")
    rounds = _parse_rounds(payload.get("rounds"))
    extra = _parse_hex8_list(payload.get("extra"), "extra", required=False)
    return _start_job("mask-scan", {"dx": f"{dx:04x}", "dy": f"{dy:04x}",
                                     "rounds": rounds, "extra": extra})


@router.post("/dl-research/three-cut")
async def start_three_cut(payload: dict = Body(...)):
    diff = payload.get("inputDiff") or {}
    dx = _parse_hex4(diff.get("x"), "inputDiff.x")
    dy = _parse_hex4(diff.get("y"), "inputDiff.y")
    lam = payload.get("lam")
    if not isinstance(lam, str) or len(lam) > _HEX8_LEN or not all(c in "0123456789abcdefABCDEF" for c in lam):
        raise HTTPException(status_code=400, detail="lam 必须是 1-8 位十六进制字符串")
    r1, rm, r2 = payload.get("r1"), payload.get("rm"), payload.get("r2")
    for name, v in (("r1", r1), ("rm", rm), ("r2", r2)):
        if not isinstance(v, int) or v < 1:
            raise HTTPException(status_code=400, detail=f"{name} 必须是 ≥1 的整数")
    if r1 + rm + r2 > 12:
        raise HTTPException(status_code=400, detail="r1+rm+r2 不能超过 12")
    deltas = _parse_hex8_list(payload.get("deltas"), "deltas", required=False)
    mus = _parse_hex8_list(payload.get("mus"), "mus", required=True)
    if len(deltas) * len(mus) > MAX_COMBOS:
        raise HTTPException(
            status_code=400,
            detail=f"(δ×μ) 组合数 {len(deltas)}×{len(mus)} 超过上限 {MAX_COMBOS}")
    mode = payload.get("mode", "keyless")
    if mode not in ("keyless", "keyed"):
        raise HTTPException(status_code=400, detail="mode 必须是 keyless 或 keyed")
    params: Dict[str, Any] = {"dx": f"{dx:04x}", "dy": f"{dy:04x}", "lam": lam,
                              "r1": r1, "rm": rm, "r2": r2,
                              "deltas": deltas, "mus": mus, "mode": mode}
    if payload.get("topK"):
        params["topK"] = payload["topK"]
    return _start_job("three-cut", params)
```

`main_router.py` 增加注册：

```python
from . import diff_router, linear_router, fixed_router, dlct_router, sbox_router, roundfunc_router, dl_decomp_router, dl_research_router
# ...
api_router.include_router(dl_research_router.router)
```

- [ ] **Step 5: 运行测试确认通过**

Run: `python -m pytest tests/test_dl_research_api.py tests/test_dl_decomp_api.py -q`
Expected: 全部 PASS

- [ ] **Step 6: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add backend/app/data/dl_baselines.json backend/app/api/dl_research_router.py backend/app/api/main_router.py backend/tests/test_dl_research_api.py
git commit -m "feat(dl-research): /dl-research API——五类引擎作业 + 文献基线端点"
```

---

### Task 7: 引擎验收——研究基准逐位对拍

**Files:**
- Modify: `backend/pytest.ini`（注册 slow 标记）
- Create: `backend/tests/test_engine_acceptance.py`

- [ ] **Step 1: pytest.ini 注册标记**

`addopts` 行后加：

```ini
markers =
    slow: 引擎验收测试（全枚举，分钟级；需先 backend/engine/build.sh）
```

- [ ] **Step 2: 写验收测试（skipif 引擎未构建）**

`backend/tests/test_engine_acceptance.py`:

```python
# backend/tests/test_engine_acceptance.py
"""引擎对研究基准的逐位对拍（硬验收）。

锚点数值全部来自实验库笔记：
- 换差分路线能否更强 / 九轮差分线性分解 / 十轮差分线性区分器（keyless 真值）
- 区分器改进成果汇总 §1–§2（100-key 均值与校准）
- 十一轮三切拼接-多配置（C11 keyless、q 表）
- 掩码对差分线性相关度的影响（8 轮最优掩码 (0008,0008)）

全部为 slow：先 backend/engine/build.sh 再 `pytest -m slow`。
"""
import math

import pytest

from app.services.dl_engine import runner

requires_engine = pytest.mark.skipif(
    not runner.engine_available(), reason="引擎未构建：backend/engine/build.sh")


def log2abs(c: float) -> float:
    return math.log2(abs(c))


@requires_engine
@pytest.mark.slow
def test_keyless_8r_2800_0010_mask0008():
    res = runner.run_engine("correlate", {
        "dx": "2800", "dy": "0010", "mx": "0008", "my": "0008",
        "rounds": 8, "mode": "keyless"})
    assert log2abs(res["corr"]) == pytest.approx(-4.8276, abs=2e-3)


@requires_engine
@pytest.mark.slow
def test_keyless_9r_2800_0010_mask5820():
    res = runner.run_engine("correlate", {
        "dx": "2800", "dy": "0010", "mx": "5820", "my": "4020",
        "rounds": 9, "mode": "keyless"})
    assert log2abs(res["corr"]) == pytest.approx(-6.8295, abs=2e-3)


@requires_engine
@pytest.mark.slow
def test_keyless_10r_0211_0a04_mask7020():
    res = runner.run_engine("correlate", {
        "dx": "0211", "dy": "0a04", "mx": "7020", "my": "6020",
        "rounds": 10, "mode": "keyless"})
    assert log2abs(res["corr"]) == pytest.approx(-10.7868, abs=2e-3)


@requires_engine
@pytest.mark.slow
def test_keyed_100key_8r_mean():
    res = runner.run_engine("correlate", {
        "dx": "2800", "dy": "0010", "mx": "5820", "my": "4020",
        "rounds": 8, "mode": "keyed", "n": 100, "seed": 20261008})
    assert log2abs(res["mean"]) == pytest.approx(-4.8916, abs=1e-2)
    assert res["n"] == 100


@requires_engine
@pytest.mark.slow
def test_keyed_r3_keyindep_c1():
    """前史 keyindep C1：r=3 全枚举 8 key 逐位相同 0.968994141（key 无关）。"""
    res = runner.run_engine("correlate", {
        "dx": "8100", "dy": "8102", "mx": "0008", "my": "0008",
        "rounds": 3, "mode": "keyed", "n": 3})
    for k in res["keys"]:
        assert abs(k["corr"]) == pytest.approx(0.968994141, abs=1e-6)


@requires_engine
@pytest.mark.slow
def test_delta_dist_0211_r4_top_is_paper_trail():
    res = runner.run_engine("delta-dist", {
        "dx": "0211", "dy": "0a04", "rounds": 4, "topk": 5, "threshold": 10})
    top = res["rows"][0]
    assert top["delta"] == "81028100"  # δ=(8100,8102)：论文那条 trail
    assert top["prob"] == pytest.approx(2 ** -7, abs=1e-12)


@requires_engine
@pytest.mark.slow
def test_lin_corr_mu0002_lam7020_r2():
    res = runner.run_engine("lin-corr", {
        "mus": ["00020000"], "lam": "60207020", "rounds": 2})
    # 精确值 0.5；研究侧 lin_fixout 的 0.503906 是 2^12 抽样估计（差 0.29σ，一致）
    assert res["rows"][0]["q"] == pytest.approx(0.5, abs=1e-9)


@requires_engine
@pytest.mark.slow
def test_mask_scan_8r_best_pair_mask():
    res = runner.run_engine("mask-scan", {
        "dx": "0211", "dy": "0a04", "rounds": 8})
    best = res["pairs"][0]  # 已按 |C| 降序
    assert best["mask"] == "00080008"
    assert log2abs(best["c"]) == pytest.approx(-6.649, abs=2e-3)


@requires_engine
@pytest.mark.slow
def test_three_cut_consistency_and_c11():
    deltas = ["81028100"]
    mus = ["00020000"]
    res = runner.run_engine("three-cut", {
        "dx": "0211", "dy": "0a04", "lam": "60207020",
        "r1": 4, "rm": 5, "r2": 2, "deltas": deltas, "mus": mus,
        "mode": "keyless"})
    row = res["rows"][0]
    # p 精确（对拍 delta-dist 的 2^-7）
    assert row["p"] == pytest.approx(2 ** -7, abs=1e-12)
    # b 与 correlate 直算逐位一致（同一内核，只可能有 0 误差）
    direct = runner.run_engine("correlate", {
        "dx": "8100", "dy": "8102", "mx": "0000", "my": "0002",
        "rounds": 5, "mode": "keyless"})
    assert row["b"] == direct["corr"]
    assert row["c"] == pytest.approx(row["p"] * row["b"] * row["q"] ** 2, rel=1e-12)
    # C11 keyless（0211/0a04 + 7020/6020，11 轮）= 2^-16.7948
    assert log2abs(res["c_total_keyless"]) == pytest.approx(-16.7948, abs=2e-3)
```

- [ ] **Step 3: 构建引擎并运行验收**

```bash
cd backend/engine && ./build.sh && cd .. && python -m pytest tests/test_engine_acceptance.py -m slow -v
```

Expected: 9 个测试全部 PASS（总耗时约 20-25 分钟：keyed 100-key 约 8 分钟、mask-scan 约 5-10 分钟、其余各 1-3 分钟）。任何一个不过：数值差异定位 → 对照研究笔记核对口径（掩码字序、打包、keyless 定义）→ 修引擎 → 重跑，**不允许放宽断言容差**。

- [ ] **Step 4: 全量后端回归**

Run: `cd backend && python -m pytest -q -m "not slow"`
Expected: 全部 PASS（含既有 dl_decomp / dlct 等套件）

- [ ] **Step 5: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add backend/pytest.ini backend/tests/test_engine_acceptance.py
git commit -m "test(engine): 研究基准逐位对拍验收（8 项 slow 全过）"
```

---

### Task 8: 文档与收尾

**Files:**
- Modify: `CHANGELOG.md`（新增条目）

- [ ] **Step 1: CHANGELOG 追加**

```markdown
## 2026-10-24

### 新增：DL 区分器研究引擎与 API（Phase 2）

SPECK32 差分-线性研究计算整合进平台：Go 引擎（`backend/engine/`）+ `/dl-research/*` API。

- **Go 引擎**（`./build.sh` 构建 `bin/engine`）：`correlate`（keyless/keyed 全枚举精确相关度）、
  `delta-dist`（δ 分布精确计数）、`lin-corr`（μ→λ 线性相关）、`mask-scan`（Gram 一趟算全部
  weight≤2 掩码）、`three-cut`（p·b·q² 三切组装，keyed top-K 预选）。stdin JSON / stdout NDJSON。
- **口径**：keyed 默认 100 key、seed 20261008，与实验库 keycal 同批密钥可直接对拍；
  打包约定 packed=(y<<16)|x。
- **后端**：`services/dl_engine/runner.py` 子进程封装；作业表泛化 `job_registry`（DL 分解共用）；
  `/dl-research/{correlate,delta-dist,lin-corr,mask-scan,three-cut,jobs/{id},baselines}`。
- **验收**：`pytest -m slow` 对研究基准逐位对拍（8 轮 2^-4.8276、100-key 均值 2^-4.8916、
  δ=8100/8102 Pr=2^-7、q=0.503906、C11=2^-16.7948、最优掩码 (0008,0008) 2^-6.649 等 8 项）。
- **基线**：`app/data/dl_baselines.json` 内置文献（LJC/Bellini/Niu/Gong）与我方已发表配置。
```

- [ ] **Step 2: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add CHANGELOG.md && git commit -m "docs(changelog): Phase 2 DL 研究引擎与 API"
```
