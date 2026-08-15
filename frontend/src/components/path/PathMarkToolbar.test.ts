import { describe, it, expect, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { usePathVizStore } from '@/stores/usePathVizStore'

import PathMarkToolbar from './PathMarkToolbar.vue'

const result = {
  solutions: [{ a: '1' }, { a: '2' }],
  io_map: { inputs: ['x'], outputs: ['y'] },
  round_num: 4,
}

function mountBar() {
  const store = usePathVizStore()
  store.open(result as any)
  return { store, wrapper: mount(PathMarkToolbar, {
    props: { store },
    global: { plugins: [createPinia()] },
  }) }
}

describe('PathMarkToolbar', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('渲染轮次/轨迹/并集控件', () => {
    const { wrapper } = mountBar()
    expect(wrapper.find('.trail-indicator').text()).toBe('1/2')
    expect(wrapper.find('.round-indicator').text()).toBe('1/4')
  })

  it('步进按钮驱动 store', async () => {
    const { store, wrapper } = mountBar()
    await wrapper.find('[data-testid="step-forward"]').trigger('click')
    expect(store.round).toBe(2)
    await wrapper.find('[data-testid="step-backward"]').trigger('click')
    expect(store.round).toBe(1)
  })

  it('轨迹切换驱动 store', async () => {
    const { store, wrapper } = mountBar()
    await wrapper.find('[data-testid="trail-next"]').trigger('click')
    expect(store.trailIndex).toBe(1)
  })

  it('关闭按钮触发 close 事件', async () => {
    const { wrapper } = mountBar()
    await wrapper.find('[data-testid="close"]').trigger('click')
    expect(wrapper.emitted('close')).toBeTruthy()
  })
})
