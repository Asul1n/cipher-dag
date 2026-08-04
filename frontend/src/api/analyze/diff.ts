import axios from 'axios'
import { useExportGraph } from '@/composables/useExportGraph'
import { ElLoading, ElNotification } from 'element-plus'
import { useAnalysisStore } from '@/stores/useAnalysisStore'
import { useResultsStore } from '@/stores/useResultsStore'
import { useConstraintStore } from '@/stores/useConstraintStore'

const apiClient = axios.create({
  baseURL: 'http://localhost:8000',
  timeout: 120000 // 密码学分析可能比较耗时，增加到 120 秒
})

export const useDiffAnalysisService = () => {
    const { exportGraph } = useExportGraph()
    const analysisStore = useAnalysisStore()
    const resultsStore = useResultsStore()
    const constraintStore = useConstraintStore()

    const startDifferentialAnalysis = async (mode: 'auto' | 'fixed') => {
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
            const payload = {
                ...graphData,
                mode: mode,
                isLastRoundDifferent: false,
                solverConfig: analysisStore.solverConfig,
                constraints  // 新增：约束数据
            }

            // 3. 发送至后端
            const { data } = await apiClient.post('/analyze/differential', payload)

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