import axios from 'axios'
import { useExportGraph } from '@/composables/useExportGraph'
import { ElLoading, ElNotification } from 'element-plus'

const apiClient = axios.create({
  baseURL: 'http://localhost:8000',
  timeout: 30000 // 密码学分析可能比较耗时，建议增加超时时间
})

export const useDiffAnalysisService = () => {
    const { exportGraph } = useExportGraph()

    const startDifferentialAnalysis = async (mode: 'auto' | 'fixed') => {
        const loading = ElLoading.service({ text: '正在构建数学模型并搜索路径...' })
        
        try {
            // 1. 获取完整的图数据 (包含 basicParams, nodes, edges)
            const graphData = exportGraph()
            
            // 2. 注入分析模式参数
            const payload = {
                ...graphData,
                mode: mode,
                isLastRoundDifferent: false
            }

            // 3. 发送至后端
            const { data } = await apiClient.post('/analyze/differential', payload)

            ElNotification({
                title: '分析完成',
                message: `找到 ${data.data.found_paths.length} 条差分路径`,
                type: 'success'
            })
            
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