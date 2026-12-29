<!-- frontend/src/views/ResultsHistory.vue -->
<template>
  <div class="results-history-page">
    <!-- 工具栏 -->
    <div class="toolbar">
      <div class="left">
        <el-input
          v-model="searchKeyword"
          placeholder="搜索算法名称..."
          clearable
          style="width: 300px"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <el-select v-model="statusFilter" placeholder="状态筛选" clearable>
          <el-option label="SAT" value="sat" />
          <el-option label="UNSAT" value="unsat" />
          <el-option label="TIMEOUT" value="timeout" />
        </el-select>
      </div>

      <div class="right">
        <el-button
          type="primary"
          :disabled="selectedResults.length < 2"
          @click="showCompareDialog = true"
        >
          <el-icon><ScaleToOriginal /></el-icon>
          对比选中 ({{ selectedResults.length }})
        </el-button>

        <el-button @click="handleClearHistory">
          <el-icon><Delete /></el-icon>
          清空历史
        </el-button>
      </div>
    </div>

    <!-- 历史记录表格 -->
    <el-table
      :data="filteredResults"
      @selection-change="handleSelectionChange"
      style="width: 100%"
    >
      <el-table-column type="selection" width="55" />

      <el-table-column prop="timestamp" label="时间" width="180">
        <template #default="{ row }">
          {{ formatDate(row.timestamp) }}
        </template>
      </el-table-column>

      <el-table-column prop="algorithm" label="算法" width="120" />

      <el-table-column label="轮函数" width="220">
        <template #default="{ row }">
          <RoundFunctionBadge
            v-if="row.data?.roundFunction"
            :context="row.data.roundFunction"
          />
        </template>
      </el-table-column>

      <el-table-column prop="domain" label="类型" width="120">
        <template #default="{ row }">
          <el-tag v-if="row.dlResearch" type="success" size="small">DL 研究</el-tag>
          <el-tag v-else-if="row.dl" type="warning" size="small">差分线性分解</el-tag>
          <el-tag v-else :type="row.data?.domain === 'linear' ? 'success' : 'primary'" size="small">
            {{ row.data?.domain === 'linear' ? '线性' : '差分' }}
          </el-tag>
        </template>
      </el-table-column>

      <el-table-column label="轮数" width="80">
        <template #default="{ row }">{{ displayRounds(row) }}</template>
      </el-table-column>

      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag v-if="row.dlResearch" type="success" size="small">完成</el-tag>
          <el-tag v-else :type="getStatusType(row.status)">
            {{ row.status }}
          </el-tag>
        </template>
      </el-table-column>

      <!-- DL 类结果没有"路径"概念，显示 '-'；组合数等在详情里看 -->
      <el-table-column prop="paths_count" label="路径数" width="100">
        <template #default="{ row }">{{ row.dl || row.dlResearch ? '-' : row.paths_count }}</template>
      </el-table-column>

      <el-table-column prop="execution_time" label="耗时" width="100">
        <template #default="{ row }">
          {{ row.execution_time != null ? row.execution_time.toFixed(2) : '-' }}s
        </template>
      </el-table-column>

      <el-table-column label="操作" fixed="right" width="200">
        <template #default="{ row }">
          <el-button size="small" @click="viewDetail(row)">
            查看
          </el-button>
          <el-button size="small" @click="downloadResult(row)">
            导出
          </el-button>
          <el-button size="small" type="danger" @click="handleDelete(row)">
            删除
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 结果对比对话框 -->
    <el-dialog
      v-model="showCompareDialog"
      title="结果对比"
      width="80%"
      append-to-body
    >
      <ResultsCompare :results="selectedResults" />
    </el-dialog>

    <!-- 结果详情对话框 -->
    <el-dialog
      v-model="showDetailDialog"
      title="分析结果详情"
      :width="detailDlResearch ? '92%' : '72%'"
      append-to-body
    >
      <!-- 差分线性分解结果 -->
      <DlDecompResult v-if="detailDl" :result="detailDl" />
      <!-- DL 区分器研究结果 -->
      <DlResearchResult
        v-else-if="detailDlResearch"
        :result="detailDlResearch.result"
        :kind="detailDlResearch.kind"
      />
      <!-- Linear Analysis Results -->
      <LinearResultPanel
        v-else-if="detailData?.domain === 'linear'"
        :data="detailData"
      />
      <!-- Differential Analysis Results -->
      <ResultsPanel v-else-if="detailData" :data="detailData" />
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElMessageBox, ElMessage } from 'element-plus'
import { Search, Delete, ScaleToOriginal } from '@element-plus/icons-vue'
import { useResultsStore, type ResultsHistory } from '@/stores/useResultsStore'
import RoundFunctionBadge from '@/components/roundfunc/RoundFunctionBadge.vue'
import ResultsPanel from '@/components/differential/ResultsPanel.vue'
import LinearResultPanel from '@/components/linear/LinearResultPanel.vue'
import ResultsCompare from '@/components/differential/ResultsCompare.vue'
import DlDecompResult from '@/components/results/DlDecompResult.vue'
import DlResearchResult from '@/components/results/DlResearchResult.vue'
import type { DlDecompResult as DlDecompResultData } from '@/api/analyze/dlDecomp'
import type {
  CorrelateResult,
  MaskScanResult,
  ThreeCutResult,
} from '@/api/analyze/dlResearch'

const resultsStore = useResultsStore()

// 打开历史时再对齐一次后端：后端刚启动/另一标签页新增/本地缓存缺失都能补上
onMounted(() => { void resultsStore.syncFromBackend() })

// State
const searchKeyword = ref('')
const statusFilter = ref('')
const selectedResults = ref<ResultsHistory[]>([])
const showCompareDialog = ref(false)
const showDetailDialog = ref(false)
const detailData = ref<any>(null)
/** 差分线性分解结果（与 detailData 互斥：DL 条目只有 dl，没有 data） */
const detailDl = ref<DlDecompResultData | null>(null)
/** DL 区分器研究结果（五种形态；与前两者互斥） */
const detailDlResearch = ref<{
  kind: 'correlate' | 'three-cut' | 'mask-scan' | 'delta-dist' | 'lin-corr'
  result: CorrelateResult | ThreeCutResult | MaskScanResult
} | null>(null)

// Computed
const filteredResults = computed(() => {
  let results = resultsStore.historyResults

  if (searchKeyword.value) {
    results = results.filter(r =>
      r.algorithm.toLowerCase().includes(searchKeyword.value.toLowerCase())
    )
  }

  if (statusFilter.value) {
    results = results.filter(r => r.status === statusFilter.value)
  }

  return results
})

// Methods
const formatDate = (date: Date | string) => {
  const d = new Date(date)
  return isNaN(d.getTime()) ? '-' : d.toLocaleString('zh-CN')
}

const getStatusType = (status: string) => {
  if (status === 'sat') return 'success'
  if (status === 'unsat') return 'warning'
  if (status === 'timeout') return 'danger'
  return 'info'
}

/** DL 研究行的轮数：新条目已带 rounds；旧条目（rounds=0）从 result.params 兜底推。 */
const displayRounds = (row: ResultsHistory) => {
  if (!row.dlResearch) return row.rounds
  if (row.rounds) return row.rounds
  const p = (row.dlResearch.result as { params?: { rounds?: number; r1?: number; rm?: number; r2?: number } }).params
  return p ? (p.rounds ?? (p.r1 ?? 0) + (p.rm ?? 0) + (p.r2 ?? 0)) : '-'
}

const handleSelectionChange = (selection: ResultsHistory[]) => {
  selectedResults.value = selection
}

const viewDetail = (row: ResultsHistory) => {
  detailData.value = row.data
  detailDl.value = row.dl ?? null
  detailDlResearch.value = row.dlResearch ?? null
  showDetailDialog.value = true
}

const downloadResult = (row: ResultsHistory) => {
  const data = JSON.stringify(row.data, null, 2)
  const blob = new Blob([data], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `result_${row.algorithm}_${new Date(row.timestamp).getTime()}.json`
  a.click()
  URL.revokeObjectURL(url)
  ElMessage.success('导出成功')
}

const handleDelete = async (row: ResultsHistory) => {
  try {
    await ElMessageBox.confirm('确定删除这条结果吗？', '确认删除', {
      type: 'warning'
    })
  } catch {
    return // 用户取消
  }
  try {
    await resultsStore.deleteResult(row.id)
    ElMessage.success('删除成功')
  } catch (e) {
    console.warn('删除结果失败', e)
    ElMessage.error('删除失败：后端不可用，结果仍保留')
  }
}

const handleClearHistory = async () => {
  try {
    await ElMessageBox.confirm(
      '确定清空所有历史记录吗？此操作不可恢复。',
      '确认清空',
      { type: 'warning' }
    )
  } catch {
    return // 用户取消
  }
  try {
    await resultsStore.clearHistory()
    ElMessage.success('历史已清空')
  } catch (e) {
    console.warn('清空历史失败', e)
    ElMessage.error('清空失败：后端不可用，历史未删除')
  }
}
</script>

<style scoped lang="scss">
.results-history-page {
  // App.vue 有 overflow:hidden，每个页面必须自己管滚动（同 ConfigPageLayout 的约定）；
  // 本页此前漏了这三条，条目一多就被裁剪、页面滚不动。
  height: 100%;
  box-sizing: border-box;
  overflow-y: auto;
  padding: 20px;

  .toolbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 20px;

    .left, .right {
      display: flex;
      gap: 12px;
    }
  }
}
</style>