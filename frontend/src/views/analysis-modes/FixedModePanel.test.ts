import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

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
vi.mock('@/components/analysis/ParamCard.vue', () => ({
  default: { template: '<div><slot /></div>' },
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
  useDiffAnalysisService: () => ({ startDifferentialAnalysis: vi.fn().mockResolvedValue({}) }),
  buildFixedPathExtras: (fp: unknown) => fp,
}))
vi.mock('@/api/analyze/linear', () => ({
  useLinearAnalysisService: () => ({ startLinearAnalysis: vi.fn() }),
}))

import FixedModePanel from './FixedModePanel.vue'
import { useProjectStore } from '@/stores/useProjectStore'

describe('FixedModePanel', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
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
