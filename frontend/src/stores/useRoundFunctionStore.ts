import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { useRoundFuncApi } from '@/api/roundfunc'
import type { CreateRoundFunctionPayload } from '@/api/roundfunc'
import type { RoundFunctionEntry } from '@/types/roundfunc'

export const useRoundFunctionStore = defineStore('roundFunction', () => {
  const api = useRoundFuncApi()
  const entries = ref<RoundFunctionEntry[]>([])
  const loading = ref(false)
  const searchQuery = ref('')
  const activeTag = ref('')
  // 当前画布对应的库条目（null = 未入库/从零搭建）
  const activeEntry = ref<RoundFunctionEntry | null>(null)

  const allTags = computed<string[]>(() => {
    const set = new Set<string>()
    entries.value.forEach((e) => e.tags.forEach((t) => set.add(t)))
    return Array.from(set).sort()
  })

  const filteredEntries = computed(() => {
    const q = searchQuery.value.trim().toLowerCase()
    return entries.value.filter((e) => {
      if (activeTag.value && !e.tags.includes(activeTag.value)) return false
      if (q) {
        const haystack = [e.name, ...e.tags].join(' ').toLowerCase()
        if (!haystack.includes(q)) return false
      }
      return true
    })
  })

  async function fetchAll() {
    loading.value = true
    try {
      entries.value = await api.fetchAll()
    } finally {
      loading.value = false
    }
  }

  async function saveNew(payload: CreateRoundFunctionPayload): Promise<RoundFunctionEntry> {
    const created = await api.create(payload)
    entries.value.push(created)
    return created
  }

  async function updateEntry(
    id: string,
    patch: Partial<Pick<RoundFunctionEntry, 'name' | 'branchNum' | 'bitwidth' | 'tags' | 'graph'>>
  ): Promise<void> {
    const updated = await api.update(id, patch)
    const idx = entries.value.findIndex((e) => e.id === id)
    if (idx !== -1) entries.value[idx] = updated
  }

  async function removeEntry(id: string): Promise<void> {
    await api.remove(id)
    entries.value = entries.value.filter((e) => e.id !== id)
  }

  async function migrate(legacy: CreateRoundFunctionPayload[]): Promise<string[]> {
    return api.migrate(legacy)
  }

  function setActiveEntry(entry: RoundFunctionEntry | null) {
    activeEntry.value = entry
  }

  return {
    entries, loading, searchQuery, activeTag, activeEntry,
    allTags, filteredEntries,
    fetchAll, saveNew, updateEntry, removeEntry, migrate, setActiveEntry,
  }
})
