import { describe, it, expect } from 'vitest'
import { buildRenderCells } from './useRoundFunctionGraph'
import type { CanonicalRoundFunction } from '@/types/roundfunc'

const speck: CanonicalRoundFunction = {
  version: 1,
  nodes: [
    { id: 'in_x', name: 'X', type: 'plain-var', x: 60, y: 40, props: { bitwidth: 32, mode: 'input' } },
    { id: 'add', name: 'ADD', type: 'modadd', x: 380, y: 120, props: { bitwidth: 32 } },
    { id: 'out_x', name: "X'", type: 'plain-var', x: 700, y: 120, props: { bitwidth: 32, mode: 'output' } },
  ],
  edges: [
    { source: 'in_x', sourcePort: 'out', target: 'add', targetPort: 'in-l' },
    { source: 'add', sourcePort: 'out', target: 'out_x', targetPort: 'in' },
  ],
}

describe('buildRenderCells', () => {
  it('adds a registered shape to every node', () => {
    const cells = buildRenderCells(speck)
    const nodeCells = cells.filter((c) => c.id)
    expect(nodeCells.map((c) => c.shape)).toEqual([
      'cipher-plain-var',
      'cipher-modadd',
      'cipher-plain-var',
    ])
  })

  it('adds shape: edge to every edge so X6 fromJSON does not throw', () => {
    const cells = buildRenderCells(speck)
    const edgeCells = cells.filter((c) => c.source && c.target)
    expect(edgeCells.length).toBe(2)
    edgeCells.forEach((e) => expect(e.shape).toBe('edge'))
  })

  it('builds output-mode plain-var ports with only an in port', () => {
    const cells = buildRenderCells(speck)
    const outVar = cells.find((c) => c.id === 'out_x')
    expect(outVar.ports.items).toEqual([{ id: 'in', group: 'in' }])
  })
})
