import { ref } from 'vue'
import { defineStore } from 'pinia'
import type { CanonicalRoundFunction, RoundFunctionEntry } from '@/types/roundfunc'

export interface ScheduleSlot {
  name: string
  source: 'canvas' | 'library'
  entryId?: string
  graph?: CanonicalRoundFunction
}

function snapshotGraph(graph: CanonicalRoundFunction): CanonicalRoundFunction {
  return JSON.parse(JSON.stringify(graph))
}

export const useRoundScheduleStore = defineStore('roundSchedule', () => {
  const enabled = ref(false)
  const slots = ref<ScheduleSlot[]>([])
  const useLastRound = ref(false)
  const lastRound = ref<ScheduleSlot | null>(null)

  function addSlot(): void {
    slots.value.push({ name: '当前画布', source: 'canvas' })
  }
  function removeSlot(index: number): void {
    slots.value.splice(index, 1)
  }
  function setSlotEntry(index: number, entry: RoundFunctionEntry): void {
    slots.value[index] = {
      name: entry.name,
      source: 'library',
      entryId: entry.id,
      graph: snapshotGraph(entry.graph),
    }
  }
  function setSlotCanvas(index: number): void {
    slots.value[index] = { name: '当前画布', source: 'canvas' }
  }
  function setLastRoundEntry(entry: RoundFunctionEntry): void {
    useLastRound.value = true
    lastRound.value = {
      name: entry.name,
      source: 'library',
      entryId: entry.id,
      graph: snapshotGraph(entry.graph),
    }
  }
  function clearLastRound(): void {
    useLastRound.value = false
    lastRound.value = null
  }
  function reset(): void {
    enabled.value = false
    slots.value = []
    useLastRound.value = false
    lastRound.value = null
  }

  return {
    enabled, slots, useLastRound, lastRound,
    addSlot, removeSlot, setSlotEntry, setSlotCanvas,
    setLastRoundEntry, clearLastRound, reset,
  }
})
