// frontend/src/stores/useResultsStore.ts
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { useRoundFunctionStore } from './useRoundFunctionStore'
import { useRoundFunctionGraph } from '@/composables/useRoundFunctionGraph'
import { useProjectStore } from './useProjectStore'
import { buildResultContext } from '@/utils/roundfuncGraph'
import type { RoundFunctionResultContext } from '@/types/roundfunc'
import type { DlDecompResult } from '@/api/analyze/dlDecomp'
import {
  listResults, saveResult, importResults,
  deleteStoredResult, clearStoredResults,
} from '@/api/results'
import type {
  CorrelateResult,
  MaskScanResult,
  ThreeCutResult,
} from '@/api/analyze/dlResearch'

export interface AnalysisResult {
  task_id: string
  status: 'success' | 'error'
  domain: 'differential' | 'linear'
  task_type: 'diff_auto_search' | 'linear_auto_search'
  execution_time: number
  roundFunction?: RoundFunctionResultContext   // 新增：轮函数上下文

  data: {
    solve_status: 'sat' | 'unsat' | 'timeout'
    solutions: Array<Record<string, string>>
    cvc_code: string
    engine: 'stp' | 'milp'
    file_path: string
    weight_count: number
    algorithm?: string
    rounds?: number
    branches?: number
    // Linear analysis specific fields
    input_masks?: Array<string>
    output_masks?: Array<string>
    total_bias?: string
    round_masks?: Array<Record<string, string>>
    // Fixed-path linear analysis specific fields
    /** 真实相关度 Σc_trail（带符号：多条轨迹会相消）。输出未固定时只是「已枚举轨迹的和」 */
    total_correlation?: number
    correlation_power2?: string
    /** Σ|c_trail|：旧口径，仅是上界（会高估真实相关度），保留供对照 */
    abs_total_correlation?: number
    abs_correlation_power2?: string
    is_impossible?: boolean
    trail_count?: number
    // Fixed-path (diff/linear) 固定路径元信息
    total_probability?: number
    probability_power2?: string
    io_map?: { inputs: string[]; outputs: string[] }
    round_num?: number
    /** 输入是否被固定。与 output_fixed 一起决定统计值是否可信（两端都固定才是真实值） */
    input_fixed?: boolean
    /** 输出是否被固定。false 时 total_probability 只是「已枚举轨迹的概率和」，不是真实 Pr[ΔX→ΔY] */
    output_fixed?: boolean
    /** 搜索策略：'enumerate' 枚举轨迹 | 'optimal' 只求最小权重 */
    strategy?: string
    /** 返回的轨迹是否按权重升序。false 时「最优权重」不可信（只是样本里最小的） */
    weights_sorted?: boolean
    /** 本次使用的权重阈值（0 = 不限） */
    weight_threshold?: number
    // 「所有路径」(all_sat) 模式的返回/截断信息
    returned?: number
    truncated?: boolean
    search_mode?: string
  }
}

export interface ResultsHistory {
  id: string
  timestamp: Date
  algorithm: string
  rounds: number
  status: 'sat' | 'unsat' | 'timeout'
  paths_count: number
  execution_time: number
  /** 差分/线性分析结果。DL 分解条目没有该字段（见 dl） */
  data?: AnalysisResult
  /** 差分线性分解结果。有该字段的条目在历史里显示为「差分线性分解」 */
  dl?: DlDecompResult
  /** DL 区分器研究结果（correlate/three-cut/mask-scan 三形态）。显示为「DL 研究」 */
  dlResearch?: {
    kind: 'correlate' | 'three-cut' | 'mask-scan'
    result: CorrelateResult | ThreeCutResult | MaskScanResult
  }
}

const STORAGE_KEY = 'crypto_analysis_results'
const MAX_HISTORY = 100

/** 结果后端：SQLite API；localStorage 只作本地缓存与离线降级。 */
export interface ResultsBackend {
  list(limit: number): Promise<{ items: ResultsHistory[]; total: number }>
  save(item: ResultsHistory): Promise<void>
  import(items: ResultsHistory[]): Promise<{ imported: number; skipped: number }>
  remove(id: string): Promise<boolean>
  clear(): Promise<number>
}

const apiBackend: ResultsBackend = {
  async list(limit) {
    const r = await listResults<ResultsHistory>({ limit, include_payload: true })
    return {
      items: r.items.map((it) => ({
        ...it,
        // 后端存的是 ISO 字符串；store 内统一用 Date
        timestamp: new Date(it.timestamp as unknown as string),
      })),
      total: r.total,
    }
  },
  async save(item) { await saveResult(item) },
  async import(items) { return importResults(items) },
  async remove(id) { return deleteStoredResult(id) },
  async clear() { return clearStoredResults() },
}

// 测试环境默认走纯本地（现有单测不 mock HTTP）；需要时用 setResultsBackend 注入
let backend: ResultsBackend | null = import.meta.env.MODE === 'test' ? null : apiBackend

/** 测试 / 离线场景替换或关闭后端。 */
export function setResultsBackend(b: ResultsBackend | null) {
  backend = b
}

export const useResultsStore = defineStore('results', () => {
  // State
  const currentResult = ref<AnalysisResult | null>(null)
  const historyResults = ref<ResultsHistory[]>([])
  const selectedResults = ref<ResultsHistory[]>([])

  // Load from localStorage
  const loadFromStorage = () => {
    try {
      const data = localStorage.getItem(STORAGE_KEY)
      if (data) {
        historyResults.value = JSON.parse(data)
      }
    } catch (error) {
      console.error('Failed to load results from storage:', error)
    }
  }

  // Save to localStorage
  const saveToStorage = () => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(historyResults.value))
    } catch (error) {
      console.error('Failed to save results to storage:', error)
    }
  }

  // Generate unique ID
  const generateId = () => {
    return `result_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
  }

  // ---------- 后端持久化 ----------

  const syncing = ref(false)
  let syncPromise: Promise<void> | null = null

  /** 稳定序列化：对象键排序，避免本地/后端 JSON 键顺序不同导致误判。 */
  const stableKey = (value: unknown): string => {
    if (Array.isArray(value)) return `[${value.map(stableKey).join(',')}]`
    if (value && typeof value === 'object') {
      const obj = value as Record<string, unknown>
      return `{${Object.keys(obj).sort().map(k => `${JSON.stringify(k)}:${stableKey(obj[k])}`).join(',')}}`
    }
    return JSON.stringify(value)
  }

  /** 结果本体身份：忽略 id/timestamp 外壳，用于本地缓存与 SQLite 去重。 */
  const identityOf = (item: ResultsHistory): string => {
    const core = item.dlResearch ?? item.dl ?? item.data ?? item
    try { return stableKey(core) } catch { return item.id }
  }

  /** 新增结果后异步写 SQLite；失败不影响本地缓存，下次同步会补传。 */
  const persistToBackend = (item: ResultsHistory) => {
    if (!backend) return
    backend.save(item).catch((e) => {
      console.warn('结果写入后端失败，已保留本地副本，下次同步会补传', e)
    })
  }

  /** 拉取后端结果并与本地缓存合并；本地独有条目顺手补传（首次升级迁移）。 */
  const syncFromBackend = (): Promise<void> => {
    const b = backend
    if (!b) return Promise.resolve()
    if (syncPromise) return syncPromise
    syncing.value = true
    syncPromise = (async () => {
      try {
        const remote = await b.list(MAX_HISTORY)
        const backendKeys = new Set(remote.items.map(identityOf))
        const merged = new Map<string, ResultsHistory>()
        for (const item of historyResults.value) merged.set(identityOf(item), item)
        for (const item of remote.items) {
          merged.set(identityOf(item), { ...item, timestamp: new Date(item.timestamp) })
        }
        historyResults.value = [...merged.values()]
          .sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime())
          .slice(0, MAX_HISTORY)
        saveToStorage()

        const localOnly = [...merged.values()].filter(i => !backendKeys.has(identityOf(i)))
        if (localOnly.length) {
          try {
            const r = await b.import(localOnly)
            if (r.skipped) console.info(`结果迁移：导入 ${r.imported} 条，跳过 ${r.skipped} 条`)
          } catch (e) {
            console.warn('本地结果补传后端失败，保留本地副本', e)
          }
        }

        // 合并后 selected 里可能指向旧对象，按 id 重新映射
        const selectedIds = new Set(selectedResults.value.map(r => r.id))
        selectedResults.value = historyResults.value.filter(r => selectedIds.has(r.id))
      } catch (e) {
        console.warn('结果历史后端同步失败，继续使用本地缓存', e)
      } finally {
        syncing.value = false
        syncPromise = null
      }
    })()
    return syncPromise
  }

  // Actions
  const setCurrentResult = (result: AnalysisResult) => {
    // 挂载轮函数上下文（唯一挂载点）
    const roundStore = useRoundFunctionStore()
    const projectStore = useProjectStore()
    const { exportCurrentToRoundFunction } = useRoundFunctionGraph()

    // 后端不回显 algorithm/rounds：用前端声明的配置补齐，避免结果展示显示 Unknown/0
    const declaredAlgorithm = projectStore.config.algorithmName
    const declaredRounds = projectStore.config.roundNum
    const algorithm = result.data?.algorithm || declaredAlgorithm || 'Unknown'
    const rounds = result.data?.rounds || declaredRounds || 0
    const dataFilled = result.data
      ? { ...result.data, algorithm, rounds }
      : result.data
    const resultFilled: AnalysisResult = dataFilled
      ? { ...result, data: dataFilled }
      : result

    let context: RoundFunctionResultContext | undefined
    try {
      context = buildResultContext(
        roundStore.activeEntry,
        exportCurrentToRoundFunction(),
        declaredAlgorithm || '未命名',
      )
    } catch (e) {
      // 画布未就绪等异常：保守置未入库上下文，不阻断结果展示
      console.warn('构建轮函数上下文失败', e)
      context = { name: declaredAlgorithm || '未命名', branchNum: 0, bitwidth: 0, tags: [], source: 'none', modified: false }
    }
    currentResult.value = context ? { ...resultFilled, roundFunction: context } : resultFilled

    // Add to history（historyItem 用 currentResult.value）
    const historyItem: ResultsHistory = {
      id: generateId(),
      timestamp: new Date(),
      algorithm,
      rounds,
      status: result.data?.solve_status || 'unknown',
      paths_count: result.data?.solutions?.length || 0,
      execution_time: result.execution_time ?? 0,  // 防止后端缺失时写入 undefined 导致渲染崩溃
      data: currentResult.value
    }

    historyResults.value.unshift(historyItem)

    // Limit history size
    if (historyResults.value.length > MAX_HISTORY) {
      historyResults.value = historyResults.value.slice(0, MAX_HISTORY)
    }

    saveToStorage()
    persistToBackend(historyItem)
  }

  /** 记录一次差分线性分解结果到历史（与 setCurrentResult 共用持久化与上限截断）。 */
  const addDlDecomposition = (payload: {
    algorithm: string
    rounds: number
    executionTime: number
    dl: DlDecompResult
  }) => {
    const historyItem: ResultsHistory = {
      id: generateId(),
      timestamp: new Date(),
      algorithm: payload.algorithm,
      rounds: payload.rounds,
      // DL 分解成功即记一条；失败不落历史
      status: 'sat',
      // DL 没有"路径"概念，用 δ 族行数占位（历史表对 DL 条目显示 '-'）
      paths_count: payload.dl.families.rows.length,
      execution_time: payload.executionTime ?? 0,
      dl: payload.dl,
    }
    historyResults.value.unshift(historyItem)
    if (historyResults.value.length > MAX_HISTORY) {
      historyResults.value = historyResults.value.slice(0, MAX_HISTORY)
    }
    saveToStorage()
    persistToBackend(historyItem)
  }

  /** 记录一次 DL 区分器研究结果到历史（correlate/three-cut/mask-scan）。 */
  const addDlResearch = (payload: {
    kind: 'correlate' | 'three-cut' | 'mask-scan'
    /** 提交时定格的轮数（correlate=总轮数，three-cut=r1+rm+r2）；缺省时从 result.params 推 */
    rounds?: number
    result: CorrelateResult | ThreeCutResult | MaskScanResult
  }) => {
    const p = payload.result as { params?: { rounds?: number; r1?: number; rm?: number; r2?: number } }
    const rounds = payload.rounds
      ?? (p.params ? (p.params.rounds ?? ((p.params.r1 ?? 0) + (p.params.rm ?? 0) + (p.params.r2 ?? 0) || 0)) : 0)
    const historyItem: ResultsHistory = {
      id: generateId(),
      timestamp: new Date(),
      algorithm: 'Speck-32',
      rounds,
      status: 'sat',
      paths_count: 0,
      execution_time: (payload.result as { elapsed_sec?: number }).elapsed_sec ?? 0,
      dlResearch: { kind: payload.kind, result: payload.result },
    }
    historyResults.value.unshift(historyItem)
    if (historyResults.value.length > MAX_HISTORY) {
      historyResults.value = historyResults.value.slice(0, MAX_HISTORY)
    }
    saveToStorage()
    persistToBackend(historyItem)
  }

  const deleteResult = async (id: string) => {
    // 先删后端：后端不可用时抛错，本地保持不变，避免“前端删了、刷新又回来”
    if (backend) await backend.remove(id)
    historyResults.value = historyResults.value.filter(r => r.id !== id)
    selectedResults.value = selectedResults.value.filter(r => r.id !== id)
    saveToStorage()
  }

  const clearHistory = async () => {
    if (backend) await backend.clear()
    historyResults.value = []
    selectedResults.value = []
    saveToStorage()
  }

  const toggleSelection = (result: ResultsHistory) => {
    const index = selectedResults.value.findIndex(r => r.id === result.id)
    if (index > -1) {
      selectedResults.value.splice(index, 1)
    } else {
      selectedResults.value.push(result)
    }
  }

  // Initialize：先本地缓存立即出图，再异步与 SQLite 对齐
  loadFromStorage()
  if (backend) void syncFromBackend()

  return {
    // State
    currentResult,
    historyResults,
    selectedResults,
    syncing,

    // Actions
    setCurrentResult,
    addDlDecomposition,
    addDlResearch,
    deleteResult,
    clearHistory,
    toggleSelection,
    syncFromBackend,
  }
})