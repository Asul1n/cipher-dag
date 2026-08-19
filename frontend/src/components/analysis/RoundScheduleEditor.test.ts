import { describe, it, expect, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { useRoundScheduleStore } from '@/stores/useRoundScheduleStore'

import RoundScheduleEditor from './RoundScheduleEditor.vue'

describe('RoundScheduleEditor', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('renders the round schedule editor container', () => {
    const wrapper = mount(RoundScheduleEditor)
    expect(wrapper.find('[data-testid="round-schedule-editor"]').exists()).toBe(true)
  })

  it('renders a slot row per cycle slot when enabled', () => {
    const schedule = useRoundScheduleStore()
    schedule.enabled = true
    schedule.addSlot()
    schedule.addSlot()

    const wrapper = mount(RoundScheduleEditor)
    expect(wrapper.findAll('.schedule-slot').length).toBe(2)
    expect(wrapper.text()).toContain('周期槽')
  })

  it('renders the per-round preview when slots exist', () => {
    const schedule = useRoundScheduleStore()
    schedule.enabled = true
    schedule.addSlot()
    schedule.addSlot()

    const wrapper = mount(RoundScheduleEditor)
    // 默认 roundNum=5，两个周期槽循环 → 5 个预览标签
    expect(wrapper.findAll('.preview-tag').length).toBe(5)
  })
})
