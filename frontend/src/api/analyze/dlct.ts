import axios from 'axios'

const apiClient = axios.create({
  baseURL: 'http://localhost:8000',
  timeout: 120000 // 密码学分析可能比较耗时，增加到 120 秒
})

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
  computationMethod: 'walsh' | 'structural' | 'milp' | 'auto'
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
  metadata: {
    inputSize: number
    outputSize: number
    algorithmName: string
  }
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
    request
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