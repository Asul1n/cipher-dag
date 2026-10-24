// frontend/src/stores/useResultsStore.ts
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { useRoundFunctionStore } from './useRoundFunctionStore'
import { useRoundFunctionGraph } from '@/composables/useRoundFunctionGraph'
import { useProjectStore } from './useProjectStore'
import { buildResultContext } from '@/utils/roundfuncGraph'
import type { RoundFunctionResultContext } from '@/types/roundfunc'
import type { DlDecompResult } from '@/api/analyze/dlDecomp'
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
  }

  const deleteResult = (id: string) => {
    historyResults.value = historyResults.value.filter(r => r.id !== id)
    selectedResults.value = selectedResults.value.filter(r => r.id !== id)
    saveToStorage()
  }

  const clearHistory = () => {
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

  // Initialize
  loadFromStorage()

  return {
    // State
    currentResult,
    historyResults,
    selectedResults,

    // Actions
    setCurrentResult,
    addDlDecomposition,
    addDlResearch,
    deleteResult,
    clearHistory,
    toggleSelection
  }
})