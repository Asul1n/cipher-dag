import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useResultsStore, setResultsBackend, type AnalysisResult, type ResultsHistory } from './useResultsStore'
import { useRoundFunctionStore } from './useRoundFunctionStore'

const baseResult: AnalysisResult = {
  task_id: 't1',
  status: 'success',
  domain: 'differential',
  task_type: 'diff_auto_search',
  execution_time: 0.5,
  data: {
    solve_status: 'sat',
    solutions: [{ a: '0x1' }],
    cvc_code: '',
    engine: 'stp',
    file_path: '/tmp/x.cvc',
    weight_count: 1,
    algorithm: 'LEA',
  },
}

describe('useResultsStore.addDlDecomposition', () => {
  beforeEach(() => {
    localStorage.clear()
    setResultsBackend(null)
    setActivePinia(createPinia())
  })

  const dlResult = {
    algorithm: 'Speck-32',
    input_diff: { x: '8100', y: '8102' },
    mask: { x: '0008', y: '0008' },
    rounds: 4,
    split_round: 1,
    theory: { correlation: 0.4250835451, power2: '2^-1.2342' },
    truth: { correlation: 0.7895876393, power2: '2^-0.341', samples: 4294967296 },
    gap_power2: 0.8934,
    families: {
      rows: [
        { delta: { x: '850a', y: '9520' }, pr: 0.025, c_delta: 1, contribution: 0.025 },
        { delta: { x: '870a', y: '9720' }, pr: 0.014, c_delta: 1, contribution: 0.014 },
      ],
      tail: { cnt: 100, contribution: 0.75 },
      candidate_source: 'test',
    },
    elapsed_sec: 385,
  } as unknown as Parameters<ReturnType<typeof useResultsStore>['addDlDecomposition']>[0]['dl']

  it('写入一条历史，带 dl 字段且不被当作差分/线性结果', () => {
    const store = useResultsStore()
    store.addDlDecomposition({
      algorithm: 'Speck-32', rounds: 4, executionTime: 385, dl: dlResult,
    })
    expect(store.historyResults).toHaveLength(1)
    const item = store.historyResults[0]!
    // 注意：store 用 ref 包装，读出来是响应式代理，必须用 toEqual 深比较而非 toBe
    expect(item.dl).toEqual(dlResult)
    expect(item.data).toBeUndefined()
    expect(item.algorithm).toBe('Speck-32')
    expect(item.rounds).toBe(4)
    expect(item.status).toBe('sat')
    expect(item.execution_time).toBe(385)
  })

  it('paths_count 用 δ 族行数占位', () => {
    const store = useResultsStore()
    store.addDlDecomposition({ algorithm: 'Speck-32', rounds: 4, executionTime: 1, dl: dlResult })
    expect(store.historyResults[0]!.paths_count).toBe(2)
  })

  it('新条目排在最前，且持久化到 localStorage', () => {
    const store = useResultsStore()
    store.addDlDecomposition({ algorithm: 'Speck-32', rounds: 4, executionTime: 1, dl: dlResult })
    store.setCurrentResult(baseResult)
    expect(store.historyResults).toHaveLength(2)
    expect(store.historyResults[0]!.data).toBeDefined()      // 后写的差分结果在最前
    expect(store.historyResults[1]!.dl).toEqual(dlResult)
    expect(localStorage.getItem('crypto_analysis_results')).toContain('Speck-32')
  })

  it('超过上限 100 时截断', () => {
    const store = useResultsStore()
    for (let i = 0; i < 105; i++) {
      store.addDlDecomposition({ algorithm: 'Speck-32', rounds: 4, executionTime: i, dl: dlResult })
    }
    expect(store.historyResults).toHaveLength(100)
  })
})

describe('useResultsStore.setCurrentResult', () => {
  beforeEach(() => {
    localStorage.clear()
    setResultsBackend(null)
    setActivePinia(createPinia())
  })

  it('attaches associated context from activeEntry (modified conservative false w/o graph)', () => {
    const roundStore = useRoundFunctionStore()
    roundStore.setActiveEntry({
      id: 'e1', name: 'SPECK', branchNum: 2, bitwidth: 32, tags: ['ARX'],
      isPreset: true, source: 'preset',
      graph: { version: 1, nodes: [], edges: [] },
    } as any)

    const store = useResultsStore()
    store.setCurrentResult(baseResult)

    expect(store.currentResult?.roundFunction?.entryId).toBe('e1')
    expect(store.currentResult?.roundFunction?.name).toBe('SPECK')
    expect(store.currentResult?.roundFunction?.source).toBe('preset')
    // 测试环境无 X6 画布 → 空图 → modified 保守 false
    expect(store.currentResult?.roundFunction?.modified).toBe(false)
    // 历史也带上
    expect(store.historyResults[0]?.data?.roundFunction?.entryId).toBe('e1')
  })

  it('marks context source none when no activeEntry', () => {
    const store = useResultsStore()
    store.setCurrentResult(baseResult)
    expect(store.currentResult?.roundFunction?.source).toBe('none')
    expect(store.currentResult?.roundFunction?.name).toBe('LEA')
  })

  it('fills data.algorithm from declared project config when backend omits it', () => {
    // baseResult.data.algorithm 为 'LEA'（项目配置默认值）；构造一个后端没回显 algorithm 的结果
    const noAlgResult: AnalysisResult = {
      ...baseResult,
      data: { ...baseResult.data, algorithm: undefined as any },
    }
    const store = useResultsStore()
    store.setCurrentResult(noAlgResult)
    expect(store.currentResult?.data?.algorithm).toBe('LEA')
    expect(store.historyResults[0]?.algorithm).toBe('LEA')
  })

  it('fills data.rounds from declared project config when backend omits it', () => {
    // projectStore.config.roundNum 默认 5；构造一个后端没回显 rounds 的结果
    const noRoundsResult: AnalysisResult = {
      ...baseResult,
      data: { ...baseResult.data, rounds: undefined as any },
    }
    const store = useResultsStore()
    store.setCurrentResult(noRoundsResult)
    expect(store.currentResult?.data?.rounds).toBe(5)
    expect(store.historyResults[0]?.rounds).toBe(5)
  })
})

describe('useResultsStore 后端同步（SQLite）', () => {
  beforeEach(() => {
    localStorage.clear()
    setResultsBackend(null)
    setActivePinia(createPinia())
  })

  const historyItem = (id: string): ResultsHistory => ({
    id,
    timestamp: new Date('2026-10-26T12:00:00Z'),
    algorithm: 'Speck-32',
    rounds: 11,
    status: 'sat',
    paths_count: 0,
    execution_time: 1,
    dlResearch: {
      kind: 'three-cut',
      result: { type: 'result', rows: [], elapsed_sec: 1 } as any,
    },
  })

  it('启动时合并后端结果，并回填本地缓存', async () => {
    const remote = { ...historyItem('b1'), timestamp: '2026-10-26T12:00:00Z' }
    setResultsBackend({
      list: async () => ({ items: [remote as unknown as ResultsHistory], total: 1 }),
      save: vi.fn(), import: vi.fn(), remove: vi.fn(), clear: vi.fn(),
    })
    const store = useResultsStore()
    await store.syncFromBackend()
    expect(store.historyResults.some(r => r.id === 'b1')).toBe(true)
    expect(localStorage.getItem('crypto_analysis_results')).toContain('b1')
  })

  it('本地与后端同内容条目合并为一条（后端条目优先）', async () => {
    localStorage.setItem('crypto_analysis_results', JSON.stringify([historyItem('local1')]))
    const remote = { ...historyItem('log:x'), timestamp: '2026-10-26T12:00:00Z' }
    setResultsBackend({
      list: async () => ({ items: [remote as unknown as ResultsHistory], total: 1 }),
      save: vi.fn(), import: vi.fn(async () => ({ imported: 0, skipped: 1 })),
      remove: vi.fn(), clear: vi.fn(),
    })
    const store = useResultsStore()
    await store.syncFromBackend()
    expect(store.historyResults).toHaveLength(1)
    expect(store.historyResults[0]!.id).toBe('log:x')
  })

  it('本地独有条目会补传后端（首次升级迁移）', async () => {
    localStorage.setItem('crypto_analysis_results', JSON.stringify([historyItem('l1')]))
    const importSpy = vi.fn<(items: ResultsHistory[]) => Promise<{ imported: number; skipped: number }>>(
      async () => ({ imported: 1, skipped: 0 }))
    setResultsBackend({
      list: async () => ({ items: [], total: 0 }),
      save: vi.fn(), import: importSpy, remove: vi.fn(), clear: vi.fn(),
    })
    const store = useResultsStore()
    await store.syncFromBackend()
    expect(importSpy).toHaveBeenCalled()
    const firstBatch = importSpy.mock.calls[0]![0] as ResultsHistory[]
    expect(firstBatch.some(i => i.id === 'l1')).toBe(true)
  })

  it('新增结果异步写入后端', async () => {
    const save = vi.fn<(item: ResultsHistory) => Promise<void>>(async () => {})
    setResultsBackend({
      list: async () => ({ items: [], total: 0 }),
      save, import: vi.fn(), remove: vi.fn(), clear: vi.fn(),
    })
    const store = useResultsStore()
    await store.syncFromBackend()
    store.addDlDecomposition({
      algorithm: 'Speck-32', rounds: 4, executionTime: 1,
      dl: { families: { rows: [] } } as any,
    })
    expect(save).toHaveBeenCalledTimes(1)
    expect(save.mock.calls[0]![0]).toMatchObject({ algorithm: 'Speck-32' })
  })

  it('删除结果会先删后端，再更新本地', async () => {
    localStorage.setItem('crypto_analysis_results', JSON.stringify([historyItem('l1')]))
    const remove = vi.fn<(id: string) => Promise<boolean>>(async () => true)
    setResultsBackend({
      list: async () => ({ items: [], total: 0 }),
      save: vi.fn(), import: vi.fn(), remove, clear: vi.fn(),
    })
    const store = useResultsStore()
    await store.syncFromBackend()
    await store.deleteResult('l1')
    expect(remove).toHaveBeenCalledWith('l1')
    expect(store.historyResults.some(r => r.id === 'l1')).toBe(false)
  })
})
