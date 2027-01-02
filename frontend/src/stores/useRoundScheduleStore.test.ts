import { describe, it, expect, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useRoundScheduleStore } from './useRoundScheduleStore'
import type { RoundFunctionEntry } from '@/types/roundfunc'

const entry: RoundFunctionEntry = {
  id: 'e1', name: '偶数轮', branchNum: 2, bitwidth: 8, tags: [],
  isPreset: false, source: 'custom' as const,
  graph: { version: 1 as const, nodes: [], edges: [] },
}

describe('useRoundScheduleStore', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('adds/removes slots', () => {
    const s = useRoundScheduleStore()
    s.addSlot()
    s.addSlot()
    expect(s.slots.length).toBe(2)
    s.removeSlot(0)
    expect(s.slots.length).toBe(1)
  })

  it('snapshots entry graph on selection (deep copy)', () => {
    const s = useRoundScheduleStore()
    s.setSlotEntry(0, entry)
    const slot0 = s.slots[0]!
    expect(slot0.name).toBe('偶数轮')
    expect(slot0.graph).not.toBe(entry.graph)
    expect(slot0.entryId).toBe('e1')
    entry.graph.nodes.push({ id: 'x', name: 'X', type: 'xor', x: 0, y: 0, props: {} })
    expect(slot0.graph!.nodes.length).toBe(0)
  })

  it('toggles last round', () => {
    const s = useRoundScheduleStore()
    s.setLastRoundEntry(entry)
    expect(s.lastRound?.name).toBe('偶数轮')
    s.clearLastRound()
    expect(s.lastRound).toBeNull()
    expect(s.useLastRound).toBe(false)
  })
})
