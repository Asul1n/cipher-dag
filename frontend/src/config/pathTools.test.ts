import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { applyMarkingToGraph, renderValueOverlay, injectValueBadgeStyle } from './pathTools'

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

function mockGraph(nodes: any[]) {
  return {
    getNodes: () => nodes,
    localToClient: (x: number, y: number) => ({ x, y }),
  } as any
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
  const trails = [{ input1_r1: '0hex00000001' }]

  it('活跃节点加 boundary、非活跃 removeTools', () => {
    const inA = mockNode('in_a', 'cipher-plain-var')
    const outA = mockNode('out_a', 'cipher-plain-var', 200, 0)
    const graph = mockGraph([inA, outA])

    applyMarkingToGraph(graph, overlay, {
      trails, ioMap, round: 1, trailIndex: 0, showUnion: false,
    })

    expect(inA.removeTools).toHaveBeenCalled()
    expect(inA.addTools).toHaveBeenCalled()          // 活跃 → boundary
    expect(outA.addTools).not.toHaveBeenCalled()     // 不活跃
  })

  it('活跃节点在覆盖层渲染值徽标', () => {
    const inA = mockNode('in_a', 'cipher-plain-var')
    const graph = mockGraph([inA])

    applyMarkingToGraph(graph, overlay, {
      trails, ioMap, round: 1, trailIndex: 0, showUnion: false,
    })

    const badges = overlay.querySelectorAll('.path-value-badge')
    expect(badges.length).toBe(1)
    expect(badges[0].textContent).toBe('0hex00000001')
  })

  it('关闭状态（空 trails）清空覆盖层与工具', () => {
    const inA = mockNode('in_a', 'cipher-plain-var')
    const graph = mockGraph([inA])

    applyMarkingToGraph(graph, overlay, { trails: [], ioMap: { inputs: [], outputs: [] }, round: 1, trailIndex: 0, showUnion: false })

    expect(overlay.querySelectorAll('.path-value-badge').length).toBe(0)
    expect(inA.removeTools).toHaveBeenCalled()
    expect(inA.addTools).not.toHaveBeenCalled()
  })
})

describe('renderValueOverlay', () => {
  it('只渲染 active 且有值的节点', () => {
    const overlay = document.createElement('div')
    const nodes = [
      { id: 'a', position: () => ({ x: 0, y: 0 }), size: () => ({ width: 60, height: 30 }) },
      { id: 'b', position: () => ({ x: 100, y: 0 }), size: () => ({ width: 60, height: 30 }) },
    ] as any
    const graph = { localToClient: (x: number, y: number) => ({ x, y }) } as any

    renderValueOverlay(graph, overlay, nodes, {
      a: { active: true, value: '0x1' },
      b: { active: true, value: null },
    })

    const badges = overlay.querySelectorAll('.path-value-badge')
    expect(badges.length).toBe(1)
    expect(badges[0].textContent).toBe('0x1')
  })
})

describe('injectValueBadgeStyle', () => {
  it('注入徽标样式且不重复', () => {
    injectValueBadgeStyle()
    injectValueBadgeStyle()
    expect(document.getElementById('path-value-badge-style')).toBeTruthy()
  })
})
