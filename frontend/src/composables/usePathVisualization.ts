import { ref, watch, onUnmounted } from 'vue'
import type { Ref } from 'vue'
import type { Graph } from '@antv/x6'
import { usePathVizStore } from '@/stores/usePathVizStore'
import { applyMarkingToGraph } from '@/config/pathTools'

/**
 * 将 pathViz store 的状态应用到 X6 图，并驱动轮次自动播放。
 * 在 FlowCanvas 中调用一次；store 变化时自动 applyMarkingToGraph。
 */
export function usePathVisualization(graph: Ref<Graph | undefined>) {
  const store = usePathVizStore()
  let playTimer: ReturnType<typeof setInterval> | null = null

  const stopPlay = () => {
    if (playTimer) {
      clearInterval(playTimer)
      playTimer = null
    }
    if (store.playing) store.setPlaying(false)
  }

  const apply = () => {
    if (!store.visible || !store.result) {
      applyMarkingToGraph(graph.value, {
        trails: [], ioMap: { inputs: [], outputs: [] },
        round: 1, trailIndex: 0, showUnion: false,
      })
      return
    }
    applyMarkingToGraph(graph.value, {
      trails: store.result.solutions,
      ioMap: store.result.io_map,
      round: store.round,
      trailIndex: store.trailIndex,
      showUnion: store.showUnion,
    })
  }

  watch(
    () => [store.visible, store.trailIndex, store.round, store.showUnion, store.result],
    apply,
    // immediate：FlowCanvas 可能在 store.visible 已为 true 之后才挂载
    // （keep-alive 只在访问过 /editor 后才缓存），挂载即应用一次标记
    { immediate: true },
  )

  // 自动播放：步进到末尾自动停止
  watch(() => store.playing, (playing) => {
    if (playing) {
      stopPlay()
      playTimer = setInterval(() => {
        if (store.round >= store.roundNum) {
          stopPlay()
          return
        }
        store.stepForward()
      }, 700)
    } else {
      stopPlay()
    }
  })

  onUnmounted(stopPlay)

  return { store, apply, stopPlay }
}
