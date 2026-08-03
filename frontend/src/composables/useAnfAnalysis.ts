// src/composables/useAnfAnalysis.ts
import { ref } from 'vue'
import { computeAnfBias } from '@/api/analyze/anf' 
import { useExportGraph } from './useExportGraph'
import { ElMessage } from 'element-plus' // 假设你使用了 Element Plus，用于 UI 提示

const isAnalyzing = ref(false)
  
const analysisResult = ref<{
  anf: string;             // 后端返回的标准 ANF 表达式
  bias: number;            // 理论偏差值
  abs_bias: number;        // 绝对偏差
  degree: number;          // 代数次数
  status: string;
} | null>(null)

export function useAnfAnalysis() {
  const { exportAnfGraph, nodeNameMap } = useExportGraph()

  const runAnalysis = async (graphInstance: any) => {
    // 提取数据
    const payload = exportAnfGraph(graphInstance)

    console.log("JSON 检查:", JSON.stringify(payload))
    
    // 前置校验
    if (!payload || !payload.nodes || payload.nodes.length === 0) {
      ElMessage.warning("画布内容为空或未正确解析，请先搭建电路")
      return null
    }

    isAnalyzing.value = true
    try {
      // 3. 执行请求
      // 注意：确保后端 AnfPayload 模型能接收 payload 里的所有字段
      const response = await computeAnfBias(payload)

      console.log("后端返回的原始对象:", response) 
      console.log("准备赋值给 anf 的值:", response.anf)
      
      if (response.status === "success") { // 这里的判断逻辑要跟后端对应
        // 显式映射，防止后端字段名微调导致前端崩掉
        analysisResult.value = {
          anf: response.anf,
          bias: response.bias,
          abs_bias: response.abs_bias,
          degree: response.degree,
          status: response.status
        }
        ElMessage.success("密码学代数特性分析成功")
        return response
      } else {
        throw new Error(response.message || "分析失败")
      }
          
    } catch (error: any) {
      const errorMsg = error.response?.data?.message || error.message || "后端解析失败"
      ElMessage.error(`分析失败: ${errorMsg}`)
      return null
    } finally {
      isAnalyzing.value = false
    }
  }

  return { 
    runAnalysis, 
    isAnalyzing, 
    analysisResult 
  }
}