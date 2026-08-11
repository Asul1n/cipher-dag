import { describe, it, expect } from 'vitest'
import {
  inferBranchNum,
  inferBitwidth,
  convertLegacySnapshotToEntry,
} from './roundfuncGraph'
import type { CanonicalNode } from '@/types/roundfunc'

const inputNode = (mode: 'input' | 'output', bitwidth = 8): CanonicalNode => ({
  id: `n-${Math.random()}`,
  name: 'X',
  type: 'plain-var',
  x: 0, y: 0,
  props: { bitwidth, mode },
})

describe('inferBranchNum', () => {
  it('counts only input-mode plain-var nodes', () => {
    const nodes = [
      inputNode('input'), inputNode('input'), inputNode('output'), inputNode('input'),
    ]
    expect(inferBranchNum(nodes)).toBe(3)
  })
})

describe('inferBitwidth', () => {
  it('returns most common bitwidth', () => {
    const nodes = [
      inputNode('input', 8), inputNode('input', 8), inputNode('input', 16), inputNode('input', 4),
    ]
    expect(inferBitwidth(nodes, 8)).toBe(8)
  })
  it('falls back when no bitwidth present', () => {
    expect(inferBitwidth([], 32)).toBe(32)
  })
})

describe('convertLegacySnapshotToEntry', () => {
  it('converts legacy raw cells to canonical entry', () => {
    const snap = {
      id: 'snap_1',
      name: '旧映射',
      timestamp: '2026/8/1',
      nodes: [
        {
          id: 'n1',
          type: 'xor',
          position: { x: 10, y: 20 },
          data: { name: 'XOR', bitwidth: 8 },
          size: { width: 100, height: 60 },
        },
        {
          id: 'n2',
          type: 'plain-var',
          position: { x: 200, y: 20 },
          data: { name: 'Y', bitwidth: 8, mode: 'input' },
          size: { width: 60, height: 26 },
        },
      ],
      edges: [
        { id: 'e1', source: { cell: 'n1', port: 'out' }, target: 'n2', data: {}, zIndex: 1 },
      ],
    } as any

    const entry = convertLegacySnapshotToEntry(snap)
    expect(entry).not.toBeNull()
    expect(entry!.name).toBe('旧映射')
    expect(entry!.source).toBe('migrated')
    expect(entry!.graph.nodes[0]!.x).toBe(10)
    expect(entry!.graph.nodes[0]!.props.bitwidth).toBe(8)
    // 端口缺失的边回退到默认端口
    expect(entry!.graph.edges[0]!.sourcePort).toBe('out')
    expect(entry!.graph.edges[0]!.targetPort).toBe('in')
    expect(entry!.graph.edges[0]!.target).toBe('n2')
  })

  it('returns null when snapshot has no nodes', () => {
    const entry = convertLegacySnapshotToEntry({
      id: 's', name: '空', timestamp: 'x', nodes: [], edges: [],
    } as any)
    expect(entry).toBeNull()
  })
})
