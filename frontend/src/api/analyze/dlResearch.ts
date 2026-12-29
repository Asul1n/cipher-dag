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
  /** 并发 worker 数（1..CPU）；缺省由后端取 min(CPU,12) */
  jobs?: number
}

export interface KeyedKey { i: number; corr: number }

export interface CorrelateResult {
  type: 'result'
  mode: 'keyless' | 'keyed'
  /** 触发本次计算的配置回显（引擎 result.params） */
  params?: {
    dx: string; dy: string; mx: string; my: string; rounds: number
  }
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

/** p/q 的取值来源：STP trail 权重 / ①②精确枚举 / 三切内现场补算 */
export type LayerSource = 'stp' | 'exact' | 'engine'

export const LAYER_SOURCE_LABELS: Record<LayerSource, string> = {
  stp: 'STP',
  exact: '枚举',
  engine: '现场',
}

export interface ThreeCutRow {
  delta: string
  mu: string
  /** 该行 δ 的来源 Δ_in / μ 的来源 λ_out（items 模式逐行回显） */
  dx?: string
  dy?: string
  lam?: string
  p: number
  b: number
  q: number
  c: number
  /** p/q 取值来源（旧结果缺省时按「现场」显示） */
  p_source?: LayerSource
  q_source?: LayerSource
}

export interface ThreeCutTotal { dx: string; dy: string; lam: string; c: number; power2?: string | null }

export interface ThreeCutResult {
  type: 'result'
  /** 触发本次计算的配置回显（引擎 result.params） */
  params?: {
    dx?: string; dy?: string; lam?: string
    r1: number; rm: number; r2: number
    mode: 'keyless' | 'keyed'
    /** items 模式（逐候选携带来源端） */
    items?: boolean
    /** 来源对超过 maxTotalPairs：totals 只计算了上限内的前 N 对 */
    pairs_truncated?: boolean
    /** 真值 C 逐对计算上限；0 = 全部来源对 */
    maxTotalPairs?: number
    /** 本次可选来源对总数（items 模式） */
    totalPairs?: number
  }
  c_total_keyless?: number
  power2?: string | null
  /** items 模式：整段真值按 (Δ_in, λ_out) 来源对逐对给出 */
  totals?: ThreeCutTotal[]
  rows: ThreeCutRow[]
  /** 失配警告（如 p/q 全 0：来源轮数与当前切分不一致） */
  warnings?: string[]
  keyed?: {
    n: number
    c_total_mean?: number
    power2?: string | null
    std?: number
    top_rows: { delta: string; mu: string; dx?: string; dy?: string; lam?: string; b_mean: number; b_std: number; c_keyed: number }[]
  }
  elapsed_sec: number
}

export interface MaskRow { mask: string; c: number; power2?: string | null }

export interface MaskScanResult {
  type: 'result'
  params?: { dx: string; dy: string; rounds: number; extra_count: number }
  singles: MaskRow[]
  pairs: MaskRow[]
  extras: MaskRow[]
  elapsed_sec: number
}

export interface DeltaRowFE { delta: string; count: number; prob: number; dx?: string; dy?: string }
export interface DeltaItem { dx: string; dy: string; delta: string }
export interface LinRowFE { mu: string; q: number }

export interface DlResearchJobStatus {
  status: 'running' | 'done' | 'error' | 'interrupted'
  progress: number
  /** 引擎阶段：sample|count|scan|p|q|b|c_total|keyed */
  stage?: string | null
  /** 阶段明细（如「密钥 12」） */
  note?: string | null
  /** 作业事件日志文件（NDJSON，服务端路径） */
  log_file?: string | null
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
  return (((parseInt(y, 16) << 16) | parseInt(x, 16)) >>> 0)
    .toString(16)
    .padStart(8, '0')
}

export function unpackHex(hex8: string): XYPair {
  const v = parseInt(hex8, 16)
  return {
    x: (v & 0xffff).toString(16).padStart(4, '0'),
    y: (v >>> 16).toString(16).padStart(4, '0'),
  }
}

export async function startCorrelate(params: CorrelateParams) {
  const { data } = await apiClient.post<{ job_id: string }>('/analyze/dl-research/correlate', params)
  return data.job_id
}

export async function startDeltaDist(
  inputDiff: XYPair,
  rounds: number,
  topk = 64,
  threshold = 10,
  opts?: {
    /** 统一在 inputDiff 下计数的候选（hex8 打包） */
    deltas?: string[]
    /** 逐候选携带来源 Δ_in：各按其自己的 (dx,dy) 精确计数 */
    items?: DeltaItem[]
    /** 并发 worker 数（1..CPU） */
    jobs?: number
  },
) {
  const { data } = await apiClient.post<{ job_id: string }>('/analyze/dl-research/delta-dist', {
    inputDiff, rounds, topk, threshold,
    ...(opts?.deltas?.length ? { deltas: opts.deltas } : {}),
    ...(opts?.items?.length ? { items: opts.items } : {}),
    ...(opts?.jobs ? { jobs: opts.jobs } : {}),
  })
  return data.job_id
}

export async function startLinCorr(
  mus: string[],
  lam: string,
  rounds: number,
  opts?: {
    /** 逐候选携带来源 λ_out：各按其自己的 lam 计算精确相关度 */
    items?: { lam: string; mu: string }[]
    /** 并发 worker 数（1..CPU） */
    jobs?: number
  },
) {
  const { data } = await apiClient.post<{ job_id: string }>('/analyze/dl-research/lin-corr', {
    mus, lam, rounds,
    ...(opts?.items?.length ? { items: opts.items } : {}),
    ...(opts?.jobs ? { jobs: opts.jobs } : {}),
  })
  return data.job_id
}

export async function startThreeCut(params: {
  r1: number; rm: number; r2: number
  mode: 'keyless' | 'keyed'
  n?: number
  topK?: number
  /** 统一基准形态：δ 在 inputDiff 下、μ 在 lam 下（兼容旧调用） */
  inputDiff?: XYPair
  lam?: string
  deltas?: string[]
  mus?: string[]
  /** items 形态：逐候选携带来源端 + 可选 p/q（STP 权重或①②精确值；缺省由引擎补算） */
  deltaItems?: {
    dx: string; dy: string; delta: string
    p?: number; pSource?: 'stp' | 'exact'
  }[]
  muItems?: {
    lam: string; mu: string
    q?: number; qSource?: 'stp' | 'exact'
  }[]
  /** 真值 C 逐对计算上限；0 = 全部来源对 */
  maxTotalPairs?: number
  /** 并发 worker 数（1..CPU） */
  jobs?: number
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

export interface RuntimeInfo {
  cpu_count: number
  default_jobs: number
  max_jobs: number
}

/** 运行设置：CPU 核数与默认/最大并发 worker。 */
export async function getRuntime() {
  const { data } = await apiClient.get<RuntimeInfo>('/analyze/dl-research/runtime')
  return data
}

/** 后端重启后遗留的中断作业（Phase 2A 仅 correlate）。 */
export interface InterruptedJob {
  job_id: string
  subcommand: string
  status: string
  progress: number
  stage?: string | null
  note?: string | null
  created_at?: string
  updated_at?: string
  params_summary: string
  jobs?: number
  rounds?: number
  checkpoint_exists: boolean
}

export async function listInterruptedJobs() {
  const { data } = await apiClient.get<{ jobs: InterruptedJob[] }>(
    '/analyze/dl-research/jobs', { params: { status: 'interrupted' } })
  return data.jobs
}

export async function resumeJob(jobId: string, jobs: number) {
  const { data } = await apiClient.post<{ job_id: string }>(
    `/analyze/dl-research/jobs/${jobId}/resume`, { jobs })
  return data.job_id
}

export async function discardJob(jobId: string) {
  await apiClient.delete(`/analyze/dl-research/jobs/${jobId}`)
}
