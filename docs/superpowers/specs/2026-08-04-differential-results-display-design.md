# 差分分析结果展示页面设计文档

**日期**: 2026-08-04
**模块**: 前端结果展示系统
**作者**: Claude

---

## 1. 概述

### 1.1 目标
设计并实现一个差分分析结果展示系统，支持：
- 实时查看当前分析结果（侧边面板）
- 浏览历史分析记录（独立页面）
- 对比多次分析结果

### 1.2 背景
当前系统只通过简单的 ElNotification 显示分析完成，缺少详细的结果展示和管理功能。用户无法：
- 查看详细的差分路径信息
- 管理历史分析结果
- 对比不同分析的结果

### 1.3 数据结构

后端返回的数据结构：
```typescript
interface AnalysisResult {
  task_id: string
  status: 'success' | 'error'
  domain: 'differential'
  task_type: 'diff_auto_search'
  execution_time: number

  data: {
    solve_status: 'sat' | 'unsat' | 'timeout'
    solutions: Array<Record<string, string>>  // 差分路径
    cvc_code: string
    engine: 'stp' | 'milp'
    file_path: string
    weight_count: number
  }
}
```

---

## 2. 整体架构

### 2.1 组件结构

```
frontend/src/
├── components/
│   └── differential/
│       ├── ResultsPanel.vue          # 核心展示组件
│       ├── ResultsTable.vue          # 表格组件
│       ├── PathDetailCard.vue        # 路径详情卡片
│       └── StatisticsChart.vue       # 统计图表
├── layout/
│   └── ResultsDrawer.vue             # 侧边面板（包装器）
└── views/
    └── ResultsHistory.vue            # 独立历史页面
```

### 2.2 路由配置

```typescript
// router/index.ts
{
  path: '/results',
  name: 'ResultsHistory',
  component: () => import('@/views/ResultsHistory.vue'),
  meta: { title: '分析结果历史' }
}
```

### 2.3 状态管理

```typescript
// stores/useResultsStore.ts
interface ResultsState {
  currentResult: AnalysisResult | null      // 当前分析结果
  historyResults: ResultsHistory[]           // 历史记录列表
  selectedResults: ResultsHistory[]          // 选中的结果（用于对比）
  filters: {                                 // 筛选条件
    algorithm: string
    status: string
    dateRange: Date[]
  }
}

interface ResultsHistory {
  id: string
  timestamp: Date
  algorithm: string
  rounds: number
  status: 'sat' | 'unsat' | 'timeout'
  paths_count: number
  execution_time: number
  data: AnalysisResult
}
```

---

## 3. 核心组件设计

### 3.1 ResultsPanel.vue

**职责**：纯展示组件，接收数据渲染结果

**Props**：
```typescript
interface ResultsPanelProps {
  data: AnalysisResult | null
  compact?: boolean  // 紧凑模式（用于侧边面板）
}
```

**布局结构**：
```
┌─────────────────────────────────────┐
│ 基础信息区                           │
│ 算法 | 状态 | 耗时 | 引擎            │
├─────────────────────────────────────┤
│ 差分路径表格                         │
│ # | 轮数 | 分支 | 输入 | 输出 | 权重 │
│ ─────────────────────────────────── │
│ 1 | R1   | B1   | ...  | ...  | ... │
│   └─ 展开详情卡片                    │
├─────────────────────────────────────┤
│ 统计信息                             │
│ ┌────┐ ┌────┐ ┌────┐               │
│ │路径│ │权重│ │概率│               │
│ │总数│ │最优│ │最大│               │
│ └────┘ └────┘ └────┘               │
│ 权重分布直方图                       │
└─────────────────────────────────────┘
```

### 3.2 ResultsTable.vue

**职责**：表格展示多条差分路径

**表格列**：
```typescript
[
  { prop: 'index', label: '#', width: 50 },
  { prop: 'round', label: '轮数', width: 80 },
  { prop: 'branch', label: '分支', width: 80 },
  { prop: 'input', label: '输入差分', width: 150 },
  { prop: 'output', label: '输出差分', width: 150 },
  { prop: 'weight', label: '权重', width: 100 },
  { prop: 'actions', label: '操作', width: 100 }
]
```

**交互功能**：
1. 分页：每页 10 条，支持快速跳转
2. 行展开：点击行展开详情卡片
3. 操作按钮：复制路径、查看详情、导出

**数据转换**：
```typescript
// 将 solutions 扁平化为表格行
function flattenSolutions(solutions: Solution[]) {
  return solutions.flatMap((sol, solIndex) => {
    const rounds = extractRounds(sol)  // 提取轮次

    return rounds.flatMap((round, roundIndex) => {
      return round.branches.map((branch, branchIndex) => ({
        index: `${solIndex + 1}-${roundIndex + 1}-${branchIndex + 1}`,
        solutionId: solIndex,
        round: roundIndex + 1,
        branch: branchIndex + 1,
        input: branch.input,
        output: branch.output,
        weight: sol.total_weight
      }))
    })
  })
}
```

### 3.3 PathDetailCard.vue

**职责**：展示单条差分路径的完整信息

**布局**：
```
┌─────────────────────────────────────┐
│ 差分路径 #1           权重: 128     │
├─────────────────────────────────────┤
│ ▼ Round 1                           │
│   ┌──────────┐  ┌──────────┐       │
│   │分支 1     │  │分支 2     │       │
│   │输入: ... │  │输入: ... │       │
│   │输出: ... │  │输出: ... │       │
│   └──────────┘  └──────────┘       │
│ ▶ Round 2 (折叠)                    │
│ ▶ Round 3 (折叠)                    │
├─────────────────────────────────────┤
│ [复制路径] [导出]                    │
└─────────────────────────────────────┘
```

**功能**：
1. 折叠/展开：按轮次折叠，默认展开第一轮
2. 复制路径：格式化为可读文本，复制到剪贴板
3. 导出路径：导出为 JSON 格式

### 3.4 StatisticsChart.vue

**职责**：展示统计信息和权重分布

**统计卡片**：
- 路径总数
- 最优权重
- 最大概率（2^-n）

**权重分布直方图**：
使用 ECharts 绘制，X 轴为权重，Y 轴为路径数量。

---

## 4. 侧边面板设计

### 4.1 ResultsDrawer.vue

**职责**：包装 ResultsPanel，管理显示状态

**功能**：
1. 自动打开：分析完成且 solve_status 为 'sat' 时自动打开
2. 手动控制：支持用户手动关闭
3. 跳转历史：提供按钮跳转到历史记录页面

**触发逻辑**：
```typescript
// 监听结果变化
watch(currentResult, (newResult) => {
  if (newResult && newResult.data?.solve_status === 'sat') {
    visible.value = true  // 自动打开面板
  }
})
```

**使用位置**：
```vue
<!-- WorkbenchSidebar.vue -->
<ResultsDrawer />
```

---

## 5. 独立历史页面设计

### 5.1 ResultsHistory.vue

**页面布局**：
```
┌─────────────────────────────────────────────┐
│ 工具栏                                       │
│ [搜索框] [状态筛选] [日期范围]               │
│ [对比选中(2)] [清空历史]                     │
├─────────────────────────────────────────────┤
│ 历史记录表格                                 │
│ ☐ | 时间 | 算法 | 轮数 | 状态 | 路径数 | 操作│
│ ☑ | 17:30 | Ballet | 5 | SAT | 10 | 查看...│
│ ☑ | 17:25 | LEA | 4 | SAT | 5 | 查看...    │
│ ☐ | 17:20 | Ballet | 5 | UNSAT | 0 | 删除  │
└─────────────────────────────────────────────┘
```

**搜索筛选功能**：
1. 按算法名称搜索
2. 按状态筛选（SAT/UNSAT/TIMEOUT）
3. 按日期范围筛选

**历史记录管理**：
1. 自动保存每次分析结果到 localStorage
2. 支持删除单条记录
3. 支持清空所有历史

**结果对比功能**：
1. 表格多选（至少选 2 条）
2. 点击"对比选中"打开对比对话框
3. 并排展示两条结果的差分路径
4. 高亮差异部分

---

## 6. 数据持久化

### 6.1 存储方式

使用 localStorage 持久化历史记录：

```typescript
const STORAGE_KEY = 'crypto_analysis_results'

// 保存
saveToLocalStorage() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(this.historyResults))
}

// 加载
loadFromLocalStorage() {
  const data = localStorage.getItem(STORAGE_KEY)
  this.historyResults = data ? JSON.parse(data) : []
}
```

### 6.2 存储限制

- localStorage 限制约 5MB
- 每条记录约 10-50KB（取决于差分路径数量）
- 建议最多保存 100 条历史记录
- 超过限制时删除最旧的记录

---

## 7. 错误处理

### 7.1 无结果状态

当 `data` 为 null 或 `solve_status` 为 'unsat' 时：
- 显示空状态提示
- 侧边面板不自动打开
- 历史记录仍会保存（标记为 UNSAT）

### 7.2 数据格式异常

处理数据缺失或格式错误：
- 使用可选链操作符 `?.` 安全访问
- 提供默认值避免渲染错误
- 显示友好的错误提示

---

## 8. 性能优化

### 8.1 大数据量处理

当路径数量超过 100 条时：
- 使用虚拟滚动（el-table 的虚拟滚动特性）
- 分页展示，每页 10 条
- 延迟加载详情卡片

### 8.2 组件懒加载

```typescript
// 路由懒加载
component: () => import('@/views/ResultsHistory.vue')

// 对话框懒加载
const ResultsCompare = defineAsyncComponent(() =>
  import('@/components/differential/ResultsCompare.vue')
)
```

---

## 9. 视觉设计

### 9.1 配色方案

遵循 Element Plus 默认主题：
- 主色：#409EFF（蓝色）
- 成功：#67C23A（绿色）- SAT 状态
- 警告：#E6A23C（橙色）- UNSAT 状态
- 错误：#F56C6C（红色）- TIMEOUT 状态

### 9.2 响应式布局

- 侧边面板：固定宽度 45%
- 独立页面：响应式，适配不同屏幕
- 移动端：表格横向滚动，详情全屏显示

---

## 10. 测试计划

### 10.1 单元测试

- 数据转换函数（flattenSolutions）
- 权重分布计算
- 日期格式化

### 10.2 集成测试

- 分析完成自动打开面板
- 历史记录保存和加载
- 结果对比功能

### 10.3 E2E 测试

- 完整流程：分析 → 查看结果 → 保存历史 → 对比结果

---

## 11. 实现优先级

### P0（必须实现）
1. ResultsPanel.vue - 核心展示组件
2. ResultsTable.vue - 表格组件
3. ResultsDrawer.vue - 侧边面板
4. 基础信息展示

### P1（重要）
1. PathDetailCard.vue - 详情卡片
2. StatisticsChart.vue - 统计图表
3. ResultsHistory.vue - 独立页面
4. 历史记录管理

### P2（可选）
1. 结果对比功能
2. 搜索筛选
3. 权重分布直方图
4. 导出功能

---

## 12. 后续扩展

### 12.1 短期（1-2 周）
- 添加结果收藏功能
- 支持导出 PDF 报告
- 添加结果分享链接

### 12.2 中期（1-2 月）
- 集成到数据库（替代 localStorage）
- 支持结果标注和备注
- 添加结果分析建议

### 12.3 长期（3-6 月）
- AI 辅助分析结果
- 自动生成分析报告
- 结果可视化增强（3D 图表）

---

## 附录 A：技术栈

- **框架**: Vue 3 + TypeScript
- **UI 库**: Element Plus
- **图表库**: ECharts
- **状态管理**: Pinia
- **路由**: Vue Router
- **样式**: SCSS

---

## 附录 B：相关文件

- 前端 API：`frontend/src/api/analyze/diff.ts`
- 后端路由：`backend/app/api/diff_router.py`
- 数据结构：`backend/app/schemas/analysis_schema.py`

---

**文档版本**: 1.0
**最后更新**: 2026-08-04