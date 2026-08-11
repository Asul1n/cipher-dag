import { describe, it, expect, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useResultsStore, type AnalysisResult } from './useResultsStore'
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

describe('useResultsStore.setCurrentResult', () => {
  beforeEach(() => {
    localStorage.clear()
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
    expect(store.historyResults[0]?.data.roundFunction?.entryId).toBe('e1')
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
