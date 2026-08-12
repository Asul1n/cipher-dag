// frontend/src/stores/useNodeStore.test.ts

import { describe, it, expect, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useNodeStore } from './useNodeStore'
import type { WorkflowNode } from '@/types/node-props'

function makeNode(id: string, name: string): WorkflowNode {
  return {
    id,
    type: 'sbox',
    shape: 'cipher-sbox',
    x: 0,
    y: 0,
    data: { name, bitwidth: 8 }
  }
}

describe('useNodeStore 名称唯一性', () => {
  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
  })

  it('isNameTaken 对已存在名称返回 true', () => {
    const store = useNodeStore()
    store.addNode(makeNode('a', 'sbox_1'))
    expect(store.isNameTaken('sbox_1')).toBe(true)
    expect(store.isNameTaken('sbox_2')).toBe(false)
  })

  it('isNameTaken 排除指定节点 id', () => {
    const store = useNodeStore()
    store.addNode(makeNode('a', 'sbox_1'))
    expect(store.isNameTaken('sbox_1', 'a')).toBe(false)
  })

  it('ensureUniqueName 名称唯一时原样返回', () => {
    const store = useNodeStore()
    store.addNode(makeNode('a', 'sbox_1'))
    expect(store.ensureUniqueName('xor_1')).toBe('xor_1')
  })

  it('ensureUniqueName 递增末尾数字：sbox_1 -> sbox_2', () => {
    const store = useNodeStore()
    store.addNode(makeNode('a', 'sbox_1'))
    expect(store.ensureUniqueName('sbox_1')).toBe('sbox_2')
  })

  it('ensureUniqueName 处理 X1 风格名称：X1 -> X2', () => {
    const store = useNodeStore()
    store.addNode(makeNode('a', 'X1'))
    expect(store.ensureUniqueName('X1')).toBe('X2')
  })

  it('ensureUniqueName 无数字名称追加 _2：foo -> foo_2', () => {
    const store = useNodeStore()
    store.addNode(makeNode('a', 'foo'))
    expect(store.ensureUniqueName('foo')).toBe('foo_2')
  })

  it('ensureUniqueName 跳过已占用的后缀', () => {
    const store = useNodeStore()
    store.addNode(makeNode('a', 'sbox_1'))
    store.addNode(makeNode('b', 'sbox_2'))
    expect(store.ensureUniqueName('sbox_1')).toBe('sbox_3')
  })

  it('ensureUniqueName 排除当前节点自身', () => {
    const store = useNodeStore()
    store.addNode(makeNode('a', 'sbox_1'))
    // 改名时排除自己，允许保留原名
    expect(store.ensureUniqueName('sbox_1', 'a')).toBe('sbox_1')
  })
})
