/** 规范轮函数图类型 */

export interface CanonicalNode {
  id: string
  name: string
  type: string
  x: number
  y: number
  props: Record<string, any>
}

export interface CanonicalEdge {
  source: string
  sourcePort: string
  target: string
  targetPort: string
}

export interface CanonicalRoundFunction {
  version: 1
  nodes: CanonicalNode[]
  edges: CanonicalEdge[]
}

export interface RoundFunctionEntry {
  id: string
  name: string
  branchNum: number
  bitwidth: number
  tags: string[]
  isPreset: boolean
  source: 'preset' | 'custom' | 'migrated'
  graph: CanonicalRoundFunction
  createdAt?: string
  updatedAt?: string
}

/** 结果里携带的轮函数上下文 */
export interface RoundFunctionResultContext {
  entryId?: string
  name: string
  branchNum: number
  bitwidth: number
  tags: string[]
  source: 'preset' | 'custom' | 'migrated' | 'none'
  modified: boolean
}
