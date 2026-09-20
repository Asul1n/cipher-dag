<!-- frontend/src/components/results/TrailBlocks.vue -->
<template>
  <div class="trail-blocks">
    <div v-for="(col, ci) in columns" :key="ci" class="state-col">
      <div class="col-label">{{ col.label }}</div>
      <div
        v-for="(val, bi) in col.values"
        :key="bi"
        class="state-block"
        :class="{ 'is-zero': isZero(val), 'is-diff': highlighted.has(`${col.srcIndex}:${bi}`) }"
      >
        {{ formatHex(val) }}
      </div>
      <div
        v-if="col.weight !== undefined"
        class="col-weight"
        :class="{ 'is-zero': col.weight === 0 }"
      >
        w={{ col.weight }}
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { formatHex } from '@/utils/diffResults'
import type { Trail } from '@/utils/trailModel'

const props = withDefaults(
  defineProps<{
    trail: Trail
    highlight?: Array<[number, number]>
    mode?: 'diff' | 'linear'
    /** B 形态只渲染这些「全量列下标」；undefined = 全部渲染 */
    columnFilter?: number[]
  }>(),
  { highlight: () => [], mode: 'diff', columnFilter: undefined },
)

interface StateCol {
  label: string
  values: string[]
  weight?: number
  /** 该列在**全量列**中的下标 —— highlight 的 [stateIdx] 用它，故 columnFilter 不影响命中 */
  srcIndex: number
}

const columns = computed<StateCol[]>(() => {
  const { branchValues, perRoundWeight } = props.trail
  const rounds = Math.max(0, (branchValues[0]?.length ?? 1) - 1)
  const all: StateCol[] = [
    { label: '初始', values: branchValues.map(bv => bv[0] ?? 'N/A'), srcIndex: 0 },
  ]
  for (let r = 1; r <= rounds; r++) {
    all.push({
      label: `R${r}`,
      values: branchValues.map(bv => bv[r] ?? 'N/A'),
      weight: perRoundWeight[r - 1] ?? 0,
      srcIndex: r,
    })
  }
  const keep = props.columnFilter
  return keep ? all.filter(c => keep.includes(c.srcIndex)) : all
})

const highlighted = computed(
  () => new Set((props.highlight ?? []).map(([c, b]) => `${c}:${b}`)),
)

/** 全 0 值（0hex0000 / 0x0000 / 0bin0000…）——灰化但仍占位 */
function isZero(v: string): boolean {
  if (!v || v === 'N/A') return false
  return /^0(?:x|hex|bin)0*$/.test(v)
}
</script>

<style scoped lang="scss">
.trail-blocks {
  display: flex;
  align-items: flex-start;
  gap: 4px;
  overflow-x: auto;
  padding: 6px 0;

  .state-col {
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 62px;
  }

  .col-label {
    font-size: 10px;
    color: var(--el-text-color-secondary);
    text-align: center;
  }

  .state-block {
    font-family: 'JetBrains Mono', 'Courier New', monospace;
    font-size: 12px;
    text-align: center;
    padding: 3px 4px;
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 3px;
    background: var(--el-fill-color-light);

    &.is-zero {
      opacity: 0.35;
      background: var(--el-fill-color);
    }

    &.is-diff {
      border-color: var(--el-color-warning);
      background: var(--el-color-warning-light-9);
      font-weight: 700;
    }
  }

  .col-weight {
    font-size: 10px;
    text-align: center;
    color: var(--el-color-warning-dark-2);
    font-weight: 600;

    &.is-zero {
      color: var(--el-text-color-placeholder);
      font-weight: 400;
    }
  }
}
</style>
