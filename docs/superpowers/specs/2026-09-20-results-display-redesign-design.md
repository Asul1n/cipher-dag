# 分析结果展示改版设计：逐轮状态块 + 分层展开 + 路径对比

日期：2026-09-20
状态：待评审
范围：前端结果展示（差分 + 线性）。后端仅在"附带修复"一节所列的一处可选改动。

## 1. 背景与问题

用户反馈"结果展示不利于阅读和观察"。排查现状（`frontend/src/components/differential/ResultsPanel.vue`、
`ResultsTable.vue`、`StatisticsChart.vue`、`components/linear/LinearResultPanel.vue`）确认的具体缺陷：

1. **扁平表格**：`ResultsTable.vue` 把 `flattenSolutions()` 的结果铺成一张 `el-table`，每行是
   (路径, R{n}, B{n}, 输入, 输出)。一条 4 轮 2 分支路径 = 8 行，16 轮 = 32 行；分页 `pageSize = 20`
   会把**同一条路径切到两页**。轮与轮之间只能靠上下对行来读。
2. **统计被主界面隐藏**：`ResultsDrawer.vue` 传 `:compact="true"`，而 `ResultsPanel.vue` 的
   `<section class="statistics" v-if="!compact">` 因此永不渲染——抽屉才是用户主要看结果的地方，
   却看不到权重直方图和「最优权重／最大概率」。
3. **权重/概率表示不统一**：表格里权重是 `parseInt(hex,16)` 的十进制（`5`），统计卡片是 `2^-5`。
4. **线性面板更差**：`LinearResultPanel.vue` 的「轮次掩码传播」网格直接把内部变量名当标签印出来
   （`input1_r1:` / `output1_r1:`）；线性面板也没有任何统计卡片或权重直方图。
5. **对比名不副实**：`ResultsCompare.vue` 只是把两张独立表格并排，没有对齐、没有差异标注。

关键观察：差分与线性的数据结构**同构**——都是"每轮、每分支、一个 16/32 位值"，
外加每轮权重。因此两者应共用同一套渲染。

## 2. 设计决策（已与用户逐项确认）

| 决策点 | 结论 |
|---|---|
| 主体渲染 | **逐轮状态块链**：列＝状态（初始 → 各轮输出），行＝分支，块角标该轮权重。替代扁平表 |
| 全 0 处理 | 全 0 的格子灰化（`opacity` 降低），保留位置不隐藏 |
| 多路径排布 | **分层**：`weight ≤ w_min + 1` 的路径展开成状态块链；其余折叠为一行（`#序号　w　2⁻ʷ　输入 → 输出`），点击展开 |
| 分页 | 保留，每页 20 条；路径已按权重升序，故展开的那批恒定在第 1 页 |
| 线性处理 | **与差分统一**：共用渲染组件；隐藏内部变量名；补上统计卡片与权重直方图（"最大概率"→"总相关"） |
| 抽屉统计 | `compact` 只影响尺寸，**不再整块隐藏**统计与直方图 |
| 分支数回退 | `branch_num > 8` 时回退现有表格（分支太多画不下）；≤8 用状态块 |
| 对比视图 | **A + B 组合**：默认上下对齐块链 + 差异高亮（A）；相同段可一键折叠（B） |
| 对比选中方式 | 两种都支持——结果内勾选两条路径；历史记录里选两条结果（改造现有入口） |

## 3. 组件设计

原则：渲染层与数据解析层分离；纯展示组件不依赖任何 store，便于单测。

### 3.1 新增：`frontend/src/utils/trailModel.ts`

把 STP 赋值字典转成结构化 trail。复用现有 `utils/diffResults.ts` 的解析思路
（`extractVariables` 的 `^(input|output)(\d+)_r(\d+)$` 正则），但产出结构化数据而非扁平行。

```ts
export interface Trail {
  index: number                // 1-based 序号
  weight: number               // total_weight
  branchValues: string[][]     // [branchIdx][stateIdx]，stateIdx 0=初始，r=第 r 轮输出
  perRoundWeight: number[]     // 长度 = 轮数；第 r 轮所有权重变量之和
}

export function buildTrails(solutions: Array<Record<string,string>>,
                            roundNum: number, branchNum: number): Trail[]

export function expandThreshold(trails: Trail[]): number
// 返回 w_min + 1；w_min = min(weight)，**取整个结果集而非当前页**
// （否则翻页会改变展开集合）。trails 为空时返回 0。

export function isExpanded(trail: Trail, threshold: number): boolean
```

状态序列拼接规则：`branchValues[b] = [input{b}_r1, output{b}_r1, output{b}_r2, …, output{b}_rN]`。
（已验证：`output{b}_r{r}` 恰等于下一轮 `input{b}_r{r+1}`。）

每轮权重归一化规则：对 solution 的键取
`/^(w_val_|weight_)/` 且以 `_r{r}` 结尾、且**排除** `total_weight` 的值，求和。
- 差分为 `w_val_<node>_r{r}`（每轮一个 modadd）
- 线性为 `weight_<coeffVar>_r{r}`（每轮可能多个 modadd → 多个权重变量，故要求和）

> 实现时须用真实 CVC 输出核对这条命名规则（差分见
> `backend/app/services/operators/stp/stp_diff/nonlinear.py:139`；线性见
> `stp_linear/nonlinear.py` 的 `weight_{z_var}`）。

### 3.2 新增：`frontend/src/components/results/TrailBlocks.vue`

纯展示组件 —— 一条 trail 的状态块链。Props：

```ts
defineProps<{
  trail: Trail
  labels?: string[]                        // 分支标签，默认 ['分支 1', ...]
  highlight?: Array<[number, number]>      // 需高亮的 [stateIdx, branchIdx]，对比视图用
  mode: 'diff' | 'linear'                  // 仅影响标题文案与数值前缀
}>()
```

无 store 依赖、无网络请求 → 可单测（渲染给定 trail 断言 DOM 结构与高亮集合）。

### 3.3 新增：`frontend/src/components/results/TrailRow.vue`

一条路径的一行：头部（`#序号`、`w=权重`、`2⁻ʷ`、`输入 → 输出`）+（展开时）`TrailBlocks`。
含展开/折叠开关与可选勾选框（供对比选中）。

### 3.4 新增：`frontend/src/components/results/TrailList.vue`

路径列表：调用 `buildTrails`/`expandThreshold` 决定展开集合，渲染 `TrailRow`，处理分页与勾选。
勾选满 2 条时启用「对比」按钮。

### 3.5 新增：`frontend/src/components/results/TrailSummary.vue`

统计卡片（路径总数 / 最优权重 / 最大概率或总相关）+ 权重直方图（复用现有 `StatisticsChart.vue`
的 ECharts 逻辑，抽出为共用组件）。差分与线性共用，仅文案与推导不同。

### 3.6 新增：`frontend/src/components/results/TrailCompare.vue`

对比视图，接受 2..N 条 `Trail`：

- **A 形态（默认）**：上下按轮对齐叠放 `TrailBlocks`，差异单元格高亮；
  差异判定 = 同 `stateIdx` 同 `branchIdx` 的值不同。
- **B 形态（开关切换）**：相同的前缀/后缀段折叠为 `初始 ~ R{k} 相同 · n 列`，只摊开不同的轮，
  并给出总权重之差（如 `Σ5 → Σ6，代价 +1 比特`）。
  此处"相同"按**值**判定：某状态列上两条 trail 的所有分支值都相等即为相同列；
  连续相同列合并为一个折叠段。

数据条数不等（不同轮数）时按较短对齐，多出的轮整段标为"仅 A 有"。

### 3.7 改造：`ResultsPanel.vue` / `LinearResultPanel.vue`

- `branchNum ≤ 8` → `TrailSummary` + `TrailList`
- `branchNum > 8` → 保留现有 `ResultsTable`（回退）
- 统计区块去掉 `v-if="!compact"`
- 线性面板删除「轮次掩码传播」网格（被 `TrailBlocks` 取代）

### 3.8 改造：`ResultsCompare.vue` 与历史记录入口

`ResultsCompare.vue` 改为渲染 `TrailCompare`（把选中的两条结果的 trail 合并传入），
而非并排两张表。历史记录里"选中 ≥2 条 → 对比"的现有入口保留。

## 4. 数据流

```
后端 solutions: Array<Record<string,string>>   （不变）
        │
        ▼  utils/trailModel.ts: buildTrails()
   Trail[]  ──► TrailList  ──► TrailRow ──► TrailBlocks
        │
        ├──► TrailSummary（权重直方图 + 卡片）
        └──► TrailCompare（选中 2 条 → 对齐 + 差异高亮）
```

后端**不改**（除第 6 节的可选项）。

## 5. 测试策略

- `utils/trailModel.ts` 单测（vitest）：
  - 用**真实** solution dict（从 Speck-32 4 轮最优解拷贝，见附录）断言状态序列拼接正确
  - 每轮权重求和正确（含线性"一轮多权重变量"的情形）
  - `expandThreshold` 返回 `w_min + 1`；`isExpanded` 边界（等于阈值 → 展开）
  - 空 solutions 不崩
- 组件测试：
  - `TrailBlocks` 渲染出的块数 = 轮数+1；全 0 块带灰化类；`highlight` 命中的块带高亮类
  - `TrailCompare` 在 A 形态下高亮集合恰为差异单元格；B 形态下相同段被折叠
- 回归：现有前端测试（`frontend/src/api/analyze/*.test.ts`）保持通过
- 人工验收：用 Speck-32 4 轮真实结果核对——展开 8 条（w=5 一条 + w=6 七条）、其余折叠；
  对比 #1 与 #2 时只高亮末轮

## 6. 明确不做（已确认延后）

排查中发现一个独立的显示缺陷：MILP 引擎的结果放在 `found_paths` 字段，而
`ResultsPanel.vue` 只读 `solutions`，于是 MILP 结果落到 `el-empty description="未找到差分路径"`，
但同一次操作的 toast 却报"找到 N 条路径"。

**用户已确认本次不处理**，留待后续单独修（需在面板侧兼容 `found_paths`，或后端统一字段）。
本次实现范围仅限 STP 引擎的 `solutions` 路径。

## 7. 不包含

- 画布可视化改造（`PathMarkToolbar.vue` / `usePathVisualization.ts` / 徽标渲染）
- 搜索语义与后端求解逻辑（`all_sat` 升序枚举已于 commit `d575b22` 完成）
- 状态块的逐比特展开视图（只显示十六进制值，不画比特网格）

## 附录：验收用真实数据

Speck-32 4 轮，`all_sat` limit=10 / maxWeight=8 的前四条（`branchValues` 已按
`[初始, R1后, R2后, R3后, R4后]` 排好）：

| # | w | B1 | B2 | 每轮权重 |
|---|---|---|---|---|
| 1 | 5 | 2800 0040 8000 8100 8000 | 0010 0000 8000 8102 840A | 2,0,1,2 |
| 2 | 6 | 2800 0040 8000 8100 8200 | 0010 0000 8000 8102 860A | 2,0,1,3 |
| 3 | 6 | 0A04 0010 0000 8000 8102 | 0804 2000 8000 8002 8108 | 3,1,0,2 |
| 4 | 6 | 2800 0040 8000 8100 8004 | 0010 0000 8000 8102 840E | 2,0,1,3 |

对比验收点：#1 与 #2 前 3 轮（含初始）完全相同，差异仅在 R4 的 B1 与 B2，
且末轮权重 2 → 3（代价 +1 比特）。
