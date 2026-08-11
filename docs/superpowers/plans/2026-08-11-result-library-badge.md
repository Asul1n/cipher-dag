# 分析结果与轮函数库结合 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让分析结果带上它对应的轮函数上下文（名称/分支数×比特数/标签），用可点击徽标展示，并关联轮函数库（详情弹窗、加载、编辑、未入库保存）。

**Architecture:** `AnalysisResult` 增加 `roundFunction` 上下文字段；轮函数库 store 增加 `activeEntry` 状态，从库加载/保存时设置、清空画布时清除；`setCurrentResult` 作为唯一挂载点，导出当前画布并与库条目做结构对比算出 `modified`。新增 `RoundFunctionBadge`（自带详情弹窗）集成到结果抽屉两个面板和历史页。

**Tech Stack:** Vue 3 + Pinia + Element Plus + Vitest（纯函数 TDD）。

---

## 文件结构

```
前端（新增）
  frontend/src/components/roundfunc/RoundFunctionBadge.vue       徽标组件（自带详情弹窗）
  frontend/src/components/roundfunc/RoundFunctionDetailDialog.vue 详情弹窗

前端（修改）
  frontend/src/types/roundfunc.ts                                + RoundFunctionResultContext 类型
  frontend/src/utils/roundfuncGraph.ts                           + compareRoundFunctionStructures / buildResultContext / prepareSaveForm
  frontend/src/utils/roundfuncGraph.test.ts                      + 上述纯函数测试
  frontend/src/stores/useRoundFunctionStore.ts                   + activeEntry + setActiveEntry
  frontend/src/stores/useRoundFunctionStore.test.ts              + activeEntry 测试
  frontend/src/stores/useResultsStore.ts                         AnalysisResult + roundFunction，setCurrentResult 挂载
  frontend/src/stores/useResultsStore.test.ts                    （新建）setCurrentResult 挂载测试
  frontend/src/layout/canvas/PropertyPanel.vue                   加载/保存/清空时设置或清除 activeEntry
  frontend/src/components/linear/LinearResultPanel.vue           + 徽标
  frontend/src/components/differential/ResultsPanel.vue          + 徽标
  frontend/src/views/ResultsHistory.vue                          + 徽标列
```

---

## Task 1: 类型 + 结构对比 + 结果上下文构建（纯函数）

**Files:**
- Modify: `frontend/src/types/roundfunc.ts`
- Modify: `frontend/src/utils/roundfuncGraph.ts`
- Modify: `frontend/src/utils/roundfuncGraph.test.ts`

- [ ] **Step 1: 写失败测试**

在 `frontend/src/utils/roundfuncGraph.test.ts` 顶部 import 追加 `compareRoundFunctionStructures`、`buildResultContext`，末尾追加：

```ts
import {
  inferBranchNum,
  inferBitwidth,
  convertLegacySnapshotToEntry,
  collectLegacySnapshots,
  compareRoundFunctionStructures,
  buildResultContext,
} from './roundfuncGraph'
import type { RoundFunctionEntry } from '@/types/roundfunc'

const g = (nodes: any[], edges: any[] = []): CanonicalRoundFunction => ({ version: 1, nodes, edges })
const n = (id: string, type = 'xor', extra: any = {}) => ({ id, name: id, type, x: 1, y: 2, props: { bitwidth: 8, ...extra } })
const e = (source: string, sourcePort = 'out', target: string, targetPort = 'in') => ({ source, sourcePort, target, targetPort })

describe('compareRoundFunctionStructures', () => {
  it('returns true for identical structures', () => {
    const a = g([n('a'), n('b')], [e('a', 'out', 'b', 'in')])
    const b = g([n('b'), n('a')], [e('a', 'out', 'b', 'in')])  // 节点顺序无关
    expect(compareRoundFunctionStructures(a, b)).toBe(true)
  })

  it('returns true when only positions differ', () => {
    const a = g([n('a')])
    const b = g([{ ...n('a'), x: 999, y: 999 }])
    expect(compareRoundFunctionStructures(a, b)).toBe(true)
  })

  it('returns false when a parameter changes', () => {
    const a = g([n('a')])
    const b = g([n('a', 'xor', { bitwidth: 16 })])
    expect(compareRoundFunctionStructures(a, b)).toBe(false)
  })

  it('returns false when a node is added/removed', () => {
    const a = g([n('a')])
    const b = g([n('a'), n('c')])
    expect(compareRoundFunctionStructures(a, b)).toBe(false)
  })

  it('returns false when edges differ', () => {
    const a = g([n('a'), n('b')], [e('a', 'out', 'b', 'in')])
    const b = g([n('a'), n('b')], [e('a', 'out', 'b', 'in'), e('b', 'out', 'a', 'in')])
    expect(compareRoundFunctionStructures(a, b)).toBe(false)
  })
})

describe('buildResultContext', () => {
  const entry: RoundFunctionEntry = {
    id: 'e1', name: 'SPECK', branchNum: 2, bitwidth: 32, tags: ['ARX', 'SPECK'],
    isPreset: true, source: 'preset',
    graph: g([n('x'), n('y')]),
  }

  it('builds associated context with modified=false when canvas matches entry', () => {
    const ctx = buildResultContext(entry, entry.graph, 'X')
    expect(ctx.entryId).toBe('e1')
    expect(ctx.name).toBe('SPECK')
    expect(ctx.branchNum).toBe(2)
    expect(ctx.source).toBe('preset')
    expect(ctx.modified).toBe(false)
  })

  it('marks modified when canvas diverges from entry', () => {
    const ctx = buildResultContext(entry, g([n('x'), n('y'), n('z')]), 'X')
    expect(ctx.modified).toBe(true)
  })

  it('does not mark modified when canvas is empty/unavailable (conservative)', () => {
    const ctx = buildResultContext(entry, g([]), 'X')
    expect(ctx.modified).toBe(false)
  })

  it('builds unregistered context (source none) from canvas inference', () => {
    const ctx = buildResultContext(null, g([n('p', 'plain-var', { mode: 'input', bitwidth: 8 }), n('p2', 'plain-var', { mode: 'input', bitwidth: 8 })]), 'LEA')
    expect(ctx.source).toBe('none')
    expect(ctx.entryId).toBeUndefined()
    expect(ctx.branchNum).toBe(2)
    expect(ctx.bitwidth).toBe(8)
    expect(ctx.name).toBe('LEA')
    expect(ctx.modified).toBe(false)
  })
})
```

- [ ] **Step 2: 运行确认失败**

Run: `cd frontend && npx vitest run src/utils/roundfuncGraph.test.ts`
Expected: FAIL（`compareRoundFunctionStructures` 未导出）

- [ ] **Step 3: 写实现**

在 `frontend/src/types/roundfunc.ts` 末尾追加：

```ts
/** 结果里携带的轮函数上下文 */
export interface RoundFunctionResultContext {
  entryId?: string
  name: string
  branchNum: number
  bitwidth: number
  tags: string[]
  source: 'preset' | 'custom' | 'migrated' | 'none'
  modified: boolean
}
```

在 `frontend/src/utils/roundfuncGraph.ts` 顶部 import 追加类型：

```ts
import type {
  CanonicalEdge,
  CanonicalNode,
  CanonicalRoundFunction,
  RoundFunctionEntry,
  RoundFunctionResultContext,
} from '@/types/roundfunc'
```

在文件末尾追加三个导出：

```ts
/** 结构对比：返回 true 表示两图结构一致（忽略 x/y 位置） */
export function compareRoundFunctionStructures(
  a: CanonicalRoundFunction,
  b: CanonicalRoundFunction,
): boolean {
  if (a.nodes.length !== b.nodes.length) return false
  if (a.edges.length !== b.edges.length) return false

  const sigOf = (n: CanonicalNode) => {
    const props = Object.keys(n.props)
      .sort()
      .map((k) => `${k}=${JSON.stringify(n.props[k])}`)
      .join('|')
    return `${n.type}|${n.name}|${props}`
  }

  const aNodes = new Map(a.nodes.map((n) => [n.id, sigOf(n)]))
  const bNodes = new Map(b.nodes.map((n) => [n.id, sigOf(n)]))
  if (aNodes.size !== bNodes.size) return false
  for (const [id, sig] of aNodes) {
    if (bNodes.get(id) !== sig) return false
  }

  const edgeKey = (e: CanonicalEdge) =>
    [e.source, e.sourcePort, e.target, e.targetPort].join('|')
  const aEdges = a.edges.map(edgeKey).sort()
  const bEdges = b.edges.map(edgeKey).sort()
  return aEdges.every((key, i) => key === bEdges[i])
}

/** 构建结果携带的轮函数上下文 */
export function buildResultContext(
  activeEntry: RoundFunctionEntry | null,
  currentGraph: CanonicalRoundFunction,
  fallbackName: string,
): RoundFunctionResultContext {
  if (activeEntry) {
    const canvasReady = currentGraph.nodes.length > 0
    return {
      entryId: activeEntry.id,
      name: activeEntry.name,
      branchNum: activeEntry.branchNum,
      bitwidth: activeEntry.bitwidth,
      tags: [...activeEntry.tags],
      source: activeEntry.source,
      modified: canvasReady ? !compareRoundFunctionStructures(currentGraph, activeEntry.graph) : false,
    }
  }
  const branchNum = inferBranchNum(currentGraph.nodes)
  const bitwidth = inferBitwidth(currentGraph.nodes, 0)
  return {
    name: fallbackName || '未命名',
    branchNum,
    bitwidth,
    tags: [],
    source: 'none',
    modified: false,
  }
}

/** 保存弹窗预填表单（供 PropertyPanel 与详情弹窗复用） */
export function prepareSaveForm(canonical: CanonicalRoundFunction, defaultName: string) {
  const branchNum = inferBranchNum(canonical.nodes)
  const bitwidth = inferBitwidth(canonical.nodes, 8)
  return {
    name: defaultName,
    branchNum,
    bitwidth,
    tags: defaultTagsFor(branchNum, bitwidth, canonical.nodes),
  }
}
```

- [ ] **Step 4: 运行确认通过**

Run: `cd frontend && npx vitest run src/utils/roundfuncGraph.test.ts`
Expected: PASS（新增 9 个测试全过）

- [ ] **Step 5: 确认类型**

Run: `cd frontend && npm run type-check`
Expected: roundfuncGraph.ts / roundfuncGraph.test.ts 无新增错误

- [ ] **Step 6: 提交**

```bash
git add frontend/src/types/roundfunc.ts frontend/src/utils/roundfuncGraph.ts frontend/src/utils/roundfuncGraph.test.ts
git commit -m "feat(frontend): add structure compare and result context builders"
```

---

## Task 2: 轮函数库 store 增加 activeEntry

**Files:**
- Modify: `frontend/src/stores/useRoundFunctionStore.ts`
- Modify: `frontend/src/stores/useRoundFunctionStore.test.ts`

- [ ] **Step 1: 写失败测试**

在 `frontend/src/stores/useRoundFunctionStore.test.ts` 末尾追加：

```ts
describe('activeEntry', () => {
  it('starts null and can be set and cleared', () => {
    const store = useRoundFunctionStore()
    expect(store.activeEntry).toBeNull()

    const entry = {
      id: 'e1', name: 'SPECK', branchNum: 2, bitwidth: 32, tags: ['ARX'],
      isPreset: true, source: 'preset' as const,
      graph: { version: 1, nodes: [], edges: [] },
    }
    store.setActiveEntry(entry as any)
    expect(store.activeEntry?.id).toBe('e1')

    store.setActiveEntry(null)
    expect(store.activeEntry).toBeNull()
  })
})
```

- [ ] **Step 2: 运行确认失败**

Run: `cd frontend && npx vitest run src/stores/useRoundFunctionStore.test.ts`
Expected: FAIL（`activeEntry` 不存在）

- [ ] **Step 3: 写实现**

在 `frontend/src/stores/useRoundFunctionStore.ts` 的 `entries` 旁加状态，并在 `setActiveEntry` action，return 里暴露：

```ts
export const useRoundFunctionStore = defineStore('roundFunction', () => {
  const api = useRoundFuncApi()
  const entries = ref<RoundFunctionEntry[]>([])
  const loading = ref(false)
  const searchQuery = ref('')
  const activeTag = ref('')
  // 当前画布对应的库条目（null = 未入库/从零搭建）
  const activeEntry = ref<RoundFunctionEntry | null>(null)

  // ... 现有 allTags / filteredEntries / fetchAll / saveNew / updateEntry / removeEntry / migrate 不变 ...

  function setActiveEntry(entry: RoundFunctionEntry | null) {
    activeEntry.value = entry
  }

  return {
    entries, loading, searchQuery, activeTag, activeEntry,
    allTags, filteredEntries,
    fetchAll, saveNew, updateEntry, removeEntry, migrate, setActiveEntry,
  }
})
```

- [ ] **Step 4: 运行确认通过**

Run: `cd frontend && npx vitest run src/stores/useRoundFunctionStore.test.ts`
Expected: PASS（5 个测试全过）

- [ ] **Step 5: 提交**

```bash
git add frontend/src/stores/useRoundFunctionStore.ts frontend/src/stores/useRoundFunctionStore.test.ts
git commit -m "feat(frontend): add activeEntry state to round function store"
```

---

## Task 3: 结果 store 挂载轮函数上下文

**Files:**
- Modify: `frontend/src/stores/useResultsStore.ts`
- Create: `frontend/src/stores/useResultsStore.test.ts`

- [ ] **Step 1: 写失败测试**

创建 `frontend/src/stores/useResultsStore.test.ts`：

```ts
import { describe, it, expect, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useResultsStore, type AnalysisResult } from './useResultsStore'
import { useRoundFunctionStore } from './useRoundFunctionStore'

const baseResult: AnalysisResult = {
  task_id: 't1',
  status: 'success',
  domain: 'differential',
  task_type: 'diff_auto_search',
  execution_time: 0.5,
  data: {
    solve_status: 'sat',
    solutions: [{ a: '0x1' }],
    cvc_code: '',
    engine: 'stp',
    file_path: '/tmp/x.cvc',
    weight_count: 1,
    algorithm: 'LEA',
  },
}

describe('useResultsStore.setCurrentResult', () => {
  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
  })

  it('attaches associated context from activeEntry (modified conservative false w/o graph)', () => {
    const roundStore = useRoundFunctionStore()
    roundStore.setActiveEntry({
      id: 'e1', name: 'SPECK', branchNum: 2, bitwidth: 32, tags: ['ARX'],
      isPreset: true, source: 'preset',
      graph: { version: 1, nodes: [], edges: [] },
    } as any)

    const store = useResultsStore()
    store.setCurrentResult(baseResult)

    expect(store.currentResult?.roundFunction?.entryId).toBe('e1')
    expect(store.currentResult?.roundFunction?.name).toBe('SPECK')
    expect(store.currentResult?.roundFunction?.source).toBe('preset')
    // 测试环境无 X6 画布 → 空图 → modified 保守 false
    expect(store.currentResult?.roundFunction?.modified).toBe(false)
    // 历史也带上
    expect(store.historyResults[0]?.data.roundFunction?.entryId).toBe('e1')
  })

  it('marks context source none when no activeEntry', () => {
    const store = useResultsStore()
    store.setCurrentResult(baseResult)
    expect(store.currentResult?.roundFunction?.source).toBe('none')
    expect(store.currentResult?.roundFunction?.name).toBe('LEA')
  })
})
```

- [ ] **Step 2: 运行确认失败**

Run: `cd frontend && npx vitest run src/stores/useResultsStore.test.ts`
Expected: FAIL（`roundFunction` 不存在 / 类型不识别）

- [ ] **Step 3: 写实现**

在 `frontend/src/stores/useResultsStore.ts`：

```ts
import { useRoundFunctionStore } from './useRoundFunctionStore'
import { useRoundFunctionGraph } from '@/composables/useRoundFunctionGraph'
import { useProjectStore } from './useProjectStore'
import { buildResultContext } from '@/utils/roundfuncGraph'
import type { RoundFunctionResultContext } from '@/types/roundfunc'
```

给 `AnalysisResult` 接口加字段：

```ts
export interface AnalysisResult {
  task_id: string
  status: 'success' | 'error'
  domain: 'differential' | 'linear'
  task_type: 'diff_auto_search' | 'linear_auto_search'
  execution_time: number
  roundFunction?: RoundFunctionResultContext   // 新增：轮函数上下文

  data: { ... 原字段不变 ... }
}
```

在 `setCurrentResult` 开头挂载上下文：

```ts
  const setCurrentResult = (result: AnalysisResult) => {
    // 挂载轮函数上下文（唯一挂载点）
    const roundStore = useRoundFunctionStore()
    const projectStore = useProjectStore()
    const { exportCurrentToRoundFunction } = useRoundFunctionGraph()
    let context: RoundFunctionResultContext | undefined
    try {
      context = buildResultContext(
        roundStore.activeEntry,
        exportCurrentToRoundFunction(),
        projectStore.exportConfig.algorithmName,
      )
    } catch (e) {
      // 画布未就绪等异常：保守置未入库上下文，不阻断结果展示
      console.warn('构建轮函数上下文失败', e)
      context = { name: projectStore.exportConfig.algorithmName || '未命名', branchNum: 0, bitwidth: 0, tags: [], source: 'none', modified: false }
    }
    currentResult.value = context ? { ...result, roundFunction: context } : result

    // Add to history（historyItem 用 currentResult.value）
    const historyItem: ResultsHistory = {
      id: generateId(),
      timestamp: new Date(),
      algorithm: result.data?.algorithm || 'Unknown',
      rounds: result.data?.rounds || 0,
      status: result.data?.solve_status || 'unknown',
      paths_count: result.data?.solutions?.length || 0,
      execution_time: result.execution_time,
      data: currentResult.value
    }
    // ... 其余不变 ...
```

注意：`currentResult.value` 现在是带上下文的 result；`historyResults.unshift(historyItem)` 保持原逻辑。

- [ ] **Step 4: 运行确认通过**

Run: `cd frontend && npx vitest run src/stores/useResultsStore.test.ts`
Expected: PASS（2 个测试全过）

- [ ] **Step 5: 确认类型**

Run: `cd frontend && npm run type-check`
Expected: useResultsStore.ts / useResultsStore.test.ts 无新增错误

- [ ] **Step 6: 提交**

```bash
git add frontend/src/stores/useResultsStore.ts frontend/src/stores/useResultsStore.test.ts
git commit -m "feat(frontend): attach round function context to analysis results"
```

---

## Task 4: PropertyPanel 设置/清除 activeEntry

**Files:**
- Modify: `frontend/src/layout/canvas/PropertyPanel.vue`

- [ ] **Step 1: 写实现**

在 `PropertyPanel.vue` 中：

1. **加载条目时设置**：`handleLoadEntry` 的 `.then` 里，`renderRoundFunctionToGraph(entry.graph)` 之后加一行：

```ts
function handleLoadEntry(entry: any) {
  ElMessageBox.confirm(`加载 "${entry.name}" 将替换当前画布，确定？`, '加载轮函数', {
    type: 'warning'
  }).then(() => {
    renderRoundFunctionToGraph(entry.graph)
    libraryStore.setActiveEntry(entry)
    ElMessage.success(`已加载 "${entry.name}"`)
  }).catch(() => {})
}
```

2. **保存后设置为新条目**：`handleDialogConfirm` 的 save 分支改为接收返回值并设置：

```ts
async function handleDialogConfirm(form: { name: string; branchNum: number; bitwidth: number; tags: string[] }) {
  if (dialogMode.value === 'save') {
    const created = await libraryStore.saveNew({
      name: form.name,
      branchNum: form.branchNum,
      bitwidth: form.bitwidth,
      tags: form.tags,
      source: 'custom',
      graph: pendingSaveGraph.value,
    })
    libraryStore.setActiveEntry(created)
    ElMessage.success('已保存到轮函数库')
  } else if (editingEntryId.value) {
    await libraryStore.updateEntry(editingEntryId.value, {
      name: form.name, branchNum: form.branchNum, bitwidth: form.bitwidth, tags: form.tags,
    })
    ElMessage.success('已更新')
  }
  dialogVisible.value = false
}
```

3. **保存弹窗预填改用共享 helper**：`handleSaveToLibrary` 用 `prepareSaveForm` 替换手写推断（保持行为一致）：

```ts
async function handleSaveToLibrary() {
  const canonical = exportCurrentToRoundFunction()
  if (canonical.nodes.length === 0) {
    ElMessage.warning('画布为空，无法保存')
    return
  }
  dialogMode.value = 'save'
  editingEntryId.value = null
  dialogInitial.value = prepareSaveForm(canonical, `轮函数_${new Date().toLocaleTimeString()}`)
  dialogVisible.value = true
  pendingSaveGraph.value = canonical
}
```

4. **清空画布时清除 activeEntry**：模板里 Clear 按钮改绑到本地包装函数：

```ts
async function handleNewCanvasAndReset() {
  await handleNewCanvas()          // 现有确认清空逻辑
  libraryStore.setActiveEntry(null)
}
```

模板 `@click="handleNewCanvas"` 改为 `@click="handleNewCanvasAndReset"`。

import 处补 `prepareSaveForm`：

```ts
import { inferBranchNum, inferBitwidth, defaultTagsFor, runSnapshotMigration, prepareSaveForm } from '@/utils/roundfuncGraph'
```

若 `inferBranchNum/inferBitwidth/defaultTagsFor` 不再被直接使用（被 prepareSaveForm 取代），从 import 中移除它们（避免 unused）。

- [ ] **Step 2: 确认类型**

Run: `cd frontend && npm run type-check`
Expected: PropertyPanel.vue 无新增错误

- [ ] **Step 3: 提交**

```bash
git add frontend/src/layout/canvas/PropertyPanel.vue
git commit -m "feat(frontend): wire activeEntry on library load, save, and canvas clear"
```

---

## Task 5: RoundFunctionDetailDialog 组件

**Files:**
- Create: `frontend/src/components/roundfunc/RoundFunctionDetailDialog.vue`

- [ ] **Step 1: 写实现**

创建 `frontend/src/components/roundfunc/RoundFunctionDetailDialog.vue`：

```vue
<template>
  <el-dialog
    :model-value="visible"
    :title="context.source === 'none' ? '未入库轮函数' : '轮函数详情'"
    width="520px"
    :close-on-click-modal="false"
    @update:model-value="(v: boolean) => emit('update:visible', v)"
  >
    <template v-if="entry">
      <div class="rf-row"><span class="label">名称</span><span class="value">{{ entry.name }}</span></div>
      <div class="rf-row"><span class="label">参数</span><span class="value">{{ entry.branchNum }}路 × {{ entry.bitwidth }}bit</span></div>
      <div class="rf-row"><span class="label">来源</span><span class="value">{{ sourceLabel(entry.source) }}</span></div>
      <div v-if="entry.tags.length" class="rf-row">
        <span class="label">标签</span>
        <div class="tags">
          <el-tag v-for="tag in entry.tags" :key="tag" size="small" effect="plain">{{ tag }}</el-tag>
        </div>
      </div>
      <div class="rf-row"><span class="label">图结构</span><span class="value">{{ structureSummary }}</span></div>
      <div v-if="context.modified" class="modified-note">当前画布与该条目结构不一致</div>
    </template>

    <template v-else>
      <div class="rf-row"><span class="label">名称</span><span class="value">{{ context.name }}</span></div>
      <div class="rf-row"><span class="label">参数</span><span class="value">{{ context.branchNum }}路 × {{ context.bitwidth }}bit</span></div>
      <div class="rf-row"><span class="label">来源</span><span class="value">未入库</span></div>
      <div class="unregistered-note">该结果对应的轮函数尚未存入轮函数库，可一键保存。</div>
    </template>

    <template #footer>
      <el-button size="small" @click="emit('update:visible', false)">关闭</el-button>
      <template v-if="entry">
        <el-button size="small" @click="openEdit">编辑</el-button>
        <el-button type="primary" size="small" @click="handleLoad">加载到画布</el-button>
      </template>
      <el-button v-else type="primary" size="small" @click="openSave">保存到轮函数库</el-button>
    </template>

    <RoundFunctionSaveDialog
      v-model:visible="saveDialogVisible"
      :mode="saveDialogMode"
      :initial="saveDialogInitial"
      @confirm="handleSaveConfirm"
    />
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { RoundFunctionResultContext, RoundFunctionEntry } from '@/types/roundfunc'
import { useRoundFunctionStore } from '@/stores/useRoundFunctionStore'
import { useRoundFunctionGraph } from '@/composables/useRoundFunctionGraph'
import { inferBranchNum, inferBitwidth, prepareSaveForm } from '@/utils/roundfuncGraph'
import { useProjectStore } from '@/stores/useProjectStore'
import RoundFunctionSaveDialog from './RoundFunctionSaveDialog.vue'

const props = defineProps<{
  visible: boolean
  context: RoundFunctionResultContext
}>()

const emit = defineEmits<{
  'update:visible': [v: boolean]
}>()

const libraryStore = useRoundFunctionStore()
const projectStore = useProjectStore()
const { exportCurrentToRoundFunction, renderRoundFunctionToGraph } = useRoundFunctionGraph()

const entry = computed<RoundFunctionEntry | null>(() => {
  if (!props.context.entryId) return null
  return libraryStore.entries.find((e) => e.id === props.context.entryId) ?? null
})

const structureSummary = computed(() => {
  const g = entry.value?.graph
  if (!g) return '-'
  const counts = new Map<string, number>()
  g.nodes.forEach((node) => {
    counts.set(node.type, (counts.get(node.type) ?? 0) + 1)
  })
  const parts = Array.from(counts.entries()).map(([type, count]) => `${type}×${count}`)
  return `${g.nodes.length} 节点 · ${g.edges.length} 边 · ${parts.join(' · ')}`
})

function sourceLabel(source: string): string {
  return { preset: '预设', custom: '自定义', migrated: '迁移', none: '未入库' }[source] ?? source
}

// 编辑/保存复用 RoundFunctionSaveDialog
const saveDialogVisible = ref(false)
const saveDialogMode = ref<'save' | 'edit'>('save')
const saveDialogInitial = ref({ name: '', branchNum: 1, bitwidth: 8, tags: [] as string[] })

function openEdit() {
  if (!entry.value) return
  saveDialogMode.value = 'edit'
  saveDialogInitial.value = {
    name: entry.value.name,
    branchNum: entry.value.branchNum,
    bitwidth: entry.value.bitwidth,
    tags: [...entry.value.tags],
  }
  saveDialogVisible.value = true
}

function openSave() {
  const canonical = exportCurrentToRoundFunction()
  saveDialogMode.value = 'save'
  saveDialogInitial.value = prepareSaveForm(canonical, projectStore.exportConfig.algorithmName || '未命名')
  saveDialogVisible.value = true
}

async function handleSaveConfirm(form: { name: string; branchNum: number; bitwidth: number; tags: string[] }) {
  if (saveDialogMode.value === 'save') {
    const canonical = exportCurrentToRoundFunction()
    const created = await libraryStore.saveNew({
      name: form.name,
      branchNum: form.branchNum,
      bitwidth: form.bitwidth,
      tags: form.tags,
      source: 'custom',
      graph: canonical,
    })
    libraryStore.setActiveEntry(created)
    ElMessage.success('已保存到轮函数库')
  } else if (entry.value) {
    await libraryStore.updateEntry(entry.value.id, {
      name: form.name, branchNum: form.branchNum, bitwidth: form.bitwidth, tags: form.tags,
    })
    ElMessage.success('已更新')
  }
  saveDialogVisible.value = false
}

function handleLoad() {
  if (!entry.value) return
  ElMessageBox.confirm(`加载 "${entry.value.name}" 将替换当前画布，确定？`, '加载轮函数', {
    type: 'warning'
  }).then(() => {
    renderRoundFunctionToGraph(entry.value!.graph)
    libraryStore.setActiveEntry(entry.value)
    emit('update:visible', false)
    ElMessage.success(`已加载 "${entry.value!.name}"`)
  }).catch(() => {})
}
</script>

<style scoped>
.rf-row { display: flex; gap: 12px; padding: 6px 0; font-size: 13px; }
.rf-row .label { color: #64748b; width: 64px; flex-shrink: 0; }
.rf-row .tags { display: flex; flex-wrap: wrap; gap: 4px; }
.modified-note, .unregistered-note { margin-top: 12px; padding: 8px 10px; border-radius: 4px; font-size: 12px; }
.modified-note { background: #fef3c7; color: #92400e; }
.unregistered-note { background: #f1f5f9; color: #64748b; }
</style>
```

- [ ] **Step 2: 确认类型**

Run: `cd frontend && npm run type-check`
Expected: RoundFunctionDetailDialog.vue 无新增错误

- [ ] **Step 3: 提交**

```bash
git add frontend/src/components/roundfunc/RoundFunctionDetailDialog.vue
git commit -m "feat(frontend): add round function detail dialog for result badges"
```

---

## Task 6: RoundFunctionBadge 组件（自带详情弹窗）

**Files:**
- Create: `frontend/src/components/roundfunc/RoundFunctionBadge.vue`

- [ ] **Step 1: 写实现**

创建 `frontend/src/components/roundfunc/RoundFunctionBadge.vue`：

```vue
<template>
  <div class="round-function-badge" title="点击查看轮函数详情" @click="dialogVisible = true">
    <span class="rf-name">{{ context.name || '未命名' }}</span>
    <span v-if="context.branchNum > 0 || context.bitwidth > 0" class="rf-meta">
      {{ context.branchNum }}路 × {{ context.bitwidth }}bit
    </span>
    <span v-for="tag in context.tags.slice(0, 3)" :key="tag" class="rf-tag">{{ tag }}</span>
    <span v-if="context.source === 'none'" class="rf-state unregistered">未入库</span>
    <span v-else-if="context.modified" class="rf-state modified">已修改</span>

    <RoundFunctionDetailDialog
      v-model:visible="dialogVisible"
      :context="context"
    />
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import type { RoundFunctionResultContext } from '@/types/roundfunc'
import RoundFunctionDetailDialog from './RoundFunctionDetailDialog.vue'

defineProps<{
  context: RoundFunctionResultContext
}>()

const dialogVisible = ref(false)
</script>

<style scoped>
.round-function-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border: 1px solid #cbd5e1;
  border-radius: 999px;
  background: #f8fafc;
  font-size: 12px;
  cursor: pointer;
  user-select: none;
  transition: border-color 0.15s, background 0.15s;
}
.round-function-badge:hover { border-color: #2563eb; background: #eff6ff; }
.rf-name { font-weight: 600; color: #1e293b; }
.rf-meta { color: #64748b; }
.rf-tag { padding: 0 6px; border-radius: 4px; background: #e2e8f0; color: #475569; font-size: 11px; }
.rf-state { padding: 0 6px; border-radius: 4px; font-size: 11px; }
.rf-state.unregistered { background: #e2e8f0; color: #64748b; }
.rf-state.modified { background: #fef3c7; color: #92400e; }
</style>
```

- [ ] **Step 2: 确认类型**

Run: `cd frontend && npm run type-check`
Expected: RoundFunctionBadge.vue 无新增错误

- [ ] **Step 3: 提交**

```bash
git add frontend/src/components/roundfunc/RoundFunctionBadge.vue
git commit -m "feat(frontend): add round function badge component with detail dialog"
```

---

## Task 7: 集成徽标到结果面板与历史页

**Files:**
- Modify: `frontend/src/components/linear/LinearResultPanel.vue`
- Modify: `frontend/src/components/differential/ResultsPanel.vue`
- Modify: `frontend/src/views/ResultsHistory.vue`

- [ ] **Step 1: LinearResultPanel 加徽标**

在 `frontend/src/components/linear/LinearResultPanel.vue`：

模板里 `基础信息区` 的 `<h3 class="section-title">分析基础信息</h3>` 之后加：

```vue
        <RoundFunctionBadge
          v-if="data.roundFunction"
          :context="data.roundFunction"
          class="rf-badge"
        />
```

script 里 import：

```ts
import RoundFunctionBadge from '@/components/roundfunc/RoundFunctionBadge.vue'
```

样式块里加 `.rf-badge { margin-bottom: 12px; }`。

- [ ] **Step 2: ResultsPanel（差分）加徽标**

对 `frontend/src/components/differential/ResultsPanel.vue` 做同样修改（同位置、同 import、同样式）。

- [ ] **Step 3: ResultsHistory 加徽标列**

在 `frontend/src/views/ResultsHistory.vue`：

`算法` 列之后加一列"轮函数"：

```vue
      <el-table-column label="轮函数" width="220">
        <template #default="{ row }">
          <RoundFunctionBadge
            v-if="row.data?.roundFunction"
            :context="row.data.roundFunction"
          />
        </template>
      </el-table-column>
```

script import：

```ts
import RoundFunctionBadge from '@/components/roundfunc/RoundFunctionBadge.vue'
```

- [ ] **Step 4: 确认类型**

Run: `cd frontend && npm run type-check`
Expected: 三个文件无新增错误

- [ ] **Step 5: 运行前端全部相关测试**

Run: `cd frontend && npx vitest run src/utils/roundfuncGraph.test.ts src/stores/useRoundFunctionStore.test.ts src/stores/useResultsStore.test.ts`
Expected: 全部 PASS

- [ ] **Step 6: 提交**

```bash
git add frontend/src/components/linear/LinearResultPanel.vue frontend/src/components/differential/ResultsPanel.vue frontend/src/views/ResultsHistory.vue
git commit -m "feat(frontend): show round function badge in result panels and history"
```

---

## Task 8: 端到端手动验证

**Files:** 无（手动验证步骤）

- [ ] **Step 1: 从库加载后跑分析**

1. 启动后端 `cd backend/app && python main.py`，前端 `cd frontend && npm run dev`。
2. 右侧库加载内置预设（如 SPECK）。
3. 跑一次差分/线性分析。
4. 结果抽屉顶部应出现徽标：`SPECK · 2路×32bit · ARX`，无"已修改"。

- [ ] **Step 2: 改画布后跑分析 → 标记已修改**

1. 改一个节点参数（如 bitwidth）或加/删一个节点。
2. 再跑一次分析。
3. 结果徽标应出现"已修改"。

- [ ] **Step 3: 未入库场景**

1. 清空画布，从零搭建（不加载库条目）。
2. 跑分析。
3. 结果徽标显示"未入库"；点击 → 详情弹窗 → "保存到轮函数库" → 保存成功后该条目进入库。

- [ ] **Step 4: 历史页追溯**

1. 打开历史记录页，每条结果应显示轮函数徽标。
2. 点击徽标打开详情弹窗，可"加载到画布"/"编辑"。

- [ ] **Step 5: 清理验证**

1. 刷新页面，历史结果徽标仍在（localStorage 持久化）。

---

## 自检记录

**Spec 覆盖：**
- §3.1 上下文字段 → Task 1（类型）+ Task 3（挂载）
- §3.2 结构对比 → Task 1
- §4.1 activeEntry → Task 2 + Task 4
- §4.2 setCurrentResult 挂载 → Task 3
- §5.1 Badge → Task 6
- §5.2 DetailDialog → Task 5
- §5.3 集成位置 → Task 7
- §6 错误处理 → Task 3（空画布保守 false）、Task 5（条目删除降级展示）
- §7 测试 → Task 1/2/3

**类型一致性：**
- `RoundFunctionResultContext` 定义在 `types/roundfunc.ts`（Task 1），Task 3/5/6 都从该文件 import，字段名一致。
- `buildResultContext(activeEntry, currentGraph, fallbackName)` 签名在 Task 1 定义，Task 3 按此调用。
- `setActiveEntry(entry)` 在 Task 2 定义，Task 3/4/5 调用，签名一致。
- `prepareSaveForm(canonical, defaultName)` 在 Task 1 定义，Task 4/5 调用。
- `AnalysisResult.roundFunction?` 顶层字段，Task 7 里面板通过 `data.roundFunction` 访问、历史通过 `row.data.roundFunction` 访问，与 Task 3 的挂载位置一致。

**已知边界（如实说明）：**
- 未入库徽标的"保存到轮函数库"保存的是**当前画布**（非历史分析当时的图，历史图快照属 Out of Scope）。若分析后画布已变，保存的是当前状态。
- 结构对比忽略节点名称：只改节点名不标记"已修改"（位置/名称视为布局类变更）。
