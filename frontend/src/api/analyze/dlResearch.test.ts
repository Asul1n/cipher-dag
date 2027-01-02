// frontend/src/api/analyze/dlResearch.test.ts
import { describe, it, expect, vi, beforeEach } from 'vitest'

vi.mock('axios', () => {
  const post = vi.fn()
  const get = vi.fn()
  const del = vi.fn()
  const create = vi.fn(() => ({ post, get, delete: del }))
  return { default: { create }, __axios: { post, get, delete: del } }
})

import axios from 'axios'
import {
  startCorrelate, startDeltaDist, startThreeCut, getJob, getBaselines, getRuntime,
  listInterruptedJobs, resumeJob, discardJob,
  packHex, unpackHex,
} from './dlResearch'

const mocked = axios.create() as unknown as {
  post: ReturnType<typeof vi.fn>
  get: ReturnType<typeof vi.fn>
  delete: ReturnType<typeof vi.fn>
}

describe('dlResearch API 客户端', () => {
  beforeEach(() => {
    mocked.post.mockReset()
    mocked.get.mockReset()
    mocked.delete.mockReset()
  })

  it('startCorrelate POST /analyze/dl-research/correlate 并返回 job_id', async () => {
    mocked.post.mockResolvedValue({ data: { job_id: 'j1' } })
    const id = await startCorrelate({
      inputDiff: { x: '2800', y: '0010' },
      mask: { x: '5820', y: '4020' },
      rounds: 8, mode: 'keyed', n: 100,
      includeTheory: true,
    })
    expect(id).toBe('j1')
    expect(mocked.post).toHaveBeenCalledWith(
      '/analyze/dl-research/correlate',
      expect.objectContaining({ mode: 'keyed', n: 100, includeTheory: true }),
    )
  })

  it('getJob GET 作业状态', async () => {
    mocked.get.mockResolvedValue({ data: { status: 'running', progress: 0.5, result: null, error: null } })
    const st = await getJob('j1')
    expect(st.status).toBe('running')
    expect(mocked.get).toHaveBeenCalledWith('/analyze/dl-research/jobs/j1')
  })

  it('getBaselines 返回基线数组', async () => {
    mocked.get.mockResolvedValue({ data: { cipher: 'Speck-32', entries: [] } })
    const b = await getBaselines()
    expect(b.cipher).toBe('Speck-32')
  })

  it('getRuntime GET CPU/并发信息', async () => {
    mocked.get.mockResolvedValue({ data: { cpu_count: 8, default_jobs: 4, max_jobs: 8 } })
    const r = await getRuntime()
    expect(r.default_jobs).toBe(4)
    expect(mocked.get).toHaveBeenCalledWith('/analyze/dl-research/runtime')
  })

  it('listInterruptedJobs / resumeJob / discardJob', async () => {
    mocked.get.mockResolvedValue({ data: { jobs: [{ job_id: 'j1' }] } })
    const jobs = await listInterruptedJobs()
    expect(jobs[0]?.job_id).toBe('j1')
    expect(mocked.get).toHaveBeenCalledWith(
      '/analyze/dl-research/jobs', { params: { status: 'interrupted' } })

    mocked.post.mockResolvedValue({ data: { job_id: 'j1' } })
    expect(await resumeJob('j1', 2)).toBe('j1')
    expect(mocked.post).toHaveBeenCalledWith(
      '/analyze/dl-research/jobs/j1/resume', { jobs: 2 })

    mocked.delete.mockResolvedValue({ data: { ok: true } })
    await discardJob('j1')
    expect(mocked.delete).toHaveBeenCalledWith('/analyze/dl-research/jobs/j1')
  })

  it('startDeltaDist / startThreeCut 透传 jobs', async () => {
    mocked.post.mockResolvedValue({ data: { job_id: 'j' } })
    await startDeltaDist({ x: '0211', y: '0a04' }, 4, 64, 10, { jobs: 3 })
    expect(mocked.post).toHaveBeenCalledWith(
      '/analyze/dl-research/delta-dist',
      expect.objectContaining({ jobs: 3 }),
    )
    await startThreeCut({
      r1: 3, rm: 2, r2: 2, mode: 'keyless', jobs: 3,
      deltaItems: [{ dx: '2800', dy: '0010', delta: '840a8000' }],
      muItems: [{ lam: '00040004', mu: '00020000' }],
    })
    expect(mocked.post).toHaveBeenCalledWith(
      '/analyze/dl-research/three-cut',
      expect.objectContaining({ jobs: 3 }),
    )
  })

  it('packHex/unpackHex 与后端 (y<<16)|x 口径一致', () => {
    expect(packHex('7020', '6020')).toBe('60207020')
    expect(packHex('0008', '0008')).toBe('00080008')
    expect(unpackHex('60207020')).toEqual({ x: '7020', y: '6020' })
  })
})
