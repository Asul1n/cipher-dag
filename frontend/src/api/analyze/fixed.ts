// frontend/src/api/analyze/fixed.ts
import axios from 'axios'
import { ElMessage } from 'element-plus'

const apiClient = axios.create({
  baseURL: 'http://localhost:8000',
  timeout: 120000 // 默认 120 秒，每次请求可被 payload.solverConfig.timeout 覆盖
})

/**
 * 根据用户配置的求解超时计算 axios 等待时间（毫秒）。
 */
function apiTimeoutMs(solverConfig?: { timeout?: number }): number {
  const timeoutSec = solverConfig?.timeout || 120
  // 加 60s 缓冲：确保后端在求解超时后返回的响应先到达，避免 axios 与后端求解竞争
  return (timeoutSec + 60) * 1000
}

/**
 * Fixed 分析服务
 * 用于验证不可能差分和零相关
 */
export const useFixedAnalysisService = () => {
  /**
   * 统一错误处理
   * @param error - 错误对象
   * @param defaultMessage - 默认错误消息
   */
  const handleError = (error: any, defaultMessage: string) => {
    console.error('Fixed analysis error:', error)

    // 尝试从后端响应中提取错误信息
    const errorMessage = error.response?.data?.detail
      || error.message
      || defaultMessage

    ElMessage.error(errorMessage)
    throw error
  }

  /**
   * 验证不可能差分
   * @param payload - 包含图数据和约束的负载
   * @returns 验证结果
   */
  const verifyImpossible = async (payload: any) => {
    try {
      const { data } = await apiClient.post(
        '/api/v1/fixed/impossible',
        payload,
        { timeout: apiTimeoutMs(payload?.solverConfig) }
      )

      // 显示成功消息
      const isValid = data.data?.is_valid ?? false
      const message = isValid
        ? '验证成功：确认为不可能差分'
        : '验证失败：不满足不可能差分条件'

      ElMessage.success(message)

      return data.data
    } catch (error) {
      handleError(error, '不可能差分验证失败')
    }
  }

  /**
   * 验证零相关
   * @param payload - 包含图数据和约束的负载
   * @returns 验证结果
   */
  const verifyZeroCorrelation = async (payload: any) => {
    try {
      const { data } = await apiClient.post(
        '/api/v1/fixed/zero-correlation',
        payload,
        { timeout: apiTimeoutMs(payload?.solverConfig) }
      )

      // 显示成功消息
      const isValid = data.data?.is_valid ?? false
      const correlation = data.data?.correlation ?? 'unknown'

      const message = isValid
        ? `验证成功：确认为零相关 (相关性: ${correlation})`
        : `验证失败：不满足零相关条件 (相关性: ${correlation})`

      ElMessage.success(message)

      return data.data
    } catch (error) {
      handleError(error, '零相关验证失败')
    }
  }

  return {
    verifyImpossible,
    verifyZeroCorrelation
  }
}