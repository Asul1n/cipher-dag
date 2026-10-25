// frontend/src/components/analysis/ImportTrailsDialog.test.ts
import { describe, it, expect, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus from 'element-plus'

import ImportTrailsDialog from './ImportTrailsDialog.vue'
import { useResultsStore, type AnalysisResult } from '@/stores/useResultsStore'

/* Speck-32 2 轮、双分支的两条差分 trail（变量名与 STP 输出同构：
   input{b}_r1 = 初始差分，output{b}_r{r} = 第 r 轮输出差分） */
const SOLUTIONS = [
  {
    input1_r1: '0x2800', input2_r1: '0x0010',
    output1_r1: '0x8000', output2_r1: '0x8000',
    output1_r2: '0x840A', output2_r2: '0x840A',
    total_weight: '0x0005',
  },
  {
    input1_r1: '0x2800', input2_r1: '0x0010',
    output1_r1: '0x8000', output2_r1: '0x8000',
    output1_r2: '0x8001', output2_r2: '0x8000',
    total_weight: '0x0007',
  },
]

function seedStore(domain: 'differential' | 'linear', solutions = SOLUTIONS) {
  const store = useResultsStore()
  const data = {
    id: 'r1',
    timestamp: new Date(),
    algorithm: 'Speck-32',
    rounds: 2,
    status: 'sat' as const,
    paths_count: 2,
    execution_time: 1,
    data: {
      task_id: 't1', status: 'success' as const, domain,
      task_type: 'diff_auto_search' as const, execution_time: 1,
      data: { solutions: solutions as unknown as Array<Record<string, string>> },
    } as unknown as AnalysisResult,
  }
  // historyResults 是 ref 数组，测试态直接塞入构造数据
  store.historyResults.push(data as never)
  return store
}

function mountDialog(props: Record<string, unknown>) {
  return mount(ImportTrailsDialog, {
    props: { modelValue: true, domain: 'differential', ...props },
    global: { plugins: [ElementPlus] },
    attachTo: document.body,
  })
}

describe('ImportTrailsDialog', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    document.body.innerHTML = ''
  })

  function bodyText(): string {
    return document.body.textContent ?? ''
  }

  function clickConfirm() {
    const btn = document.querySelector('[data-testid="import-confirm"]') as HTMLElement | null
    expect(btn, '确认按钮应存在').toBeTruthy()
    btn!.click()
  }

  it('无匹配结果时显示空态', async () => {
    setActivePinia(createPinia())
    mountDialog({})
    await flushPromises()
    expect(bodyText()).toContain('没有差分分析结果')
  })

  it('差分：δ 取 trail 末轮输出、逐候选携带 Δ_in 与来源轮数', async () => {
    seedStore('differential')
    const w = mountDialog({})
    await flushPromises()

    // δ = 末轮输出（R=2）：两条 trail 的末轮输出不同（840a/840a、8001/8000）
    expect(bodyText()).toContain('840a/840a')
    expect(bodyText()).toContain('8001/8000')
    expect(bodyText()).toContain('2800/0010')

    clickConfirm()
    await flushPromises()
    const emitted = w.emitted('confirm')
    expect(emitted).toBeTruthy()
    const [payload] = emitted![0] as [{
      values: string[]
      candidates: { packed: string; weight: number; src: { x: string; y: string } | null }[]
      meta: { x: string; y: string } | null; rounds: number
    }]
    // 同 Δ_in 不同末轮输出 → 2 个候选，各自带 Δ_in
    expect(payload.candidates).toEqual([
      { packed: '840a840a', weight: 5, src: { x: '2800', y: '0010' } },
      { packed: '80008001', weight: 7, src: { x: '2800', y: '0010' } },
    ])
    expect(payload.values).toEqual(['840a840a', '80008001'])
    expect(payload.meta).toEqual({ x: '2800', y: '0010' })
    expect(payload.rounds).toBe(2)   // 轮数即来源结果的轮数，无切点概念
  })

  it('差分：各 trail 初始差分不同时仍逐条携带各自 Δ_in（meta 为 null）', async () => {
    // 固定输出搜索的典型形态：输入端自由 → 每条 trail 有自己的 Δ_in
    const mixed = SOLUTIONS.map((s, i) => ({
      ...s,
      input1_r1: i === 0 ? '0x2800' : '0x0040',
    }))
    seedStore('differential', mixed)
    const w = mountDialog({})
    await flushPromises()

    clickConfirm()
    await flushPromises()
    const [payload] = w.emitted('confirm')![0] as [{
      values: string[]
      candidates: { packed: string; weight: number; src: { x: string; y: string } | null }[]
      meta: { x: string; y: string } | null; rounds: number
    }]
    // 初始差分不同 → 不自动带参，但候选各自携带来源 Δ_in
    expect(payload.meta).toBeNull()
    expect(payload.candidates).toEqual([
      { packed: '840a840a', weight: 5, src: { x: '2800', y: '0010' } },
      { packed: '80008001', weight: 7, src: { x: '0040', y: '0010' } },
    ])
    expect(payload.values).toEqual(['840a840a', '80008001'])
  })

  it('线性：μ 取 trail 输入掩码，逐候选携带各自 λ_out', async () => {
    seedStore('linear')
    const w = mountDialog({ domain: 'linear' })
    await flushPromises()
    clickConfirm()
    await flushPromises()

    const emitted = w.emitted('confirm')
    expect(emitted).toBeTruthy()
    const [payload] = emitted![0] as [{
      values: string[]
      candidates: { packed: string; weight: number; src: { x: string; y: string } | null }[]
      meta: { x: string; y: string } | null; rounds: number
    }]
    // μ = trail 输入掩码（两条同为 2800/0010）；λ_out = 各 trail 输出掩码（不同）
    // → 按（λ_out|packed）分成 2 个候选
    expect(payload.candidates).toEqual([
      { packed: '00102800', weight: 5, src: { x: '840a', y: '840a' } },
      { packed: '00102800', weight: 7, src: { x: '8001', y: '8000' } },
    ])
    expect(payload.values).toEqual(['00102800'])
    expect(payload.meta).toBeNull()
    expect(payload.rounds).toBe(2)
  })
})
