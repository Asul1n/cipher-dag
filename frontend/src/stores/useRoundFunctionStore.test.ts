import { describe, it, expect, vi, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useRoundFunctionStore } from './useRoundFunctionStore'
import type { RoundFunctionEntry } from '@/types/roundfunc'

vi.mock('@/api/roundfunc', () => {
  let seq = 0
  return {
    useRoundFuncApi: () => ({
      fetchAll: vi.fn(async () => {
        seq += 1
        return [{ id: `e-${seq}`, name: 'AES', branchNum: 4, bitwidth: 8, tags: ['SPN'], isPreset: true, source: 'preset', graph: { version: 1, nodes: [], edges: [] } }]
      }),
      create: vi.fn(async (p) => ({ id: 'new-1', ...p, isPreset: false })),
      update: vi.fn(async (id, patch) => ({ id, name: 'AES', branchNum: 4, bitwidth: 8, tags: ['SPN'], isPreset: true, source: 'preset', graph: { version: 1, nodes: [], edges: [] }, ...patch })),
      remove: vi.fn(async () => {}),
      migrate: vi.fn(async (entries: unknown[]) => entries.map((_, i) => `m-${i}`)),
    }),
  }
})

describe('useRoundFunctionStore', () => {
  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
  })

  it('fetchAll loads entries', async () => {
    const store = useRoundFunctionStore()
    await store.fetchAll()
    expect(store.entries.length).toBe(1)
    expect(store.entries[0]!.name).toBe('AES')
  })

  it('saveNew adds to entries', async () => {
    const store = useRoundFunctionStore()
    await store.saveNew({
      name: '我的', branchNum: 2, bitwidth: 32, tags: ['ARX'], source: 'custom',
      graph: { version: 1, nodes: [], edges: [] },
    })
    expect(store.entries.some((e) => e.name === '我的')).toBe(true)
  })

  it('filteredEntries filters by search and tag', async () => {
    const store = useRoundFunctionStore()
    store.entries = [
      { id: '1', name: 'AES', branchNum: 4, bitwidth: 8, tags: ['SPN'], isPreset: true, source: 'preset', graph: { version: 1, nodes: [], edges: [] } },
      { id: '2', name: 'SPECK', branchNum: 2, bitwidth: 32, tags: ['ARX'], isPreset: true, source: 'preset', graph: { version: 1, nodes: [], edges: [] } },
    ] as RoundFunctionEntry[]
    store.searchQuery = 'ARX'
    expect(store.filteredEntries.length).toBe(1)
    expect(store.filteredEntries[0]!.name).toBe('SPECK')
  })

  it('removeEntry deletes from entries', async () => {
    const store = useRoundFunctionStore()
    store.entries = [
      { id: '1', name: 'AES', branchNum: 4, bitwidth: 8, tags: ['SPN'], isPreset: true, source: 'preset', graph: { version: 1, nodes: [], edges: [] } },
    ] as RoundFunctionEntry[]
    await store.removeEntry('1')
    expect(store.entries.length).toBe(0)
  })
})

describe('activeEntry', () => {
  it('starts null and can be set and cleared', () => {
    const store = useRoundFunctionStore()
    expect(store.activeEntry).toBeNull()

    const entry = {
      id: 'e1', name: 'SPECK', branchNum: 2, bitwidth: 32, tags: ['ARX'],
      isPreset: true, source: 'preset' as const,
      graph: { version: 1, nodes: [], edges: [] },
    }
    store.setActiveEntry(entry as any)
    expect(store.activeEntry?.id).toBe('e1')

    store.setActiveEntry(null)
    expect(store.activeEntry).toBeNull()
  })
})
