import axios from 'axios'
import { useExportGraph } from '@/composables/useExportGraph'
import { ElLoading, ElNotification } from 'element-plus'
import { useAnalysisStore } from '@/stores/useAnalysisStore'

const apiClient = axios.create({
  baseURL: 'http://localhost:8000',
  timeout: 30000 // 密码学分析可能比较耗时，建议增加超时时间
})

export const useDiffAnalysisService = () => {
    const { exportGraph } = useExportGraph()
    const analysisStore = useAnalysisStore()

    const startDifferentialAnalysis = async (mode: 'auto' | 'fixed') => {
        const engine = analysisStore.solverConfig.engine
        const loadingText = engine === 'milp'
            ? '正在构建 MILP 模型并优化求解...'
            : '正在构建数学模型并搜索路径...'

        const loading = ElLoading.service({ text: loadingText })

        try {
            // 1. 获取完整的图数据 (包含 basicParams, nodes, edges)
            const graphData = exportGraph()

            // 2. 注入分析模式参数和求解器配置
            const payload = {
                ...graphData,
                mode: mode,
                isLastRoundDifferent: false,
                solverConfig: analysisStore.solverConfig  // 新增：注入求解器配置
            }

            // 3. 发送至后端
            const { data } = await apiClient.post('/analyze/differential', payload)

            // 4. 根据引擎类型显示不同的通知
            if (data.data?.engine === 'milp') {
                const prob = data.data.statistics?.objective_value
                const probText = prob ? `，目标值=${prob.toFixed(2)}` : ''
                ElNotification({
                    title: 'MILP 分析完成',
                    message: `找到 ${data.data.found_paths.length} 条路径${probText}`,
                    type: 'success'
                })
            } else {
                ElNotification({
                    title: '分析完成',
                    message: `找到 ${data.data.found_paths.length} 条差分路径`,
                    type: 'success'
                })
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