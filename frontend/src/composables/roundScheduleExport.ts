import type { AnalysisGraph } from '@/utils/libraryGraphConverter'
import type { ScheduleSlot } from '@/stores/useRoundScheduleStore'

export interface RoundSchedulePayload {
  roundFunctions: AnalysisGraph[]
  roundCycle: number[]
  isLastRoundDifferent: boolean
  lastRoundFunction: AnalysisGraph | null
}

/**
 * 把调度槽位展开为 CipherRequest 的 roundFunctions/roundCycle/末轮字段。
 * toGraph 把单个槽位转成分析图（画布走现有导出、库条目走转换器）。
 * 任一槽位转换失败 → 返回 null（调用方阻断导出）。
 */
export function expandRoundSchedule(
  slots: ScheduleSlot[],
  useLastRound: boolean,
  lastRound: ScheduleSlot | null,
  toGraph: (slot: ScheduleSlot) => AnalysisGraph | null,
): RoundSchedulePayload | null {
  if (!slots.length) return null

  const roundFunctions = slots.map((s) => toGraph(s))
  if (roundFunctions.some((g) => !g)) return null
  const roundCycle = slots.map((_, i) => i)

  let isLastRoundDifferent = false
  let lastRoundFunction: AnalysisGraph | null = null
  if (useLastRound && lastRound) {
    const g = toGraph(lastRound)
    if (!g) return null
    isLastRoundDifferent = true
    lastRoundFunction = g
  }

  return {
    roundFunctions: roundFunctions as AnalysisGraph[],
    roundCycle,
    isLastRoundDifferent,
    lastRoundFunction,
  }
}
