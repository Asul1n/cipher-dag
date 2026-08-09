<!-- frontend/src/components/dlct/DLCTBiasList.vue -->
<template>
  <el-card shadow="never" class="dlct-bias-list">
    <!-- 工具栏 -->
    <template #header>
      <div class="toolbar">
        <el-input
          v-model="searchText"
          placeholder="搜索 Δ 或 λ 值..."
          clearable
          class="search-input"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <el-button-group class="sort-group">
          <el-button
            :type="sortOrder === 'desc' ? 'primary' : ''"
            @click="sortOrder = 'desc'"
          >
            偏差降序
          </el-button>
          <el-button
            :type="sortOrder === 'asc' ? 'primary' : ''"
            @click="sortOrder = 'asc'"
          >
            偏差升序
          </el-button>
        </el-button-group>

        <el-button
          type="primary"
          @click="exportCSV"
          :icon="Download"
          class="export-btn"
        >
          导出 CSV
        </el-button>
      </div>
    </template>

    <!-- 数据表格 -->
    <el-table
      :data="paginatedData"
      stripe
      style="width: 100%"
      v-loading="loading"
    >
      <el-table-column prop="rank" label="排名" width="80" sortable />

      <el-table-column label="输入差分 Δ" width="150">
        <template #default="{ row }">
          <div class="hex-value">
            <el-tag effect="plain" size="small">{{ row.deltaHex }}</el-tag>
            <span class="decimal">{{ row.delta }}</span>
          </div>
        </template>
      </el-table-column>

      <el-table-column label="输出掩码 λ" width="150">
        <template #default="{ row }">
          <div class="hex-value">
            <el-tag effect="plain" size="small" type="success">
              {{ row.lambdaHex }}
            </el-tag>
            <span class="decimal">{{ row.lambdaMask }}</span>
          </div>
        </template>
      </el-table-column>

      <el-table-column label="DLCT 值" min-width="200">
        <template #default="{ row }">
          <div class="dlct-value-cell">
            <el-progress
              :percentage="Math.abs(row.dlctValue) * 100"
              :color="getProgressColor(row.dlctValue)"
              :stroke-width="12"
            />
            <span class="dlct-number">{{ row.dlctValue.toFixed(6) }}</span>
          </div>
        </template>
      </el-table-column>

      <el-table-column
        prop="normalizedBias"
        label="归一化偏差"
        width="130"
        sortable
      >
        <template #default="{ row }">
          <span class="bias-value">{{ row.normalizedBias.toFixed(6) }}</span>
        </template>
      </el-table-column>

      <el-table-column label="操作" width="100" fixed="right">
        <template #default="{ row }">
          <el-button
            type="primary"
            size="small"
            link
            @click="showDetail(row)"
          >
            查看详情
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 分页 -->
    <div class="pagination-container">
      <el-pagination
        v-model:current-page="currentPage"
        v-model:page-size="pageSize"
        :total="filteredData.length"
        :page-sizes="[10, 20, 50, 100]"
        layout="total, sizes, prev, pager, next, jumper"
        background
      />
    </div>

    <!-- 详情对话框 -->
    <el-dialog
      v-model="detailDialogVisible"
      title="高偏差对详情"
      width="600px"
      :close-on-click-modal="false"
    >
      <el-descriptions :column="2" border v-if="selectedPair">
        <el-descriptions-item label="排名">{{ selectedPair.rank }}</el-descriptions-item>
        <el-descriptions-item label="DLCT 值">
          {{ selectedPair.dlctValue.toFixed(6) }}
        </el-descriptions-item>
        <el-descriptions-item label="输入差分 Δ">
          <div>
            <el-tag effect="plain" size="small">{{ selectedPair.deltaHex }}</el-tag>
            <span class="decimal">({{ selectedPair.delta }})</span>
          </div>
        </el-descriptions-item>
        <el-descriptions-item label="输出掩码 λ">
          <div>
            <el-tag effect="plain" size="small" type="success">
              {{ selectedPair.lambdaHex }}
            </el-tag>
            <span class="decimal">({{ selectedPair.lambdaMask }})</span>
          </div>
        </el-descriptions-item>
        <el-descriptions-item label="归一化偏差" :span="2">
          {{ selectedPair.normalizedBias.toFixed(6) }}
        </el-descriptions-item>
      </el-descriptions>

      <!-- 分解信息 -->
      <div v-if="selectedPair?.decomposition" class="decomposition-section">
        <el-divider content-position="left">分解信息</el-divider>
        <el-scrollbar max-height="300px">
          <pre class="decomposition-content">{{ JSON.stringify(selectedPair.decomposition, null, 2) }}</pre>
        </el-scrollbar>
      </div>

      <template #footer>
        <el-button @click="detailDialogVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { Search, Download } from '@element-plus/icons-vue'
import type { DLCTValuePair } from '@/api/analyze/dlct'
import { ElMessage } from 'element-plus'

interface Props {
  data: DLCTValuePair[]
}

const props = defineProps<Props>()

// 搜索文本
const searchText = ref('')

// 排序顺序
const sortOrder = ref<'asc' | 'desc'>('desc')

// 分页状态
const currentPage = ref(1)
const pageSize = ref(20)

// 加载状态
const loading = ref(false)

// 详情对话框
const detailDialogVisible = ref(false)
const selectedPair = ref<DLCTValuePair | null>(null)

// 过滤后的数据
const filteredData = computed(() => {
  let result = [...props.data]

  // 搜索过滤
  if (searchText.value.trim()) {
    const keyword = searchText.value.trim().toLowerCase()
    result = result.filter(
      (item) =>
        item.deltaHex.toLowerCase().includes(keyword) ||
        item.lambdaHex.toLowerCase().includes(keyword) ||
        item.delta.toString().includes(keyword) ||
        item.lambdaMask.toString().includes(keyword)
    )
  }

  // 排序
  result.sort((a, b) => {
    const diff = a.normalizedBias - b.normalizedBias
    return sortOrder.value === 'desc' ? -diff : diff
  })

  return result
})

// 分页后的数据
const paginatedData = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  const end = start + pageSize.value
  return filteredData.value.slice(start, end)
})

// 获取进度条颜色
function getProgressColor(value: number): string {
  const absValue = Math.abs(value)
  if (absValue >= 0.8) return '#f56c6c' // 红色 - 高偏差
  if (absValue >= 0.5) return '#e6a23c' // 橙色 - 中等偏差
  if (absValue >= 0.3) return '#409eff' // 蓝色 - 较低偏差
  return '#67c23a' // 绿色 - 低偏差
}

// 显示详情
function showDetail(pair: DLCTValuePair) {
  selectedPair.value = pair
  detailDialogVisible.value = true
}

// 导出 CSV
function exportCSV() {
  if (filteredData.value.length === 0) {
    ElMessage.warning('没有数据可导出')
    return
  }

  try {
    const headers = ['排名,输入差分(Δ),输出掩码(λ),DLCT值,归一化偏差\n']
    const rows = filteredData.value.map(
      (item) =>
        `${item.rank},${item.deltaHex},${item.lambdaHex},${item.dlctValue},${item.normalizedBias}`
    )

    const csvContent = headers.join('') + rows.join('\n')
    const blob = new Blob(['﻿' + csvContent], {
      type: 'text/csv;charset=utf-8;'
    })
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = `dlct_high_bias_pairs_${Date.now()}.csv`
    link.click()
    URL.revokeObjectURL(link.href)

    ElMessage.success('CSV 导出成功')
  } catch (error) {
    ElMessage.error('CSV 导出失败')
    console.error('CSV export error:', error)
  }
}
</script>

<style scoped lang="scss">
.dlct-bias-list {
  .toolbar {
    display: flex;
    gap: 16px;
    align-items: center;
    flex-wrap: wrap;

    .search-input {
      flex: 1;
      min-width: 200px;
      max-width: 400px;
    }

    .sort-group {
      flex-shrink: 0;
    }

    .export-btn {
      flex-shrink: 0;
    }
  }

  .hex-value {
    display: flex;
    flex-direction: column;
    gap: 4px;

    .decimal {
      font-size: 12px;
      color: var(--el-text-color-secondary);
    }
  }

  .dlct-value-cell {
    display: flex;
    align-items: center;
    gap: 12px;

    .el-progress {
      flex: 1;
    }

    .dlct-number {
      font-size: 13px;
      font-weight: 500;
      color: var(--el-text-color-regular);
      white-space: nowrap;
    }
  }

  .bias-value {
    font-weight: 500;
    color: var(--el-color-primary);
  }

  .pagination-container {
    margin-top: 20px;
    display: flex;
    justify-content: center;
  }

  .decomposition-section {
    margin-top: 20px;

    .decomposition-content {
      background: var(--el-fill-color-light);
      padding: 12px;
      border-radius: 4px;
      font-size: 12px;
      line-height: 1.6;
      margin: 0;
      font-family: 'Courier New', monospace;
    }
  }
}

// 响应式设计
@media (max-width: 768px) {
  .dlct-bias-list {
    .toolbar {
      flex-direction: column;
      align-items: stretch;

      .search-input {
        max-width: none;
      }

      .sort-group,
      .export-btn {
        width: 100%;
      }
    }

    .dlct-value-cell {
      flex-direction: column;
      align-items: stretch;
      gap: 8px;

      .dlct-number {
        align-self: flex-end;
      }
    }
  }
}
</style>