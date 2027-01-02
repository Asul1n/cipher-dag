import { describe, it, expect } from 'vitest'
import { libraryGraphToAnalysisGraph } from './libraryGraphConverter'

describe('libraryGraphToAnalysisGraph', () => {
  const canonical = {
    version: 1 as const,
    nodes: [
      { id: 'in0', name: 'X0', type: 'plain-var', x: 0, y: 0,
        props: { mode: 'input', bitwidth: 8 } },
      { id: 'xor0', name: 'XOR', type: 'xor', x: 100, y: 0, props: { bitwidth: 8 } },
      { id: 'out0', name: 'Y0', type: 'plain-var', x: 200, y: 0,
        props: { mode: 'output', bitwidth: 8 } },
    ],
    edges: [
      { source: 'in0', sourcePort: 'out', target: 'xor0', targetPort: 'in-l' },
      { source: 'xor0', sourcePort: 'out', target: 'out0', targetPort: 'in' },
    ],
  }

  it('derives ports from type/props and names edges by node name', () => {
    const g = libraryGraphToAnalysisGraph(canonical)
    expect(g.nodes.find(n => n.id === 'in0')?.ports).toEqual({ inputs: [], outputs: ['out'] })
    expect(g.nodes.find(n => n.id === 'xor0')?.ports).toEqual({ inputs: ['in-l', 'in-r'], outputs: ['out'] })
    expect(g.nodes.find(n => n.id === 'out0')?.ports).toEqual({ inputs: ['in'], outputs: [] })
    expect(g.edges[0]).toEqual({ source: 'X0', source_port: 'out', target: 'XOR', target_port: 'in-l' })
    expect(g.edges[1]).toEqual({ source: 'XOR', source_port: 'out', target: 'Y0', target_port: 'in' })
  })

  it('drops edges referencing unknown nodes', () => {
    const g = libraryGraphToAnalysisGraph({
      version: 1,
      nodes: [canonical.nodes[0]!],
      edges: [{ source: 'ghost', sourcePort: 'out', target: 'in0', targetPort: 'in' }],
    })
    expect(g.edges).toEqual([])
  })
})
