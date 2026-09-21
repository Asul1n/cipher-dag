// frontend/src/api/analyze/dlDecomp.ts
import axios from 'axios'

const apiClient = axios.create({
  baseURL: 'http://localhost:8000',
  timeout: 30000, // 只有启动作业/查询状态，都不做长计算
})

export interface XYPair { x: string; y: string }

export interface DlDecompStartParams {
  inputDiff: XYPair
  rounds: number
  mask: XYPair
  splitRound?: number
}

export interface DlFamilyRow {
  delta: XYPair
  pr: number
  c_delta: number | null
  contribution: number
}

export interface DlDecompResult {
  algorithm: string
  input_diff: XYPair
  mask: XYPair
  rounds: number
  split_round: number
  theory: { correlation: number; power2: string | null }
  truth: { correlation: number; power2: string | null; samples: number }
  gap_power2: number | null
  families: {
    rows: DlFamilyRow[]
    tail: { cnt: number; contribution: number }
    candidate_source: string
  }
  elapsed_sec: number
}

export interface DlJobStatus {
  status: 'running' | 'done' | 'error'
  progress: number
  result: DlDecompResult | null
  error: string | null
}

export async function startDlDecomposition(params: DlDecompStartParams) {
  const { data } = await apiClient.post<{ job_id: string }>(
    '/analyze/dl-decomposition',
    { algorithm: 'Speck-32', ...params },
  )
  return data.job_id
}

export async function getDlDecomposition(jobId: string) {
  const { data } = await apiClient.get<DlJobStatus>(`/analyze/dl-decomposition/${jobId}`)
  return data
}
