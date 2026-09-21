// frontend/src/api/analyze/linear.ts
import axios from 'axios'
import { useExportGraph } from '@/composables/useExportGraph'
import { ElLoading, ElNotification } from 'element-plus'
import { useAnalysisStore } from '@/stores/useAnalysisStore'
import { useResultsStore } from '@/stores/useResultsStore'
import { useConstraintStore } from '@/stores/useConstraintStore'
import type { FixedPathParams } from './diff'
import { buildFixedPathExtras } from './diff'

const apiClient = axios.create({
  baseURL: 'http://localhost:8000',
  timeout: 120000 // 默认 120 秒，每次请求可被 solverConfig.timeout 覆盖
})

/**
 * 根据用户配置的求解超时计算 axios 等待时间（毫秒）。
 */
function apiTimeoutMs(solverConfig: { timeout?: number }): number {
  const timeoutSec = solverConfig?.timeout || 120
  // 加 60s 缓冲：确保后端在求解超时后返回的响应先到达，避免 axios 与后端求解竞争
  return (timeoutSec + 60) * 1000
}

export const useLinearAnalysisService = () => {
    const { exportGraph } = useExportGraph()
    const analysisStore = useAnalysisStore()
    const resultsStore = useResultsStore()
    const constraintStore = useConstraintStore()

    const startLinearAnalysis = async (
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

            // 2. 导出约束数据
            const constraints = constraintStore.exportConstraints()

            // 3. 注入分析模式参数、求解器配置和约束数据
            // maxWeight（权重阈值）与 limit（返回上限）在 autoParams 里，需随 solverConfig 一起发送
            const payload = {
                ...graphData,
                mode: mode,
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
                constraints
            }

            // 固定路径模式：注入固定输入输出掩码字段
            if (fixedPath) {
                Object.assign(payload, buildFixedPathExtras(fixedPath))
            }

            // 4. 发送至后端（axios 超时跟随用户配置的等待时间）
            const { data } = await apiClient.post(
              '/analyze/linear',
              payload,
              { timeout: apiTimeoutMs(analysisStore.solverConfig) }
            )

            // 5. 保存结果到 resultsStore
            resultsStore.setCurrentResult(data)

            // 6. 显示通知
            const solutionCount = data.data?.solutions?.length || 0
            const solveStatus = data.data?.solve_status || 'unknown'

            if (solveStatus === 'sat') {
                const biasText = data.data?.total_bias
                    ? `，总偏差=${data.data.total_bias}`
                    : ''
                ElNotification({
                    title: '线性分析完成',
                    message: `找到 ${solutionCount} 条线性路径${biasText}`,
                    type: 'success'
                })
            } else if (solveStatus === 'unsat') {
                ElNotification({
                    title: '分析结果',
                    message: '未找到满足条件的线性路径',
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

            return data.data
        } catch (error) {
            console.error('Linear analysis failed:', error)
            ElNotification.error('分析失败，请检查图结构是否完整')
        } finally {
            loading.close()
        }
    }

    return { startLinearAnalysis }
}