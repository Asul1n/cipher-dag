<!-- frontend/src/components/results/TrailRow.vue -->
<template>
  <div class="trail-row" :class="{ expanded }">
    <div class="trail-head" @click="expanded = !expanded">
      <span class="trail-select" @click.stop>
        <el-checkbox :model-value="selected" @change="onSelect" />
      </span>
      <span class="trail-index">#{{ trail.index }}</span>
      <el-tag size="small" type="warning" effect="light">w={{ trail.weight }}</el-tag>
      <span class="trail-prob">2^-{{ trail.weight }}</span>
      <span class="trail-io">{{ ioSummary }}</span>
      <span class="trail-caret">{{ expanded ? '▾' : '▸' }}</span>
    </div>
    <TrailBlocks v-if="expanded" :trail="trail" :mode="mode" />
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import TrailBlocks from './TrailBlocks.vue'
import { formatHex } from '@/utils/diffResults'
import type { Trail } from '@/utils/trailModel'

const props = withDefaults(
  defineProps<{
    trail: Trail
    defaultExpanded?: boolean
    selected?: boolean
    mode?: 'diff' | 'linear'
  }>(),
  { defaultExpanded: false, selected: false, mode: 'diff' },
)

const emit = defineEmits<{ (e: 'select', index: number, checked: boolean): void }>()

const expanded = ref(props.defaultExpanded)

const ioSummary = computed(() => {
  const first = props.trail.branchValues.map(bv => bv[0] ?? 'N/A')
  const last = props.trail.branchValues.map(bv => bv[bv.length - 1] ?? 'N/A')
  return `${first.map(formatHex).join('/')} → ${last.map(formatHex).join('/')}`
})

function onSelect(val: boolean | string | number) {
  emit('select', props.trail.index, Boolean(val))
}
</script>

<style scoped lang="scss">
.trail-row {
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  padding: 6px 9px;
  margin-bottom: 6px;

  &.expanded {
    border-color: var(--el-color-warning-light-5);
    background: var(--el-color-warning-light-9);
  }

  .trail-head {
    display: flex;
    align-items: center;
    gap: 8px;
    cursor: pointer;
    font-family: 'JetBrains Mono', 'Courier New', monospace;
    font-size: 12px;
  }

  .trail-index {
    font-weight: 600;
  }

  .trail-prob {
    color: var(--el-color-warning-dark-2);
    font-weight: 600;
  }

  .trail-io {
    color: var(--el-text-color-secondary);
    font-size: 11px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .trail-caret {
    margin-left: auto;
    color: var(--el-text-color-secondary);
  }
}
</style>
