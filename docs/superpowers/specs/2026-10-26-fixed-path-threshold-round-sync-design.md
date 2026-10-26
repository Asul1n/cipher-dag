# 固定路径搜索：概率阈值生效与轮数联动设计

日期：2026-10-26
状态：已确认设计，待实施。

## 背景

固定路径搜索（`FixedModePanel.vue`，场景「固定路径」）当前有三个问题：

1. **「搜索深度」是死参数**：前端默认 8，随 payload 发送 `searchDepth`，但
   `backend/app/services/fixed_path/*_stp.py` 不读取；引擎实际轮数一直是
   `basicParams.roundNum`（密码设置里的轮数）。用户看到 8、实际跑 5 的情况会发生。
2. **「最大活跃 S-box 数」是死参数**：后端从未读取，纯 UI 负担。
3. **「概率阈值」是死参数**：`threshold` 字符串（默认 `2^-32`）只被塞进 payload，
   后端不读；真正生效的只有另一个「权重阈值」（`weightThreshold`），且仅
   「只固定一端 + 枚举」时有效。

用户要求：
- 让概率阈值真正生效；
- 删除最大活跃 S-box；
- 搜索深度与密码设置轮数保持一致；
- 修改搜索深度时弹窗确认，并同步修改密码设置的轮数。

## 关键决策

| 问题 | 决定 |
|---|---|
| 阈值语义 | 概率阈值 = 权重上限 `N`（显示 `2^-N`）；**剪枝 + 过滤**：`total_weight ≤ N` 才搜索、才返回 |
| 无阈值表示 | `N = 0` 表示不限 |
| 与现有权重阈值的关系 | 合并为一个控件，界面叫「概率阈值」，底层继续复用 `weightThreshold` 字段 |
| 搜索深度来源 | 单一事实源 `projectStore.config.roundNum`；不再单独存 `fixedParams.searchDepth` |
| 修改深度 | 输入框可编辑；确认弹窗 → 更新密码轮数；取消 → 回退原值 |
| 最大活跃 S-box | 彻底删除（UI、store、API 类型、extras、测试） |
| optimal 模式下的阈值 | 最优权重若超过 N 则返回 `unsat`（阈值内无路径） |

## 前端设计

### 搜索参数卡片

```
搜索深度   [ 5 ] 轮        ← 绑定密码设置轮数；改动时确认弹窗
概率阈值   [ 32 ] 2^-N     ← 0 = 不限；只搜/只返回 weight ≤ N
搜索策略   ○ 枚举所有轨迹  ○ 只求最优
```

- 删除「最大活跃 S-box 数」控件。
- 删除无效的「概率阈值」文本框；把原来的「权重阈值」数字输入移到该位置，
  标签改为「概率阈值」，输入值即 N，后缀显示 `2^-N`，范围 0–64，`0 = 不限`。
- 提示文案：`只保留 weight ≤ N 的轨迹；0 = 不限。枚举模式只搜阈值内的路径；
  「只求最优」在最优权重超过阈值时返回无解。`
- 结果摘要中的「权重阈值」同步改名为「概率阈值」。

### 搜索深度与密码轮数联动

- 使用 `computed` 的 getter/setter 直接绑定 `projectStore.config.roundNum`：
  - getter：返回 `projectStore.config.roundNum`。
  - setter：新值与当前值相同则直接返回；否则 `ElMessageBox.confirm`
    「搜索深度必须与密码设置轮数一致。是否将密码轮数从 X 改为 Y？」：
    - 确认 → `projectStore.updateConfig({ roundNum: 新值 })`；
    - 取消 → 不回写，输入框自然回到 `projectStore.config.roundNum`。
- 输入范围沿用密码设置：1–64。
- 提交时 `buildFixedPath()` 仍发送 `searchDepth: projectStore.config.roundNum`，
  仅用于日志溯源；后端继续以 `basicParams.roundNum` 为准。

### 移除的字段

- `useAnalysisStore.fixedParams`：删除 `searchDepth`、`maxActiveSBoxes`、`threshold`；
  保留 `weightThreshold`（语义变为概率阈值的指数 N）。
- `FixedPathParams`：删除 `maxActiveSBoxes`、`threshold`；保留 `searchDepth?`、
  `weightThreshold?`。
- `buildFixedPathExtras()`：不再输出 `maxActiveSBoxes`、`threshold`。
- 旧的 localStorage 数据即使还带这些键也不会被读取，无需迁移。

## 后端设计

### 概率阈值 → CVC 权重上限

在 `FixedDifferentialStpHandler.handle()` 与 `FixedLinearStpHandler.handle()` 中：

1. 读取 `weight_threshold = int(solver_config.get('weightThreshold', 0) or 0)`（已有）。
2. 生成 CVC 后，若 `weight_threshold > 0`，在最后一个 `QUERY(FALSE);` 前插入：
   ```
   ASSERT(BVLE(total_weight, 0hex{N:04x}));
   ```
   使用 `STPSolver._insert_before_query(cvc, stmt)`。
   - 差分分析器本身已有 `BVLE(total_weight, search_limit=128)`，加一条更严格的约束即可；
   - 线性分析器当前完全没有该上限，必须显式插入。
3. 按策略执行：
   - **只固定一端 + 枚举**：`_run_all_sat(cvc, limit, N, dedupe=...)`（已有参数，确保传 N）。
   - **两端固定 + 枚举**：`run_fixed_path(cvc, limit)`，CVC 中的上限会让求解器只产出
     `weight ≤ N` 的轨迹。
   - **optimal**：`_run_optimal_search(cvc, N, 1)`；若阈值内无 SAT 则 `unsat`。
4. 结果中的 `total_probability` / `total_correlation` 只汇总阈值内轨迹；
   `weight_threshold` 已在结果 payload 中，前端据此提示「已按 2^-N 剪枝」。

### 不变的部分

- `basicParams.roundNum` 仍是唯一轮数来源。
- 时间超时、返回条数上限 `limit`、`truncated` 语义不变。
- `truncated` 仍表示「撞返回条数上限」；阈值截断通过 `weight_threshold > 0` 单独提示。

## 结果页提示

`TrailSummary` 增加可选 `weightThreshold?: number`：当 `> 0` 时，在聚合说明中显示
「已按概率阈值 2^-N 剪枝，聚合值只是阈值内轨迹之和」。差分/线性结果面板把
`data.data?.weight_threshold` 传进去。

## 边界与错误处理

- 阈值 `N = 0`：不插入约束，行为与当前完全一致。
- 阈值大于理论最大权重：等价于不限，搜索正常完成。
- 用户修改深度后取消弹窗：深度保持密码设置原值。
- 修改密码轮数会同时影响轮函数调度与后续所有分析；弹窗文案需写明这一点。
- 前后端对 `weightThreshold` 的类型统一为非负整数；后端对缺失、非数字或负数一律按 0
  （不限）处理，避免旧客户端把 0 当错误。

## 测试

前端（Vitest）：

- 搜索参数卡片不再包含「最大活跃 S-box 数」。
- 深度输入显示密码轮数；修改并确认后 `projectStore.config.roundNum` 更新；
  取消后回退。
- 概率阈值控件读写 `fixedParams.weightThreshold`，提交 payload 携带该值。
- `buildFixedPathExtras()` 不再包含 `maxActiveSBoxes` / `threshold`。
- `TrailSummary` 在 `weightThreshold > 0` 时显示剪枝提示。

后端（pytest）：

- 两端固定：阈值 N 只返回 `weight ≤ N` 的轨迹，总概率为这些轨迹之和。
- 只固定一端 + 枚举：`_run_all_sat` 的权重上限为 N。
- optimal：最优权重 > N 时返回 `unsat`。
- 阈值 0：行为与现状一致（回归测试）。

## 验收标准

1. 固定路径面板只剩：搜索深度、概率阈值、搜索策略；无最大活跃 S-box。
2. 搜索深度始终等于密码设置轮数；修改时弹窗，确认同步、取消回退。
3. 设置 `2^-N` 后，结果只包含 `weight ≤ N` 的轨迹，总概率/总相关随之变小。
4. 两种密码域（差分/线性）、三种固定方式（只输入/只输出/两端）都遵循同一阈值语义。
5. 前端全量测试与后端相关测试通过。

## 影响文件

前端：
- `frontend/src/views/analysis-modes/FixedModePanel.vue`
- `frontend/src/views/analysis-modes/FixedModePanel.test.ts`
- `frontend/src/stores/useAnalysisStore.ts`
- `frontend/src/api/analyze/diff.ts`
- `frontend/src/api/analyze/diff.test.ts`
- `frontend/src/components/results/TrailSummary.vue`
- `frontend/src/components/differential/ResultsPanel.vue`
- `frontend/src/components/linear/LinearResultPanel.vue`

后端：
- `backend/app/services/fixed_path/differential_stp.py`
- `backend/app/services/fixed_path/linear_stp.py`
- `backend/tests/` 中固定路径相关测试
