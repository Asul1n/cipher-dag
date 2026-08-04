<!-- frontend/src/components/differential/ResultsCompare.vue -->
<template>
  <div class="results-compare">
    <el-row :gutter="20">
      <el-col :span="12" v-for="result in results" :key="result.id">
        <el-card shadow="hover">
          <template #header>
            <div class="compare-header">
              <span>{{ result.algorithm }} - {{ formatDate(result.timestamp) }}</span>
              <el-tag :type="getStatusType(result.status)" size="small">
                {{ result.status }}
              </el-tag>
            </div>
          </template>

          <ResultsTable
            v-if="result.data?.data?.solutions"
            :solutions="result.data.data.solutions"
          />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import type { ResultsHistory } from '@/stores/useResultsStore'
import ResultsTable from './ResultsTable.vue'

interface Props {
  results: ResultsHistory[]
}

const props = defineProps<Props>()

const formatDate = (date: Date | string) => {
  return new Date(date).toLocaleString('zh-CN')
}

const getStatusType = (status: string) => {
  if (status === 'sat') return 'success'
  if (status === 'unsat') return 'warning'
  if (status === 'timeout') return 'danger'
  return 'info'
}
</script>

<style scoped lang="scss">
.results-compare {
  .compare-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
}
</style>