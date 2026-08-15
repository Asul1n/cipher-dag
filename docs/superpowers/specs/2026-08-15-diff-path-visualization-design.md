# 差分路径图可视化设计

**版本:** 1.0
**日期:** 2026-08-15
**作者:** Claude Code
**状态:** 待审核

## 1. 背景与目标

### 1.1 背景

平台已完成固定路径差分验证功能（见 `2026-08-15-fixed-path-differential-design.md`）：固定 ΔX→ΔY 后返回多条中间轨迹（`solutions`）+ 总概率。这些轨迹目前只在结果面板中以表格/卡片展示，未与图编辑器关联。用户希望把差分传播路径**直接标记在 X6 图编辑器上**，直观看到每个组件上差分值的传播。

### 1.2 目标

1. 固定路径差分结果可在图编辑器上可视化：活跃节点高亮 + 差分值标签。
2. 画布底部小浮动面板控制轮次（选择器 + 步进器）、轨迹切换、活跃并集。
3. 由结果面板触发（点「在图上标记」），非侵入式标记（不改节点组件）。

### 1.3 范围

**本次包含：**
- 后端固定路径响应补充 `io_map` 字段
- 前端变量解析纯函数模块
- `usePathVisualization` 组合式（标记状态与 applyMarking）
- X6 node tools 标记机制（自定义 `diff-badge` tool + `boundary` tool）
- 画布底部浮动面板 `PathMarkToolbar`
- 结果面板触发按钮 + 数据流接线
- 相关测试

**本次不包含：**
- 普通差分 / 线性分析结果的图可视化（仅固定路径差分）
- 动画自动播放的节奏控制等高级交互（仅提供步进/播放按钮）
- 边上的传播标记（仅节点级标记）
- MILP（后端未实现）

## 2. 数据契约补充

### 2.1 后端响应新增 `io_map`

`FixedDifferentialStpHandler._build_result` 的响应在现有字段基础上新增：

```json
{
  "engine": "stp",
  "domain": "differential",
  "solve_status": "sat",
  "total_probability": 3.72e-10,
  "probability_power2": "2^-31.36",
  "trail_count": 3,
  "is_impossible": false,
  "solutions": [],
  "round_num": 16,
  "io_map": {
    "inputs":  ["node_abc", "node_def"],
    "outputs": ["node_ghi", "node_jkl"]
  }
}
```

- 生成方式：`round_num` 来自 `basicParams.roundNum`。`io_map` 在 `analyzer.parse()` 之后，从 `analyzer._input_idx` / `analyzer._output_idx`（按 idx 升序）提取节点 id 列表。
- 语义：`inputs[i]` 即 `input{i+1}`，`outputs[i]` 即 `output{i+1}`。
- `round_num` 为前端轮次选择器的上限（轮次展示 1..round_num）。

## 3. 前端变量解析（纯函数模块 `frontend/src/utils/pathMapping.ts`）

```typescript
/** 解析节点在指定轮次的差分变量名；无法解析返回 null */
export function resolveNodeVar(
  node: { id: string; type: string },
  ioMap: { inputs: string[]; outputs: string[] },
  round: number
): string | null

/** 在轨迹解中查节点当前轮差分值；查不到返回 null */
export function getNodeDiff(
  trail: Record<string, string>,
  node: { id: string; type: string },
  ioMap: { inputs: string[]; outputs: string[] },
  round: number
): string | null

/** 差分值是否活跃（非零） */
export function isActive(diff: string | null): boolean
```

解析规则：
- 输入节点（node.id ∈ ioMap.inputs）→ `input{i}_r{round}`，i = 位置+1
- 输出节点（node.id ∈ ioMap.outputs）→ `output{i}_r{round}`
- 中间节点 → `v_{node.type}_{node.id.replace('-','_')}_r{round}`
- key-var / constant 类型 → 返回 null（差分恒为 0）

## 4. 标记机制（X6 node tools，非侵入式）

### 4.1 自定义 tool `diff-badge`

在 `frontend/src/config/pathTools.ts` 注册一个 X6 NodeTool，渲染节点上方的小徽标（rect + hex 值文本），配合 X6 内置 `boundary` tool（橙色高亮环）。

### 4.2 应用与清除

- 活跃节点：`node.addTools([{ name: 'boundary', args: { padding: 4, attrs: { stroke: '#f97316', strokeWidth: 2 } } }, { name: 'diff-badge', args: { value } }])`
- 非活跃节点：`node.removeTools()`
- 每次标记变化先统一 `removeTools()` 再重新 `addTools()`，保证幂等。

## 5. `usePathVisualization(graph)` 组合式

**文件:** `frontend/src/composables/usePathVisualization.ts`

状态：
- `trailIndex: number`（选中轨迹，默认 0）
- `round: number`（当前轮，1..round_num，上限来自 result.round_num）
- `showUnion: boolean`（活跃并集开关）
- `result: FixedPathResult | null`
- `visible: boolean`（浮动条是否显示）

方法：
- `open(result, trailIndex=0)`：装载结果、round=1、显示浮动条并 applyMarking
- `close()`：清除全部节点 tools、隐藏浮动条
- `setTrail(i)` / `nextTrail()` / `prevTrail()`
- `setRound(r)` / `stepForward()` / `stepBackward()`
- `toggleUnion()`
- `applyMarking()`：核心——遍历 `graph.getNodes()`，按第 3 节规则查值，`showUnion` 时活跃 = 所有轨迹任一非零，活跃节点 addTools、其余 removeTools

数据流：
```
结果面板「在图上标记」点击
  → open(result, trailIndex=0)
  → FlowCanvas 底部 PathMarkToolbar 出现 + applyMarking
  → 轮次/轨迹/并集变化 → 重新 applyMarking
  → 关闭 → close() 清除标记
```

## 6. 浮动面板 `PathMarkToolbar.vue`

**文件:** `frontend/src/components/path/PathMarkToolbar.vue`，挂载于 `FlowCanvas.vue`。

贴画布底部中央的小浮动条：
- 轮次控制：`◀ 步退` | 轮次滑杆（或 input-number 1..N，显示 `当前/N`）| `步进 ▶` | `播放 ▶▶`（自动步进，再点停止）
- 轨迹切换：`轨迹 {trailIndex+1}/{trail_count}` + `上一个/下一个`
- 活跃并集：`el-switch`「显示活跃并集」
- 关闭按钮：调用 `close()` 清除标记

仅在 `visible` 时显示（`v-if="pathViz.visible.value"`）。

## 7. 触发入口（结果面板）

在 `ResultsPanel.vue` 的 `fixed-path-summary` 概率摘要区增加按钮「🧭 在图上标记」：
- 仅当 `data.data?.total_probability !== undefined && data.data?.solutions?.length` 时显示
- 点击 → 从 `resultsStore.currentResult.data` 取 `solutions` + `io_map` + `round_num` → 调用 `usePathVisualization` 的 `open()`

## 8. 清除与边界情况

| 场景 | 处理 |
|------|------|
| 关闭浮动条 | `close()`：全部节点 removeTools，标记还原 |
| 发起新分析 | 清除标记并隐藏浮动条 |
| 图编辑增删节点 | applyMarking 只遍历现存节点；新节点无标记 |
| 轨迹解查不到某变量 | 按 0 处理（不活跃） |
| key-var / constant 节点 | 跳过（恒为 0） |
| 轮次越界 | 控件 clamp 到 1..N |
| io_map 缺失 / 非固定路径结果 | 不显示触发按钮 |
| 自动播放 | 用定时器逐步进；关闭时清理定时器 |

## 9. 测试

### 9.1 后端

- `test_fixed_path_handler.py` 补充：`io_map.inputs`/`io_map.outputs` 按 idx 排序且与 `_input_idx`/`_output_idx` 一致。

### 9.2 前端

- `pathMapping.test.ts`：输入/输出/中间节点变量解析、key-var 跳过、非零判定。
- `usePathVisualization.test.ts`：单条 vs 并集活跃计算、applyMarking 对 mock graph 的 addTools/removeTools 调用。
- `PathMarkToolbar.test.ts`：轮次步进、轨迹切换、并集开关、关闭。

### 9.3 集成

固定路径分析 → 结果面板点「在图上标记」→ 画布标记 + 浮动条出现 → 步进轮次观察传播 → 关闭清除。

## 10. 参考实现

- 图宿主：`frontend/src/layout/canvas/FlowCanvas.vue`（`useX6Graph` 提供 `graph`）
- 节点 shape：`frontend/src/config/shapes.ts`（`@antv/x6-vue-shape`）
- 现有结果展示：`frontend/src/components/differential/ResultsPanel.vue`（fixed-path-summary 区）
- 结果 store：`frontend/src/stores/useResultsStore.ts`（`currentResult`）
- 后端固定路径 handler：`backend/app/services/fixed_path/differential_stp.py`
