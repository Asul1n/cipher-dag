import { defineStore } from 'pinia'
import type { IoMap } from '@/utils/pathMapping'

/** 固定路径差分结果数据（后端响应 data 字段子集） */
export interface FixedPathResult {
  solutions: Record<string, string>[]
  io_map: IoMap
  round_num: number
  total_probability?: number
  probability_power2?: string
  trail_count?: number
  is_impossible?: boolean
}

export const usePathVizStore = defineStore('pathViz', {
  state: () => ({
    result: null as FixedPathResult | null,
    trailIndex: 0,
    round: 1,
    showUnion: false,
    visible: false,
    playing: false,
  }),

  getters: {
    trailCount: (s) => s.result?.solutions.length ?? 0,
    roundNum: (s) => s.result?.round_num ?? 1,
  },

  actions: {
    open(result: FixedPathResult) {
      this.result = result
      this.trailIndex = 0
      this.round = 1
      this.showUnion = false
      this.playing = false
      this.visible = true
    },
    close() {
      this.visible = false
      this.result = null
      this.playing = false
    },
    setTrail(i: number) {
      const n = this.trailCount
      if (n === 0) return
      this.trailIndex = Math.max(0, Math.min(i, n - 1))
    },
    nextTrail() {
      this.setTrail(this.trailIndex + 1)
    },
    prevTrail() {
      this.setTrail(this.trailIndex - 1)
    },
    setRound(r: number) {
      const n = this.roundNum
      this.round = Math.max(1, Math.min(r, n))
    },
    stepForward() {
      if (this.round >= this.roundNum) return
      this.round += 1
    },
    stepBackward() {
      if (this.round <= 1) return
      this.round -= 1
    },
    toggleUnion() {
      this.showUnion = !this.showUnion
    },
    setPlaying(v: boolean) {
      this.playing = v
    },
  },
})
