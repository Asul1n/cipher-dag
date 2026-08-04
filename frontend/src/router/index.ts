import { createRouter, createWebHistory } from 'vue-router'
import AnalysisLayout from '@/layout/AnalysisLayout.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      component: () => import('@/layout/WorkbenchSidebar.vue'),
      children: [
        {
          path: 'editor',
          name: 'Editor',
          component: () => import('@/layout/canvas/FlowCanvas.vue')
        },
        {
          path: 'basic-params',
          name: 'BasicParams',
          component: () => import('@/views/BasicParamsForm.vue')
        },
        {
          path: 'analysis',
          component: AnalysisLayout,
          children: [
            {
              path: 'auto',
              name: 'analysis-auto',
              component: () => import('@/views/analysis-modes/AutoModePanel.vue')
            },
            {
              path: 'fixed',
              name: 'analysis-fixed',
              component: () => import('@/views/analysis-modes/FixedModePanel.vue')
            },
            {
              path: 'constraint',
              name: 'analysis-constraint',
              component: () => import('@/views/analysis-modes/ConstraintModePanel.vue')
            },
            {
              path: '',
              redirect: '/analysis/auto'
            }
          ]
        },
        {
          path: 'results',
          name: 'ResultsHistory',
          component: () => import('@/views/ResultsHistory.vue'),
          meta: { title: '分析结果历史' }
        }
      ]
    },
  ],
})

export default router
