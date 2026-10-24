// frontend/src/views/ResultsHistory.test.ts
/**
 * 结果历史对「差分线性分解」条目的展示与详情分发。
 *
 * 背景：DL 分解结果此前只在分析模式页展示、刷新即丢；现落一条历史
 * （ResultsHistory.dl），历史表要能识别它、详情弹窗要能渲染它。
 */
import { describe, it, expect, beforeEach } from 'vitest'
import { nextTick } from 'vue'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus from 'element-plus'

import ResultsHistoryView from './ResultsHistory.vue'
import { useResultsStore, type AnalysisResult } from '@/stores/useResultsStore'

const DL = {
  algorithm: 'Speck-32',
  input_diff: { x: '8100', y: '8102' },
  mask: { x: '0008', y: '0008' },
  rounds: 4,
  split_round: 1,
  theory: { correlation: 0.4250835451, power2: '2^-1.2342' },
  truth: { correlation: 0.7895876393, power2: '2^-0.341', samples: 4294967296 },
  gap_power2: 0.8934,
  families: {
    rows: [{ delta: { x: '850a', y: '9520' }, pr: 0.025, c_delta: 1, contribution: 0.025 }],
    tail: { cnt: 100, contribution: 0.75 },
    candidate_source: 'test',
  },
  elapsed_sec: 385,
} as unknown as Parameters<
  ReturnType<typeof useResultsStore>['addDlDecomposition']
>[0]['dl']

const DIFF: AnalysisResult = {
  task_id: 't2',
  status: 'success',
  domain: 'differential',
  task_type: 'diff_auto_search',
  execution_time: 1.5,
  data: {
    solve_status: 'sat',
    solutions: [{ input1_r1: '0x2800' }],
    cvc_code: '',
    engine: 'stp',
    file_path: '',
    weight_count: 1,
    algorithm: 'Speck-32',
  },
}

/** 测试与组件必须共用同一个 pinia 实例，否则组件读到的是另一份空 store */
let pinia: ReturnType<typeof createPinia>

function mountView() {
  return mount(ResultsHistoryView, { global: { plugins: [pinia, ElementPlus] } })
}

beforeEach(() => {
  localStorage.clear()
  pinia = createPinia()
  setActivePinia(pinia)
})

describe('ResultsHistory —— 差分线性分解条目', () => {
  it('类型列显示「差分线性分解」，与差分/线性条目区分', async () => {
    const store = useResultsStore()
    store.addDlDecomposition({ algorithm: 'Speck-32', rounds: 4, executionTime: 385, dl: DL })
    const w = mountView()
    await nextTick()
    await nextTick()
    expect(w.text()).toContain('差分线性分解')
  })

  it('路径数列对 DL 条目显示 "-"（DL 没有路径概念），差分条目仍显示数字', async () => {
    const store = useResultsStore()
    store.addDlDecomposition({ algorithm: 'Speck-32', rounds: 4, executionTime: 385, dl: DL })
    store.setCurrentResult(DIFF)
    const w = mountView()
    await nextTick()
    await nextTick()
    const rows = w.findAll('.el-table__row')
    expect(rows.length).toBe(2)
    // 最新的差分条目在第一行 → 路径数 1；DL 条目在第二行 → '-'
    expect(rows[0]!.text()).toContain('1')
    expect(rows[1]!.text()).toContain('-')
  })

  it('点「查看」打开详情，渲染 DL 结果（两个相关度 + 倍数差）', async () => {
    const store = useResultsStore()
    store.addDlDecomposition({ algorithm: 'Speck-32', rounds: 4, executionTime: 385, dl: DL })
    const w = mountView()
    await nextTick()
    await nextTick()
    const viewBtn = w.findAll('button').find(b => b.text().includes('查看'))
    expect(viewBtn).toBeTruthy()
    await viewBtn!.trigger('click')
    await nextTick()
    await nextTick()
    await nextTick()
    await nextTick()   // el-table 的行晚一拍
    // 详情弹窗是 append-to-body，内容渲染在 document.body 里、不在 wrapper 内
    const text = document.body.textContent ?? ''
    expect(text).toContain('2^-1.2342')   // 理论
    expect(text).toContain('2^-0.341')    // 真值
    expect(text).toContain('2^0.8934')    // 倍数差
  })
})

describe('ResultsHistory DL 研究条目', () => {
  beforeEach(() => {
    pinia = createPinia()
    setActivePinia(pinia)
  })

  it('addDlResearch 落历史并显示「DL 研究」标签', async () => {
    const store = useResultsStore()
    store.addDlResearch({
      kind: 'correlate',
      result: { type: 'result', mode: 'keyless', corr: 0.25, elapsed_sec: 1.2 } as never,
    })
    const w = mountView()
    await nextTick()
    await nextTick()
    expect(w.text()).toContain('DL 研究')
  })

  it('DL 研究条目：显式 rounds 落历史，状态显示「完成」', async () => {
    const store = useResultsStore()
    store.addDlResearch({
      kind: 'three-cut', rounds: 11,
      result: { type: 'result', mode: 'keyless', elapsed_sec: 2.5 } as never,
    })
    expect(store.historyResults[0]!.rounds).toBe(11)
    const w = mountView()
    await nextTick()
    await nextTick()
    expect(w.text()).toContain('完成')
  })

  it('旧 DL 研究条目（rounds=0）：轮数从 result.params（r1+rm+r2）兜底推', async () => {
    const store = useResultsStore()
    store.addDlResearch({
      kind: 'three-cut',
      result: {
        type: 'result', mode: 'keyless', elapsed_sec: 2.5,
        params: { r1: 3, rm: 6, r2: 2 },
      } as never,
    })
    // 兜底推导写进历史条目
    expect(store.historyResults[0]!.rounds).toBe(11)
    // correlate 形态的 params.rounds 直接采用
    store.addDlResearch({
      kind: 'correlate',
      result: {
        type: 'result', mode: 'keyless', elapsed_sec: 1.0,
        params: { dx: '0211', dy: '0a04', mx: '7020', my: '6020', rounds: 8 },
      } as never,
    })
    expect(store.historyResults[0]!.rounds).toBe(8)
  })
})
