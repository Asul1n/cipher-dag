# 固定路径差分验证功能设计

**版本:** 1.0
**日期:** 2026-08-15
**作者:** Claude Code
**状态:** 待审核

## 1. 背景与问题

### 1.1 背景

平台提供「固定路径验证」分析模式（`FixedModePanel`），用于固定输入输出差分/掩码，验证特定的传播路径。当前该功能存在设计缺陷：多套「固定输入输出差分」机制并存且互不联通，前端输入不生效，后端不解释固定路径语义。

### 1.2 现状问题清单

探索代码后确认的问题：

| # | 问题 | 证据 |
|---|------|------|
| 1 | 面板输入差分/输出差分框是装饰性的，未发送到后端 | `FixedModePanel.buildPayload()` 构建 `inputDiff`，但 `startDifferentialAnalysis`（diff.ts）忽略它、自行重建 payload；后端 `/differential` 不读取 `inputDiff`/`outputDiff` |
| 2 | 按分支输入固定 4 个分支，不随 `basicParams.branchNum` 变化 | `inputBranches`/`outputBranches` 硬编码 4 个元素 |
| 3 | 后端不解释固定路径差分，只是通用单解搜索 | `/differential` 仅做 `mode` 映射，不固定输入输出差分 |
| 4 | `impossible`/`zero-correlation` 类型是假功能 | `FixedModePanel.submitAnalysis` 中两类型被静默降级为普通差分/线性分析（TODO 注释），未调用专用端点 |
| 5 | `fixed.ts` API 服务是死代码 | `useFixedAnalysisService` 定义但全项目无组件引用 |
| 6 | 后端 `impossible` 分析器只固定第一个输入分支 | `stp_impossible_analyzer._apply_impossible_constraints()` 循环中仅处理 `idx == 1` |
| 7 | 约束管理器「快速固定输入输出差分」硬编码目标 | `targetId: 'input-1'`/`'output-1'`、宽度固定 32，无法可靠映射真实图节点 |
| 8 | 方法论说明卡片无意义 | — |

### 1.3 设计目标

1. 固定 ΔX→ΔY，后端**枚举所有中间轨迹**、计算总概率 `Pr[ΔX→ΔY] = Σ 2^-w`、**展示具体路径**（每轮每分支传播）。
2. 前端面板只保留差分分析，其余类型灰显禁用（保留扩展位）。
3. 按分支输入的分支数随 `basicParams.branchNum` 动态变化。
4. 高级约束从抽屉弹窗改为内联进面板。
5. 删除方法论说明卡片。
6. 为「线性分析」与「MILP 引擎」预留清晰扩展点。

### 1.4 范围

**本次包含：**
- 前端 `FixedModePanel` 重构（布局、分支数动态、内联高级约束、正确接线 payload）
- 后端固定路径差分实现（约束注入、轨迹枚举、概率汇总、结果返回）
- 相关测试

**本次不包含：**
- MILP 后端引擎（未实现，不做）
- 线性 / 不可能差分 / 零相关分析的实际激活（仅前端灰显预留扩展位）
- 自动搜索等其余分析模式的改动
- `fixed_router.py` 中既有的 impossible/zero-correlation 端点（保持现状，不删除也不接线）

## 2. 前端面板设计

### 2.1 重构后的 FixedModePanel 布局

```
固定路径验证（差分）
┌─────────────────────────────────────────────┐
│ ① 分析类型                                   │
│    [差分分析 ✔] 线性(灰显) 不可能差分(灰显)  │
│    零相关(灰显)          — 预留扩展位        │
├─────────────────────────────────────────────┤
│ ② 路径约束                                   │
│    输入模式: [按分支] [整轮 State]           │
│    按分支: 输入差分 N 个输入框 / 输出差分 N 个 │   ← N = basicParams.branchNum
│    整轮 State: 单个输入框 / 单个输出框        │
├─────────────────────────────────────────────┤
│ ③ 搜索参数  (保留现状)                       │
│    搜索深度 / 最大活跃S-box数 / 概率阈值     │
├─────────────────────────────────────────────┤
│ ④ 高级约束（内联，不再用抽屉）               │
│    约束列表 + [添加约束] [导入/导出] [模板]  │
├─────────────────────────────────────────────┤
│ 摘要: 输入差分 / 输出差分 / 轮数 / [执行验证] │
└─────────────────────────────────────────────┘
```

### 2.2 要点

- **去掉**：方法论说明卡片、「快速固定输入输出差分」卡片、抽屉弹窗。
- **内联高级约束**：复用现有 `ConstraintList`/`ConstraintEditor`/`ConstraintTemplates` 组件，承载方式从 `el-drawer` 改为页面内卡片。目标节点选择仍从真实图节点中选取（`ConstraintEditor` 已支持）。
- **分支数动态**：`inputBranches`/`outputBranches` 由 `basicParams.branchNum` 生成，随配置变化。
- **类型选择器**：保留，仅「差分分析」可选，其余灰显并标注「后续版本」。输入/输出标签与描述逻辑保留（`inputLabel`/`outputLabel` 等），扩展时仅需打开灰显项。
- **执行**：调用差分服务，将 `mode: 'fixed'`、`domain: 'differential'`、`inputMode`、`inputDiff`/`outputDiff` 正确放入 payload。

## 3. 数据契约

### 3.1 请求（前端 → 后端 `/differential`）

```json
{
  "basicParams": { "algorithmName": "...", "roundNum": 16, "branchNum": 4 },
  "roundFunction": { "nodes": [...], "edges": [...] },

  "mode": "fixed",
  "domain": "differential",
  "inputMode": "branch",
  "inputDiff":  ["0x1","0x2","0x0","0x0"],
  "outputDiff": ["0x0","0x0","0x0","0x8"],

  "searchDepth": 16,
  "maxActiveSBoxes": 10,
  "threshold": "2^-32",

  "solverConfig": { "engine": "stp", "timeout": 120 },

  "constraints": []
}
```

规则：
- `inputMode = "branch"` → `inputDiff`/`outputDiff` 为数组（长度 = `branchNum`）。
- `inputMode = "state"` → `inputDiff`/`outputDiff` 为单个字符串（完整状态值，后端按分支位宽切分）。
- `domain` / `engine` 为扩展位，当前固定 `differential` / `stp`。

### 3.2 响应（`data` 字段）

```json
{
  "engine": "stp",
  "domain": "differential",
  "solve_status": "sat",
  "total_probability": 3.72e-10,
  "probability_power2": "2^-31.36",
  "trail_count": 3,
  "is_impossible": false,
  "solutions": []
}
```

- `solve_status`: `sat` | `unsat` | `timeout`。
- `total_probability`: 十进制数值（规范值），`Pr[ΔX→ΔY] = Σ 2^-w`。多轨迹累加通常不是干净的 2 的幂，故以十进制为准。
- `probability_power2`: 展示用近似字符串（`≈ 2^-k`）。
- `is_impossible = true` 当无任何轨迹（`unsat`），即固定 ΔX→ΔY 为不可能差分。
- `solutions` 为原始 counterexample 解，供现有差分结果组件复用。
- **不新增**结构化 `paths` 字段——现有 `diffResults.ts`（`extractVariables`/`flattenSolutions`）与 `PathDetailCard` 已能解析 `solutions` 为轮次/分支表格。

## 4. 后端架构与实现

### 4.1 分派架构（扩展点核心）

`diff_router.py` 中 `/differential` 处理逻辑：

```
mode != 'fixed'  → 现有自动搜索流程（完全不动）
mode == 'fixed'  → 查询固定路径处理器注册表 key=(domain, engine)

('differential','stp')  → FixedDifferentialStpHandler   ← 本次实现
('linear','stp')        → (未来：线性掩码传播)           ← 预留
('differential','milp') → (未来：MILP 引擎)              ← 预留
```

新增目录 `backend/app/services/fixed_path/`：
- 处理器注册表 + 分派函数。
- 每个处理器一个文件、一个职责、清晰接口（`handle(payload) -> result`）。
- 扩展线性 = 新写一个处理器 + 注册一行；扩展 MILP 同理。`diff_router` 只做分派，不膨胀。

### 4.2 `FixedDifferentialStpHandler`（本次实现）

三步，均复用现有零件：

**① 约束注入** — `StpDiffAnalyzer.set_fixed_path(inputMode, inputDiff, outputDiff)`
- branch 模式：数组逐项映射 `input{i}_r1 = ΔX_i`、`output{i}_rN = ΔY_i`。
- state 模式：按分支位宽切分完整值后逐分支固定。
- 校验数组长度等于实际输入节点数，否则抛 `ValueError` → 400。
- 复用并修复 impossible 分析器的切片逻辑（原逻辑只固定 `idx == 1`），通用化到所有分支。

**② 轨迹枚举** — `STPSolver.run_fixed_path(cvc, limit)`
- 现有 `_run_all_sat` 按输入差分阻断；固定路径下输入与输出均已被固定约束锁定，需改为**仅按中间状态变量**（`v_*_r*`）阻断——若把输入/输出变量也阻断，会与固定约束直接冲突导致第二次即 UNSAT。仅阻断中间变量才能枚举多条连接同一 ΔX→ΔY 的中间轨迹。
- 复用 all_sat 循环骨架（`_call_stp` + `_insert_before_query`）。
- 对每条轨迹提取 `total_weight` → 轨迹概率 `2^-w`。
- 受枚举上限 `limit`（默认 100，可由实现计划按需调整）与 `solverConfig.timeout` 约束；超时沿用 `STPTimeoutError` + 部分结果模式。

**③ 结果汇总** — 处理器内完成
- `total_probability = Σ 2^-w`（十进制），并给出 `probability_power2`（`≈ 2^-k` 近似字符串）。
- 无轨迹 → `solve_status: unsat`、`is_impossible: true`、`total_probability: 0`。
- 达到枚举上限 → 返回已收集轨迹 + 提示「已达上限，结果可能不完整」。

### 4.3 搜索参数语义

`searchDepth` / `maxActiveSBoxes` / `threshold` 随 payload 传递，定位为**前端对返回轨迹的展示过滤**（按活跃 S-box 数 / 概率过滤展示，不参与求解）。后端在枚举上限内全量枚举并返回全部轨迹。

## 5. 结果展示

- **概率摘要区**（面板顶部）：总概率 `Pr[ΔX→ΔY]`（十进制 + `≈ 2^-k`）、轨迹数；`is_impossible` 时显示「该差分为不可能差分」banner。
- **轨迹展示**：复用现有 `PathDetailCard` / `ResultsTable` / `ResultsPanel`，逐条轨迹按轮次、分支展开输入输出值，并显示单条轨迹权重 w。
- 阈值 / 最大活跃S盒过滤作用于展示列表。

## 6. 错误处理与边界情况

| 场景 | 处理 |
|------|------|
| 分支数 ≠ 实际输入节点数 | 400「输入分支数与算法配置不符」 |
| 输入/输出差分缺失或格式错误 | 400，前端表单校验前置拦截 |
| 固定 ΔX→ΔY 无轨迹（UNSAT） | `is_impossible: true`、`total_probability: 0`，前端显示不可能差分 banner |
| 中间轮次约束与固定路径冲突 | UNSAT，前端提示「无满足约束与固定差分的轨迹」 |
| 枚举超时 | 复用 `STPTimeoutError` + 部分结果，返回 timeout 状态 + 已找到轨迹 |
| 达到枚举上限 | 停止并返回已收集轨迹 + 提示「已达上限，结果可能不完整」 |
| state 模式值长度与位宽不符 | 自动补齐或 400（前端校验为主） |
| 大轮数/大状态枚举爆炸 | `timeout` + 枚举上限双重兜底 |

## 7. 测试

### 7.1 后端单元测试（`backend/tests/unit/fixed_path/`）

- `set_fixed_path` 注入：branch / state 两种模式生成正确的逐分支 ASSERT（回归修复「只固定第一个分支」bug）。
- `run_fixed_path` 枚举：小型密码（2 轮 SPN 玩具）固定 ΔX→ΔY 能枚举出多条中间轨迹。
- 概率汇总：手工构造两条轨迹权重 w₁=32、w₂=32 → 总概率 `2·2^-32`，验证求和。
- 无轨迹 → `unsat` / `is_impossible`；超时 → 部分结果；分支数不匹配 → 400。

### 7.2 前端测试

- 分支输入数量随 `basicParams.branchNum` 变化。
- payload 构建：branch 模式输出数组、state 模式输出字符串。
- 类型选择器仅差分可选，其余灰显。
- 高级约束内联区正常渲染 / 增删。

### 7.3 集成

面板 → 后端 → 概率摘要 + 路径展示端到端跑通一次。

## 8. 扩展预留（后续线性 / MILP）

| 层 | 预留方式 |
|----|---------|
| 前端 | 类型选择器保留灰显项；输入/输出标签、描述逻辑按类型计算（已具备）；新增类型时打开灰显项并注册对应服务 |
| 契约 | `domain` / `engine` 字段已预留 |
| 后端 | 处理器注册表 `(domain, engine)` 分派；线性 = 新写 `linear` 处理器 + 注册一行；MILP = `engine='milp'` 分支接入统一分析器 |

## 9. 参考实现

- 现有差分分析流水线：`diff_router.py` → `StpDiffAnalyzer` → `STPSolver`
- 现有全解枚举：`STPSolver._run_all_sat`（按输入阻断，需变体按中间变量阻断）
- 现有概率/权重提取：`extract_total_weight` / `parse_weight_value`
- 现有路径展示：`frontend/src/components/differential/*`、`frontend/src/utils/diffResults.ts`
- 现有约束组件：`frontend/src/components/constraints/*`（内联复用）
