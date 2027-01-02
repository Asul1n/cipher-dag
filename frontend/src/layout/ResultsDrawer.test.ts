import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { createPinia, setActivePinia } from 'pinia'
import ResultsDrawer from './ResultsDrawer.vue'
import { useResultsStore, type AnalysisResult } from '@/stores/useResultsStore'

vi.mock('vue-router', () => ({
  useRouter: () => ({ push: vi.fn() }),
  useRoute: () => ({ fullPath: '/analysis' }),
}))

function makeResult(solve_status: 'sat' | 'unsat' | 'timeout'): AnalysisResult {
  return {
    task_id: `t-${solve_status}`,
    status: 'success',
    domain: 'differential',
    task_type: 'diff_auto_search',
    execution_time: 0.5,
    data: {
      solve_status,
      solutions: [],
      cvc_code: '',
      engine: 'stp',
      file_path: '',
      weight_count: 0,
    },
  }
}

describe('ResultsDrawer', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it.each(['sat', 'unsat', 'timeout'] as const)(
    '当 currentResult 变为 %s 时自动打开抽屉，不再静默吞掉反馈',
    async (status) => {
      const store = useResultsStore()
      const wrapper = mount(ResultsDrawer, {
        global: {
          stubs: {
            'el-drawer': {
              props: ['modelValue'],
              template: '<div class="drawer-stub" :data-open="String(modelValue)"><slot /></div>',
            },
            'el-button': true,
            'el-icon': true,
            'el-empty': true,
            ResultsPanel: true,
            LinearResultPanel: true,
          },
        },
      })

      expect(wrapper.find('.drawer-stub').attributes('data-open')).toBe('false')
      store.currentResult = makeResult(status)
      await nextTick()
      expect(wrapper.find('.drawer-stub').attributes('data-open')).toBe('true')
    },
  )
})
