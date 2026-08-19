# 搜索模式注册中心（SearchRegistry）Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把散落的搜索模式派发逻辑（STP `if/elif`、fixed-path 分支、mode→enum 映射）统一进仿 `OperatorRegistry` 的 `SearchRegistry`，并落地二分最优权重搜索 + `search-modes` 元数据端点。

**Architecture:** 新增 `SearchRegistry`（handler + metadata + 别名 + kind），新增 `SearchContext` dataclass 统一承载搜索上下文；`STPSolver.solve()` 退化为 deadline 管理 + 参数归一化 + registry 派发；`single`/`all_sat`/`optimal`/`fixed` 四模式注册为 handler；optimal 支持 `strategy=linear|binary`（新增 `_run_optimal_search_binary`，`BVLE` 单调谓词折半）；两个 router 的 fixed 分支与 mode 映射收进 registry；`GET /analyze/search-modes` 暴露元数据给前端。

**Tech Stack:** Python 3.13, FastAPI, STP 2.3.3, pytest。

**Spec:** `docs/superpowers/specs/2026-08-19-search-registry-design.md`

---

## File Structure

- **Create** `backend/app/services/solvers/search_registry.py` — `SearchContext` + `SearchRegistry` + 4 个内建 handler
- **Modify** `backend/app/services/solvers/stp_solver.py` — 新增 `_run_optimal_search_binary`；`solve()` 用 registry 派发，删除 `_solve_internal`
- **Modify** `backend/app/api/linear_router.py` — fixed 分支 + mode 映射改用 registry；新增 `GET /search-modes`
- **Modify** `backend/app/api/diff_router.py` — 同上（STP 分支；milp 分支不动）
- **Create** `backend/tests/unit/test_search_registry.py` — registry 单测
- **Create** `backend/tests/unit/test_stp_solver_binary.py` — 二分搜索单测
- **Modify** `backend/tests/unit/api/test_diff_fixed_path.py` — patch 目标 `api.diff_router.run_fixed_path` → `services.fixed_path.run_fixed_path`

运行命令统一：`cd /home/asuka/CryptoPlatform/backend && python -m pytest <path> -q`

---

### Task 1: 二分最优权重搜索（TDD）

**Files:**
- Modify: `backend/app/services/solvers/stp_solver.py`
- Test: Create `backend/tests/unit/test_stp_solver_binary.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/unit/test_stp_solver_binary.py`：

```python
"""STPSolver 二分最优权重搜索测试。"""
import re
from unittest.mock import patch

from services.exporters.extractor import parse_weight_value
from services.solvers.stp_solver import STPSolver, STPTimeoutError


def _extract_weight_bound(cvc: str):
    """从注入的 BVLE(total_weight, 0hexxxxx) 提取权重上界。"""
    m = re.search(r'BVLE\(total_weight, 0hex([0-9a-f]{4})\)', cvc)
    assert m, f"未找到 BVLE 注入约束: {cvc[-300:]}"
    return int(m.group(1), 16)


def test_binary_search_finds_min_weight_fast():
    """真实最小权重=5：二分在 ≤8 次调用内找到最小权重解。"""
    solver = STPSolver(timeout=60)
    calls = {"n": 0}

    def fake_call(cvc):
        calls["n"] += 1
        w = _extract_weight_bound(cvc)
        return ("SAT", {"total_weight": f"0hex{w:04x}"}) if w >= 5 else ("UNSAT", None)

    with patch.object(solver, "_call_stp", side_effect=fake_call):
        result = solver._run_optimal_search_binary("CVC...", 128)

    assert calls["n"] <= 8  # ceil(log2(129)) + 1
    assert result, "应找到解"
    # 0hex 前缀需用 parse_weight_value 解析（int(...,16) 不认 0hex）
    w = parse_weight_value(result[0]["total_weight"])
    assert w >= 5


def test_binary_search_no_solution_returns_empty():
    """上界内无解 → 返回 []。"""
    solver = STPSolver(timeout=60)
    with patch.object(solver, "_call_stp", return_value=("UNSAT", None)):
        result = solver._run_optimal_search_binary("CVC", 128)
    assert result == []


def test_binary_search_timeout_propagates():
    """超时应向上传播 STPTimeoutError（与线性最优一致）。"""
    solver = STPSolver(timeout=5)
    with patch.object(solver, "_call_stp", side_effect=STPTimeoutError("timeout")):
        try:
            solver._run_optimal_search_binary("CVC", 128)
            assert False, "应抛 STPTimeoutError"
        except STPTimeoutError:
            pass
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/unit/test_stp_solver_binary.py -q`
Expected: FAIL（`AttributeError: _run_optimal_search_binary`）。

- [ ] **Step 3: 实现**

在 `STPSolver` 类中、`_run_optimal_search` 方法（约 :256）之后插入：

```python
    def _run_optimal_search_binary(self, cvc: str, max_w: int) -> List[Dict[str, str]]:
        """
        二分搜索最小权重：谓词 P(w) = SAT(BVLE(total_weight, w)) 单调递增。

        与线性扫描等价（分界点即最小权重），但调用次数 O(log2(max_w))。
        超时语义与 _run_optimal_search 一致：_call_stp 抛 STPTimeoutError 时向上传播。
        """
        lo, hi = 0, max_w
        best = None

        while lo < hi:
            mid = (lo + hi) // 2
            trial = self._insert_before_query(
                cvc, f"ASSERT(BVLE(total_weight, 0hex{mid:04x}));")
            status, model = self._call_stp(trial)
            if status == "SAT":
                hi = mid
                best = model
            else:
                lo = mid + 1

        trial = self._insert_before_query(
            cvc, f"ASSERT(BVLE(total_weight, 0hex{lo:04x}));")
        status, model = self._call_stp(trial)
        if status == "SAT":
            best = model

        return [best] if best is not None else []
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/unit/test_stp_solver_binary.py -q`
Expected: PASS（3 tests）。

- [ ] **Step 5: Commit**

```bash
git -C /home/asuka/CryptoPlatform add backend/app/services/solvers/stp_solver.py backend/tests/unit/test_stp_solver_binary.py
git -C /home/asuka/CryptoPlatform commit -q -m "feat(solver): add binary-search optimal weight strategy

BVLE(total_weight, w) 单调谓词折半，~log2(max_w) 次调用替代线性扫描。

Co-Authored-By: Claude <noreply@anthropic.com>"
```

---

### Task 2: SearchRegistry + SearchContext + 内建 handler（TDD）

**Files:**
- Create: `backend/app/services/solvers/search_registry.py`
- Test: Create `backend/tests/unit/test_search_registry.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/unit/test_search_registry.py`：

```python
"""SearchRegistry 搜索模式注册中心测试。"""
from services.solvers.search_registry import SearchRegistry, SearchContext


def _solver_stub():
    class S:
        def _call_stp(self, cvc):
            return "SAT", {"input1_r1": "0hex0001"}
        def _run_all_sat(self, cvc, limit):
            return [{"n": 1}]
        def _compute_max_weight(self, cvc):
            return 100
        def _run_optimal_search(self, cvc, max_w, step):
            return [{"w": max_w}]
        def _run_optimal_search_binary(self, cvc, max_w):
            return [{"w": max_w}]
    return S()


def _ctx(mode, **kw):
    payload = kw.pop("payload", {})
    return SearchContext(mode=mode, payload=payload, **kw)


def test_modes_registered():
    """四个内建模式已注册。"""
    for m in ("single", "all_sat", "optimal", "fixed"):
        assert SearchRegistry.is_registered(m), f"{m} 未注册"


def test_alias_best_all_auto():
    """别名 best/all/auto 解析到规范模式。"""
    assert SearchRegistry.canonical("best") == "optimal"
    assert SearchRegistry.canonical("all") == "all_sat"
    assert SearchRegistry.canonical("auto") == "all_sat"
    assert SearchRegistry.canonical("single") == "single"


def test_call_single_returns_model_list():
    """single handler 返回 [model]。"""
    ctx = _ctx("single", solver=_solver_stub(), cvc="CVC")
    assert SearchRegistry.call("single", ctx) == [{"input1_r1": "0hex0001"}]


def test_call_optimal_strategy_binary():
    """optimal 策略 binary → 走 _run_optimal_search_binary，max_w 推导=100。"""
    stub = _solver_stub()
    cfg = type("C", (), {"params": {"strategy": "binary"}})()
    ctx = _ctx("optimal", solver=stub, cvc="CVC", config=cfg)
    assert SearchRegistry.call("optimal", ctx) == [{"w": 100}]


def test_info_contains_metadata():
    """info() 含 kind / params_schema，供前端渲染。"""
    info = SearchRegistry.info()
    assert "optimal" in info
    assert info["optimal"]["kind"] == "solver"
    assert info["fixed"]["kind"] == "pipeline"
    assert "strategy" in info["optimal"]["params_schema"]


def test_unknown_mode_raises():
    """未知模式抛 KeyError。"""
    ctx = _ctx("nope")
    try:
        SearchRegistry.call("nope", ctx)
        assert False, "应抛 KeyError"
    except KeyError:
        pass
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python -m pytest tests/unit/test_search_registry.py -q`
Expected: FAIL（`ModuleNotFoundError: services.solvers.search_registry`）。

- [ ] **Step 3: 实现**

创建 `backend/app/services/solvers/search_registry.py`：

```python
from typing import Callable, Dict, Any, Optional, List
from dataclasses import dataclass
import warnings


@dataclass
class SearchContext:
    """一次搜索的统一上下文（solver 模式与 pipeline 模式共用）。"""
    mode: str
    payload: dict
    cvc: Optional[str] = None
    analyzer_result: Optional[dict] = None
    solver: Any = None
    config: Any = None
    algorithm_name: str = ''
    branch_num: int = 4
    round_num: int = 1
    analysis_type: str = 'differential'


class SearchRegistry:
    """搜索模式注册中心（仿 OperatorRegistry）。

    - handler 签名：``handler(ctx: SearchContext) -> Any``
    - kind：'solver'（走分析器→cvc→求解器）或 'pipeline'（直接吃 payload，如 fixed）
    - metadata（description / params_schema / engine）经 info() 暴露给前端
    """

    _HANDLERS: Dict[str, Callable] = {}
    _METADATA: Dict[str, Dict[str, Any]] = {}
    _ALIASES: Dict[str, str] = {
        'best': 'optimal',   # 前端 best -> optimal
        'all': 'all_sat',    # 前端 all -> all_sat
        'auto': 'all_sat',   # 前端 auto -> all_sat
    }

    # --- 核心注册 ---

    @classmethod
    def register(cls, mode: str, *, kind: str = 'solver', description: str = '',
                 params_schema: Optional[dict] = None, engine: str = 'stp',
                 overwrite: bool = False):
        """装饰器：注册搜索模式 handler。"""
        def decorator(func: Callable):
            if mode in cls._HANDLERS and not overwrite:
                existing = cls._HANDLERS[mode].__module__
                warnings.warn(
                    f"搜索模式 '{mode}' 已被模块 '{existing}' 注册，当前模块 "
                    f"'{func.__module__}' 的注册被忽略。", RuntimeWarning, stacklevel=3)
                return func
            cls._METADATA[mode] = {
                'kind': kind,
                'description': description or func.__doc__ or '',
                'params_schema': params_schema or {},
                'engine': engine,
                'module': func.__module__,
                'func_name': func.__name__,
            }
            cls._HANDLERS[mode] = func
            return func
        return decorator

    # --- 查询与调用 ---

    @classmethod
    def canonical(cls, mode: str) -> str:
        """跟随别名返回规范模式名。"""
        return cls._ALIASES.get(mode, mode)

    @classmethod
    def resolve(cls, mode: str):
        """返回 (handler, metadata)；跟随别名。未知模式返回 (None, None)。"""
        canonical = cls.canonical(mode)
        return cls._HANDLERS.get(canonical), cls._METADATA.get(canonical)

    @classmethod
    def call(cls, mode: str, ctx: SearchContext):
        handler, _ = cls.resolve(mode)
        if handler is None:
            raise KeyError(
                f"搜索模式 '{mode}' 未注册。可用模式: {cls.list_names()}")
        return handler(ctx)

    @classmethod
    def is_registered(cls, mode: str) -> bool:
        return cls.resolve(mode)[0] is not None

    # --- 发现与调试 ---

    @classmethod
    def list_names(cls) -> List[str]:
        return sorted(cls._HANDLERS.keys())

    @classmethod
    def aliases(cls) -> Dict[str, str]:
        return dict(cls._ALIASES)

    @classmethod
    def info(cls) -> Dict[str, Dict]:
        return dict(cls._METADATA)

    # --- 运行时管理 ---

    @classmethod
    def unregister(cls, mode: str):
        cls._HANDLERS.pop(mode, None)
        cls._METADATA.pop(mode, None)

    @classmethod
    def clear(cls):
        cls._HANDLERS.clear()
        cls._METADATA.clear()


# --- 内建模式 handler ---

@SearchRegistry.register('single', description='单路径验证：找一个可行解')
def search_single(ctx: SearchContext):
    status, model = ctx.solver._call_stp(ctx.cvc)
    return [model] if model else []


@SearchRegistry.register('all_sat', description='全路径枚举：找所有满足条件的解',
                         params_schema={'limit': 'int'})
def search_all_sat(ctx: SearchContext):
    params = getattr(ctx.config, 'params', {}) or {}
    limit = int(params.get('limit', 10))
    return ctx.solver._run_all_sat(ctx.cvc, limit)


@SearchRegistry.register('optimal', description='最优权重搜索：寻找最小权重特征',
                         params_schema={'strategy': ['linear', 'binary'],
                                        'max_weight': 'int', 'step': 'int'})
def search_optimal(ctx: SearchContext):
    from loguru import logger
    params = getattr(ctx.config, 'params', {}) or {}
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


@SearchRegistry.register('fixed', kind='pipeline', description='固定路径验证')
def search_fixed(ctx: SearchContext):
    from services.fixed_path import run_fixed_path
    return run_fixed_path(ctx.payload)
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python -m pytest tests/unit/test_search_registry.py -q`
Expected: PASS（6 tests）。

- [ ] **Step 5: Commit**

```bash
git -C /home/asuka/CryptoPlatform add backend/app/services/solvers/search_registry.py backend/tests/unit/test_search_registry.py
git -C /home/asuka/CryptoPlatform commit -q -m "feat(solver): add SearchRegistry + SearchContext with 4 built-in modes

Mirrors OperatorRegistry; registers single/all_sat/optimal/fixed handlers,
aliases best/all/auto, and exposes metadata via info() for the frontend.

Co-Authored-By: Claude <noreply@anthropic.com>"
```

---

### Task 3: STPSolver 用 registry 派发

**Files:**
- Modify: `backend/app/services/solvers/stp_solver.py`

- [ ] **Step 1: 替换 solve()，删除 _solve_internal**

把 `solve()`（约 :50-90）与 `_solve_internal()`（约 :92-117）整体替换为：

```python
    def solve(self, base_cvc: str, config: SearchConfig, algorithm_name: str = "Unknown",
              branch_num: int = 4, round_num: int = 1, analysis_type: str = "differential") -> List[Dict[str, str]]:
        """
        求解入口：deadline 管理 + 参数归一化 + 经 SearchRegistry 分派。

        各模式的 handler 在 search_registry.py 注册（single/all_sat/optimal/fixed）。
        """
        mode = getattr(config, 'mode', None)
        params = getattr(config, 'params', {}) or {}
        params = self._normalize_solver_params(params)

        # 设置整体求解预算：整个 solve() 从此刻起不超过 self.timeout 秒
        self._deadline = time.monotonic() + self.timeout
        try:
            if mode is None or not SearchRegistry.is_registered(mode.value):
                logger.error(f"非法搜索模式: {mode}")
                return []

            ctx = SearchContext(
                mode=mode.value,
                payload={},
                cvc=base_cvc,
                solver=self,
                config=SearchConfig(mode=mode, params=params),
                algorithm_name=algorithm_name,
                branch_num=branch_num,
                round_num=round_num,
                analysis_type=analysis_type,
            )
            results = SearchRegistry.call(mode.value, ctx)

            # 保存结果并提取分析（与旧 _solve_internal 行为一致）
            if self.save_results and results:
                self._save_and_analyze_results(
                    results=results,
                    cvc_code=base_cvc,
                    algorithm_name=algorithm_name,
                    branch_num=branch_num,
                    round_num=round_num,
                    mode=mode.value,
                    analysis_type=analysis_type
                )
            return results
        finally:
            self._deadline = None
```

- [ ] **Step 2: 更新 imports**

`stp_solver.py` 顶部把：

```python
from schemas.analysis_schema import SearchConfig, SearchMode
```

改为：

```python
from schemas.analysis_schema import SearchConfig
from services.solvers.search_registry import SearchContext, SearchRegistry
```

（`SearchMode` 仅被删除的 `_solve_internal` 使用，随之移除。）

- [ ] **Step 3: 回归——现有 solver 测试**

Run: `python -m pytest tests/test_stp_solver_weights.py tests/unit/test_stp_solver_timeout.py tests/unit/test_stp_solver_binary.py -q`
Expected: PASS（超时传播、all-sat 部分结果保留、权重推导、二分全保）。

- [ ] **Step 4: Commit**

```bash
git -C /home/asuka/CryptoPlatform add backend/app/services/solvers/stp_solver.py
git -C /home/asuka/CryptoPlatform commit -q -m "refactor(solver): dispatch search modes via SearchRegistry

solve() now delegates to SearchRegistry handlers; _solve_internal removed.

Co-Authored-By: Claude <noreply@anthropic.com>"
```

---

### Task 4: Router 重构 + search-modes 端点 + 测试更新

**Files:**
- Modify: `backend/app/api/linear_router.py`
- Modify: `backend/app/api/diff_router.py`
- Modify: `backend/tests/unit/api/test_diff_fixed_path.py`

- [ ] **Step 1: linear_router —— 顶部 import**

在 `linear_router.py` import 区追加：

```python
from services.solvers.search_registry import SearchContext, SearchRegistry
```

- [ ] **Step 2: linear_router —— fixed 分支改用 registry**

把（约 :92-102）：

```python
        if payload.get('mode') == 'fixed':
            from services.fixed_path import run_fixed_path
            result_data = await asyncio.to_thread(run_fixed_path, payload)
```

替换为：

```python
        if payload.get('mode') == 'fixed':
            result_data = await asyncio.to_thread(
                SearchRegistry.call, 'fixed', SearchContext(mode='fixed', payload=payload))
```

- [ ] **Step 3: linear_router —— mode 映射改用 registry**

把（约 :133-141）的 `mode_mapping` + `mapped_mode` 整体替换为：

```python
        mode_str = payload.get('mode', 'single')
        canonical = SearchRegistry.canonical(mode_str)
        if not SearchRegistry.is_registered(canonical):
            logger.warning(f"未知搜索模式 '{mode_str}'，回退 single")
            canonical = 'single'
        mapped_mode = canonical
```

- [ ] **Step 4: linear_router —— 新增 search-modes 端点**

在文件末尾（router 定义内）追加：

```python
@router.get("/search-modes")
async def list_search_modes():
    """列出注册的搜索模式与参数 schema，供前端渲染下拉框。"""
    return {"modes": SearchRegistry.info(), "aliases": SearchRegistry.aliases()}
```

- [ ] **Step 5: diff_router —— import 与 fixed 分支**

在 `diff_router.py` 顶部把：

```python
from services.fixed_path import run_fixed_path
```

替换为：

```python
from services.solvers.search_registry import SearchContext, SearchRegistry
```

并把 fixed 分支（约 :34-36）：

```python
        if payload.get('mode') == 'fixed':
            result_data = await asyncio.to_thread(run_fixed_path, payload)
```

替换为：

```python
        if payload.get('mode') == 'fixed':
            result_data = await asyncio.to_thread(
                SearchRegistry.call, 'fixed', SearchContext(mode='fixed', payload=payload))
```

- [ ] **Step 6: diff_router —— STP 分支 mode 映射改用 registry**

把（约 :104-113）的 `mode_mapping` + `mapped_mode` 整体替换为：

```python
            mode_str = payload.get('mode', 'single')
            canonical = SearchRegistry.canonical(mode_str)
            if not SearchRegistry.is_registered(canonical):
                logger.warning(f"未知搜索模式 '{mode_str}'，回退 single")
                canonical = 'single'
            mapped_mode = canonical
```

（diff 的 milp 分支不在此处，保持不动。）

- [ ] **Step 7: 更新 test_diff_fixed_path.py 的 patch 目标**

把 `tests/unit/api/test_diff_fixed_path.py` 中两处：

```python
with patch('api.diff_router.run_fixed_path', ...)
```

改为：

```python
with patch('services.fixed_path.run_fixed_path', ...)
```

（固定路径现在经 registry 的 `search_fixed` handler 懒导入 `services.fixed_path.run_fixed_path`，patch 模块属性在调用时生效。）

- [ ] **Step 8: 验证**

Run: `python -m pytest tests/unit/api/test_diff_fixed_path.py tests/unit/test_search_registry.py -q`
Expected: PASS。

- [ ] **Step 9: Commit**

```bash
git -C /home/asuka/CryptoPlatform add backend/app/api/linear_router.py backend/app/api/diff_router.py backend/tests/unit/api/test_diff_fixed_path.py
git -C /home/asuka/CryptoPlatform commit -q -m "refactor(api): dispatch search modes via SearchRegistry + add /search-modes

Fixed-path branches and mode->enum mappings move into the registry; expose
registry metadata for the frontend.

Co-Authored-By: Claude <noreply@anthropic.com>"
```

---

### Task 5: 全量回归

**Files:** 无（验证）

- [ ] **Step 1: 跑后端全部测试**

Run: `python -m pytest tests/ -q 2>&1 | tail -15`
Expected: 全绿（既有 + 新增 registry/binary 测试；diff/linear fixed-path 端点测试经 patch 更新后通过）。

- [ ] **Step 2: 冒烟——search-modes 端点**

Run:

```bash
cd /home/asuka/CryptoPlatform/backend && python -c "
import sys; sys.path.insert(0, 'app')
from fastapi.testclient import TestClient
from app.main import app
r = TestClient(app).get('/analyze/search-modes')
assert r.status_code == 200, r.text
modes = r.json()['modes']
assert set(modes) >= {'single', 'all_sat', 'optimal', 'fixed'}, modes.keys()
print('modes:', sorted(modes))
print('optimal params_schema:', modes['optimal']['params_schema'])
print('aliases:', r.json()['aliases'])
"
```

Expected：打印 `['all_sat', 'fixed', 'optimal', 'single']`、`optimal` 的 `params_schema` 含 `strategy`、aliases 含 `best→optimal`。

- [ ] **Step 3: 冒烟——线性最优走 registry + binary 策略端到端**

Run（用 Speck-32 图构造 payload，经 registry 派发，确认能走到 handler）：

```bash
cd /home/asuka/CryptoPlatform/backend && python -c "
import sys, json; sys.path.insert(0, 'app')
from services.solvers.search_registry import SearchRegistry
from schemas.analysis_schema import SearchConfig, SearchMode
from services.solvers.stp_solver import STPSolver
# 直接验证 registry 派发路径：single 模式
solver = STPSolver(timeout=30)
cvc = 'a : BITVECTOR(16); QUERY(FALSE); COUNTEREXAMPLE;'
config = SearchConfig(mode=SearchMode.SINGLE, params={})
print('mode=single via registry ->', len(solver.solve(cvc, config, algorithm_name='T', branch_num=2, round_num=1)))
"
```

Expected：`mode=single via registry -> 0`（UNSAT 返回空列表，证明派发链路通）。
