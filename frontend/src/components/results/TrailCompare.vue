<!-- frontend/src/components/results/TrailCompare.vue -->
<template>
  <div class="trail-compare">
    <div v-if="trails.length < 2" class="compare-hint">
      <el-empty description="请选择至少两条路径进行对比" :image-size="60" />
    </div>

    <template v-else>
      <div class="compare-toolbar">
        <el-switch
          class="fold-toggle"
          :model-value="folded"
          active-text="只看差异"
          @update:model-value="onFoldToggle"
        />
        <span class="weight-delta">{{ weightDelta }}</span>
      </div>

      <div v-for="(t, i) in trails" :key="i" class="compare-row">
        <div class="compare-head">
          <span class="idx">#{{ t.index }}</span>
          <el-tag size="small" type="warning" effect="light">w={{ t.weight }}</el-tag>
          <span class="prob">2^-{{ t.weight }}</span>
        </div>
        <div v-if="folded && identicalRuns.length" class="same-run">
          初始 ~ R{{ identicalRuns[identicalRuns.length - 1] }} 相同 · {{ identicalRuns.length }} 列
        </div>
        <TrailBlocks
          :trail="t"
          :highlight="folded ? [] : highlight"
          :column-filter="folded ? diffColumnIdx : undefined"
          :mode="mode"
        />
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import TrailBlocks from './TrailBlocks.vue'
import { diffCells, type Trail } from '@/utils/trailModel'

const props = withDefaults(
  defineProps<{
    trails: Trail[]
    folded?: boolean
    mode?: 'diff' | 'linear'
  }>(),
  { folded: false, mode: 'diff' },
)

const emit = defineEmits<{ (e: 'update:folded', v: boolean): void }>()

/** el-switch 的回调参数是联合类型，用具名函数避免模板内联参数隐式 any */
function onFoldToggle(v: boolean | string | number) {
  emit('update:folded', Boolean(v))
}

/** 与第一条对比得到的差异单元格（第一条自身不高亮） */
const highlight = computed<Array<[number, number]>>(() => {
  const [base, ...rest] = props.trails
  if (!base) return []
  return rest.flatMap(t => diffCells(base, t))
})

const diffColumnIdx = computed(() =>
  Array.from(new Set(highlight.value.map(([c]) => c))).sort((a, b) => a - b),
)

/** 差异列之前的连续相同列（用于 B 形态的占位文案） */
const identicalRuns = computed(() => {
  const firstDiff = diffColumnIdx.value[0]
  if (firstDiff === undefined) return []
  return Array.from({ length: firstDiff }, (_, i) => i)
})

const weightDelta = computed(() => {
  if (props.trails.length < 2) return ''
  const ws = props.trails.map(t => t.weight)
  const delta = Math.max(...ws) - Math.min(...ws)
  return `Σ${Math.min(...ws)} → Σ${Math.max(...ws)}　代价 +${delta} 比特`
})
</script>

<style scoped lang="scss">
.trail-compare {
  .compare-toolbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 10px;
  }

  .weight-delta {
    font-size: 12px;
    color: var(--el-color-warning-dark-2);
    font-weight: 600;
  }

  .compare-row {
    margin-bottom: 12px;
  }

  .compare-head {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 4px;
    font-family: 'JetBrains Mono', 'Courier New', monospace;
    font-size: 12px;
  }

  .same-run {
    font-size: 11px;
    color: var(--el-text-color-secondary);
    border: 1px dashed var(--el-border-color);
    border-radius: 4px;
    padding: 4px 8px;
    margin-bottom: 4px;
    display: inline-block;
  }
}
</style>
