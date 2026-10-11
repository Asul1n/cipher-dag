# 固定路径「固定哪端」Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让固定路径分析支持"只固定输入 / 只固定输出 / 两端都固定"（由用户选），并让差分与线性**共用同一份**固定端注入实现。

**Architecture:** 新增 `services/analyzers/fixed_sides.py`：`Side` 枚举 + 纯函数（解析固定端、去重键、变量名、归一化）+ `FixedSidesMixin`（唯一一份注入实现，`_fixed_noun` 区分日志措辞）。两个分析器改为继承该 mixin 并删除各自的重复实现；`_run_all_sat` 增加 `dedupe` 参数（去重键 = 自由端）；两个 handler 按固定端数量路由；前端 `fixOutput: boolean` 改为单选 `fixedSide`。

**Tech Stack:** Python 3.13 / pytest（后端，包根 `backend/`，`sys.path` 含 `backend/app`）、STP 求解器、Vue 3 + TypeScript + vitest + @vue/test-utils + Element Plus（前端）。

**Spec:** `docs/superpowers/specs/2026-10-11-fixed-path-both-sides-design.md`

**运行命令约定**（务必用对工作目录，包名是 `app.*` / `services.*` 混用）：
- 后端测试：`cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/<file> -q`
- 前端测试：`cd /home/asuka/CryptoPlatform/frontend && npx vitest run <file>`

---

### Task 1: `fixed_sides.py` 的纯函数

**Files:**
- Create: `backend/app/services/analyzers/fixed_sides.py`
- Test: `backend/tests/unit/test_fixed_sides.py`

- [ ] **Step 1: 先写失败测试**

创建 `backend/tests/unit/test_fixed_sides.py`：

```python
# backend/tests/unit/test_fixed_sides.py
"""「固定哪端」的纯函数：解析固定端、去重键、变量名、归一化。"""
import pytest

from app.services.analyzers.fixed_sides import (
    Side,
    dedupe_side,
    normalize_branch_values,
    resolve_fixed_sides,
    side_var,
)


def test_resolve_input_only():
    assert resolve_fixed_sides(['0x1'], None) == (Side.INPUT,)


def test_resolve_output_only():
    assert resolve_fixed_sides(None, ['0x1']) == (Side.OUTPUT,)


def test_resolve_both():
    assert resolve_fixed_sides('0x1', '0x2') == (Side.INPUT, Side.OUTPUT)


def test_resolve_all_zero_value_still_counts_as_present():
    """固定成全 0 是合法输入，不能当"没填"。"""
    assert resolve_fixed_sides(['0x0', '0x0'], None) == (Side.INPUT,)


def test_resolve_nothing_raises():
    with pytest.raises(ValueError, match='至少需要固定一端'):
        resolve_fixed_sides([], '   ')


def test_resolve_error_mentions_kind():
    """报错要区分差分/掩码，便于前端定位。"""
    with pytest.raises(ValueError, match='掩码'):
        resolve_fixed_sides(None, None, kind='掩码')


def test_dedupe_side_is_the_free_side():
    assert dedupe_side((Side.INPUT,)) == 'output'
    assert dedupe_side((Side.OUTPUT,)) == 'input'
    assert dedupe_side(()) == 'input'                          # 自动搜索：两端全自由
    assert dedupe_side((Side.INPUT, Side.OUTPUT)) == 'input'   # 不该调用，保证全定义


def test_side_var_names():
    assert side_var(Side.INPUT, 2, 4) == 'input2_r1'
    assert side_var(Side.OUTPUT, 2, 4) == 'output2_r4'


def test_normalize_branch_values_from_list():
    assert normalize_branch_values(['0x1', '0x8'], 8, 64) == ['00000001', '00000008']


def test_normalize_branch_values_from_state_splits_by_branch_width():
    assert normalize_branch_values('0x0000000100000002', 8, 64) == ['00000001', '00000002']
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/unit/test_fixed_sides.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.services.analyzers.fixed_sides'`

- [ ] **Step 3: 写实现**

创建 `backend/app/services/analyzers/fixed_sides.py`：

```python
# backend/app/services/analyzers/fixed_sides.py
"""固定路径的「固定哪端」：解析、注入、校验、枚举去重键。

差分与线性在这里**共用同一份实现**——"固定"就是给某一端每个分支写一句
`ASSERT(var = 0hex<值>)`；两个域的变量命名（`input{b}_r1` / `output{b}_r{round_num}`）、
取图上下文的方式都完全一致（原先两份实现经 difflib 比对逐字符相同，只差日志措辞）。

**为什么放在 analyzers/ 而不是 services/fixed_path/**：后者的 `__init__` 在模块级
导入两个 handler，而 handler 又导入分析器；分析器若从 `fixed_path/` 导入本模块即成
循环导入（实测 `import services.fixed_path` 会连带拉起两个分析器模块）。
"""
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

__all__ = [
    'Side',
    'resolve_fixed_sides',
    'dedupe_side',
    'side_var',
    'normalize_branch_values',
    'FixedSidesMixin',
]


class Side(str, Enum):
    """固定路径的两端。"""

    INPUT = 'input'
    OUTPUT = 'output'


def _present(value: Any) -> bool:
    """该端是否给了值。None / 空列表 / 空串都算没给（`['0x0','0x0']` 仍算给了）。"""
    if value is None:
        return False
    if isinstance(value, (list, tuple)):
        return len(value) > 0
    return str(value).strip() != ''


def resolve_fixed_sides(input_value: Any, output_value: Any, *,
                        kind: str = '差分') -> Tuple[Side, ...]:
    """按"哪端给了值"推出固定端；一端或两端均可，两端都没给 → ValueError。"""
    sides: List[Side] = []
    if _present(input_value):
        sides.append(Side.INPUT)
    if _present(output_value):
        sides.append(Side.OUTPUT)
    if not sides:
        raise ValueError(
            f"固定路径{kind}分析至少需要固定一端：输入或输出（两端都留空无从分析）")
    return tuple(sides)


def dedupe_side(fixed: Tuple[Side, ...]) -> str:
    """枚举去重键 = **自由**的那一端（返回 'input' / 'output'）。

    - 仅固定输入 → 'output'（自由端是输出）
    - 仅固定输出 / 两端全自由（自动搜索）→ 'input'
    两端都固定时不该调用（该情形走 `run_fixed_path` 阻断中间变量）。
    """
    return 'output' if fixed == (Side.INPUT,) else 'input'


def side_var(side: Side, branch: int, round_num: int) -> str:
    """该端第 branch 个分支的 STP 变量名：输入取第 1 轮，输出取最后一轮。"""
    if side is Side.INPUT:
        return f"input{branch}_r1"
    return f"output{branch}_r{round_num}"


def normalize_branch_values(value: Any, width_hex: int, block_size: int) -> List[str]:
    """把某一端的值规范成逐分支十六进制串（不含前缀，长度 = width_hex）。

    - 列表（branch 模式）→ 逐项规范化
    - 字符串（state 模式）→ 去掉 0x/0hex 前缀、补齐到整块宽度后按分支位宽切分
    """
    if isinstance(value, list):
        values = value
    else:
        hex_str = str(value).lower()
        for prefix in ('0x', '0hex'):
            if hex_str.startswith(prefix):
                hex_str = hex_str[len(prefix):]
        total_hex = block_size // 4
        hex_str = hex_str.zfill(total_hex)
        values = [hex_str[i:i + width_hex] for i in range(0, total_hex, width_hex)]

    result: List[str] = []
    for v in values:
        hs = str(v).lower()
        for prefix in ('0x', '0hex'):
            if hs.startswith(prefix):
                hs = hs[len(prefix):]
        result.append(hs.zfill(width_hex))
    return result
```

（`FixedSidesMixin` 在 Task 2 加，本任务先不加，保持测试只覆盖纯函数。）

- [ ] **Step 4: 跑测试确认通过**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/unit/test_fixed_sides.py -q`
Expected: PASS — 10 passed

- [ ] **Step 5: 提交**

```bash
cd /home/asuka/CryptoPlatform
git add backend/app/services/analyzers/fixed_sides.py backend/tests/unit/test_fixed_sides.py
git commit -m "feat(fixed): 新增「固定哪端」的共享纯函数（解析/去重键/变量名/归一化）
Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 2: `FixedSidesMixin` + 差分侧接入

**Files:**
- Modify: `backend/app/services/analyzers/fixed_sides.py`（追加 mixin）
- Modify: `backend/app/services/analyzers/stp_diff_analyzer.py`（类声明、删 `set_fixed_path` / `_normalize_branch_diff` / `_apply_fixed_path_constraints`）
- Test: `backend/tests/unit/test_fixed_sides_injection.py`（新建）
- 回归：`backend/tests/unit/test_fixed_path_analyzer.py`（**不改动**，必须保持全绿）

- [ ] **Step 1: 先写失败测试**

创建 `backend/tests/unit/test_fixed_sides_injection.py`：

```python
# backend/tests/unit/test_fixed_sides_injection.py
"""固定端注入：差分与线性**共用一份实现**，注入结果必须逐字相同。

（两个分析器在本测试的脚手架下产出完全相同的断言列表——实测确认；
故本文件既是新增的"只固定输出"注入测试，也是"实现只有一份"的钉子。）
"""
import pytest

from services.analyzers.stp_diff_analyzer import StpDiffAnalyzer
from services.analyzers.stp_linear_analyzer import StpLinearAnalyzer


def _analyzer(cls, branch_num=2, round_num=2, block_size=64):
    """空图 + 手工注入输入/输出索引（沿用 test_fixed_path_analyzer.py 的做法）。"""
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
    a = cls(payload)
    a._input_idx = {f'in{i}': i for i in range(1, branch_num + 1)}
    a._output_idx = {f'out{i}': i for i in range(1, branch_num + 1)}
    a._node_meta = {}
    for i in range(1, branch_num + 1):
        a._node_meta[f'in{i}'] = {
            'role': 'input', 'idx': i, 'type': 'plain-var', 'id': f'in{i}'}
        a._node_meta[f'out{i}'] = {
            'role': 'output', 'idx': i, 'type': 'plain-var', 'id': f'out{i}'}
    return a


BOTH = [StpDiffAnalyzer, StpLinearAnalyzer]


@pytest.mark.parametrize('cls', BOTH)
def test_both_sides_inject_identical_assertions(cls):
    """两端都固定：两个域产出**逐字相同**的断言。"""
    a = _analyzer(cls)
    a.set_fixed_path('branch', ['0x1', '0x2'], ['0x0', '0x8'])
    a._apply_fixed_path_constraints()
    assert a.backend.constraints == [
        'ASSERT(input1_r1 = 0hex00000001);',
        'ASSERT(input2_r1 = 0hex00000002);',
        'ASSERT(output1_r2 = 0hex00000000);',
        'ASSERT(output2_r2 = 0hex00000008);',
    ]


@pytest.mark.parametrize('cls', BOTH)
def test_output_only_injects_only_output(cls):
    """只固定输出：输入一句都不注入。"""
    a = _analyzer(cls)
    a.set_fixed_path('branch', None, ['0x0', '0x8'])
    a._apply_fixed_path_constraints()
    assert a.backend.constraints == [
        'ASSERT(output1_r2 = 0hex00000000);',
        'ASSERT(output2_r2 = 0hex00000008);',
    ]


@pytest.mark.parametrize('cls', BOTH)
def test_input_only_injects_only_input(cls):
    """只固定输入：输出一句都不注入。"""
    a = _analyzer(cls)
    a.set_fixed_path('branch', ['0x1', '0x2'], None)
    a._apply_fixed_path_constraints()
    assert a.backend.constraints == [
        'ASSERT(input1_r1 = 0hex00000001);',
        'ASSERT(input2_r1 = 0hex00000002);',
    ]


@pytest.mark.parametrize('cls', BOTH)
def test_neither_side_raises_at_set_time(cls):
    a = _analyzer(cls)
    with pytest.raises(ValueError, match='至少需要固定一端'):
        a.set_fixed_path('branch', None, None)


@pytest.mark.parametrize('cls', BOTH)
def test_output_branch_count_mismatch_raises(cls):
    """只固定输出时也要校验分支数（原先输出侧是可选、校验不了）。"""
    a = _analyzer(cls)
    a.set_fixed_path('branch', None, ['0x0'])
    with pytest.raises(ValueError, match='输出'):
        a._apply_fixed_path_constraints()
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/unit/test_fixed_sides_injection.py -q`
Expected: FAIL — `AttributeError: 'StpDiffAnalyzer' object has no attribute '_fixed_noun'` 或 `test_output_only_*` 断言不符（现实现会把 `None` 输入当成字符串 `'None'` 注入）

- [ ] **Step 3: 给 `fixed_sides.py` 追加 mixin**

在 `backend/app/services/analyzers/fixed_sides.py` 末尾追加：

```python
class FixedSidesMixin:
    """把 `_fixed_path` 里给了值的那一端（或两端）固定成断言。**唯一实现**。

    宿主类需提供：`default_width`、`block_size`、`round_num`、`schedule`、`graph_ctx`、
    `_input_idx`、`_output_idx`、`ensure_declaration()`、`backend.constraints`。
    子类可覆盖 `_fixed_noun`（'差分' / '掩码'）以决定日志与报错措辞。
    """

    _fixed_noun = '差分'
    _fixed_path: Optional[Dict[str, Any]] = None

    def set_fixed_path(self, input_mode: str, input_value: Any, output_value: Any) -> None:
        """设置固定路径配置。哪一端给了值就固定哪一端（一端或两端均可）。

        两端都留空 → ValueError（原先的"inputDiff 必填"）。
        """
        sides = resolve_fixed_sides(input_value, output_value, kind=self._fixed_noun)
        self._fixed_path = {
            'input_mode': input_mode,
            'input_value': input_value,
            'output_value': output_value,
            'sides': sides,
        }
        logger.info(
            f"设置固定路径: mode={input_mode}, sides={[s.value for s in sides]}, "
            f"input={input_value}, output={output_value}")

    def _apply_fixed_path_constraints(self) -> None:
        """逐分支固定被选中的那一端（或两端）：一句 `ASSERT(var = 0hex<值>)`。"""
        fp = self._fixed_path
        if not fp:
            return

        round1_ctx = self.graph_ctx[self.schedule[0]]
        last_ctx = self.graph_ctx[self.schedule[self.round_num - 1]]

        # 分支映射：优先用第 1/末轮图 ctx 的分支顺序；空图（合成/旧单测直接注入
        # _input_idx/_output_idx 的场景）回退到旧索引映射，保证语义等价。
        branch_map = {
            Side.INPUT: (round1_ctx['input_nodes']
                         or {idx: nid for nid, idx in self._input_idx.items()}),
            Side.OUTPUT: (last_ctx['output_nodes']
                          or {idx: nid for nid, idx in self._output_idx.items()}),
        }
        value_of = {
            Side.INPUT: fp.get('input_value'),
            Side.OUTPUT: fp.get('output_value'),
        }
        widths = self.default_width // 4
        sides = tuple(fp['sides'])
        word = {Side.INPUT: '输入', Side.OUTPUT: '输出'}

        for side in (Side.INPUT, Side.OUTPUT):
            if side not in sides:
                logger.info(f"未固定{word[side]}{self._fixed_noun} → {word[side]}自由，不注入约束")
                continue

            values = normalize_branch_values(value_of[side], widths, self.block_size)
            targets = branch_map[side]
            if len(values) != len(targets):
                raise ValueError(
                    f"{word[side]}{self._fixed_noun}分支数 {len(values)} 与"
                    f"实际{word[side]}节点数 {len(targets)} 不符")

            for b in range(1, len(targets) + 1):
                var = side_var(side, b, self.round_num)
                self.ensure_declaration(var, self.default_width)
                self.backend.constraints.append(f"ASSERT({var} = 0hex{values[b - 1]});")
                logger.info(f"固定{word[side]}{self._fixed_noun}: {var} = 0hex{values[b - 1]}")
```

同时在文件顶部的 import 后加 `from loguru import logger`（该文件此前没有 loguru 依赖）：

```python
from loguru import logger
```

- [ ] **Step 4: 差分分析器接入 mixin**

在 `backend/app/services/analyzers/stp_diff_analyzer.py` 中：

(a) 顶部 import 增加：

```python
from services.analyzers.fixed_sides import FixedSidesMixin
```

(b) 类声明由 `class StpDiffAnalyzer(BaseGraphParser):` 改为：

```python
class StpDiffAnalyzer(FixedSidesMixin, BaseGraphParser):
    """差分 STP 分析器。（固定端注入与线性侧共用 FixedSidesMixin。）"""

    _fixed_noun = '差分'
```

(c) **删除** `_normalize_branch_diff` 整个方法（约 99-123 行）。

(d) **删除** `_apply_fixed_path_constraints` 整个方法（约 125-172 行）。

(e) **删除** `set_fixed_path` 整个方法（约 83-97 行）——改由 mixin 提供（参数位置不变，调用点无需改）。

(f) `__init__` 里的 `self._fixed_path: Optional[Dict] = None` 保留（与 mixin 的类属性默认值并存，无害）。

- [ ] **Step 5: 跑新测试 + 既有回归**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/unit/test_fixed_sides_injection.py tests/unit/test_fixed_sides.py tests/unit/test_fixed_path_analyzer.py -q`
Expected: **23 passed, 2 failed** —— `test_fixed_path_analyzer.py` 的 5 个用例**未改动**且必须通过（它的报错文案断言 `输入差分分支数` 由 `_fixed_noun` 保住）。剩下的 2 条失败是 `test_fixed_sides_injection.py` 的 `[StpLinearAnalyzer]` 参数化：该文件对整个 `[StpDiffAnalyzer, StpLinearAnalyzer]` 参数化，而线性分析器要到 **Task 3** 才接入 mixin，**这 2 条在 Task 3 完成后转绿**（Task 3 Step 3 把本文件列为回归文件即为此意）。因此 Task 2 与 Task 3 应合并为一个提交点。

- [ ] **Step 6: 提交**

```bash
cd /home/asuka/CryptoPlatform
git add backend/app/services/analyzers/fixed_sides.py backend/app/services/analyzers/stp_diff_analyzer.py backend/tests/unit/test_fixed_sides_injection.py
git commit -m "refactor(fixed): 固定端注入抽成 FixedSidesMixin，差分侧接入并删掉重复实现
Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 3: 线性侧接入（删掉第二份重复实现）

**Files:**
- Modify: `backend/app/services/analyzers/stp_linear_analyzer.py`
- Modify: `backend/app/services/fixed_path/linear_stp.py:55-62`（调用点改共享函数）
- 回归：`backend/tests/unit/test_fixed_sides_injection.py`、`backend/tests/test_stp_linear_analyzer.py`、`backend/tests/test_linear_op_generic.py`

- [ ] **Step 1: 线性分析器接入 mixin**

在 `backend/app/services/analyzers/stp_linear_analyzer.py` 中：

(a) 顶部 import 增加（`normalize_branch_values` 只在 handler 里用，本文件不导入，避免未使用 import）：

```python
from services.analyzers.fixed_sides import FixedSidesMixin
```

(b) 类声明由 `class StpLinearAnalyzer(BaseGraphParser):` 改为：

```python
class StpLinearAnalyzer(FixedSidesMixin, BaseGraphParser):
    """线性 STP 分析器。（固定端注入与差分侧共用 FixedSidesMixin。）"""

    _fixed_noun = '掩码'
```

(c) **删除** `set_fixed_path`（约 64-71 行）、`_normalize_branch_mask`（约 73-97 行）、`_apply_fixed_path_constraints`（约 99-146 行）三个方法。

(d) `__init__` 里的 `self._fixed_path: Optional[Dict] = None` 保留。

- [ ] **Step 2: 改掉 handler 里对已删方法的调用**

`backend/app/services/fixed_path/linear_stp.py` 顶部 import 增加：

```python
from services.analyzers.fixed_sides import normalize_branch_values, resolve_fixed_sides, dedupe_side
```

（`resolve_fixed_sides` / `dedupe_side` 在 Task 6 用；本步若只想最小改动，可先只加 `normalize_branch_values`，Task 6 再补另外两个。）

把 `handle()` 里这两行：

```python
        input_masks = [f"0x{v}" for v in analyzer._normalize_branch_mask(input_mask, width_hex)]
        output_masks = (
            [f"0x{v}" for v in analyzer._normalize_branch_mask(output_mask, width_hex)]
            if output_mask else []
        )
```

改为：

```python
        input_masks = (
            [f"0x{v}" for v in normalize_branch_values(input_mask, width_hex, analyzer.block_size)]
            if input_mask else []
        )
        output_masks = (
            [f"0x{v}" for v in normalize_branch_values(output_mask, width_hex, analyzer.block_size)]
            if output_mask else []
        )
```

（顺带修掉一处潜在崩溃：原先 `input_mask` 为空时 `_normalize_branch_mask(None, ...)` 会拿字符串 `'None'` 去切分；Task 6 起 input 可为空，必须加 `if input_mask`。）

- [ ] **Step 3: 跑回归**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/unit/test_fixed_sides_injection.py tests/test_stp_linear_analyzer.py tests/test_linear_op_generic.py tests/unit/test_fixed_path_analyzer.py -q`
Expected: PASS — 全绿

- [ ] **Step 4: 确认两份实现确实只剩一份**

Run: `cd /home/asuka/CryptoPlatform/backend && grep -rn "_normalize_branch_mask\|_normalize_branch_diff\|def _apply_fixed_path_constraints" app/ | grep -v __pycache__`
Expected: 只剩 `app/services/analyzers/fixed_sides.py` 里的 1 处 `def _apply_fixed_path_constraints`，其余无输出

- [ ] **Step 5: 提交**

```bash
cd /home/asuka/CryptoPlatform
git add backend/app/services/analyzers/stp_linear_analyzer.py backend/app/services/fixed_path/linear_stp.py
git commit -m "refactor(fixed): 线性侧改用共享注入实现，删掉第二份重复代码
Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 4: 求解器支持"按自由端去重"

**Files:**
- Modify: `backend/app/services/solvers/stp_solver.py`（`_run_all_sat`、新增 `_extract_final_output_vars`、`_build_diff_blocking` 改名）
- Test: `backend/tests/test_all_sat_dedupe_side.py`（新建）
- 回归：`backend/tests/test_all_sat_diversity.py`、`backend/tests/test_all_sat_ordered.py`（**不改动**，必须全绿）

- [ ] **Step 1: 先写失败测试**

创建 `backend/tests/test_all_sat_dedupe_side.py`：

```python
# backend/tests/test_all_sat_dedupe_side.py
"""去重键 = 自由端：`_run_all_sat(dedupe=...)` 的变量提取。

（`dedupe='input'` 是默认值，自动搜索模式依赖它——见 test_all_sat_diversity.py。）
"""
from app.services.solvers.stp_solver import STPSolver

CVC = """
input1_r1 : BITVECTOR(16);
input2_r1 : BITVECTOR(16);
output1_r1 : BITVECTOR(16);
output2_r1 : BITVECTOR(16);
output1_r3 : BITVECTOR(16);
output2_r3 : BITVECTOR(16);
ASSERT(input1_r1 = output1_r1);
QUERY(FALSE);
"""


def test_extract_final_output_vars_takes_last_round_only():
    """只取最后一轮的输出变量（中间轮的 output*_r1 不算"输出差分"）。"""
    assert STPSolver._extract_final_output_vars(CVC) == ['output1_r3', 'output2_r3']


def test_extract_final_output_vars_handles_two_digit_rounds():
    """轮次按**数值**取最大，不是按字符串比较（r10 > r9）。"""
    cvc = "output1_r9 : BITVECTOR(16);\noutput1_r10 : BITVECTOR(16);\nQUERY(FALSE);\n"
    assert STPSolver._extract_final_output_vars(cvc) == ['output1_r10']


def test_extract_final_output_vars_empty_when_absent():
    assert STPSolver._extract_final_output_vars("input1_r1 : BITVECTOR(16);\nQUERY(FALSE);") == []
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/test_all_sat_dedupe_side.py -q`
Expected: FAIL — `AttributeError: type object 'STPSolver' has no attribute '_extract_final_output_vars'`

- [ ] **Step 3: 实现求解器改动**

在 `backend/app/services/solvers/stp_solver.py` 中：

(a) `_run_all_sat` 签名加参数：

```python
    def _run_all_sat(self, cvc: str, limit: int, max_w: int = 0,
                     dedupe: str = 'input') -> List[Dict[str, str]]:
```

(b) 其 docstring 的前两段替换为：

```
        按权重升序枚举特征（"所有路径"模式），**两趟**：

        - **第一趟（多样性优先）**：逐权重注入 `total_weight = w`，但只阻断 `dedupe`
          指定的那一端的变量，阻断集跨权重档累积 → 该端每个取值只出一条代表。
          `dedupe='input'` 阻断 `input{b}_r1`（自动搜索、只固定输出都用它）；
          `dedupe='output'` 阻断最后一轮的 `output{b}_rN`（只固定输入时用它——
          此时输入被固定，阻断输出才是"探索输出差分分布"）。
        - **第二趟（补齐内部变体）**：仅当第一趟没填满 limit 时执行，改用**全变量阻断**
          枚举剩余特征，跳过第一趟已返回的赋值。

        于是默认（小 limit）拿到的是"去重端互不相同"的一批；提高 limit 后可拿到
        全部特征。全程按权重升序，故最优解一定在最前；超时时已收集的即 best-so-far。
```

(c) 把该函数体内第一趟相关的三处改名，并按 `dedupe` 取变量：

```python
        levels = list(range(0, max_w + 1)) if declared else [None]
        dedupe_vars = (self._extract_final_output_vars(cvc) if dedupe == 'output'
                       else self._extract_round1_input_vars(cvc))
```

```python
        # ---- 第一趟：多样性优先（只阻断去重端的变量，阻断集跨档累积）----
        dedupe_block = ""  # 累积的阻断语句文本，一次插入，避免 O(n²) 字符串拷贝
```

（`while` 内）

```python
                current = base_cvc(w)
                if dedupe_block:
                    current = self._insert_before_query(current, dedupe_block)
                status, model = self._all_sat_call(current, w, results)
                if status != "SAT":
                    break
                results.append(model)
                if dedupe_vars:
                    dedupe_block += self._build_dedupe_blocking(model, dedupe_vars) + "\n"
            if not dedupe_vars:
                break  # 无去重变量，第一趟即全部
```

(d) 第二趟那行注释改为：

```python
        # ---- 第二趟：全变量阻断，补齐同一去重端的内部变体 ----
```

(e) 把 `_build_diff_blocking` 改名为 `_build_dedupe_blocking`（名字不再局限于"差分"），实现不变：

```python
    @staticmethod
    def _build_dedupe_blocking(model: Dict[str, str], dedupe_vars: List[str]) -> str:
        """阻断某个"去重端"取值组合（不阻断其它变量，故其它变体仍可枚举到）。"""
        terms = [f"({v} = {model[v]})" for v in dedupe_vars if v in model]
        if not terms:
            return ""
        return f"ASSERT(NOT({' AND '.join(terms)}));"
```

(f) 在 `_extract_round1_input_vars` 之后新增：

```python
    @staticmethod
    def _extract_final_output_vars(cvc: str) -> List[str]:
        """最后一轮输出变量（output{b}_rN）—— 即"输出差分/掩码"本身，用于自由端去重阻断。

        轮次按**数值**取最大（避免 r10 被字符串比较当成最小）。实测差分与线性的 CVC
        都声明了 output{b}_r{k}，故不需要回退分支。
        """
        found = re.findall(r"\b(output\d+_r(\d+))\b", cvc)
        if not found:
            return []
        last_round = max(int(r) for _, r in found)
        return sorted({var for var, r in found if int(r) == last_round})
```

- [ ] **Step 4: 跑新测试 + 去重语义回归**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/test_all_sat_dedupe_side.py tests/test_all_sat_diversity.py tests/test_all_sat_ordered.py -q`
Expected: PASS — 全绿（`dedupe` 默认 `'input'`，故自动搜索的两套去重测试行为不变）

- [ ] **Step 5: 提交**

```bash
cd /home/asuka/CryptoPlatform
git add backend/app/services/solvers/stp_solver.py backend/tests/test_all_sat_dedupe_side.py
git commit -m "feat(fixed): _run_all_sat 支持按「自由端」去重（dedupe=input|output）
Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 5: 差分 handler 支持只固定输出

**Files:**
- Modify: `backend/app/services/fixed_path/differential_stp.py`
- Modify: `backend/tests/test_fixed_path_input_only.py`（过时断言与注释）
- Modify: `backend/tests/unit/test_fixed_path_handler.py`（`test_missing_diff_raises` 断言的旧文案 `inputDiff` → `至少需要固定一端`）
- Test: `backend/tests/test_fixed_path_sides.py`（新建）

- [ ] **Step 1: 先写失败测试**

创建 `backend/tests/test_fixed_path_sides.py`：

```python
# backend/tests/test_fixed_path_sides.py
"""固定路径「固定哪端」：只固定输入 / 只固定输出 / 两端都固定（差分 + 线性）。

关键语义：
- 只固定一端时，统计值（概率和/相关和）只是"已枚举轨迹之和"，不是真实值
  → 结果里 `input_fixed` / `output_fixed` 供前端提示。
- 枚举去重键 = **自由端**：只固定输出 → 每个输入差分一条代表。
"""
import json
from pathlib import Path

import pytest

from app.services.fixed_path import run_fixed_path


def _speck32_payload(**over):
    lib_path = Path(__file__).resolve().parents[1] / "app" / "data" / "roundfunc_library.json"
    entry = next(e for e in json.loads(lib_path.read_text(encoding="utf-8"))["entries"]
                 if e["name"] == "Speck-32")
    graph = json.loads(json.dumps(entry["graph"]))
    for node in graph["nodes"]:
        node.setdefault("ports", {"inputs": [], "outputs": []})
    payload = {
        "basicParams": {
            "algorithmName": "Speck-32",
            "roundNum": 4,
            "blockSize": entry["branch_num"] * entry["bitwidth"],
            "branchNum": entry["branch_num"],
            "roundFunction": "Generated from graph",
        },
        "roundFunction": graph,
        "mode": "fixed",
        "isLastRoundDifferent": False,
        "domain": "differential",
        "inputMode": "branch",
        "solverConfig": {"engine": "stp", "timeout": 300},
    }
    payload.update(over)
    return payload


# ---------- 参数校验 ----------

def test_neither_side_raises():
    """两端都留空 → 报错（原先只校验输入）。"""
    with pytest.raises(ValueError, match="至少需要固定一端"):
        run_fixed_path(_speck32_payload())


# ---------- 只固定输出（差分） ----------

def test_output_only_enumerates_reachable_inputs():
    """只固定输出差分 (8000,840A) → 枚举 4 轮能到达它的路径。

    实测：20 条 / 0.79s，权重 5→11 升序，输入差分互不相同。
    """
    res = run_fixed_path(_speck32_payload(
        outputDiff=["0x8000", "0x840A"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 20},
    ))
    assert res["output_fixed"] is True
    assert res["input_fixed"] is False
    assert res["solve_status"] == "sat"
    assert res["trail_count"] >= 5

    # 每条解的最终输出都等于给定值
    for m in res["solutions"]:
        assert m["output1_r4"] == "0x8000"
        assert m["output2_r4"] == "0x840A"

    # 去重键 = 自由端（输入）→ 输入差分互不相同
    inputs = [(m["input1_r1"], m["input2_r1"]) for m in res["solutions"]]
    assert len(set(inputs)) == len(inputs), f"输入差分应互不相同: {inputs}"

    # 权重升序（第一趟按权重分层）
    weights = [int(m["total_weight"], 16) for m in res["solutions"]]
    assert weights == sorted(weights)


def test_output_only_optimal_gives_min_weight_and_its_input():
    """只固定输出 + optimal → 最小权重那条及其输入差分（实测 4 轮为 5）。"""
    res = run_fixed_path(_speck32_payload(
        outputDiff=["0x8000", "0x840A"],
        solverConfig={"engine": "stp", "timeout": 300, "fixedStrategy": "optimal"},
    ))
    assert res["strategy"] == "optimal"
    assert res["trail_count"] == 1
    assert int(res["solutions"][0]["total_weight"], 16) == 5
    assert res["solutions"][0]["output1_r4"] == "0x8000"


def test_output_only_respects_weight_threshold():
    """只固定输出 + 权重阈值 → 返回的路径权重全部 ≤ 阈值。"""
    res = run_fixed_path(_speck32_payload(
        outputDiff=["0x8000", "0x840A"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 50,
                      "fixedStrategy": "enumerate", "weightThreshold": 6},
    ))
    weights = [int(m["total_weight"], 16) for m in res["solutions"]]
    assert weights, "阈值 6 下应至少有一条（实测最优为 5）"
    assert max(weights) <= 6, f"超出阈值的路径: {weights}"


# ---------- 固定端标记的三种组合 ----------

def test_fixed_flags_for_all_three_combinations():
    both = run_fixed_path(_speck32_payload(
        inputDiff=["0x2800", "0x0010"], outputDiff=["0x8000", "0x840A"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 5},
    ))
    assert both["input_fixed"] is True and both["output_fixed"] is True

    input_only = run_fixed_path(_speck32_payload(
        inputDiff=["0x2800", "0x0010"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 5},
    ))
    assert input_only["input_fixed"] is True and input_only["output_fixed"] is False

    output_only = run_fixed_path(_speck32_payload(
        outputDiff=["0x8000", "0x840A"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 5},
    ))
    assert output_only["input_fixed"] is False and output_only["output_fixed"] is True


# ---------- 行为变更：只固定输入现在按"输出差分"去重 ----------

def test_input_only_now_dedupes_by_output_diff():
    """只固定输入 (2800,0010) → 第一趟按**输出差分**去重（自由端）。

    变更前：阻断被固定的输入 → 立刻 UNSAT → 每档权重只出 1 条。
    变更后：每个输出差分出一条代表（这才是"探索输出差分分布"）。
    """
    res = run_fixed_path(_speck32_payload(
        inputDiff=["0x2800", "0x0010"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 20},
    ))
    assert res["input_fixed"] is True and res["output_fixed"] is False
    outputs = [(m["output1_r4"], m["output2_r4"]) for m in res["solutions"]]
    assert len(set(outputs)) == len(outputs), f"输出差分应互不相同: {outputs}"
    # 输入仍被锁住
    for m in res["solutions"]:
        assert m["input1_r1"] == "0x2800"
        assert m["input2_r1"] == "0x0010"


# ---------- 线性：只固定输出掩码 ----------

def test_linear_output_only_enumerates_reachable_masks():
    """线性只固定输出掩码 (5820,4020) → 枚举能到达它的输入掩码。

    实测：15 条 / 1.60s，权重全 = 5，输入掩码互不相同。
    """
    res = run_fixed_path(_speck32_payload(
        domain="linear",
        outputDiff=["0x5820", "0x4020"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 15},
    ))
    assert res["output_fixed"] is True and res["input_fixed"] is False
    assert res["solve_status"] == "sat"
    assert res["trail_count"] >= 5
    for m in res["solutions"]:
        assert m["output1_r4"] == "0x5820"
        assert m["output2_r4"] == "0x4020"
    inputs = [(m["input1_r1"], m["input2_r1"]) for m in res["solutions"]]
    assert len(set(inputs)) == len(inputs)
    # 线性侧照旧给出带符号相关与上界两个口径
    assert res["total_correlation"] is not None
    assert res["abs_total_correlation"] is not None


def test_linear_neither_side_raises_with_mask_wording():
    with pytest.raises(ValueError, match="掩码"):
        run_fixed_path(_speck32_payload(domain="linear"))
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/test_fixed_path_sides.py -q`
Expected: FAIL — `test_neither_side_raises` 报的是旧文案（`需要提供 inputDiff`），`test_output_only_*` 报 `KeyError: 'input_fixed'` 或 `ValueError`

- [ ] **Step 3: 实现差分 handler**

改 `backend/app/services/fixed_path/differential_stp.py`：

(a) import 增加：

```python
from services.analyzers.fixed_sides import dedupe_side, resolve_fixed_sides
```

(b) `handle()` 开头改为：

```python
        start = time.time()
        input_mode = self.payload.get('inputMode', 'state')
        input_diff = self.payload.get('inputDiff')
        # 固定哪端由前端决定：只固定输入 / 只固定输出 / 两端都固定
        output_diff = self.payload.get('outputDiff')
        sides = resolve_fixed_sides(input_diff, output_diff, kind='差分')
```

（删掉原来的 `if not input_diff: raise ValueError(...)` 三行。）

(c) 路由分支改为：

```python
        try:
            if strategy == 'optimal':
                # 求最小权重：不做枚举，扫描 0..上界，第一个 SAT 即最优
                max_w = solver._compute_max_weight(cvc_code) or 128
                trails = solver._run_optimal_search(cvc_code, max_w, 1)
                weights_sorted = True
            elif len(sides) == 2:
                # 两端都固定：阻塞枚举 + 精确总概率（顺序任意）
                trails = solver.run_fixed_path(cvc_code, limit=limit)
                weights_sorted = False
            else:
                # 只固定一端：按权重升序枚举 ≤ 阈值的轨迹，去重键 = 自由端
                trails = solver._run_all_sat(cvc_code, limit, weight_threshold,
                                            dedupe=dedupe_side(sides))
                weights_sorted = True
                truncated = bool(getattr(solver, 'last_all_sat_truncated', False))
```

(d) `_build_result` 调用增加 `sides=sides`：

```python
        return self._build_result(trails, round(time.time() - start, 2), timeout,
                                  io_map=io_map, round_num=round_num,
                                  sides=sides, strategy=strategy,
                                  weights_sorted=weights_sorted,
                                  weight_threshold=weight_threshold, truncated=truncated)
```

(e) `_build_result` 签名与返回体：

```python
    def _build_result(self, trails: List[Dict[str, str]], execution_time: float,
                      timeout: bool, io_map: Dict[str, List[str]],
                      round_num: int, sides: Tuple[Side, ...],
                      strategy: str = 'enumerate', weights_sorted: bool = False,
                      weight_threshold: int = 0, truncated: bool = False) -> Dict[str, Any]:
```

返回 dict 里把 `"output_fixed": output_fixed,` 换成：

```python
            # 两端是否都被固定；只有一端固定时统计值仅是"已枚举轨迹之和"
            "input_fixed": Side.INPUT in sides,
            "output_fixed": Side.OUTPUT in sides,
```

并在该文件 import 里补 `from typing import ... Tuple` 与 `from services.analyzers.fixed_sides import Side`。

- [ ] **Step 4: 更新既有测试里过时的断言与注释**

改 `backend/tests/test_fixed_path_input_only.py`：

(a) `test_missing_input_diff_still_raises` 整体替换为：

```python
def test_neither_side_raises():
    """两端都留空才报错（原先只校验输入；现在只固定输出也合法）。"""
    with pytest.raises(ValueError, match="至少需要固定一端"):
        run_fixed_path({
            "domain": "differential",
            "solverConfig": {"engine": "stp"},
            "inputMode": "state",
        })
```

(b) `test_input_only_enumerates_trails_from_that_input` 的 docstring 中这段过时描述：

```
    注意：枚举**不按权重排序**（STP 返回任意满足解），返回的可能是很差的轨迹
    （实测权重 ~44 起）。要"这个输入下最好能走多少"请用 optimal 策略
    （见 test_optimal_strategy_returns_min_weight_for_that_input）。
```

替换为（这句与同文件 `weights_sorted is True` 的断言本就矛盾，是 865d2f5 之前遗留）：

```
    枚举按权重升序（见 test_input_only_enumerate_respects_weight_threshold），
    去重键是自由端（输出差分），故返回的是一批"输出差分互不相同"的代表。
    要"这个输入下最好能走多少"用 optimal 策略
    （见 test_optimal_strategy_returns_min_weight_for_that_input）。
```

- [ ] **Step 5: 跑测试**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/test_fixed_path_sides.py tests/test_fixed_path_input_only.py -q`
Expected: **差分用例全绿 + `test_fixed_path_input_only.py` 全绿，另有 2 条线性用例失败**——本任务新建的 `test_fixed_path_sides.py` 同时含线性用例（`test_linear_output_only_enumerates_reachable_masks`、`test_linear_neither_side_raises_with_mask_wording`），而线性 handler 要到 **Task 6** 才迁移，**这 2 条在 Task 6 完成后转绿**（Task 6 Step 2 把本文件列为验收命令即为此意）。因此 Task 5 与 Task 6 应合并为一个提交点。

- [ ] **Step 6: 提交**

```bash
cd /home/asuka/CryptoPlatform
git add backend/app/services/fixed_path/differential_stp.py backend/tests/test_fixed_path_sides.py backend/tests/test_fixed_path_input_only.py
git commit -m "feat(fixed): 差分固定路径支持只固定输出（固定端可选，去重键=自由端）
Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 6: 线性 handler 支持只固定输出掩码

**Files:**
- Modify: `backend/app/services/fixed_path/linear_stp.py`
- Test: `backend/tests/test_fixed_path_sides.py`（Task 5 已含线性用例，本任务让其转绿）

- [ ] **Step 1: 实现线性 handler**

改 `backend/app/services/fixed_path/linear_stp.py`：

(a) import 补齐：

```python
from services.analyzers.fixed_sides import (
    Side, dedupe_side, normalize_branch_values, resolve_fixed_sides,
)
```

(b) `handle()` 开头，把

```python
        input_mask = self.payload.get('inputDiff')
        # 输出掩码可选：留空 → 不注入输出约束，输出自由（与差分侧一致）
        output_mask = self.payload.get('outputDiff')
        if not input_mask:
            raise ValueError(
                "固定路径线性分析需要提供 inputDiff（outputDiff 可选：留空则输出自由）")
```

改为：

```python
        # 固定哪端由前端决定：只固定输入掩码 / 只固定输出掩码 / 两端都固定
        input_mask = self.payload.get('inputDiff')
        output_mask = self.payload.get('outputDiff')
        sides = resolve_fixed_sides(input_mask, output_mask, kind='掩码')
```

(c) 路由分支与差分侧一致（注意线性 handler 里的变量名是 `output_mask`）：

```python
            elif len(sides) == 2:
                # 输入输出都固定：阻塞枚举 + 精确总相关（原行为；顺序任意）
                trails = solver.run_fixed_path(cvc_code, limit=limit)
                weights_sorted = False
            else:
                # 只固定一端：按权重升序枚举 weight <= 阈值的轨迹，去重键 = 自由端
                trails = solver._run_all_sat(cvc_code, limit, weight_threshold,
                                            dedupe=dedupe_side(sides))
                weights_sorted = True
                truncated = bool(getattr(solver, 'last_all_sat_truncated', False))
```

(d) `_build_result` 调用与签名加 `sides`，返回体加 `input_fixed`（同 Task 5 的 (d)(e)）；另外把 `output_fixed=bool(output_mask)` 的来源统一成 `Side.OUTPUT in sides`。

(e) 输入掩码展示已是 Task 3 改好的 `if input_mask` 形式（只固定输出时 `input_masks` 为 `[]`）。

- [ ] **Step 2: 跑测试**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/test_fixed_path_sides.py -q`
Expected: PASS — 含两条线性用例

- [ ] **Step 3: 跑全部固定路径/线性回归**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/ -q -k "fixed or linear or all_sat"`
Expected: PASS — 全绿

- [ ] **Step 4: 提交**

```bash
cd /home/asuka/CryptoPlatform
git add backend/app/services/fixed_path/linear_stp.py
git commit -m "feat(fixed): 线性固定路径支持只固定输出掩码
Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 7: 前端 store 与 payload（payload 只带被固定的一端）

**Files:**
- Modify: `frontend/src/stores/useAnalysisStore.ts:12-27`
- Modify: `frontend/src/api/analyze/diff.ts:9-44`
- Modify: `frontend/src/api/analyze/diff.test.ts`

- [ ] **Step 1: 先写失败测试**

在 `frontend/src/api/analyze/diff.test.ts` 的 `describe('buildFixedPathExtras')` 内追加：

```ts
  it('省略 inputDiff 时整个省略该键（只固定输出）', () => {
    const extras = buildFixedPathExtras({
      inputMode: 'state',
      outputDiff: '0x80000000',
    })
    expect('inputDiff' in extras).toBe(false)
    expect(extras.outputDiff).toBe('0x80000000')
  })

  it('两端都给时两个键都在', () => {
    const extras = buildFixedPathExtras({
      inputMode: 'state',
      inputDiff: '0x00000001',
      outputDiff: '0x80000000',
    })
    expect(extras.inputDiff).toBe('0x00000001')
    expect(extras.outputDiff).toBe('0x80000000')
  })
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vitest run src/api/analyze/diff.test.ts`
Expected: FAIL — 第一条用例失败（`inputDiff` 仍被无条件写入，`'inputDiff' in extras` 为 `true`）；同时 TypeScript 报 `inputDiff` 缺失（类型仍必填）

- [ ] **Step 3: 改 store**

`frontend/src/stores/useAnalysisStore.ts`，把：

```ts
            inputDiff: '0x0001',
            outputDiff: '0x1000',
            // 是否固定输出差分：关闭时后端不注入输出约束（输出自由）
            fixOutput: true,
```

改为：

```ts
            inputDiff: '0x0001',
            outputDiff: '0x1000',
            // 固定哪端：'input' 只固定输入 | 'output' 只固定输出 | 'both' 两端都固定
            fixedSide: 'both' as 'input' | 'output' | 'both',
```

同时把该 store 里 `fixOutput` 的注释一并删掉（若有类型声明文件引用它，按 `npm run type-check` 报错逐个改）。

- [ ] **Step 4: 改 payload builder**

`frontend/src/api/analyze/diff.ts`：

```ts
export interface FixedPathParams {
  domain?: 'differential' | 'linear'
  inputMode: 'state' | 'branch'
  /** 输入差分/掩码：只固定输出时省略，后端据此不注入输入约束 */
  inputDiff?: string | string[]
  /** 输出差分/掩码：只固定输入时省略，后端据此不注入输出约束 */
  outputDiff?: string | string[]
  searchDepth?: number
  maxActiveSBoxes?: number
  threshold?: string
  /** 搜索策略：'enumerate' 枚举轨迹 | 'optimal' 只求最小权重 */
  fixedStrategy?: 'enumerate' | 'optimal'
  /** 权重阈值：只列 weight ≤ 该值的路径。0 = 不限（只给最好的 N 条） */
  weightThreshold?: number
}

/** 该端是否真的被固定：undefined/null/空数组/空串都视为「未固定」。 */
function hasSideValue(value: string | string[] | undefined | null): boolean {
  if (value === undefined || value === null) return false
  if (Array.isArray(value)) return value.length > 0
  return String(value).trim() !== ''
}

/** 将固定路径参数转换为发送给后端的固定路径字段（纯函数，便于测试）。 */
export function buildFixedPathExtras(fp: FixedPathParams): Record<string, any> {
  const extras: Record<string, any> = {
    domain: fp.domain || 'differential',
    inputMode: fp.inputMode,
    searchDepth: fp.searchDepth,
    maxActiveSBoxes: fp.maxActiveSBoxes,
    threshold: fp.threshold,
  }
  // 只把被固定的一端放进 payload：后端按"哪端有值"决定固定哪端
  if (hasSideValue(fp.inputDiff)) extras.inputDiff = fp.inputDiff
  if (hasSideValue(fp.outputDiff)) extras.outputDiff = fp.outputDiff
  return extras
}
```

（删掉旧的 `hasOutputDiff`，其逻辑已被 `hasSideValue` 覆盖。若 `fixedStrategy` / `weightThreshold` 由别处注入则保持不变——先按现有代码原样保留。）

- [ ] **Step 5: 跑测试 + 类型检查**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vitest run src/api/analyze/diff.test.ts`
Expected: PASS — 全部用例通过（含原有 6 条）

Run: `cd /home/asuka/CryptoPlatform/frontend && npm run type-check 2>&1 | grep -E "analysisStore|analyze/diff|FixedModePanel" || echo "本次改动无类型错误"`
Expected: 输出"本次改动无类型错误"（其它文件的既有报错与本次无关）

- [ ] **Step 6: 提交**

```bash
cd /home/asuka/CryptoPlatform
git add frontend/src/stores/useAnalysisStore.ts frontend/src/api/analyze/diff.ts frontend/src/api/analyze/diff.test.ts
git commit -m "feat(fixed): 前端 fixedSide 取代 fixOutput，payload 只带被固定的一端
Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 8: 前端面板单选「固定哪端」

**Files:**
- Modify: `frontend/src/views/analysis-modes/FixedModePanel.vue`
- Modify: `frontend/src/views/analysis-modes/FixedModePanel.test.ts`

- [ ] **Step 1: 改面板（模板）**

(a) 在「路径约束」卡片里、`输入模式` 选择之后插入单选：

```vue
          <div class="fixed-side-selection">
            <label class="group-label">固定哪端</label>
            <el-radio-group v-model="store.fixedParams.fixedSide" class="mode-radio-group">
              <el-radio-button value="input">只固定输入</el-radio-button>
              <el-radio-button value="output">只固定输出</el-radio-button>
              <el-radio-button value="both">两端都固定</el-radio-button>
            </el-radio-group>
            <span class="toggle-hint">{{ fixedSideHint }}</span>
          </div>
```

(b) **删除** branch 模式下那段「输出固定开关」整块：

```vue
            <div class="output-fixed-toggle">
              <label class="group-label">{{ outputFixedLabel }}</label>
              <el-switch v-model="store.fixedParams.fixOutput" />
              <span class="toggle-hint">
                {{ store.fixedParams.fixOutput
                  ? '固定输出：只枚举该输入→输出之间的轨迹'
                  : '输出自由：不注入输出约束，统计值仅为已枚举轨迹之和' }}
              </span>
            </div>
```

（state 模式下那段文字相同的开关整块同样删除——`FixedModePanel.vue` 里共两处，用 `replace_all` 或逐个删。）

(c) 给输入侧的控件加 `:disabled="!fixInput"`：branch 模式的输入 `el-select` / `el-input`（约 30-45 行）、state 模式的输入 `el-select` / `el-input`（约 100-120 行）；输出侧的 `:disabled="!store.fixedParams.fixOutput"` 全部改为 `:disabled="!fixOutput"`。

- [ ] **Step 2: 改面板（脚本）**

(a) 把 `const outputFixedLabel = computed(() => \`固定${outputLabel.value}\`)` 替换为：

```ts
/** 该端是否本次被固定（另一侧整块灰显） */
const fixInput = computed(() => store.fixedParams.fixedSide !== 'output')
const fixOutput = computed(() => store.fixedParams.fixedSide !== 'input')

const fixedSideHint = computed(() => {
  switch (store.fixedParams.fixedSide) {
    case 'input':
      return '输出自由：枚举从该输入出发的轨迹，统计值仅为已枚举轨迹之和'
    case 'output':
      return '输入自由：枚举能到达该输出的轨迹，每个输入（差分/掩码）出一条代表'
    default:
      return '两端固定：只枚举该输入→输出之间的轨迹，统计值为真实值'
  }
})
```

(b) `currentInputDisplay()` 开头加：

```ts
  if (!fixInput.value) return '输入自由（未固定）'
```

并把 `currentOutputDisplay()` 里的 `store.fixedParams.fixOutput` 改为 `fixOutput.value`。

(c) `buildFixedPath()` 改为只带被固定的一端：

```ts
function buildFixedPath(): FixedPathParams {
  const includeInput = fixInput.value
  const includeOutput = fixOutput.value
  if (inputMode.value === 'branch') {
    const toHex = (b: { value: string; format: 'hex' | 'bin' | 'dec' }) => {
      if (!b.value.trim()) return '0x0'
      return b.format === 'hex'
        ? (b.value.startsWith('0x') ? b.value : `0x${b.value}`)
        : `0x${convertToHex(b.value.trim(), b.format)}`
    }
    const params: FixedPathParams = {
      domain: store.fixedParams.analysisType === 'linear' ? 'linear' : 'differential',
      inputMode: 'branch',
      searchDepth: store.fixedParams.searchDepth,
      maxActiveSBoxes: store.fixedParams.maxActiveSBoxes,
      threshold: store.fixedParams.threshold,
      fixedStrategy: store.fixedParams.fixedStrategy,
      weightThreshold: store.fixedParams.weightThreshold,
    }
    // 只把被固定的一端放进 payload：后端按"哪端有值"决定固定哪端
    if (includeInput) params.inputDiff = inputBranches.value.map(toHex)
    if (includeOutput) params.outputDiff = outputBranches.value.map(toHex)
    return params
  }
  const params: FixedPathParams = {
    domain: store.fixedParams.analysisType === 'linear' ? 'linear' : 'differential',
    inputMode: 'state',
    searchDepth: store.fixedParams.searchDepth,
    maxActiveSBoxes: store.fixedParams.maxActiveSBoxes,
    threshold: store.fixedParams.threshold,
    fixedStrategy: store.fixedParams.fixedStrategy,
    weightThreshold: store.fixedParams.weightThreshold,
  }
  if (includeInput) params.inputDiff = inputState.value || '0x0001'
  if (includeOutput) params.outputDiff = outputState.value || '0x1000'
  return params
}
```

(d) 汇总区 `currentInputDisplay()` 的 label 行已有；把摘要里输入行也走同一个函数即可（无需改）。

- [ ] **Step 3: 更新面板测试**

`frontend/src/views/analysis-modes/FixedModePanel.test.ts`：把 7 处 `store.fixedParams.fixOutput = true|false` 改成 `store.fixedParams.fixedSide = ...`，并把用例名与断言改为：

```ts
  it('默认两端都固定（fixedSide 默认 both，State 模式）', async () => {
    const wrapper = mountPanel()
    await flushPromises()
    const store = useAnalysisStore()
    expect(store.fixedParams.fixedSide).toBe('both')
    ;(wrapper.vm as any).outputState = '0x80000000'
    const payload = (wrapper.vm as any).buildFixedPath()
    expect(payload.inputDiff).toBe('0x0001')
    expect(payload.outputDiff).toBe('0x80000000')
  })

  it('只固定输入时整体省略 outputDiff 键（State 模式）', async () => {
    const wrapper = mountPanel()
    await flushPromises()
    const store = useAnalysisStore()
    store.fixedParams.fixedSide = 'input'
    const payload = (wrapper.vm as any).buildFixedPath()
    expect('outputDiff' in payload).toBe(false)
    expect(payload.inputDiff).toBe('0x0001')
  })

  it('只固定输出时整体省略 inputDiff 键（State 模式）', async () => {
    const wrapper = mountPanel()
    await flushPromises()
    const store = useAnalysisStore()
    store.fixedParams.fixedSide = 'output'
    ;(wrapper.vm as any).outputState = '0x80000000'
    const payload = (wrapper.vm as any).buildFixedPath()
    expect('inputDiff' in payload).toBe(false)
    expect(payload.outputDiff).toBe('0x80000000')
  })

  it('只固定输出时分支模式只带 outputDiff 数组', async () => {
    const projectStore = useProjectStore()
    projectStore.updateConfig({ branchNum: 2 })
    const wrapper = mountPanel()
    await flushPromises()
    const store = useAnalysisStore()
    store.fixedParams.fixedSide = 'output'
    ;(wrapper.vm as any).inputMode = 'branch'
    await wrapper.vm.$nextTick()
    const payload = (wrapper.vm as any).buildFixedPath()
    expect('inputDiff' in payload).toBe(false)
    expect(Array.isArray(payload.outputDiff)).toBe(true)
    expect(payload.outputDiff).toHaveLength(2)
  })

  it('只固定输入时分支模式只带 inputDiff 数组', async () => {
    const projectStore = useProjectStore()
    projectStore.updateConfig({ branchNum: 2 })
    const wrapper = mountPanel()
    await flushPromises()
    const store = useAnalysisStore()
    store.fixedParams.fixedSide = 'input'
    ;(wrapper.vm as any).inputMode = 'branch'
    await wrapper.vm.$nextTick()
    const payload = (wrapper.vm as any).buildFixedPath()
    expect('outputDiff' in payload).toBe(false)
    expect(payload.inputDiff).toEqual(['0x0', '0x0'])
  })
```

- [ ] **Step 4: 跑测试**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vitest run src/views/analysis-modes/FixedModePanel.test.ts`
Expected: PASS — 全绿（含原有的分支数动态、策略单选、权重阈值用例）

- [ ] **Step 5: 提交**

```bash
cd /home/asuka/CryptoPlatform
git add frontend/src/views/analysis-modes/FixedModePanel.vue frontend/src/views/analysis-modes/FixedModePanel.test.ts
git commit -m "feat(fixed): 面板改为单选「固定哪端」，未被固定的一侧灰显
Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 9: 结果面板的"单端固定"提示

**Files:**
- Modify: `frontend/src/components/differential/ResultsPanel.vue:78-82,195-200`
- Modify: `frontend/src/components/linear/LinearResultPanel.vue`（同处逻辑）
- Modify: `frontend/src/stores/useResultsStore.ts`（类型加 `input_fixed`）
- Test: `frontend/src/components/linear/LinearResultPanel.test.ts`（追加用例）

- [ ] **Step 1: 类型加字段**

`frontend/src/stores/useResultsStore.ts` 的 `output_fixed?: boolean` 上一行加：

```ts
    /** 输入是否被固定。与 output_fixed 一起决定统计值是否可信（两端都固定才是真实值） */
    input_fixed?: boolean
```

- [ ] **Step 2: 先写失败测试**

在 `frontend/src/components/linear/LinearResultPanel.test.ts` 追加：

```ts
  it('只固定输出（input_fixed=false）时提示统计值只是已枚举轨迹之和', () => {
    const onlyOutput = {
      ...RESULT,
      data: { ...RESULT.data, input_fixed: false, output_fixed: true },
    } as unknown as AnalysisResult
    const w = mountPanel(onlyOutput)
    const alert = w.find('.output-free-alert')
    expect(alert.exists()).toBe(true)
    expect(alert.text()).toContain('输入')
  })

  it('两端都固定时不出现该提示（统计值是真实相关）', () => {
    const both = {
      ...RESULT,
      data: { ...RESULT.data, input_fixed: true, output_fixed: true },
    } as unknown as AnalysisResult
    expect(mountPanel(both).find('.output-free-alert').exists()).toBe(false)
  })
```

- [ ] **Step 3: 跑测试确认失败**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vitest run src/components/linear/LinearResultPanel.test.ts`
Expected: FAIL — 第一条失败（`input_fixed: false` 时仍按旧的 `output_fixed === false` 判断，提示不出现）

- [ ] **Step 4: 改两个结果面板**

`LinearResultPanel.vue` 里把：

```ts
/** 后端未固定输出掩码时的标记（旧结果没有该字段 → 视为已固定，保持原样） */
const outputNotFixed = computed(() => props.data?.data?.output_fixed === false)
```

改为：

```ts
/**
 * 是否"只有一端被固定"——此时统计值只是已枚举轨迹之和，不是真实相关。
 * 旧结果没有 input_fixed 字段 → 视为已固定，保持原样（不误报）。
 */
const sideNotFullyFixed = computed(() => {
  const d = props.data?.data
  if (!d) return false
  return d.input_fixed === false || d.output_fixed === false
})
/** 自由的是哪一端，用于提示文案 */
const freeSidesText = computed(() => {
  const d = props.data?.data
  if (!d) return ''
  const free: string[] = []
  if (d.input_fixed === false) free.push('输入')
  if (d.output_fixed === false) free.push('输出')
  return free.join('与')
})
```

模板里的 `v-if="outputNotFixed"` 改为 `v-if="sideNotFullyFixed"`，alert 的两个文案改为：

```vue
          :title="`未固定${freeSidesText}掩码`"
          :description="`${freeSidesText}未固定，下面的相关只是「已枚举轨迹的相关和」，不是真实的相关值。`"
```

`correlationLabel` 里的 `outputNotFixed.value` 改为 `sideNotFullyFixed.value`。

`differential/ResultsPanel.vue` 做同样三处改动（`outputNotFixed` → `sideNotFullyFixed`，文案里"差分"替换"掩码"，alert 的 class 仍是 `output-free-alert` 以免动样式与既有测试选择器）。

- [ ] **Step 5: 跑测试**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vitest run src/components/linear/ src/components/differential/`
Expected: PASS — 含新增 2 条与既有全部用例

- [ ] **Step 6: 提交**

```bash
cd /home/asuka/CryptoPlatform
git add frontend/src/components/linear/LinearResultPanel.vue frontend/src/components/differential/ResultsPanel.vue frontend/src/stores/useResultsStore.ts frontend/src/components/linear/LinearResultPanel.test.ts
git commit -m "feat(fixed): 结果面板在「单端固定」时提示统计值仅为已枚举轨迹之和
Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 10: 收尾与全量验证

**Files:**
- Modify: `backend/app/services/solvers/stp_solver.py`（`run_fixed_path` 的 docstring 提到"输入/输出差分已被固定约束锁定"）
- Modify: `frontend/src/stores/useAnalysisStore.ts`（`weightThreshold` 的注释"仅「输出自由 + 枚举」时生效"）

- [ ] **Step 1: 改过时注释**

(a) `stp_solver.py::run_fixed_path` docstring 第一段改为：

```
        固定路径差分：枚举连接固定 ΔX→ΔY 的所有中间轨迹（两端都被固定时才用这条路径；
        只固定一端时用 `_run_all_sat` 按自由端去重枚举）。
```

(b) `useAnalysisStore.ts` 里 `weightThreshold` 的注释改为：

```ts
            // 权重阈值：只列 weight ≤ 该值的路径。0 = 不限（只给最好的 N 条）
            // 仅「只固定一端 + 枚举」时生效
```

- [ ] **Step 2: 后端全量**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/ -q`
Expected: PASS — 无新增失败。（注：`tests/unit/dlct/` 在 `backend/` 下收集会因 `backend.app...` 导入路径报 11 个 collection error，这是**既有问题**；从仓库根跑 `python -m pytest backend/tests` 则换成另一批同样的既有问题。请与改动前的基线对比，只要求"无**新增**失败"。）

- [ ] **Step 3: 前端全量 + 类型检查**

Run: `cd /home/asuka/CryptoPlatform/frontend && npx vitest run`
Expected: PASS — 26+ 个文件全绿（`useRoundFunctionGraph.test.ts` 那个 X6 的 unhandled error 是既有问题，与本次无关）

Run: `cd /home/asuka/CryptoPlatform/frontend && npm run type-check 2>&1 | grep -E "analysisStore|analyze/diff|FixedModePanel|ResultsPanel|LinearResultPanel" || echo "本次涉及的文件无类型错误"`
Expected: 输出"本次涉及的文件无类型错误"

- [ ] **Step 4: 手工验收（真实跑一遍三种固定端）**

Run:
```bash
cd /home/asuka/CryptoPlatform/backend && python - <<'PY'
import sys, json
sys.path.insert(0, "app"); sys.path.insert(0, ".")
from pathlib import Path
from app.services.fixed_path import run_fixed_path
lib = Path("app/data/roundfunc_library.json")
e = next(x for x in json.loads(lib.read_text())["entries"] if x["name"] == "Speck-32")
g = json.loads(json.dumps(e["graph"]))
for n in g["nodes"]:
    n.setdefault("ports", {"inputs": [], "outputs": []})
base = {"basicParams": {"algorithmName": "Speck-32", "roundNum": 4, "blockSize": 32,
                        "branchNum": 2, "roundFunction": "x"},
        "roundFunction": g, "mode": "fixed", "isLastRoundDifferent": False,
        "inputMode": "branch", "solverConfig": {"engine": "stp", "timeout": 300, "pathLimit": 20}}
inp, out = ["0x2800", "0x0010"], ["0x8000", "0x840A"]
for name, extra in (("两端", {"inputDiff": inp, "outputDiff": out}),
                    ("只固定输入", {"inputDiff": inp}),
                    ("只固定输出", {"outputDiff": out})):
    r = run_fixed_path({**base, **extra})
    print(f"{name:>10}: trails={r['trail_count']:>3} input_fixed={r['input_fixed']} "
          f"output_fixed={r['output_fixed']} weights_sorted={r['weights_sorted']}")
PY
```
Expected: 三行都 `solve_status=sat`；"只固定输入"与"只固定输出"各给出互异的自由端取值；`input_fixed`/`output_fixed` 与所选一致

- [ ] **Step 5: 提交**

```bash
cd /home/asuka/CryptoPlatform
git add backend/app/services/solvers/stp_solver.py frontend/src/stores/useAnalysisStore.ts
git commit -m "docs(fixed): 更正固定端相关注释（去重键/阈值生效范围）
Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## 自检记录（写计划时逐条核过）

**Spec 覆盖**

| Spec 小节 | 对应任务 |
|---|---|
| 3.1 `fixed_sides.py`（Side/resolve/dedupe/side_var/normalize） | Task 1 |
| 3.1 `FixedSidesMixin`（唯一注入实现） | Task 2、3 |
| 3.2 两个分析器接入 + 删重复 | Task 2（差分）、Task 3（线性） |
| 3.3 求解器 `dedupe` + `_extract_final_output_vars` | Task 4 |
| 3.4 两个 handler 路由 + `input_fixed` | Task 5、6 |
| 3.5 只固定输入的去重键变更 + 注释清理 | Task 4（实现）、Task 5（测试与注释） |
| 4.1 store `fixedSide` | Task 7 |
| 4.2 面板单选 + payload | Task 7（payload）、Task 8（控件） |
| 4.3 结果面板提示 | Task 9 |
| 6 测试策略（含"同形性"钉子） | Task 1、2、4、5、8、9 |
| 附录实测数据 | Task 5、6 的断言（20 条/15 条、权重 5 起、输入互异） |

**类型/命名一致性**（跨任务核对）

- `resolve_fixed_sides(input_value, output_value, *, kind='差分')` → Task 1 定义，Task 2/5/6 使用
- `dedupe_side(fixed) -> 'input'|'output'` → Task 1 定义，Task 4/5/6 使用（`_run_all_sat(dedupe=...)` 取字符串）
- `side_var` / `normalize_branch_values(value, width_hex, block_size)` → Task 1 定义，Task 2/3 使用
- mixin 内部键名 `_fixed_path = {'input_mode','input_value','output_value','sides'}` → Task 2 定义，Task 6 起 handler 不直接读（只用 `sides` 局部变量），无外部耦合
- `_run_all_sat(cvc, limit, max_w=0, dedupe='input')` → Task 4 定义，Task 5/6 调用，`search_registry` 不传（保持默认）
- `_extract_final_output_vars(cvc)` / `_build_dedupe_blocking(model, vars)` → Task 4 定义并在同任务使用
- `input_fixed`（后端结果字段 → 前端类型）→ Task 5/6 产出，Task 9 消费
- `fixedSide: 'input'|'output'|'both'` → Task 7 定义，Task 8 消费

**占位符扫描**：无 TBD/TODO；每个改动步骤都给了完整代码；测试步骤都给了可运行的断言与期望结果。

**已知风险**

- Task 2 删除差分分析器的 `set_fixed_path` 后，其日志文案与调用签名不变（位置参数一致），唯一行为差异是"两端都空时提前报错"——这正是 Task 5 要的。
- Task 4 的 `dedupe='output'` 会让**只固定输入**的结果集变化（Spec 3.5 已确认）；`test_all_sat_diversity.py` 不受影响，因为它走默认 `dedupe='input'`。
- 若 `npm run type-check` 冒出本次未列出文件的报错，一律视为既有问题（当前基线有 22 个文件带类型错误）。
