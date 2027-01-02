<!-- frontend/src/components/differential/ResultsTable.vue -->
<template>
  <div class="results-table">
    <el-table
      :data="paginatedRows"
      style="width: 100%"
      :max-height="compact ? 400 : 600"
      @row-click="handleRowClick"
    >
      <el-table-column prop="pathIndex" label="路径" width="70" fixed />

      <el-table-column prop="round" label="轮数" width="70">
        <template #default="{ row }">
          R{{ row.round }}
        </template>
      </el-table-column>

      <el-table-column prop="branch" label="分支" width="70">
        <template #default="{ row }">
          B{{ row.branch }}
        </template>
      </el-table-column>

      <el-table-column prop="input" label="输入差分" min-width="140">
        <template #default="{ row }">
          <code class="hex-value">{{ formatHex(row.input) }}</code>
        </template>
      </el-table-column>

      <el-table-column prop="output" label="输出差分" min-width="140">
        <template #default="{ row }">
          <code class="hex-value">{{ formatHex(row.output) }}</code>
        </template>
      </el-table-column>

      <el-table-column v-if="!compact" prop="weight" label="权重" width="100">
        <template #default="{ row }">
          <el-tag size="small" type="info">
            {{ parseInt(row.weight, 16) }}
          </el-tag>
        </template>
      </el-table-column>
    </el-table>

    <!-- 分页 -->
    <div v-if="totalPages > 1" class="pagination">
      <el-pagination
        v-model:current-page="currentPage"
        :page-size="pageSize"
        :total="totalRows"
        layout="total, prev, pager, next"
        @current-change="handlePageChange"
      />
    </div>

    <!-- 详情卡片（展开状态） -->
    <el-dialog
      v-model="showDetail"
      title="差分路径详情"
      width="60%"
      append-to-body
    >
      <PathDetailCard
        v-if="selectedRow && solutions[selectedRow.solutionId]"
        :solution="solutions[selectedRow.solutionId]!"
        :path-index="selectedRow.pathIndex"
      />
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { flattenSolutions, formatHex, type TableRow } from '@/utils/diffResults'
import PathDetailCard from './PathDetailCard.vue'

interface Props {
  solutions: Array<Record<string, string>>
  compact?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  compact: false
})

// State
const currentPage = ref(1)
const pageSize = 20
const showDetail = ref(false)
const selectedRow = ref<TableRow | null>(null)

// Computed
const tableRows = computed(() => {
  return flattenSolutions(props.solutions)
})

const totalRows = computed(() => tableRows.value.length)

const totalPages = computed(() => {
  return Math.ceil(totalRows.value / pageSize)
})

const paginatedRows = computed(() => {
  const start = (currentPage.value - 1) * pageSize
  const end = start + pageSize
  return tableRows.value.slice(start, end)
})

// Methods
const handlePageChange = (page: number) => {
  currentPage.value = page
}

const handleRowClick = (row: TableRow) => {
  selectedRow.value = row
  showDetail.value = true
}
</script>

<style scoped lang="scss">
.results-table {
  .hex-value {
    font-family: 'Courier New', monospace;
    background: var(--el-fill-color);
    padding: 2px 6px;
    border-radius: 3px;
    font-size: 13px;
  }

  .pagination {
    margin-top: 16px;
    display: flex;
    justify-content: center;
  }

  :deep(.el-table__row) {
    cursor: pointer;

    &:hover {
      background-color: var(--el-fill-color-light);
    }
  }
}
</style>