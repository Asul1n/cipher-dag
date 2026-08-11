import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { StructuredConfig, DLCTAnalysisResponse } from '@/api/analyze/dlct'

/**
 * DLCT 分析功能的 Pinia Store
 * 使用 Composition API 风格管理 DLCT 相关状态
 */
export const useDLCTStore = defineStore('dlct', () => {
  // ==================== State ====================

  /**
   * 基本参数
   */
  const basicParams = ref({
    algorithmName: '',
    roundNum: 1,
    blockSize: 32,
    branchNum: 4
  })

  /**
   * 轮函数图数据
   */
  const roundFunction = ref({
    nodes: [] as any[],
    edges: [] as any[]
  })

  /**
   * 分析范围
   */
  const analysisScope = ref<'sbox' | 'round' | 'multi_round'>('round')

  /**
   * 计算方法
   */
  const computationMethod = ref<'walsh' | 'structural' | 'milp' | 'arx' | 'auto'>('auto')

  /**
   * 偏差阈值
   */
  const biasThreshold = ref(0.1)

  /**
   * 最大结果数
   */
  const maxResults = ref(100)

  /**
   * MILP 求解器配置
   */
  const solverConfig = ref({
    timeout: 300,
    gap: 0.01,
    threads: 4
  })

  /**
   * 是否启用特定查询
   */
  const enableSpecificQuery = ref(false)

  /**
   * 特定差分值
   */
  const specificDelta = ref('0x00')

  /**
   * 特定掩码值
   */
  const specificLambda = ref('0x00')

  // ==================== 结构化输入 ====================

  /**
   * 输入方式：graph（图形） | structured（结构化参数）
   */
  const inputChannel = ref<'graph' | 'structured'>('graph')

  /**
   * 结构化参数配置
   */
  const structuredConfig = ref<StructuredConfig | null>(null)

  /**
   * 当前选中的演示预设 ID
   */
  const presetName = ref('')

  // ==================== 分析结果 ====================

  /**
   * 分析结果
   */
  const result = ref<DLCTAnalysisResponse | null>(null)

  /**
   * 方法选择理由
   */
  const methodSelection = ref<{ detectedStructure: string; recommendedMethod: string; reasoning: string } | null>(null)

  // ==================== Actions ====================

  /**
   * 重置所有状态到默认值
   */
  function reset(): void {
    basicParams.value = {
      algorithmName: '',
      roundNum: 1,
      blockSize: 32,
      branchNum: 4
    }
    roundFunction.value = {
      nodes: [],
      edges: []
    }
    analysisScope.value = 'round'
    computationMethod.value = 'auto'
    biasThreshold.value = 0.1
    maxResults.value = 100
    solverConfig.value = {
      timeout: 300,
      gap: 0.01,
      threads: 4
    }
    enableSpecificQuery.value = false
    specificDelta.value = '0x00'
    specificLambda.value = '0x00'
    inputChannel.value = 'graph'
    structuredConfig.value = null
    presetName.value = ''
    result.value = null
    methodSelection.value = null
  }

  /**
   * 从全局配置同步
   * @param globalConfig - 全局配置对象
   */
  function syncFromGlobal(globalConfig: {
    algorithmName?: string
    roundNum?: number
    blockSize?: number
    branchNum?: number
    roundFunction?: { nodes: any[]; edges: any[] }
  }): void {
    if (globalConfig.algorithmName !== undefined) {
      basicParams.value.algorithmName = globalConfig.algorithmName
    }
    if (globalConfig.roundNum !== undefined) {
      basicParams.value.roundNum = globalConfig.roundNum
    }
    if (globalConfig.blockSize !== undefined) {
      basicParams.value.blockSize = globalConfig.blockSize
    }
    if (globalConfig.branchNum !== undefined) {
      basicParams.value.branchNum = globalConfig.branchNum
    }
    if (globalConfig.roundFunction !== undefined) {
      roundFunction.value = globalConfig.roundFunction
    }
  }

  /**
   * 应用演示预设
   */
  function applyPreset(preset: {
    name: string
    basicParams: { algorithmName: string; roundNum: number; blockSize: number; branchNum: number }
    structuredConfig: StructuredConfig
  }) {
    presetName.value = preset.name
    structuredConfig.value = preset.structuredConfig
    basicParams.value = {
      algorithmName: preset.basicParams.algorithmName,
      roundNum: preset.basicParams.roundNum,
      blockSize: preset.basicParams.blockSize,
      branchNum: preset.basicParams.branchNum
    }
    // 结构决定默认方法
    const structure = preset.structuredConfig.structure
    if (structure === 'sbox') computationMethod.value = 'walsh'
    else if (structure === 'spn') computationMethod.value = 'structural'
    else if (structure === 'arx') computationMethod.value = 'arx'
  }

  /**
   * 设置分析结果
   */
  function setResult(res: DLCTAnalysisResponse | null) {
    result.value = res
    methodSelection.value = res?.methodSelection ?? null
  }

  return {
    // State
    basicParams,
    roundFunction,
    analysisScope,
    computationMethod,
    biasThreshold,
    maxResults,
    solverConfig,
    enableSpecificQuery,
    specificDelta,
    specificLambda,
    inputChannel,
    structuredConfig,
    presetName,
    result,
    methodSelection,

    // Actions
    reset,
    syncFromGlobal,
    applyPreset,
    setResult
  }
})