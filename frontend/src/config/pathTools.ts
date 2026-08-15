import { ToolsView } from '@antv/x6'
import { Dom } from '@antv/x6-common'
import type { Graph } from '@antv/x6'
// @antv/x6 主入口不导出 NodeTool（仅类型中有），需从注册表深路径导入
import { NodeTool } from '@antv/x6/es/registry/tool/index.js'
import { computeActiveByNode, type IoMap, type GraphNodeRef } from '@/utils/pathMapping'

/** diff-badge tool 选项 */
interface DiffBadgeOptions extends ToolsView.ToolItem.Options {
  value?: string
  yOffset?: number
}

/** 自定义 tool：节点上方显示差分值徽标。
 *
 * 注意必须用「类 + 原型方法」而非 ToolsView.ToolItem.define({ onRender, update })——
 * define 只把方法存进 options，不会挂到原型上，render() 调用的仍是基类空方法。
 */
export class DiffBadge extends ToolsView.ToolItem<DiffBadgeOptions> {
  onRender() {
    this.update()
  }

  update() {
    const { value, yOffset = 20 } = this.options
    const text = String(value ?? '')
    const fontSize = 10
    const padX = 4
    const badgeW = Math.max(22, text.length * 6 + padX * 2)
    const badgeH = 16

    // ToolItem.render() 把 markup 的 selectors 存进 this.childNodes（不是 this.selectors）。
    // 所有样式/文本都在这里显式设置，不依赖 define 的 attrs（它不会自动应用且会干扰文本）。
    const body = this.childNodes.body
    const label = this.childNodes.label
    if (body) {
      Dom.attr(body, {
        width: badgeW, height: badgeH,
        fill: '#f97316', stroke: '#ffffff', 'stroke-width': 1, rx: 3, ry: 3,
      })
    }
    if (label) {
      // X6 的 setAttrs/Dom.attr 不会把 text 转成 textContent，直接用 textContent 设置文本
      label.textContent = text
      Dom.attr(label, {
        x: badgeW / 2, y: badgeH / 2,
        fill: '#ffffff', 'font-size': fontSize,
        'text-anchor': 'middle', 'dominant-baseline': 'central',
      })
    }

    const bbox = (this.cellView as any).getBBox()
    const x = bbox.x + (bbox.width - badgeW) / 2
    const y = bbox.y - badgeH - yOffset
    Dom.attr(this.container, { transform: `translate(${x}, ${y})` })
    return this
  }
}

// 配置 markup 与 name（类式 tool 用静态 config 挂默认值，render() 读取 this.options.markup）
DiffBadge.config({
  name: 'diff-badge',
  markup: [
    { tagName: 'rect', selector: 'body' },
    { tagName: 'text', selector: 'label' },
  ],
})

// 注册到 NodeTool 注册表，使 node.addTools({ name: 'diff-badge' }) 可用
NodeTool.registry.register('diff-badge', DiffBadge)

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
 * 活跃节点叠加 boundary + diff-badge，非活跃节点清除 tools。
 */
export function applyMarkingToGraph(
  graph: Graph | undefined,
  opts: MarkingOptions,
): void {
  if (!graph) return
  const x6Nodes = graph.getNodes()
  const nodes: GraphNodeRef[] = x6Nodes.map(n => ({
    id: n.id,
    // X6 节点 shape 为 cipher-{type}，去掉前缀得到后端命名用的 type
    type: (n.shape || '').replace('cipher-', ''),
  }))
  const marks = computeActiveByNode(
    opts.trails, opts.ioMap, nodes, opts.round, opts.trailIndex, opts.showUnion,
  )

  for (const node of x6Nodes) {
    const mark = marks[node.id]
    if (mark?.active) {
      const value = mark.value ?? ''
      node.addTools([
        { name: 'boundary', args: { padding: 4, useCellGeometry: true, attrs: BOUNDARY_ATTRS } },
        { name: 'diff-badge', args: { value } },
      ])
    } else {
      node.removeTools()
    }
  }
}
