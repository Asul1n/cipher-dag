import type { CanonicalRoundFunction } from '@/types/roundfunc'
import { generatePorts } from '@/composables/portResolver'

export interface AnalysisGraphNode {
  id: string
  name: string
  type: string
  ports: { inputs: string[]; outputs: string[] }
  props: Record<string, any>
}

export interface AnalysisGraphEdge {
  source: string
  source_port?: string
  target: string
  target_port?: string
}

export interface AnalysisGraph {
  nodes: AnalysisGraphNode[]
  edges: AnalysisGraphEdge[]
}

/**
 * 库条目规范图（按 ID，渲染格式）→ 分析导出图（按名称，端口/边形状与
 * useExportGraph.exportGraph 一致），供 CipherRequest.roundFunctions 嵌入。
 */
export function libraryGraphToAnalysisGraph(
  canonical: CanonicalRoundFunction,
): AnalysisGraph {
  const nameById: Record<string, string> = {}
  const nodes: AnalysisGraphNode[] = canonical.nodes.map((n) => {
    nameById[n.id] = n.name
    const ports = generatePorts({ type: n.type, data: { props: n.props } })
    return {
      id: n.id,
      name: n.name,
      type: n.type,
      ports: { inputs: ports.inputs, outputs: ports.outputs },
      props: { ...n.props },
    }
  })
  const edges = canonical.edges
    .filter((e) => Boolean(nameById[e.source] && nameById[e.target]))
    .map((e) => ({
      source: nameById[e.source]!,
      source_port: e.sourcePort,
      target: nameById[e.target]!,
      target_port: e.targetPort,
    }))
  return { nodes, edges }
}
