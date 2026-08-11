import { useNodeStore } from '@/stores/useNodeStore'
import { useEdgeStore } from '@/stores/useEdgeStore'
import { useX6Graph } from '@/hooks/useX6Graph'
import type {
  CanonicalEdge,
  CanonicalNode,
  CanonicalRoundFunction,
} from '@/types/roundfunc'

/**
 * 统一轮函数图导出/渲染器。
 * 库的"加载到画布"和快照的"恢复"共用本 composable，行为一致、只维护一处。
 */
export function useRoundFunctionGraph() {
  const nodeStore = useNodeStore()
  const edgeStore = useEdgeStore()
  const { graph } = useX6Graph()

  /** 从当前画布导出规范格式 */
  function exportCurrentToRoundFunction(): CanonicalRoundFunction {
    const instance = graph.value
    if (!instance) return { version: 1, nodes: [], edges: [] }

    const names: Record<string, string> = {}
    nodeStore.nodes.forEach((n) => {
      names[n.id] = n.data?.name || n.id
    })

    const nodes: CanonicalNode[] = instance.getNodes().map((x6Node: any) => {
      const data = x6Node.getData() || {}
      const pos = x6Node.position()
      return {
        id: String(x6Node.id),
        name: String(data.name || names[x6Node.id] || x6Node.id),
        type: String(x6Node.shape).replace('cipher-', ''),
        x: Number(pos.x),
        y: Number(pos.y),
        props: { ...data },
      }
    })

    const nodeIds = new Set(nodes.map((n) => n.id))
    const edges: CanonicalEdge[] = instance.getEdges().map((edge: any) => {
      const source = edge.getSource()
      const target = edge.getTarget()
      return {
        source: String(source?.cell ?? source),
        sourcePort: String(source?.port ?? 'out'),
        target: String(target?.cell ?? target),
        targetPort: String(target?.port ?? 'in'),
      }
    }).filter((e: CanonicalEdge) =>
      nodeIds.has(e.source) && nodeIds.has(e.target))

    return { version: 1, nodes, edges }
  }

  /** 从规范格式重建画布 */
  function renderRoundFunctionToGraph(canonical: CanonicalRoundFunction): void {
    const instance = graph.value
    if (!instance) return

    nodeStore.clearNodes()
    edgeStore.clearEdges()

    renderCellsIntoGraph(instance, canonical)

    canonical.nodes.forEach((n) => {
      nodeStore.addNode({
        id: n.id,
        type: n.type,
        shape: `cipher-${n.type}`,
        x: Number(n.x),
        y: Number(n.y),
        data: { ...n.props, name: n.name },
      })
    })

    instance.centerContent()
  }

  return {
    exportCurrentToRoundFunction,
    renderRoundFunctionToGraph,
    graph,
  }
}

/** plain-var 按 mode 构造端口项 */
export function buildPlainVarPorts(mode: string): { items: { id: string; group: string }[] } {
  if (mode === 'output') return { items: [{ id: 'in', group: 'in' }] }
  return { items: [{ id: 'out', group: 'out' }] }
}

/**
 * 把规范格式转成 X6 fromJSON 可用的 cell 数组。
 *
 * 注意：边必须带 `shape: 'edge'`——X6 的 Model.fromJSON 对平铺数组的每个 cell
 * 都要求 `shape` 已注册，否则直接 throw（曾导致加载后画布空白）。
 */
export function buildRenderCells(canonical: CanonicalRoundFunction): any[] {
  const cells: any[] = canonical.nodes.map((n) => {
    const shape = `cipher-${n.type}`
    return {
      id: n.id,
      shape,
      x: Number(n.x),
      y: Number(n.y),
      data: { ...n.props, name: n.name },
      ...(n.type === 'plain-var'
        ? { ports: buildPlainVarPorts(String(n.props.mode || 'input')) }
        : {}),
    }
  })

  const edges: any[] = canonical.edges.map((e) => ({
    shape: 'edge',
    source: { cell: e.source, port: e.sourcePort },
    target: { cell: e.target, port: e.targetPort },
    zIndex: 1,
  }))

  return [...cells, ...edges]
}

/**
 * 把规范格式渲染进给定 graph 实例（清空画布 + fromJSON）。
 *
 * 单独抽出以便测试直接走真实渲染路径。两个关键约束：
 * 1. 边的 cell 必须带 `shape: 'edge'`（buildRenderCells 已处理），否则 fromJSON throw；
 * 2. fromJSON 不能传 `{ silent: true }` —— X6 的渲染调度器靠 model 的
 *    'reseted'/'cell:added' 事件创建视图，silent 会抑制这些事件导致画布空白
 *    （cell 存在于 model 但没有视图）。不带 silent 也不会触发 node:added
 *    （reset 内部对 collection.add 恒用 silent），store 由调用方手动同步。
 */
export function renderCellsIntoGraph(instance: any, canonical: CanonicalRoundFunction): void {
  instance.clearCells()
  instance.fromJSON(buildRenderCells(canonical))
}
