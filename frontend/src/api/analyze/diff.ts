import axios from 'axios'
import { useExportGraph } from '@/composables/useExportGraph'
import { ElLoading, ElNotification } from 'element-plus'
import { useAnalysisStore } from '@/stores/useAnalysisStore'
import { useResultsStore } from '@/stores/useResultsStore'
import { useConstraintStore } from '@/stores/useConstraintStore'

/** 固定路径验证参数 */
export interface FixedPathParams {
  domain?: 'differential' | 'linear'
  inputMode: 'state' | 'branch'
  /** 输入差分/掩码：只固定输出时省略，后端据此不注入输入约束 */
  inputDiff?: string | string[]
  /** 输出差分/掩码：只固定输入时省略，后端据此不注入输出约束 */
  outputDiff?: string | string[]
  searchDepth?: number
  maxActiveSBoxes?: number
  threshold?: string
  /** 搜索策略：'enumerate' 枚举轨迹 | 'optimal' 只求最小权重 */
  fixedStrategy?: 'enumerate' | 'optimal'
  /** 权重阈值：只列 weight ≤ 该值的路径。0 = 不限（只给最好的 N 条） */
  weightThreshold?: number
}

/** 该端是否真的被固定：undefined/null/空数组/空串都视为「未固定」。 */
function hasSideValue(value: string | string[] | undefined | null): boolean {
  if (value === undefined || value === null) return false
  if (Array.isArray(value)) return value.length > 0
  return String(value).trim() !== ''
}

/** 将固定路径参数转换为发送给后端的固定路径字段（纯函数，便于测试）。 */
export function buildFixedPathExtras(fp: FixedPathParams): Record<string, any> {
  const extras: Record<string, any> = {
    domain: fp.domain || 'differential',
    inputMode: fp.inputMode,
    searchDepth: fp.searchDepth,
    maxActiveSBoxes: fp.maxActiveSBoxes,
    threshold: fp.threshold,
  }
  // 只把被固定的一端放进 payload：后端按"哪端有值"决定固定哪端
  if (hasSideValue(fp.inputDiff)) extras.inputDiff = fp.inputDiff
  if (hasSideValue(fp.outputDiff)) extras.outputDiff = fp.outputDiff
  return extras
}

const apiClient = axios.create({
  baseURL: 'http://localhost:8000',
  timeout: 120000 // 默认 120 秒，每次请求可被 solverConfig.timeout 覆盖
})

/**
 * 根据用户配置的求解超时计算 axios 等待时间（毫秒）。
 * 用户可承受的等待时间来自 solverConfig.timeout（秒）。
 */
function apiTimeoutMs(solverConfig: { timeout?: number }): number {
  const timeoutSec = solverConfig?.timeout || 120
  // 加 60s 缓冲：确保后端在求解超时后返回的响应先到达，避免 axios 与后端求解竞争
  return (timeoutSec + 60) * 1000
}

export const useDiffAnalysisService = () => {
    const { exportGraph } = useExportGraph()
    const analysisStore = useAnalysisStore()
    const resultsStore = useResultsStore()
    const constraintStore = useConstraintStore()

    const startDifferentialAnalysis = async (
        mode: 'optimal' | 'all_sat' | 'single' | 'best' | 'all' | 'fixed',
        fixedPath?: FixedPathParams
    ) => {
        const engine = analysisStore.solverConfig.engine
        const loadingText = engine === 'milp'
            ? '正在构建 MILP 模型并优化求解...'
            : '正在构建数学模型并搜索路径...'

        const loading = ElLoading.service({ text: loadingText })

        try {
            // 1. 获取完整的图数据 (包含 basicParams, nodes, edges)
            const graphData = exportGraph()

            // 2. 导出约束数据（新增）
            const constraints = constraintStore.exportConstraints()

            // 3. 注入分析模式参数、求解器配置和约束数据
            // maxWeight（权重阈值）与 limit（返回上限）在 autoParams 里，需随 solverConfig 一起发送
            const payload: Record<string, any> = {
                ...graphData,
                mode: mode,
                isLastRoundDifferent: false,
                solverConfig: {
                    ...analysisStore.solverConfig,
                    maxWeight: analysisStore.autoParams.maxWeight,
                    limit: analysisStore.autoParams.limit,
                    strategy: analysisStore.autoParams.strategy,
                    // 固定路径搜索策略（enumerate 枚举轨迹 / optimal 只求最小权重）
                    fixedStrategy: fixedPath?.fixedStrategy || analysisStore.fixedParams.fixedStrategy,
                    // 权重阈值：0 = 不限（只给最好的 limit 条）
                    weightThreshold: fixedPath?.weightThreshold ?? analysisStore.fixedParams.weightThreshold,
                },
                constraints  // 新增：约束数据
            }
            // 固定路径模式：注入固定输入输出差分字段
            if (fixedPath) {
                Object.assign(payload, buildFixedPathExtras(fixedPath))
            }

            // 3. 发送至后端（axios 超时跟随用户配置的等待时间）
            const { data } = await apiClient.post(
              '/analyze/differential',
              payload,
              { timeout: apiTimeoutMs(analysisStore.solverConfig) }
            )

            // 4. 保存结果到 resultsStore
            resultsStore.setCurrentResult(data)

            // 5. 根据引擎类型显示不同的通知
            if (data.data?.engine === 'milp') {
                const prob = data.data.statistics?.objective_value
                const probText = prob ? `，目标值=${prob.toFixed(2)}` : ''
                ElNotification({
                    title: 'MILP 分析完成',
                    message: `找到 ${data.data.found_paths?.length || 0} 条路径${probText}`,
                    type: 'success'
                })
            } else {
                // STP 引擎：使用 solutions 字段
                const solutionCount = data.data?.solutions?.length || 0
                const solveStatus = data.data?.solve_status || 'unknown'

                if (solveStatus === 'sat') {
                    ElNotification({
                        title: '分析完成',
                        message: `找到 ${solutionCount} 条差分路径`,
                        type: 'success'
                    })
                } else if (solveStatus === 'unsat') {
                    ElNotification({
                        title: '分析结果',
                        message: '未找到满足条件的差分路径',
                        type: 'warning'
                    })
                } else if (solveStatus === 'timeout') {
                    ElNotification({
                        title: '求解超时',
                        message: `搜索超过等待时间（${analysisStore.solverConfig.timeout} 秒）未完成，已找到 ${solutionCount} 条路径。可在"求解引擎"里调大等待超时`,
                        type: 'warning',
                        duration: 6000
                    })
                } else {
                    ElNotification({
                        title: '分析异常',
                        message: `求解状态: ${solveStatus}`,
                        type: 'error'
                    })
                }
            }

            return data.data
        } catch (error) {
            console.error('Analysis failed:', error)
            ElNotification.error('分析失败，请检查图结构是否完整')
        } finally {
            loading.close()
        }
    }

    return { startDifferentialAnalysis }
}