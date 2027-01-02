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

function mockEdge(srcId: string, tgtId: string) {
  return {
    getSourceNode: () => mockNode(srcId, 'cipher-xor', 10, 10),
    getTargetNode: () => mockNode(tgtId, 'cipher-xor', 20, 20),
  } as any
}

function mockGraph(nodes: any[], edges: any[] = []) {
  const graph = {
    getNodes: () => nodes,
    getEdges: () => edges,
    findViewByCell: () => ({ getPointAtRatio: () => ({ x: 50, y: 50 }) }),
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

    const badges = overlay.querySelectorAll<HTMLElement>('.path-value-badge')
    expect(badges.length).toBe(1)
    expect(badges[0]!.textContent).toBe('0hex00000001')
    expect(badges[0]!.dataset.anchor).toBe('above')
  })

  it('中间节点间的传播边在边中点渲染值徽标', () => {
    const inA = mockNode('in_a', 'cipher-plain-var')
    const xor1 = mockNode('xor_1', 'cipher-xor', 100, 0)
    const xor2 = mockNode('xor_2', 'cipher-xor', 200, 0)
    const outA = mockNode('out_a', 'cipher-plain-var', 300, 0)
    // xor_1 → xor_2 是内部边（源和目标都不是 I/O），应有徽标
    const edge = mockEdge('xor_1', 'xor_2')
    const graph = mockGraph([inA, xor1, xor2, outA], [edge])

    // 轨迹给 xor_1 输出一个活跃值
    const trails2 = [{ input1_r1: '0hex00000001', v_xor_xor_1_r1: '0hex00000002' }]
    applyMarkingToGraph(graph, overlay, { trails: trails2, ioMap, round: 1, trailIndex: 0, showUnion: false })

    const badges = overlay.querySelectorAll<HTMLElement>('.path-value-badge')
    // in_a 输入徽标 + xor_1→xor_2 边徽标（无其他边）
    expect(badges.length).toBe(2)
    const edgeBadge = Array.from(badges).find(b => b.dataset.anchor === 'center')
    expect(edgeBadge?.textContent).toBe('0hex00000002')
  })

  it('与输入/输出节点直接相连的边界边不渲染徽标', () => {
    const inA = mockNode('in_a', 'cipher-plain-var')
    const xor1 = mockNode('xor_1', 'cipher-xor', 100, 0)
    const outA = mockNode('out_a', 'cipher-plain-var', 300, 0)
    // in_a → xor_1（源是输入）与 xor_1 → out_a（目标是输出）都应为边界边
    const e1 = mockEdge('in_a', 'xor_1')
    const e2 = mockEdge('xor_1', 'out_a')
    const graph = mockGraph([inA, xor1, outA], [e1, e2])

    applyMarkingToGraph(graph, overlay, { trails, ioMap, round: 1, trailIndex: 0, showUnion: false })

    const edgeBadges = Array.from(overlay.querySelectorAll<HTMLElement>('.path-value-badge')).filter(b => b.dataset.anchor === 'center')
    expect(edgeBadges.length).toBe(0)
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
