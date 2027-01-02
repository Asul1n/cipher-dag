<!-- frontend/src/components/analysis/RoundScheduleEditor.vue -->
<template>
  <div class="round-schedule-editor" data-testid="round-schedule-editor">
    <el-divider content-position="left">轮函数调度</el-divider>

    <el-switch v-model="schedule.enabled" active-text="启用多轮函数" />

    <template v-if="schedule.enabled">
      <div
        v-for="(slot, i) in schedule.slots"
        :key="i"
        class="schedule-slot"
      >
        <el-select
          :model-value="slot.entryId || '__canvas__'"
          placeholder="选择轮函数"
          style="width: 220px"
          @update:model-value="onSlotChange(i, $event)"
        >
          <el-option label="当前画布" value="__canvas__" />
          <el-option
            v-for="e in library.entries"
            :key="e.id"
            :label="e.name"
            :value="e.id"
          />
        </el-select>
        <el-button size="small" @click="schedule.removeSlot(i)">✕</el-button>
      </div>
      <el-button size="small" @click="schedule.addSlot()">＋ 周期槽</el-button>

      <div class="schedule-last-round">
        <el-switch v-model="schedule.useLastRound" active-text="末轮不同" />
        <el-select
          v-if="schedule.useLastRound"
          :model-value="schedule.lastRound?.entryId || ''"
          placeholder="选择末轮轮函数"
          style="width: 220px"
          @update:model-value="onLastRoundChange"
        >
          <el-option
            v-for="e in library.entries"
            :key="e.id"
            :label="e.name"
            :value="e.id"
          />
        </el-select>
      </div>

      <div class="schedule-preview">
        <el-tag v-for="pv in preview" :key="pv.round" size="small" class="preview-tag">
          第{{ pv.round }}轮→{{ pv.name }}
        </el-tag>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { ElMessage } from 'element-plus'
import { useRoundScheduleStore } from '@/stores/useRoundScheduleStore'
import { useRoundFunctionStore } from '@/stores/useRoundFunctionStore'
import { useProjectStore } from '@/stores/useProjectStore'
import type { RoundFunctionEntry } from '@/types/roundfunc'

const schedule = useRoundScheduleStore()
const library = useRoundFunctionStore()
const project = useProjectStore()

const preview = computed(() => {
  const roundNum = project.config.roundNum || 1
  const result: { round: number; name: string }[] = []
  for (let r = 1; r <= roundNum; r++) {
    if (schedule.useLastRound && r === roundNum && schedule.lastRound) {
      result.push({ round: r, name: schedule.lastRound.name })
    } else if (schedule.slots.length) {
      const slot = schedule.slots[(r - 1) % schedule.slots.length]
      if (slot) result.push({ round: r, name: slot.name })
    }
  }
  return result
})

function onSlotChange(i: number, val: string): void {
  if (val === '__canvas__') schedule.setSlotCanvas(i)
  else {
    const e = library.entries.find((x: RoundFunctionEntry) => x.id === val)
    if (e) schedule.setSlotEntry(i, e)
  }
}

function onLastRoundChange(val: string): void {
  const e = library.entries.find((x: RoundFunctionEntry) => x.id === val)
  if (e) schedule.setLastRoundEntry(e)
  else ElMessage.warning('请选择末轮轮函数')
}
</script>
