import { describe, it, expect } from 'vitest'
import { expandRoundSchedule } from './roundScheduleExport'
import type { ScheduleSlot } from '@/stores/useRoundScheduleStore'

const slot: ScheduleSlot = { name: 'A', source: 'library', graph: { version: 1, nodes: [], edges: [] } }

describe('expandRoundSchedule', () => {
  it('returns null for empty slots', () => {
    expect(expandRoundSchedule([], false, null, () => null)).toBeNull()
  })

  it('expands cycle + last round', () => {
    const r = expandRoundSchedule([slot], true, { ...slot, name: '末轮' }, (s) =>
      s.name === '末轮' ? 'graphZ' as any : 'graphA' as any,
    )!
    expect(r.roundFunctions).toEqual(['graphA'])
    expect(r.roundCycle).toEqual([0])
    expect(r.isLastRoundDifferent).toBe(true)
    expect(r.lastRoundFunction).toBe('graphZ')
  })

  it('returns null when a slot conversion fails', () => {
    const bad: ScheduleSlot = { name: '坏', source: 'canvas' }
    expect(expandRoundSchedule([bad], false, null, () => null)).toBeNull()
  })
})
