// frontend/src/components/differential/ResultsPanel.test.ts
/**
 * 集成验收：用真实 Speck-32 4 轮数据挂载差分面板，
 * 验证 「面板 → TrailSummary/TrailList → TrailRow → TrailBlocks」 整条链路。
 *
 * 真实数据取自 docs/superpowers/specs/2026-09-20-results-display-redesign-design.md 附录。
 */
import { describe, it, expect, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'

vi.mock('echarts', () => ({
  init: () => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() }),
}))

import ResultsPanel from './ResultsPanel.vue'
import type { AnalysisResult } from '@/stores/useResultsStore'

/** 4 条真实路径（权重 5,6,6,6），状态序列为 [初始, R1后, R2后, R3后, R4后] */
function realSolution(w: number, b1: string[], b2: string[]) {
  const s: Record<string, string> = { total_weight: `0x000${w}` }
  const seqs = [b1, b2]
  seqs.forEach((seq, i) => {
    const b = i + 1
    s[`input${b}_r1`] = `0hex${seq[0]}`
    for (let r = 1; r < seq.length; r++) s[`output${b}_r${r}`] = `0hex${seq[r]}`
  })
  // 每轮权重（差分：w_val_<node>_r{r}）
  const perRound = w === 5 ? [2, 0, 1, 2] : [2, 0, 1, 3]
  perRound.forEach((x, i) => {
    s[`w_val_node_X_r${i + 1}`] = `0x000${x}`
  })
  return s
}

const SOLUTIONS = [
  realSolution(5, ['2800', '0040', '8000', '8100', '8000'], ['0010', '0000', '8000', '8102', '840A']),
  realSolution(6, ['2800', '0040', '8000', '8100', '8200'], ['0010', '0000', '8000', '8102', '860A']),
  realSolution(6, ['0A04', '0010', '0000', '8000', '8102'], ['0804', '2000', '8000', '8002', '8108']),
  realSolution(6, ['2800', '0040', '8000', '8100', '8004'], ['0010', '0000', '8000', '8102', '840E']),
]

const RESULT = {
  task_id: 't1',
  status: 'success',
  domain: 'differential',
  task_type: 'diff_auto_search',
  execution_time: 0.19,
  data: {
    solve_status: 'sat',
    solutions: SOLUTIONS,
    cvc_code: '',
    engine: 'stp',
    file_path: '',
    weight_count: 4,
    algorithm: 'Speck-32',
    rounds: 4,
  },
} as unknown as AnalysisResult

function mountPanel(dataOverride: Partial<AnalysisResult['data']> = {}) {
  const data = { ...RESULT, data: { ...RESULT.data, ...dataOverride } } as AnalysisResult
  return mount(ResultsPanel, {
    props: { data },
    global: { plugins: [createPinia(), ElementPlus] },
  })
}

describe('ResultsPanel 状态块集成', () => {
  it('渲染统计摘要：路径总数 4 / 最优权重 5 / 最大概率 2^-5', () => {
    const w = mountPanel()
    const cards = w.findAll('.stat-value')
    // 4 张卡：路径总数 / 最优单条权重 / 最大概率 / 聚合概率
    expect(cards.map(c => c.text()).slice(0, 3)).toEqual(['4', '5', '2^-5'])
    expect(cards).toHaveLength(4)
  })

  it('不再渲染旧的扁平表格，改为状态块链', () => {
    const w = mountPanel()
    expect(w.find('.results-table').exists()).toBe(false)
    expect(w.findAll('.trail-blocks').length).toBeGreaterThan(0)
  })

  it('权重 ≤ w_min+1(=6) 的 4 条全部展开', () => {
    const w = mountPanel()
    expect(w.findAll('.trail-row')).toHaveLength(4)
    expect(w.findAll('.trail-row.expanded')).toHaveLength(4)
  })

  it('每条状态块链有 5 列（初始 + R1..R4）', () => {
    const first = mountPanel().findAll('.trail-blocks')[0]
    expect(first?.findAll('.state-col')).toHaveLength(5)
  })

  it('全 0 的格子被灰化：最优路径里只有 B2 的 R1 为 0000', () => {
    const first = mountPanel().findAll('.trail-blocks')[0]
    // 该路径 5 列 × 2 分支 = 10 格，其中恰 1 格全 0
    expect(first?.findAll('.state-block')).toHaveLength(10)
    expect(first?.findAll('.state-block.is-zero')).toHaveLength(1)
  })

  it('每轮权重上块：最优路径为 2,0,1,2 且 0 权重列灰化', () => {
    const first = mountPanel().findAll('.trail-blocks')[0]
    expect(first?.findAll('.col-weight').map(n => n.text())).toEqual([
      'w=2',
      'w=0',
      'w=1',
      'w=2',
    ])
    expect(first?.findAll('.col-weight.is-zero')).toHaveLength(1)
  })

  it('后端标记 truncated 时显示"已达返回上限"提示，并带出已返回条数', () => {
    const w = mountPanel({ truncated: true, returned: 10 })
    expect(w.find('.truncated-alert').exists()).toBe(true)
    expect(w.text()).toContain('已达返回上限')
    expect(w.text()).toContain('已返回 10 条路径')
  })

  it('未截断（truncated=false/缺失）时不显示提示', () => {
    expect(mountPanel().find('.truncated-alert').exists()).toBe(false)
    expect(mountPanel({ truncated: false }).find('.truncated-alert').exists()).toBe(false)
  })
})

/** 固定路径摘要所需的字段（接口未声明，用断言绕过） */
const FIXED_SUMMARY = {
  total_probability: 0.031,
  probability_power2: '2^-5',
  trail_count: 4,
} as unknown as Partial<AnalysisResult['data']>

describe('ResultsPanel 固定路径摘要：输出可选 / 最优策略', () => {
  it('output_fixed 为 false 时标签读作「已枚举轨迹的概率和」', () => {
    const w = mountPanel({ ...FIXED_SUMMARY, output_fixed: false })
    expect(w.text()).toContain('已枚举轨迹的概率和')
    expect(w.text()).not.toContain('总概率 Pr[ΔX→ΔY]')
    expect(w.text()).toContain('未固定输出差分')
  })

  it('output_fixed 为 true 时保持「总概率 Pr[ΔX→ΔY]」', () => {
    const w = mountPanel({ ...FIXED_SUMMARY, output_fixed: true })
    expect(w.text()).toContain('总概率 Pr[ΔX→ΔY]')
    expect(w.text()).not.toContain('已枚举轨迹的概率和')
  })

  it('output_fixed 缺失（旧结果）时按已固定处理', () => {
    const w = mountPanel({ ...FIXED_SUMMARY })
    expect(w.text()).toContain('总概率 Pr[ΔX→ΔY]')
    expect(w.text()).not.toContain('已枚举轨迹的概率和')
  })

  it('strategy 为 optimal 时打「最优」标签并标注最小权重', () => {
    const w = mountPanel({ ...FIXED_SUMMARY, output_fixed: true, strategy: 'optimal' })
    const tag = w.find('.strategy-tag')
    expect(tag.exists()).toBe(true)
    expect(tag.text()).toBe('最优')
    expect(w.text()).toContain('（最小权重）')
  })

  it('strategy 为 enumerate/缺失时不打「最优」标签', () => {
    expect(mountPanel({ ...FIXED_SUMMARY, strategy: 'enumerate' }).find('.strategy-tag').exists()).toBe(false)
    expect(mountPanel({ ...FIXED_SUMMARY }).find('.strategy-tag').exists()).toBe(false)
    expect(mountPanel({ ...FIXED_SUMMARY }).text()).not.toContain('（最小权重）')
  })

  it('无固定路径摘要字段时整节不渲染', () => {
    const w = mountPanel()
    expect(w.find('.fixed-path-summary').exists()).toBe(false)
    expect(w.find('.strategy-tag').exists()).toBe(false)
  })
})

describe('ResultsPanel 统计卡：以后端 weights_sorted 决定能否称「最优」', () => {
  // 注意：断言卡片标签而非整段文本——提示文案里本身就含「最优权重」四个字
  const labels = (w: ReturnType<typeof mountPanel>) =>
    w.findAll('.stat-label').map(n => n.text())
  /** 标签里还含「单条」/「聚合」标签文字，故用包含匹配 */
  const hasLabel = (w: ReturnType<typeof mountPanel>, t: string) =>
    labels(w).some(l => l.includes(t))

  it('weights_sorted=false（固定输出阻塞枚举，任意序）→ 卡名改为「样本最小权重」并给提示', () => {
    const w = mountPanel({ ...FIXED_SUMMARY, weights_sorted: false })
    expect(hasLabel(w, '样本最小单条权重')).toBe(true)
    expect(hasLabel(w, '样本最大概率')).toBe(true)
    expect(hasLabel(w, '最优单条权重')).toBe(false)
    expect(w.text()).toContain('未按权重排序')
  })

  it('weights_sorted=true（按权重升序枚举 / optimal）→ 保持「最优权重」且无未排序提示', () => {
    const w = mountPanel({ ...FIXED_SUMMARY, weights_sorted: true })
    expect(hasLabel(w, '最优单条权重')).toBe(true)
    expect(hasLabel(w, '样本最小单条权重')).toBe(false)
    expect(w.text()).not.toContain('未按权重排序')
  })

  it('标签只认 weights_sorted，不再看 strategy/search_mode', () => {
    const byStrategy = mountPanel({ ...FIXED_SUMMARY, strategy: 'enumerate', weights_sorted: true })
    expect(hasLabel(byStrategy, '最优单条权重')).toBe(true)
    expect(byStrategy.text()).not.toContain('未按权重排序')

    const bySearchMode = mountPanel({ ...FIXED_SUMMARY, search_mode: 'all_sat', weights_sorted: false })
    expect(hasLabel(bySearchMode, '样本最小单条权重')).toBe(true)
  })

  it('新增「聚合」卡：当前返回轨迹的 Σ2^-w，与两张「单条」卡并列', () => {
    const w = mountPanel()
    expect(hasLabel(w, '本结果集聚合概率')).toBe(true)
    // 4 条（权重 5,6,6,6）→ 2^-5 + 3·2^-6 = 0.078125 → 2^-3.68
    const values = w.findAll('.stat-value').map(n => n.text())
    expect(values).toEqual(['4', '5', '2^-5', '2^-3.68'])
    expect(w.text()).toContain('聚合')
  })

  it('普通结果（无 weights_sorted）→ 保持原样', () => {
    const w = mountPanel()
    expect(hasLabel(w, '最优单条权重')).toBe(true)
    expect(hasLabel(w, '最大概率')).toBe(true)
    expect(w.text()).not.toContain('未按权重排序')
  })
})
