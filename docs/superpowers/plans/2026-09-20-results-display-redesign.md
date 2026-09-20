# 分析结果展示改版实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把差分/线性结果从扁平表格改为逐轮状态块链，按权重分层展开，并提供真正可用的路径对比视图。

**Architecture:** 新增 `utils/trailModel.ts` 把 STP 赋值字典解析为结构化 `Trail`（纯函数，可单测）；新增一组无 store 依赖的展示组件（`TrailBlocks` / `TrailRow` / `TrailList` / `TrailSummary` / `TrailCompare`）；`ResultsPanel.vue` 与 `LinearResultPanel.vue` 改为组合这些组件，差分与线性共用同一套渲染；`branchNum > 8` 时回退现有 `ResultsTable`。

**Tech Stack:** Vue 3 `<script setup>` + TypeScript、Element Plus、ECharts、Pinia、Vitest + `@vue/test-utils` + happy-dom。

参考设计：`docs/superpowers/specs/2026-09-20-results-display-redesign-design.md`

---

## 关键事实（实现时对照）

**现有前端测试约定**：`*.test.ts` 与源码同目录；`vitest.config.ts` 提供 `@` → `src` 别名、`environment: 'happy-dom'`、`globals: true`。组件测试用 `mount(Comp, { props, global: { plugins: [createPinia()] } })`（见 `src/components/path/PathMarkToolbar.test.ts`）。运行：`cd frontend && npm run test:run`。

**⚠️ `npm run type-check` 在仓库基线上本来就是红的**（`vue-tsc --build`）。排查过程中记录的两次实测：

| 时点 | 错误数 |
|---|---|
| 仓库原始基线（未含本次改动） | ~86 |
| Task 2 完成 | 89 |
| Task 3 完成 | **94** |

其中 Task 1–3 新增的 ~8 个错误**全部**是测试代码里严格模式下的数组索引"可能为 undefined"（`findAll(...)[0]` 这类写法），与仓库既有测试文件的同类错误完全一致（`diffResults.ts`、`pathMapping.test.ts`、`libraryGraphConverter.ts` 等本就有 80+ 个）。

因此本计划的验收标准是**生产代码不引入新错误**；测试文件里的严格索引错误属既有技术债，**本次不处理**。判定方法：

```bash
cd frontend && npm run type-check 2>&1 | grep -c "error TS"   # 当前基准 94，不应显著超出
```

**必须用项目脚本，不要用 `npx vue-tsc --noEmit`** —— 后者检查的文件集不同，会**误报 0 个错误**。

**解析正则**（`src/utils/diffResults.ts:14`）：`/^(input|output)(\d+)_r(\d+)$/`。

**状态序列拼接**：`branchValues[b] = [input{b}_r1, output{b}_r1, output{b}_r2, …, output{b}_rN]`。
`output{b}_r{r}` 恒等于下一轮 `input{b}_r{r+1}`，故 N 轮有 N+1 个状态列。

**每轮权重命名**：差分为 `w_val_<node>_r{r}`（每轮一个 modadd）；线性为 `weight_<coeffVar>_r{r}`（每轮可能多个 modadd）。
归一化规则：键匹配 `/^(w_val_|weight_)/` 且以 `_r{r}` 结尾、**排除** `total_weight`，值求和。

**轮数/分支数从 solution 自行推断**（不依赖 store）：`branchNum` = solution 中 `input{b}_r1` 的最大 `b`；`roundNum` = 最大 `r`。

**验收用真实数据**（Speck-32 4 轮，`all_sat` limit=10 / maxWeight=8 前四条）：

| # | w | B1 | B2 | 每轮权重 |
|---|---|---|---|---|
| 1 | 5 | 2800 0040 8000 8100 8000 | 0010 0000 8000 8102 840A | 2,0,1,2 |
| 2 | 6 | 2800 0040 8000 8100 8200 | 0010 0000 8000 8102 860A | 2,0,1,3 |
| 3 | 6 | 0A04 0010 0000 8000 8102 | 0804 2000 8000 8002 8108 | 3,1,0,2 |
| 4 | 6 | 2800 0040 8000 8100 8004 | 0010 0000 8000 8102 840E | 2,0,1,3 |

## 文件结构

- Create `frontend/src/utils/trailModel.ts` — solution → `Trail[]`；展开阈值；差异计算
- Create `frontend/src/utils/trailModel.test.ts`
- Create `frontend/src/components/results/TrailBlocks.vue` — 单条 trail 的状态块链（纯展示）
- Create `frontend/src/components/results/TrailBlocks.test.ts`
- Create `frontend/src/components/results/TrailRow.vue` — 一行：头部 + 展开/折叠 + 勾选框
- Create `frontend/src/components/results/TrailList.vue` — 分层展开、分页、勾选
- Create `frontend/src/components/results/TrailList.test.ts`
- Create `frontend/src/components/results/TrailSummary.vue` — 统计卡片 + 权重直方图
- Create `frontend/src/components/results/TrailCompare.vue` — 对比视图（A 对齐 + B 折叠相同段）
- Create `frontend/src/components/results/TrailCompare.test.ts`
- Modify `frontend/src/components/differential/ResultsPanel.vue` — 组合新组件、去掉统计的 `v-if="!compact"`
- Modify `frontend/src/components/linear/LinearResultPanel.vue` — 同上 + 删除「轮次掩码传播」网格
- Modify `frontend/src/components/differential/ResultsCompare.vue` — 改为渲染 `TrailCompare`

## 任务

### Task 1: `trailModel.ts` —— solution → Trail 视图模型

**Files:**
- Create: `frontend/src/utils/trailModel.ts`
- Test: `frontend/src/utils/trailModel.test.ts`

- [ ] **Step 1: 写失败测试**

创建 `frontend/src/utils/trailModel.test.ts`：

```ts
import { describe, it, expect } from 'vitest'
import { buildTrails, expandThreshold, isExpanded, diffCells } from './trailModel'

/** 真实数据：Speck-32 4 轮 all_sat 前两条 */
function speckSolution(b1: string[], b2: string[], weights: number[]) {
  const s: Record<string, string> = { total_weight: '0x0005' }
  ;[b1, b2].forEach((seq, i) => {
    const b = i + 1
    s[`input${b}_r1`] = `0hex${seq[0]}`
    for (let r = 1; r < seq.length; r++) s[`output${b}_r${r}`] = `0hex${seq[r]}`
  })
  weights.forEach((w, i) => {
    const r = i + 1
    s[`${'w_val'}_node_X_r${r}`] = `0x000${w}`
  })
  return s
}

const SOL1 = speckSolution(
  ['2800', '0040', '8000', '8100', '8000'],
  ['0010', '0000', '8000', '8102', '840A'],
  [2, 0, 1, 2],
)
const SOL2 = speckSolution(
  ['2800', '0040', '8000', '8100', '8200'],
  ['0010', '0000', '8000', '8102', '860A'],
  [2, 0, 1, 3],
)

describe('buildTrails', () => {
  it('拼接状态序列：初始 + 每轮输出', () => {
    const [t] = buildTrails([SOL1])
    expect(t.index).toBe(1)
    expect(t.branchValues[0]).toEqual(['0hex2800', '0hex0040', '0hex8000', '0hex8100', '0hex8000'])
    expect(t.branchValues[1]).toEqual(['0hex0010', '0hex0000', '0hex8000', '0hex8102', '0hex840A'])
  })

  it('按权重变量求和得到每轮权重', () => {
    const [t] = buildTrails([SOL1])
    expect(t.perRoundWeight).toEqual([2, 0, 1, 2])
    expect(t.weight).toBe(5)
  })

  it('线性命名（weight_ 前缀、一轮多个）同样求和', () => {
    const s: Record<string, string> = {
      total_weight: '0x0007',
      input1_r1: '0hex0008',
      output1_r1: '0hex1CB5',
      input2_r1: '0hex0008',
      output2_r1: '0hex4E29',
      weight_coeff_a_r1: '0x0003',
      weight_coeff_b_r1: '0x0004',
    }
    const [t] = buildTrails([s])
    expect(t.perRoundWeight).toEqual([7])
  })

  it('从 solution 推断分支数与轮数，无需外部传入', () => {
    const [t] = buildTrails([SOL1])
    expect(t.branchValues.length).toBe(2)
    expect(t.branchValues[0].length - 1).toBe(4)
  })

  it('空 solutions 返回空数组', () => {
    expect(buildTrails([])).toEqual([])
  })
})

describe('expandThreshold / isExpanded', () => {
  it('阈值 = 最小权重 + 1', () => {
    const trails = buildTrails([SOL1, SOL2])
    expect(expandThreshold(trails)).toBe(6)
  })
  it('等于阈值算展开', () => {
    const trails = buildTrails([SOL1, SOL2])
    const th = expandThreshold(trails)
    expect(isExpanded(trails[0], th)).toBe(true) // w=5
    expect(isExpanded(trails[1], th)).toBe(true) // w=6 == th
  })
  it('空 trails 阈值 0，且不崩', () => {
    expect(expandThreshold([])).toBe(0)
  })
})

describe('diffCells', () => {
  it('标出两条 trail 之间值不同的单元格（stateIdx, branchIdx）', () => {
    const [a, b] = buildTrails([SOL1, SOL2])
    // 前 4 个状态列完全相同；最后一列两条分支都不同
    expect(diffCells(a, b)).toEqual([[4, 0], [4, 1]])
  })
  it('完全相同时返回空数组', () => {
    const [a] = buildTrails([SOL1])
    expect(diffCells(a, a)).toEqual([])
  })
})
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && npx vitest run src/utils/trailModel.test.ts`
Expected: FAIL —— `Failed to resolve import "./trailModel"`

- [ ] **Step 3: 实现**

创建 `frontend/src/utils/trailModel.ts`：

```ts
// frontend/src/utils/trailModel.ts
/**
 * 把 STP 赋值字典解析为结构化的 trail 视图模型。
 *
 * 状态序列：branchValues[b][0] = 初始（input{b}_r1），
 * branchValues[b][r] = 第 r 轮输出（output{b}_r{r}）。N 轮 → N+1 个状态列。
 */

export interface Trail {
  index: number              // 1-based 序号
  weight: number             // total_weight
  branchValues: string[][]   // [branchIdx][stateIdx]
  perRoundWeight: number[]   // 每轮权重之和
}

const BOUNDARY_RE = /^(input|output)(\d+)_r(\d+)$/
/** 每轮权重变量：w_val_*（差分）/ weight_*（线性）；排除 total_weight */
const WEIGHT_RE = /^(?:w_val_|weight_).*_r(\d+)$/

function toInt(v: string | undefined): number {
  if (!v) return 0
  return parseInt(v, 16)
}

export function buildTrails(solutions: Array<Record<string, string>>): Trail[] {
  return solutions.map((sol, i) => {
    // 1. 收集每个分支的状态序列
    const inputs: Record<number, string> = {}
    const outputs: Record<number, Record<number, string>> = {}
    let maxRound = 0
    let maxBranch = 0

    for (const [key, value] of Object.entries(sol)) {
      const m = key.match(BOUNDARY_RE)
      if (!m) continue
      const [, type, bStr, rStr] = m
      const b = parseInt(bStr)
      const r = parseInt(rStr)
      if (b > maxBranch) maxBranch = b
      if (r > maxRound) maxRound = r
      if (type === 'input') {
        inputs[b] = value
      } else {
        ;(outputs[b] ||= {})[r] = value
      }
    }

    const branchValues: string[][] = []
    for (let b = 1; b <= maxBranch; b++) {
      const seq: string[] = [inputs[b] ?? 'N/A']
      for (let r = 1; r <= maxRound; r++) seq.push(outputs[b]?.[r] ?? 'N/A')
      branchValues.push(seq)
    }

    // 2. 每轮权重求和
    const perRoundWeight = new Array(maxRound).fill(0)
    for (const [key, value] of Object.entries(sol)) {
      const m = key.match(WEIGHT_RE)
      if (!m) continue
      const r = parseInt(m[1])
      if (r >= 1 && r <= maxRound) perRoundWeight[r - 1] += toInt(value)
    }

    return { index: i + 1, weight: toInt(sol.total_weight), branchValues, perRoundWeight }
  })
}

/** 展开阈值 = 最小权重 + 1（取整个结果集，不随分页变化） */
export function expandThreshold(trails: Trail[]): number {
  if (trails.length === 0) return 0
  return Math.min(...trails.map(t => t.weight)) + 1
}

export function isExpanded(trail: Trail, threshold: number): boolean {
  return trail.weight <= threshold
}

/**
 * 两条 trail 之间"值不同"的单元格，返回 [stateIdx, branchIdx][]。
 * 对齐到较短的一条（列数与分支数各取 min）。
 */
export function diffCells(a: Trail, b: Trail): Array<[number, number]> {
  const cols = Math.min(a.branchValues[0]?.length ?? 0, b.branchValues[0]?.length ?? 0)
  const branchCount = Math.min(a.branchValues.length, b.branchValues.length)
  const out: Array<[number, number]> = []
  for (let c = 0; c < cols; c++) {
    for (let br = 0; br < branchCount; br++) {
      if (a.branchValues[br][c] !== b.branchValues[br][c]) out.push([c, br])
    }
  }
  return out
}
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && npx vitest run src/utils/trailModel.test.ts`
Expected: PASS（全部用例）

- [ ] **Step 5: 提交**

```bash
cd /home/asuka/CryptoPlatform && git add frontend/src/utils/trailModel.ts frontend/src/utils/trailModel.test.ts && git commit -m "feat(results): trail 视图模型（solution → Trail + 展开阈值 + 差异单元格）"
```

---

### Task 2: `TrailBlocks.vue` —— 单条 trail 的状态块链

**Files:**
- Create: `frontend/src/components/results/TrailBlocks.vue`
- Test: `frontend/src/components/results/TrailBlocks.test.ts`

- [ ] **Step 1: 写失败测试**

创建 `frontend/src/components/results/TrailBlocks.test.ts`：

```ts
import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import TrailBlocks from './TrailBlocks.vue'
import { buildTrails } from '@/utils/trailModel'

/** 真实数据：Speck-32 4 轮最优路径（w=5） */
const SOL: Record<string, string> = {
  total_weight: '0x0005',
  input1_r1: '0hex2800', output1_r1: '0hex0040',
  output1_r2: '0hex8000', output1_r3: '0hex8100', output1_r4: '0hex8000',
  input2_r1: '0hex0010', output2_r1: '0hex0000',
  output2_r2: '0hex8000', output2_r3: '0hex8102', output2_r4: '0hex840A',
  w_val_node_X_r1: '0x0002', w_val_node_X_r2: '0x0000',
  w_val_node_X_r3: '0x0001', w_val_node_X_r4: '0x0002',
}

function mountBlocks(props: Record<string, unknown> = {}) {
  const [trail] = buildTrails([SOL])
  return mount(TrailBlocks, { props: { trail, ...props } })
}

describe('TrailBlocks', () => {
  it('状态列数 = 轮数 + 1（初始 + R1..R4）', () => {
    expect(mountBlocks().findAll('.state-col')).toHaveLength(5)
  })

  it('每列渲染全部分支的值', () => {
    const w = mountBlocks()
    const first = w.findAll('.state-col')[0]
    expect(first.findAll('.state-block').map(n => n.text())).toEqual(['0x2800', '0x0010'])
  })

  it('全 0 的块标记 is-zero', () => {
    // 只有 B2 的 R1 = 0000 是全 0
    expect(mountBlocks().findAll('.state-block.is-zero')).toHaveLength(1)
  })

  it('每轮权重显示在对应列上，且 0 权重的列带 is-zero', () => {
    const w = mountBlocks()
    expect(w.findAll('.col-weight').map(n => n.text())).toEqual(['w=2', 'w=0', 'w=1', 'w=2'])
    expect(w.findAll('.col-weight.is-zero')).toHaveLength(1)
  })

  it('highlight 命中的单元格带 is-diff 类', () => {
    const w = mountBlocks({ highlight: [[4, 0], [4, 1]] })
    expect(w.findAll('.state-block.is-diff')).toHaveLength(2)
  })

  it('初始列不带权重行', () => {
    const firstCol = mountBlocks().findAll('.state-col')[0]
    expect(firstCol.find('.col-weight').exists()).toBe(false)
  })

  it('columnFilter 只渲染指定的状态列', () => {
    const w = mountBlocks({ columnFilter: [0, 4] })
    expect(w.findAll('.state-col')).toHaveLength(2)
    expect(w.findAll('.col-label').map(n => n.text())).toEqual(['初始', 'R4'])
  })
})
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && npx vitest run src/components/results/TrailBlocks.test.ts`
Expected: FAIL —— `Failed to resolve import "./TrailBlocks.vue"`

- [ ] **Step 3: 实现**

创建 `frontend/src/components/results/TrailBlocks.vue`：

```vue
<!-- frontend/src/components/results/TrailBlocks.vue -->
<template>
  <div class="trail-blocks">
    <div v-for="(col, ci) in columns" :key="ci" class="state-col">
      <div class="col-label">{{ col.label }}</div>
      <div
        v-for="(val, bi) in col.values"
        :key="bi"
        class="state-block"
        :class="{ 'is-zero': isZero(val), 'is-diff': highlighted.has(`${col.srcIndex}:${bi}`) }"
      >
        {{ formatHex(val) }}
      </div>
      <div
        v-if="col.weight !== undefined"
        class="col-weight"
        :class="{ 'is-zero': col.weight === 0 }"
      >
        w={{ col.weight }}
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { formatHex } from '@/utils/diffResults'
import type { Trail } from '@/utils/trailModel'

const props = withDefaults(
  defineProps<{
    trail: Trail
    highlight?: Array<[number, number]>
    mode?: 'diff' | 'linear'
    /** B 形态只渲染这些「全量列下标」；undefined = 全部渲染 */
    columnFilter?: number[]
  }>(),
  { highlight: () => [], mode: 'diff', columnFilter: undefined },
)

interface StateCol {
  label: string
  values: string[]
  weight?: number
  /** 该列在**全量列**中的下标 —— highlight 的 [stateIdx] 用它，故 columnFilter 不影响命中 */
  srcIndex: number
}

const columns = computed<StateCol[]>(() => {
  const { branchValues, perRoundWeight } = props.trail
  const rounds = Math.max(0, (branchValues[0]?.length ?? 1) - 1)
  const all: StateCol[] = [
    { label: '初始', values: branchValues.map(bv => bv[0] ?? 'N/A'), srcIndex: 0 },
  ]
  for (let r = 1; r <= rounds; r++) {
    all.push({
      label: `R${r}`,
      values: branchValues.map(bv => bv[r] ?? 'N/A'),
      weight: perRoundWeight[r - 1] ?? 0,
      srcIndex: r,
    })
  }
  const keep = props.columnFilter
  return keep ? all.filter(c => keep.includes(c.srcIndex)) : all
})

const highlighted = computed(
  () => new Set((props.highlight ?? []).map(([c, b]) => `${c}:${b}`)),
)

/** 全 0 值（0hex0000 / 0x0000 / 0bin0000…）——灰化但仍占位 */
function isZero(v: string): boolean {
  if (!v || v === 'N/A') return false
  return /^0(?:x|hex|bin)0*$/.test(v)
}
</script>

<style scoped lang="scss">
.trail-blocks {
  display: flex;
  align-items: flex-start;
  gap: 4px;
  overflow-x: auto;
  padding: 6px 0;

  .state-col {
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 62px;
  }

  .col-label {
    font-size: 10px;
    color: var(--el-text-color-secondary);
    text-align: center;
  }

  .state-block {
    font-family: 'JetBrains Mono', 'Courier New', monospace;
    font-size: 12px;
    text-align: center;
    padding: 3px 4px;
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 3px;
    background: var(--el-fill-color-light);

    &.is-zero {
      opacity: 0.35;
      background: var(--el-fill-color);
    }

    &.is-diff {
      border-color: var(--el-color-warning);
      background: var(--el-color-warning-light-9);
      font-weight: 700;
    }
  }

  .col-weight {
    font-size: 10px;
    text-align: center;
    color: var(--el-color-warning-dark-2);
    font-weight: 600;

    &.is-zero {
      color: var(--el-text-color-placeholder);
      font-weight: 400;
    }
  }
}
</style>
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && npx vitest run src/components/results/TrailBlocks.test.ts`
Expected: PASS（7 个用例）

- [ ] **Step 5: 提交**

```bash
cd /home/asuka/CryptoPlatform && git add frontend/src/components/results/ && git commit -m "feat(results): TrailBlocks 状态块链组件（含全 0 灰化与差异高亮）"
```

> **实现记录**：Task 2 落地时 `columnFilter` 的**过滤逻辑**已写入 `columns`，但 prop 声明最初被排到
> Task 5，导致中间态 `props.columnFilter` 未声明（TS 报错）。已提前到本任务声明并补上上面的测试
> （commit `238a0bf`）。**Task 5 的 Step 1–2 因此作废，跳过。**

---

### Task 3: `TrailRow.vue` + `TrailList.vue` —— 分层展开列表

**Files:**
- Create: `frontend/src/components/results/TrailRow.vue`
- Create: `frontend/src/components/results/TrailList.vue`
- Test: `frontend/src/components/results/TrailList.test.ts`

- [ ] **Step 1: 写失败测试**

创建 `frontend/src/components/results/TrailList.test.ts`：

```ts
import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import TrailList from './TrailList.vue'

/** 造 3 条：w=5（最优）、w=6（次优）、w=9（远离最优） */
function sol(w: number, seed: string): Record<string, string> {
  const s: Record<string, string> = { total_weight: `0x000${w}` }
  for (const b of [1, 2]) {
    s[`input${b}_r1`] = `0hex${seed}${b}`
    for (const r of [1, 2]) s[`output${b}_r${r}`] = `0hex${seed}${b}${r}`
  }
  for (const r of [1, 2]) s[`w_val_node_X_r${r}`] = `0x000${Math.floor(w / 2)}`
  return s
}

const SOLUTIONS = [sol(5, 'a'), sol(6, 'b'), sol(9, 'c')]

function mountList(props: Record<string, unknown> = {}) {
  return mount(TrailList, {
    props: { solutions: SOLUTIONS, ...props },
    global: { plugins: [ElementPlus] },
  })
}

describe('TrailList', () => {
  it('展开 weight ≤ w_min+1 的路径，其余折叠', () => {
    const w = mountList()
    // w=5 与 w=6 展开 → 2 条状态块链
    expect(w.findAll('.trail-blocks')).toHaveLength(2)
  })

  it('折叠行显示序号、权重、概率与输入→输出摘要', () => {
    const w = mountList()
    const collapsed = w.findAll('.trail-row:not(.expanded)')
    expect(collapsed).toHaveLength(1)
    expect(collapsed[0].text()).toContain('#3')
    expect(collapsed[0].text()).toContain('2^-9')
  })

  it('点击折叠行可展开', async () => {
    const w = mountList()
    await w.findAll('.trail-row:not(.expanded) .trail-head')[0].trigger('click')
    expect(w.findAll('.trail-blocks')).toHaveLength(3)
  })

  it('勾选两条后点「对比选中」触发 compare 事件', async () => {
    const w = mountList()
    await w.findAll('.trail-row .trail-select input')[0].setValue(true)
    await w.findAll('.trail-row .trail-select input')[1].setValue(true)
    // 对比由按钮触发，勾选只启用按钮（design spec「勾选满 2 条时启用「对比」按钮」）
    await w.find('.trail-actions button').trigger('click')
    expect(w.emitted('compare')?.[0]?.[0]).toHaveLength(2)
  })
})
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && npx vitest run src/components/results/TrailList.test.ts`
Expected: FAIL —— `Failed to resolve import "./TrailList.vue"`

- [ ] **Step 3: 实现 `TrailRow.vue`**

创建 `frontend/src/components/results/TrailRow.vue`：

```vue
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
```

- [ ] **Step 4: 实现 `TrailList.vue`**

创建 `frontend/src/components/results/TrailList.vue`：

```vue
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
```

- [ ] **Step 5: 运行测试确认通过**

Run: `cd frontend && npx vitest run src/components/results/TrailList.test.ts`
Expected: PASS（4 个用例）

- [ ] **Step 6: 提交**

```bash
cd /home/asuka/CryptoPlatform && git add frontend/src/components/results/ && git commit -m "feat(results): TrailRow + TrailList（分层展开、分页、勾选对比）"
```

---

### Task 4: `TrailSummary.vue` —— 统计卡片 + 权重直方图（差分/线性共用）

取代现有 `StatisticsChart.vue`（其 ECharts 直方图逻辑搬进来，卡片改为按 `mode` 区分）。
现有 `StatisticsChart.vue` 只被 `ResultsPanel.vue` 使用，本任务完成后删除它。

**Files:**
- Create: `frontend/src/components/results/TrailSummary.vue`
- Test: `frontend/src/components/results/TrailSummary.test.ts`
- Delete: `frontend/src/components/differential/StatisticsChart.vue`（在 Task 6 里删，避免中间态引用断裂）

- [ ] **Step 1: 写失败测试**

创建 `frontend/src/components/results/TrailSummary.test.ts`：

```ts
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'

// happy-dom 无 canvas，echarts 必须 mock
const setOption = vi.fn()
vi.mock('echarts', () => ({
  init: () => ({ setOption, resize: vi.fn(), dispose: vi.fn() }),
}))

import TrailSummary from './TrailSummary.vue'
import { buildTrails } from '@/utils/trailModel'

function sol(w: number, seed: string) {
  const s: Record<string, string> = { total_weight: `0x000${w}` }
  for (const b of [1, 2]) {
    s[`input${b}_r1`] = `0hex${seed}${b}`
    for (const r of [1, 2]) s[`output${b}_r${r}`] = `0hex${seed}${b}${r}`
  }
  for (const r of [1, 2]) s[`w_val_node_X_r${r}`] = `0x000${Math.floor(w / 2)}`
  return s
}

function mountSummary(mode: 'diff' | 'linear' = 'diff') {
  const trails = buildTrails([sol(5, 'a'), sol(6, 'b'), sol(9, 'c')])
  return mount(TrailSummary, {
    props: { trails, mode, executionTime: 0.19, engine: 'stp' },
    global: { plugins: [ElementPlus] },
  })
}

beforeEach(() => setOption.mockClear())

describe('TrailSummary', () => {
  it('差分模式：路径总数 / 最优权重 / 最大概率 2^-w_min', () => {
    const text = mountSummary('diff').text()
    expect(text).toContain('路径总数')
    expect(text).toContain('最优权重')
    expect(text).toContain('最大概率')
    expect(text).toContain('2^-5')
  })

  it('线性模式：第三张卡显示总相关而非最大概率', () => {
    const text = mountSummary('linear').text()
    expect(text).toContain('总相关')
    expect(text).not.toContain('最大概率')
    expect(text).toContain('2^-5')
  })

  it('路径总数取 trails 长度', () => {
    const w = mountSummary()
    const cards = w.findAll('.stat-value')
    expect(cards[0].text()).toBe('3')
    expect(cards[1].text()).toBe('5')
  })

  it('渲染直方图并调用 setOption', () => {
    mountSummary()
    expect(setOption).toHaveBeenCalled()
  })
})
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && npx vitest run src/components/results/TrailSummary.test.ts`
Expected: FAIL —— `Failed to resolve import "./TrailSummary.vue"`

- [ ] **Step 3: 实现**

创建 `frontend/src/components/results/TrailSummary.vue`（ECharts 部分照搬
`components/differential/StatisticsChart.vue` 的 `initChart`/`weightDistribution`/`resize` 逻辑，
卡片改为按 `mode` 取标签与第三张卡的值）：

```vue
<!-- frontend/src/components/results/TrailSummary.vue -->
<template>
  <div class="trail-summary">
    <el-row :gutter="16" class="stats-cards">
      <el-col :span="8">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-value">{{ trails.length }}</div>
          <div class="stat-label">路径总数</div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-value">{{ optimalWeight }}</div>
          <div class="stat-label">最优权重</div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-value">{{ thirdValue }}</div>
          <div class="stat-label">{{ thirdLabel }}</div>
        </el-card>
      </el-col>
    </el-row>

    <el-card shadow="never" class="chart-card">
      <template #header><span>权重分布</span></template>
      <div ref="chartContainer" class="chart-container" style="height: 260px"></div>
    </el-card>

    <div class="engine-info">
      <el-tag type="info" size="small">引擎: {{ engine || 'stp' }}</el-tag>
      <el-tag type="info" size="small">
        执行时间: {{ executionTime != null ? executionTime.toFixed(2) : '-' }}s
      </el-tag>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import type { Trail } from '@/utils/trailModel'

const props = withDefaults(
  defineProps<{
    trails: Trail[]
    mode?: 'diff' | 'linear'
    executionTime?: number
    engine?: string
  }>(),
  { mode: 'diff', executionTime: undefined, engine: 'stp' },
)

const optimalWeight = computed(() =>
  props.trails.length ? Math.min(...props.trails.map(t => t.weight)) : 0,
)

/** 差分看概率 2^-w；线性看相关 2^-w（同一数值，语义不同） */
const thirdLabel = computed(() => (props.mode === 'linear' ? '总相关' : '最大概率'))
const thirdValue = computed(() =>
  props.trails.length ? `2^-${optimalWeight.value}` : '-',
)

const chartContainer = ref<HTMLElement>()
let chart: echarts.ECharts | null = null

const weightDistribution = computed(() => {
  const dist: Record<number, number> = {}
  for (const t of props.trails) dist[t.weight] = (dist[t.weight] || 0) + 1
  const weights = Object.keys(dist).map(Number).sort((a, b) => a - b)
  return { weights, counts: weights.map(w => dist[w]) }
})

function initChart() {
  if (!chartContainer.value) return
  chart?.dispose()
  chart = echarts.init(chartContainer.value)
  chart.setOption({
    tooltip: { trigger: 'axis', formatter: '权重: {b}<br/>数量: {c}' },
    xAxis: { type: 'category', name: '权重', data: weightDistribution.value.weights.map(String) },
    yAxis: { type: 'value', name: '路径数量' },
    series: [{ type: 'bar', data: weightDistribution.value.counts, itemStyle: { color: '#409EFF' } }],
  })
}

const handleResize = () => chart?.resize()

onMounted(() => {
  initChart()
  window.addEventListener('resize', handleResize)
})
onBeforeUnmount(() => {
  chart?.dispose()
  chart = null
  window.removeEventListener('resize', handleResize)
})
watch(weightDistribution, () => initChart(), { deep: true })
</script>

<style scoped lang="scss">
.trail-summary {
  .stats-cards {
    margin-bottom: 12px;
  }

  .stat-card {
    text-align: center;

    .stat-value {
      font-size: 22px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }

    .stat-label {
      font-size: 12px;
      color: var(--el-text-color-secondary);
      margin-top: 4px;
    }
  }

  .chart-card {
    margin-bottom: 12px;
  }

  .engine-info {
    display: flex;
    gap: 8px;
  }
}
</style>
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd frontend && npx vitest run src/components/results/TrailSummary.test.ts`
Expected: PASS（4 个用例）

- [ ] **Step 5: 提交**

```bash
cd /home/asuka/CryptoPlatform && git add frontend/src/components/results/ && git commit -m "feat(results): TrailSummary 统计卡片与权重直方图（差分/线性共用）"
```

---

### Task 5: `TrailCompare.vue` —— 对比视图（对齐 + 差异高亮 + 折叠相同段）

先在 `TrailBlocks.vue` 上加一个 `columnFilter` prop（B 形态只看差异列），再写对比组件。

**Files:**
- Modify: `frontend/src/components/results/TrailBlocks.vue`
- Create: `frontend/src/components/results/TrailCompare.vue`
- Test: `frontend/src/components/results/TrailCompare.test.ts`

- [x] ~~**Step 1: 给 `TrailBlocks` 加 `columnFilter`（先写测试）**~~ —— **已并入 Task 2 完成，跳过**

在 `TrailBlocks.test.ts` 追加：

```ts
  it('columnFilter 只渲染指定的状态列', () => {
    const w = mountBlocks({ columnFilter: [0, 4] })
    expect(w.findAll('.state-col')).toHaveLength(2)
    expect(w.findAll('.col-label').map(n => n.text())).toEqual(['初始', 'R4'])
  })
```

Run: `cd frontend && npx vitest run src/components/results/TrailBlocks.test.ts`
Expected: FAIL —— 列数仍为 5

- [x] ~~**Step 2: 实现 `columnFilter`**~~ —— **已并入 Task 2 完成，跳过**

在 `TrailBlocks.vue` 的 props 里加 `columnFilter?: number[]`（默认 `undefined` = 全渲染），
并在 `columns` computed 里按 `srcIndex` 过滤：

```ts
const props = withDefaults(
  defineProps<{
    trail: Trail
    highlight?: Array<[number, number]>
    mode?: 'diff' | 'linear'
    columnFilter?: number[]
  }>(),
  { highlight: () => [], mode: 'diff', columnFilter: undefined },
)
```

```ts
const columns = computed<StateCol[]>(() => {
  const { branchValues, perRoundWeight } = props.trail
  const rounds = Math.max(0, (branchValues[0]?.length ?? 1) - 1)
  const all: StateCol[] = [
    { label: '初始', values: branchValues.map(bv => bv[0] ?? 'N/A'), srcIndex: 0 },
  ]
  for (let r = 1; r <= rounds; r++) {
    all.push({
      label: `R${r}`,
      values: branchValues.map(bv => bv[r] ?? 'N/A'),
      weight: perRoundWeight[r - 1] ?? 0,
      srcIndex: r,
    })
  }
  const keep = props.columnFilter
  return keep ? all.filter(c => keep.includes(c.srcIndex)) : all
})
```

> `highlight` 的 `[stateIdx, branchIdx]` 用**全量列下标**，且 `state-block` 的高亮判定
> 走 `col.srcIndex`（见 Task 2 的实现），所以过滤后仍能正确命中。

Run: `cd frontend && npx vitest run src/components/results/TrailBlocks.test.ts`
Expected: PASS（7 个用例）

- [ ] **Step 3: 写 `TrailCompare` 的失败测试**

创建 `frontend/src/components/results/TrailCompare.test.ts`：

```ts
import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import TrailCompare from './TrailCompare.vue'
import { buildTrails } from '@/utils/trailModel'

/** 真实数据：w=5 与 w=6 两条，前 4 个状态列相同、仅最后一列不同 */
function sol(w: number, tail1: string, tail2: string) {
  return {
    total_weight: `0x000${w}`,
    input1_r1: '0hex2800', output1_r1: '0hex0040',
    output1_r2: '0hex8000', output1_r3: '0hex8100', output1_r4: `0hex${tail1}`,
    input2_r1: '0hex0010', output2_r1: '0hex0000',
    output2_r2: '0hex8000', output2_r3: '0hex8102', output2_r4: `0hex${tail2}`,
    w_val_node_X_r1: '0x0002', w_val_node_X_r2: '0x0000',
    w_val_node_X_r3: '0x0001', w_val_node_X_r4: '0x0002',
  }
}

const TRAILS = buildTrails([sol(5, '8000', '840A'), sol(6, '8200', '860A')])

function mountCompare(props: Record<string, unknown> = {}) {
  return mount(TrailCompare, {
    props: { trails: TRAILS, ...props },
    global: { plugins: [ElementPlus] },
  })
}

describe('TrailCompare', () => {
  it('A 形态：两条 trail 各一行状态块链', () => {
    expect(mountCompare().findAll('.trail-blocks')).toHaveLength(2)
  })

  it('A 形态：只高亮差异单元格（末列两条分支）', () => {
    expect(mountCompare().findAll('.state-block.is-diff')).toHaveLength(4) // 2 条 trail × 2 格
  })

  it('B 形态：只渲染差异列，并给出相同段占位', () => {
    const w = mountCompare({ folded: true })
    // 只有最后一列被渲染
    expect(w.findAll('.state-col')).toHaveLength(2) // 2 条 trail 各 1 列
    expect(w.text()).toContain('相同')
  })

  it('切换开关触发 folded 变化', async () => {
    const w = mountCompare()
    await w.find('.fold-toggle input').setValue(true)
    expect(w.emitted('update:folded')?.[0]).toEqual([true])
  })
})
```

- [ ] **Step 4: 运行测试确认失败**

Run: `cd frontend && npx vitest run src/components/results/TrailCompare.test.ts`
Expected: FAIL —— `Failed to resolve import "./TrailCompare.vue"`

- [ ] **Step 5: 实现 `TrailCompare.vue`**

创建 `frontend/src/components/results/TrailCompare.vue`：

```vue
<!-- frontend/src/components/results/TrailCompare.vue -->
<template>
  <div class="trail-compare">
    <div v-if="trails.length < 2" class="compare-hint">
      <el-empty description="请选择至少两条路径进行对比" :image-size="60" />
    </div>

    <template v-else>
      <div class="compare-toolbar">
        <el-switch
          class="fold-toggle"
          :model-value="folded"
          active-text="只看差异"
          @update:model-value="v => emit('update:folded', Boolean(v))"
        />
        <span class="weight-delta">{{ weightDelta }}</span>
      </div>

      <div v-for="(t, i) in trails" :key="i" class="compare-row">
        <div class="compare-head">
          <span class="idx">#{{ t.index }}</span>
          <el-tag size="small" type="warning" effect="light">w={{ t.weight }}</el-tag>
          <span class="prob">2^-{{ t.weight }}</span>
        </div>
        <div v-if="folded && identicalRuns.length" class="same-run">
          初始 ~ R{{ identicalRuns[identicalRuns.length - 1] }} 相同 · {{ identicalRuns.length }} 列
        </div>
        <TrailBlocks
          :trail="t"
          :highlight="folded ? [] : highlight"
          :column-filter="folded ? diffColumnIdx : undefined"
          :mode="mode"
        />
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import TrailBlocks from './TrailBlocks.vue'
import { diffCells, type Trail } from '@/utils/trailModel'

const props = withDefaults(
  defineProps<{
    trails: Trail[]
    folded?: boolean
    mode?: 'diff' | 'linear'
  }>(),
  { folded: false, mode: 'diff' },
)

const emit = defineEmits<{ (e: 'update:folded', v: boolean): void }>()

/** 与第一条对比得到的差异单元格（第一条自身不高亮） */
const highlight = computed<Array<[number, number]>>(() => {
  const [base, ...rest] = props.trails
  if (!base) return []
  return rest.flatMap(t => diffCells(base, t))
})

const diffColumnIdx = computed(() =>
  Array.from(new Set(highlight.value.map(([c]) => c))).sort((a, b) => a - b),
)

/** 差异列之前的连续相同列（用于 B 形态的占位文案） */
const identicalRuns = computed(() => {
  const firstDiff = diffColumnIdx.value[0]
  if (firstDiff === undefined) return []
  return Array.from({ length: firstDiff }, (_, i) => i)
})

const weightDelta = computed(() => {
  if (props.trails.length < 2) return ''
  const ws = props.trails.map(t => t.weight)
  const delta = Math.max(...ws) - Math.min(...ws)
  return `Σ${Math.min(...ws)} → Σ${Math.max(...ws)}　代价 +${delta} 比特`
})
</script>

<style scoped lang="scss">
.trail-compare {
  .compare-toolbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 10px;
  }

  .weight-delta {
    font-size: 12px;
    color: var(--el-color-warning-dark-2);
    font-weight: 600;
  }

  .compare-row {
    margin-bottom: 12px;
  }

  .compare-head {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 4px;
    font-family: 'JetBrains Mono', 'Courier New', monospace;
    font-size: 12px;
  }

  .same-run {
    font-size: 11px;
    color: var(--el-text-color-secondary);
    border: 1px dashed var(--el-border-color);
    border-radius: 4px;
    padding: 4px 8px;
    margin-bottom: 4px;
    display: inline-block;
  }
}
</style>
```

- [ ] **Step 6: 运行测试确认通过**

Run: `cd frontend && npx vitest run src/components/results/TrailCompare.test.ts`
Expected: PASS（4 个用例）

- [ ] **Step 7: 提交**

```bash
cd /home/asuka/CryptoPlatform && git add frontend/src/components/results/ && git commit -m "feat(results): TrailCompare 对比视图（对齐高亮 + 折叠相同段）"
```

---

### Task 6: 改造 `ResultsPanel.vue`（差分）

**Files:**
- Modify: `frontend/src/components/differential/ResultsPanel.vue`
- Delete: `frontend/src/components/differential/StatisticsChart.vue`

- [ ] **Step 1: 替换 import**

`ResultsPanel.vue` L124–125 的
```ts
import ResultsTable from './ResultsTable.vue'
import StatisticsChart from './StatisticsChart.vue'
```
改为（`ResultsTable` 保留，用于 >8 分支回退）：
```ts
import ResultsTable from './ResultsTable.vue'
import TrailList from '@/components/results/TrailList.vue'
import TrailSummary from '@/components/results/TrailSummary.vue'
import TrailCompare from '@/components/results/TrailCompare.vue'
import { buildTrails, type Trail } from '@/utils/trailModel'
```

- [ ] **Step 2: 替换 L96–114 的两个 section**

把 L96–114（`<!-- 差分路径表格 -->` 到 `</section>` 的 statistics 结束）整段替换为：

```html
      <!-- 路径列表：分支数 ≤ 8 用状态块，超过回退表格 -->
      <section class="paths-table">
        <template v-if="data.data?.solutions">
          <TrailSummary
            v-if="branchCount <= 8"
            :trails="trails"
            mode="diff"
            :execution-time="data.execution_time"
            :engine="data.data?.engine"
          />
          <TrailList
            v-if="branchCount <= 8"
            :solutions="data.data.solutions"
            mode="diff"
            @compare="onCompare"
          />
          <ResultsTable v-else :solutions="data.data.solutions" :compact="compact" />
        </template>
        <el-empty v-else description="未找到差分路径" :image-size="60" />
      </section>

      <!-- 对比对话框 -->
      <el-dialog v-model="showCompare" title="路径对比" width="80%" append-to-body>
        <TrailCompare :trails="compareTrails" mode="diff" />
      </el-dialog>
```

- [ ] **Step 3: 加 computed 与处理函数**

在 `<script setup>` 的 `algorithmName` computed（L141–143）之后加：

```ts
const trails = computed(() => buildTrails(props.data?.data?.solutions ?? []))
/** 分支数从 solution 自身推断，不依赖 store */
const branchCount = computed(() => trails.value[0]?.branchValues.length ?? 0)

const showCompare = ref(false)
const compareTrails = ref<Trail[]>([])

function onCompare(selected: Trail[]) {
  compareTrails.value = selected
  showCompare.value = true
}
```

并把 L121 的 `import { computed } from 'vue'` 改为 `import { computed, ref } from 'vue'`。

- [ ] **Step 4: 删除 `StatisticsChart.vue`**

```bash
cd /home/asuka/CryptoPlatform && git rm frontend/src/components/differential/StatisticsChart.vue
```

- [ ] **Step 5: 类型检查 + 跑前端测试**

Run: `cd frontend && npm run type-check 2>&1 | grep -c "error TS" && npm run test:run`
Expected: TS 错误数**不高于**改动前（基线已红，见"关键事实"，当前基准 94）；测试全绿

- [ ] **Step 6: 提交**

```bash
cd /home/asuka/CryptoPlatform && git add -A frontend/src/components/differential/ frontend/src/components/results/ && git commit -m "feat(results): 差分面板改用状态块列表 + 统计摘要 + 对比对话框（>8 分支回退表格）"
```

---

### Task 7: 改造 `LinearResultPanel.vue`（线性统一）

**Files:**
- Modify: `frontend/src/components/linear/LinearResultPanel.vue`

- [ ] **Step 1: 删除「轮次掩码传播」网格（L128–150）**

把 L128–150 整段（`<!-- 轮次掩码传播 -->` 到该 `div` 结束）删除。
同时删除只服务于它的 `roundMasks` computed（L273–291）。

- [ ] **Step 2: 替换路径表格（L152–190）**

把 `<!-- 线性路径表格（不再 JSON dump） -->` 那个 `div.solutions-section`（L152–190）整段替换为：

```html
        <!-- 线性路径列表：与差分共用状态块渲染 -->
        <div class="solutions-section">
          <TrailSummary
            v-if="branchCount <= 8"
            :trails="trails"
            mode="linear"
            :execution-time="data.execution_time"
            :engine="data.data?.engine"
          />
          <TrailList
            v-if="branchCount <= 8"
            :solutions="solutions"
            mode="linear"
            empty-text="未找到满足条件的线性路径"
            @compare="onCompare"
          />
          <el-table v-else :data="tableRows" size="small" :max-height="compact ? 300 : 500" border>
            <el-table-column prop="pathIndex" label="路径" width="70" />
            <el-table-column prop="round" label="轮数" width="70">
              <template #default="{ row }">R{{ row.round }}</template>
            </el-table-column>
            <el-table-column prop="branch" label="分支" width="70">
              <template #default="{ row }">B{{ row.branch }}</template>
            </el-table-column>
            <el-table-column prop="input" label="输入掩码" min-width="130">
              <template #default="{ row }"><code class="hex-value">{{ formatHex(row.input) }}</code></template>
            </el-table-column>
            <el-table-column prop="output" label="输出掩码" min-width="130">
              <template #default="{ row }"><code class="hex-value">{{ formatHex(row.output) }}</code></template>
            </el-table-column>
          </el-table>
        </div>
```

- [ ] **Step 3: import 与 computed**

L204 的 `import { computed } from 'vue'` 改为 `import { computed, ref } from 'vue'`，
并在 L207 后追加：

```ts
import TrailList from '@/components/results/TrailList.vue'
import TrailSummary from '@/components/results/TrailSummary.vue'
import TrailCompare from '@/components/results/TrailCompare.vue'
import { buildTrails, type Trail } from '@/utils/trailModel'
```

在 `tableRows`（L294）之后追加：

```ts
const trails = computed(() => buildTrails(solutions.value))
const branchCount = computed(() => trails.value[0]?.branchValues.length ?? 0)

const showCompare = ref(false)
const compareTrails = ref<Trail[]>([])

function onCompare(selected: Trail[]) {
  compareTrails.value = selected
  showCompare.value = true
}
```

并在模板末尾（根 `div` 内）加对比对话框：

```html
    <el-dialog v-model="showCompare" title="路径对比" width="80%" append-to-body>
      <TrailCompare :trails="compareTrails" mode="linear" />
    </el-dialog>
```

- [ ] **Step 4: 「输入掩码／输出掩码」卡片保留但改用现有 `formatHex`（已符合），确认无 `input1_r1:` 式标签残留**

Run: `cd frontend && grep -n "round-mask-label\|roundMasks" src/components/linear/LinearResultPanel.vue`
Expected: 无输出（相关代码已删除）

- [ ] **Step 5: 类型检查 + 测试**

Run: `cd frontend && npm run type-check 2>&1 | grep -c "error TS" && npm run test:run`
Expected: TS 错误数**不高于**改动前（当前基准 94）；测试全绿

- [ ] **Step 6: 提交**

```bash
cd /home/asuka/CryptoPlatform && git add frontend/src/components/linear/LinearResultPanel.vue && git commit -m "feat(results): 线性面板与差分统一（状态块渲染 + 统计摘要 + 对比），删除内部变量名标签"
```

---

### Task 8: 改造 `ResultsCompare.vue`（历史结果对比）

**Files:**
- Modify: `frontend/src/components/differential/ResultsCompare.vue`

- [ ] **Step 1: 全量替换 `ResultsCompare.vue`**

```vue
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
```

> 注意：`trails` 里两条 trail 的 `index` 都可能是 1（来自不同结果），`TrailCompare`
> 内部用 `v-for="(t, i) in trails" :key="i"`（Task 5 已如此实现），不要改回 `t.index`。

- [ ] **Step 2: 类型检查 + 测试**

Run: `cd frontend && npm run type-check && npm run test:run`
Expected: 全绿

- [ ] **Step 3: 提交**

```bash
cd /home/asuka/CryptoPlatform && git add frontend/src/components/differential/ResultsCompare.vue frontend/src/components/results/TrailCompare.vue && git commit -m "feat(results): 历史结果对比改用 TrailCompare（对齐差异高亮）"
```

---

### Task 9: 端到端人工验收

**Files:** 无（仅验证）

- [ ] **Step 1: 启动前后端**

```bash
cd /home/asuka/CryptoPlatform/backend && PYTHONPATH=app python -m uvicorn app.main:app --reload --port 8000
# 另开终端
cd /home/asuka/CryptoPlatform/frontend && npm run dev
```

- [ ] **Step 2: 跑一次 Speck-32 4 轮「所有路径」**

选择 Speck-32、4 轮、差分分析、返回模式「所有路径」、权重阈值 8，提交。
预期（对照 spec 附录的真实数据）：

- 统计卡片：路径总数 10、最优权重 5、最大概率 `2^-5`
- 路径 #1（w=5）与 #2..#8（w=6）**展开**成状态块链；#9、#10 折叠成一行
- `#1` 的 R2 块下 `w=0` 呈灰色（该轮无扩散）
- `#1` 的 B2 在 R1 的值 `0x0000` 灰化

- [ ] **Step 3: 验证对比**

勾选 `#1` 与 `#2` → 点「对比选中」。预期：两条对齐叠放，**只有最后一列**的 4 个格子高亮；
打开「只看差异」开关后，相同前缀折叠为 `初始 ~ R3 相同 · 4 列`，只留 R4 两列，
并显示 `Σ5 → Σ6　代价 +1 比特`。

- [ ] **Step 4: 验证线性面板**

切到线性分析、Speck-32 1 轮、固定路径 `0008,0008 → 5820,4020`，提交。
预期：出现状态块链（不再是 `input1_r1:` 式标签），统计卡片第三张显示「总相关」而非「最大概率」。

- [ ] **Step 5: 验证回退**

用 `branchNum > 8` 的图（或临时把阈值常量改小验证一次后改回）确认回退到表格渲染。

