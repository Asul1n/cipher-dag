import type {
  CanonicalEdge,
  CanonicalNode,
  CanonicalRoundFunction,
  RoundFunctionEntry,
  RoundFunctionResultContext,
} from '@/types/roundfunc'
import type { CreateRoundFunctionPayload } from '@/api/roundfunc'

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

/** 读取 localStorage 旧快照并转成可迁入的条目载荷 */
export function collectLegacySnapshots(): CreateRoundFunctionPayload[] {
  const raw = localStorage.getItem('analysis-snapshots')
  if (!raw) return []
  try {
    const store = JSON.parse(raw)
    const snapshots = store?.savedSnapshots ?? store ?? {}
    const entries: CreateRoundFunctionPayload[] = []
    Object.values(snapshots).forEach((snap: any) => {
      const entry = convertLegacySnapshotToEntry(snap)
      if (entry) {
        entries.push({
          name: entry.name,
          branchNum: entry.branchNum,
          bitwidth: entry.bitwidth,
          tags: entry.tags,
          source: 'migrated',
          graph: entry.graph,
        })
      }
    })
    return entries
  } catch (e) {
    console.warn('解析旧快照失败', e)
    return []
  }
}

/** 执行迁移：转储 → 调 API → 清 localStorage */
export async function runSnapshotMigration(
  migrate: (entries: CreateRoundFunctionPayload[]) => Promise<string[]>,
): Promise<number> {
  const legacy = collectLegacySnapshots()
  if (legacy.length === 0) return 0
  const ids = await migrate(legacy)
  if (ids.length > 0) {
    localStorage.removeItem('analysis-snapshots')
  }
  return ids.length
}

/** 结构对比：返回 true 表示两图结构一致（忽略 x/y 位置） */
export function compareRoundFunctionStructures(
  a: CanonicalRoundFunction,
  b: CanonicalRoundFunction,
): boolean {
  if (a.nodes.length !== b.nodes.length) return false
  if (a.edges.length !== b.edges.length) return false

  const sigOf = (n: CanonicalNode) => {
    const props = Object.keys(n.props)
      .sort()
      .map((k) => `${k}=${JSON.stringify(n.props[k])}`)
      .join('|')
    return `${n.type}|${n.name}|${props}`
  }

  const aNodes = new Map(a.nodes.map((n) => [n.id, sigOf(n)]))
  const bNodes = new Map(b.nodes.map((n) => [n.id, sigOf(n)]))
  if (aNodes.size !== bNodes.size) return false
  for (const [id, sig] of aNodes) {
    if (bNodes.get(id) !== sig) return false
  }

  const edgeKey = (e: CanonicalEdge) =>
    [e.source, e.sourcePort, e.target, e.targetPort].join('|')
  const aEdges = a.edges.map(edgeKey).sort()
  const bEdges = b.edges.map(edgeKey).sort()
  return aEdges.every((key, i) => key === bEdges[i])
}

/** 构建结果携带的轮函数上下文 */
export function buildResultContext(
  activeEntry: RoundFunctionEntry | null,
  currentGraph: CanonicalRoundFunction,
  fallbackName: string,
): RoundFunctionResultContext {
  if (activeEntry) {
    const canvasReady = currentGraph.nodes.length > 0
    return {
      entryId: activeEntry.id,
      name: activeEntry.name,
      branchNum: activeEntry.branchNum,
      bitwidth: activeEntry.bitwidth,
      tags: [...activeEntry.tags],
      source: activeEntry.source,
      modified: canvasReady ? !compareRoundFunctionStructures(currentGraph, activeEntry.graph) : false,
    }
  }
  const branchNum = inferBranchNum(currentGraph.nodes)
  const bitwidth = inferBitwidth(currentGraph.nodes, 0)
  return {
    name: fallbackName || '未命名',
    branchNum,
    bitwidth,
    tags: [],
    source: 'none',
    modified: false,
  }
}

/** 保存弹窗预填表单（供 PropertyPanel 与详情弹窗复用） */
export function prepareSaveForm(canonical: CanonicalRoundFunction, defaultName: string) {
  const branchNum = inferBranchNum(canonical.nodes)
  const bitwidth = inferBitwidth(canonical.nodes, 8)
  return {
    name: defaultName,
    branchNum,
    bitwidth,
    tags: defaultTagsFor(branchNum, bitwidth, canonical.nodes),
  }
}
