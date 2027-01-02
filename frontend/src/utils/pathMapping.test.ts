import { describe, it, expect } from 'vitest'
import {
  resolveNodeVar, getNodeDiff, isActive, computeActiveByNode, type IoMap,
} from './pathMapping'

const ioMap: IoMap = { inputs: ['in_a', 'in_b'], outputs: ['out_a'] }

describe('resolveNodeVar', () => {
  it('输入节点按 ioMap 位置解析', () => {
    expect(resolveNodeVar({ id: 'in_b', type: 'plain-var' }, ioMap, 1)).toBe('input2_r1')
  })
  it('输出节点解析', () => {
    expect(resolveNodeVar({ id: 'out_a', type: 'plain-var' }, ioMap, 3)).toBe('output1_r3')
  })
  it('中间节点按 id/type 解析（连字符转下划线）', () => {
    expect(resolveNodeVar({ id: 'abc-123', type: 'xor' }, ioMap, 2)).toBe('v_xor_abc_123_r2')
  })
  it('key-var / constant 返回 null', () => {
    expect(resolveNodeVar({ id: 'k1', type: 'key-var' }, ioMap, 1)).toBeNull()
    expect(resolveNodeVar({ id: 'c1', type: 'constant' }, ioMap, 1)).toBeNull()
  })
  it('不在 ioMap 的 plain-var 返回 null', () => {
    expect(resolveNodeVar({ id: 'other', type: 'plain-var' }, ioMap, 1)).toBeNull()
  })
})

describe('getNodeDiff / isActive', () => {
  const trail = { input1_r1: '0hex00000001', v_xor_abc_123_r2: '0hex00000000' }
  it('查值', () => {
    expect(getNodeDiff(trail, { id: 'in_a', type: 'plain-var' }, ioMap, 1)).toBe('0hex00000001')
  })
  it('查不到返回 null', () => {
    expect(getNodeDiff(trail, { id: 'in_b', type: 'plain-var' }, ioMap, 1)).toBeNull()
  })
  it('非零活跃', () => {
    expect(isActive('0hex00000001')).toBe(true)
    expect(isActive('0hex00000000')).toBe(false)
    expect(isActive(null)).toBe(false)
  })
})

describe('computeActiveByNode', () => {
  const trails = [
    { input1_r1: '0hex00000001', input2_r1: '0hex00000000', output1_r2: '0hex00000008' },
    { input1_r1: '0hex00000001', input2_r1: '0hex00000002', output1_r2: '0hex00000000' },
  ]
  const nodes = [
    { id: 'in_a', type: 'plain-var' },
    { id: 'in_b', type: 'plain-var' },
    { id: 'out_a', type: 'plain-var' },
  ]
  it('单条模式：只按选中轨迹判定', () => {
    const marks = computeActiveByNode(trails, ioMap, nodes, 1, 0, false)
    expect(marks['in_a']!.active).toBe(true)
    expect(marks['in_b']!.active).toBe(false)
  })
  it('并集模式：任一轨迹活跃即活跃', () => {
    const marks = computeActiveByNode(trails, ioMap, nodes, 1, 0, true)
    expect(marks['in_a']!.active).toBe(true)
    expect(marks['in_b']!.active).toBe(true)
  })
  it('并集模式下 value 取选中轨迹的值', () => {
    const marks = computeActiveByNode(trails, ioMap, nodes, 2, 0, true)
    expect(marks['out_a']!.active).toBe(true)
    expect(marks['out_a']!.value).toBe('0hex00000008')
  })
})
