# STP 线性 modadd 通用化（位宽事实源 + 注册分发硬化）Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 `stp/linear` 模加组件的"接线"契约通用化：位宽唯一事实源 = 密码字宽（modadd 严格校验、rotate/permute 沿用忽略节点位宽），`emit_node` 分发改走 `OperatorRegistry.call()`（min_srcs/required_props 生效），并为模加加防御性别名。模型公式不动。

**Architecture:** 新增 `services/operators/stp/shared/op_common.py` 提供 `resolve_op_width()`（位宽事实源 + 可选严格校验）与 `canonical_linear_op()`（图节点类型 → 规范算子名）。三个 `stp/linear` 取宽算子收敛到 `resolve_op_width`；`StpLinearAnalyzer.emit_node` 从 `get_handler`+直调改为 `OperatorRegistry.call(..., strict=False)` 并先经别名归一。模型（8 不等式/位、`s_n=0`、权重 `Σ s_i`）保持不变。

**Tech Stack:** Python 3.13, pytest (pythonpath=app), STP CVC 约束生成, 现有 OperatorRegistry（类级注册表）。

**Spec:** `docs/superpowers/specs/2026-08-20-stp-linear-modadd-generic-design.md`

---

### Task 1: 新增 `op_common.py`（位宽事实源 + 别名）

**Files:**
- Create: `backend/app/services/operators/stp/shared/op_common.py`
- Test: `backend/tests/test_linear_op_generic.py`（本任务只写 resolve_op_width / canonical 相关的用例）

- [ ] **Step 1: 写失败测试**

```python
# backend/tests/test_linear_op_generic.py
import pytest

from app.services.operators.stp.shared.op_common import (
    resolve_op_width, canonical_linear_op,
)


def _backend(block_size=32, branch_number=1):
    from app.schemas.cipher_config import CipherConfig
    from app.core.backend_context import StpBackendContext
    config = CipherConfig(block_size=block_size, rounds=1,
                          branch_number=branch_number,
                          sbox_bit=8, sbox_content=[], matrix=[],
                          nonlinear_type='add')
    return StpBackendContext(config=config, vm=None)


def test_resolve_op_width_defaults_to_word_size():
    """无节点位宽 → 返回密码字宽 block_size//branch_num（32//2=16）。"""
    backend = _backend(block_size=32, branch_number=2)
    assert resolve_op_width(backend, {}, "modadd") == 16


def test_resolve_op_width_matching_bitwidth_ok():
    """节点 bitwidth == 字宽 → 正常返回。"""
    backend = _backend(block_size=32, branch_number=2)
    assert resolve_op_width(backend, {"bitwidth": 16}, "modadd") == 16
    assert resolve_op_width(backend, {"width": 16}, "modadd") == 16


def test_resolve_op_width_strict_mismatch_raises():
    """validate=True 且节点 bitwidth != 字宽 → ValueError。"""
    backend = _backend(block_size=32, branch_number=2)
    with pytest.raises(ValueError, match="bitwidth"):
        resolve_op_width(backend, {"bitwidth": 8}, "modadd")


def test_resolve_op_width_non_strict_ignores_bitwidth():
    """validate=False（rotate/permute）→ 忽略节点位宽，返回字宽。"""
    backend = _backend(block_size=32, branch_number=2)
    assert resolve_op_width(backend, {"bitwidth": 8}, "rotate", validate=False) == 16


def test_alias_maps_to_modadd():
    """add/addition/plus → modadd；已规范/未知类型原样返回。"""
    assert canonical_linear_op("add") == "modadd"
    assert canonical_linear_op("addition") == "modadd"
    assert canonical_linear_op("plus") == "modadd"
    assert canonical_linear_op("rotate") == "rotate"
    assert canonical_linear_op("constant") == "constant"
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && python -m pytest tests/test_linear_op_generic.py -q`
Expected: `ModuleNotFoundError: No module named 'app.services.operators.stp.shared.op_common'`（或收集阶段 ImportError）。

- [ ] **Step 3: 实现 `op_common.py`**

```python
# backend/app/services/operators/stp/shared/op_common.py
"""stp/linear 算子共享工具：位宽唯一事实源 + 算子别名。"""

from typing import Dict


LINEAR_OP_ALIASES: Dict[str, str] = {
    'add': 'modadd',
    'addition': 'modadd',
    'plus': 'modadd',
}


def canonical_linear_op(node_type: str) -> str:
    """图节点类型 → stp/linear 注册的规范算子名（未知/已规范类型原样返回）。"""
    return LINEAR_OP_ALIASES.get(node_type, node_type)


def resolve_op_width(backend, props, op_type="op", validate=True) -> int:
    """位宽唯一事实源 = 密码字宽 block_size // branch_num。

    validate=True（modadd）：节点 props 的 width/bitwidth 若存在且与字宽不一致 →
    直接报错，拒绝静默按错误位宽生成约束（modadd 今天会被节点 bitwidth 污染）。
    validate=False（rotate/permute）：与现状一致地忽略节点位宽，仅返回字宽
    （前端 rotate 默认 bitwidth:8，严格校验会让目前正常的用户手绘 rotate 变报错）。
    """
    cipher_width = int(backend.config.word_size)
    node_width = props.get('width', props.get('bitwidth'))
    if validate and node_width is not None and int(node_width) != cipher_width:
        raise ValueError(
            f"{op_type} 节点 bitwidth={node_width} 与密码字宽 {cipher_width} "
            f"不一致；模型始终按密码字宽生成，请修正图或去掉节点 bitwidth。")
    return cipher_width
```

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && python -m pytest tests/test_linear_op_generic.py -q`
Expected: 5 passed。

- [ ] **Step 5: 回归 + 提交**

Run: `cd backend && python -m pytest tests/test_linear_operators.py tests/test_stp_linear_analyzer.py -q`
Expected: 11 passed（现有行为不受影响）。

```bash
cd /home/asuka/CryptoPlatform
git add backend/app/services/operators/stp/shared/op_common.py backend/tests/test_linear_op_generic.py
git commit -m "feat(linear): add op_common width resolver + operator aliases"
```

---

### Task 2: modadd 走 `resolve_op_width(validate=True)`，删死守卫

**Files:**
- Modify: `backend/app/services/operators/stp/stp_linear/nonlinear.py:1-3`（加 import）、`:79-82`（删守卫）、`:85`（换取宽）
- Test: `backend/tests/test_linear_op_generic.py`（追加 modadd handler 用例）

- [ ] **Step 1: 写失败测试（追加到 test_linear_op_generic.py）**

```python
def test_modadd_uses_word_size_without_bitwidth():
    """modadd 无 props.bitwidth → 按密码字宽生成（word=16 → carry 17 位）。"""
    from app.services.operators import OperatorRegistry
    backend = _backend(block_size=32, branch_number=2)  # word_size=16
    handler = OperatorRegistry.get_handler("modadd", namespace="stp/linear")
    handler(backend, "dst_r1", ["x_r1", "y_r1"], {})
    assert "carry_dst_r1 : BITVECTOR(17);" in " ".join(backend.declarations)
    assert "ASSERT(carry_dst_r1[16:16] = 0bin0);" in backend.constraints


def test_modadd_bitwidth_matching_word_size():
    """节点 bitwidth == 字宽 → 正常生成，无异常。"""
    from app.services.operators import OperatorRegistry
    backend = _backend(block_size=32, branch_number=2)
    handler = OperatorRegistry.get_handler("modadd", namespace="stp/linear")
    handler(backend, "dst_r1", ["x_r1", "y_r1"], {"bitwidth": 16})
    assert "carry_dst_r1 : BITVECTOR(17);" in " ".join(backend.declarations)


def test_modadd_bitwidth_mismatch_raises():
    """modadd 节点 bitwidth != 字宽 → ValueError（不再静默错宽）。"""
    from app.services.operators import OperatorRegistry
    backend = _backend(block_size=32, branch_number=2)  # word_size=16
    handler = OperatorRegistry.get_handler("modadd", namespace="stp/linear")
    with pytest.raises(ValueError, match="bitwidth"):
        handler(backend, "dst_r1", ["x_r1", "y_r1"], {"bitwidth": 8})
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && python -m pytest tests/test_linear_op_generic.py -q`
Expected: 8 个用例中 `test_modadd_bitwidth_mismatch_raises` FAIL（当前不抛异常）；`test_modadd_uses_word_size_without_bitwidth` PASS（现状缺省即字宽）。

- [ ] **Step 3: 改 modadd**

`nonlinear.py` 顶部 import 追加（第 1-3 行附近）：

```python
from ...operator_registry import OperatorRegistry
from ..shared.op_common import resolve_op_width
from loguru import logger
from typing import List
```

`handle_stp_linear_modadd` 函数体开头（当前 `:79-85`）：

```python
    if len(srcs) < 2:
        logger.warning("MODADD 需要至少2个输入")
        return

    x_var, y_var = srcs[0], srcs[1]
    z_var = dst
    width = int(props.get('width', props.get('bitwidth', backend.config.word_size)))
```

替换为（删守卫，取宽换事实源；`min_srcs=2` 由注册元数据在 `call()` 里兜底）：

```python
    x_var, y_var = srcs[0], srcs[1]
    z_var = dst
    width = resolve_op_width(backend, props, "modadd")
```

其余函数体（进位模型、`s_n=0`、动态权重、`backend.weight_vars.append`）保持不变。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && python -m pytest tests/test_linear_op_generic.py tests/test_linear_operators.py -q`
Expected: 全部通过（原 `test_modadd_carry_model` / `test_modadd_weight_bits_mapped` 传 `bitwidth:16` 与字宽一致，不受影响）。

- [ ] **Step 5: 提交**

```bash
cd /home/asuka/CryptoPlatform
git add backend/app/services/operators/stp/stp_linear/nonlinear.py backend/tests/test_linear_op_generic.py
git commit -m "feat(linear): modadd uses word_size as width source with strict bitwidth validation"
```

---

### Task 3: rotate/permute 收敛到 `resolve_op_width(validate=False)`

**Files:**
- Modify: `backend/app/services/operators/stp/stp_linear/linear.py:1-3`（加 import）、`:22`（rotate）、`:46`（permute）
- Test: `backend/tests/test_linear_op_generic.py`（追加 rotate 守卫用例）

- [ ] **Step 1: 写守卫测试（追加）**

```python
def test_rotate_ignores_mismatched_bitwidth():
    """rotate 走 validate=False：节点 bitwidth 与字宽不一致不报错，仍生成移位。"""
    from app.services.operators import OperatorRegistry
    backend = _backend(block_size=32, branch_number=2)  # word_size=16
    rotate = OperatorRegistry.get_handler("rotate", namespace="stp/linear")
    rotate(backend, "dst_r1", ["src_r1"],
           {"offset": 3, "direction": "left", "bitwidth": 8})
    assert any("<<" in c for c in backend.constraints)
```

- [ ] **Step 2: 运行确认通过（回归守卫，改造前后都应绿）**

Run: `cd backend && python -m pytest tests/test_linear_op_generic.py::test_rotate_ignores_mismatched_bitwidth -q`
Expected: PASS。

- [ ] **Step 3: 改 rotate / permute**

`linear.py` 顶部 import 追加：

```python
from utils.stp_expr import shift, bvxor, zero_bin
from ...operator_registry import OperatorRegistry
from ..shared.op_common import resolve_op_width
from ..shared.stp_linear import handle_xor_impl
```

rotate（当前 `:22`）：`w = backend.config.word_size` → `w = resolve_op_width(backend, props, "rotate", validate=False)`。

permute（当前 `:46`）：`word_size = backend.config.block_size // backend.config.branch_number` → `word_size = resolve_op_width(backend, props, "permute", validate=False)`。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && python -m pytest tests/test_linear_op_generic.py tests/test_linear_operators.py tests/test_stp_linear_analyzer.py -q`
Expected: 全部通过。

- [ ] **Step 5: 提交**

```bash
cd /home/asuka/CryptoPlatform
git add backend/app/services/operators/stp/stp_linear/linear.py backend/tests/test_linear_op_generic.py
git commit -m "feat(linear): unify rotate/permute width sourcing via resolve_op_width (non-strict)"
```

---

### Task 4: `emit_node` 走 `OperatorRegistry.call()` + 别名归一

**Files:**
- Modify: `backend/app/services/analyzers/stp_linear_analyzer.py:4-5`（加 import）、`:217-221`（分发）
- Test: `backend/tests/test_linear_op_generic.py`（追加 call/别名/集成用例）

- [ ] **Step 1: 写失败测试（追加）**

```python
def test_min_srcs_enforced_via_call():
    """分发走 call() 后，modadd 少于 2 输入 → ValueError（min_srcs 生效）。"""
    from app.services.operators import OperatorRegistry
    backend = _backend(block_size=32, branch_number=2)
    with pytest.raises(ValueError, match="至少"):
        OperatorRegistry.call("modadd", backend, "dst_r1", ["x_r1"], {},
                              namespace="stp/linear", strict=False)


def test_unknown_node_type_lenient():
    """未注册节点类型 → call(strict=False) 返回 None，不抛异常。"""
    from app.services.operators import OperatorRegistry
    backend = _backend()
    assert OperatorRegistry.call("constant", backend, "dst_r1", [], {},
                                 namespace="stp/linear", strict=False) is None


def test_alias_dispatches_through_emit_node():
    """图中 add 类型节点经 emit_node 别名归一 → 命中 modadd handler。"""
    import json
    from pathlib import Path
    from app.services.analyzers.stp_linear_analyzer import StpLinearAnalyzer

    lib_path = Path(__file__).resolve().parents[1] / "app" / "data" / "roundfunc_library.json"
    data = json.loads(lib_path.read_text(encoding="utf-8"))
    entry = next(e for e in data["entries"] if e["name"] == "LEA-128")
    payload = {
        "basicParams": {
            "algorithmName": "LEA-128",
            "roundNum": 1,
            "blockSize": entry["branch_num"] * entry["bitwidth"],
            "branchNum": entry["branch_num"],
        },
        "roundFunction": entry["graph"],
    }
    # 把一个 modadd 节点改名成 add，验证别名走通
    target = next(n for n in payload["roundFunction"]["nodes"] if n["type"] == "modadd")
    target["type"] = "add"

    result = StpLinearAnalyzer(payload).parse()
    cvc = result["cvc"]
    # add 节点经别名命中 modadd handler，carry/weight 约束照常生成
    assert "carry_v_add_" in cvc
    assert "weight_v_add_" in cvc
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && python -m pytest tests/test_linear_op_generic.py -q`
Expected: `test_min_srcs_enforced_via_call` 与 `test_alias_dispatches_through_emit_node` FAIL（当前直调 handler 不校验、`add` 无 handler 只留声明）；`test_unknown_node_type_lenient` PASS。

- [ ] **Step 3: 改 `emit_node`**

`stp_linear_analyzer.py` 顶部 import 追加（`from services.operators import OperatorRegistry` 旁）：

```python
from services.operators.stp.shared.op_common import canonical_linear_op
```

`emit_node` 当前 `:217-221`：

```python
        handler = OperatorRegistry.get_handler(node_type, namespace="stp/linear")
        if handler:
            handler(self.backend, dst_var, src_vars, {**local_props, '_node_id': node_id})
        else:
            logger.info(f"  -> 无算子 {node_type}，仅保留声明")
```

替换为：

```python
        canonical = canonical_linear_op(node_type)
        OperatorRegistry.call(
            canonical, self.backend, dst_var, src_vars,
            {**local_props, '_node_id': node_id},
            namespace="stp/linear", strict=False)
```

说明：
- `call(strict=False)`：已注册算子**恒执行** min_srcs/required_props 校验（`call` 内 strict 只影响未注册分支）；未注册类型返回 None，行为与现状"仅保留声明"一致。
- `canonical_linear_op` 把 `add/addition/plus` 归一为 `modadd`。

- [ ] **Step 4: 修 `stp/linear/xor` 的 min_srcs 元数据（分发硬化暴露的既有矛盾）**

> 背景：`handle_stp_linear_xor` 注册 `min_srcs=2`，但委托的 `handle_xor_impl`
> 明确支持 `len(srcs)==1`（差分 key=0 分支）。LEA 图的 XOR 节点有一路 key-var
> 输入，`emit_node` 从 `src_vars` 排除 key-var → XOR 以 1 src 到达分发。
> 旧实现直调 handler 绕过校验所以没爆；`call()` 使其生效后 4 个 LEA 集成测试
> 报 `ValueError: stp/linear/xor 要求至少 2 个输入源`。元数据应为 1。

`backend/app/services/operators/stp/stp_linear/linear.py:6`：

```python
@OperatorRegistry.register("xor", namespace="stp/linear", min_srcs=2)
```
→
```python
@OperatorRegistry.register("xor", namespace="stp/linear", min_srcs=1)
```

- [ ] **Step 5: 运行确认通过**

Run: `cd backend && python -m pytest tests/test_linear_op_generic.py tests/test_linear_operators.py tests/test_stp_linear_analyzer.py -q`
Expected: 全部通过（含 LEA 图改 `add` 类型的别名集成测试）。

- [ ] **Step 6: 分两个提交（各自独立绿）**

先提交 xor 元数据修复（独立、可解释）：

```bash
cd /home/asuka/CryptoPlatform
git add backend/app/services/operators/stp/stp_linear/linear.py
git commit -m "fix(linear): correct stp/linear xor min_srcs 2->1 for key-excluded srcs"
```

再提交 emit_node 分发改造 + 测试：

```bash
cd /home/asuka/CryptoPlatform
git add backend/app/services/analyzers/stp_linear_analyzer.py backend/tests/test_linear_op_generic.py
git commit -m "refactor(linear): dispatch emit_node via OperatorRegistry.call with alias normalization"
```

---

### Task 5: 全量回归验证

**Files:** 无改动（纯验证）

- [ ] **Step 1: 跑全部 stp 线性相关测试**

Run: `cd backend && python -m pytest tests/test_linear_op_generic.py tests/test_linear_operators.py tests/test_stp_linear_analyzer.py tests/test_stp_solver_weights.py tests/test_stp_rotate_fix.py -q`
Expected: 全部通过。

- [ ] **Step 2: 确认模型公式未动的降级面**

说明：Speck-32 6 轮 min weight=34 基准是**手动冒烟**（记录在记忆 `speck32-linear-verification`），无自动化测试断言。本次改动不动模型公式，仅改取宽与分发；`test_stp_solver_weights.py` 覆盖的是 `_compute_max_weight` 的 CVC 字符串解析（含 `BVPLUS` 动态权重项数计数），跑通即确认求解器上界推导未被破坏。

Run: `cd backend && python -m pytest tests/test_stp_solver_weights.py -q`
Expected: 全部通过（`0x10+0x08`、回退 0、BVPLUS 项数 3、camelCase 归一四组）。

- [ ] **Step 3: 收尾确认**

Run: `cd /home/asuka/CryptoPlatform && git log --oneline -4`
Expected: 最近 4 条为 Task 1-4 的提交（`op_common`、`modadd`、`rotate/permute`、`emit_node`），工作区干净。
