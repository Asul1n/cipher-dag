import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus, { ElMessageBox } from 'element-plus'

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

describe('FixedModePanel 概率阈值', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    startDiffSpy.mockReset().mockResolvedValue({})
    startLinearSpy.mockReset().mockResolvedValue({})
  })

  function mountPanel() {
    return mount(FixedModePanel, { global: { plugins: [ElementPlus] } })
  }

  it('提供「概率阈值 2^-N」数字输入，0 = 不限，并说明生效范围', async () => {
    const wrapper = mountPanel()
    await flushPromises()
    const store = useAnalysisStore()

    expect(wrapper.text()).toContain('概率阈值')
    expect(wrapper.text()).toContain('2^-N')
    expect(wrapper.text()).toContain('0 = 不限')
    expect(wrapper.text()).toContain('只保留 weight ≤ N')
    expect(store.fixedParams.weightThreshold).toBe(0)
  })

  it('不再渲染「最大活跃 S-box 数」', async () => {
    const wrapper = mountPanel()
    await flushPromises()
    expect(wrapper.text()).not.toContain('最大活跃 S-box')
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

describe('FixedModePanel 搜索深度与密码轮数联动', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    startDiffSpy.mockReset().mockResolvedValue({})
    startLinearSpy.mockReset().mockResolvedValue({})
  })

  function mountPanel() {
    return mount(FixedModePanel, { global: { plugins: [ElementPlus] } })
  }

  it('默认显示密码轮数，payload 的 searchDepth 同值', async () => {
    const projectStore = useProjectStore()
    projectStore.updateConfig({ roundNum: 7 })
    const wrapper = mountPanel()
    await flushPromises()

    expect((wrapper.vm as any).searchDepth).toBe(7)
    const payload = (wrapper.vm as any).buildFixedPath()
    expect(payload.searchDepth).toBe(7)
    expect('maxActiveSBoxes' in payload).toBe(false)
    expect('threshold' in payload).toBe(false)
  })

  it('确认弹窗后同步修改密码设置轮数', async () => {
    const projectStore = useProjectStore()
    projectStore.updateConfig({ roundNum: 5 })
    const wrapper = mountPanel()
    await flushPromises()

    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as any)
    await (wrapper.vm as any).onDepthChange(9)

    expect(projectStore.config.roundNum).toBe(9)
    expect((wrapper.vm as any).searchDepth).toBe(9)
    confirmSpy.mockRestore()
  })

  it('取消弹窗后回退到密码设置轮数', async () => {
    const projectStore = useProjectStore()
    projectStore.updateConfig({ roundNum: 5 })
    const wrapper = mountPanel()
    await flushPromises()

    const confirmSpy = vi.spyOn(ElMessageBox, 'confirm').mockRejectedValue(new Error('cancel'))
    await (wrapper.vm as any).onDepthChange(9)

    expect(projectStore.config.roundNum).toBe(5)
    expect((wrapper.vm as any).searchDepth).toBe(5)
    confirmSpy.mockRestore()
  })
})
