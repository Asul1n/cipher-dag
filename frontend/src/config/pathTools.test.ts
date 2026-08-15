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
