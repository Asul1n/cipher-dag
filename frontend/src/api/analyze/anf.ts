// src/api/analysis/anf.ts
import axios from 'axios'

const apiClient = axios.create({
  baseURL: 'http://localhost:8000',
  timeout: 30000 // 密码学分析可能比较耗时，建议增加超时时间
})

/**
 * 对应后端挂载的 @router.post("/algebric")
 * 假设后端 prefix 为 "/analyze"
 */
export const computeAnfBias = async (payload: any) => {
  try {
    const response = await apiClient.post('/analyze/algebric', payload);
    return response.data;
  } catch (error) {
    console.error("ANF Analysis Failed:", error);
    throw error; // 抛出异常让 UI 层处理
  }
}