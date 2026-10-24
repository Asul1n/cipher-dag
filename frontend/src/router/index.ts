import { createRouter, createWebHistory } from 'vue-router'
import AnalysisLayout from '@/layout/AnalysisLayout.vue'
import { ANALYSIS_MODES, LEGACY_ANALYSIS_REDIRECTS } from '@/config/analysisModes'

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
            ...ANALYSIS_MODES.map((mode) => ({
              path: mode.key,
              name: `analysis-${mode.key}`,
              component: mode.component,
              meta: { title: mode.title },
            })),
            ...Object.entries(LEGACY_ANALYSIS_REDIRECTS).map(([from, to]) => ({
              path: from,
              redirect: `/analysis/${to}`,
            })),
            {
              path: '',
              redirect: `/analysis/${ANALYSIS_MODES[0]!.key}`,
            },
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
