import axios from 'axios'

const apiClient = axios.create({
  baseURL: 'http://localhost:8000',
  timeout: 120000 // 默认 120 秒，每次请求可被 request.solverConfig.timeout 覆盖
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
 * 结构化输入：S盒定义
 */
export interface SBoxDef {
  inputSize: number
  outputSize: number
  table: number[]
}

/**
 * 结构化输入：线性层配置
 */
export interface LinearLayerConfig {
  type: 'none' | 'matrix' | 'permutation' | 'xor_rotations'
  matrix?: number[][]
  permTable?: number[]
  rotations?: number[]
  bitwidth?: number
}

/**
 * 结构化输入：ARX 操作
 */
export interface ARXOp {
  op: 'modadd' | 'rotate' | 'xor'
  inputs?: string[]
  input?: string
  output: string
  shift?: number
  direction?: string
}

/**
 * 结构化输入：ARX 宏定义（可复用子结构，如 ChaCha quarter round）
 */
export interface ARXMacro {
  params: string[]
  ops: ARXOp[]
  results: Record<string, string>
}

/**
 * 结构化输入：ARX 宏应用
 */
export interface ARXApplication {
  macro: string
  bind: Record<string, string>
}

/**
 * 结构化输入：ARX 配置
 */
export interface ARXConfig {
  bitwidth: number
  inputs: string[]
  outputs: string[]
  ops?: ARXOp[]
  macros?: Record<string, ARXMacro>
  applications?: ARXApplication[]
}

/**
 * 结构化输入配置（与 roundFunction 二选一）
 */
export interface StructuredConfig {
  structure: 'sbox' | 'spn' | 'arx' | 'feistel'
  sboxes?: SBoxDef[]
  linearLayer?: LinearLayerConfig
  arx?: ARXConfig
}

/**
 * DLCT 分析请求接口
 */
export interface DLCTAnalysisRequest {
  basicParams: {
    algorithmName: string
    roundNum: number
    blockSize: number
    branchNum: number
  }
  roundFunction: {
    nodes: any[]
    edges: any[]
  }
  analysisScope: 'sbox' | 'round' | 'multi_round'
  computationMethod: 'walsh' | 'structural' | 'milp' | 'arx' | 'auto'
  biasThreshold?: number
  maxResults?: number
  solverConfig?: {
    timeout?: number
    gap?: number
    threads?: number
  }
  specificQuery?: {
    delta?: number
    lambda_mask?: number
  }
  structuredConfig?: StructuredConfig
}

/**
 * DLCT 高偏差对接口
 */
export interface DLCTValuePair {
  delta: number
  lambdaMask: number
  deltaHex: string
  lambdaHex: string
  dlctValue: number
  normalizedBias: number
  rank: number
  decomposition?: any
}

/**
 * 方法选择依据（教学展示）
 */
export interface MethodSelection {
  detectedStructure: string
  recommendedMethod: string
  reasoning: string
}

/**
 * DLCT 分析响应接口
 */
export interface DLCTAnalysisResponse {
  taskId: string
  status: string
  computationMethod: string
  analysisScope: string
  executionTime: number
  dlctTable?: number[][]
  highBiasPairs: DLCTValuePair[]
  intermediateResults?: any
  methodSelection?: MethodSelection
  metadata: {
    inputSize: number
    outputSize: number
    algorithmName: string
  }
}

/**
 * DLCT 演示预设
 */
export interface DLCTPreset {
  id: string
  name: string
  structure: string
  description: string
  basicParams: DLCTAnalysisRequest['basicParams']
  structuredConfig: StructuredConfig
}

/**
 * 执行 DLCT 分析
 * @param request DLCT 分析请求参数
 * @returns 分析结果
 */
export async function analyzeDLCT(
  request: DLCTAnalysisRequest
): Promise<DLCTAnalysisResponse> {
  const response = await apiClient.post<DLCTAnalysisResponse>(
    '/analyze/dlct',
    request,
    { timeout: apiTimeoutMs(request.solverConfig) }
  )
  return response.data
}

/**
 * 获取支持的 DLCT 计算方法列表
 * @returns 支持的方法列表
 */
export async function getDLCTMethods() {
  const response = await apiClient.get('/analyze/dlct/methods')
  return response.data
}

/**
 * 获取内置 DLCT 演示预设
 * @returns 演示预设列表
 */
export async function getDLCTPresets(): Promise<DLCTPreset[]> {
  const response = await apiClient.get('/analyze/dlct/presets')
  return response.data
}