// frontend/src/stores/useResultsStore.ts
import { defineStore } from 'pinia'
import { ref } from 'vue'

export interface AnalysisResult {
  task_id: string
  status: 'success' | 'error'
  domain: 'differential' | 'linear'
  task_type: 'diff_auto_search' | 'linear_auto_search'
  execution_time: number

  data: {
    solve_status: 'sat' | 'unsat' | 'timeout'
    solutions: Array<Record<string, string>>
    cvc_code: string
    engine: 'stp' | 'milp'
    file_path: string
    weight_count: number
    algorithm?: string
    rounds?: number
    branches?: number
    // Linear analysis specific fields
    input_masks?: Array<string>
    output_masks?: Array<string>
    total_bias?: string
    round_masks?: Array<Record<string, string>>
  }
}

export interface ResultsHistory {
  id: string
  timestamp: Date
  algorithm: string
  rounds: number
  status: 'sat' | 'unsat' | 'timeout'
  paths_count: number
  execution_time: number
  data: AnalysisResult
}

const STORAGE_KEY = 'crypto_analysis_results'
const MAX_HISTORY = 100

export const useResultsStore = defineStore('results', () => {
  // State
  const currentResult = ref<AnalysisResult | null>(null)
  const historyResults = ref<ResultsHistory[]>([])
  const selectedResults = ref<ResultsHistory[]>([])

  // Load from localStorage
  const loadFromStorage = () => {
    try {
      const data = localStorage.getItem(STORAGE_KEY)
      if (data) {
        historyResults.value = JSON.parse(data)
      }
    } catch (error) {
      console.error('Failed to load results from storage:', error)
    }
  }

  // Save to localStorage
  const saveToStorage = () => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(historyResults.value))
    } catch (error) {
      console.error('Failed to save results to storage:', error)
    }
  }

  // Generate unique ID
  const generateId = () => {
    return `result_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
  }

  // Actions
  const setCurrentResult = (result: AnalysisResult) => {
    currentResult.value = result

    // Add to history
    const historyItem: ResultsHistory = {
      id: generateId(),
      timestamp: new Date(),
      algorithm: result.data?.algorithm || 'Unknown',
      rounds: result.data?.rounds || 0,
      status: result.data?.solve_status || 'unknown',
      paths_count: result.data?.solutions?.length || 0,
      execution_time: result.execution_time,
      data: result
    }

    historyResults.value.unshift(historyItem)

    // Limit history size
    if (historyResults.value.length > MAX_HISTORY) {
      historyResults.value = historyResults.value.slice(0, MAX_HISTORY)
    }

    saveToStorage()
  }

  const deleteResult = (id: string) => {
    historyResults.value = historyResults.value.filter(r => r.id !== id)
    selectedResults.value = selectedResults.value.filter(r => r.id !== id)
    saveToStorage()
  }

  const clearHistory = () => {
    historyResults.value = []
    selectedResults.value = []
    saveToStorage()
  }

  const toggleSelection = (result: ResultsHistory) => {
    const index = selectedResults.value.findIndex(r => r.id === result.id)
    if (index > -1) {
      selectedResults.value.splice(index, 1)
    } else {
      selectedResults.value.push(result)
    }
  }

  // Initialize
  loadFromStorage()

  return {
    // State
    currentResult,
    historyResults,
    selectedResults,

    // Actions
    setCurrentResult,
    deleteResult,
    clearHistory,
    toggleSelection
  }
})