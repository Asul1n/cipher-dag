// src/components/analysis/ConfigCard.test.ts
import { describe, it, expect, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ConfigCard from './ConfigCard.vue'

describe('ConfigCard 折叠', () => {
  beforeEach(() => setActivePinia(createPinia()))

  function mountCard() {
    return mount(ConfigCard, {
      props: { title: '测试卡', cardId: 'test-card' },
      slots: { default: '<div class="inner-content">内容</div>' },
    })
  }

  it('默认展开并渲染插槽内容', () => {
    const wrapper = mountCard()
    expect(wrapper.find('.card-content.collapsed').exists()).toBe(false)
    expect(wrapper.find('.inner-content').exists()).toBe(true)
  })

  it('点击标题切换 collapsed 类', async () => {
    const wrapper = mountCard()
    await wrapper.find('.card-header').trigger('click')
    expect(wrapper.find('.card-content').classes()).toContain('collapsed')
    await wrapper.find('.card-header').trigger('click')
    expect(wrapper.find('.card-content').classes()).not.toContain('collapsed')
  })

  it('折叠后内容仍留在 DOM（grid 0fr 视觉收起，不销毁状态）', async () => {
    const wrapper = mountCard()
    await wrapper.find('.card-header').trigger('click')
    expect(wrapper.find('.inner-content').exists()).toBe(true)
  })

  it('插槽外包一层 card-content-clip（overflow hidden 的 grid 子项）', () => {
    const wrapper = mountCard()
    expect(wrapper.find('.card-content > .card-content-clip').exists()).toBe(true)
  })
})
