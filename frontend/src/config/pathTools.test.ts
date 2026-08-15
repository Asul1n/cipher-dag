import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { applyMarkingToGraph, injectValueBadgeStyle } from './pathTools'

function mockNode(id: string, shape: string, x = 0, y = 0) {
  return {
    id,
    shape,
    position: () => ({ x, y }),
    size: () => ({ width: 60, height: 30 }),
    removeTools: vi.fn(),
    addTools: vi.fn(),
  } as any
}

function mockEdge(srcId: string) {
  return {
    getSourceNode: () => (srcId ? mockNode(srcId, 'cipher-xor', 10, 10) : null),
  } as any
}

function mockGraph(nodes: any[], edges: any[] = []) {
  const graph = {
    getNodes: () => nodes,
    getEdges: () => edges,
    findViewByCell: (edge: any) => {
      // 根据源节点 id 返回一个带中点坐标的 view
      const src = edge.getSourceNode()
      return { getPointAtRatio: () => ({ x: 50, y: 50 }) }
    },
    localToClient: (x: number, y: number) => ({ x, y }),
  }
  return graph as any
}

describe('applyMarkingToGraph', () => {
  let overlay: HTMLElement

  beforeEach(() => {
    overlay = document.createElement('div')
    document.body.appendChild(overlay)
  })
  afterEach(() => {
    overlay.remove()
  })

  const ioMap = { inputs: ['in_a'], outputs: ['out_a'] }
  const trails = [{ input1_r1: '0hex00000001', output1_r2: '0hex00000008' }]

  it('活跃节点加 boundary、非活跃 removeTools', () => {
    const inA = mockNode('in_a', 'cipher-plain-var')
    const outA = mockNode('out_a', 'cipher-plain-var', 200, 0)
    const graph = mockGraph([inA, outA])

    applyMarkingToGraph(graph, overlay, { trails, ioMap, round: 1, trailIndex: 0, showUnion: false })

    expect(inA.removeTools).toHaveBeenCalled()
    expect(inA.addTools).toHaveBeenCalled()
    expect(outA.addTools).not.toHaveBeenCalled()
  })

  it('输入/输出节点渲染值徽标', () => {
    const inA = mockNode('in_a', 'cipher-plain-var')
    const graph = mockGraph([inA])

    applyMarkingToGraph(graph, overlay, { trails, ioMap, round: 1, trailIndex: 0, showUnion: false })

    const badges = overlay.querySelectorAll('.path-value-badge')
    expect(badges.length).toBe(1)
    expect(badges[0].textContent).toBe('0hex00000001')
    expect(badges[0].dataset.anchor).toBe('above')
  })

  it('活跃传播边在边中点渲染值徽标', () => {
    const inA = mockNode('in_a', 'cipher-plain-var')
    const xor1 = mockNode('xor_1', 'cipher-xor', 100, 0)
    // 边从 in_a → xor_1，值 = 源节点 in_a 的输出
    const edge = mockEdge('in_a')
    const graph = mockGraph([inA, xor1], [edge])

    applyMarkingToGraph(graph, overlay, { trails, ioMap, round: 1, trailIndex: 0, showUnion: false })

    const badges = overlay.querySelectorAll('.path-value-badge')
    // in_a 徽标 + 边徽标
    expect(badges.length).toBe(2)
    const edgeBadge = Array.from(badges).find(b => b.dataset.anchor === 'center')
    expect(edgeBadge?.textContent).toBe('0hex00000001')
  })

  it('关闭状态（空 trails）清空覆盖层与工具', () => {
    const inA = mockNode('in_a', 'cipher-plain-var')
    const graph = mockGraph([inA])

    applyMarkingToGraph(graph, overlay, { trails: [], ioMap: { inputs: [], outputs: [] }, round: 1, trailIndex: 0, showUnion: false })

    expect(overlay.querySelectorAll('.path-value-badge').length).toBe(0)
    expect(inA.addTools).not.toHaveBeenCalled()
  })
})

describe('injectValueBadgeStyle', () => {
  it('注入徽标样式且不重复', () => {
    injectValueBadgeStyle()
    injectValueBadgeStyle()
    expect(document.getElementById('path-value-badge-style')).toBeTruthy()
  })
})
