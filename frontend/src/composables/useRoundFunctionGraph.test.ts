import { describe, it, expect, beforeAll } from 'vitest'
import { Graph, Node } from '@antv/x6'
import { buildRenderCells, renderCellsIntoGraph } from './useRoundFunctionGraph'
import type { CanonicalRoundFunction } from '@/types/roundfunc'

// happy-dom 没有 SVG getBBox，EdgeView 渲染时会用到；打一个最小 shim
beforeAll(() => {
  if (typeof (SVGElement as any).prototype.getBBox === 'undefined') {
    ;(SVGElement as any).prototype.getBBox = () =>
      ({ x: 0, y: 0, width: 10, height: 10, top: 0, left: 0, bottom: 10, right: 10 })
  }
})

// 注册一个普通 X6 shape（非 Vue），在 happy-dom 里走真实的 fromJSON 渲染路径
Node.define({
  shape: 'cipher-diag-node',
  width: 60,
  height: 30,
  markup: [{ tagName: 'rect', selector: 'body' }],
  ports: {
    items: [
      { id: 'in', group: 'in' },
      { id: 'out', group: 'out' },
    ],
  },
})

const diagGraph: CanonicalRoundFunction = {
  version: 1,
  nodes: [
    { id: 'a', name: 'A', type: 'diag-node', x: 0, y: 0, props: { bitwidth: 8 } },
    { id: 'b', name: 'B', type: 'diag-node', x: 200, y: 0, props: { bitwidth: 8 } },
  ],
  edges: [
    { source: 'a', sourcePort: 'out', target: 'b', targetPort: 'in' },
  ],
}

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

describe('render path (renderCellsIntoGraph)', () => {
  it('creates visible cell views through the real renderer call', () => {
    const container = document.createElement('div')
    document.body.appendChild(container)
    const graph = new Graph({ container })

    try {
      // 与 renderRoundFunctionToGraph 内部完全相同的调用
      renderCellsIntoGraph(graph, diagGraph)

      const cells = graph.getCells()
      expect(cells.length).toBe(3)
      // 每个 cell 都应有视图 —— 若 renderCellsIntoGraph 的 fromJSON 带了 silent:true，
      // 这里会为 null（画布空白）；若边缺 shape:'edge'，fromJSON 会直接 throw。
      cells.forEach((cell) => {
        expect(graph.findViewByCell(cell)).toBeTruthy()
      })
    } finally {
      graph.dispose()
      container.remove()
    }
  })
})
