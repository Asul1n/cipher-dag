# 固定路径差分验证功能实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现固定路径差分验证：固定输入差分 ΔX 与输出差分 ΔY，后端枚举所有中间轨迹并计算总概率 `Pr[ΔX→ΔY] = Σ 2^-w`，前端重构「固定路径验证」面板（动态分支数、内联高级约束、正确接线）。

**Architecture:** 后端新增 `services/fixed_path/` 处理器层，按 `(domain, engine)` 注册表分派。`StpDiffAnalyzer.set_fixed_path()` 注入逐分支输入输出差分约束；`STPSolver.run_fixed_path()` 按中间状态变量阻断枚举轨迹；`diff_router` 在 `mode='fixed'` 时分派到处理器。前端重构 `FixedModePanel`：只保留差分分析（其余类型灰显预留）、分支数随 `branchNum` 动态、高级约束内联进面板、`diff.ts` 支持 fixed 模式。扩展位：`domain`/`engine` 字段 + 处理器注册表，为后续线性/MILP 预留。

**Tech Stack:** Python 3.13 / FastAPI / STP 求解器 / pytest；Vue 3 / Pinia / Element Plus / Vitest / @vue/test-utils。

**参考 spec:** `docs/superpowers/specs/2026-08-15-fixed-path-differential-design.md`

---

## 文件结构

**后端（新增/修改）：**
- 修改 `backend/app/services/analyzers/stp_diff_analyzer.py` — 新增 `set_fixed_path()` / `_apply_fixed_path_constraints()` / `_normalize_branch_diff()`
- 修改 `backend/app/services/solvers/stp_solver.py` — 新增 `run_fixed_path()` / `_extract_intermediate_vars()` / `_build_var_blocking()`
- 新增 `backend/app/services/fixed_path/__init__.py` — 处理器注册表 + `run_fixed_path()` 分派
- 新增 `backend/app/services/fixed_path/differential_stp.py` — `FixedDifferentialStpHandler`
- 修改 `backend/app/api/diff_router.py` — `mode='fixed'` 分派
- 新增测试：`backend/tests/unit/test_fixed_path_analyzer.py`、`backend/tests/unit/test_fixed_path_solver.py`、`backend/tests/unit/test_fixed_path_handler.py`、`backend/tests/unit/api/test_diff_fixed_path.py`

**前端（新增/修改）：**
- 修改 `frontend/src/components/analysis/OptionCards.vue` — 支持 `disabled` 选项
- 修改 `frontend/src/api/analyze/diff.ts` — 支持 `mode='fixed'` + 固定路径参数
- 修改 `frontend/src/views/analysis-modes/FixedModePanel.vue` — 面板重构
- 修改 `frontend/src/components/differential/ResultsPanel.vue` — 概率摘要区
- 新增测试：`frontend/src/api/analyze/diff.test.ts`、`frontend/src/views/analysis-modes/FixedModePanel.test.ts`

---

## Phase 1：后端

### Task 1: `StpDiffAnalyzer` 固定路径约束注入

**Files:**
- Modify: `backend/app/services/analyzers/stp_diff_analyzer.py`
- Test: `backend/tests/unit/test_fixed_path_analyzer.py` (新建)

**注意：** 运行测试需在 `backend/` 目录执行 `python -m pytest tests/unit/test_fixed_path_analyzer.py`（pytest 配置 `pythonpath = app`）。

- [ ] **Step 1: 写失败测试**

新建 `backend/tests/unit/test_fixed_path_analyzer.py`：

```python
"""StpDiffAnalyzer.set_fixed_path 单元测试。"""
import pytest
from schemas.algrithm_model import CipherRequest
from services.analyzers.stp_diff_analyzer import StpDiffAnalyzer


def _build_analyzer(branch_num=2, round_num=2, block_size=64):
    payload = {
        'basicParams': {
            'algorithmName': 'TEST',
            'roundNum': round_num,
            'blockSize': block_size,
            'branchNum': branch_num,
            'roundFunction': 'F',
        },
        'roundFunction': {'nodes': [], 'edges': []},
        'mode': 'fixed',
        'isLastRoundDifferent': False,
    }
    analyzer = StpDiffAnalyzer(CipherRequest(**payload))
    analyzer._input_idx = {f'in{i}': i for i in range(1, branch_num + 1)}
    analyzer._output_idx = {f'out{i}': i for i in range(1, branch_num + 1)}
    analyzer._node_meta = {}
    for i in range(1, branch_num + 1):
        analyzer._node_meta[f'in{i}'] = {
            'role': 'input', 'idx': i, 'type': 'plain-var', 'id': f'in{i}'}
        analyzer._node_meta[f'out{i}'] = {
            'role': 'output', 'idx': i, 'type': 'plain-var', 'id': f'out{i}'}
    return analyzer


class TestSetFixedPath:
    def test_branch_mode_fixes_all_branches(self):
        """branch 模式：每个分支都被固定（回归修复只固定 idx==1 的 bug）。"""
        a = _build_analyzer(branch_num=2)
        a.set_fixed_path('branch', ['0x1', '0x2'], ['0x0', '0x8'])
        a._apply_fixed_path_constraints()
        stmts = a.backend.constraints
        assert 'ASSERT(input1_r1 = 0hex00000001);' in stmts
        assert 'ASSERT(input2_r1 = 0hex00000002);' in stmts
        assert 'ASSERT(output1_r2 = 0hex00000000);' in stmts
        assert 'ASSERT(output2_r2 = 0hex00000008);' in stmts

    def test_state_mode_splits_full_state(self):
        """state 模式：完整状态按分支位宽切分后逐分支固定。"""
        a = _build_analyzer(branch_num=2)
        a.set_fixed_path(
            'state',
            '0x0000000100000002',
            '0x0000000000000008',
        )
        a._apply_fixed_path_constraints()
        stmts = a.backend.constraints
        assert 'ASSERT(input1_r1 = 0hex00000001);' in stmts
        assert 'ASSERT(input2_r1 = 0hex00000002);' in stmts
        assert 'ASSERT(output2_r2 = 0hex00000008);' in stmts

    def test_branch_count_mismatch_raises(self):
        """输入差分分支数与实际输入节点数不符时抛 ValueError。"""
        a = _build_analyzer(branch_num=2)
        a.set_fixed_path('branch', ['0x1'], ['0x0', '0x8'])
        with pytest.raises(ValueError, match='输入差分分支数'):
            a._apply_fixed_path_constraints()

    def test_no_fixed_path_is_noop(self):
        """未设置固定路径时注入为 no-op。"""
        a = _build_analyzer(branch_num=2)
        a._apply_fixed_path_constraints()
        assert a.backend.constraints == []

    def test_fixed_path_applied_after_user_constraints(self):
        """固定路径约束应注入到 backend.constraints（before QUERY）。"""
        a = _build_analyzer(branch_num=2)
        a.set_fixed_path('branch', ['0x1', '0x2'], ['0x0', '0x8'])
        a._apply_fixed_path_constraints()
        assert len(a.backend.constraints) == 4
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/unit/test_fixed_path_analyzer.py -x -q`
Expected: FAIL with `AttributeError: 'StpDiffAnalyzer' object has no attribute 'set_fixed_path'`

- [ ] **Step 3: 实现 `set_fixed_path` 与约束注入**

在 `backend/app/services/analyzers/stp_diff_analyzer.py` 中：

(a) 在 `__init__`（`self.user_constraints: List[Dict] = []` 之后）新增：

```python
        # 新增：固定路径差分配置（固定 ΔX→ΔY）
        self._fixed_path: Optional[Dict] = None
```

(b) 在 `set_user_constraints` 方法之后新增三个方法：

```python
    def set_fixed_path(self, input_mode: str, input_diff: Any, output_diff: Any) -> None:
        """
        设置固定路径差分配置（固定 ΔX→ΔY）。

        Args:
            input_mode: 'branch' 或 'state'
            input_diff: branch 模式为每分支值列表；state 模式为完整状态字符串
            output_diff: 同上
        """
        self._fixed_path = {
            'input_mode': input_mode,
            'input_diff': input_diff,
            'output_diff': output_diff,
        }
        logger.info(f"设置固定路径: mode={input_mode}, input={input_diff}, output={output_diff}")

    def _normalize_branch_diff(self, diff: Any, width_hex: int) -> List[str]:
        """将输入/输出差分规范化为逐分支十六进制字符串列表（不含前缀，长度=width_hex）。

        - 列表（branch 模式）→ 逐项规范化
        - 字符串（state 模式）→ 按分支位宽切分完整状态值
        """
        if isinstance(diff, list):
            values = diff
        else:
            hex_str = str(diff).lower()
            for prefix in ('0x', '0hex'):
                if hex_str.startswith(prefix):
                    hex_str = hex_str[len(prefix):]
            total_hex = self.block_size // 4
            hex_str = hex_str.zfill(total_hex)
            values = [hex_str[i:i + width_hex] for i in range(0, total_hex, width_hex)]

        result = []
        for v in values:
            hs = str(v).lower()
            for prefix in ('0x', '0hex'):
                if hs.startswith(prefix):
                    hs = hs[len(prefix):]
            result.append(hs.zfill(width_hex))
        return result

    def _apply_fixed_path_constraints(self) -> None:
        """注入固定输入输出差分约束：逐分支固定 input{i}_r1 与 output{i}_rN。"""
        fp = self._fixed_path
        if not fp:
            return

        width_hex = self.default_width // 4
        input_values = self._normalize_branch_diff(fp['input_diff'], width_hex)
        output_values = self._normalize_branch_diff(fp['output_diff'], width_hex)

        if len(input_values) != len(self._input_idx):
            raise ValueError(
                f"输入差分分支数 {len(input_values)} 与实际输入节点数 {len(self._input_idx)} 不符")
        if len(output_values) != len(self._output_idx):
            raise ValueError(
                f"输出差分分支数 {len(output_values)} 与实际输出节点数 {len(self._output_idx)} 不符")

        # 固定输入差分（第一轮输入）
        for nid, idx in sorted(self._input_idx.items(), key=lambda kv: kv[1]):
            var = self.get_var(nid, 1)
            self.ensure_declaration(var, self.default_width)
            self.backend.constraints.append(f"ASSERT({var} = 0hex{input_values[idx - 1]});")
            logger.info(f"固定输入差分: {var} = 0hex{input_values[idx - 1]}")

        # 固定输出差分（最后一轮输出）
        for nid, idx in sorted(self._output_idx.items(), key=lambda kv: kv[1]):
            var = self.get_var(nid, self.round_num)
            self.ensure_declaration(var, self.default_width)
            self.backend.constraints.append(f"ASSERT({var} = 0hex{output_values[idx - 1]});")
            logger.info(f"固定输出差分: {var} = 0hex{output_values[idx - 1]}")
```

(c) 在 `after_parse` 中，`self.apply_constraints()` 之后新增调用：

```python
            # 应用用户约束（新增）
            self.apply_constraints()

            # 应用固定路径差分约束（新增）
            self._apply_fixed_path_constraints()

            self._add_initial_non_zero_constraint()
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/unit/test_fixed_path_analyzer.py -q`
Expected: 5 passed

- [ ] **Step 5: 提交**

```bash
git add backend/app/services/analyzers/stp_diff_analyzer.py backend/tests/unit/test_fixed_path_analyzer.py
git commit -m "feat(fixed-path): inject fixed input/output diff constraints per branch in StpDiffAnalyzer"
```

---

### Task 2: `STPSolver.run_fixed_path` 中间轨迹枚举

**Files:**
- Modify: `backend/app/services/solvers/stp_solver.py`
- Test: `backend/tests/unit/test_fixed_path_solver.py` (新建)

- [ ] **Step 1: 写失败测试**

新建 `backend/tests/unit/test_fixed_path_solver.py`：

```python
"""STPSolver.run_fixed_path 单元测试。"""
from unittest.mock import patch
import pytest
from services.solvers.stp_solver import STPSolver, STPTimeoutError


CVC_FIXED = """
input1_r1 : BITVECTOR(32);
output1_r2 : BITVECTOR(32);
v_sbox_node_a_r1 : BITVECTOR(8);
total_weight : BITVECTOR(16);
QUERY(FALSE);
COUNTEREXAMPLE;
"""


def _model(diff, weight):
    return {
        'input1_r1': diff,
        'v_sbox_node_a_r1': '0bin00000000',
        'total_weight': f'0hex{weight:04x}',
    }


class TestRunFixedPath:
    def test_blocks_on_intermediate_vars(self):
        """阻断约束应基于中间变量（v_*_r*），且第二次调用注入阻断。"""
        solver = STPSolver(timeout=5)
        s1, s2 = _model('0hex00000001', 32), _model('0hex00000002', 33)
        calls = {"n": 0}

        def fake_call(cvc):
            calls["n"] += 1
            if calls["n"] == 1:
                return "SAT", s1
            if calls["n"] == 2:
                assert 'ASSERT(NOT((v_sbox_node_a_r1' in cvc
                return "SAT", s2
            return "UNSAT", None

        with patch.object(solver, "_call_stp", side_effect=fake_call):
            results = solver.run_fixed_path(CVC_FIXED, limit=5)

        assert len(results) == 2
        assert results[0]['total_weight'] == '0hex0020'
        assert results[1]['total_weight'] == '0hex0021'

    def test_stops_on_unsat(self):
        """无更多轨迹时返回已收集结果（空列表）。"""
        solver = STPSolver(timeout=5)
        with patch.object(solver, "_call_stp", return_value=("UNSAT", None)):
            assert solver.run_fixed_path(CVC_FIXED, limit=5) == []

    def test_preserves_partial_results_on_timeout(self):
        """超时保留已收集轨迹。"""
        solver = STPSolver(timeout=5)
        s1 = _model('0hex00000001', 32)
        calls = {"n": 0}

        def fake_call(cvc):
            calls["n"] += 1
            if calls["n"] == 1:
                return "SAT", s1
            raise STPTimeoutError("超时")

        with patch.object(solver, "_call_stp", side_effect=fake_call):
            with pytest.raises(STPTimeoutError) as exc:
                solver.run_fixed_path(CVC_FIXED, limit=5)
        assert len(exc.value.partial_results) == 1

    def test_respects_limit(self):
        """枚举受 limit 约束。"""
        solver = STPSolver(timeout=5)
        s1 = _model('0hex00000001', 32)

        with patch.object(solver, "_call_stp", return_value=("SAT", s1)):
            results = solver.run_fixed_path(CVC_FIXED, limit=3)
        assert len(results) == 3
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/unit/test_fixed_path_solver.py -x -q`
Expected: FAIL with `AttributeError: 'STPSolver' object has no attribute 'run_fixed_path'`

- [ ] **Step 3: 实现 `run_fixed_path` 与辅助方法**

在 `backend/app/services/solvers/stp_solver.py` 的 `_run_optimal_search` 方法之后新增：

```python
    def run_fixed_path(self, cvc: str, limit: int = 100) -> List[Dict[str, str]]:
        """
        固定路径差分：枚举连接固定 ΔX→ΔY 的所有中间轨迹。

        与 _run_all_sat 不同：输入/输出差分已被固定约束锁定，阻断仅针对
        中间状态变量（v_*_r*）。若把输入/输出变量也阻断，会与固定约束
        直接冲突，导致第二次调用即 UNSAT。
        """
        results = []
        current_cvc = cvc
        intermediate_vars = self._extract_intermediate_vars(cvc)

        for i in range(limit):
            try:
                status, model = self._call_stp(current_cvc)
            except STPTimeoutError as e:
                e.partial_results = results
                logger.warning(f"固定路径枚举第 {i} 次超时，已收集 {len(results)} 条轨迹")
                raise

            if status != "SAT":
                logger.info(f"固定路径枚举结束于第 {i} 次: {status}")
                break

            results.append(model)
            blocking = self._build_var_blocking(model, intermediate_vars)
            if not blocking:
                logger.warning("无法构造阻断约束，枚举提前结束")
                break
            current_cvc = self._insert_before_query(current_cvc, blocking)

        return results
```

在 `_extract_input_vars` 静态方法之后新增：

```python
    @staticmethod
    def _extract_intermediate_vars(cvc: str) -> List[str]:
        """从 CVC 声明中提取中间状态变量名（v_*_r*），用于固定路径枚举阻断。"""
        pattern = re.compile(r"(v_[A-Za-z0-9_]+_r\d+)\s*:\s*BITVECTOR")
        return list(dict.fromkeys(pattern.findall(cvc)))
```

在 `_build_input_blocking` 静态方法之后新增：

```python
    @staticmethod
    def _build_var_blocking(model: Dict[str, str], vars: List[str]) -> str:
        """按给定变量列表的当前赋值构造阻断约束。"""
        terms = []
        for var in vars:
            if var in model:
                terms.append(f"({var} = {model[var]})")

        if not terms:
            return ""

        combined = " AND ".join(terms)
        return f"ASSERT(NOT({combined}));"
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/unit/test_fixed_path_solver.py -q`
Expected: 4 passed

- [ ] **Step 5: 提交**

```bash
git add backend/app/services/solvers/stp_solver.py backend/tests/unit/test_fixed_path_solver.py
git commit -m "feat(fixed-path): enumerate intermediate trails blocking on state vars in STPSolver"
```

---

### Task 3: 固定路径处理器与注册表

**Files:**
- Create: `backend/app/services/fixed_path/__init__.py`
- Create: `backend/app/services/fixed_path/differential_stp.py`
- Test: `backend/tests/unit/test_fixed_path_handler.py` (新建)

- [ ] **Step 1: 写失败测试**

新建 `backend/tests/unit/test_fixed_path_handler.py`：

```python
"""固定路径处理器单元测试。"""
from unittest.mock import patch
import pytest
from services.fixed_path import run_fixed_path
from services.fixed_path.differential_stp import FixedDifferentialStpHandler


class TestDispatch:
    def test_unsupported_domain_raises(self):
        """不支持的 (domain, engine) 组合抛 ValueError。"""
        with pytest.raises(ValueError, match='不支持的固定路径分析类型'):
            run_fixed_path({
                'domain': 'linear',
                'solverConfig': {'engine': 'stp'},
            })

    def test_missing_diff_raises(self):
        """缺少 inputDiff/outputDiff 抛 ValueError。"""
        with pytest.raises(ValueError, match='inputDiff'):
            run_fixed_path({
                'domain': 'differential',
                'solverConfig': {'engine': 'stp'},
                'inputMode': 'state',
            })


class TestFixedDifferentialStpHandler:
    def _payload(self):
        return {
            'basicParams': {
                'algorithmName': 'T', 'roundNum': 2, 'blockSize': 64,
                'branchNum': 2, 'roundFunction': 'F',
            },
            'roundFunction': {'nodes': [], 'edges': []},
            'mode': 'fixed',
            'isLastRoundDifferent': False,
            'domain': 'differential',
            'inputMode': 'branch',
            'inputDiff': ['0x1', '0x2'],
            'outputDiff': ['0x0', '0x8'],
            'solverConfig': {'engine': 'stp', 'timeout': 30},
        }

    def test_builds_result_with_probability(self):
        """两条同权重轨迹 → total_probability = 2·2^-32。"""
        handler = FixedDifferentialStpHandler(self._payload())
        trails = [
            {'input1_r1': '0hex00000001', 'total_weight': '0hex0020'},
            {'input1_r1': '0hex00000001', 'total_weight': '0hex0020'},
        ]
        with patch('services.fixed_path.differential_stp.StpDiffAnalyzer') as MockAnalyzer, \
             patch('services.fixed_path.differential_stp.STPSolver') as MockSolver:
            inst = MockAnalyzer.return_value
            inst.parse.return_value = {'cvc': 'QUERY(FALSE);', 'file_path': 'x'}
            inst_solver = MockSolver.return_value
            inst_solver.run_fixed_path.return_value = trails

            result = handler.handle()

        assert result['solve_status'] == 'sat'
        assert result['trail_count'] == 2
        assert result['total_probability'] == pytest.approx(2 * 2.0 ** -32)
        assert result['is_impossible'] is False

    def test_no_trails_means_impossible(self):
        """无轨迹 → unsat / is_impossible。"""
        handler = FixedDifferentialStpHandler(self._payload())
        with patch('services.fixed_path.differential_stp.StpDiffAnalyzer') as MockAnalyzer, \
             patch('services.fixed_path.differential_stp.STPSolver') as MockSolver:
            inst = MockAnalyzer.return_value
            inst.parse.return_value = {'cvc': 'QUERY(FALSE);', 'file_path': 'x'}
            inst_solver = MockSolver.return_value
            inst_solver.run_fixed_path.return_value = []

            result = handler.handle()

        assert result['solve_status'] == 'unsat'
        assert result['is_impossible'] is True
        assert result['total_probability'] == 0
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/unit/test_fixed_path_handler.py -x -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'services.fixed_path'`

- [ ] **Step 3: 创建处理器与注册表**

新建 `backend/app/services/fixed_path/differential_stp.py`：

```python
"""固定路径差分验证处理器（STP 引擎）。

固定 ΔX→ΔY，枚举所有中间轨迹，计算 Pr[ΔX→ΔY] = Σ 2^-w，返回轨迹与总概率。
"""
import math
import time
from typing import Any, Dict, List
from loguru import logger
from schemas.algrithm_model import CipherRequest
from services.analyzers.stp_diff_analyzer import StpDiffAnalyzer
from services.solvers.stp_solver import STPSolver, STPTimeoutError
from services.exporters.extractor import parse_weight_value


class FixedDifferentialStpHandler:
    """固定路径差分验证（STP 引擎）。"""

    def __init__(self, payload: Dict[str, Any]):
        self.payload = payload

    def handle(self) -> Dict[str, Any]:
        start = time.time()
        input_mode = self.payload.get('inputMode', 'state')
        input_diff = self.payload.get('inputDiff')
        output_diff = self.payload.get('outputDiff')
        if not input_diff or not output_diff:
            raise ValueError("固定路径差分需要提供 inputDiff 和 outputDiff")

        solver_config = self.payload.get('solverConfig', {}) or {}
        solver_timeout = int(solver_config.get('timeout', 120))
        limit = int(solver_config.get('pathLimit', 100))

        cipher_request = CipherRequest(**self.payload)
        analyzer = StpDiffAnalyzer(cipher_request)
        analyzer.set_user_constraints(self.payload.get('constraints', []) or [])
        analyzer.set_fixed_path(input_mode, input_diff, output_diff)

        base_result = analyzer.parse()
        if not base_result or not base_result.get("cvc"):
            raise RuntimeError("CVC 约束生成失败：无有效输出")
        cvc_code = base_result["cvc"]
        logger.info(f"固定路径 CVC 生成完成: {len(cvc_code)} 字符")

        solver = STPSolver(timeout=solver_timeout)
        try:
            trails = solver.run_fixed_path(cvc_code, limit=limit)
        except STPTimeoutError as e:
            trails = e.partial_results
            timeout = True
        else:
            timeout = False

        return self._build_result(trails, round(time.time() - start, 2), timeout)

    def _build_result(self, trails: List[Dict[str, str]], execution_time: float, timeout: bool) -> Dict[str, Any]:
        total_prob = 0.0
        for model in trails:
            weight = self._trail_weight(model)
            total_prob += 2.0 ** (-weight)

        if not trails:
            solve_status = "timeout" if timeout else "unsat"
        else:
            solve_status = "sat"

        return {
            "engine": "stp",
            "domain": "differential",
            "solve_status": solve_status,
            "total_probability": round(total_prob, 12),
            "probability_power2": f"2^-{-math.log2(total_prob):.2f}" if total_prob > 0 else "0",
            "trail_count": len(trails),
            "is_impossible": (not trails and not timeout),
            "solutions": trails,
            "timeout": timeout,
        }

    @staticmethod
    def _trail_weight(model: Dict[str, str]) -> int:
        raw = model.get('total_weight')
        if raw is None:
            return 0
        try:
            return parse_weight_value(raw)
        except (ValueError, AttributeError):
            return 0
```

新建 `backend/app/services/fixed_path/__init__.py`：

```python
"""固定路径分析处理器注册表：按 (domain, engine) 分派。"""
from typing import Dict, Tuple, Type
from services.fixed_path.differential_stp import FixedDifferentialStpHandler


FIXED_HANDLERS: Dict[Tuple[str, str], Type] = {
    ('differential', 'stp'): FixedDifferentialStpHandler,
    # 扩展位（后续版本）：
    # ('linear', 'stp'): FixedLinearStpHandler,
    # ('differential', 'milp'): FixedDifferentialMilpHandler,
}


def run_fixed_path(payload: dict) -> dict:
    """按 (domain, engine) 分派固定路径处理器，返回统一结果 dict。"""
    domain = payload.get('domain', 'differential')
    engine = payload.get('solverConfig', {}).get('engine', 'stp')
    handler_cls = FIXED_HANDLERS.get((domain, engine))
    if handler_cls is None:
        raise ValueError(f"不支持的固定路径分析类型: domain={domain}, engine={engine}")
    return handler_cls(payload).handle()
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/unit/test_fixed_path_handler.py -q`
Expected: 4 passed

- [ ] **Step 5: 提交**

```bash
git add backend/app/services/fixed_path/ backend/tests/unit/test_fixed_path_handler.py
git commit -m "feat(fixed-path): add (domain, engine) handler registry and FixedDifferentialStpHandler"
```

---

### Task 4: `diff_router` 分派 `mode='fixed'`

**Files:**
- Modify: `backend/app/api/diff_router.py`
- Test: `backend/tests/unit/api/test_diff_fixed_path.py` (新建)

- [ ] **Step 1: 写失败测试**

新建 `backend/tests/unit/api/test_diff_fixed_path.py`：

```python
"""diff_router /differential 固定路径模式 API 测试。"""
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def _fixed_payload():
    return {
        'basicParams': {
            'algorithmName': 'T', 'roundNum': 2, 'blockSize': 64,
            'branchNum': 2, 'roundFunction': 'F',
        },
        'roundFunction': {'nodes': [], 'edges': []},
        'mode': 'fixed',
        'isLastRoundDifferent': False,
        'domain': 'differential',
        'inputMode': 'branch',
        'inputDiff': ['0x1', '0x2'],
        'outputDiff': ['0x0', '0x8'],
        'solverConfig': {'engine': 'stp', 'timeout': 30},
    }


class TestFixedPathEndpoint:
    def test_mode_fixed_dispatches_handler(self):
        """mode='fixed' 时返回固定路径结果结构与 task_type=diff_fixed_path。"""
        fake_result = {
            'engine': 'stp', 'domain': 'differential',
            'solve_status': 'sat', 'total_probability': 4.66e-10,
            'probability_power2': '2^-31.00', 'trail_count': 2,
            'is_impossible': False, 'solutions': [], 'timeout': False,
        }
        with patch('api.diff_router.run_fixed_path', return_value=fake_result) as mock_run:
            resp = client.post('/analyze/differential', json=_fixed_payload())

        assert resp.status_code == 200
        mock_run.assert_called_once()
        data = resp.json()['data']
        assert data['solve_status'] == 'sat'
        assert data['total_probability'] == pytest.approx(4.66e-10)
        assert resp.json()['task_type'] == 'diff_fixed_path'

    def test_mode_fixed_missing_diff_returns_400(self):
        """handler 抛 ValueError → 400。"""
        with patch('api.diff_router.run_fixed_path',
                   side_effect=ValueError("固定路径差分需要提供 inputDiff 和 outputDiff")):
            resp = client.post('/analyze/differential', json=_fixed_payload())

        assert resp.status_code == 400
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/unit/api/test_diff_fixed_path.py -x -q`
Expected: FAIL（`mode='fixed'` 目前走普通流程，不会调用 run_fixed_path）

- [ ] **Step 3: 修改 `diff_router.py`**

(a) 新增导入：

```python
from services.fixed_path import run_fixed_path
```

(b) 在 `analyze_differential` 的 try 块开头（`solver_config = payload.get('solverConfig', {})` 之前）新增分派：

```python
        # 固定路径验证模式：分派到 fixed_path 处理器
        if payload.get('mode') == 'fixed':
            result_data = await asyncio.to_thread(run_fixed_path, payload)
            return UniversalAnalysisResponse(
                task_id=str(uuid.uuid4()),
                status=TaskStatus.SUCCESS,
                domain=AnalysisDomain.DIFFERENTIAL,
                task_type=AnalysisTaskType.DIFF_FIXED_PATH,
                execution_time=round(time.time() - start_time, 2),
                data=result_data,
            )
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/unit/api/test_diff_fixed_path.py -q`
Expected: 2 passed

- [ ] **Step 5: 回归运行既有测试**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/unit/test_stp_solver_timeout.py tests/unit/test_impossible_analyzer.py -q`
Expected: all passed

- [ ] **Step 6: 提交**

```bash
git add backend/app/api/diff_router.py backend/tests/unit/api/test_diff_fixed_path.py
git commit -m "feat(fixed-path): dispatch /differential mode=fixed to fixed_path handler registry"
```

---

## Phase 2：前端

### Task 5: `OptionCards` 支持 disabled 选项

**Files:**
- Modify: `frontend/src/components/analysis/OptionCards.vue`

- [ ] **Step 1: 修改组件支持 disabled**

在 `frontend/src/components/analysis/OptionCards.vue`：

(a) `Option` 接口新增字段：

```ts
interface Option {
  value: string
  label: string
  desc?: string
  disabled?: boolean
}
```

(b) 模板 option-card 加 disabled 样式与点击拦截：

```html
    <div
      v-for="option in options"
      :key="option.value"
      class="option-card"
      :class="{ active: modelValue === option.value, disabled: option.disabled }"
      @click="!option.disabled && select(option.value)"
    >
      <div class="option-header">
        <el-tag v-if="option.disabled" size="small" type="info">后续版本</el-tag>
        <span v-else class="option-indicator">
          <el-icon v-if="modelValue === option.value" class="check-icon">
            <Check />
          </el-icon>
        </span>
      </div>
```

(c) `select` 方法加防护：

```ts
function select(value: string) {
  const option = props.options.find(o => o.value === value)
  if (option?.disabled) return
  emit('update:modelValue', value)
}
```

(d) style 增加 disabled 规则（放在 `.option-card` 规则之后）：

```scss
  &.disabled {
    cursor: not-allowed;
    opacity: 0.45;

    &:hover {
      border-color: var(--border);
      transform: none;
      box-shadow: $shadow-sm;
    }
  }
```

- [ ] **Step 2: 构建检查**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vue-tsc --noEmit 2>&1 | head -20`（如项目配置）或 `npm run build` 确认无类型错误
Expected: 无 `OptionCards` 相关错误

- [ ] **Step 3: 提交**

```bash
git add frontend/src/components/analysis/OptionCards.vue
git commit -m "feat(frontend): support disabled option cards for reserved analysis types"
```

---

### Task 6: `diff.ts` 支持 fixed 模式

**Files:**
- Modify: `frontend/src/api/analyze/diff.ts`
- Test: `frontend/src/api/analyze/diff.test.ts` (新建)

- [ ] **Step 1: 写失败测试**

新建 `frontend/src/api/analyze/diff.test.ts`：

```ts
import { describe, it, expect } from 'vitest'
import { buildFixedPathExtras } from './diff'

describe('buildFixedPathExtras', () => {
  it('branch 模式输出数组', () => {
    const extras = buildFixedPathExtras({
      inputMode: 'branch',
      inputDiff: ['0x1', '0x2'],
      outputDiff: ['0x0', '0x8'],
    })
    expect(extras).toMatchObject({
      domain: 'differential',
      inputMode: 'branch',
      inputDiff: ['0x1', '0x2'],
      outputDiff: ['0x0', '0x8'],
    })
  })

  it('state 模式输出字符串', () => {
    const extras = buildFixedPathExtras({
      inputMode: 'state',
      inputDiff: '0x00000001',
      outputDiff: '0x80000000',
    })
    expect(extras.inputDiff).toBe('0x00000001')
    expect(extras.outputDiff).toBe('0x80000000')
  })

  it('携带搜索参数', () => {
    const extras = buildFixedPathExtras({
      inputMode: 'state',
      inputDiff: '0x1',
      outputDiff: '0x0',
      searchDepth: 8,
      maxActiveSBoxes: 10,
      threshold: '2^-32',
    })
    expect(extras.searchDepth).toBe(8)
    expect(extras.threshold).toBe('2^-32')
  })
})
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vitest run src/api/analyze/diff.test.ts`
Expected: FAIL with `buildFixedPathExtras is not a function`

- [ ] **Step 3: 修改 `diff.ts`**

在 `frontend/src/api/analyze/diff.ts` 中：

(a) 在文件顶部（`import` 之后）新增类型与纯函数：

```ts
/** 固定路径验证参数 */
export interface FixedPathParams {
  inputMode: 'state' | 'branch'
  inputDiff: string | string[]
  outputDiff: string | string[]
  searchDepth?: number
  maxActiveSBoxes?: number
  threshold?: string
}

/** 将固定路径参数转换为发送给后端的固定路径字段（纯函数，便于测试）。 */
export function buildFixedPathExtras(fp: FixedPathParams): Record<string, any> {
  return {
    domain: 'differential',
    inputMode: fp.inputMode,
    inputDiff: fp.inputDiff,
    outputDiff: fp.outputDiff,
    searchDepth: fp.searchDepth,
    maxActiveSBoxes: fp.maxActiveSBoxes,
    threshold: fp.threshold,
  }
}
```

(b) `startDifferentialAnalysis` 签名新增 `mode: 'fixed'` 与可选 `fixedPath` 参数：

```ts
    const startDifferentialAnalysis = async (
        mode: 'optimal' | 'all_sat' | 'single' | 'best' | 'all' | 'fixed',
        fixedPath?: FixedPathParams
    ) => {
```

(c) payload 组装时合并固定路径字段：

```ts
            const payload: Record<string, any> = {
                ...graphData,
                mode: mode,
                isLastRoundDifferent: false,
                solverConfig: analysisStore.solverConfig,
                constraints
            }
            // 固定路径模式：注入固定输入输出差分字段
            if (fixedPath) {
                Object.assign(payload, buildFixedPathExtras(fixedPath))
            }
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vitest run src/api/analyze/diff.test.ts`
Expected: 3 passed

- [ ] **Step 5: 提交**

```bash
git add frontend/src/api/analyze/diff.ts frontend/src/api/analyze/diff.test.ts
git commit -m "feat(frontend): support fixed-path mode in differential analysis service"
```

---

### Task 7: 重构 `FixedModePanel.vue`

**Files:**
- Modify: `frontend/src/views/analysis-modes/FixedModePanel.vue`
- Test: `frontend/src/views/analysis-modes/FixedModePanel.test.ts` (新建)

- [ ] **Step 1: 写失败测试（分支数动态 + 类型灰显）**

新建 `frontend/src/views/analysis-modes/FixedModePanel.test.ts`：

```ts
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

// 隔离重组件：仅渲染 OptionCards 与分支输入区
vi.mock('@/components/analysis/ConfigPageLayout.vue', () => ({
  default: { template: '<div><slot name="content" /><slot name="summary" /></div>' },
}))
vi.mock('@/components/analysis/ConfigCard.vue', () => ({
  default: { template: '<div><slot /></div>' },
}))
vi.mock('@/components/analysis/SummaryPanel.vue', () => ({
  default: { template: '<div><slot name="actions" /></div>' },
}))
vi.mock('@/components/analysis/ParamCard.vue', () => ({
  default: { template: '<div><slot /></div>' },
}))
vi.mock('@/components/constraints/ConstraintList.vue', () => ({
  default: { template: '<div class="constraint-list-stub" />' },
}))
vi.mock('@/components/constraints/ConstraintEditor.vue', () => ({
  default: { template: '<div />' },
}))
vi.mock('@/components/constraints/ConstraintTemplates.vue', () => ({
  default: { template: '<div />' },
}))
vi.mock('@/api/analyze/diff', () => ({
  useDiffAnalysisService: () => ({ startDifferentialAnalysis: vi.fn().mockResolvedValue({}) }),
}))
vi.mock('@/api/analyze/linear', () => ({
  useLinearAnalysisService: () => ({ startLinearAnalysis: vi.fn() }),
}))

import FixedModePanel from './FixedModePanel.vue'

function setBranchNum(n: number) {
  const store = useProjectStore()
  store.updateConfig({ branchNum: n })
}

async function mountPanel() {
  const wrapper = mount(FixedModePanel, {
    global: { plugins: [pinia] },
  })
  await flushPromises()
  return wrapper
}

describe('FixedModePanel', () => {
  it('按分支输入的分支数随 branchNum 动态变化', async () => {
    setBranchNum(3)
    const wrapper = await mountPanel()
    // 切换到按分支输入
    const radios = wrapper.findAll('.mode-radio-group .el-radio-button')
    // element-plus radio-button 通过 value 定位
    const branchRadio = wrapper.findAll('.mode-radio-group input').find(i => i.attributes('value') === 'branch')
    // 简化：直接调用 inputMode 切换（见下方组件暴露的测试钩子）
    ;(wrapper.vm as any).inputMode = 'branch'
    await wrapper.vm.$nextTick()
    // 输入差分输入框数量 = branchNum
    expect(wrapper.findAll('.branch-item').length).toBe(6) // 3 输入 + 3 输出
  })

  it('分析类型选择器仅差分可选，其余灰显', async () => {
    const wrapper = await mountPanel()
    const opts = (wrapper.vm as any).analysisTypeOptions
    const diff = opts.find((o: any) => o.value === 'diff')
    expect(diff.disabled).toBeFalsy()
    for (const o of opts) {
      if (o.value !== 'diff') {
        expect(o.disabled).toBe(true)
      }
    }
  })
})
```

> 注：测试依赖 `pinia` 实例。若 `@/stores/useProjectStore` 的 `updateConfig` 不可用，改用 `store.$patch({ config: { ...store.config, branchNum: n } })`。

- [ ] **Step 2: 运行测试确认失败**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vitest run src/views/analysis-modes/FixedModePanel.test.ts`
Expected: FAIL（`analysisTypeOptions` 无 `disabled`、分支数为固定 4）

- [ ] **Step 3: 重写 `FixedModePanel.vue`**

用以下完整内容替换 `frontend/src/views/analysis-modes/FixedModePanel.vue`：

```vue
<!-- frontend/src/views/analysis-modes/FixedModePanel.vue -->
<template>
  <div class="fixed-mode-wrapper">
    <ConfigPageLayout title="固定路径验证" subtitle="固定输入输出差分，验证差分传播路径。">
      <template #content>
        <ConfigCard title="分析类型" cardId="fixed-analysis-type" :index="1">
          <OptionCards
            v-model="store.fixedParams.analysisType"
            :options="analysisTypeOptions"
          />
        </ConfigCard>

        <ConfigCard title="路径约束" cardId="fixed-path-constraints" :index="2">
          <div class="input-mode-selection">
            <label class="group-label">输入模式</label>
            <el-radio-group v-model="inputMode" class="mode-radio-group">
              <el-radio-button value="branch">按分支输入</el-radio-button>
              <el-radio-button value="state">整轮 State 输入</el-radio-button>
            </el-radio-group>
          </div>

          <!-- Branch Input Mode -->
          <div v-if="inputMode === 'branch'" class="branch-input-section">
            <div class="constraint-group">
              <label class="group-label">{{ inputLabel }}</label>
              <div class="branch-grid">
                <div v-for="(branch, index) in inputBranches" :key="`input-${index}`" class="branch-item">
                  <label class="branch-label">分支 {{ index }}</label>
                  <div class="input-combo">
                    <el-select v-model="branch.format" class="format-select" @change="updateBranchValue('input', index)">
                      <el-option label="HEX" value="hex" />
                      <el-option label="BIN" value="bin" />
                      <el-option label="DEC" value="dec" />
                    </el-select>
                    <el-input
                      v-model="branch.value"
                      :placeholder="getPlaceholder(branch.format)"
                      @input="updateBranchValue('input', index)"
                    >
                      <template #prefix>
                        <span class="format-prefix">{{ getFormatPrefix(branch.format) }}</span>
                      </template>
                    </el-input>
                  </div>
                </div>
              </div>
            </div>

            <div class="constraint-group">
              <label class="group-label">{{ outputLabel }}</label>
              <div class="branch-grid">
                <div v-for="(branch, index) in outputBranches" :key="`output-${index}`" class="branch-item">
                  <label class="branch-label">分支 {{ index }}</label>
                  <div class="input-combo">
                    <el-select v-model="branch.format" class="format-select" @change="updateBranchValue('output', index)">
                      <el-option label="HEX" value="hex" />
                      <el-option label="BIN" value="bin" />
                      <el-option label="DEC" value="dec" />
                    </el-select>
                    <el-input
                      v-model="branch.value"
                      :placeholder="getPlaceholder(branch.format)"
                      @input="updateBranchValue('output', index)"
                    >
                      <template #prefix>
                        <span class="format-prefix">{{ getFormatPrefix(branch.format) }}</span>
                      </template>
                    </el-input>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- State Input Mode -->
          <div v-else class="state-input-section">
            <div class="constraint-group">
              <label class="group-label">{{ inputLabel }}</label>
              <div class="input-combo">
                <el-select v-model="inputFormat" class="format-select">
                  <el-option label="HEX" value="hex" />
                  <el-option label="BIN" value="bin" />
                  <el-option label="DEC" value="dec" />
                </el-select>
                <el-input
                  v-model="inputState"
                  :placeholder="inputPlaceholder"
                  @input="handleInputChange"
                >
                  <template #prefix>
                    <span class="format-prefix">{{ formatPrefix }}</span>
                  </template>
                </el-input>
              </div>
            </div>

            <div class="constraint-group">
              <label class="group-label">{{ outputLabel }}</label>
              <div class="input-combo">
                <el-select v-model="outputFormat" class="format-select">
                  <el-option label="HEX" value="hex" />
                  <el-option label="BIN" value="bin" />
                  <el-option label="DEC" value="dec" />
                </el-select>
                <el-input
                  v-model="outputState"
                  :placeholder="outputPlaceholder"
                  @input="handleOutputChange"
                >
                  <template #prefix>
                    <span class="format-prefix">{{ outputFormatPrefix }}</span>
                  </template>
                </el-input>
              </div>
            </div>
          </div>
        </ConfigCard>

        <ConfigCard title="搜索参数" cardId="fixed-search-params" :index="3" :defaultCollapsed="true">
          <div class="param-grid">
            <ParamCard label="搜索深度" unit="轮" hint="范围 1-32">
              <el-input-number
                v-model="store.fixedParams.searchDepth"
                :min="1" :max="32" :step="1"
                class="full-width"
              />
            </ParamCard>
            <ParamCard label="最大活跃 S-box 数" unit="个" hint="范围 0-100">
              <el-input-number
                v-model="store.fixedParams.maxActiveSBoxes"
                :min="0" :max="100" :step="1"
                class="full-width"
              />
            </ParamCard>
          </div>
          <div class="threshold-row">
            <label class="group-label">概率阈值</label>
            <el-input v-model="store.fixedParams.threshold" placeholder="例如: 2^-32" />
          </div>
        </ConfigCard>

        <ConfigCard title="高级约束" cardId="fixed-advanced-constraints" :index="4" :defaultCollapsed="true">
          <div class="inline-constraints">
            <div class="constraint-toolbar">
              <el-button type="primary" size="small" @click="onAddConstraint">
                <el-icon><Plus /></el-icon>添加约束
              </el-button>
              <el-button size="small" @click="onImport">导入</el-button>
              <el-button size="small" @click="onExport">导出</el-button>
              <el-button size="small" @click="showTemplates = true">模板</el-button>
            </div>

            <ConstraintList
              v-if="constraintStore.constraintCount > 0"
              @edit="onEditConstraint"
            />
            <el-empty v-else description="暂无约束" :image-size="80" />

            <ConstraintEditor
              v-if="showEditor"
              :mode="editorMode"
              :constraint="editingConstraint"
              @save="onSaveConstraint"
              @cancel="onCancelEdit"
            />

            <ConstraintTemplates
              v-if="showTemplates"
              @apply="onApplyTemplate"
              @close="showTemplates = false"
            />
          </div>
        </ConfigCard>
      </template>

      <template #summary>
        <SummaryPanel :items="summaryItems">
          <template #actions>
            <el-button class="primary-action" type="primary" @click="submitAnalysis">
              <el-icon><VideoPlay /></el-icon>
              <span>执行验证</span>
            </el-button>
          </template>
        </SummaryPanel>
      </template>
    </ConfigPageLayout>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { VideoPlay, Plus } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useAnalysisStore } from '@/stores/useAnalysisStore'
import { useConstraintStore } from '@/stores/useConstraintStore'
import { useProjectStore } from '@/stores/useProjectStore'
import { useDiffAnalysisService, buildFixedPathExtras, type FixedPathParams } from '@/api/analyze/diff'
import type { Constraint } from '@/types/constraint'
import { parseConstraintValue } from '@/utils/constraintParser'
import ConfigCard from '@/components/analysis/ConfigCard.vue'
import ConfigPageLayout from '@/components/analysis/ConfigPageLayout.vue'
import SummaryPanel from '@/components/analysis/SummaryPanel.vue'
import OptionCards from '@/components/analysis/OptionCards.vue'
import ParamCard from '@/components/analysis/ParamCard.vue'
import ConstraintList from '@/components/constraints/ConstraintList.vue'
import ConstraintEditor from '@/components/constraints/ConstraintEditor.vue'
import ConstraintTemplates from '@/components/constraints/ConstraintTemplates.vue'

const store = useAnalysisStore()
const constraintStore = useConstraintStore()
const projectStore = useProjectStore()
const diffService = useDiffAnalysisService()

const inputFormat = ref<'hex' | 'bin' | 'dec'>('hex')
const outputFormat = ref<'hex' | 'bin' | 'dec'>('hex')
const inputMode = ref<'branch' | 'state'>('state')
const inputState = ref(store.fixedParams.inputDiff || '0x0001')
const outputState = ref(store.fixedParams.outputDiff || '0x1000')

// 高级约束内联状态
const showEditor = ref(false)
const editorMode = ref<'create' | 'edit'>('create')
const editingConstraint = ref<Constraint | undefined>()
const showTemplates = ref(false)

// 分支数来自基本参数配置
const branchNum = computed(() => projectStore.config.branchNum)

function makeBranches(): Array<{ value: string; format: 'hex' | 'bin' | 'dec' }> {
  return Array.from({ length: branchNum.value }, () => ({ value: '', format: 'hex' }))
}

const inputBranches = ref(makeBranches())
const outputBranches = ref(makeBranches())

// 分支数变化时重建分支输入框
watch(branchNum, (n) => {
  inputBranches.value = Array.from({ length: n }, () => ({ value: '', format: 'hex' }))
  outputBranches.value = Array.from({ length: n }, () => ({ value: '', format: 'hex' }))
})

const analysisTypeOptions = [
  { value: 'diff', label: '差分分析', desc: '固定输入输出差分，验证传播路径' },
  { value: 'linear', label: '线性分析', desc: '追踪线性掩码传播（后续版本）', disabled: true },
  { value: 'impossible', label: '不可能差分', desc: '验证不可能差分路径（后续版本）', disabled: true },
  { value: 'zero-correlation', label: '零相关线性', desc: '验证零相关特征（后续版本）', disabled: true }
]

const inputLabel = '输入差分'
const outputLabel = '输出差分'

const inputPlaceholder = computed(() => {
  switch (inputFormat.value) {
    case 'hex': return '例如: 80000000'
    case 'bin': return '例如: 1000...'
    case 'dec': return '例如: 2147483648'
  }
})

const outputPlaceholder = computed(() => {
  switch (outputFormat.value) {
    case 'hex': return '例如: 00000001'
    case 'bin': return '例如: 0001...'
    case 'dec': return '例如: 1'
  }
})

const formatPrefix = computed(() => {
  switch (inputFormat.value) {
    case 'hex': return '0x'
    case 'bin': return '0b'
    case 'dec': return ''
  }
})

const outputFormatPrefix = computed(() => {
  switch (outputFormat.value) {
    case 'hex': return '0x'
    case 'bin': return '0b'
    case 'dec': return ''
  }
})

const summaryItems = computed(() => [
  { label: '输入差分', value: currentInputDisplay() },
  { label: '输出差分', value: currentOutputDisplay() },
  { label: '轮数', value: `${projectStore.config.roundNum} 轮` }
])

function currentInputDisplay(): string {
  if (inputMode.value === 'branch') {
    const filled = inputBranches.value.filter(b => b.value.trim()).map(b => b.value)
    return filled.length ? filled.join(', ') : '-'
  }
  return inputState.value || '-'
}

function currentOutputDisplay(): string {
  if (inputMode.value === 'branch') {
    const filled = outputBranches.value.filter(b => b.value.trim()).map(b => b.value)
    return filled.length ? filled.join(', ') : '-'
  }
  return outputState.value || '-'
}

function getPlaceholder(format: 'hex' | 'bin' | 'dec'): string {
  switch (format) {
    case 'hex': return '例如: 80000000'
    case 'bin': return '例如: 1000...'
    case 'dec': return '例如: 2147483648'
  }
}

function getFormatPrefix(format: 'hex' | 'bin' | 'dec'): string {
  switch (format) {
    case 'hex': return '0x'
    case 'bin': return '0b'
    case 'dec': return ''
  }
}

function updateBranchValue(type: 'input' | 'output', index: number) {
  const branches = type === 'input' ? inputBranches.value : outputBranches.value
  const branch = branches[index]
  if (!branch) return

  const value = branch.value.trim()
  if (!value) return
  if (!validate(value, branch.format)) return

  const hexValue = convertToHex(value, branch.format)
  branch.value = hexValue
}

function handleInputChange() {
  const value = inputState.value.trim()
  if (!validate(value, inputFormat.value)) return
  store.fixedParams.inputDiff = `0x${convertToHex(value, inputFormat.value)}`
}

function handleOutputChange() {
  const value = outputState.value.trim()
  if (!validate(value, outputFormat.value)) return
  store.fixedParams.outputDiff = `0x${convertToHex(value, outputFormat.value)}`
}

function validate(value: string, format: 'hex' | 'bin' | 'dec'): boolean {
  if (format === 'hex' && !/^[0-9A-Fa-f]+$/.test(value)) {
    ElMessage.warning('请输入有效的十六进制数')
    return false
  }
  if (format === 'bin' && !/^[01]+$/.test(value)) {
    ElMessage.warning('请输入有效的二进制数')
    return false
  }
  if (format === 'dec' && !/^\d+$/.test(value)) {
    ElMessage.warning('请输入有效的十进制数')
    return false
  }
  return true
}

function convertToHex(value: string, format: 'hex' | 'bin' | 'dec'): string {
  switch (format) {
    case 'hex': return value.toUpperCase()
    case 'bin': return parseInt(value, 2).toString(16).toUpperCase()
    case 'dec': return parseInt(value, 10).toString(16).toUpperCase()
  }
}

// ---- 高级约束（内联） ----
function onAddConstraint() {
  editorMode.value = 'create'
  editingConstraint.value = undefined
  showEditor.value = true
}

function onEditConstraint(constraint: Constraint) {
  editorMode.value = 'edit'
  editingConstraint.value = constraint
  showEditor.value = true
}

function onSaveConstraint(constraintData: Omit<Constraint, 'id' | 'createdAt' | 'updatedAt'>) {
  if (editorMode.value === 'create') {
    constraintStore.addConstraint(constraintData)
    ElMessage.success('约束已添加')
  } else if (editingConstraint.value) {
    constraintStore.updateConstraint(editingConstraint.value.id, constraintData)
    ElMessage.success('约束已更新')
  }
  showEditor.value = false
}

function onCancelEdit() {
  showEditor.value = false
}

function onImport() {
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = '.json'
  input.onchange = (e) => {
    const file = (e.target as HTMLInputElement).files?.[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = (ev) => {
      try {
        const data = JSON.parse(ev.target?.result as string)
        if (Array.isArray(data)) {
          constraintStore.importConstraints(data)
          ElMessage.success(`成功导入 ${data.length} 条约束`)
        } else {
          ElMessage.error('无效的约束文件格式')
        }
      } catch {
        ElMessage.error('文件解析失败')
      }
    }
    reader.readAsText(file)
  }
  input.click()
}

function onExport() {
  const constraints = constraintStore.exportConstraints()
  const json = JSON.stringify(constraints, null, 2)
  const blob = new Blob([json], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `constraints_${new Date().toISOString().slice(0, 10)}.json`
  a.click()
  URL.revokeObjectURL(url)
  ElMessage.success('约束已导出')
}

function onApplyTemplate(templateId: string) {
  constraintStore.applyTemplate(templateId)
  showTemplates.value = false
  ElMessage.success('模板已应用')
}

// ---- 提交 ----
function buildFixedPath(): FixedPathParams {
  if (inputMode.value === 'branch') {
    const toHex = (b: { value: string; format: 'hex' | 'bin' | 'dec' }) => {
      if (!b.value.trim()) return '0x0'
      return b.format === 'hex'
        ? (b.value.startsWith('0x') ? b.value : `0x${b.value}`)
        : `0x${convertToHex(b.value.trim(), b.format)}`
    }
    return {
      inputMode: 'branch',
      inputDiff: inputBranches.value.map(toHex),
      outputDiff: outputBranches.value.map(toHex),
      searchDepth: store.fixedParams.searchDepth,
      maxActiveSBoxes: store.fixedParams.maxActiveSBoxes,
      threshold: store.fixedParams.threshold,
    }
  }
  return {
    inputMode: 'state',
    inputDiff: inputState.value || '0x0001',
    outputDiff: outputState.value || '0x1000',
    searchDepth: store.fixedParams.searchDepth,
    maxActiveSBoxes: store.fixedParams.maxActiveSBoxes,
    threshold: store.fixedParams.threshold,
  }
}

async function submitAnalysis() {
  try {
    await diffService.startDifferentialAnalysis('fixed', buildFixedPath())
  } catch (error) {
    console.error('分析执行失败:', error)
  }
}

// 供测试访问的选项列表（也用于模板渲染）
// （analysisTypeOptions 已在模板中使用）
</script>

<style scoped lang="scss">
@use '@/styles/analysis' as *;

.input-mode-selection {
  margin-bottom: $spacing-xl;
  padding-bottom: $spacing-lg;
  border-bottom: 1px solid var(--border);
}

.mode-radio-group {
  display: flex;
  width: 100%;

  :deep(.el-radio-button__inner) {
    width: 100%;
  }
}

.branch-input-section {
  margin-top: $spacing-md;
}

.branch-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: $spacing-lg;
  margin-top: $spacing-md;
}

.branch-item {
  .branch-label {
    display: block;
    font-size: $font-size-xs;
    color: $color-text-muted;
    margin-bottom: $spacing-sm;
    font-weight: $font-weight-medium;
  }
}

.constraint-group {
  & + .constraint-group {
    margin-top: $spacing-xl;
    padding-top: $spacing-xl;
    border-top: 1px solid var(--border);
  }
}

.group-label {
  display: block;
  font-size: $font-size-sm;
  font-weight: $font-weight-semibold;
  color: $color-text-secondary-dark;
  margin-bottom: $spacing-md;
}

.input-combo {
  display: flex;
  gap: $spacing-sm;

  .format-select {
    width: 100px;
    flex-shrink: 0;
  }

  :deep(.el-input__wrapper) {
    box-shadow: 0 0 0 1px var(--border) inset !important;
    border-radius: var(--radius-sm);

    &.is-focus {
      box-shadow: 0 0 0 1px $color-primary inset !important;
    }
  }

  .format-prefix {
    color: $color-text-muted;
    font-weight: $font-weight-semibold;
    font-family: $font-family-mono;
  }
}

.param-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: $spacing-lg;
  margin-bottom: $spacing-lg;
}

.threshold-row {
  margin-top: $spacing-lg;
  padding-top: $spacing-lg;
  border-top: 1px solid var(--border);

  :deep(.el-input__wrapper) {
    box-shadow: 0 0 0 1px var(--border) inset !important;
    border-radius: var(--radius-sm);

    &.is-focus {
      box-shadow: 0 0 0 1px $color-primary inset !important;
    }
  }
}

.inline-constraints {
  .constraint-toolbar {
    display: flex;
    gap: $spacing-sm;
    margin-bottom: $spacing-lg;
  }
}

.full-width {
  width: 100%;
}

@media (max-width: 767px) {
  .param-grid,
  .branch-grid {
    grid-template-columns: 1fr;
  }

  .input-combo {
    flex-direction: column;

    .format-select {
      width: 100%;
    }
  }

  .mode-radio-group {
    flex-direction: column;

    :deep(.el-radio-button) {
      margin: 0;
    }
  }
}
</style>
```

> 注意：`FixedModePanel.test.ts` 中 `mount` 时依赖 Pinia 实例。若测试环境需要，先 `setActivePinia(createPinia())`。`analysisTypeOptions` 与 `inputBranches` 通过 `wrapper.vm` 访问。

- [ ] **Step 4: 运行测试确认通过**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vitest run src/views/analysis-modes/FixedModePanel.test.ts`
Expected: 2 passed（若组件测试因 element-plus 挂载复杂而阻塞，则至少确认第 2 个「类型灰显」用例通过，并修正测试脚手架）

- [ ] **Step 5: 提交**

```bash
git add frontend/src/views/analysis-modes/FixedModePanel.vue frontend/src/views/analysis-modes/FixedModePanel.test.ts
git commit -m "feat(frontend): rewrite fixed path validation panel with dynamic branches and inline constraints"
```

---

### Task 8: 结果概率摘要

**Files:**
- Modify: `frontend/src/components/differential/ResultsPanel.vue`

- [ ] **Step 1: 在 ResultsPanel 增加概率摘要区**

修改 `frontend/src/components/differential/ResultsPanel.vue`：

(a) 在「基础信息区」section 之后、「差分路径表格」section 之前，插入：

```html
      <!-- 固定路径差分概率摘要 -->
      <section
        v-if="data.data?.total_probability !== undefined"
        class="fixed-path-summary"
      >
        <h3 class="section-title">差分概率摘要</h3>
        <el-alert
          v-if="data.data.is_impossible"
          title="该差分为不可能差分"
          description="固定输入输出差分下无任何传播轨迹。"
          type="warning"
          :closable="false"
          show-icon
          class="impossible-banner"
        />
        <el-row :gutter="16">
          <el-col :span="8">
            <div class="info-item">
              <span class="label">总概率 Pr[ΔX→ΔY]:</span>
              <span class="value">{{ data.data.total_probability }}</span>
              <span v-if="data.data.probability_power2" class="approx">
                ≈ {{ data.data.probability_power2 }}
              </span>
            </div>
          </el-col>
          <el-col :span="8">
            <div class="info-item">
              <span class="label">轨迹数:</span>
              <span class="value">{{ data.data.trail_count }}</span>
            </div>
          </el-col>
        </el-row>
      </section>
```

(b) style 增加（`.basic-info` 规则附近）：

```scss
  .fixed-path-summary {
    margin-bottom: 20px;
    padding: 12px;
    background: var(--el-fill-color-light);
    border-radius: 4px;

    .impossible-banner {
      margin-bottom: 12px;
    }

    .info-item {
      display: flex;
      align-items: center;
      gap: 8px;

      .label {
        color: var(--el-text-color-secondary);
        font-size: 13px;
      }

      .value {
        font-weight: 500;
      }

      .approx {
        color: var(--el-text-color-secondary);
        font-size: 12px;
      }
    }
  }
```

- [ ] **Step 2: 验证渲染**

手动或组件测试验证：当 `data.data.total_probability` 存在时渲染摘要；不存在时（普通差分结果）不渲染。
Run: `cd /home/asuka/CryptoPlatform/frontend && npx vue-tsc --noEmit 2>&1 | head -20`（确认无类型错误）

- [ ] **Step 3: 提交**

```bash
git add frontend/src/components/differential/ResultsPanel.vue
git commit -m "feat(frontend): show fixed-path differential probability summary in results panel"
```

---

## 自审（Self-Review）

**Spec 覆盖：**
- 前端面板：只保留差分（Task 7 灰显）、动态分支数（Task 7 `watch(branchNum)`）、删方法论卡片（Task 7 重写已去除）、高级约束内联（Task 7 内联区）→ ✓
- 数据契约：`mode/domain/inputMode/inputDiff/outputDiff/搜索参数`（Task 6 `buildFixedPathExtras`）、响应 `total_probability/probability_power2/trail_count/is_impossible/solutions`（Task 3 handler、Task 8 展示）→ ✓
- 后端：逐分支约束注入（Task 1）、中间变量枚举（Task 2）、注册表分派（Task 3）、router 接线（Task 4）→ ✓
- 结果展示：概率摘要（Task 8）→ ✓
- 错误处理：分支数不符 ValueError→400（Task 1 抛错 + Task 4 400 测试）、缺差分 ValueError→400（Task 3）、超时部分结果（Task 2）、无轨迹 is_impossible（Task 3）→ ✓
- 扩展预留：`(domain, engine)` 注册表 + `domain`/`engine` 字段 + 前端灰显类型 → ✓
- 测试：后端单测（Task 1/2/3/4）、前端单测（Task 6）、组件测试（Task 7）→ ✓

**占位符扫描：** 无 TBD/TODO；所有步骤含完整代码。

**类型一致性：** `set_fixed_path(input_mode, input_diff, output_diff)` 在 Task 1 定义、Task 3 调用一致；`run_fixed_path(cvc, limit)` Task 2 定义、Task 3 调用一致；`buildFixedPathExtras(fp)` Task 6 定义、Task 6 测试一致；`FixedPathParams` 类型 Task 6 定义、Task 7 `buildFixedPath()` 返回一致。
