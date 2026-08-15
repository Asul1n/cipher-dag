import { describe, it, expect, beforeEach } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { usePathVizStore } from './usePathVizStore'

const sampleResult = {
  solutions: [{ a: '1' }, { a: '2' }],
  io_map: { inputs: ['x'], outputs: ['y'] },
  round_num: 3,
}

describe('usePathVizStore', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('open 装载结果并重置轮次/轨迹', () => {
    const store = usePathVizStore()
    store.open(sampleResult as any)
    expect(store.visible).toBe(true)
    expect(store.trailIndex).toBe(0)
    expect(store.round).toBe(1)
    expect(store.result).toEqual(sampleResult)
  })

  it('close 清除并隐藏', () => {
    const store = usePathVizStore()
    store.open(sampleResult as any)
    store.close()
    expect(store.visible).toBe(false)
    expect(store.result).toBeNull()
  })

  it('轨迹切换越界安全', () => {
    const store = usePathVizStore()
    store.open(sampleResult as any)
    store.nextTrail()
    expect(store.trailIndex).toBe(1)
    store.nextTrail()
    expect(store.trailIndex).toBe(1)
    store.prevTrail()
    expect(store.trailIndex).toBe(0)
  })

  it('轮次步进在 1..round_num 间 clamp', () => {
    const store = usePathVizStore()
    store.open(sampleResult as any)
    store.stepBackward()
    expect(store.round).toBe(1)
    store.stepForward()
    store.stepForward()
    expect(store.round).toBe(3)
    store.stepForward()
    expect(store.round).toBe(3)
  })

  it('toggleUnion 切换并集', () => {
    const store = usePathVizStore()
    expect(store.showUnion).toBe(false)
    store.toggleUnion()
    expect(store.showUnion).toBe(true)
  })
})
