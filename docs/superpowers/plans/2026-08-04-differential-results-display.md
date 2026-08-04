# 差分分析结果展示页面实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现一个差分分析结果展示系统，支持实时查看、历史管理和结果对比功能

**Architecture:** 核心展示组件 + 侧边面板包装器 + 独立历史页面，使用 Pinia 状态管理，Element Plus UI 组件，ECharts 图表

**Tech Stack:** Vue 3 + TypeScript + Pinia + Element Plus + ECharts

---

## 文件结构映射

### 新建文件
```
frontend/src/
├── stores/
│   └── useResultsStore.ts           # 结果状态管理
├── components/
│   └── differential/
│       ├── ResultsPanel.vue         # 核心展示组件
│       ├── ResultsTable.vue         # 表格组件
│       ├── PathDetailCard.vue       # 详情卡片
│       ├── StatisticsChart.vue      # 统计图表
│       └── ResultsCompare.vue       # 结果对比组件
├── layout/
│   └── ResultsDrawer.vue            # 侧边面板
└── views/
    └── ResultsHistory.vue           # 独立历史页面
```

### 修改文件
```
frontend/src/router/index.ts         # 添加历史页面路由
frontend/src/layout/WorkbenchSidebar.vue  # 引入侧边面板
frontend/src/api/analyze/diff.ts     # 集成结果存储
```

---

## Task 1: 创建状态管理 Store

**Files:**
- Create: `frontend/src/stores/useResultsStore.ts`

**Purpose:** 管理分析结果状态，包括当前结果、历史记录、localStorage 持久化

- [ ] **Step 1: 创建类型定义和 Store 基础结构**

```typescript
// frontend/src/stores/useResultsStore.ts
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

// 类型定义
export interface AnalysisResult {
  task_id: string
  status: 'success' | 'error'
  domain: 'differential'
  task_type: 'diff_auto_search'
  execution_time: number

  data: {
    solve_status: 'sat' | 'unsat' | 'timeout'
    solutions: Array<Record<string, string>>
    cvc_code: string
    engine: 'stp' | 'milp'
    file_path: string
    weight_count: number
    algorithm?: string
    rounds?: number
    branches?: number
  }
}

export interface ResultsHistory {
  id: string
  timestamp: Date
  algorithm: string
  rounds: number
  status: 'sat' | 'unsat' | 'timeout'
  paths_count: number
  execution_time: number
  data: AnalysisResult
}

const STORAGE_KEY = 'crypto_analysis_results'
const MAX_HISTORY = 100

export const useResultsStore = defineStore('results', () => {
  // State
  const currentResult = ref<AnalysisResult | null>(null)
  const historyResults = ref<ResultsHistory[]>([])
  const selectedResults = ref<ResultsHistory[]>([])

  // Load from localStorage
  const loadFromStorage = () => {
    try {
      const data = localStorage.getItem(STORAGE_KEY)
      if (data) {
        historyResults.value = JSON.parse(data)
      }
    } catch (error) {
      console.error('Failed to load results from storage:', error)
    }
  }

  // Save to localStorage
  const saveToStorage = () => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(historyResults.value))
    } catch (error) {
      console.error('Failed to save results to storage:', error)
    }
  }

  // Generate unique ID
  const generateId = () => {
    return `result_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
  }

  // Actions
  const setCurrentResult = (result: AnalysisResult) => {
    currentResult.value = result

    // Add to history
    const historyItem: ResultsHistory = {
      id: generateId(),
      timestamp: new Date(),
      algorithm: result.data?.algorithm || 'Unknown',
      rounds: result.data?.rounds || 0,
      status: result.data?.solve_status || 'unknown',
      paths_count: result.data?.solutions?.length || 0,
      execution_time: result.execution_time,
      data: result
    }

    historyResults.value.unshift(historyItem)

    // Limit history size
    if (historyResults.value.length > MAX_HISTORY) {
      historyResults.value = historyResults.value.slice(0, MAX_HISTORY)
    }

    saveToStorage()
  }

  const deleteResult = (id: string) => {
    historyResults.value = historyResults.value.filter(r => r.id !== id)
    selectedResults.value = selectedResults.value.filter(r => r.id !== id)
    saveToStorage()
  }

  const clearHistory = () => {
    historyResults.value = []
    selectedResults.value = []
    saveToStorage()
  }

  const toggleSelection = (result: ResultsHistory) => {
    const index = selectedResults.value.findIndex(r => r.id === result.id)
    if (index > -1) {
      selectedResults.value.splice(index, 1)
    } else {
      selectedResults.value.push(result)
    }
  }

  // Initialize
  loadFromStorage()

  return {
    // State
    currentResult,
    historyResults,
    selectedResults,

    // Actions
    setCurrentResult,
    deleteResult,
    clearHistory,
    toggleSelection
  }
})
```

- [ ] **Step 2: 验证 Store 导入**

在浏览器控制台测试：
```typescript
import { useResultsStore } from '@/stores/useResultsStore'
const store = useResultsStore()
console.log('Store created:', store)
```

- [ ] **Step 3: 提交更改**

```bash
git add frontend/src/stores/useResultsStore.ts
git commit -m "feat: add results state management store

- Define AnalysisResult and ResultsHistory types
- Implement localStorage persistence
- Add history management actions
- Support max 100 history items"
```

---

## Task 2: 创建核心展示组件 ResultsPanel.vue

**Files:**
- Create: `frontend/src/components/differential/ResultsPanel.vue`

**Purpose:** 纯展示组件，接收数据渲染基础信息、差分路径表格和统计信息

- [ ] **Step 1: 创建组件基础结构**

```vue
<!-- frontend/src/components/differential/ResultsPanel.vue -->
<template>
  <div class="results-panel" :class="{ compact }">
    <el-empty
      v-if="!data"
      description="暂无分析结果"
      :image-size="compact ? 60 : 100"
    />

    <template v-else>
      <!-- 基础信息区 -->
      <section class="basic-info">
        <h3 class="section-title">分析基础信息</h3>
        <el-row :gutter="16">
          <el-col :span="compact ? 12 : 6">
            <div class="info-item">
              <span class="label">算法:</span>
              <span class="value">{{ algorithmName }}</span>
            </div>
          </el-col>
          <el-col :span="compact ? 12 : 6">
            <div class="info-item">
              <span class="label">状态:</span>
              <el-tag :type="statusType" size="small">
                {{ statusText }}
              </el-tag>
            </div>
          </el-col>
          <el-col :span="compact ? 12 : 6">
            <div class="info-item">
              <span class="label">耗时:</span>
              <span class="value">{{ data.execution_time.toFixed(2) }}s</span>
            </div>
          </el-col>
          <el-col :span="compact ? 12 : 6">
            <div class="info-item">
              <span class="label">引擎:</span>
              <el-tag type="info" size="small">
                {{ data.data?.engine || 'stp' }}
              </el-tag>
            </div>
          </el-col>
        </el-row>
      </section>

      <!-- 差分路径表格 -->
      <section class="paths-table">
        <ResultsTable
          v-if="data.data?.solutions"
          :solutions="data.data.solutions"
          :compact="compact"
        />
        <el-empty v-else description="未找到差分路径" :image-size="60" />
      </section>

      <!-- 统计信息 -->
      <section v-if="!compact" class="statistics">
        <StatisticsChart
          v-if="data.data?.solutions"
          :solutions="data.data.solutions"
          :execution-time="data.execution_time"
          :engine="data.data?.engine"
        />
      </section>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { AnalysisResult } from '@/stores/useResultsStore'
import ResultsTable from './ResultsTable.vue'
import StatisticsChart from './StatisticsChart.vue'

interface Props {
  data: AnalysisResult | null
  compact?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  compact: false
})

// Computed
const algorithmName = computed(() => {
  return props.data?.data?.algorithm || 'Unknown'
})

const statusType = computed(() => {
  const status = props.data?.data?.solve_status
  if (status === 'sat') return 'success'
  if (status === 'unsat') return 'warning'
  if (status === 'timeout') return 'danger'
  return 'info'
})

const statusText = computed(() => {
  const status = props.data?.data?.solve_status
  if (status === 'sat') return 'SAT'
  if (status === 'unsat') return 'UNSAT'
  if (status === 'timeout') return 'TIMEOUT'
  return 'UNKNOWN'
})
</script>

<style scoped lang="scss">
.results-panel {
  padding: 16px;

  &.compact {
    padding: 12px;

    .section-title {
      font-size: 14px;
      margin-bottom: 8px;
    }

    .basic-info {
      margin-bottom: 12px;
    }

    .info-item {
      font-size: 13px;
    }
  }

  .section-title {
    font-size: 16px;
    font-weight: 600;
    margin-bottom: 12px;
    color: var(--el-text-color-primary);
  }

  .basic-info {
    margin-bottom: 20px;
    padding: 12px;
    background: var(--el-fill-color-light);
    border-radius: 4px;

    .info-item {
      display: flex;
      align-items: center;
      gap: 8px;

      .label {
        color: var(--el-text-color-secondary);
        font-size: 13px;
      }

      .value {
        font-weight: 500;
      }
    }
  }

  .paths-table {
    margin-bottom: 20px;
  }

  .statistics {
    margin-top: 20px;
  }
}
</style>
```

- [ ] **Step 2: 创建占位组件（后续任务实现）**

创建临时占位文件：
```bash
# frontend/src/components/differential/ResultsTable.vue
<template>
  <div>ResultsTable placeholder</div>
</template>

# frontend/src/components/differential/StatisticsChart.vue
<template>
  <div>StatisticsChart placeholder</div>
</template>
```

- [ ] **Step 3: 测试组件导入**

```bash
cd frontend
npm run dev
```

访问页面确认无报错。

- [ ] **Step 4: 提交更改**

```bash
git add frontend/src/components/differential/
git commit -m "feat: add ResultsPanel component

- Display basic info (algorithm, status, time, engine)
- Include ResultsTable and StatisticsChart placeholders
- Support compact mode for sidebar
- Handle empty and error states"
```

---

## Task 3: 实现表格组件 ResultsTable.vue

**Files:**
- Create: `frontend/src/components/differential/ResultsTable.vue`

**Purpose:** 表格展示多条差分路径，支持分页、展开详情

- [ ] **Step 1: 创建数据转换工具函数**

```typescript
// frontend/src/utils/diffResults.ts

/**
 * 从 solution 中提取变量
 */
export function extractVariables(solution: Record<string, string>) {
  const rounds: Record<number, {
    branches: Record<number, { input: string; output: string }>
  }> = {}

  // 遍历所有变量
  for (const [key, value] of Object.entries(solution)) {
    // 匹配 input{branch}_r{round} 或 output{branch}_r{round}
    const match = key.match(/^(input|output)(\d+)_r(\d+)$/)
    if (!match) continue

    const [, type, branchStr, roundStr] = match
    const branch = parseInt(branchStr)
    const round = parseInt(roundStr)

    if (!rounds[round]) {
      rounds[round] = { branches: {} }
    }
    if (!rounds[round].branches[branch]) {
      rounds[round].branches[branch] = { input: '', output: '' }
    }

    if (type === 'input') {
      rounds[round].branches[branch].input = value
    } else {
      rounds[round].branches[branch].output = value
    }
  }

  return rounds
}

/**
 * 扁平化 solutions 为表格行
 */
export interface TableRow {
  index: string
  solutionId: number
  round: number
  branch: number
  input: string
  output: string
  weight: string
  pathIndex: number
}

export function flattenSolutions(
  solutions: Array<Record<string, string>>
): TableRow[] {
  return solutions.flatMap((sol, solIndex) => {
    const rounds = extractVariables(sol)
    const weight = sol.total_weight || '0x0000'

    const rows: TableRow[] = []

    for (const [roundNum, roundData] of Object.entries(rounds)) {
      for (const [branchNum, branchData] of Object.entries(roundData.branches)) {
        rows.push({
          index: `${solIndex + 1}-${roundNum}-${branchNum}`,
          solutionId: solIndex,
          round: parseInt(roundNum),
          branch: parseInt(branchNum),
          input: branchData.input || 'N/A',
          output: branchData.output || 'N/A',
          weight,
          pathIndex: solIndex + 1
        })
      }
    }

    return rows.sort((a, b) => {
      if (a.solutionId !== b.solutionId) return a.solutionId - b.solutionId
      if (a.round !== b.round) return a.round - b.round
      return a.branch - b.branch
    })
  })
}

/**
 * 格式化十六进制值
 */
export function formatHex(value: string): string {
  if (!value || value === 'N/A') return value

  // 统一为 0x 格式
  if (value.startsWith('0hex')) {
    return '0x' + value.slice(4)
  }
  if (value.startsWith('0bin')) {
    // 二进制转十六进制
    const binary = value.slice(4)
    const decimal = parseInt(binary, 2)
    return '0x' + decimal.toString(16).toUpperCase().padStart(8, '0')
  }

  return value.toUpperCase()
}
```

- [ ] **Step 2: 创建表格组件**

```vue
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
        v-if="selectedRow"
        :solution="solutions[selectedRow.solutionId]"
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
```

- [ ] **Step 3: 提交更改**

```bash
git add frontend/src/utils/diffResults.ts frontend/src/components/differential/ResultsTable.vue
git commit -m "feat: add ResultsTable component with pagination

- Implement flattenSolutions utility
- Display diff paths in paginated table
- Support hex format conversion
- Add row click to show detail dialog"
```

---

## Task 4: 实现详情卡片 PathDetailCard.vue

**Files:**
- Create: `frontend/src/components/differential/PathDetailCard.vue`

**Purpose:** 展示单条差分路径的完整信息，支持折叠、复制、导出

- [ ] **Step 1: 创建详情卡片组件**

```vue
<!-- frontend/src/components/differential/PathDetailCard.vue -->
<template>
  <el-card class="path-detail-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <span class="path-title">差分路径 #{{ pathIndex }}</span>
        <el-tag v-if="weight" type="success" size="small">
          权重: {{ weightInt }}
        </el-tag>
      </div>
    </template>

    <div class="rounds-container">
      <el-collapse v-model="activeRounds">
        <el-collapse-item
          v-for="(roundData, roundNum) in rounds"
          :key="roundNum"
          :name="parseInt(roundNum)"
        >
          <template #title>
            <span class="round-title">Round {{ roundNum }}</span>
          </template>

          <el-row :gutter="12">
            <el-col
              v-for="(branchData, branchNum) in roundData.branches"
              :key="branchNum"
              :span="12"
            >
              <div class="branch-item">
                <div class="branch-header">
                  <span class="branch-label">分支 {{ branchNum }}</span>
                </div>
                <div class="branch-content">
                  <div class="io-item">
                    <span class="label">输入:</span>
                    <code class="value">{{ formatHex(branchData.input) }}</code>
                  </div>
                  <div class="io-item">
                    <span class="label">输出:</span>
                    <code class="value">{{ formatHex(branchData.output) }}</code>
                  </div>
                </div>
              </div>
            </el-col>
          </el-row>
        </el-collapse-item>
      </el-collapse>
    </div>

    <template #footer>
      <div class="card-footer">
        <el-button size="small" @click="copyPath">
          <el-icon><CopyDocument /></el-icon>
          复制路径
        </el-button>
        <el-button size="small" @click="exportPath">
          <el-icon><Download /></el-icon>
          导出 JSON
        </el-button>
      </div>
    </template>
  </el-card>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { CopyDocument, Download } from '@element-plus/icons-vue'
import { extractVariables, formatHex } from '@/utils/diffResults'

interface Props {
  solution: Record<string, string>
  pathIndex: number
}

const props = defineProps<Props>()

// State
const activeRounds = ref([1]) // 默认展开第一轮

// Computed
const rounds = computed(() => {
  return extractVariables(props.solution)
})

const weight = computed(() => {
  return props.solution.total_weight || '0x0000'
})

const weightInt = computed(() => {
  return parseInt(weight.value, 16)
})

// Methods
const copyPath = async () => {
  try {
    const text = JSON.stringify(props.solution, null, 2)
    await navigator.clipboard.writeText(text)
    ElMessage.success('路径已复制到剪贴板')
  } catch (error) {
    ElMessage.error('复制失败')
  }
}

const exportPath = () => {
  const data = JSON.stringify(props.solution, null, 2)
  const blob = new Blob([data], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `diff_path_${props.pathIndex}.json`
  a.click()
  URL.revokeObjectURL(url)
  ElMessage.success('导出成功')
}
</script>

<style scoped lang="scss">
.path-detail-card {
  margin: 16px 0;

  .card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;

    .path-title {
      font-size: 16px;
      font-weight: 600;
    }
  }

  .round-title {
    font-weight: 500;
    color: var(--el-color-primary);
  }

  .branch-item {
    padding: 12px;
    background: var(--el-fill-color-light);
    border-radius: 4px;
    margin-bottom: 8px;

    .branch-label {
      font-weight: 600;
      color: var(--el-color-primary);
      margin-bottom: 8px;
      display: block;
    }

    .io-item {
      margin: 8px 0;

      .label {
        display: inline-block;
        width: 40px;
        font-size: 12px;
        color: var(--el-text-color-secondary);
      }

      .value {
        font-family: 'Courier New', monospace;
        background: var(--el-fill-color);
        padding: 2px 6px;
        border-radius: 3px;
        font-size: 13px;
      }
    }
  }

  .card-footer {
    display: flex;
    gap: 8px;
  }
}
</style>
```

- [ ] **Step 2: 提交更改**

```bash
git add frontend/src/components/differential/PathDetailCard.vue
git commit -m "feat: add PathDetailCard component

- Display full path details with collapsible rounds
- Support copy to clipboard
- Export as JSON file
- Format hex values consistently"
```

---

## Task 5: 实现统计图表 StatisticsChart.vue

**Files:**
- Create: `frontend/src/components/differential/StatisticsChart.vue`

**Purpose:** 展示统计卡片和权重分布直方图

- [ ] **Step 1: 安装 ECharts（如果未安装）**

```bash
cd frontend
npm list echarts || npm install echarts
```

- [ ] **Step 2: 创建统计图表组件**

```vue
<!-- frontend/src/components/differential/StatisticsChart.vue -->
<template>
  <div class="statistics-chart">
    <!-- 统计卡片 -->
    <el-row :gutter="16" class="stats-cards">
      <el-col :span="8">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-content">
            <div class="stat-icon">
              <el-icon :size="32" color="#409EFF"><DataLine /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ totalPaths }}</div>
              <div class="stat-label">路径总数</div>
            </div>
          </div>
        </el-card>
      </el-col>

      <el-col :span="8">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-content">
            <div class="stat-icon">
              <el-icon :size="32" color="#67C23A"><TrendCharts /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ optimalWeight }}</div>
              <div class="stat-label">最优权重</div>
            </div>
          </div>
        </el-card>
      </el-col>

      <el-col :span="8">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-content">
            <div class="stat-icon">
              <el-icon :size="32" color="#E6A23C"><Odometer /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">2^-{{ minProbability }}</div>
              <div class="stat-label">最大概率</div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 权重分布直方图 -->
    <el-card shadow="never" class="chart-card">
      <template #header>
        <span>权重分布</span>
      </template>
      <div ref="chartContainer" class="chart-container" style="height: 300px;"></div>
    </el-card>

    <!-- 引擎信息 -->
    <div class="engine-info">
      <el-tag type="info" size="small">
        引擎: {{ engine }}
      </el-tag>
      <el-tag type="info" size="small">
        执行时间: {{ executionTime.toFixed(2) }}s
      </el-tag>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import * as echarts from 'echarts'
import { DataLine, TrendCharts, Odometer } from '@element-plus/icons-vue'

interface Props {
  solutions: Array<Record<string, string>>
  executionTime: number
  engine: string
}

const props = defineProps<Props>()

// Refs
const chartContainer = ref<HTMLElement>()
let chartInstance: echarts.ECharts | null = null

// Computed
const totalPaths = computed(() => props.solutions.length)

const optimalWeight = computed(() => {
  if (!props.solutions.length) return 0
  const weights = props.solutions
    .map(s => parseInt(s.total_weight || '0', 16))
    .filter(w => w > 0)
  return weights.length ? Math.min(...weights) : 0
})

const minProbability = computed(() => {
  return optimalWeight.value
})

const weightDistribution = computed(() => {
  const distribution: Record<number, number> = {}

  props.solutions.forEach(s => {
    const weight = parseInt(s.total_weight || '0', 16)
    distribution[weight] = (distribution[weight] || 0) + 1
  })

  const weights = Object.keys(distribution).map(Number).sort((a, b) => a - b)
  const counts = weights.map(w => distribution[w])

  return { weights, counts }
})

// Methods
const initChart = () => {
  if (!chartContainer.value) return

  chartInstance = echarts.init(chartContainer.value)

  const option = {
    tooltip: {
      trigger: 'axis',
      formatter: '权重: {b}<br/>数量: {c}'
    },
    xAxis: {
      type: 'category',
      name: '权重',
      data: weightDistribution.value.weights.map(String)
    },
    yAxis: {
      type: 'value',
      name: '路径数量'
    },
    series: [{
      type: 'bar',
      data: weightDistribution.value.counts,
      itemStyle: {
        color: '#409EFF'
      }
    }]
  }

  chartInstance.setOption(option)
}

// Lifecycle
onMounted(() => {
  initChart()
})

watch(() => props.solutions, () => {
  if (chartInstance) {
    initChart()
  }
}, { deep: true })
</script>

<style scoped lang="scss">
.statistics-chart {
  .stats-cards {
    margin-bottom: 16px;
  }

  .stat-card {
    .stat-content {
      display: flex;
      align-items: center;
      padding: 8px;

      .stat-icon {
        margin-right: 12px;
      }

      .stat-info {
        .stat-value {
          font-size: 24px;
          font-weight: 600;
          color: var(--el-text-color-primary);
        }

        .stat-label {
          font-size: 12px;
          color: var(--el-text-color-secondary);
          margin-top: 4px;
        }
      }
    }
  }

  .chart-card {
    margin-bottom: 16px;
  }

  .engine-info {
    display: flex;
    gap: 8px;
  }
}
</style>
```

- [ ] **Step 3: 提交更改**

```bash
git add frontend/src/components/differential/StatisticsChart.vue
git commit -m "feat: add StatisticsChart component

- Display summary cards (paths, weight, probability)
- Show weight distribution histogram
- Use ECharts for visualization
- Update on data changes"
```

---

## Task 6: 实现侧边面板 ResultsDrawer.vue

**Files:**
- Create: `frontend/src/layout/ResultsDrawer.vue`
- Modify: `frontend/src/layout/WorkbenchSidebar.vue`
- Modify: `frontend/src/api/analyze/diff.ts`

**Purpose:** 包装 ResultsPanel，自动响应分析完成打开面板

- [ ] **Step 1: 创建侧边面板组件**

```vue
<!-- frontend/src/layout/ResultsDrawer.vue -->
<template>
  <el-drawer
    v-model="visible"
    title="差分分析结果"
    direction="rtl"
    size="45%"
    append-to-body
  >
    <template #header>
      <div class="drawer-header">
        <span class="title">差分分析结果</span>
        <el-button
          type="primary"
          size="small"
          @click="openHistoryPage"
        >
          <el-icon><FolderOpened /></el-icon>
          查看历史记录
        </el-button>
      </div>
    </template>

    <ResultsPanel
      v-if="resultsStore.currentResult"
      :data="resultsStore.currentResult"
      :compact="true"
    />

    <el-empty
      v-else
      description="暂无分析结果"
      :image-size="100"
    />
  </el-drawer>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { FolderOpened } from '@element-plus/icons-vue'
import { useResultsStore } from '@/stores/useResultsStore'
import ResultsPanel from '@/components/differential/ResultsPanel.vue'

const router = useRouter()
const resultsStore = useResultsStore()

const visible = ref(false)

// 监听结果变化，自动打开
watch(() => resultsStore.currentResult, (newResult) => {
  if (newResult && newResult.data?.solve_status === 'sat') {
    visible.value = true
  }
})

const openHistoryPage = () => {
  router.push('/results')
  visible.value = false
}
</script>

<style scoped lang="scss">
.drawer-header {
  display: flex;
  justify-content: space-between;
  align-items: center;

  .title {
    font-size: 18px;
    font-weight: 600;
  }
}
</style>
```

- [ ] **Step 2: 在 WorkbenchSidebar 中引入**

```vue
<!-- frontend/src/layout/WorkbenchSidebar.vue -->
<!-- 在 template 末尾添加 -->
<ResultsDrawer />

<!-- 在 script 中导入 -->
<script setup lang="ts">
import ResultsDrawer from './ResultsDrawer.vue'
// ... 其他导入
</script>
```

- [ ] **Step 3: 在 diff.ts 中集成结果存储**

```typescript
// frontend/src/api/analyze/diff.ts
import { useResultsStore } from '@/stores/useResultsStore'

export const useDiffAnalysisService = () => {
    const { exportGraph } = useExportGraph()
    const analysisStore = useAnalysisStore()
    const resultsStore = useResultsStore() // 新增

    const startDifferentialAnalysis = async (mode: 'auto' | 'fixed') => {
        // ... 前面的代码

        try {
            const { data } = await apiClient.post('/analyze/differential', payload)

            // 🔴 新增：保存到结果 store
            resultsStore.setCurrentResult(data)

            // ... 后面的通知代码
        }
        // ... 错误处理
    }
}
```

- [ ] **Step 4: 提交更改**

```bash
git add frontend/src/layout/ResultsDrawer.vue frontend/src/layout/WorkbenchSidebar.vue frontend/src/api/analyze/diff.ts
git commit -m "feat: add ResultsDrawer sidebar panel

- Auto-open on successful analysis
- Display current result in compact mode
- Add link to history page
- Integrate with diff.ts to save results"
```

---

## Task 7: 添加路由和历史页面

**Files:**
- Modify: `frontend/src/router/index.ts`
- Create: `frontend/src/views/ResultsHistory.vue`
- Create: `frontend/src/components/differential/ResultsCompare.vue`

**Purpose:** 添加历史记录页面路由和实现

- [ ] **Step 1: 更新路由配置**

```typescript
// frontend/src/router/index.ts
{
  path: '/',
  component: () => import('@/layout/WorkbenchSidebar.vue'),
  children: [
    // ... 现有路由
    {
      path: 'results',
      name: 'ResultsHistory',
      component: () => import('@/views/ResultsHistory.vue'),
      meta: { title: '分析结果历史' }
    }
  ]
}
```

- [ ] **Step 2: 创建历史页面**

```vue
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

      <el-table-column prop="rounds" label="轮数" width="80" />

      <el-table-column prop="status" label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="getStatusType(row.status)">
            {{ row.status }}
          </el-tag>
        </template>
      </el-table-column>

      <el-table-column prop="paths_count" label="路径数" width="100" />

      <el-table-column prop="execution_time" label="耗时" width="100">
        <template #default="{ row }">
          {{ row.execution_time.toFixed(2) }}s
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
      width="60%"
      append-to-body
    >
      <ResultsPanel :data="detailData" />
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { ElMessageBox, ElMessage } from 'element-plus'
import { Search, Delete, ScaleToOriginal } from '@element-plus/icons-vue'
import { useResultsStore, type ResultsHistory } from '@/stores/useResultsStore'
import ResultsPanel from '@/components/differential/ResultsPanel.vue'
import ResultsCompare from '@/components/differential/ResultsCompare.vue'

const resultsStore = useResultsStore()

// State
const searchKeyword = ref('')
const statusFilter = ref('')
const selectedResults = ref<ResultsHistory[]>([])
const showCompareDialog = ref(false)
const showDetailDialog = ref(false)
const detailData = ref<any>(null)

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
  return new Date(date).toLocaleString('zh-CN')
}

const getStatusType = (status: string) => {
  if (status === 'sat') return 'success'
  if (status === 'unsat') return 'warning'
  if (status === 'timeout') return 'danger'
  return 'info'
}

const handleSelectionChange = (selection: ResultsHistory[]) => {
  selectedResults.value = selection
}

const viewDetail = (row: ResultsHistory) => {
  detailData.value = row.data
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
    resultsStore.deleteResult(row.id)
    ElMessage.success('删除成功')
  } catch {
    // 用户取消
  }
}

const handleClearHistory = async () => {
  try {
    await ElMessageBox.confirm(
      '确定清空所有历史记录吗？此操作不可恢复。',
      '确认清空',
      { type: 'warning' }
    )
    resultsStore.clearHistory()
    ElMessage.success('历史已清空')
  } catch {
    // 用户取消
  }
}
</script>

<style scoped lang="scss">
.results-history-page {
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
```

- [ ] **Step 3: 创建结果对比组件**

```vue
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
```

- [ ] **Step 4: 在导航菜单中添加入口**

```vue
<!-- frontend/src/layout/WorkbenchSidebar.vue -->
<!-- 在 nav-menu 中添加 -->
<router-link to="/results" class="nav-item" active-class="is-active">
  <el-icon><DocumentCopy /></el-icon>
  <span>结果历史</span>
  <div class="active-indicator"></div>
</router-link>
```

- [ ] **Step 5: 提交更改**

```bash
git add frontend/src/router/index.ts frontend/src/views/ResultsHistory.vue frontend/src/components/differential/ResultsCompare.vue frontend/src/layout/WorkbenchSidebar.vue
git commit -m "feat: add results history page and routing

- Create ResultsHistory page with filtering
- Add selection and compare functionality
- Support delete and export actions
- Add navigation menu entry
- Implement ResultsCompare component"
```

---

## Task 8: 最终测试和文档

**Files:**
- Test: Manual testing
- Docs: Update README if needed

**Purpose:** 确保所有功能正常工作

- [ ] **Step 1: 启动开发服务器测试**

```bash
cd frontend
npm run dev
```

- [ ] **Step 2: 功能测试清单**

测试以下功能：
1. ✅ 执行差分分析，侧边面板自动打开
2. ✅ 查看基础信息、差分路径表格、统计图表
3. ✅ 点击表格行打开详情卡片
4. ✅ 复制路径、导出 JSON 功能
5. ✅ 点击"查看历史记录"跳转到历史页面
6. ✅ 历史页面搜索、筛选、删除功能
7. ✅ 选择多条记录进行对比
8. ✅ 刷新页面后历史记录仍然存在

- [ ] **Step 3: 最终提交**

```bash
git add .
git commit -m "feat: complete differential analysis results display system

- ResultsPanel: Core display component
- ResultsTable: Paginated table with details
- PathDetailCard: Collapsible round details
- StatisticsChart: Summary cards and histogram
- ResultsDrawer: Auto-open sidebar panel
- ResultsHistory: History management page
- ResultsCompare: Side-by-side comparison

Features:
- Auto-open on successful analysis
- History persistence with localStorage
- Search and filter functionality
- Copy and export capabilities
- Comparison between results"
```

---

## 实现优先级说明

### P0（必须）✅
- Task 1-3: Store, ResultsPanel, ResultsTable
- Task 6: ResultsDrawer（集成）

### P1（重要）✅
- Task 4: PathDetailCard
- Task 5: StatisticsChart
- Task 7: 历史页面和路由

### P2（可选）
- 高级筛选（日期范围）
- 更复杂的对比功能
- PDF 导出

---

## 自我审查

**✅ Spec 覆盖检查：**
- 基础信息展示：Task 2, 3
- 差分路径表格：Task 3
- 详情卡片：Task 4
- 统计图表：Task 5
- 侧边面板：Task 6
- 历史记录管理：Task 7
- 结果对比：Task 7

**✅ Placeholder 检查：**
- 无 TBD 或 TODO
- 所有代码完整

**✅ 类型一致性：**
- AnalysisResult 类型定义一致
- 组件 Props 类型匹配

---

**计划完成并保存到:** `docs/superpowers/plans/2026-08-04-differential-results-display.md`