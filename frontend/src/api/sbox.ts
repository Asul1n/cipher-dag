/**
 * S-box API 服务
 *
 * 提供与后端 S-box 相关的 API 调用
 */
import axios from 'axios'
import type { SBoxAnalysisResult, PresetDetail, PresetInfo } from '@/types/sbox'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

const apiClient = axios.create({
  baseURL: API_BASE,
  timeout: 60000
})

/**
 * S-box API 服务
 */
export function useSBoxApi() {
  /**
   * 分析自定义 S 盒
   *
   * @param table - 置换表数组
   * @param bitwidth - 位宽（可选，自动推断）
   * @returns 分析结果
   */
  async function analyzeSBox(
    table: number[],
    bitwidth?: number
  ): Promise<SBoxAnalysisResult> {
    try {
      const response = await apiClient.post('/analyze/sbox/analyze', {
        table,
        bitwidth
      })

      return response.data
    } catch (error) {
      console.error('S-box analysis failed:', error)
      throw error
    }
  }

  /**
   * 获取预设列表
   *
   * @returns 预设信息映射
   */
  async function getPresets(): Promise<{ presets: Record<string, PresetInfo> }> {
    try {
      const response = await apiClient.get('/analyze/sbox/presets')
      return response.data
    } catch (error) {
      console.error('Failed to get presets:', error)
      throw error
    }
  }

  /**
   * 获取预设详情
   *
   * @param presetName - 预设名称（如 'aes', 'present'）
   * @returns 预设详情（包含置换表和分析结果）
   */
  async function getPresetDetail(presetName: string): Promise<PresetDetail> {
    try {
      const response = await apiClient.get(`/analyze/sbox/presets/${presetName}`)
      return response.data
    } catch (error) {
      console.error(`Failed to get preset detail for ${presetName}:`, error)
      throw error
    }
  }

  return {
    analyzeSBox,
    getPresets,
    getPresetDetail
  }
}