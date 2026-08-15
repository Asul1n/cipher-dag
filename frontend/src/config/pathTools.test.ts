import { describe, it, expect, vi } from 'vitest'
import { NodeTool } from '@antv/x6/es/registry/tool/index.js'
import { DiffBadge } from './pathTools'

describe('DiffBadge tool', () => {
  it('已注册到 NodeTool 注册表', () => {
    expect(NodeTool.registry.exist('diff-badge')).toBe(true)
  })

  it('diff-badge 定义存在', () => {
    expect(DiffBadge).toBeDefined()
  })

  it('render() 不抛异常且渲染出 body/label 子节点', () => {
    // 回归：ToolItem.render() 把 markup selectors 存进 childNodes，而非 selectors
    const tool = new DiffBadge({ value: '0x00000001' })
    ;(tool as any).cellView = {
      cell: { id: 'n1', isNode: () => true, isEdge: () => false },
      getBBox: () => ({ x: 0, y: 0, width: 100, height: 40 }),
    }
    expect(() => (tool as any).render()).not.toThrow()
    expect((tool as any).childNodes.body).toBeTruthy()
    expect((tool as any).childNodes.label).toBeTruthy()
  })

  it('update() 把差分值写入 label 文本并设置容器 transform', () => {
    const tool = new DiffBadge({ value: '0x00000001' })
    ;(tool as any).cellView = {
      cell: { id: 'n1', isNode: () => true, isEdge: () => false },
      getBBox: () => ({ x: 100, y: 200, width: 60, height: 30 }),
    }
    ;(tool as any).render()
    const label = (tool as any).childNodes.label
    expect(label.textContent).toBe('0x00000001')
    // 文本居中于徽标：x = badgeW/2, y = badgeH/2
    expect(label.getAttribute('x')).not.toBeNull()
    expect(label.getAttribute('fill')).toBe('#ffffff')
    // 容器 transform 指向节点上方居中位置
    const transform = (tool as any).container.getAttribute('transform')
    expect(transform).toContain('translate(')
  })

  it('applyMarkingToGraph 对活跃节点 addTools、非活跃节点 removeTools', async () => {
    const { applyMarkingToGraph } = await import('./pathTools')
    const addTools = vi.fn()
    const removeTools = vi.fn()
    const node = (id: string, shape: string) => ({
      id, shape, addTools, removeTools,
    })
    const graph: any = {
      getNodes: () => [
        node('in_a', 'cipher-plain-var'),
        node('xor_1', 'cipher-xor'),
      ],
    }
    const ioMap = { inputs: ['in_a'], outputs: ['xor_1'] }
    applyMarkingToGraph(graph, {
      trails: [{ input1_r1: '0hex00000001' }],
      ioMap,
      round: 1,
      trailIndex: 0,
      showUnion: false,
    })
    // in_a 活跃 → addTools；xor_1 查不到（无 v_xor_... 变量）→ removeTools
    expect(addTools).toHaveBeenCalled()
    expect(removeTools).toHaveBeenCalled()
  })
})
