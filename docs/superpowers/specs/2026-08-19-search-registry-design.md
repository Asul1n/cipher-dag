# 搜索模式注册中心（SearchRegistry）设计

日期：2026-08-19
状态：已确认
范围：后端搜索模式统一注册化 + 二分搜索策略 + 前端 metadata 联动

## 1. 背景与目标

当前搜索模式的派发逻辑分散在四处，新增一种模式要在多个文件里改 if/elif：

| 位置 | 现状 |
|---|---|
| `STPSolver._solve_internal`（stp_solver.py:92-116） | `if/elif` 按 `SearchMode` 派发 single/all_sat/optimal |
| `_run_optimal_search`（stp_solver.py:236-256） | 最优搜索**硬编码线性扫描**权重 |
| `run_fixed_path`（services/fixed_path/__init__.py） | 独立函数，`linear_router` 与 `diff_router` 各有一份 `mode=='fixed'` 散落分支 |
| `diff_router` | 另有 STP/MILP 引擎分派；`milp_solver` 自有一套 mode 处理 |

目标：仿 `OperatorRegistry`，把搜索模式做成注册组件——模式 → handler + metadata + 别名，
新增模式只需注册一个 handler；metadata 驱动前端自动展示可用模式。

## 2. 设计决策（已与用户确认）

| 决策点 | 结论 |
|---|---|
| 注册粒度 | **顶层模式**（single/optimal/all_sat/fixed）；引擎差异留在分析器层，不统一 MILP |
| 二分搜索 | 作为 optimal 的 `params.strategy`（`linear`/`binary`），默认 `linear` 保持现状 |
| 前端联动 | 注册表 metadata 通过新端点驱动前端模式/策略下拉框 |
| fixed 模式 | 注册为 `kind='pipeline'` handler（读 `ctx.payload`），不硬塞进 solver 签名 |

## 3. 核心抽象

### 3.1 `SearchContext`（dataclass）

统一承载一次搜索需要的上下文，solver 模式与 pipeline 模式共用：

```python
@dataclass
class SearchContext:
    mode: str
    payload: dict                       # 原始请求（fixed 模式用）
    cvc: Optional[str] = None           # solver 模式用（分析器生成）
    analyzer_result: Optional[dict] = None
    solver: Optional[STPSolver] = None
    config: Optional[SearchConfig] = None
    algorithm_name: str = ''
    branch_num: int = 4
    round_num: int = 1
    analysis_type: str = 'differential'   # 'differential' | 'linear'
```

### 3.2 `SearchRegistry`（新文件 `backend/app/services/solvers/search_registry.py`）

仿 `OperatorRegistry`，但不强约束统一签名（pipeline 与 solver 模式入参不同），
通过 `kind` 区分。提供：

- `register(mode, *, kind, description, params_schema, engine, overwrite)` —— 装饰器
- `resolve(mode)` —— 跟随别名返回 `(handler, metadata)`
- `call(mode, ctx)` —— 调用 handler
- `list_names()` / `info()` —— 前端用；`is_registered` / `unregister` / `clear`
- `_ALIASES = {'best': 'optimal', 'all': 'all_sat'}`

## 4. 注册的模式

| mode | kind | params_schema | handler 行为 |
|---|---|---|---|
| `single` | solver | — | `solver._call_stp(cvc)`，SAT 返回 model，UNSAT 返回 [] |
| `all_sat` | solver | `limit: int` | `solver._run_all_sat(cvc, limit)` |
| `optimal` | solver | `strategy: [linear, binary]`, `max_weight: int`, `step: int` | 推导 max_w → 按 strategy 分派 |
| `fixed` | pipeline | — | `run_fixed_path(ctx.payload)` |

`optimal` handler 内部：
```python
params = ctx.config.params
strategy = params.get('strategy', 'linear')
max_w = int(params.get('max_weight', 0))
step = int(params.get('step', 1))
if max_w <= 0:
    computed = ctx.solver._compute_max_weight(ctx.cvc)
    max_w = computed if computed > 0 else 128
    logger.info(f"未指定 max_weight，推导上界 max_w={max_w} (computed={computed})")
if strategy == 'binary':
    return ctx.solver._run_optimal_search_binary(ctx.cvc, max_w)
return ctx.solver._run_optimal_search(ctx.cvc, max_w, step)
```

## 5. 二分搜索（optimal 的 binary 策略）

新增 `STPSolver._run_optimal_search_binary(cvc, max_w)`：

- 单调谓词：`ASSERT(BVLE(total_weight, 0hex{w:04x}))`（`≤ w` 有解 → `≤ w'`（w'>w）也有解）
- 二分找最小 w，`~log2(max_w)` 次 `_call_stp` 调用（max_w=128 → ~7 次，替代最多 129 次）
- 返回与线性扫描相同的解（分界点即最小权重）
- 超时语义：`_call_stp` 抛 `STPTimeoutError` 时保留已收集结果向上传播（与现有 `_run_optimal_search` 一致）

## 6. 分层职责（重构后）

- **`SearchRegistry`**：唯一知道"模式 X 怎么跑"的地方（handler + metadata + 别名 + kind）
- **`STPSolver`**：保留原子原语（`_call_stp` / `_run_all_sat` / `_run_optimal_search` / `_run_optimal_search_binary` / `_compute_max_weight` / `_insert_before_query` / 阻断构造），`solve()` 退化为 deadline 管理 + 参数归一化（`_normalize_solver_params`）+ 构造 `SearchContext` 并调 `SearchRegistry.call`。
- **Router（linear_router / diff_router）**：按 `kind` 搭上下文——
  - `pipeline`（fixed）：`SearchRegistry.call(mode_str, SearchContext(mode=mode_str, payload=payload))`
  - `solver`：先 `(handler, meta) = SearchRegistry.resolve(mode_str)`（跟随别名得规范模式），再建分析器 → parse 得 cvc → 建 solver + `SearchConfig(mode=SearchMode(规范模式), params=...)` → `solver.solve(cvc, config, ctx)`；`solve()` 内部经 `SearchRegistry.call(config.mode.value, ctx)` 分派到 handler
  - 即：`mode_str→SearchMode` 的映射与 `best/all` 别名全部由注册表解析，router 不再自带 if/elif

## 7. 前端联动（metadata 驱动）

- 新增端点 `GET /analyze/search-modes`，返回 `SearchRegistry.info()`：
  `{mode: {description, kind, engine, params_schema}}`
- 前端 `AutoModePanel` 从该端点渲染模式/策略下拉框；新注册的模式自动出现。
- 前端改动为独立子任务，不阻塞后端注册化。

## 8. 测试

- **registry 单测**（新 `backend/tests/unit/test_search_registry.py`）：
  注册/别名（best→optimal）/list_names/info 结构
- **二分搜索单测**（新 `backend/tests/unit/test_stp_solver_binary.py`）：
  mock `_call_stp`，断言返回最小权重解、调用次数 `≤ ceil(log2(max_w))+1`
- **回归**：现有 `test_stp_solver_weights.py`、`test_stp_solver_timeout.py`、线性/差分 solver 相关测试全绿
- **router 冒烟**：linear_router fixed 分支走 registry pipeline handler（可选）

## 9. 不做的（YAGNI）

- 不统一 MILP 引擎维度（方案 A 边界；`milp_solver` 保持现状）
- 不把 fixed 硬塞进 solver 统一签名（`kind='pipeline'`）
- 不抽象 `_run_all_sat` / 线性最优的内部实现（它们是原语，不是模式）
- 不改动 `SearchMode` 枚举语义；`_solve_internal` 的 if/elif 由 registry 取代
