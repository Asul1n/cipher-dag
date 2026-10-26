import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import ConfigPageLayout from './ConfigPageLayout.vue'

describe('ConfigPageLayout', () => {
  it('有 #summary 槽时渲染右侧摘要栏', () => {
    const w = mount(ConfigPageLayout, {
      props: { title: '测试页' },
      slots: {
        content: '<div class="content">内容</div>',
        summary: '<div class="summary">摘要</div>',
      },
    })
    expect(w.find('.summary-col').exists()).toBe(true)
    expect(w.find('.summary').exists()).toBe(true)
    expect(w.find('.page-body').classes()).not.toContain('no-summary')
  })

  it('没有 #summary 槽时不保留空列，内容单栏占满', () => {
    const w = mount(ConfigPageLayout, {
      props: { title: '测试页' },
      slots: {
        content: '<div class="content">内容</div>',
      },
    })
    expect(w.find('.summary-col').exists()).toBe(false)
    expect(w.find('.page-body').classes()).toContain('no-summary')
  })
})
