import type { Graph, Node } from '@antv/x6'
import {
  computeActiveByNode,
  type IoMap, type NodeMark, type GraphNodeRef,
} from '@/utils/pathMapping'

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
 * - HTML 覆盖层在【输入/输出节点】与【传播边中点】渲染差分值徽标
 *
 * 全部定位用 graph.localToClient + HTML 徽标，可控可测，不依赖 X6 自定义 tool
 * 或边标签（避免与位宽校验标签互相干扰）。
 */
export function applyMarkingToGraph(
  graph: Graph | undefined,
  overlayEl: HTMLElement | null,
  opts: MarkingOptions,
): void {
  if (!graph) return
  const nodes = graph.getNodes()
  const refs = nodes.map(n => ({ id: n.id, type: (n.shape || '').replace('cipher-', '') }))
  const marks = computeActiveByNode(
    opts.trails, opts.ioMap, refs, opts.round, opts.trailIndex, opts.showUnion,
  )

  // 1) boundary 高亮环：先清后加
  for (const node of nodes) {
    node.removeTools()
    if (marks[node.id]?.active) {
      node.addTools([{ name: 'boundary', args: { padding: 4, useCellGeometry: true, attrs: BOUNDARY_ATTRS } }])
    }
  }

  // 2) HTML 覆盖层：输入/输出节点徽标 + 传播边徽标
  renderPropagationOverlay(graph, overlayEl, nodes, refs, marks, opts.ioMap)
}

/**
 * 在覆盖层中渲染：
 * - 输入/输出 plain-var 节点：节点上方显示自身边界值（input{i}_r{r} / output{i}_r{r}）
 * - 活跃传播边：边中点显示流经的差分值（源节点输出）
 */
export function renderPropagationOverlay(
  graph: Graph,
  overlayEl: HTMLElement | null,
  nodes: Node[],
  refs: GraphNodeRef[],
  marks: Record<string, NodeMark>,
  ioMap: IoMap,
): void {
  if (!overlayEl) return
  overlayEl.innerHTML = ''

  // 2a) 输入/输出节点徽标（值均来自 marks，已按选中轨迹/并集算好）
  for (const node of nodes) {
    const ref = refs.find(r => r.id === node.id)
    if (!ref || ref.type !== 'plain-var') continue
    const mark = marks[node.id]
    if (!mark?.active || !mark.value) continue
    const pos = node.position()
    const size = node.size()
    const p = graph.localToClient(pos.x + size.width / 2, pos.y)
    appendBadge(overlayEl, p.x, p.y, mark.value, 'above')
  }

  // 2b) 传播边徽标（源节点输出非零）
  // 跳过与输入/输出节点直接相连的边界边：其值已由 I/O 节点徽标覆盖，避免重复。
  for (const edge of graph.getEdges()) {
    const src = edge.getSourceNode()
    const tgt = edge.getTargetNode()
    if (!src || !tgt) continue
    if (ioMap.inputs.includes(src.id)) continue   // 输入节点连出的边 = 输入边界值
    if (ioMap.outputs.includes(tgt.id)) continue  // 连入输出节点的边 = 输出边界值
    const srcMark = marks[src.id]
    if (!srcMark?.active || !srcMark.value) continue
    const view = graph.findViewByCell(edge) as { getPointAtRatio?: (r: number) => { x: number; y: number } } | null
    if (!view?.getPointAtRatio) continue
    const mid = view.getPointAtRatio(0.5)
    const client = graph.localToClient(mid.x, mid.y)
    appendBadge(overlayEl, client.x, client.y, srcMark.value, 'center')
  }
}

function appendBadge(
  overlayEl: HTMLElement,
  clientX: number,
  clientY: number,
  value: string,
  anchor: 'above' | 'center',
): void {
  const badge = document.createElement('div')
  badge.className = 'path-value-badge'
  badge.textContent = value
  badge.style.left = `${clientX}px`
  badge.style.top = `${clientY}px`
  if (anchor === 'above') {
    badge.dataset.anchor = 'above'
  } else {
    badge.dataset.anchor = 'center'
  }
  overlayEl.appendChild(badge)
}

/** 覆盖层徽标样式（挂到 document，供 FlowCanvas 里的覆盖层使用） */
export function injectValueBadgeStyle(): void {
  if (document.getElementById('path-value-badge-style')) return
  const style = document.createElement('style')
  style.id = 'path-value-badge-style'
  style.textContent = `
.path-value-badge {
  position: fixed;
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
.path-value-badge[data-anchor="above"] { transform: translate(-50%, -100%); margin-top: -4px; }
.path-value-badge[data-anchor="center"] { transform: translate(-50%, -50%); }
`
  document.head.appendChild(style)
}
