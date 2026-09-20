<!-- frontend/src/components/differential/ResultsCompare.vue -->
<template>
  <div class="results-compare">
    <el-row :gutter="20" class="compare-headers">
      <el-col :span="12" v-for="result in results" :key="result.id">
        <el-card shadow="hover">
          <template #header>
            <div class="compare-header">
              <span>{{ result.algorithm }} - {{ formatDate(result.timestamp) }}</span>
              <el-tag :type="getStatusType(result.status)" size="small">{{ result.status }}</el-tag>
            </div>
          </template>
        </el-card>
      </el-col>
    </el-row>

    <TrailCompare v-model:folded="folded" :trails="trails" :mode="mode" />
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import type { ResultsHistory } from '@/stores/useResultsStore'
import TrailCompare from '@/components/results/TrailCompare.vue'
import { buildTrails, expandThreshold, isExpanded } from '@/utils/trailModel'

interface Props {
  results: ResultsHistory[]
}

const props = defineProps<Props>()

/** 「只看差异」开关 —— 必须绑到 TrailCompare 的 folded，否则开关点了不生效 */
const folded = ref(false)

const mode = computed<'diff' | 'linear'>(() =>
  props.results[0]?.data?.domain === 'linear' ? 'linear' : 'diff',
)

/** 每条结果取"展开档"的第一条参与对比（与列表里的展开规则一致） */
const trails = computed(() =>
  props.results.map(r => {
    const list = buildTrails(r.data?.data?.solutions ?? [])
    if (!list.length) return null
    const th = expandThreshold(list)
    return list.find(t => isExpanded(t, th)) ?? list[0]
  }).filter((t): t is NonNullable<typeof t> => t !== null),
)

const formatDate = (date: Date | string) => new Date(date).toLocaleString('zh-CN')

const getStatusType = (status: string) => {
  if (status === 'sat') return 'success'
  if (status === 'unsat') return 'warning'
  if (status === 'timeout') return 'danger'
  return 'info'
}
</script>

<style scoped lang="scss">
.results-compare {
  .compare-headers {
    margin-bottom: 12px;
  }

  .compare-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
}
</style>
