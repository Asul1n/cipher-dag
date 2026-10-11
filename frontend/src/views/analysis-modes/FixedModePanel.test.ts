import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus from 'element-plus'

// 采集提交给服务的固定路径参数
const { startDiffSpy, startLinearSpy } = vi.hoisted(() => ({
  startDiffSpy: vi.fn(),
  startLinearSpy: vi.fn(),
}))

// 隔离重组件：仅渲染 OptionCards 与分支输入区
vi.mock('@/components/analysis/ConfigPageLayout.vue', () => ({
  default: { template: '<div><slot name="content" /><slot name="summary" /></div>' },
}))
vi.mock('@/components/analysis/ConfigCard.vue', () => ({
  default: { template: '<div><slot /></div>' },
}))
vi.mock('@/components/analysis/SummaryPanel.vue', () => ({
  default: { template: '<div><slot name="actions" /></div>' },
}))
// 保留 label/hint 文案渲染，便于断言控件说明
vi.mock('@/components/analysis/ParamCard.vue', () => ({
  default: {
    props: ['label', 'hint', 'unit'],
    template: '<div><span>{{ label }}</span><span v-if="hint">{{ hint }}</span><slot /></div>',
  },
}))
vi.mock('@/components/constraints/ConstraintList.vue', () => ({
  default: { template: '<div class="constraint-list-stub" />' },
}))
vi.mock('@/components/constraints/ConstraintEditor.vue', () => ({
  default: { template: '<div />' },
}))
vi.mock('@/components/constraints/ConstraintTemplates.vue', () => ({
  default: { template: '<div />' },
}))
vi.mock('@/api/analyze/diff', () => ({
  useDiffAnalysisService: () => ({ startDifferentialAnalysis: startDiffSpy }),
  buildFixedPathExtras: (fp: unknown) => fp,
}))
vi.mock('@/api/analyze/linear', () => ({
  useLinearAnalysisService: () => ({ startLinearAnalysis: startLinearSpy }),
}))

import FixedModePanel from './FixedModePanel.vue'
import { useProjectStore } from '@/stores/useProjectStore'
import { useAnalysisStore } from '@/stores/useAnalysisStore'

describe('FixedModePanel', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    startDiffSpy.mockReset().mockResolvedValue({})
    startLinearSpy.mockReset().mockResolvedValue({})
  })

  it('按分支输入的分支数随 branchNum 动态变化', async () => {
    const projectStore = useProjectStore()
    projectStore.updateConfig({ branchNum: 3 })
    const wrapper = mount(FixedModePanel)
    await flushPromises()

    ;(wrapper.vm as any).inputMode = 'branch'
    await wrapper.vm.$nextTick()

    // 3 输入分支 + 3 输出分支
    expect(wrapper.findAll('.branch-item').length).toBe(6)
  })

  it('差分与线性可选，其余灰显', async () => {
    const wrapper = mount(FixedModePanel)
    await flushPromises()

    const opts = (wrapper.vm as any).analysisTypeOptions
    expect(opts.find((o: any) => o.value === 'diff').disabled).toBeFalsy()
    expect(opts.find((o: any) => o.value === 'linear').disabled).toBeFalsy()
    for (const o of opts) {
      if (o.value !== 'diff' && o.value !== 'linear') {
        expect(o.disabled).toBe(true)
      }
    }
  })
})

describe('FixedModePanel 固定输出差分与搜索策略', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    startDiffSpy.mockReset().mockResolvedValue({})
    startLinearSpy.mockReset().mockResolvedValue({})
  })

  function mountPanel() {
    return mount(FixedModePanel, { global: { plugins: [ElementPlus] } })
  }

  it('默认两端都固定（fixedSide 默认 both，State 模式）', async () => {
    const wrapper = mountPanel()
    await flushPromises()
    const store = useAnalysisStore()
    expect(store.fixedParams.fixedSide).toBe('both')
    ;(wrapper.vm as any).outputState = '0x80000000'
    const payload = (wrapper.vm as any).buildFixedPath()
    expect(payload.inputDiff).toBe('0x0001')
    expect(payload.outputDiff).toBe('0x80000000')
  })

  it('只固定输入时整体省略 outputDiff 键（State 模式）', async () => {
    const wrapper = mountPanel()
    await flushPromises()
    const store = useAnalysisStore()
    store.fixedParams.fixedSide = 'input'
    const payload = (wrapper.vm as any).buildFixedPath()
    expect('outputDiff' in payload).toBe(false)
    expect(payload.inputDiff).toBe('0x0001')
  })

  it('只固定输出时整体省略 inputDiff 键（State 模式）', async () => {
    const wrapper = mountPanel()
    await flushPromises()
    const store = useAnalysisStore()
    store.fixedParams.fixedSide = 'output'
    ;(wrapper.vm as any).outputState = '0x80000000'
    const payload = (wrapper.vm as any).buildFixedPath()
    expect('inputDiff' in payload).toBe(false)
    expect(payload.outputDiff).toBe('0x80000000')
  })

  it('只固定输出时分支模式只带 outputDiff 数组', async () => {
    const projectStore = useProjectStore()
    projectStore.updateConfig({ branchNum: 2 })
    const wrapper = mountPanel()
    await flushPromises()
    const store = useAnalysisStore()
    store.fixedParams.fixedSide = 'output'
    ;(wrapper.vm as any).inputMode = 'branch'
    await wrapper.vm.$nextTick()
    const payload = (wrapper.vm as any).buildFixedPath()
    expect('inputDiff' in payload).toBe(false)
    expect(Array.isArray(payload.outputDiff)).toBe(true)
    expect(payload.outputDiff).toHaveLength(2)
  })

  it('只固定输入时分支模式只带 inputDiff 数组', async () => {
    const projectStore = useProjectStore()
    projectStore.updateConfig({ branchNum: 2 })
    const wrapper = mountPanel()
    await flushPromises()
    const store = useAnalysisStore()
    store.fixedParams.fixedSide = 'input'
    ;(wrapper.vm as any).inputMode = 'branch'
    await wrapper.vm.$nextTick()
    const payload = (wrapper.vm as any).buildFixedPath()
    expect('outputDiff' in payload).toBe(false)
    expect(payload.inputDiff).toEqual(['0x0', '0x0'])
  })

  it('buildFixedPath 携带 fixedStrategy，并随提交传给服务', async () => {
    const wrapper = mountPanel()
    await flushPromises()
    const store = useAnalysisStore()
    store.fixedParams.fixedStrategy = 'optimal'

    const payload = (wrapper.vm as any).buildFixedPath()
    expect(payload.fixedStrategy).toBe('optimal')

    await (wrapper.vm as any).submitAnalysis()
    await flushPromises()
    expect(startDiffSpy).toHaveBeenCalledTimes(1)
    const sent = startDiffSpy.mock.calls[0]?.[1] as Record<string, any>
    expect(sent.fixedStrategy).toBe('optimal')
    expect('outputDiff' in sent).toBe(true)
  })

  it('搜索策略单选：枚举所有轨迹 / 只求最优，各带一行提示', async () => {
    const wrapper = mountPanel()
    await flushPromises()
    const store = useAnalysisStore()

    expect(wrapper.text()).toContain('搜索策略')
    expect(wrapper.text()).toContain('枚举所有轨迹')
    expect(wrapper.text()).toContain('枚举从该输入出发的轨迹（不按权重排序）')
    expect(wrapper.text()).toContain('只求最优')
    expect(wrapper.text()).toContain('直接给该输入下的最小权重（推荐，更快）')
    expect(store.fixedParams.fixedStrategy).toBe('enumerate')
  })
})

describe('FixedModePanel 权重阈值', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    startDiffSpy.mockReset().mockResolvedValue({})
    startLinearSpy.mockReset().mockResolvedValue({})
  })

  function mountPanel() {
    return mount(FixedModePanel, { global: { plugins: [ElementPlus] } })
  }

  it('提供「权重阈值」数字输入（默认 0 = 不限）并带生效范围提示', async () => {
    const wrapper = mountPanel()
    await flushPromises()
    const store = useAnalysisStore()

    expect(wrapper.text()).toContain('权重阈值')
    expect(wrapper.text()).toContain('0 = 不限')
    expect(wrapper.text()).toContain('仅“输出自由 + 枚举”时生效')
    expect(store.fixedParams.weightThreshold).toBe(0)
    // 控件与「搜索策略」同排
    expect(wrapper.find('.strategy-row input[type="number"], .strategy-row .el-input-number').exists()).toBe(true)
  })

  it('buildFixedPath 携带 weightThreshold，并随提交传给服务', async () => {
    const wrapper = mountPanel()
    await flushPromises()
    const store = useAnalysisStore()
    store.fixedParams.weightThreshold = 12

    const payload = (wrapper.vm as any).buildFixedPath()
    expect(payload.weightThreshold).toBe(12)

    await (wrapper.vm as any).submitAnalysis()
    await flushPromises()
    expect(startDiffSpy).toHaveBeenCalledTimes(1)
    const sent = startDiffSpy.mock.calls[0]?.[1] as Record<string, any>
    expect(sent.weightThreshold).toBe(12)
  })
})
