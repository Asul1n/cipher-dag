// frontend/src/api/results.ts
// 结果历史后端存储（SQLite）的 HTTP 客户端。
import axios from 'axios'

const apiClient = axios.create({
  baseURL: 'http://localhost:8000',
  timeout: 30000,
})

export interface ResultSummary {
  id: string
  kind: string
  created_at: string
  algorithm: string
  rounds: number | null
  status: string
  execution_time: number
  paths_count: number
  summary: string
  size_bytes: number
}

export interface ResultListResponse<T = unknown> {
  items: T[]
  total: number
  limit: number
  offset: number
}

export async function listResults<T = unknown>(params: {
  limit?: number
  offset?: number
  kind?: string
  include_payload?: boolean
} = {}): Promise<ResultListResponse<T>> {
  const { data } = await apiClient.get<ResultListResponse<T>>('/analyze/results', { params })
  return data
}

export async function getResult<T = unknown>(id: string): Promise<T> {
  const { data } = await apiClient.get<T>(`/analyze/results/${encodeURIComponent(id)}`)
  return data
}

export async function saveResult(item: unknown): Promise<void> {
  await apiClient.post('/analyze/results', item)
}

export async function importResults(items: unknown[]): Promise<{ imported: number; skipped: number }> {
  const { data } = await apiClient.post<{ imported: number; skipped: number }>(
    '/analyze/results/import', { items })
  return data
}

export async function deleteStoredResult(id: string): Promise<boolean> {
  const { data } = await apiClient.delete<{ deleted: boolean }>(
    `/analyze/results/${encodeURIComponent(id)}`)
  return data.deleted
}

export async function clearStoredResults(): Promise<number> {
  const { data } = await apiClient.delete<{ deleted: number }>('/analyze/results')
  return data.deleted
}
