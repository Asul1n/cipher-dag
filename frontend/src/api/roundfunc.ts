/**
 * Round Function Library API 服务
 *
 * 前后端字段命名映射的唯一边界：
 *   - 前端使用 camelCase（branchNum / isPreset / createdAt / updatedAt）
 *   - 后端 Pydantic 使用 snake_case（branch_num / is_preset / created_at / updated_at）
 */
import axios from 'axios'
import type {
  CanonicalRoundFunction,
  RoundFunctionEntry,
} from '@/types/roundfunc'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

const apiClient = axios.create({
  baseURL: API_BASE,
  timeout: 60000
})

export interface CreateRoundFunctionPayload {
  name: string
  branchNum: number
  bitwidth: number
  tags: string[]
  source: 'preset' | 'custom' | 'migrated'
  graph: CanonicalRoundFunction
}

interface BackendEntry {
  id: string
  name: string
  branch_num: number
  bitwidth: number
  tags: string[]
  is_preset: boolean
  source: 'preset' | 'custom' | 'migrated'
  graph: CanonicalRoundFunction
  created_at?: string
  updated_at?: string
}

/** 后端 snake_case → 前端 camelCase */
function toEntry(raw: BackendEntry): RoundFunctionEntry {
  return {
    id: raw.id,
    name: raw.name,
    branchNum: raw.branch_num,
    bitwidth: raw.bitwidth,
    tags: raw.tags,
    isPreset: raw.is_preset,
    source: raw.source,
    graph: raw.graph,
    createdAt: raw.created_at,
    updatedAt: raw.updated_at,
  }
}

/** 前端 camelCase → 后端 snake_case（仅请求字段） */
function toBackend(payload: CreateRoundFunctionPayload): Record<string, unknown> {
  return {
    name: payload.name,
    branch_num: payload.branchNum,
    bitwidth: payload.bitwidth,
    tags: payload.tags,
    source: payload.source,
    graph: payload.graph,
  }
}

export function useRoundFuncApi() {
  async function fetchAll(): Promise<RoundFunctionEntry[]> {
    const response = await apiClient.get('/analyze/roundfunc')
    return (response.data.entries as BackendEntry[]).map(toEntry)
  }

  async function fetchOne(id: string): Promise<RoundFunctionEntry> {
    const response = await apiClient.get(`/analyze/roundfunc/${id}`)
    return toEntry(response.data.entry)
  }

  async function create(payload: CreateRoundFunctionPayload): Promise<RoundFunctionEntry> {
    const response = await apiClient.post('/analyze/roundfunc', toBackend(payload))
    return toEntry(response.data)
  }

  async function update(
    id: string,
    patch: Partial<Pick<RoundFunctionEntry, 'name' | 'branchNum' | 'bitwidth' | 'tags' | 'graph'>>
  ): Promise<RoundFunctionEntry> {
    const body: Record<string, unknown> = {}
    if (patch.name !== undefined) body.name = patch.name
    if (patch.branchNum !== undefined) body.branch_num = patch.branchNum
    if (patch.bitwidth !== undefined) body.bitwidth = patch.bitwidth
    if (patch.tags !== undefined) body.tags = patch.tags
    if (patch.graph !== undefined) body.graph = patch.graph
    const response = await apiClient.put(`/analyze/roundfunc/${id}`, body)
    return toEntry(response.data)
  }

  async function remove(id: string): Promise<void> {
    await apiClient.delete(`/analyze/roundfunc/${id}`)
  }

  async function migrate(entries: CreateRoundFunctionPayload[]): Promise<string[]> {
    const response = await apiClient.post('/analyze/roundfunc/migrate', {
      entries: entries.map(toBackend),
    })
    return response.data.migrated_ids
  }

  return { fetchAll, fetchOne, create, update, remove, migrate }
}
