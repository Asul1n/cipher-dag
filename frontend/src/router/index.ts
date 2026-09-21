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
              component: () => import('@/views/analysis-modes/AutoModePanel.vue'),
              meta: { title: '自动搜索' }
            },
            {
              path: 'fixed',
              name: 'analysis-fixed',
              component: () => import('@/views/analysis-modes/FixedModePanel.vue'),
              meta: { title: '固定路径验证' }
            },
            {
              path: 'constraint',
              name: 'analysis-constraint',
              component: () => import('@/views/analysis-modes/ConstraintModePanel.vue'),
              meta: { title: '约束挖掘' }
            },
            {
              path: 'dlct',
              name: 'analysis-dlct',
              component: () => import('@/views/analysis-modes/DLCTModePanel.vue'),
              meta: { title: 'DLCT 分析' }
            },
            {
              path: 'dl-decomposition',
              name: 'analysis-dl-decomposition',
              component: () => import('@/views/analysis-modes/DlDecompositionPanel.vue'),
              meta: { title: '差分线性分解' }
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
