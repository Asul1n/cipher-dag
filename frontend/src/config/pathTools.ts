import type { Graph, Node } from '@antv/x6'
import { computeActiveByNode, type IoMap, type NodeMark } from '@/utils/pathMapping'

/** 标记应用选项 */
export interface MarkingOptions {
  trails: Record<string, string>[]
  ioMap: IoMap
  round: number
  trailIndex: number
  showUnion: boolean
}

const BOUNDARY_ATTRS = { stroke: '#f97316', 'stroke-width': 2, fill: 'none' }

/**
 * 将固定路径差分标记应用到 X6 图上：
 * - 活跃节点叠加内置 boundary tool（橙色高亮环）
 * - 用 HTML 覆盖层在节点上方显示差分值徽标
 *
 * 不使用自定义 X6 tool：Vite 双包问题导致注册进深路径的 NodeTool 注册表
 * 与 @antv/x6 主入口预打包实例的注册表不一致，addTools 按名查找永远找不到。
 * 改用 graph.localToClient 定位的 HTML 徽标，完全可控、可测。
 */
export function applyMarkingToGraph(
  graph: Graph | undefined,
  overlayEl: HTMLElement | null,
  opts: MarkingOptions,
): void {
  if (!graph) return
  const nodes = graph.getNodes()

  // 计算每个节点的活跃状态与值
  const refs = nodes.map(n => ({ id: n.id, type: (n.shape || '').replace('cipher-', '') }))
  const marks = computeActiveByNode(
    opts.trails, opts.ioMap, refs, opts.round, opts.trailIndex, opts.showUnion,
  )

  // 1) boundary 高亮环：先清后加，避免工具叠加
  for (const node of nodes) {
    node.removeTools()
    if (marks[node.id]?.active) {
      node.addTools([{ name: 'boundary', args: { padding: 4, useCellGeometry: true, attrs: BOUNDARY_ATTRS } }])
    }
  }

  // 2) HTML 覆盖层徽标
  renderValueOverlay(graph, overlayEl, nodes, marks)
}

/**
 * 在覆盖层中渲染每个活跃节点的差分值徽标。
 * 徽标为 position:fixed 的小块，位于节点顶边中心上方。
 */
export function renderValueOverlay(
  graph: Graph,
  overlayEl: HTMLElement | null,
  nodes: Node[],
  marks: Record<string, NodeMark>,
): void {
  if (!overlayEl) return
  overlayEl.innerHTML = ''

  for (const node of nodes) {
    const mark = marks[node.id]
    if (!mark?.active || !mark.value) continue

    const pos = node.position()
    const size = node.size()
    const p = graph.localToClient(pos.x + size.width / 2, pos.y)

    const badge = document.createElement('div')
    badge.className = 'path-value-badge'
    badge.textContent = mark.value
    badge.style.left = `${p.x}px`
    badge.style.top = `${p.y}px`
    overlayEl.appendChild(badge)
  }
}

/** 覆盖层徽标样式（挂到 document，供 FlowCanvas 里的覆盖层使用） */
export function injectValueBadgeStyle(): void {
  if (document.getElementById('path-value-badge-style')) return
  const style = document.createElement('style')
  style.id = 'path-value-badge-style'
  style.textContent = `
.path-value-badge {
  position: fixed;
  transform: translate(-50%, -100%);
  margin-top: -4px;
  background: #f97316;
  color: #ffffff;
  font-size: 10px;
  line-height: 1;
  padding: 2px 5px;
  border-radius: 3px;
  font-family: monospace;
  white-space: nowrap;
  pointer-events: none;
  z-index: 40;
  box-shadow: 0 1px 3px rgba(0,0,0,0.3);
}
`
  document.head.appendChild(style)
}
