# STP 线性 modadd 进位感知重写 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 `stp/linear` 命名空间的 `modadd` 算子从常量权重占位近似重写为进位感知模型（动态权重），并让求解器正确推导动态权重的搜索上界。

**Architecture:** 移植参考实现 `chacha_lin(1).py:14-63` 的进位向量模型到平台算子：modadd 引入 `carry_{z} : BITVECTOR(width+1)`，逐位生成 8 条进位不等式，`carry[width]=0`，权重 `weight_{z} = BVPLUS(16, Σ_{j=1}^{width-1} carry[j])`（随掩码变化）。XOR/rotate 算子不动。sbox 加 TODO 延后。求解器 `_compute_max_weight` 增加 BVPLUS 动态权重识别。

**Tech Stack:** Python 3.13, STP 2.3.3 (CVC 约束), pytest, OperatorRegistry（装饰器注册）。

**Spec:** `docs/superpowers/specs/2026-08-19-stp-linear-modadd-rewrite-design.md`

---

## File Structure

- **Modify** `backend/app/services/operators/stp/stp_linear/nonlinear.py` — 重写 `handle_stp_linear_modadd`；删除 `_apply_simple_modadd_approx` / `_apply_precise_modadd_approx`；sbox 加 TODO。
- **Modify** `backend/app/services/solvers/stp_solver.py` — `_compute_max_weight` 识别 `weight_* = BVPLUS(16, ...)`。
- **Modify** `backend/tests/test_linear_operators.py` — 重写 `test_modadd_simple_approx` 为进位模型断言；新增权重位映射测试。
- **Modify** `backend/tests/test_stp_solver_weights.py` — 新增 BVPLUS 动态权重上界测试。

运行命令统一在 `backend/` 目录下：`cd backend && python -m pytest <path> -q`。

---

### Task 1: 重写 modadd 算子（TDD）

**Files:**
- Modify: `backend/app/services/operators/stp/stp_linear/nonlinear.py`
- Test: `backend/tests/test_linear_operators.py`

- [ ] **Step 1: 改写测试 `test_modadd_simple_approx` 为进位模型断言**

把 `backend/tests/test_linear_operators.py` 中的 `test_modadd_simple_approx` 整个替换为：

```python
def test_modadd_carry_model():
    """MODADD 进位感知模型：声明 carry 向量、8 条进位不等式、动态权重（非常量）。"""
    backend = _backend(block_size=32, branch_number=2)  # word_size=16
    handler = OperatorRegistry.get_handler("modadd", namespace="stp/linear")
    handler(backend, "dst_r1", ["x_r1", "y_r1"], {"bitwidth": 16})

    declarations = " ".join(backend.declarations)
    constraints = " ".join(backend.constraints)

    # 进位向量声明（16 位加法 → 17 位 carry）
    assert "carry_dst_r1 : BITVECTOR(17);" in declarations
    # 最高位进位固定 0
    assert "ASSERT(carry_dst_r1[16:16] = 0bin0);" in constraints
    # 进位不等式存在，不再用 z = x ⊕ y 的简化近似
    assert "BVGE" in constraints
    assert "ASSERT(dst_r1 = BVXOR(x_r1, y_r1));" not in constraints
    # 权重是动态 BVPLUS，非常量
    assert "ASSERT(weight_dst_r1 = BVPLUS(16," in constraints
    assert "0hex0008" not in constraints
    assert len(backend.weight_vars) == 1
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd backend && python -m pytest tests/test_linear_operators.py::test_modadd_carry_model -q`
Expected: FAIL — `AssertionError`（当前实现无 `carry_dst_r1` 声明，且 `0hex0008` 仍在）。

- [ ] **Step 3: 实现进位感知 modadd**

替换 `backend/app/services/operators/stp/stp_linear/nonlinear.py` 中 `handle_stp_linear_modadd` 及其两个私有函数。先改 imports（去掉不再使用的 `bvxor`、`zero_bin`）：

```python
from ...operator_registry import OperatorRegistry
from loguru import logger
from typing import List
```

完整替换（删除 `_apply_simple_modadd_approx` 与 `_apply_precise_modadd_approx`）：

```python
@OperatorRegistry.register("modadd", namespace="stp/linear", min_srcs=2)
def handle_stp_linear_modadd(backend, dst: str, srcs: List[str], props: dict):
    """
    线性分析中的 MODADD 约束生成（进位感知模型）。

    原理：z = x + y mod 2^n 的线性近似由进位向量完全刻画（参考 chacha_lin(1).py:14-63）。
    - 引入进位向量 s : BITVECTOR(n+1)
    - 对每位 i 施加 8 条进位不等式，关联 x[i], y[i], z[i], s[i], s[i+1]
    - 最高位进位固定为 0：s[n] = 0
    - 线性相关权重 = 活跃进位位数：Σ_{j=1}^{n-1} s[j]

    Args:
        backend: 后端上下文
        dst: 目标变量（输出掩码）
        srcs: 源变量列表 [x_mask, y_mask]
        props: 配置属性（width/bitwidth 决定加法位宽）
    """
    if len(srcs) < 2:
        logger.warning("MODADD 需要至少2个输入")
        return

    x_var, y_var = srcs[0], srcs[1]
    z_var = dst
    width = int(props.get('width', props.get('bitwidth', backend.config.word_size)))

    s_var = f"carry_{z_var}"
    backend.ensure_declaration(s_var, width + 1)

    # 每位 i 的 8 条进位不等式（移植 chacha_lin(1).py:18-56）
    for i in range(width):
        si, sj = f"{s_var}[{i}:{i}]", f"{s_var}[{i + 1}:{i + 1}]"
        xi, yi, zi = f"{x_var}[{i}:{i}]", f"{y_var}[{i}:{i}]", f"{z_var}[{i}:{i}]"

        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{sj}, 0bin00@{yi}, 0bin00@{si}), BVPLUS(3, 0bin00@{zi}, 0bin00@{xi})));")
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{sj}, 0bin00@{zi}, 0bin00@{xi}), BVPLUS(3, 0bin00@{yi}, 0bin00@{si})));")
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{sj}, 0bin00@{zi}, 0bin00@{si}), BVPLUS(3, 0bin00@{xi}, 0bin00@{yi})));")
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{sj}, 0bin00@{xi}, 0bin00@{si}), BVPLUS(3, 0bin00@{zi}, 0bin00@{yi})));")
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{sj}, 0bin00@{zi}, 0bin00@{yi}), BVPLUS(3, 0bin00@{xi}, 0bin00@{si})));")
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{sj}, 0bin00@{xi}, 0bin00@{yi}), BVPLUS(3, 0bin00@{zi}, 0bin00@{si})));")
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{zi}, 0bin00@{xi}, 0bin00@{yi}, 0bin00@{si}), 0bin00@{sj}));")
        backend.constraints.append(
            f"ASSERT(BVLE(BVPLUS(3, 0bin00@{sj}, 0bin00@{zi}, 0bin00@{xi}, 0bin00@{yi}, 0bin00@{si}), 0bin100));")

    # 最高位进位固定为 0
    backend.constraints.append(f"ASSERT({s_var}[{width}:{width}] = 0bin0);")

    # 动态权重 = 活跃进位位数（第 1..width-1 位）
    weight_var = f"weight_{z_var}"
    backend.ensure_declaration(weight_var, 16)
    terms = [f"0bin{'0' * 15}@{s_var}[{j}:{j}]" for j in range(1, width)]
    if terms:
        backend.constraints.append(f"ASSERT({weight_var} = BVPLUS(16, {', '.join(terms)}));")
    else:
        backend.constraints.append(f"ASSERT({weight_var} = 0hex0000);")
    backend.weight_vars.append(weight_var)

    logger.debug(f"MODADD 进位模型已生成: {x_var} + {y_var} = {z_var} (width={width})")
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd backend && python -m pytest tests/test_linear_operators.py -q`
Expected: PASS（含 `test_modadd_carry_model` 与既有 rotate/plain-var 测试）。

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/operators/stp/stp_linear/nonlinear.py backend/tests/test_linear_operators.py
git commit -m "feat(linear): rewrite stp/linear modadd as carry-aware model with dynamic weight"
```

---

### Task 2: 新增权重位映射测试

**Files:**
- Test: `backend/tests/test_linear_operators.py`

- [ ] **Step 1: 写测试**

在 `backend/tests/test_linear_operators.py` 末尾追加：

```python
def test_modadd_weight_bits_mapped():
    """权重 BVPLUS 项来自 carry[1]..carry[width-1]，不含第 0 位与最高进位。"""
    backend = _backend(block_size=32, branch_number=2)  # word_size=16
    handler = OperatorRegistry.get_handler("modadd", namespace="stp/linear")
    handler(backend, "dst_r1", ["x_r1", "y_r1"], {"bitwidth": 16})

    wline = next(c for c in backend.constraints if c.startswith("ASSERT(weight_dst_r1"))
    assert "carry_dst_r1[0:0]" not in wline           # 不含第 0 位
    assert "carry_dst_r1[16:16]" not in wline          # 不含最高进位
    for j in range(1, 16):
        assert f"carry_dst_r1[{j}:{j}]" in wline       # 含 1..15
```

- [ ] **Step 2: 运行测试确认通过（Task 1 已实现）**

Run: `cd backend && python -m pytest tests/test_linear_operators.py::test_modadd_weight_bits_mapped -q`
Expected: PASS。

- [ ] **Step 3: Commit**

```bash
git add backend/tests/test_linear_operators.py
git commit -m "test(linear): assert modadd dynamic weight maps carry bits 1..width-1"
```

---

### Task 3: 求解器识别动态权重的 max_weight 上界（TDD）

**Files:**
- Modify: `backend/app/services/solvers/stp_solver.py:312-324`
- Test: `backend/tests/test_stp_solver_weights.py`

- [ ] **Step 1: 写失败测试**

在 `backend/tests/test_stp_solver_weights.py` 末尾追加：

```python
def test_compute_max_weight_counts_bvplus_terms():
    """动态权重 weight_x = BVPLUS(16, <bit terms>) → 上界按项数计；total_weight 聚合不重复计。"""
    cvc = """
    carry_a : BITVECTOR(17);
    weight_v_modadd_node_A_r1 : BITVECTOR(16);
    ASSERT(weight_v_modadd_node_A_r1 = BVPLUS(16, 0bin000000000000000@carry_a[1:1], 0bin000000000000000@carry_a[2:2], 0bin000000000000000@carry_a[3:3]));
    total_weight : BITVECTOR(16);
    ASSERT(total_weight = BVPLUS(16, weight_v_modadd_node_A_r1));
    QUERY(FALSE);
    """
    assert STPSolver._compute_max_weight(cvc) == 3
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd backend && python -m pytest tests/test_stp_solver_weights.py::test_compute_max_weight_counts_bvplus_terms -q`
Expected: FAIL — `assert 0 == 3`。

- [ ] **Step 3: 实现**

替换 `backend/app/services/solvers/stp_solver.py` 的 `_compute_max_weight` 静态方法：

```python
@staticmethod
def _compute_max_weight(cvc: str) -> int:
    """
    从 CVC 推导最优搜索的理论最大权重。

    - 常量权重：weight_x = 0x.. → 直接相加。
    - 动态权重：weight_x = BVPLUS(16, <位项...>) → 每个位项最大为 1，上界 = 位项数。
      只统计含 ':' 的切片项（如 carry_a[1:1]），排除 total_weight = BVPLUS(16, weight_a, ..)
      这类变量聚合行，避免重复计数。
    """
    total = 0
    const_re = re.compile(r'ASSERT\(\s*weight_\w+\s*=\s*(0(?:x|hex|bin)?[0-9A-Fa-f]+)\s*\);')
    for m in const_re.finditer(cvc):
        total += parse_weight_value(m.group(1))

    bvplus_re = re.compile(r'ASSERT\(\s*weight_\w+\s*=\s*BVPLUS\(\s*16\s*,\s*([^)]+)\)\s*\);')
    for m in bvplus_re.finditer(cvc):
        terms = [t.strip() for t in m.group(1).split(',')]
        total += sum(1 for t in terms if ':' in t)
    return total
```

- [ ] **Step 4: 运行全部求解器权重测试确认通过**

Run: `cd backend && python -m pytest tests/test_stp_solver_weights.py -q`
Expected: PASS（新增 + 既有 `test_compute_max_weight_sums_weight_constants`、`test_compute_max_weight_no_weight_constants_returns_zero`）。

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/solvers/stp_solver.py backend/tests/test_stp_solver_weights.py
git commit -m "feat(solver): derive max_weight upper bound from BVPLUS dynamic weights"
```

---

### Task 4: sbox 加 TODO 延后标记

**Files:**
- Modify: `backend/app/services/operators/stp/stp_linear/nonlinear.py`

- [ ] **Step 1: 在 sbox 算子占位处加 TODO**

在 `handle_stp_linear_sbox` 中 `constraint = f"ASSERT({out_var} = {in_var});"` 之前插入：

```python
    # TODO(linear-sbox): 线性 S-box 需按 LAT 建模（LS : ARRAY BITVECTOR(2*m) OF BITVECTOR(16)，
    # 全量填充 weight+1/0 + 按 bitwidth 切片）。数据源：SboxPresets.get(preset_name)。
    # 当前为理想 S-box 占位（out=in, 权重 0），对真实 S-box 不正确。延后另起子任务。
```

- [ ] **Step 2: Commit**

```bash
git add backend/app/services/operators/stp/stp_linear/nonlinear.py
git commit -m "chore(linear): mark sbox LAT model as deferred TODO"
```

---

### Task 5: 全量回归 + 手动 STP 验证

**Files:** 无（验证）

- [ ] **Step 1: 跑线性相关全部测试**

Run: `cd backend && python -m pytest tests/test_linear_operators.py tests/test_stp_solver_weights.py tests/test_stp_linear_analyzer.py tests/test_stp_linear_vm.py tests/test_stp_rotate_fix.py -q`
Expected: 全部 PASS。

- [ ] **Step 2: 端到端 Speck-32 生成 CVC 并验证动态权重**

Run（backend 目录）：

```bash
python -c "
import json, sys
sys.path.insert(0, 'app')
data = json.load(open('app/data/roundfunc_library.json'))
entry = next(e for e in data['entries'] if e['name'] == 'Speck-32')
payload = {
  'basicParams': {'algorithmName': 'Speck-32', 'roundNum': 1, 'blockSize': entry['branch_num']*entry['bitwidth'], 'branchNum': entry['branch_num']},
  'roundFunction': entry['graph'],
}
from app.services.analyzers.stp_linear_analyzer import StpLinearAnalyzer
res = StpLinearAnalyzer(payload).parse()
cvc = res['cvc']
wlines = [l for l in cvc.splitlines() if l.startswith('ASSERT(weight_')]
print('\n'.join(wlines))
open('/tmp/speck_lin.cvc', 'w').write(cvc)
"
```

Expected 输出：`ASSERT(weight_v_modadd_node_6W4RYIQN_r1 = BVPLUS(16, 0bin000000000000000@carry_...`（动态表达式，非 `0hex0008` 常量）。

- [ ] **Step 3: STP 求解确认可解**

Run: `cd /tmp && timeout 60 stp speck_lin.cvc | head -5`
Expected: `Invalid.` 且反例含 `ASSERT( ... := ... )`（模型 SAT，存在合法线性 trail）。

- [ ] **Step 4: 验证求解器对动态权重推导正确上界**

Run（backend 目录）：

```bash
python -c "
from services.solvers.stp_solver import STPSolver
cvc = open('/tmp/speck_lin.cvc').read()
print('computed max_weight =', STPSolver._compute_max_weight(cvc))
"
```

Expected: `computed max_weight = 15`（16 位 modadd 的进位位 1..15 = 15 项，动态上界被正确推导；旧实现会得到 0，回退默认 128）。

说明：权重的"随掩码动态变化"由 Task 1 生成的 CVC 结构（`weight = BVPLUS(16, ...carry[j]...)`）保证——carry 是自由变量，不同 trail 取不同值；本步骤只验证求解器不再低估搜索上界。
