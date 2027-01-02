// src/views/analysis-modes/PathSearchPanel.test.ts
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, enableAutoUnmount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

vi.mock('./AutoModePanel.vue', () => ({
  default: { template: '<div data-testid="panel-auto" />' },
}))
vi.mock('./FixedModePanel.vue', () => ({
  default: { template: '<div data-testid="panel-fixed" />' },
}))
vi.mock('./ConstraintModePanel.vue', () => ({
  default: { template: '<div data-testid="panel-constraint" />' },
}))

import PathSearchPanel from './PathSearchPanel.vue'

describe('PathSearchPanel 场景切换', () => {
  beforeEach(() => setActivePinia(createPinia()))

  // happy-dom 对未连接到 document 的元素 getComputedStyle 返回空值，
  // VTU 的 isVisible() 会误判；attachTo 使 v-show 的 display:none 可被计算。
  enableAutoUnmount(afterEach)

  function mountPanel() {
    return mount(PathSearchPanel, { attachTo: document.body, global: { plugins: [] } })
  }

  it('渲染三个场景 tab，默认自动发现', () => {
    const wrapper = mountPanel()
    const tabs = wrapper.findAll('.scenario-tab')
    expect(tabs).toHaveLength(3)
    expect(tabs.map((t) => t.text())).toEqual(['自动发现', '固定路径', '约束导向'])
    expect(tabs[0]!.classes()).toContain('is-active')
  })

  it('点击 tab 切换可见面板；旧面板 v-show 隐藏而非销毁', async () => {
    const wrapper = mountPanel()
    expect(wrapper.find('[data-testid="panel-auto"]').isVisible()).toBe(true)
    expect(wrapper.find('[data-testid="panel-fixed"]').isVisible()).toBe(false)

    await wrapper.find('[data-testid="scenario-fixed"]').trigger('click')
    expect(wrapper.find('[data-testid="panel-fixed"]').isVisible()).toBe(true)
    expect(wrapper.find('[data-testid="panel-auto"]').isVisible()).toBe(false)
    // v-show：组件仍在 DOM 中（保状态），不是 v-if 的销毁
    expect(wrapper.find('[data-testid="panel-auto"]').exists()).toBe(true)
  })
})
