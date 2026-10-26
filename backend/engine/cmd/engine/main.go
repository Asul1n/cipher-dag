// engine —— SPECK32 DL 研究计算引擎 CLI。
//
// 协议：参数从 stdin 读一行 JSON；stdout 逐行输出 NDJSON 事件（即时 flush）：
//
//	{"type":"stage","name":"p"|"q"|"b"|"c_total"|"keyed"|"scan"}   阶段切换
//	{"type":"group","stage":s,"index":i,"total":n,"label":"Δ_in …","detail":"…"}  当前来源对/候选组
//	{"type":"progress","done":n,"total":m}                          阶段内进度
//	{"type":"key_done","i":k,"corr":c}                              keyed 逐 key
//	{"type":"result", ...命令专属字段...}                            最后一条
//	{"type":"error","message":"..."} 后跟退出码 1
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
	"strings"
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

// progressGroup 把「多组各自的 chunk 进度」归一成整个阶段的进度。
// dl 包的回调按组内 chunk 片上报（done: 0..chunkTotal，通常是 16 片）；
// items 模式有多组时不能用候选数做偏移（会把 chunk 数当候选数，导致进度倒退/超 100%）。
type progressGroup struct {
	groups     int
	base       int
	chunkTotal int
	emit       func(done, total int)
}

func newProgressGroup(groups int, emit func(done, total int)) *progressGroup {
	if groups < 1 {
		groups = 1
	}
	if emit == nil {
		emit = func(int, int) {}
	}
	return &progressGroup{groups: groups, emit: emit}
}

// cb 返回当前组的回调。组内 chunk 总数由回调参数给出并记住，供 next 推进偏移。
func (g *progressGroup) cb() func(done, total int) {
	base := g.base
	return func(done, chunkTotal int) {
		if chunkTotal > 0 {
			g.chunkTotal = chunkTotal
		}
		total := g.groups * g.chunkTotal
		if total <= 0 {
			return
		}
		g.emit(base+done, total)
	}
}

func (g *progressGroup) next() { g.base += g.chunkTotal }

// group 在每组（Δ_in / λ_out / 来源对）计算前发一条上下文事件；
// 后端日志据此说明「正在算哪对差分/掩码」，而不是只报百分比。
func (w *eventWriter) group(stage string, index, total int, label, detail string) {
	w.emit(map[string]any{
		"type": "group", "stage": stage,
		"index": index, "total": total,
		"label": label, "detail": detail,
	})
}

// hexPreview 把候选值压成一行（最多 max 个，超出加省略号）。
func hexPreview(vs []uint32, max int) string {
	if len(vs) == 0 {
		return ""
	}
	if max > len(vs) {
		max = len(vs)
	}
	parts := make([]string, 0, max)
	for i, v := range vs {
		if i >= max {
			break
		}
		parts = append(parts, hex32(v))
	}
	s := strings.Join(parts, " ")
	if len(vs) > max {
		s += " …"
	}
	return "（" + s + "）"
}

func deltaLabel(dx, dy uint16) string {
	return fmt.Sprintf("Δ_in %04x/%04x", dx, dy)
}

func maskLabel(lam uint32) string {
	x, y := dl.Unpack(lam)
	return fmt.Sprintf("λ_out %04x/%04x", x, y)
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
	Dx     string `json:"dx"` // hex4
	Dy     string `json:"dy"`
	Mx     string `json:"mx"`
	My     string `json:"my"`
	Rounds int    `json:"rounds"`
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
	corrParams := map[string]any{
		"dx": fmt.Sprintf("%04x", dx), "dy": fmt.Sprintf("%04x", dy),
		"mx": fmt.Sprintf("%04x", mx), "my": fmt.Sprintf("%04x", my),
		"rounds": p.Rounds,
	}
	corrLabel := fmt.Sprintf("Δ %04x/%04x → λ %04x/%04x", dx, dy, mx, my)
	if p.Mode == "keyless" {
		w.emit(map[string]any{"type": "stage", "name": "scan"})
		w.group("scan", 1, 1, corrLabel, fmt.Sprintf("%d 轮 keyless", p.Rounds))
		c := speck.DlCorrelationKeylessChunked(dx, dy, mx, my, p.Rounds, w.progress())
		w.emit(map[string]any{"type": "result", "mode": "keyless", "corr": c,
			"params": corrParams,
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
	w.emit(map[string]any{"type": "stage", "name": "keyed"})
	w.group("keyed", 1, 1, corrLabel, fmt.Sprintf("%d 轮 · %d key", p.Rounds, p.N))
	corrs := make([]float64, p.N)
	done := 0
	var mu sync.Mutex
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
		"params": corrParams,
		"keys":   keyRows, "mean": mean, "power2": power2(mean), "std": std,
		"se": std / math.Sqrt(float64(p.N)), "min": lo, "max": hi,
		"elapsed_sec": time.Since(t0).Seconds()})
}

// ---------- delta-dist ----------

type deltaItem struct {
	Dx    string `json:"dx"`
	Dy    string `json:"dy"`
	Delta string `json:"delta"`
}

type deltaDistParams struct {
	Dx        string      `json:"dx"`
	Dy        string      `json:"dy"`
	Rounds    int         `json:"rounds"`
	TopK      int         `json:"topk"`
	Threshold float64     `json:"threshold"` // 2 的指数，默认 10
	Deltas    []string    `json:"deltas"`    // 显式候选（hex8 打包）：在 dx/dy 下计数
	Items     []deltaItem `json:"items"`     // 逐候选携带来源 Δ_in：每条按各自的 (dx,dy) 计数
}

func runDeltaDist(w *eventWriter, p deltaDistParams) {
	if p.Rounds < 1 || p.Rounds > 12 {
		fatalf(w, "rounds 必须在 1..12")
	}
	// items 模式逐候选自带 (dx,dy)，不要求顶层 dx/dy；其余模式必需
	dx, dy := uint16(0), uint16(0)
	if len(p.Items) == 0 {
		var err1, err2 error
		dx, err1 = parseHex16(p.Dx)
		dy, err2 = parseHex16(p.Dy)
		if err1 != nil || err2 != nil {
			fatalf(w, "delta-dist 参数必须是 1-4 位十六进制")
		}
	}
	t0 := time.Now()

	// 模式：items（逐候选来源 Δ_in）> deltas（统一 dx/dy）> 抽样枚举。
	// 三种模式的输出行统一带 dx/dy，前端据此回填来源。
	type outRow struct {
		delta  string
		count  uint64
		prob   float64
		dx, dy string
	}
	var rows []outRow
	mode := "sampled"

	switch {
	case len(p.Items) > 0:
		if len(p.Items) > 256 {
			fatalf(w, "items 最多 256 个")
		}
		mode = "items"
		// 按 (dx,dy) 分组，组内一次 DeltaCount；跨组累进进度
		type dkey struct{ dx, dy uint16 }
		groups := map[dkey][]uint32{}
		order := []dkey{}
		seen := map[dkey]map[uint32]struct{}{}
		for _, it := range p.Items {
			gx, e1 := parseHex16(it.Dx)
			gy, e2 := parseHex16(it.Dy)
			d, e3 := parseHex32(it.Delta)
			if e1 != nil || e2 != nil || e3 != nil {
				fatalf(w, "items 含非法 hex（dx/dy 须为 hex4，delta 须为 hex8）")
			}
			k := dkey{gx, gy}
			if _, ok := groups[k]; !ok {
				groups[k] = nil
				order = append(order, k)
				seen[k] = map[uint32]struct{}{}
			}
			if _, dup := seen[k][d]; dup {
				continue
			}
			seen[k][d] = struct{}{}
			groups[k] = append(groups[k], d)
		}
		total := 0
		for k := range groups {
			total += len(groups[k])
		}
		w.emit(map[string]any{"type": "stage", "name": "count", "candidates": total})
		pg := newProgressGroup(len(order), w.progress())
		for i, k := range order {
			gd := groups[k]
			w.group("count", i+1, len(order), deltaLabel(k.dx, k.dy),
				fmt.Sprintf("%d 个 δ%s", len(gd), hexPreview(gd, 4)))
			rs := dl.DeltaCount(k.dx, k.dy, p.Rounds, gd, pg.cb())
			pg.next()
			for _, r := range rs {
				rows = append(rows, outRow{delta: hex32(r.Delta), count: r.Count, prob: r.Prob, dx: fmt.Sprintf("%04x", k.dx), dy: fmt.Sprintf("%04x", k.dy)})
			}
		}

	case len(p.Deltas) > 0:
		if len(p.Deltas) > 256 {
			fatalf(w, "deltas 最多 256 个")
		}
		mode = "explicit"
		cands, _ := parseHex32List(p.Deltas)
		seen := make(map[uint32]struct{}, len(cands))
		uniq := cands[:0]
		for _, c := range cands {
			if _, ok := seen[c]; ok {
				continue
			}
			seen[c] = struct{}{}
			uniq = append(uniq, c)
		}
		cands = uniq
		w.emit(map[string]any{"type": "stage", "name": "count", "candidates": len(cands)})
		w.group("count", 1, 1, deltaLabel(dx, dy),
			fmt.Sprintf("%d 个 δ%s", len(cands), hexPreview(cands, 4)))
		rs := dl.DeltaCount(dx, dy, p.Rounds, cands, w.progress())
		for _, r := range rs {
			rows = append(rows, outRow{delta: hex32(r.Delta), count: r.Count, prob: r.Prob, dx: fmt.Sprintf("%04x", dx), dy: fmt.Sprintf("%04x", dy)})
		}

	default:
		if p.TopK <= 0 {
			p.TopK = 64
		}
		if p.Threshold <= 0 {
			p.Threshold = 10
		}
		w.emit(map[string]any{"type": "stage", "name": "sample"})
		w.group("sample", 1, 1, deltaLabel(dx, dy),
			fmt.Sprintf("阈值 2^-%g 抽样定候选", p.Threshold))
		cands := dl.SampleCandidates(dx, dy, p.Rounds, p.Threshold)
		w.emit(map[string]any{"type": "stage", "name": "count", "candidates": len(cands)})
		w.group("count", 1, 1, deltaLabel(dx, dy),
			fmt.Sprintf("%d 个候选%s", len(cands), hexPreview(cands, 4)))
		rs := dl.DeltaCount(dx, dy, p.Rounds, cands, w.progress())
		sort.Slice(rs, func(i, j int) bool { return rs[i].Count > rs[j].Count })
		if len(rs) > p.TopK {
			rs = rs[:p.TopK]
		}
		for _, r := range rs {
			rows = append(rows, outRow{delta: hex32(r.Delta), count: r.Count, prob: r.Prob, dx: fmt.Sprintf("%04x", dx), dy: fmt.Sprintf("%04x", dy)})
		}
	}

	if mode != "sampled" {
		sort.Slice(rows, func(i, j int) bool { return rows[i].count > rows[j].count })
	}
	out := make([]map[string]any, len(rows))
	for i, r := range rows {
		out[i] = map[string]any{"delta": r.delta, "count": r.count, "prob": r.prob, "dx": r.dx, "dy": r.dy}
	}
	w.emit(map[string]any{"type": "result",
		"params": map[string]any{
			"rounds": p.Rounds, "mode": mode, "n": len(out),
		},
		"rows": out, "elapsed_sec": time.Since(t0).Seconds()})
}

// ---------- lin-corr ----------

type linItem struct {
	Lam string `json:"lam"` // hex8
	Mu  string `json:"mu"`  // hex8
}

type linCorrParams struct {
	Mus    []string  `json:"mus"` // hex8 打包列表（统一 lam）
	Lam    string    `json:"lam"` // hex8
	Rounds int       `json:"rounds"`
	Items  []linItem `json:"items"` // 逐候选携带来源 λ_out：各按其自己的 lam 计算
}

func runLinCorr(w *eventWriter, p linCorrParams) {
	if p.Rounds < 1 || p.Rounds > 12 {
		fatalf(w, "rounds 必须在 1..12")
	}
	t0 := time.Now()
	w.emit(map[string]any{"type": "stage", "name": "scan"})

	type outRowT struct {
		mu  string
		q   float64
		lam string
	}
	var outRows []outRowT
	if len(p.Items) > 0 {
		// items 模式：按 lam 分组，各组一次 LinCorr；行回显 lam
		if len(p.Items) > 256 {
			fatalf(w, "items 最多 256 个")
		}
		type lkey struct{ lam uint32 }
		groups := map[lkey][]uint32{}
		order := []lkey{}
		seen := map[lkey]map[uint32]struct{}{}
		for _, it := range p.Items {
			l, e1 := parseHex32(it.Lam)
			m, e2 := parseHex32(it.Mu)
			if e1 != nil || e2 != nil {
				fatalf(w, "items 含非法 hex8（lam/mu）")
			}
			k := lkey{l}
			if _, ok := groups[k]; !ok {
				groups[k] = nil
				order = append(order, k)
				seen[k] = map[uint32]struct{}{}
			}
			if _, dup := seen[k][m]; dup {
				continue
			}
			seen[k][m] = struct{}{}
			groups[k] = append(groups[k], m)
		}
		pg := newProgressGroup(len(order), w.progress())
		for i, k := range order {
			w.group("scan", i+1, len(order), maskLabel(k.lam),
				fmt.Sprintf("%d 个 μ%s", len(groups[k]), hexPreview(groups[k], 4)))
			rs := dl.LinCorr(groups[k], k.lam, p.Rounds, pg.cb())
			pg.next()
			for _, r := range rs {
				outRows = append(outRows, outRowT{mu: hex32(r.Mu), q: r.Q, lam: hex32(k.lam)})
			}
		}
	} else {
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
		w.group("scan", 1, 1, maskLabel(lam),
			fmt.Sprintf("%d 个 μ%s · %d 轮", len(mus), hexPreview(mus, 4), p.Rounds))
		rs := dl.LinCorr(mus, lam, p.Rounds, w.progress())
		for _, r := range rs {
			outRows = append(outRows, outRowT{mu: hex32(r.Mu), q: r.Q, lam: hex32(lam)})
		}
	}

	out := make([]map[string]any, len(outRows))
	for i, r := range outRows {
		out[i] = map[string]any{"mu": r.mu, "q": r.q, "lam": r.lam}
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
	w.group("scan", 1, 1, deltaLabel(dx, dy),
		fmt.Sprintf("%d 轮 · 单/双比特掩码全枚举 · 额外 %d 个", p.Rounds, len(extra)))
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
		"params": map[string]any{
			"dx": fmt.Sprintf("%04x", dx), "dy": fmt.Sprintf("%04x", dy),
			"rounds": p.Rounds, "extra_count": len(extras),
		},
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

type deltaSrcItem struct {
	Dx      string   `json:"dx"`
	Dy      string   `json:"dy"`
	Delta   string   `json:"delta"`
	P       *float64 `json:"p,omitempty"`       // 可选：STP 权重 2^-w 或①②精确 Pr
	PSource string   `json:"pSource,omitempty"` // stp | exact；缺省视为 exact
}

type muSrcItem struct {
	Lam     string   `json:"lam"`
	Mu      string   `json:"mu"`
	Q       *float64 `json:"q,omitempty"`       // 可选：STP 权重 2^-w（幅值）或②精确 q
	QSource string   `json:"qSource,omitempty"` // stp | exact；缺省视为 exact
}

// 三切 items 的中间表示：p/q 为 nil 表示需要现场补算（引擎枚举）。
type dkey struct{ dx, dy uint16 }
type lkey struct{ lam uint32 }

type dItem struct {
	dx, dy  uint16
	delta   uint32
	p       *float64
	pSource string
}

type mItem struct {
	lam, mu uint32
	q       *float64
	qSource string
}

type dGroupPlan struct {
	key     dkey
	indexes []int
	missing []uint32 // 需要现场计数的 δ（p 缺省）
}

type mGroupPlan struct {
	key     lkey
	indexes []int
	missing []uint32 // 需要现场补全的 μ（q 缺省）
}

func planDeltaGroups(items []dItem) []dGroupPlan {
	groups := map[dkey]*dGroupPlan{}
	order := []dkey{}
	for i, it := range items {
		k := dkey{it.dx, it.dy}
		g, ok := groups[k]
		if !ok {
			g = &dGroupPlan{key: k}
			groups[k] = g
			order = append(order, k)
		}
		g.indexes = append(g.indexes, i)
		if it.p == nil {
			g.missing = append(g.missing, it.delta)
		}
	}
	out := make([]dGroupPlan, len(order))
	for i, k := range order {
		out[i] = *groups[k]
	}
	return out
}

func planMuGroups(items []mItem) []mGroupPlan {
	groups := map[lkey]*mGroupPlan{}
	order := []lkey{}
	for i, it := range items {
		k := lkey{it.lam}
		g, ok := groups[k]
		if !ok {
			g = &mGroupPlan{key: k}
			groups[k] = g
			order = append(order, k)
		}
		g.indexes = append(g.indexes, i)
		if it.q == nil {
			g.missing = append(g.missing, it.mu)
		}
	}
	out := make([]mGroupPlan, len(order))
	for i, k := range order {
		out[i] = *groups[k]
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

	DeltaItems []deltaSrcItem `json:"deltaItems"` // 逐 δ 携带来源 Δ_in（导入候选各按其来源计数）
	MuItems    []muSrcItem    `json:"muItems"`    // 逐 μ 携带来源 λ_out
}

type threeCutRow struct {
	Delta   string  `json:"delta"`
	Mu      string  `json:"mu"`
	Dx      string  `json:"dx"` // 该行 δ 的来源 Δ_in（items 模式逐行回显；统一基准模式为表单值）
	Dy      string  `json:"dy"`
	Lam     string  `json:"lam"` // 该行 μ 的来源 λ_out
	P       float64 `json:"p"`
	B       float64 `json:"b"`
	Q       float64 `json:"q"`
	C       float64 `json:"c"`                  // p·b·q²
	PSource string  `json:"p_source,omitempty"` // stp | exact | engine
	QSource string  `json:"q_source,omitempty"`
}

func runThreeCut(w *eventWriter, p threeCutParams) {
	// items 模式：逐候选项按其各自来源 Δ_in/λ_out 计算 p/q（导入工作流）。
	if len(p.DeltaItems) > 0 || len(p.MuItems) > 0 {
		runThreeCutItems(w, p)
		return
	}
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
		w.group("p", 1, 1, deltaLabel(dx, dy),
			fmt.Sprintf("%d 个 δ%s · %d 轮", len(ds), hexPreview(ds, 4), p.R1))
		pRows = dl.DeltaCount(dx, dy, p.R1, ds, w.progress())
	} else {
		pRows = dl.DeltaDist(dx, dy, p.R1, 64, 10, w.progress())
		deltas = make([]uint32, len(pRows))
		for i, r := range pRows {
			deltas[i] = r.Delta
		}
		w.group("p", 1, 1, deltaLabel(dx, dy),
			fmt.Sprintf("抽样候选 %d 个%s · %d 轮", len(pRows), hexPreview(deltas, 4), p.R1))
	}
	prob := make(map[uint32]float64, len(pRows))
	for _, r := range pRows {
		prob[r.Delta] = r.Prob
	}

	// 阶段 q：μ → λ 相关系
	w.emit(map[string]any{"type": "stage", "name": "q"})
	w.group("q", 1, 1, maskLabel(lam),
		fmt.Sprintf("%d 个 μ%s · %d 轮", len(mus), hexPreview(mus, 4), p.R2))
	qRows := dl.LinCorr(mus, lam, p.R2, w.progress())
	qval := make(map[uint32]float64, len(qRows))
	for _, r := range qRows {
		qval[r.Mu] = r.Q
	}

	// 阶段 b：每个 (δ,μ) 的中段 keyless 相关度（并行）
	w.emit(map[string]any{"type": "stage", "name": "b"})
	combos := threeCutCombos(deltas, mus)
	w.group("b", 1, 1, "中段 δ → μ",
		fmt.Sprintf("%d δ × %d μ = %d 组合 · %d 轮", len(deltas), len(mus), len(combos), p.Rm))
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
			Dx: fmt.Sprintf("%04x", dx), Dy: fmt.Sprintf("%04x", dy), Lam: hex32(lam),
			P: pp, B: bVal[ci], Q: q, C: pp * bVal[ci] * q * q,
			PSource: "engine", QSource: "engine",
		}
	}

	// 失配警告：p/q 全 0 几乎总是「δ/μ 的来源切点与当前切分不一致」，
	// 在引擎侧点名，前端据此显式提示（而不是让用户对着全 0 的表猜）。
	warnings := make([]string, 0, 2)
	if len(rows) > 0 {
		allPZero, allQZero := true, true
		for _, r := range rows {
			if r.P != 0 {
				allPZero = false
			}
			if r.Q != 0 {
				allQZero = false
			}
		}
		if allPZero {
			warnings = append(warnings, "所有 p(δ)=0：给定 δ 在第 r₁ 轮边界计数为 0——δ 可能来自其他轮数的 trail（导入轮数与当前 r₁ 不一致）")
		}
		if allQZero {
			warnings = append(warnings, "所有 q(μ)=0：μ→λ 在 r₂ 轮上相关度为 0——λ_out 或 r₂ 可能与 μ 的来源不匹配")
		}
	}

	// 阶段 c_total：整段 keyless 真值（分块并行，带进度）
	w.emit(map[string]any{"type": "stage", "name": "c_total"})
	lamX, lamY := dl.Unpack(lam)
	w.group("c_total", 1, 1, fmt.Sprintf("%s → %s", deltaLabel(dx, dy), maskLabel(lam)),
		fmt.Sprintf("整段 %d 轮 keyless", total))
	cTotal := speck.DlCorrelationKeylessChunked(dx, dy, lamX, lamY, total, w.progress())

	result := map[string]any{
		"params": map[string]any{
			"dx": fmt.Sprintf("%04x", dx), "dy": fmt.Sprintf("%04x", dy),
			"lam": hex32(lam),
			"r1":  p.R1, "rm": p.Rm, "r2": p.R2, "mode": p.Mode,
		},
		"c_total_keyless": cTotal, "power2": power2(cTotal),
		"rows": rows, "warnings": warnings,
		"elapsed_sec": time.Since(t0).Seconds(),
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
		w.group("keyed", 1, 2, "keyed 中段（按 |c| 预选）",
			fmt.Sprintf("top %d 对 × %d key · %d 轮", len(order), p.N, p.Rm))
		keys := keygen.Keys22(p.N, p.Seed)
		type keyAgg struct {
			delta, mu  string
			sum, sumSq float64
			cnt        int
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
		w.group("keyed", 2, 2, fmt.Sprintf("%s → %s", deltaLabel(dx, dy), maskLabel(lam)),
			fmt.Sprintf("整段 keyed 真值 · %d key · %d 轮", p.N, total))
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

// runThreeCutItems：items 模式三切——逐 δ 按其来源 Δ_in 计 p，逐 μ 按其来源 λ_out 计 q，
// 中段 b 只依赖 (δ, μ, rm)。整段真值按出现过的 (Δ_in, λ_out) 来源对逐对计算（上限 8 对）。
func runThreeCutItems(w *eventWriter, p threeCutParams) {
	if p.R1 < 1 || p.Rm < 1 || p.R2 < 1 || p.R1+p.Rm+p.R2 > 12 {
		fatalf(w, "r1/rm/r2 必须 ≥1 且总和 ≤12")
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

	// δ 候选项：items 优先，缺省时从 deltas[] + 顶层 dx/dy 合成（部分 items 也可混用）。
	// 每项可带 p（STP 权重 2^-w 或①②精确值）；带 p 的不再现场计数。
	dItems := make([]dItem, 0, len(p.DeltaItems))
	if len(p.DeltaItems) > 0 {
		if len(p.DeltaItems) > 256 {
			fatalf(w, "deltaItems 最多 256 个")
		}
		type dkeyFull struct {
			dx, dy uint16
			delta  uint32
		}
		idx := map[dkeyFull]int{}
		for _, it := range p.DeltaItems {
			gx, e1 := parseHex16(it.Dx)
			gy, e2 := parseHex16(it.Dy)
			d, e3 := parseHex32(it.Delta)
			if e1 != nil || e2 != nil || e3 != nil {
				fatalf(w, "deltaItems 含非法 hex（dx/dy hex4，delta hex8）")
			}
			src := it.PSource
			if it.P != nil {
				if math.IsNaN(*it.P) || *it.P < 0 || *it.P > 1 {
					fatalf(w, "deltaItems.p 必须在 0..1")
				}
				if src == "" {
					src = "exact"
				}
				if src != "stp" && src != "exact" {
					fatalf(w, "deltaItems.pSource 必须是 stp 或 exact")
				}
			} else if src != "" {
				fatalf(w, "deltaItems.pSource 需要配合 p")
			}
			key := dkeyFull{gx, gy, d}
			if i, dup := idx[key]; dup {
				// 重复项优先保留带 p 的（前端已按来源去重，这里兜底）
				if dItems[i].p == nil && it.P != nil {
					dItems[i].p, dItems[i].pSource = it.P, src
				}
				continue
			}
			idx[key] = len(dItems)
			dItems = append(dItems, dItem{dx: gx, dy: gy, delta: d, p: it.P, pSource: src})
		}
	} else {
		dx, e1 := parseHex16(p.Dx)
		dy, e2 := parseHex16(p.Dy)
		if e1 != nil || e2 != nil {
			fatalf(w, "three-cut 输入差分必须是 1-4 位十六进制")
		}
		ds, e3 := parseHex32List(p.Deltas)
		if e3 != nil || len(ds) == 0 {
			fatalf(w, "deltas 含非法 hex8 或为空")
		}
		for _, d := range ds {
			dItems = append(dItems, dItem{dx: dx, dy: dy, delta: d})
		}
	}

	// μ 候选项：同上，缺省时从 mus[] + 顶层 lam 合成。
	// 每项可带 q（STP 权重幅值 2^-w 或②精确相关度）。
	mItems := make([]mItem, 0, len(p.MuItems))
	if len(p.MuItems) > 0 {
		if len(p.MuItems) > 256 {
			fatalf(w, "muItems 最多 256 个")
		}
		type mkeyFull struct{ lam, mu uint32 }
		idx := map[mkeyFull]int{}
		for _, it := range p.MuItems {
			l, e1 := parseHex32(it.Lam)
			m, e2 := parseHex32(it.Mu)
			if e1 != nil || e2 != nil {
				fatalf(w, "muItems 含非法 hex8（lam/mu）")
			}
			src := it.QSource
			if it.Q != nil {
				if math.IsNaN(*it.Q) || *it.Q < -1 || *it.Q > 1 {
					fatalf(w, "muItems.q 必须在 -1..1")
				}
				if src == "" {
					src = "exact"
				}
				if src != "stp" && src != "exact" {
					fatalf(w, "muItems.qSource 必须是 stp 或 exact")
				}
			} else if src != "" {
				fatalf(w, "muItems.qSource 需要配合 q")
			}
			key := mkeyFull{l, m}
			if i, dup := idx[key]; dup {
				if mItems[i].q == nil && it.Q != nil {
					mItems[i].q, mItems[i].qSource = it.Q, src
				}
				continue
			}
			idx[key] = len(mItems)
			mItems = append(mItems, mItem{lam: l, mu: m, q: it.Q, qSource: src})
		}
	} else {
		lam, e1 := parseHex32(p.Lam)
		if e1 != nil {
			fatalf(w, "lam 必须是 1-8 位十六进制")
		}
		ms, e2 := parseHex32List(p.Mus)
		if e2 != nil || len(ms) == 0 {
			fatalf(w, "mus 含非法 hex8 或为空")
		}
		for _, m := range ms {
			mItems = append(mItems, mItem{lam: lam, mu: m})
		}
	}

	// 阶段 p：按 (dx,dy) 分组；带 p 的（STP/精确枚举）直接用，缺的才现场计数。
	w.emit(map[string]any{"type": "stage", "name": "p"})
	dPlans := planDeltaGroups(dItems)
	computingP := 0
	for _, g := range dPlans {
		if len(g.missing) > 0 {
			computingP++
		}
	}
	var pProgress *progressGroup
	if computingP > 0 {
		pProgress = newProgressGroup(computingP, w.progress())
	}
	prob := map[dkey]map[uint32]float64{}
	pSource := map[dkey]map[uint32]string{}
	for gi, g := range dPlans {
		prob[g.key] = make(map[uint32]float64, len(g.indexes))
		pSource[g.key] = make(map[uint32]string, len(g.indexes))
		nCached := len(g.indexes) - len(g.missing)
		for _, ii := range g.indexes {
			it := dItems[ii]
			if it.p != nil {
				prob[g.key][it.delta] = *it.p
				pSource[g.key][it.delta] = it.pSource
			}
		}
		var detail string
		switch {
		case len(g.missing) == 0:
			detail = fmt.Sprintf("%d 个 δ · p 取自 STP/枚举，跳过计数", len(g.indexes))
		case nCached == 0:
			detail = fmt.Sprintf("%d 个 δ%s · %d 轮", len(g.indexes), hexPreview(g.missing, 4), p.R1)
		default:
			detail = fmt.Sprintf("%d 个 δ · %d 个用已有值，%d 个现场枚举",
				len(g.indexes), nCached, len(g.missing))
		}
		w.group("p", gi+1, len(dPlans), deltaLabel(g.key.dx, g.key.dy), detail)
		if len(g.missing) > 0 {
			rs := dl.DeltaCount(g.key.dx, g.key.dy, p.R1, g.missing, pProgress.cb())
			pProgress.next()
			for _, r := range rs {
				prob[g.key][r.Delta] = r.Prob
				pSource[g.key][r.Delta] = "engine"
			}
		}
	}

	// 阶段 q：按 lam 分组；带 q 的（STP/精确枚举）直接用，缺的才现场补全。
	w.emit(map[string]any{"type": "stage", "name": "q"})
	mPlans := planMuGroups(mItems)
	computingQ := 0
	for _, g := range mPlans {
		if len(g.missing) > 0 {
			computingQ++
		}
	}
	var qProgress *progressGroup
	if computingQ > 0 {
		qProgress = newProgressGroup(computingQ, w.progress())
	}
	qval := map[lkey]map[uint32]float64{}
	qSource := map[lkey]map[uint32]string{}
	for gi, g := range mPlans {
		qval[g.key] = make(map[uint32]float64, len(g.indexes))
		qSource[g.key] = make(map[uint32]string, len(g.indexes))
		nCached := len(g.indexes) - len(g.missing)
		for _, ii := range g.indexes {
			it := mItems[ii]
			if it.q != nil {
				qval[g.key][it.mu] = *it.q
				qSource[g.key][it.mu] = it.qSource
			}
		}
		var detail string
		switch {
		case len(g.missing) == 0:
			detail = fmt.Sprintf("%d 个 μ · q 取自 STP/枚举，跳过计数", len(g.indexes))
		case nCached == 0:
			detail = fmt.Sprintf("%d 个 μ%s · %d 轮", len(g.indexes), hexPreview(g.missing, 4), p.R2)
		default:
			detail = fmt.Sprintf("%d 个 μ · %d 个用已有值，%d 个现场枚举",
				len(g.indexes), nCached, len(g.missing))
		}
		w.group("q", gi+1, len(mPlans), maskLabel(g.key.lam), detail)
		if len(g.missing) > 0 {
			rs := dl.LinCorr(g.missing, g.key.lam, p.R2, qProgress.cb())
			qProgress.next()
			for _, r := range rs {
				qval[g.key][r.Mu] = r.Q
				qSource[g.key][r.Mu] = "engine"
			}
		}
	}

	// 阶段 b：每个 (δ, μ) 组合的中段相关度（并行）
	w.emit(map[string]any{"type": "stage", "name": "b"})
	type combo struct{ di, mi int }
	combos := make([]combo, 0, len(dItems)*len(mItems))
	for di := range dItems {
		for mi := range mItems {
			combos = append(combos, combo{di, mi})
		}
	}
	w.group("b", 1, 1, "中段 δ → μ",
		fmt.Sprintf("%d δ × %d μ = %d 组合 · %d 轮", len(dItems), len(mItems), len(combos), p.Rm))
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
				d := dItems[combos[ci].di]
				dlx, dly := dl.Unpack(d.delta)
				mx, my := dl.Unpack(mItems[combos[ci].mi].mu)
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
		d, m := dItems[cb.di], mItems[cb.mi]
		pp := prob[dkey{d.dx, d.dy}][d.delta]
		q := qval[lkey{m.lam}][m.mu]
		ps := pSource[dkey{d.dx, d.dy}][d.delta]
		if ps == "" {
			ps = "engine"
		}
		qs := qSource[lkey{m.lam}][m.mu]
		if qs == "" {
			qs = "engine"
		}
		rows[ci] = threeCutRow{
			Delta: hex32(d.delta), Mu: hex32(m.mu),
			Dx: fmt.Sprintf("%04x", d.dx), Dy: fmt.Sprintf("%04x", d.dy), Lam: hex32(m.lam),
			P: pp, B: bVal[ci], Q: q, C: pp * bVal[ci] * q * q,
			PSource: ps, QSource: qs,
		}
	}

	// 失配警告
	warnings := make([]string, 0, 2)
	if len(rows) > 0 {
		allPZero, allQZero := true, true
		for _, r := range rows {
			if r.P != 0 {
				allPZero = false
			}
			if r.Q != 0 {
				allQZero = false
			}
		}
		if allPZero {
			warnings = append(warnings, "所有 p(δ)=0：δ 在其来源 Δ_in 下第 r₁ 轮边界计数为 0——检查导入结果的轮数与 r₁ 是否一致")
		}
		if allQZero {
			warnings = append(warnings, "所有 q(μ)=0：μ→其来源 λ_out 在 r₂ 轮上相关度为 0——检查导入结果的轮数与 r₂ 是否一致")
		}
	}

	// 阶段 totals：整段 keyless 真值按 (Δ_in, λ_out) 来源对逐对计算（上限 8 对）
	pairSeen := map[string]struct{}{}
	type pair struct {
		dx, dy uint16
		lam    uint32
	}
	var pairs []pair
	for _, cb := range combos {
		d, m := dItems[cb.di], mItems[cb.mi]
		pr := pair{d.dx, d.dy, m.lam}
		k := fmt.Sprintf("%04x%04x%08x", d.dx, d.dy, m.lam)
		if _, ok := pairSeen[k]; ok {
			continue
		}
		pairSeen[k] = struct{}{}
		if len(pairs) < 8 {
			pairs = append(pairs, pr)
		}
	}
	w.emit(map[string]any{"type": "stage", "name": "c_total"})
	totals := make([]map[string]any, 0, len(pairs))
	totalProgress := newProgressGroup(len(pairs), w.progress())
	for i, pr := range pairs {
		w.group("c_total", i+1, len(pairs),
			fmt.Sprintf("%s → %s", deltaLabel(pr.dx, pr.dy), maskLabel(pr.lam)),
			fmt.Sprintf("整段 %d 轮 keyless", total))
		lamX, lamY := dl.Unpack(pr.lam)
		c := speck.DlCorrelationKeylessChunked(pr.dx, pr.dy, lamX, lamY, total, totalProgress.cb())
		totalProgress.next()
		totals = append(totals, map[string]any{
			"dx": fmt.Sprintf("%04x", pr.dx), "dy": fmt.Sprintf("%04x", pr.dy), "lam": hex32(pr.lam),
			"c": c, "power2": power2(c),
		})
	}

	result := map[string]any{
		"params": map[string]any{
			"r1": p.R1, "rm": p.Rm, "r2": p.R2, "mode": p.Mode,
			"items": true, "pairs_truncated": len(pairSeen) > len(pairs),
		},
		"totals": totals, "rows": rows, "warnings": warnings,
		"elapsed_sec": time.Since(t0).Seconds(),
	}

	// 阶段 keyed：top-K 对逐 key 算 keyed b（中段），c = p·b_keyed·q²；
	// keyed 整段真值仅在单一来源对时计算（多对逐 key 全枚举代价不可控）。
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
		w.group("keyed", 1, 2, "keyed 中段（按 |c| 预选）",
			fmt.Sprintf("top %d 对 × %d key · %d 轮", len(order), p.N, p.Rm))
		keys := keygen.Keys22(p.N, p.Seed)
		type keyAgg struct {
			delta, mu  string
			dx, dy     string
			lam        string
			sum, sumSq float64
			cnt        int
		}
		aggs := make([]keyAgg, len(order))
		for oi, ri := range order {
			aggs[oi].delta, aggs[oi].mu = rows[ri].Delta, rows[ri].Mu
			aggs[oi].dx, aggs[oi].dy, aggs[oi].lam = rows[ri].Dx, rows[ri].Dy, rows[ri].Lam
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
					d := dItems[combos[ri].di]
					dlx, dly := dl.Unpack(d.delta)
					mx, my := dl.Unpack(mItems[combos[ri].mi].mu)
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
				"delta": a.delta, "mu": a.mu, "dx": a.dx, "dy": a.dy, "lam": a.lam,
				"b_mean": mean, "b_std": std,
				"c_keyed": rows[ri].P * mean * rows[ri].Q * rows[ri].Q,
			}
		}
		keyed := map[string]any{"n": p.N, "seed": p.Seed, "top_rows": outKey}
		if len(pairs) == 1 {
			w.group("keyed", 2, 2,
				fmt.Sprintf("%s → %s", deltaLabel(pairs[0].dx, pairs[0].dy), maskLabel(pairs[0].lam)),
				fmt.Sprintf("整段 keyed 真值 · %d key · %d 轮", p.N, total))
			lamX, lamY := dl.Unpack(pairs[0].lam)
			corrs := make([]float64, p.N)
			for i := range keys {
				wg.Add(1)
				sem <- struct{}{}
				go func(i int) {
					defer wg.Done()
					defer func() { <-sem }()
					c := speck.DlCorrelationFull(keys[i], pairs[0].dx, pairs[0].dy, lamX, lamY, total)
					mu.Lock()
					corrs[i] = c
					w.emit(map[string]any{"type": "key_done", "i": i, "corr": c})
					mu.Unlock()
				}(i)
			}
			wg.Wait()
			mean, std := speck.MeanStd(corrs)
			keyed["c_total_mean"] = mean
			keyed["power2"] = power2(mean)
			keyed["std"] = std
		} else {
			w.group("keyed", 2, 2, "整段 keyed 真值",
				fmt.Sprintf("多来源对（%d 个），跳过逐 key 全枚举", len(pairs)))
		}
		result["keyed"] = keyed
	}
	result["type"] = "result"
	w.emit(result)
}

// ---------- main ----------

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
