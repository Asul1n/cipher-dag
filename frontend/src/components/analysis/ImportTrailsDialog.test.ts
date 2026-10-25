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

  it('差分：按切点提取 δ、去重取最小权重、逐候选携带 Δ_in', async () => {
    seedStore('differential')
    const w = mountDialog({ defaultCut: 1 })
    await flushPromises()

    // 切点 r1=1 → 两条 trail 边界同为 (8000,8000)，Δ_in 也相同 → 去重 1 个候选，权重取 5
    expect(bodyText()).toContain('8000/8000')
    expect(bodyText()).toContain('2800/0010')
    expect(bodyText()).toContain('去重后 1 个候选')

    clickConfirm()
    await flushPromises()
    const emitted = w.emitted('confirm')
    expect(emitted).toBeTruthy()
    const [payload] = emitted![0] as [{
      values: string[]
      candidates: { packed: string; weight: number; src: { x: string; y: string } | null }[]
      meta: { x: string; y: string } | null; cut: number; rounds: number
    }]
    expect(payload.values).toEqual(['80008000'])
    expect(payload.candidates).toEqual([
      { packed: '80008000', weight: 5, src: { x: '2800', y: '0010' } },
    ])
    expect(payload.meta).toEqual({ x: '2800', y: '0010' })
    expect(payload.cut).toBe(1)
    expect(payload.rounds).toBe(2)   // 来源结果整段轮数
  })

  it('差分：各 trail 初始差分不同时仍逐条携带各自 Δ_in（meta 为 null）', async () => {
    // 固定输出搜索的典型形态：输入端自由 → 每条 trail 有自己的 Δ_in
    const mixed = SOLUTIONS.map((s, i) => ({
      ...s,
      input1_r1: i === 0 ? '0x2800' : '0x0040',
    }))
    seedStore('differential', mixed)
    const w = mountDialog({ defaultCut: 1 })
    await flushPromises()

    clickConfirm()
    await flushPromises()
    const [payload] = w.emitted('confirm')![0] as [{
      values: string[]
      candidates: { packed: string; weight: number; src: { x: string; y: string } | null }[]
      meta: { x: string; y: string } | null; cut: number
    }]
    // 初始差分不同 → 不自动带参，但候选各自携带来源 Δ_in
    expect(payload.meta).toBeNull()
    expect(payload.candidates).toEqual([
      { packed: '80008000', weight: 5, src: { x: '2800', y: '0010' } },
      { packed: '80008000', weight: 7, src: { x: '0040', y: '0010' } },
    ])
    // packed 唯一列表去重（相同 δ 只进一次勾选）
    expect(payload.values).toEqual(['80008000'])
  })

  it('线性：r₂=1 取第 R−1 轮边界为 μ，逐候选携带各自 λ_out', async () => {
    seedStore('linear')
    const w = mountDialog({ domain: 'linear', defaultCut: 1 })
    await flushPromises()
    clickConfirm()
    await flushPromises()

    const emitted = w.emitted('confirm')
    expect(emitted).toBeTruthy()
    const [payload] = emitted![0] as [{
      values: string[]
      candidates: { packed: string; weight: number; src: { x: string; y: string } | null }[]
      meta: { x: string; y: string } | null; cut: number
    }]
    // r2=1 → 边界 = 第 1 轮输出（两条 trail 同为 8000/8000）；
    // λ_out = 各 trail 输出掩码（第 2 轮）不同 → 按来源端分成 2 个候选
    expect(payload.candidates).toEqual([
      { packed: '80008000', weight: 5, src: { x: '840a', y: '840a' } },
      { packed: '80008000', weight: 7, src: { x: '8001', y: '8000' } },
    ])
    expect(payload.values).toEqual(['80008000'])
    expect(payload.meta).toBeNull()
  })
})
