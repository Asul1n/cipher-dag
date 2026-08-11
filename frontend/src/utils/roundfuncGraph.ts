import type {
  CanonicalEdge,
  CanonicalNode,
  CanonicalRoundFunction,
  RoundFunctionEntry,
} from '@/types/roundfunc'

/** 旧快照中节点/边的形状（来自 useSnapshotStore） */
interface LegacySnapNode {
  id: string
  type?: string
  position?: { x?: number; y?: number }
  x?: number
  y?: number
  data?: Record<string, any>
  size?: { width?: number; height?: number }
}
interface LegacySnapEdge {
  id: string
  source: string | { cell?: string; port?: string }
  target: string | { cell?: string; port?: string }
  data?: Record<string, any>
  zIndex?: number
}
interface LegacySnapshot {
  id: string
  name: string
  timestamp: string
  nodes: LegacySnapNode[]
  edges: LegacySnapEdge[]
}

/** 推断分支数：input 模式的 plain-var 节点数 */
export function inferBranchNum(nodes: CanonicalNode[]): number {
  return nodes.filter(
    (n) => n.type === 'plain-var' && n.props.mode === 'input',
  ).length
}

/** 推断比特数：出现次数最多的 bitwidth，兜底用 fallback */
export function inferBitwidth(nodes: CanonicalNode[], fallback: number): number {
  const counts = new Map<number, number>()
  nodes.forEach((n) => {
    const bw = Number(n.props.bitwidth)
    if (!Number.isNaN(bw) && bw > 0) {
      counts.set(bw, (counts.get(bw) ?? 0) + 1)
    }
  })
  let best = fallback
  let bestCount = 0
  counts.forEach((count, bw) => {
    if (count > bestCount) {
      bestCount = count
      best = bw
    }
  })
  return best
}

/** 由节点结构生成默认标签 */
export function defaultTagsFor(
  branchNum: number,
  bitwidth: number,
  nodes: CanonicalNode[],
): string[] {
  const tags: string[] = []
  const hasSbox = nodes.some((n) => n.type === 'sbox')
  const hasModadd = nodes.some((n) => n.type === 'modadd')
  if (hasSbox) tags.push('SPN')
  if (hasModadd) tags.push('ARX')
  if (branchNum > 0) tags.push(`${branchNum}路`)
  if (bitwidth > 0) tags.push(`${bitwidth}bit`)
  return tags
}

/** 旧快照 → 库条目（尽力转换，端口缺失回退默认端口） */
export function convertLegacySnapshotToEntry(
  snap: LegacySnapshot,
): RoundFunctionEntry | null {
  const nodes: CanonicalNode[] = snap.nodes
    .filter((n) => n.id && n.type)
    .map((n) => ({
      id: String(n.id),
      name: String(n.data?.name || n.id),
      type: String(n.type).replace(/^cipher-/, ''),
      x: Number(n.position?.x ?? n.x ?? 100),
      y: Number(n.position?.y ?? n.y ?? 100),
      props: { ...(n.data ?? {}) },
    }))

  if (nodes.length === 0) return null

  const nodeIds = new Set(nodes.map((n) => n.id))
  const edges = snap.edges
    .filter((e) => e.source && e.target)
    .map((e): CanonicalEdge => {
      const src = typeof e.source === 'string' ? e.source : e.source?.cell
      const tgt = typeof e.target === 'string' ? e.target : e.target?.cell
      const srcPort =
        (typeof e.source === 'object' && e.source?.port) || 'out'
      const tgtPort =
        (typeof e.target === 'object' && e.target?.port) || 'in'
      return {
        source: String(src),
        sourcePort: srcPort,
        target: String(tgt),
        targetPort: tgtPort,
      }
    })
    // 只保留两端节点都存在的边
    .filter((e) => nodeIds.has(e.source) && nodeIds.has(e.target))

  const branchNum = inferBranchNum(nodes)
  const bitwidth = inferBitwidth(nodes, 8)

  return {
    id: `migrated_${snap.id}`,
    name: snap.name,
    branchNum,
    bitwidth,
    tags: defaultTagsFor(branchNum, bitwidth, nodes),
    isPreset: false,
    source: 'migrated',
    graph: { version: 1, nodes, edges },
  }
}

export type { CanonicalRoundFunction }
