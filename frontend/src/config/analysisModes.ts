// frontend/src/config/analysisModes.ts
import type { Component } from 'vue'
import { FlaskConical, GitCompare, Route } from 'lucide-vue-next'

export interface AnalysisMode {
  /** 路由 key：/analysis/<key> */
  key: string
  /** 顶栏显示名 */
  label: string
  /** 路由 meta.title */
  title: string
  icon: Component
  /** 路由懒加载组件 */
  component: () => Promise<Component>
}

// 分析模式的唯一注册表：router 与顶栏导航都从这里生成，加新模式只改这一处。
export const ANALYSIS_MODES: AnalysisMode[] = [
  {
    key: 'path-search',
    label: '路径搜索',
    title: '路径搜索',
    icon: Route,
    component: () => import('@/views/analysis-modes/PathSearchPanel.vue'),
  },
  {
    key: 'dl-research',
    label: 'DL 区分器研究',
    title: 'DL 区分器研究',
    icon: FlaskConical,
    component: () => import('@/views/analysis-modes/DlResearchPanel.vue'),
  },
  {
    key: 'dl-decomposition',
    label: '差分线性分解',
    title: '差分线性分解',
    icon: GitCompare,
    component: () => import('@/views/analysis-modes/DlDecompositionPanel.vue'),
  },
]

// 旧路由（三合一与 DLCT 下线前的 key）→ 新 key，保书签兼容。
// DLCT 前端已删，后端 /dlct API 保留；旧 /analysis/dlct 落到路径搜索。
export const LEGACY_ANALYSIS_REDIRECTS: Record<string, string> = {
  auto: 'path-search',
  fixed: 'path-search',
  constraint: 'path-search',
  dlct: 'path-search',
}
