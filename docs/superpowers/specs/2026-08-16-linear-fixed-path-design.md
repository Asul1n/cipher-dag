# 线性固定路径分析设计

日期：2026-08-16
状态：已确认（核心范围：后端 + 前端启用 + 展示；「在图上标记」后续加）
分支：feature/milp-auto-search

## 背景

平台已有差分固定路径验证（`FixedDifferentialStpHandler`）：固定 ΔX→ΔY，枚举所有中间轨迹，计算 Pr[ΔX→ΔY] = Σ 2^-w。`services/fixed_path/__init__.py` 的 `FIXED_HANDLERS` 注册表里预留了注释占位 `# ('linear', 'stp'): FixedLinearStpHandler`。

前端 `FixedModePanel.vue` 的分析类型选择器已有 `linear` 选项但 `disabled: true`（"追踪线性掩码传播（后续版本）"）。

线性分析器 `StpLinearAnalyzer` 已迁移到 `BaseGraphParser`（与 diff 对齐），为加 fixed-path 打下基础。

## 目标

实现线性固定路径分析：固定输入掩码 ΓX 和输出掩码 ΓY，枚举所有连接它们的中间线性轨迹，计算总相关 Σ 2^-w。完全镜像差分固定路径的实现模式。

## 设计

### 概念

- 固定 `ASSERT(input{i}_r1 = ΓX_i)` 与 `ASSERT(output{i}_rN = ΓY_i)`。
- `solver.run_fixed_path(cvc, limit)` 枚举中间轨迹（该方法引擎无关，直接复用）。
- 每条轨迹 correlation = 2^-weight，总相关 = Σ 2^-weight。
- 无轨迹 → `is_impossible`（该掩码组合下无线性特征）。

### 后端

**1. `StpLinearAnalyzer` 补 fixed-path 三件套**（镜像 `StpDiffAnalyzer`）：
- `set_fixed_path(input_mode, input_diff, output_diff)`：存 `self._fixed_path`。
- `_normalize_branch_diff(diff, width_hex)`：branch 模式（list）逐项规范化 / state 模式（string）按分支位宽切分 → 逐分支 hex 字符串列表。
- `_apply_fixed_path_constraints()`：逐分支注入 `ASSERT(input{i}_r1 = 0hex...)` 与 `ASSERT(output{i}_rN = 0hex...)`；分支数不匹配抛 `ValueError`。
- `after_parse()` 中在 `apply_constraints()` 之后调用 `_apply_fixed_path_constraints()`。

**2. 新文件 `services/fixed_path/linear_stp.py`**：`FixedLinearStpHandler`（镜像 `FixedDifferentialStpHandler`）：
- 从 payload 读 `inputMode`/`inputDiff`/`outputDiff`（缺失抛 `ValueError`），`solverConfig.timeout`/`pathLimit`。
- `StpLinearAnalyzer(payload)` + `set_user_constraints` + `set_fixed_path` → `parse()` 生成 CVC。
- `_extract_io_map(analyzer)`：读 `_input_idx`/`_output_idx` 按 idx 升序 → `{"inputs": [...], "outputs": [...]}`。
- `solver.run_fixed_path(cvc, limit)` 枚举；`STPTimeoutError` → 用 partial_results + timeout=True。
- `_trail_weight(model)`：读 `total_weight` → `parse_weight_value`。
- 计算 `total_correlation = Σ 2^-weight`、`correlation_power2 = 2^-(-log2(corr))`。
- 额外派生 LinearResultPanel 需要的结构化字段（从固定的 input/output 掩码 + 首条轨迹）：
  - `input_masks`/`output_masks`：固定掩码逐分支列表
  - `round_masks`：每轮 `{input{b}_r{r}, output{b}_r{r}}`
  - `total_bias`：= `correlation_power2`
- 返回 `{"engine": "stp", "domain": "linear", "solve_status", "total_correlation", "correlation_power2", "trail_count", "is_impossible", "solutions", "round_num", "io_map", "timeout", "input_masks", "output_masks", "round_masks", "total_bias"}`。

**3. `services/fixed_path/__init__.py`**：`FIXED_HANDLERS` 注册 `('linear', 'stp'): FixedLinearStpHandler`。

**4. `linear_router.py`**：入口处 `if payload.get('mode') == 'fixed':` → `run_fixed_path(payload)`，包成 `UniversalAnalysisResponse`（domain=LINEAR, task_type=LINEAR_FIXED_PATH）。镜像 diff_router。

### 前端

**1. `api/analyze/linear.ts`**：
- 复用 `FixedPathParams`（从 diff.ts 导出）。
- `buildLinearFixedPathExtras(fp)` → `{domain: 'linear', inputMode, inputDiff, outputDiff, searchDepth, maxActiveSBoxes, threshold}`。
- `startLinearAnalysis(mode, fixedPath?)` 支持 `'fixed'`：注入 extras，POST `/analyze/linear`。

**2. `FixedModePanel.vue`**：
- `analysisTypeOptions` 的 `linear` 去掉 `disabled: true`。
- `submitAnalysis()` 按 `store.fixedParams.analysisType` 分派：`'linear'` → `useLinearAnalysisService().startLinearAnalysis('fixed', fixedPath)`，否则走 diff 服务。
- 标签随类型切换：线性 `输入掩码/输出掩码`，差分 `输入差分/输出差分`（`inputLabel`/`outputLabel`/`summaryItems` 改为 computed）。
- `buildFixedPath()` 对线性也适用（字段名一致）。

**3. `LinearResultPanel.vue`**：加 fixed-path 摘要区（镜像 `ResultsPanel` 的 `fixed-path-summary`）：
- `v-if="data.data?.total_correlation !== undefined"` 显示：总相关 `total_correlation`、`≈ correlation_power2`、轨迹数 `trail_count`、`is_impossible` 提示条。
- 现有 masks/bias/solutions 表格继续复用（fixed handler 返回了这些结构化字段）。

### 不做（本轮范围外）

- 「在图上标记」路径可视化（`pathVizStore`）——后续加。
- MILP 引擎的线性固定路径——后续加。

## 文件清单

| 文件 | 动作 |
|------|------|
| `backend/app/services/analyzers/stp_linear_analyzer.py` | 加 fixed-path 三件套 + after_parse 调用 |
| `backend/app/services/fixed_path/linear_stp.py` | 新建 `FixedLinearStpHandler` |
| `backend/app/services/fixed_path/__init__.py` | 注册 `('linear','stp')` |
| `backend/app/api/linear_router.py` | `mode=='fixed'` 分派 |
| `frontend/src/api/analyze/linear.ts` | fixed 模式支持 |
| `frontend/src/views/analysis-modes/FixedModePanel.vue` | 启用 linear + 分派 + 标签 |
| `frontend/src/components/linear/LinearResultPanel.vue` | fixed-path 摘要区 |

## 验证

1. 后端端到端：LEA-128 固定输入/输出掩码请求 → SAT 枚举多条轨迹、`total_correlation`/`correlation_power2`/`trail_count`/`is_impossible` 正确、结构化字段存在。
2. 不可能场景：固定到不可达的掩码组合 → `is_impossible: true`、`solve_status: 'unsat'`。
3. 前端：`vue-tsc` 无 LinearResultPanel/FixedModePanel 错误；vitest 回归通过。
4. 既有差分固定路径回归不受影响。
