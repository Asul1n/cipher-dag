/** 输入输出节点顺序映射（来自后端固定路径响应 io_map） */
export interface IoMap {
  inputs: string[]
  outputs: string[]
}

/** 图中的节点最小信息 */
export interface GraphNodeRef {
  id: string
  type: string
}

/** 单个节点的标记信息 */
export interface NodeMark {
  active: boolean
  value: string | null
}

const INPUT_TYPES = new Set(['key-var', 'constant'])

/** 解析节点在指定轮次的差分变量名；无法解析返回 null */
export function resolveNodeVar(
  node: GraphNodeRef,
  ioMap: IoMap,
  round: number,
): string | null {
  if (INPUT_TYPES.has(node.type)) return null

  const inputIdx = ioMap.inputs.indexOf(node.id)
  if (inputIdx >= 0) {
    return `input${inputIdx + 1}_r${round}`
  }
  const outputIdx = ioMap.outputs.indexOf(node.id)
  if (outputIdx >= 0) {
    return `output${outputIdx + 1}_r${round}`
  }

  // 未被后端分类为输入/输出的 plain-var 无法解析（避免标记不存在的变量）
  if (node.type === 'plain-var') return null

  // 中间节点：v_{type}_{id去连字符}_r{round}
  const sanitized = node.id.replace(/-/g, '_')
  return `v_${node.type}_${sanitized}_r${round}`
}

/** 在轨迹解中查节点当前轮差分值；查不到返回 null */
export function getNodeDiff(
  trail: Record<string, string>,
  node: GraphNodeRef,
  ioMap: IoMap,
  round: number,
): string | null {
  const varName = resolveNodeVar(node, ioMap, round)
  if (!varName) return null
  return trail[varName] ?? null
}

/** 差分值是否活跃（非零） */
export function isActive(diff: string | null): boolean {
  if (!diff) return false
  const s = diff.toLowerCase()
  if (s.startsWith('0hex')) return /[1-9a-f]/.test(s.slice(4))
  if (s.startsWith('0bin')) return s.slice(4).includes('1')
  if (s.startsWith('0x')) return /[1-9a-f]/.test(s.slice(2))
  return s !== '0' && s !== ''
}

/**
 * 计算每个节点的标记信息。
 * - 单条模式：只按选中轨迹判定
 * - 并集模式：任一轨迹非零即活跃，value 取选中轨迹的值
 */
export function computeActiveByNode(
  trails: Record<string, string>[],
  ioMap: IoMap,
  nodes: GraphNodeRef[],
  round: number,
  trailIndex: number,
  showUnion: boolean,
): Record<string, NodeMark> {
  const selected = trails[trailIndex] ?? {}
  const result: Record<string, NodeMark> = {}

  for (const node of nodes) {
    const selVal = getNodeDiff(selected, node, ioMap, round)
    if (showUnion) {
      const anyActive = trails.some(t => isActive(getNodeDiff(t, node, ioMap, round)))
      result[node.id] = { active: anyActive, value: selVal }
    } else {
      result[node.id] = { active: isActive(selVal), value: selVal }
    }
  }
  return result
}
