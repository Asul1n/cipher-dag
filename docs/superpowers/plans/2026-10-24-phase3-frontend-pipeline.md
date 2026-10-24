# Phase 3：DL 区分器研究流水线前端 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 新增「DL 区分器研究」分析模式：四步流水线（差分候选 → 线性候选 → 组合计算 → 评测对比），结果落历史，内置文献基线对比表。

**Architecture:** 前端新增 `dlResearch.ts` API 客户端（五个作业端点 + baselines，轮询模式复用 DlDecompositionPanel 的做法）、`DlResearchPanel.vue` 步骤流水线页、`DlResearchResult.vue` 结果渲染（三种作业形态 union）；后端仅一个小补丁（correlate 支持附理论值）。导航经 `analysisModes.ts` 注册表自动生效。

**Tech Stack:** Vue 3 `<script setup>` + Element Plus + Pinia + vitest（happy-dom，可见性断言用 `attachTo: document.body`，见 PathSearchPanel.test.ts 先例）。

**规格依据:** 规格 §3（流水线四步）、§4（API）、§6（视觉规范）；后端已交付（Phase 2，commit 6fc0046..）。

**约定:** 打包 hex8 = `(y<<16)|x`（后端同口径）。轮询 POLL_MS=2000。引擎作业结果字段以 Phase 2 的 runner/result 为准。

**工作目录:** 前端路径相对 `frontend/`；git 在仓库根执行；测试 `cd frontend && npx vitest run <file>`（nvm 环境：`source ~/.nvm/nvm.sh`）。type-check 基线为预存 92 个错误，判定标准是**不新增**。

---

### Task 0: 后端小补丁——correlate 附理论值

**Files:**
- Modify: `backend/app/api/dl_research_router.py`（start_correlate）
- Test: `backend/tests/test_dl_research_api.py`（追加用例）

- [ ] **Step 1: 追加失败测试**

在 `test_dl_research_api.py` 末尾追加：

```python
def test_correlate_theory_attached(monkeypatch):
    from app.api import dl_research_router as router

    captured = {}

    def fake_run(subcommand, params, on_event=None, timeout_s=None):
        captured.update(params)
        return {"type": "result", "corr": 0.25}

    monkeypatch.setattr(router, "run_engine", fake_run)
    res = client.post("/analyze/dl-research/correlate", json={
        "inputDiff": {"x": "0211", "y": "0a04"},
        "mask": {"x": "0008", "y": "0008"}, "rounds": 4,
        "includeTheory": True})
    assert res.status_code == 200
    st = _wait_done(res.json()["job_id"])
    assert st["status"] == "done"
    # 理论值来自 dl_decomposition.theory.dl_correlation（论文矩阵法，毫秒级）
    assert "theory" in st["result"]
    assert st["result"]["theory"]["correlation"] == pytest.approx(
        0.4250835451, abs=1e-6)  # Niu 4 轮复现基准值
    assert captured["dx"] == "0211"
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && /home/asuka/miniconda3/bin/python -m pytest tests/test_dl_research_api.py::test_correlate_theory_attached -q`
Expected: FAIL（result 里没有 theory 键）

- [ ] **Step 3: 修改 start_correlate**

`_start_job` 前增加对 `includeTheory` 的处理——理论侧毫秒级，直接在 handler 里算好、塞进 runner 闭包返回的 result：

```python
from services.dl_decomposition.theory import dl_correlation
```

`start_correlate` 中 `_start_job` 调用替换为：

```python
    include_theory = bool(payload.get("includeTheory"))

    def runner_cb(progress_cb):
        def on_event(evt):
            if evt.get("type") == "progress":
                progress_cb(evt.get("done", 0), evt.get("total", 1))

        result = run_engine("correlate", params, on_event=on_event)
        if include_theory:
            result["theory"] = {
                "correlation": dl_correlation(dx, dy, mx, my, rounds),
            }
        return result

    try:
        job_id = jobs.start(runner_cb, {"subcommand": "correlate", **params})
    except jobs.BusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"job_id": job_id}
```

（原 `_start_job("correlate", params)` 一行删除；其余端点继续用 `_start_job`。）

- [ ] **Step 4: 运行测试确认通过 + 回归**

Run: `/home/asuka/miniconda3/bin/python -m pytest tests/test_dl_research_api.py -q`
Expected: 全部 PASS（含既有 7 个）

- [ ] **Step 5: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add backend/app/api/dl_research_router.py backend/tests/test_dl_research_api.py
git commit -m "feat(dl-research): correlate 可附论文矩阵法理论值（includeTheory）"
```

---

### Task 1: API 客户端 dlResearch.ts

**Files:**
- Create: `frontend/src/api/analyze/dlResearch.ts`
- Test: `frontend/src/api/analyze/dlResearch.test.ts`

- [ ] **Step 1: 写失败测试**

```ts
// frontend/src/api/analyze/dlResearch.test.ts
import { describe, it, expect, vi, beforeEach } from 'vitest'

vi.mock('axios', () => {
  const post = vi.fn()
  const get = vi.fn()
  const create = vi.fn(() => ({ post, get }))
  return { default: { create }, __axios: { post, get } }
})

import axios from 'axios'
import {
  startCorrelate, getJob, getBaselines, packHex, unpackHex,
} from './dlResearch'

const mocked = axios.create() as unknown as { post: ReturnType<typeof vi.fn>; get: ReturnType<typeof vi.fn> }

describe('dlResearch API 客户端', () => {
  beforeEach(() => {
    mocked.post.mockReset()
    mocked.get.mockReset()
  })

  it('startCorrelate POST /analyze/dl-research/correlate 并返回 job_id', async () => {
    mocked.post.mockResolvedValue({ data: { job_id: 'j1' } })
    const id = await startCorrelate({
      inputDiff: { x: '2800', y: '0010' },
      mask: { x: '5820', y: '4020' },
      rounds: 8, mode: 'keyed', n: 100,
      includeTheory: true,
    })
    expect(id).toBe('j1')
    expect(mocked.post).toHaveBeenCalledWith(
      '/analyze/dl-research/correlate',
      expect.objectContaining({ mode: 'keyed', n: 100, includeTheory: true }),
    )
  })

  it('getJob GET 作业状态', async () => {
    mocked.get.mockResolvedValue({ data: { status: 'running', progress: 0.5, result: null, error: null } })
    const st = await getJob('j1')
    expect(st.status).toBe('running')
    expect(mocked.get).toHaveBeenCalledWith('/analyze/dl-research/jobs/j1')
  })

  it('getBaselines 返回基线数组', async () => {
    mocked.get.mockResolvedValue({ data: { cipher: 'Speck-32', entries: [] } })
    const b = await getBaselines()
    expect(b.cipher).toBe('Speck-32')
  })

  it('packHex/unpackHex 与后端 (y<<16)|x 口径一致', () => {
    expect(packHex('7020', '6020')).toBe('60207020')
    expect(packHex('0008', '0008')).toBe('00080008')
    expect(unpackHex('60207020')).toEqual({ x: '7020', y: '6020' })
  })
})
```

- [ ] **Step 2: 运行确认失败**

Run: `cd frontend && npx vitest run src/api/analyze/dlResearch.test.ts`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 实现 dlResearch.ts**

```ts
// frontend/src/api/analyze/dlResearch.ts
import axios from 'axios'

const apiClient = axios.create({
  baseURL: 'http://localhost:8000',
  timeout: 30000, // 只有启动作业/查询状态/基线，都不做长计算
})

export interface XYPair { x: string; y: string }

export interface CorrelateParams {
  inputDiff: XYPair
  mask: XYPair
  rounds: number
  mode: 'keyless' | 'keyed'
  n?: number
  seed?: number
  includeTheory?: boolean
}

export interface KeyedKey { i: number; corr: number }

export interface CorrelateResult {
  type: 'result'
  mode: 'keyless' | 'keyed'
  corr?: number
  power2?: string | null
  mean?: number
  std?: number
  se?: number
  min?: number
  max?: number
  n?: number
  keys?: KeyedKey[]
  theory?: { correlation: number }
  elapsed_sec: number
}

export interface ThreeCutRow {
  delta: string
  mu: string
  p: number
  b: number
  q: number
  c: number
}

export interface ThreeCutResult {
  type: 'result'
  c_total_keyless: number
  power2?: string | null
  rows: ThreeCutRow[]
  keyed?: {
    n: number
    c_total_mean: number
    std: number
    top_rows: { delta: string; mu: string; b_mean: number; b_std: number; c_keyed: number }[]
  }
  elapsed_sec: number
}

export interface MaskRow { mask: string; c: number; power2?: string | null }

export interface MaskScanResult {
  type: 'result'
  singles: MaskRow[]
  pairs: MaskRow[]
  extras: MaskRow[]
  elapsed_sec: number
}

export interface DeltaRowFE { delta: string; count: number; prob: number }
export interface LinRowFE { mu: string; q: number }

export interface DlResearchJobStatus {
  status: 'running' | 'done' | 'error'
  progress: number
  result: Record<string, unknown> | null
  error: string | null
}

export interface BaselineEntry {
  rounds: number
  kind: 'literature' | 'ours' | 'calibration'
  source: string
  config: { dx: string | null; dy: string | null; mx: string | null; my: string | null }
  value_power2: number
  note: string
}

export interface Baselines { cipher: string; note: string; entries: BaselineEntry[] }

/** (mx,my) → hex8，口径 (y<<16)|x 与后端一致。 */
export function packHex(x: string, y: string): string {
  return ((parseInt(y, 16) << 16) | parseInt(x, 16)).toString(16).padStart(8, '0')
}

export function unpackHex(hex8: string): XYPair {
  const v = parseInt(hex8, 16)
  return { x: (v & 0xffff).toString(16).padStart(4, '0'), y: (v >>> 16).toString(16).padStart(4, '0') }
}

export async function startCorrelate(params: CorrelateParams) {
  const { data } = await apiClient.post<{ job_id: string }>('/analyze/dl-research/correlate', params)
  return data.job_id
}

export async function startDeltaDist(inputDiff: XYPair, rounds: number, topk = 64, threshold = 10) {
  const { data } = await apiClient.post<{ job_id: string }>('/analyze/dl-research/delta-dist', {
    inputDiff, rounds, topk, threshold,
  })
  return data.job_id
}

export async function startLinCorr(mus: string[], lam: string, rounds: number) {
  const { data } = await apiClient.post<{ job_id: string }>('/analyze/dl-research/lin-corr', {
    mus, lam, rounds,
  })
  return data.job_id
}

export async function startThreeCut(params: {
  inputDiff: XYPair
  lam: string
  r1: number; rm: number; r2: number
  deltas?: string[]
  mus: string[]
  mode: 'keyless' | 'keyed'
  n?: number
  topK?: number
}) {
  const { data } = await apiClient.post<{ job_id: string }>('/analyze/dl-research/three-cut', params)
  return data.job_id
}

export async function getJob(jobId: string) {
  const { data } = await apiClient.get<DlResearchJobStatus>(`/analyze/dl-research/jobs/${jobId}`)
  return data
}

export async function getBaselines() {
  const { data } = await apiClient.get<Baselines>('/analyze/dl-research/baselines')
  return data
}
```

- [ ] **Step 4: 运行测试确认通过**

Run: `npx vitest run src/api/analyze/dlResearch.test.ts`
Expected: PASS（4 用例）

- [ ] **Step 5: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add frontend/src/api/analyze/dlResearch.ts frontend/src/api/analyze/dlResearch.test.ts
git commit -m "feat(dl-research): 前端 API 客户端（作业端点 + 基线 + hex8 打包工具）"
```

---

### Task 2: 结果组件 DlResearchResult.vue

统一渲染三种作业形态（correlate / three-cut / mask-scan），数值列等宽字体、正负相关着色（规格 §6 视觉规范）。

**Files:**
- Create: `frontend/src/components/results/DlResearchResult.vue`
- Test: `frontend/src/components/results/DlResearchResult.test.ts`

- [ ] **Step 1: 写失败测试**

```ts
// frontend/src/components/results/DlResearchResult.test.ts
import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import DlResearchResult from './DlResearchResult.vue'

const correlate = {
  type: 'result', mode: 'keyed', mean: -0.0329, power2: '2^-4.8916',
  std: 0.00237, se: 0.000237, min: -0.0401, max: -0.0268, n: 100,
  elapsed_sec: 512.2,
}

const threeCut = {
  type: 'result', c_total_keyless: 8.7954e-6, power2: '2^-16.795',
  rows: [
    { delta: '80008000', mu: '00020000', p: 0.015625, b: -0.000211, q: 0.5, c: -8.27e-7 },
  ],
  elapsed_sec: 220.5,
}

const maskScan = {
  type: 'result',
  singles: [{ mask: '00080000', c: 0.02, power2: '2^-5.64' }],
  pairs: [{ mask: '00080008', c: 0.00996, power2: '2^-6.649' }],
  extras: [],
  elapsed_sec: 380.1,
}

describe('DlResearchResult', () => {
  it('correlate：显示均值/σ/CI 与 2^· 形式', () => {
    const w = mount(DlResearchResult, { props: { result: correlate, kind: 'correlate' } })
    expect(w.text()).toContain('2^-4.8916')
    expect(w.text()).toContain('100')
    expect(w.text()).toContain('keyed')
  })

  it('three-cut：行表含 p/b/q/c 列，负相关标色', () => {
    const w = mount(DlResearchResult, { props: { result: threeCut, kind: 'three-cut' } })
    expect(w.text()).toContain('80008000')
    expect(w.text()).toContain('2^-16.795')
    expect(w.find('.neg-corr').exists()).toBe(true)
  })

  it('mask-scan：首名掩码与 |C| 排序展示', () => {
    const w = mount(DlResearchResult, { props: { result: maskScan, kind: 'mask-scan' } })
    expect(w.text()).toContain('00080008')
    expect(w.text()).toContain('2^-6.649')
  })
})
```

- [ ] **Step 2: 运行确认失败**

Run: `npx vitest run src/components/results/DlResearchResult.test.ts`
Expected: FAIL（组件不存在）

- [ ] **Step 3: 实现 DlResearchResult.vue**

```vue
<!-- frontend/src/components/results/DlResearchResult.vue -->
<template>
  <div class="dl-research-result" data-testid="dl-research-result">
    <!-- correlate -->
    <template v-if="kind === 'correlate'">
      <el-descriptions :column="3" border size="small">
        <el-descriptions-item label="口径">{{ r.mode === 'keyed' ? `keyed（${r.n} key）` : 'keyless' }}</el-descriptions-item>
        <el-descriptions-item label="相关度">
          <span class="mono">{{ mode === 'keyed' ? fmt(r.mean) : fmt(r.corr) }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="|·|">{{ power2Str }}</el-descriptions-item>
        <el-descriptions-item v-if="r.mode === 'keyed'" label="σ">
          <span class="mono">{{ fmt(r.std) }}</span>
        </el-descriptions-item>
        <el-descriptions-item v-if="r.mode === 'keyed'" label="SE(均值)">
          <span class="mono">{{ fmt(r.se) }}</span>
        </el-descriptions-item>
        <el-descriptions-item v-if="r.theory" label="理论（矩阵法）">
          <span class="mono">{{ fmt(r.theory.correlation) }}</span>
        </el-descriptions-item>
      </el-descriptions>
    </template>

    <!-- three-cut -->
    <template v-else-if="kind === 'three-cut'">
      <el-alert type="info" :closable="false" class="ctotal">
        整段 keyless 真值 C = <span class="mono">{{ fmt(r.c_total_keyless) }}</span>
        <template v-if="r.power2">（{{ r.power2 }}）</template>
        <template v-if="r.keyed">；keyed 均值 <span class="mono">{{ fmt(r.keyed.c_total_mean) }}</span>（{{ r.keyed.n }} key，σ {{ fmt(r.keyed.std) }}）</template>
      </el-alert>
      <el-table :data="r.rows" size="small" max-height="360">
        <el-table-column prop="delta" label="δ" width="110" class-name="mono" />
        <el-table-column prop="mu" label="μ" width="110" class-name="mono" />
        <el-table-column label="p" width="110">
          <template #default="{ row }"><span class="mono">{{ fmt(row.p) }}</span></template>
        </el-table-column>
        <el-table-column label="b" width="110">
          <template #default="{ row }">
            <span class="mono" :class="{ 'neg-corr': row.b < 0 }">{{ fmt(row.b) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="q" width="90">
          <template #default="{ row }"><span class="mono">{{ fmt(row.q) }}</span></template>
        </el-table-column>
        <el-table-column label="c = p·b·q²">
          <template #default="{ row }">
            <span class="mono" :class="{ 'neg-corr': row.c < 0 }">{{ fmt(row.c) }}</span>
          </template>
        </el-table-column>
      </el-table>
      <el-table v-if="r.keyed?.top_rows?.length" :data="r.keyed.top_rows" size="small" max-height="240">
        <el-table-column prop="delta" label="δ（keyed top）" width="130" class-name="mono" />
        <el-table-column prop="mu" label="μ" width="130" class-name="mono" />
        <el-table-column label="b 均值">
          <template #default="{ row }"><span class="mono">{{ fmt(row.b_mean) }} ±{{ fmt(row.b_std) }}</span></template>
        </el-table-column>
        <el-table-column label="c（keyed）">
          <template #default="{ row }">
            <span class="mono" :class="{ 'neg-corr': row.c_keyed < 0 }">{{ fmt(row.c_keyed) }}</span>
          </template>
        </el-table-column>
      </el-table>
    </template>

    <!-- mask-scan -->
    <template v-else>
      <el-tabs>
        <el-tab-pane label="两比特掩码">
          <el-table :data="r.pairs.slice(0, 50)" size="small" max-height="360">
            <el-table-column label="掩码 (x/y)">
              <template #default="{ row }">
                <span class="mono">{{ prettyMask(row.mask) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="C">
              <template #default="{ row }">
                <span class="mono" :class="{ 'neg-corr': row.c < 0 }">{{ fmt(row.c) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="|C|">
              <template #default="{ row }"><span class="mono">{{ row.power2 ?? '-' }}</span></template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
        <el-tab-pane label="单比特掩码">
          <el-table :data="r.singles" size="small" max-height="360">
            <el-table-column label="掩码 (x/y)">
              <template #default="{ row }"><span class="mono">{{ prettyMask(row.mask) }}</span></template>
            </el-table-column>
            <el-table-column label="C">
              <template #default="{ row }">
                <span class="mono" :class="{ 'neg-corr': row.c < 0 }">{{ fmt(row.c) }}</span>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
        <el-tab-pane v-if="r.extras?.length" :label="`额外掩码（${r.extras.length}）`">
          <el-table :data="r.extras" size="small" max-height="360">
            <el-table-column label="掩码 (x/y)">
              <template #default="{ row }"><span class="mono">{{ prettyMask(row.mask) }}</span></template>
            </el-table-column>
            <el-table-column label="C">
              <template #default="{ row }">
                <span class="mono" :class="{ 'neg-corr': row.c < 0 }">{{ fmt(row.c) }}</span>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </template>

    <div class="elapsed">耗时 {{ r.elapsed_sec.toFixed(1) }} s</div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { unpackHex, type CorrelateResult, type MaskScanResult, type ThreeCutResult } from '@/api/analyze/dlResearch'

const props = defineProps<{
  result: CorrelateResult | ThreeCutResult | MaskScanResult
  kind: 'correlate' | 'three-cut' | 'mask-scan'
}>()

const r = computed(() => props.result as Record<string, any>)

function fmt(v: number | null | undefined): string {
  if (v === null || v === undefined) return '-'
  if (v !== 0 && Math.abs(v) < 1e-4) return v.toExponential(4)
  return Number(v.toFixed(6)).toString()
}

function prettyMask(hex8: string): string {
  const { x, y } = unpackHex(hex8)
  return `${x}/${y}`
}

const power2Str = computed(() => (r.value as CorrelateResult).power2 ?? '-')
</script>

<style scoped lang="scss">
.mono {
  font-family: var(--font-mono, monospace);
}

.neg-corr {
  color: var(--danger, #c0392b);
}

.ctotal {
  margin-bottom: 12px;
}

.elapsed {
  margin-top: 8px;
  font-size: 12px;
  color: var(--text-muted, #94a3b8);
}
</style>
```

- [ ] **Step 4: 运行测试确认通过**

Run: `npx vitest run src/components/results/DlResearchResult.test.ts`
Expected: PASS（3 用例；需要 ElementPlus 插件则 mount 时加 `global: { plugins: [ElementPlus] }`——先跑，若 el-* 未注册报错再补）

- [ ] **Step 5: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add frontend/src/components/results/DlResearchResult.vue frontend/src/components/results/DlResearchResult.test.ts
git commit -m "feat(dl-research): 结果组件——correlate/three-cut/mask-scan 三形态渲染"
```

---

### Task 3: 流水线面板 DlResearchPanel.vue

**Files:**
- Create: `frontend/src/views/analysis-modes/DlResearchPanel.vue`
- Test: `frontend/src/views/analysis-modes/DlResearchPanel.test.ts`
- Modify: `frontend/src/config/analysisModes.ts`（注册新模式，放在「差分线性分解」之前）

- [ ] **Step 1: 写失败测试（stub 掉 API 与结果组件，测步骤流转与 payload 组装）**

```ts
// frontend/src/views/analysis-modes/DlResearchPanel.test.ts
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

vi.mock('@/components/analysis/ConfigPageLayout.vue', () => ({
  default: { template: '<div><slot name="content" /><slot name="summary" /></div>' },
}))
vi.mock('@/components/analysis/ConfigCard.vue', () => ({
  default: { props: ['title', 'cardId', 'index'], template: '<div><slot /></div>' },
}))
vi.mock('@/components/analysis/ParamCard.vue', () => ({
  default: { props: ['label', 'hint'], template: '<div><span>{{ label }}</span><slot /></div>' },
}))
vi.mock('@/components/analysis/SummaryPanel.vue', () => ({
  default: { template: '<div><slot name="actions" /></div>' },
}))
vi.mock('@/components/results/DlResearchResult.vue', () => ({
  default: { template: '<div data-testid="dl-research-result" />' },
}))

const { startCorrelateSpy, startThreeCutSpy, getBaselinesSpy, getJobSpy } = vi.hoisted(() => ({
  startCorrelateSpy: vi.fn(),
  startThreeCutSpy: vi.fn(),
  getBaselinesSpy: vi.fn(),
  getJobSpy: vi.fn(),
}))

vi.mock('@/api/analyze/dlResearch', async (importOriginal) => {
  const orig = await importOriginal<typeof import('@/api/analyze/dlResearch')>()
  return {
    ...orig,
    startCorrelate: startCorrelateSpy,
    startThreeCut: startThreeCutSpy,
    getBaselines: getBaselinesSpy,
    getJob: getJobSpy,
  }
})

import DlResearchPanel from './DlResearchPanel.vue'

describe('DlResearchPanel', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    startCorrelateSpy.mockReset().mockResolvedValue('job-1')
    startThreeCutSpy.mockReset().mockResolvedValue('job-2')
    getBaselinesSpy.mockReset().mockResolvedValue({
      cipher: 'Speck-32', note: '', entries: [
        { rounds: 8, kind: 'literature', source: 'LJC', config: { dx: '0040', dy: '0000', mx: '7020', my: '6020' }, value_power2: -5.4865, note: '' },
      ],
    })
    getJobSpy.mockReset().mockResolvedValue({
      status: 'done', progress: 1,
      result: { type: 'result', mode: 'keyless', corr: 0.25, elapsed_sec: 1.2 },
      error: null,
    })
  })

  function mountPanel() {
    return mount(DlResearchPanel)
  }

  it('四步步骤条渲染，默认第 3 步（组合计算）', async () => {
    const w = await mountPanel()
    await flushPromises()
    const steps = w.findAll('.step-btn')
    expect(steps.map((s) => s.text())).toEqual(['① 差分候选', '② 线性候选', '③ 组合计算', '④ 评测对比'])
    expect(w.vm.activeStep).toBe(3)
  })

  it('直算模式：POST correlate，参数含 includeTheory 与 mode', async () => {
    const w = await mountPanel()
    await flushPromises()
    const vm = w.vm as any
    vm.form.dx = '2800'
    vm.form.dy = '0010'
    vm.form.mx = '5820'
    vm.form.my = '4020'
    vm.form.rounds = 8
    vm.form.mode = 'keyed'
    await vm.submitCorrelate()
    await flushPromises()
    expect(startCorrelateSpy).toHaveBeenCalledWith(expect.objectContaining({
      inputDiff: { x: '2800', y: '0010' },
      mask: { x: '5820', y: '4020' },
      rounds: 8, mode: 'keyed', includeTheory: true,
    }))
  })

  it('三切模式：勾选的 δ×μ 与切分传给 three-cut，λ 打包为 hex8', async () => {
    const w = await mountPanel()
    await flushPromises()
    const vm = w.vm as any
    vm.selectedDeltas = ['81028100']
    vm.selectedMus = ['00020000']
    vm.form.lamX = '7020'
    vm.form.lamY = '6020'
    vm.form.r1 = 4; vm.form.rm = 5; vm.form.r2 = 2
    await vm.submitThreeCut()
    await flushPromises()
    expect(startThreeCutSpy).toHaveBeenCalledWith(expect.objectContaining({
      lam: '60207020',
      deltas: ['81028100'],
      mus: ['00020000'],
      r1: 4, rm: 5, r2: 2,
      mode: 'keyless',
    }))
  })

  it('评测对比步骤展示文献基线表', async () => {
    const w = await mountPanel()
    await flushPromises()
    const vm = w.vm as any
    vm.activeStep = 4
    await vm.$nextTick()
    await flushPromises()
    expect(w.text()).toContain('LJC')
    expect(w.text()).toContain('2^-5.4865')
  })
})
```

- [ ] **Step 2: 运行确认失败**

Run: `npx vitest run src/views/analysis-modes/DlResearchPanel.test.ts`
Expected: FAIL（组件不存在）

- [ ] **Step 3: 实现 DlResearchPanel.vue**

```vue
<!-- frontend/src/views/analysis-modes/DlResearchPanel.vue -->
<template>
  <ConfigPageLayout
    title="DL 区分器研究"
    subtitle="差分候选 → 线性候选 → 组合计算 → 评测对比（引擎全枚举，keyed 与文献同口径）"
  >
    <template #content>
      <nav class="step-nav">
        <button
          v-for="s in steps"
          :key="s.n"
          type="button"
          class="step-btn"
          :class="{ 'is-active': activeStep === s.n, 'is-done': activeStep > s.n }"
          @click="activeStep = s.n"
        >
          {{ s.label }}
        </button>
      </nav>

      <!-- ① 差分候选 -->
      <ConfigCard v-show="activeStep === 1" title="① 差分候选 δ" card-id="dlr-delta" :index="1">
        <ParamCard label="输入差分 Δ_in" hint="两个 16 位字（十六进制）">
          <div class="xy-row">
            <el-input v-model="form.dx" maxlength="4" placeholder="0211" />
            <span>/</span>
            <el-input v-model="form.dy" maxlength="4" placeholder="0a04" />
          </div>
        </ParamCard>
        <ParamCard label="切点轮数 r₁" hint="δ 在第 r₁ 轮边界取">
          <el-input-number v-model="form.r1" :min="1" :max="8" />
        </ParamCard>
        <ParamCard label="概率阈值" hint="只列 Pr ≥ 2^-该值的 δ">
          <el-input-number v-model="deltaThreshold" :min="4" :max="20" />
        </ParamCard>
        <el-button :loading="deltaRunning" @click="submitDeltaDist">枚举 δ 候选</el-button>
        <el-alert v-if="deltaError" :title="deltaError" type="error" :closable="false" />
        <el-table v-if="deltaRows.length" :data="deltaRows" size="small" max-height="300">
          <el-table-column type="selection" width="42" :selectable="() => true" @select-all="onDeltaSelectAll" @select="onDeltaSelect" />
          <el-table-column label="δ (x/y)">
            <template #default="{ row }"><span class="mono">{{ pretty(row.delta) }}</span></template>
          </el-table-column>
          <el-table-column label="Pr[δ]" prop="prob" />
        </el-table>
        <ParamCard label="或手填 δ 列表" hint="hex8 空格分隔（(y<<16)|x 打包）">
          <el-input v-model="deltaManual" placeholder="81028100 80008000" />
        </ParamCard>
      </ConfigCard>

      <!-- ② 线性候选 -->
      <ConfigCard v-show="activeStep === 2" title="② 线性候选 μ" card-id="dlr-mu" :index="2">
        <ParamCard label="输出掩码 λ_out" hint="两字十六进制；内部打包 (y<<16)|x">
          <div class="xy-row">
            <el-input v-model="form.lamX" maxlength="4" placeholder="7020" />
            <span>/</span>
            <el-input v-model="form.lamY" maxlength="4" placeholder="6020" />
          </div>
        </ParamCard>
        <ParamCard label="末段轮数 r₂" hint="q(μ) 在最后 r₂ 轮上取">
          <el-input-number v-model="form.r2" :min="1" :max="6" />
        </ParamCard>
        <ParamCard label="μ 候选列表" hint="hex8 空格分隔；可用「精确补全 q」按当前 λ/r₂ 算精确相关度">
          <el-input v-model="muManual" placeholder="00020000 60008000" />
        </ParamCard>
        <el-button :loading="linRunning" @click="submitLinCorr">精确补全 q</el-button>
        <el-alert v-if="linError" :title="linError" type="error" :closable="false" />
        <el-table v-if="linRows.length" :data="linRows" size="small" max-height="300">
          <el-table-column label="μ (x/y)">
            <template #default="{ row }"><span class="mono">{{ pretty(row.mu) }}</span></template>
          </el-table-column>
          <el-table-column label="q" prop="q" />
        </el-table>
      </ConfigCard>

      <!-- ③ 组合计算 -->
      <ConfigCard v-show="activeStep === 3" title="③ 组合计算" card-id="dlr-compute" :index="3">
        <el-radio-group v-model="computeMode">
          <el-radio-button value="correlate">直算相关度</el-radio-button>
          <el-radio-button value="three-cut">三切拼接</el-radio-button>
        </el-radio-group>

        <template v-if="computeMode === 'correlate'">
          <ParamCard label="总轮数">
            <el-input-number v-model="form.rounds" :min="1" :max="12" />
          </ParamCard>
          <ParamCard label="口径" hint="keyed=100 随机 master key 精确均值（与文献同口径）；keyless 仅参照">
            <el-radio-group v-model="form.mode">
              <el-radio value="keyless">keyless</el-radio>
              <el-radio value="keyed">keyed</el-radio>
            </el-radio-group>
          </ParamCard>
          <ParamCard v-if="form.mode === 'keyed'" label="key 数">
            <el-input-number v-model="form.n" :min="1" :max="1000" />
          </ParamCard>
          <el-button type="primary" :loading="running" data-testid="dlr-correlate" @click="submitCorrelate">
            计算相关度（附理论值）
          </el-button>
        </template>

        <template v-else>
          <ParamCard label="切分 r₁+r_m+r₂" hint="总和 = 总轮数，≤12">
            <div class="xy-row">
              <el-input-number v-model="form.r1" :min="1" :max="8" />
              <span>+</span>
              <el-input-number v-model="form.rm" :min="1" :max="8" />
              <span>+</span>
              <el-input-number v-model="form.r2" :min="1" :max="6" />
            </div>
          </ParamCard>
          <ParamCard label="口径">
            <el-radio-group v-model="form.mode">
              <el-radio value="keyless">keyless（快）</el-radio>
              <el-radio value="keyed">keyed（top-K 对补 100-key）</el-radio>
            </el-radio-group>
          </ParamCard>
          <div class="combo-note mono">已选 δ {{ selectedDeltas.length }} 个 × μ {{ selectedMus.length }} 个 = {{ selectedDeltas.length * selectedMus.length }} 组合</div>
          <el-button type="primary" :loading="running" data-testid="dlr-threecut" @click="submitThreeCut">
            三切计算 p·b·q²
          </el-button>
        </template>

        <el-progress v-if="running" :percentage="Math.round(progress * 100)" :stroke-width="14" />
        <el-alert v-if="jobError" :title="jobError" type="error" :closable="false" />
        <DlResearchResult v-if="result" :result="result" :kind="resultKind" />
      </ConfigCard>

      <!-- ④ 评测对比 -->
      <ConfigCard v-show="activeStep === 4" title="④ 评测对比（文献基线）" card-id="dlr-baseline" :index="4">
        <el-table :data="baselines" size="small">
          <el-table-column prop="rounds" label="轮数" width="60" />
          <el-table-column label="类别" width="90">
            <template #default="{ row }">
              <el-tag :type="row.kind === 'ours' ? 'success' : row.kind === 'literature' ? 'info' : 'warning'" size="small">
                {{ { ours: '我方', literature: '文献', calibration: '校准' }[row.kind as string] }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="source" label="来源" min-width="160" />
          <el-table-column label="配置 (Δ/λ)">
            <template #default="{ row }">
              <span class="mono">
                {{ row.config.dx ? `${row.config.dx}/${row.config.dy} + ${row.config.mx}/${row.config.my}` : '—' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="|C|" width="110">
            <template #default="{ row }"><span class="mono">2^{{ row.value_power2 }}</span></template>
          </el-table-column>
          <el-table-column prop="note" label="备注" min-width="200" show-overflow-tooltip />
        </el-table>
      </ConfigCard>
    </template>

    <template #summary>
      <SummaryPanel :items="summaryItems" />
    </template>
  </ConfigPageLayout>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import ConfigPageLayout from '@/components/analysis/ConfigPageLayout.vue'
import ConfigCard from '@/components/analysis/ConfigCard.vue'
import ParamCard from '@/components/analysis/ParamCard.vue'
import SummaryPanel from '@/components/analysis/SummaryPanel.vue'
import DlResearchResult from '@/components/results/DlResearchResult.vue'
import {
  getBaselines, getJob, packHex, unpackHex,
  startCorrelate, startDeltaDist, startLinCorr, startThreeCut,
  type BaselineEntry, type CorrelateResult, type DeltaRowFE,
  type DlResearchJobStatus, type LinRowFE, type MaskScanResult, type ThreeCutResult,
} from '@/api/analyze/dlResearch'
import { useResultsStore } from '@/stores/useResultsStore'

const POLL_MS = 2000
const HEX4 = /^[0-9a-fA-F]{1,4}$/

const steps = [
  { n: 1, label: '① 差分候选' },
  { n: 2, label: '② 线性候选' },
  { n: 3, label: '③ 组合计算' },
  { n: 4, label: '④ 评测对比' },
] as const

const activeStep = ref(3) // 组合计算是主入口；①②为它供料（spec §3：直算=跳过①②）
const computeMode = ref<'correlate' | 'three-cut'>('correlate')

const form = reactive({
  dx: '0211', dy: '0a04',
  mx: '0008', my: '0008',
  lamX: '7020', lamY: '6020',
  r1: 3, rm: 6, r2: 2,
  rounds: 8,
  mode: 'keyless' as 'keyless' | 'keyed',
  n: 100,
})

const deltaThreshold = ref(10)
const deltaManual = ref('')
const muManual = ref('')
const deltaRows = ref<DeltaRowFE[]>([])
const linRows = ref<LinRowFE[]>([])
const selectedDeltas = ref<string[]>([])
const selectedMus = ref<string[]>([])
const baselines = ref<BaselineEntry[]>([])

const deltaRunning = ref(false)
const linRunning = ref(false)
const running = ref(false)
const progress = ref(0)
const deltaError = ref('')
const linError = ref('')
const jobError = ref('')
const result = ref<CorrelateResult | ThreeCutResult | MaskScanResult | null>(null)
const resultKind = ref<'correlate' | 'three-cut' | 'mask-scan'>('correlate')

let timer: ReturnType<typeof setInterval> | null = null

function stopPolling() {
  if (timer !== null) { clearInterval(timer); timer = null }
}
onBeforeUnmount(stopPolling)

onMounted(async () => {
  try {
    baselines.value = (await getBaselines()).entries
  } catch { /* 基线加载失败不阻塞页面 */ }
})

function pretty(hex8: string): string {
  const { x, y } = unpackHex(hex8)
  return `${x}/${y}`
}

const parsedDeltas = computed(() =>
  (deltaManual.value.trim() ? deltaManual.value.trim().split(/\s+/) : selectedDeltas.value))
const parsedMus = computed(() =>
  muManual.value.trim() ? muManual.value.trim().split(/\s+/) : selectedMus.value)

const summaryItems = computed(() => [
  { label: '算法', value: 'Speck-32' },
  { label: 'λ_out', value: `${form.lamX}/${form.lamY}` },
  { label: '口径', value: form.mode },
  { label: '已选 δ×μ', value: `${parsedDeltas.value.length}×${parsedMus.value.length}` },
])

async function poll(jobId: string, kind: 'correlate' | 'three-cut') {
  const st: DlResearchJobStatus = await getJob(jobId)
  progress.value = st.progress
  if (st.status === 'done') {
    stopPolling()
    running.value = false
    resultKind.value = kind
    result.value = st.result as CorrelateResult
    useResultsStore().addDlResearch({ kind, result: st.result })
  } else if (st.status === 'error') {
    stopPolling()
    running.value = false
    jobError.value = st.error || '作业失败'
  }
}

function startPolling(jobId: string, kind: 'correlate' | 'three-cut') {
  stopPolling()
  timer = setInterval(() => void poll(jobId, kind).catch((e) => {
    stopPolling(); running.value = false
    jobError.value = e instanceof Error ? e.message : '查询作业失败'
  }), POLL_MS)
  void poll(jobId, kind)
}

async function submitCorrelate() {
  jobError.value = ''
  if (!HEX4.test(form.dx) || !HEX4.test(form.dy) || !HEX4.test(form.mx) || !HEX4.test(form.my)) {
    jobError.value = '差分/掩码必须是 1-4 位十六进制'
    return
  }
  running.value = true
  progress.value = 0
  result.value = null
  try {
    const jobId = await startCorrelate({
      inputDiff: { x: form.dx, y: form.dy },
      mask: { x: form.mx, y: form.my },
      rounds: form.rounds, mode: form.mode,
      n: form.mode === 'keyed' ? form.n : undefined,
      includeTheory: true,
    })
    startPolling(jobId, 'correlate')
  } catch (e) {
    running.value = false
    jobError.value = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      || (e instanceof Error ? e.message : '启动作业失败')
  }
}

async function submitThreeCut() {
  jobError.value = ''
  const mus = parsedMus.value
  if (!mus.length) { jobError.value = 'μ 列表为空（先在②填或选）'; return }
  if (!HEX4.test(form.dx) || !HEX4.test(form.dy)) { jobError.value = 'Δ_in 非法'; return }
  if (form.r1 + form.rm + form.r2 > 12) { jobError.value = 'r1+rm+r2 超过 12'; return }
  running.value = true
  progress.value = 0
  result.value = null
  try {
    const jobId = await startThreeCut({
      inputDiff: { x: form.dx, y: form.dy },
      lam: packHex(form.lamX, form.lamY),
      r1: form.r1, rm: form.rm, r2: form.r2,
      deltas: parsedDeltas.value.length ? parsedDeltas.value : undefined,
      mus,
      mode: form.mode,
      n: form.mode === 'keyed' ? form.n : undefined,
    })
    startPolling(jobId, 'three-cut')
  } catch (e) {
    running.value = false
    jobError.value = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      || (e instanceof Error ? e.message : '启动作业失败')
  }
}

async function submitDeltaDist() {
  deltaError.value = ''
  deltaRunning.value = true
  deltaRows.value = []
  try {
    const jobId = await startDeltaDist({ x: form.dx, y: form.dy }, form.r1, 64, deltaThreshold.value)
    const done = await waitFor(jobId)
    deltaRows.value = ((done.result as { rows: DeltaRowFE[] }).rows) ?? []
    selectedDeltas.value = deltaRows.value.slice(0, 8).map((r) => r.delta)
  } catch (e) {
    deltaError.value = e instanceof Error ? e.message : 'δ 枚举失败'
  } finally {
    deltaRunning.value = false
  }
}

async function submitLinCorr() {
  linError.value = ''
  const mus = parsedMus.value
  if (!mus.length) { linError.value = 'μ 列表为空'; return }
  linRunning.value = true
  linRows.value = []
  try {
    const jobId = await startLinCorr(mus, packHex(form.lamX, form.lamY), form.r2)
    const done = await waitFor(jobId)
    linRows.value = ((done.result as { rows: LinRowFE[] }).rows) ?? []
    selectedMus.value = mus
  } catch (e) {
    linError.value = e instanceof Error ? e.message : 'q 补全失败'
  } finally {
    linRunning.value = false
  }
}

/** ①②的小作业同步等待（分钟级，占住同一个作业槽）。 */
function waitFor(jobId: string): Promise<DlResearchJobStatus> {
  return new Promise((resolve, reject) => {
    const t = setInterval(async () => {
      try {
        const st = await getJob(jobId)
        if (st.status === 'done') { clearInterval(t); resolve(st) }
        else if (st.status === 'error') { clearInterval(t); reject(new Error(st.error || '作业失败')) }
      } catch (e) { clearInterval(t); reject(e as Error) }
    }, POLL_MS)
  })
}

function onDeltaSelect(rows: DeltaRowFE[]) { selectedDeltas.value = rows.map((r) => r.delta) }
function onDeltaSelectAll(rows: DeltaRowFE[]) { selectedDeltas.value = rows.map((r) => r.delta) }

defineExpose({
  activeStep, form, selectedDeltas, selectedMus,
  submitCorrelate, submitThreeCut,
})
</script>

<style scoped lang="scss">
.step-nav {
  display: flex;
  gap: 8px;
  margin-bottom: 16px;

  .step-btn {
    padding: 8px 16px;
    border: 1px solid var(--border);
    border-radius: 8px;
    background: var(--bg-card);
    color: var(--text-secondary);
    cursor: pointer;

    &.is-active {
      border-color: var(--accent);
      color: var(--accent);
      font-weight: 600;
    }

    &.is-done {
      color: var(--text-primary);
    }
  }
}

.xy-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.mono {
  font-family: var(--font-mono, monospace);
}

.combo-note {
  margin: 8px 0;
  font-size: 12px;
  color: var(--text-secondary);
}
</style>
```

- [ ] **Step 4: 运行测试确认通过**

Run: `npx vitest run src/views/analysis-modes/DlResearchPanel.test.ts`
Expected: PASS（4 用例；若 el-table selection 事件细节导致勾选用例不稳，允许把该用例改为只测 `selectedDeltas` 赋值路径——但四个主用例必须保留）

- [ ] **Step 5: 注册分析模式**

`src/config/analysisModes.ts` 的 `ANALYSIS_MODES` 数组在 `path-search` 之后插入：

```ts
  {
    key: 'dl-research',
    label: 'DL 区分器研究',
    title: 'DL 区分器研究',
    icon: FlaskConical,
    component: () => import('@/views/analysis-modes/DlResearchPanel.vue'),
  },
```

import 行补 `FlaskConical`（lucide-vue-next）。

- [ ] **Step 6: 全量回归**

Run: `npx vitest run && npm run type-check`
Expected: 测试全绿（analysisModes.test 的 key 唯一性自动覆盖新模式）；type-check 不新增错误（基线 92）。

- [ ] **Step 7: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add frontend/src/views/analysis-modes/DlResearchPanel.vue frontend/src/views/analysis-modes/DlResearchPanel.test.ts frontend/src/config/analysisModes.ts
git commit -m "feat(dl-research): 四步流水线面板 + 分析模式注册"
```

---

### Task 4: 结果历史接入

**Files:**
- Modify: `frontend/src/stores/useResultsStore.ts`（ResultsHistory 加 dlResearch 字段 + addDlResearch）
- Modify: `frontend/src/views/ResultsHistory.vue`（标签 + 详情渲染）
- Test: 修改 `frontend/src/views/ResultsHistory.test.ts`（追加用例）

- [ ] **Step 1: 追加失败测试**

在 `ResultsHistory.test.ts` 末尾追加（沿用该文件已有的 store 初始化方式）：

```ts
import { useResultsStore } from '@/stores/useResultsStore'

describe('ResultsHistory DL 研究条目', () => {
  it('addDlResearch 落历史并显示「DL 研究」标签', async () => {
    const store = useResultsStore()
    store.addDlResearch({
      kind: 'correlate',
      result: { type: 'result', mode: 'keyless', corr: 0.25, elapsed_sec: 1.2 },
    })
    const wrapper = mount(ResultsHistory, { global: { plugins: [ElementPlus] } })
    await flushPromises()
    expect(wrapper.text()).toContain('DL 研究')
  })
})
```

（import/mount 等若文件已有则复用；断言核心是标签出现且不崩溃。）

- [ ] **Step 2: 运行确认失败**

Run: `npx vitest run src/views/ResultsHistory.test.ts`
Expected: FAIL（addDlResearch 不存在）

- [ ] **Step 3: 实现 store 与视图改动**

`useResultsStore.ts`：

- import 追加：`import type { CorrelateResult, MaskScanResult, ThreeCutResult } from '@/api/analyze/dlResearch'`
- `ResultsHistory` 接口加字段（dl 之后）：

```ts
  /** DL 区分器研究结果（correlate/three-cut/mask-scan 三形态）。 */
  dlResearch?: { kind: 'correlate' | 'three-cut' | 'mask-scan'; result: CorrelateResult | ThreeCutResult | MaskScanResult }
```

- `addDlDecomposition` 之后新增：

```ts
  /** 记录一次 DL 区分器研究结果到历史。 */
  const addDlResearch = (payload: {
    kind: 'correlate' | 'three-cut' | 'mask-scan'
    result: CorrelateResult | ThreeCutResult | MaskScanResult
  }) => {
    const historyItem: ResultsHistory = {
      id: generateId(),
      timestamp: new Date(),
      algorithm: 'Speck-32',
      rounds: 0,
      status: 'sat',
      paths_count: 0,
      execution_time: (payload.result as { elapsed_sec?: number }).elapsed_sec ?? 0,
      dlResearch: payload,
    }
    historyResults.value.unshift(historyItem)
    if (historyResults.value.length > MAX_HISTORY) {
      historyResults.value = historyResults.value.slice(0, MAX_HISTORY)
    }
    saveToStorage()
  }
```

- return 列表加 `addDlResearch`。

`ResultsHistory.vue`：仿 `dl` 的处理——

- 标签列加：`<el-tag v-if="row.dlResearch" type="success" size="small">DL 研究</el-tag>`
- 详情区加：`<DlResearchResult v-if="detailDlResearch" :result="detailDlResearch.result" :kind="detailDlResearch.kind" />`
- script 加 `detailDlResearch` ref（`row.dlResearch ?? null`）与组件 import。

- [ ] **Step 4: 运行测试确认通过 + 全量回归**

Run: `npx vitest run && npm run type-check`
Expected: 全绿；type-check 无新增。

- [ ] **Step 5: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add frontend/src/stores/useResultsStore.ts frontend/src/views/ResultsHistory.vue frontend/src/views/ResultsHistory.test.ts
git commit -m "feat(dl-research): 结果落历史——store 字段 + 历史页标签与详情"
```

---

### Task 5: 浏览器验收 + CHANGELOG

- [ ] **Step 1: 起 dev server（已在 5173 则复用），逐项核对**

1. `/analysis/dl-research` — 顶栏出现「DL 区分器研究」（第三个标签），四步步骤条默认停在③。
2. 步骤④ — 文献基线表显示 LJC/Bellini/Niu/Gong 条目与我方配置。
3. 直算小跑通（1 轮 keyless ≈ 15 s）：`dx=0000,dy=0000,mx=0001,my=0000,rounds=1` → C=1、理论值同示。
4. 三切小跑通（r1=1,rm=1,r2=1，deltas 手填 `00000000`，mus `00000000`）→ 结果表渲染。
5. `/results` — 上述两条落历史，标签「DL 研究」，详情可打开。
6. 截图留档（发现问题修复后与修复一起提交）。

- [ ] **Step 2: CHANGELOG 追加 Phase 3 条目并提交**

```markdown
### 新增：DL 区分器研究流水线（Phase 3）

- 新分析模式「DL 区分器研究」：①差分候选（delta-dist 精确枚举/手填）→ ②线性候选（lin-corr 精确 q）→
  ③组合计算（直算 correlate 含理论值 / 三切 p·b·q²）→ ④评测对比（内置文献基线表）。
- correlate 支持 includeTheory（复用 dl_decomposition 的论文矩阵法，毫秒级）。
- 结果组件三形态渲染（等宽数值列、负相关着色）；结果落「分析结果历史」。
```

```bash
cd /home/asuka/CryptoPlatform && git add CHANGELOG.md && git commit -m "docs(changelog): Phase 3 DL 区分器研究流水线"
```
