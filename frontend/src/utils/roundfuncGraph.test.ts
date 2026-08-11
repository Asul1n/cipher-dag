import { describe, it, expect } from 'vitest'
import {
  inferBranchNum,
  inferBitwidth,
  convertLegacySnapshotToEntry,
  collectLegacySnapshots,
  compareRoundFunctionStructures,
  buildResultContext,
} from './roundfuncGraph'
import type { CanonicalNode, CanonicalRoundFunction } from '@/types/roundfunc'
import type { RoundFunctionEntry } from '@/types/roundfunc'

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

describe('collectLegacySnapshots', () => {
  it('reads and converts legacy localStorage snapshots', () => {
    localStorage.setItem('analysis-snapshots', JSON.stringify({
      savedSnapshots: {
        m1: {
          id: 'm1', name: '旧映射', timestamp: 'x',
          nodes: [{ id: 'n1', type: 'xor', position: { x: 1, y: 2 }, data: { bitwidth: 8 } }],
          edges: [],
        },
      },
    }))
    const entries = collectLegacySnapshots()
    expect(entries.length).toBe(1)
    expect(entries[0]!.source).toBe('migrated')
    localStorage.clear()
  })
})

const g = (nodes: any[], edges: any[] = []): CanonicalRoundFunction => ({ version: 1, nodes, edges })
const n = (id: string, type = 'xor', extra: any = {}) => ({ id, name: id, type, x: 1, y: 2, props: { bitwidth: 8, ...extra } })
const e = (source: string, sourcePort = 'out', target: string, targetPort = 'in') => ({ source, sourcePort, target, targetPort })

describe('compareRoundFunctionStructures', () => {
  it('returns true for identical structures', () => {
    const a = g([n('a'), n('b')], [e('a', 'out', 'b', 'in')])
    const b = g([n('b'), n('a')], [e('a', 'out', 'b', 'in')])  // 节点顺序无关
    expect(compareRoundFunctionStructures(a, b)).toBe(true)
  })

  it('returns true when only positions differ', () => {
    const a = g([n('a')])
    const b = g([{ ...n('a'), x: 999, y: 999 }])
    expect(compareRoundFunctionStructures(a, b)).toBe(true)
  })

  it('returns false when a parameter changes', () => {
    const a = g([n('a')])
    const b = g([n('a', 'xor', { bitwidth: 16 })])
    expect(compareRoundFunctionStructures(a, b)).toBe(false)
  })

  it('returns false when a node is added/removed', () => {
    const a = g([n('a')])
    const b = g([n('a'), n('c')])
    expect(compareRoundFunctionStructures(a, b)).toBe(false)
  })

  it('returns false when edges differ', () => {
    const a = g([n('a'), n('b')], [e('a', 'out', 'b', 'in')])
    const b = g([n('a'), n('b')], [e('a', 'out', 'b', 'in'), e('b', 'out', 'a', 'in')])
    expect(compareRoundFunctionStructures(a, b)).toBe(false)
  })
})

describe('buildResultContext', () => {
  const entry: RoundFunctionEntry = {
    id: 'e1', name: 'SPECK', branchNum: 2, bitwidth: 32, tags: ['ARX', 'SPECK'],
    isPreset: true, source: 'preset',
    graph: g([n('x'), n('y')]),
  }

  it('builds associated context with modified=false when canvas matches entry', () => {
    const ctx = buildResultContext(entry, entry.graph, 'X')
    expect(ctx.entryId).toBe('e1')
    expect(ctx.name).toBe('SPECK')
    expect(ctx.branchNum).toBe(2)
    expect(ctx.source).toBe('preset')
    expect(ctx.modified).toBe(false)
  })

  it('marks modified when canvas diverges from entry', () => {
    const ctx = buildResultContext(entry, g([n('x'), n('y'), n('z')]), 'X')
    expect(ctx.modified).toBe(true)
  })

  it('does not mark modified when canvas is empty/unavailable (conservative)', () => {
    const ctx = buildResultContext(entry, g([]), 'X')
    expect(ctx.modified).toBe(false)
  })

  it('builds unregistered context (source none) from canvas inference', () => {
    const ctx = buildResultContext(null, g([n('p', 'plain-var', { mode: 'input', bitwidth: 8 }), n('p2', 'plain-var', { mode: 'input', bitwidth: 8 })]), 'LEA')
    expect(ctx.source).toBe('none')
    expect(ctx.entryId).toBeUndefined()
    expect(ctx.branchNum).toBe(2)
    expect(ctx.bitwidth).toBe(8)
    expect(ctx.name).toBe('LEA')
    expect(ctx.modified).toBe(false)
  })
})
