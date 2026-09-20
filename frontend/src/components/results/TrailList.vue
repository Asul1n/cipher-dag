<!-- frontend/src/components/results/TrailList.vue -->
<template>
  <div class="trail-list">
    <div v-if="!trails.length" class="trail-empty">
      <el-empty :description="emptyText" :image-size="60" />
    </div>

    <template v-else>
      <TrailRow
        v-for="trail in pagedTrails"
        :key="trail.index"
        :trail="trail"
        :mode="mode"
        :selected="selected.has(trail.index)"
        :default-expanded="isExpanded(trail, threshold)"
        @select="onSelect"
      />

      <div class="trail-actions">
        <el-button
          type="primary"
          size="small"
          :disabled="selected.size < 2"
          @click="emitCompare"
        >
          对比选中（{{ selected.size }}）
        </el-button>
        <el-pagination
          v-if="trails.length > pageSize"
          layout="prev, pager, next"
          :page-size="pageSize"
          :total="trails.length"
          :current-page="page"
          @current-change="(p: number) => (page = p)"
        />
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import TrailRow from './TrailRow.vue'
import { buildTrails, expandThreshold, isExpanded, type Trail } from '@/utils/trailModel'

const props = withDefaults(
  defineProps<{
    solutions: Array<Record<string, string>>
    pageSize?: number
    mode?: 'diff' | 'linear'
    emptyText?: string
  }>(),
  { pageSize: 20, mode: 'diff', emptyText: '未找到路径' },
)

const emit = defineEmits<{ (e: 'compare', trails: Trail[]): void }>()

const trails = computed(() => buildTrails(props.solutions))
/** 阈值取整个结果集，不随分页变化 */
const threshold = computed(() => expandThreshold(trails.value))

const page = ref(1)
const pagedTrails = computed(() =>
  trails.value.slice((page.value - 1) * props.pageSize, page.value * props.pageSize),
)

const selected = ref(new Set<number>())
// 结果集变化时重置选中与页码
watch(trails, () => {
  selected.value = new Set()
  page.value = 1
})

function onSelect(index: number, checked: boolean) {
  const next = new Set(selected.value)
  if (checked) next.add(index)
  else next.delete(index)
  selected.value = next
}

function emitCompare() {
  emit('compare', trails.value.filter(t => selected.value.has(t.index)))
}
</script>

<style scoped lang="scss">
.trail-list {
  .trail-actions {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-top: 10px;
  }
}
</style>
