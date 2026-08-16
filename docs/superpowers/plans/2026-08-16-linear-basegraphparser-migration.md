# Linear 分析迁移到 BaseGraphParser 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 `StpLinearAnalyzer` 从 `BaseAnalyzer` 迁移到 `BaseGraphParser`，一次性消除启动崩溃、STP 语法错误、输出掩码悬空、轮间不连接 4 个 bug，让 linear 与 diff 共享同一套图驱动解析抽象。

**Architecture:** 分析器重写为 `BaseGraphParser` 子类（镜像 `StpDiffAnalyzer`），算子运行时用 `StpBackendContext` + `CipherConfig`；算子层给 `stp/linear` 补注册 `plain-var`（输出闭合）、修复 rotate 读 `offset`/字长、modadd 字长；路由改正确导入路径。`BaseGraphParser.parse()` 的拓扑序 + `emit_node` + `link_rounds` 钩子天然产生输出闭合与轮间连接。

**Tech Stack:** Python 3.10/3.13, FastAPI, STP (CVC 格式), Pydantic, pytest。

---

## 设计前置说明

迁移依据 spec：`docs/superpowers/specs/2026-08-16-linear-basegraphparser-migration-design.md`。
除 spec 内容外，排查中又确认两个算子层 latent bug，必须一并修（否则迁移后 linear 结果仍错）：

- `stp_linear` 的 `rotate` 读 `props.get('shift', 0)`，而前端传 `offset` → 旋转恒为 0 位（恒等）。
- `stp_linear` 的 `rotate`/`modadd` 读 `props.get('width', 32)`，而前端传 `bitwidth` → Speck-32（字长 16）会错。

---

### Task 1: 修复路由导入路径（Bug 1）

**Files:**
- Modify: `backend/app/api/linear_router.py:8`

- [ ] **Step 1: 修改导入路径**

将第 8 行：
```python
from services.analyzer.stp_linear_analyzer import StpLinearAnalyzer
```
改为：
```python
from services.analyzers.stp_linear_analyzer import StpLinearAnalyzer
```

- [ ] **Step 2: 验证后端能启动**

Run: `cd /home/asuka/CryptoPlatform/backend/app && timeout 20 python -c "from main import app; print('APP BOOTS OK')"`
Expected: 打印 `APP BOOTS OK`（无 `ModuleNotFoundError`）

- [ ] **Step 3: 提交**

```bash
git add backend/app/api/linear_router.py
git commit -m "fix(router): correct linear analyzer import to services.analyzers (plural)"
```

---

### Task 2: 算子层修复（plain-var 注册 + rotate/modadd 字长）

**Files:**
- Modify: `backend/app/services/operators/stp/stp_linear/linear.py`
- Modify: `backend/app/services/operators/stp/stp_linear/nonlinear.py`
- Test: `backend/tests/test_linear_operators.py`

- [ ] **Step 1: 重写测试文件（直接测算子，用新语义）**

注意：原 `test_linear_operators.py` 里 3 个旧测试（`test_rotate_linear_operator` / `test_rotate_right_linear_operator` / `test_modadd_simple_approx`）编码的是旧接口（走 `StpLinearAnalyzer.parse()`、props 用 `shift`/`width`、断言 `analyzer.constraints`）——这些正是本次要修掉的 bug，迁移后不成立。因此**整个文件重写**为直接调用算子 handler + `StpBackendContext` 作 backend（与 `StpBackendContext`/`CipherConfig` 目标架构解耦）：

将 `backend/tests/test_linear_operators.py` 整体替换为：
```python
# backend/tests/test_linear_operators.py
from app.services.operators import OperatorRegistry
from app.core.backend_context import StpBackendContext
from app.schemas.cipher_config import CipherConfig


def _backend(block_size=32, branch_number=1):
    config = CipherConfig(block_size=block_size, rounds=1,
                          branch_number=branch_number,
                          sbox_bit=8, sbox_content=[], matrix=[],
                          nonlinear_type='add')
    return StpBackendContext(config=config, vm=None)


def test_rotate_linear_operator():
    """左旋转：offset 生效，生成左移 STP 表达式"""
    backend = _backend(block_size=32, branch_number=1)  # word_size=32
    handler = OperatorRegistry.get_handler("rotate", namespace="stp/linear")
    handler(backend, "dst_r1", ["src_r1"], {"offset": 3, "direction": "left"})
    assert len(backend.constraints) > 0
    assert any("<<" in c for c in backend.constraints)


def test_rotate_right_linear_operator():
    """右旋转：offset 生效，生成右移 STP 表达式"""
    backend = _backend(block_size=32, branch_number=1)  # word_size=32
    handler = OperatorRegistry.get_handler("rotate", namespace="stp/linear")
    handler(backend, "dst_r1", ["src_r1"], {"offset": 5, "direction": "right"})
    assert len(backend.constraints) > 0
    assert any(">>" in c for c in backend.constraints)


def test_modadd_simple_approx():
    """MODADD 简化近似：BVXOR 约束 + 按 bitwidth 计算权重（字长 16 → 权重 8）"""
    backend = _backend(block_size=32, branch_number=2)  # word_size=16
    handler = OperatorRegistry.get_handler("modadd", namespace="stp/linear")
    handler(backend, "dst_r1", ["x_r1", "y_r1"],
            {"use_simple_approx": True, "bitwidth": 16})
    assert any("BVXOR" in c for c in backend.constraints)
    assert len(backend.weight_vars) == 1
    assert "ASSERT(weight_dst_r1 = 0hex00000008);" in backend.constraints


def test_linear_plain_var_registered():
    """输出闭合算子必须注册在 stp/linear 命名空间下"""
    handler = OperatorRegistry.get_handler("plain-var", namespace="stp/linear")
    assert handler is not None


def test_linear_plain_var_closes_output():
    """plain-var 算子在有源时生成等值约束"""
    backend = _backend()
    handler = OperatorRegistry.get_handler("plain-var", namespace="stp/linear")
    handler(backend, "output1_r1", ["v_rotate_node_X_r1"], {})
    assert "ASSERT(output1_r1 = v_rotate_node_X_r1);" in backend.constraints
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/test_linear_operators.py -v`
Expected: 5 个测试 FAIL——
- `test_rotate_linear_operator` / `test_rotate_right_linear_operator`：旧 rotate 读 `shift`（默认 0）→ 恒等约束，断言 `<<`/`>>` 失败
- `test_modadd_simple_approx`：旧 modadd 不读 `bitwidth` → 权重 `0hex00000010` 而非 `0hex00000008`
- `test_linear_plain_var_registered` / `test_linear_plain_var_closes_output`：`get_handler` 返回 None

- [ ] **Step 3: 修改 `stp_linear/linear.py`**

在文件末尾（`handle_stp_linear_permute` 之后）追加 `plain-var` 算子（镜像 `stp/dif` 版本）：
```python
@OperatorRegistry.register("plain-var", namespace="stp/linear", min_srcs=0)
def handle_stp_linear_plain_var(backend, dst, srcs, props):
    """输入/输出变量节点。输出节点 src 非空 → 闭合等值约束。"""
    if srcs:
        backend.constraints.append(f"ASSERT({dst} = {srcs[0]});")
```

同时**修复 `rotate`**（把整个 `handle_stp_linear_rotate` 函数体替换为镜像 diff 的实现）：
```python
@OperatorRegistry.register("rotate", namespace="stp/linear", min_srcs=1)
def handle_stp_linear_rotate(backend, dst: str, srcs: list, props: dict):
    """
    线性分析中的循环移位：Γx' = ROTATE(Γx, n)，与差分一致。
    前端 props 用 offset 表示移位量，宽度取 backend.config.word_size。
    """
    if not srcs:
        return

    src_var = srcs[0]
    offset = int(props.get('offset', 0))
    direction = props.get('direction', 'left')  # 'left' or 'right'
    w = backend.config.word_size

    offset = offset % w

    if offset == 0:
        constraint = f"ASSERT({dst} = {src_var});"
    elif direction == 'left':
        constraint = f"ASSERT({dst} = (({src_var} << {offset})[{w-1}:0] | ({src_var} >> {w - offset})[{w-1}:0]));"
    else:
        constraint = f"ASSERT({dst} = (({src_var} >> {offset})[{w-1}:0] | ({src_var} << {w - offset})[{w-1}:0]));"

    backend.constraints.append(constraint)
```

注意：`handle_stp_linear_rotate` 顶部旧代码 `from utils.stp_expr import shift` 若因此不再使用可忽略（其余函数仍在用 `bvxor`）。如果 `rotate` 是新替换实现，删除原函数体即可。

- [ ] **Step 4: 修改 `stp_linear/nonlinear.py` 的 modadd 宽度**

在 `handle_stp_linear_modadd` 内，将：
```python
width = props.get('width', 32)
```
改为（先读前端 `bitwidth`，回退 `width`，最后用 config 字长）：
```python
width = int(props.get('width', props.get('bitwidth', backend.config.word_size)))
```

- [ ] **Step 5: 运行测试确认通过**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/test_linear_operators.py -v`
Expected: 5 个测试全部 PASS（rotate 左/右、modadd bitwidth、plain-var 注册/闭合）

- [ ] **Step 6: 提交**

```bash
git add backend/app/services/operators/stp/stp_linear/linear.py backend/app/services/operators/stp/stp_linear/nonlinear.py backend/tests/test_linear_operators.py
git commit -m "fix(operators): register stp/linear plain-var; fix rotate offset/width and modadd width"
```

---

### Task 3: 重写 StpLinearAnalyzer 到 BaseGraphParser

**Files:**
- Rewrite: `backend/app/services/analyzers/stp_linear_analyzer.py`
- Rewrite: `backend/tests/test_stp_linear_analyzer.py`

- [ ] **Step 1: 重写测试文件（TDD，先写失败测试）**

将 `backend/tests/test_stp_linear_analyzer.py` 整体替换为：
```python
# backend/tests/test_stp_linear_analyzer.py
import json
from pathlib import Path

from app.services.analyzers.stp_linear_analyzer import StpLinearAnalyzer
from app.services.analyzers.GraphParser import BaseGraphParser


def _load_lea_payload(round_num=2):
    """从 roundfunc 库加载 LEA-128 真实图，构造分析 payload。"""
    lib_path = Path(__file__).resolve().parents[1] / "app" / "data" / "roundfunc_library.json"
    data = json.loads(lib_path.read_text(encoding="utf-8"))
    entry = next(e for e in data["entries"] if e["name"] == "LEA-128")
    return {
        "basicParams": {
            "algorithmName": "LEA-128",
            "roundNum": round_num,
            "blockSize": entry["branch_num"] * entry["bitwidth"],
            "branchNum": entry["branch_num"],
        },
        "roundFunction": entry["graph"],
    }


def test_analyzer_is_graphparser_subclass():
    analyzer = StpLinearAnalyzer(_load_lea_payload())
    assert isinstance(analyzer, BaseGraphParser)


def test_cvc_closes_output_masks():
    """输出掩码必须连到轮函数内部（修复输出悬空）"""
    analyzer = StpLinearAnalyzer(_load_lea_payload())
    result = analyzer.parse()
    cvc = result["cvc"]
    assert "ASSERT(output1_r1 = v_" in cvc


def test_cvc_links_rounds():
    """第 r+1 轮输入必须等于第 r 轮输出（修复轮间断开）"""
    analyzer = StpLinearAnalyzer(_load_lea_payload(round_num=2))
    result = analyzer.parse()
    cvc = result["cvc"]
    assert "ASSERT(input1_r2 = output1_r1)" in cvc


def test_cvc_uses_stp_valid_not_equal():
    """初始非零约束必须用 /= （STP CVC 不接受 !=）"""
    analyzer = StpLinearAnalyzer(_load_lea_payload())
    result = analyzer.parse()
    cvc = result["cvc"]
    assert "/=" in cvc
    assert "!=" not in cvc


def test_cvc_applies_rotation():
    """rotate 必须真实移位（LEA rot_3 = 右移 3，不能是恒等）"""
    analyzer = StpLinearAnalyzer(_load_lea_payload())
    result = analyzer.parse()
    cvc = result["cvc"]
    # 恒等（offset=0）的错版会让这两个变量直接相等，正确实现应不同
    assert "ASSERT(v_rotate_node_Vp2UwSSQ_r1 = v_modadd_node_GPSDmNvo_r1)" not in cvc
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/test_stp_linear_analyzer.py -v`
Expected: 至少 `test_analyzer_is_graphparser_subclass` FAIL（当前 `StpLinearAnalyzer` 继承 `BaseAnalyzer`）

- [ ] **Step 3: 重写分析器**

将 `backend/app/services/analyzers/stp_linear_analyzer.py` 整体替换为以下完整实现：

```python
# backend/app/services/analyzers/stp_linear_analyzer.py
from .GraphParser import BaseGraphParser
from schemas.cipher_config import CipherConfig
from services.operators import OperatorRegistry
from services.vm.stp_linear_vm import StpLinearVM
from typing import List, Dict, Any, Set, Optional
from loguru import logger
from core.backend_context import StpBackendContext
from datetime import datetime
import os
import re


class StpLinearAnalyzer(BaseGraphParser):
    """STP 线性密码分析器（图驱动，镜像 StpDiffAnalyzer）。"""

    def __init__(self, payload):
        super().__init__(payload)

        # 输入/输出索引（plain-var 按 name 数字排序）
        self._input_idx: Dict[str, int] = {}
        self._output_idx: Dict[str, int] = {}
        self._build_io_index()

        # 统一节点元数据：input / output / key / intermediate
        self._node_meta: Dict[str, Dict[str, Any]] = {}
        self._build_node_meta()

        # 声明注册表（每个变量在 CVC 中只声明一次）
        self._declared_vars: Set[str] = set()
        self.stp_declarations: List[str] = []

        # 用户约束
        self.user_constraints: List[Dict] = []

        self.config = CipherConfig(
            block_size=self.block_size,
            rounds=self.round_num,
            branch_number=self.branch_num,
            sbox_bit=8,
            sbox_content=[],
            matrix=[],
            nonlinear_type='add'
        )

        self.vm = StpLinearVM(self.config)

        self.backend = StpBackendContext(config=self.config, vm=self.vm)

        logger.info(f"STP 线性分析器初始化完成: {self.algorithm_name}, rounds={self.round_num}")

    # ------------------------------------------------------------------ #
    #  用户约束
    # ------------------------------------------------------------------ #

    def set_user_constraints(self, constraints: List[Dict]) -> None:
        self.user_constraints = constraints
        logger.info(f"设置用户约束: {len(constraints)} 条")

    def apply_constraints(self) -> None:
        if not self.user_constraints:
            return
        logger.info(f"开始应用 {len(self.user_constraints)} 条用户约束")
        for constraint in self.user_constraints:
            if not constraint.get('enabled', True):
                continue
            var_name = self._resolve_constraint_var(constraint)
            if not var_name:
                logger.warning(f"无法解析约束目标: {constraint.get('targetId')}")
                continue
            width = constraint.get('width', self.default_width)
            self.ensure_declaration(var_name, width)
            for stmt in self._build_constraint_statements(var_name, constraint):
                self.backend.constraints.append(stmt)
                logger.info(f"应用约束: {stmt}")

    def _resolve_constraint_var(self, constraint: Dict) -> Optional[str]:
        target_id = constraint.get('targetId')
        round_idx = constraint.get('round', 1)
        return self.get_var(target_id, round_idx)

    def _build_constraint_statements(self, var_name: str, constraint: Dict) -> List[str]:
        bits = constraint.get('bits', [])
        width = constraint.get('width', self.default_width)
        is_full_fixed = all(b.get('value') != 'free' for b in bits) if bits else False

        if is_full_fixed:
            value_bits = []
            for i in range(width - 1, -1, -1):
                bit = next((b for b in bits if b.get('position') == i), None)
                if bit and bit.get('value') != 'free':
                    value_bits.append(str(bit['value']))
                else:
                    value_bits.append('0')
            return [f"ASSERT({var_name} = 0bin{''.join(value_bits)});"]
        else:
            statements = []
            for bit in bits:
                if bit.get('value') != 'free':
                    pos = bit.get('position')
                    val = bit.get('value')
                    statements.append(f"ASSERT({var_name}[{pos}:{pos}] = 0bin{val});")
            return statements

    # ------------------------------------------------------------------ #
    #  BaseGraphParser 钩子
    # ------------------------------------------------------------------ #

    def before_parse(self):
        self.backend.round_num = self.current_round
        self.backend.constraints.append(f"% --- Round {self.current_round} Start ---")

    def emit_node(self, node_id: str, node_type: str, inputs: List[str], props: Dict):
        """按拓扑序翻译单个节点；输出 plain-var 节点命中 stp/linear 的 plain-var 算子做闭合。"""
        r = self.current_round

        if node_type == 'sbox':
            self._handle_sbox_node(node_id, inputs, props)
            return

        local_props = self._normalize_props(props)

        dst_var = self.get_var(node_id, r)
        if dst_var:
            self.ensure_declaration(dst_var, self.default_width)

        if dst_var is None:
            logger.info(f"  -> 跳过 {node_id} (dst_var=None, key-var)")
            return

        src_vars = []
        for sid in inputs:
            snode = self.nodes.get(sid)
            v = self.get_var(sid, r)
            if v is not None:
                src_vars.append(v)
                self.ensure_declaration(v, self.default_width)

        logger.info(f"[R{r}] {node_id} type={node_type} -> dst_var={dst_var}, src_vars={src_vars}")

        handler = OperatorRegistry.get_handler(node_type, namespace="stp/linear")
        if handler:
            handler(self.backend, dst_var, src_vars, {**local_props, '_node_id': node_id})
        else:
            logger.info(f"  -> 无算子 {node_type}，仅保留声明")

    def link_rounds(self, r: int):
        """轮间连接：第 r 轮输出 = 第 r+1 轮输入（按分支）。"""
        for b in range(1, self.config.branch_number + 1):
            out_nid = None
            in_nid = None
            for nid, meta in self._node_meta.items():
                if meta.get('role') == 'output' and meta.get('idx') == b:
                    out_nid = nid
                if meta.get('role') == 'input' and meta.get('idx') == b:
                    in_nid = nid

            if not out_nid or not in_nid:
                logger.warning(f"轮间连接失败: 找不到分支 {b} 的 input/output 节点")
                continue

            cur_out = self.get_var(out_nid, round_idx=r)
            nxt_in = self.get_var(in_nid, round_idx=r + 1)
            if cur_out and nxt_in:
                self.backend.constraints.append(f"ASSERT({nxt_in} = {cur_out});")
                logger.info(f"轮间连接: {nxt_in} = {cur_out} (round {r} -> {r+1})")

    def after_parse(self, order: List[str]):
        if self.current_round < self.round_num:
            return

        self.apply_constraints()
        self._add_initial_non_zero_constraint()

        all_content = []

        # 1. 算子产生的声明（weight_* 等）
        all_content.extend(self.backend.declarations)

        # 2. 中间/输入/输出变量声明
        all_content.extend(self.stp_declarations)

        # 3. 全部约束（含轮间连接、算子约束、初始非零）
        all_content.extend(self.backend.constraints)

        # 4. 权重累加
        if self.backend.weight_vars:
            all_content.extend(self._build_weight_constraints())

        # 5. 查询
        all_content.append("QUERY(FALSE);")
        all_content.append("COUNTEREXAMPLE;")

        result = self._write_cvc_file(all_content)
        logger.info(
            f"CVC 生成成功: {result['file_path']}, 共 {len(all_content)} 行, "
            f"声明 {len(self.stp_declarations)} 个, 约束 {len(self.backend.constraints)} 条"
        )
        return result

    def _add_initial_non_zero_constraint(self):
        input_vars = []
        for nid, meta in self._node_meta.items():
            if meta.get('role') == 'input':
                v = self.get_var(nid, round_idx=1)
                if v:
                    input_vars.append(v)

        if not input_vars:
            logger.warning("未找到输入节点，跳过初始非零约束")
            return

        zero_literal = f"0bin{'0' * self.default_width}"
        conditions = " OR ".join([f"({v} /= {zero_literal})" for v in input_vars])
        self.backend.constraints.append(f"ASSERT({conditions});")
        logger.info(f"初始非零约束: NOT( 所有输入掩码 = 0 )")

    def _build_weight_constraints(self) -> List[str]:
        lines = []
        lines.append("total_weight : BITVECTOR(32);")

        if len(self.backend.weight_vars) == 1:
            weight_sum_expr = self.backend.weight_vars[0]
        elif len(self.backend.weight_vars) > 1:
            weight_sum_expr = f"BVPLUS(32, {', '.join(self.backend.weight_vars)})"
        else:
            weight_sum_expr = "0hex00000000"

        lines.append(f"ASSERT(total_weight = {weight_sum_expr});")
        return lines

    # ------------------------------------------------------------------ #
    #  图 / 变量
    # ------------------------------------------------------------------ #

    def _build_io_index(self):
        """分配 input/output 索引：优先按 name 中的数字排序，无数字按节点 id 兜底。"""

        def extract_sort_key(node_id: str) -> tuple:
            name = self._extract(self.nodes.get(node_id), 'name', node_id)
            m = re.search(r'(\d+)', name)
            if m:
                return (0, int(m.group(1)), node_id)
            return (1, 0, node_id)

        inputs = []
        outputs = []
        for nid in self.nodes:
            if self._extract(self.nodes[nid], 'type', '') != 'plain-var':
                continue
            if self.in_degree.get(nid, 0) == 0:
                inputs.append(nid)
            elif len(self.adj.get(nid, [])) == 0:
                outputs.append(nid)

        for idx, nid in enumerate(sorted(inputs, key=extract_sort_key), 1):
            self._input_idx[nid] = idx
            logger.info(f"input 索引: {nid} → input{idx}")

        for idx, nid in enumerate(sorted(outputs, key=extract_sort_key), 1):
            self._output_idx[nid] = idx
            logger.info(f"output 索引: {nid} → output{idx}")

    def _build_node_meta(self):
        for nid in self.get_topological_order():
            ntype = self._extract(self.nodes[nid], 'type', '')
            meta = {'type': ntype, 'id': nid}

            if ntype == 'key-var':
                meta['role'] = 'key'
            elif nid in self._input_idx:
                meta['role'] = 'input'
                meta['idx'] = self._input_idx[nid]
            elif nid in self._output_idx:
                meta['role'] = 'output'
                meta['idx'] = self._output_idx[nid]
            else:
                meta['role'] = 'intermediate'

            self._node_meta[nid] = meta

    def get_var(self, node_id: str, round_idx: int) -> Optional[str]:
        """统一变量名生成接口：input{idx}_r{r} / output{idx}_r{r} / v_{type}_{sanitized}_r{r}"""
        meta = self._node_meta.get(node_id)
        if not meta:
            return None

        role = meta['role']
        if role == 'key':
            return None
        elif role == 'input':
            return f"input{meta['idx']}_r{round_idx}"
        elif role == 'output':
            return f"output{meta['idx']}_r{round_idx}"
        else:
            sanitized = node_id.replace('-', '_')
            return f"v_{meta['type']}_{sanitized}_r{round_idx}"

    def ensure_declaration(self, var_name: Optional[str], width: Optional[int] = None):
        """幂等地注册变量声明，确保 CVC 先声明后使用。"""
        if var_name is None or var_name in self._declared_vars:
            return
        if width is None:
            width = self.default_width
        self.stp_declarations.append(f"{var_name} : BITVECTOR({width});")
        self._declared_vars.add(var_name)

    @staticmethod
    def _normalize_props(props: Any) -> Dict[str, Any]:
        if hasattr(props, 'model_dump'):
            return props.model_dump()
        if hasattr(props, 'dict'):
            return props.dict()
        if isinstance(props, dict):
            return props.copy()
        return {}

    # ------------------------------------------------------------------ #
    #  S-box
    # ------------------------------------------------------------------ #

    def _handle_sbox_node(self, node_id: str, inputs: List[str], props: Dict):
        r = self.current_round
        logger.info(f"处理 S-box 节点: {node_id} (round {r})")

        local_props = self._normalize_props(props)

        sbox_config = local_props.get('sboxConfig', {})
        if not sbox_config:
            sbox_config = local_props.get('sbox_config', {})
        bitwidth = sbox_config.get('bitwidth', 8)

        if not inputs:
            logger.warning(f"  S-box 节点 {node_id} 没有输入，跳过")
            return

        src_vars = []
        for sid in inputs:
            v = self.get_var(sid, r)
            if v is not None:
                src_vars.append(v)
                self.ensure_declaration(v, self.default_width)

        if not src_vars:
            logger.warning(f"  S-box 节点 {node_id} 无法获取输入变量，跳过")
            return

        dst_var = self.get_var(node_id, r)
        if dst_var:
            self.ensure_declaration(dst_var, self.default_width)

        if not dst_var:
            logger.warning(f"  S-box 节点 {node_id} 无法获取输出变量，跳过")
            return

        handler = OperatorRegistry.get_handler("sbox", namespace="stp/linear")
        if handler:
            sbox_props = {
                'sbox_bit': bitwidth,
                'sbox_config': sbox_config,
                '_node_id': node_id
            }
            handler(self.backend, dst_var, src_vars, sbox_props)
        else:
            constraint = f"ASSERT({dst_var} = {src_vars[0]});"
            self.backend.constraints.append(constraint)
            logger.info(f"  使用默认约束: {constraint}")

        logger.info(f"  S-box 节点 {node_id} 处理完成")

    # ------------------------------------------------------------------ #
    #  输出
    # ------------------------------------------------------------------ #

    def _write_cvc_file(self, content: List[str]) -> Dict[str, Any]:
        cvc_string = "\n".join(content)
        output_dir = os.path.join(os.path.dirname(__file__), "..", "..", "..", "generated_cvc")
        os.makedirs(output_dir, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{self.algorithm_name}_linear_r{self.round_num}_{timestamp}.cvc"
        file_path = os.path.join(output_dir, filename)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(cvc_string)

        return {
            "cvc": cvc_string,
            "weights": self.backend.weight_vars,
            "file_path": file_path
        }
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/test_stp_linear_analyzer.py -v`
Expected: 5 个测试全部 PASS

- [ ] **Step 5: 提交**

```bash
git add backend/app/services/analyzers/stp_linear_analyzer.py backend/tests/test_stp_linear_analyzer.py
git commit -m "refactor(analyzer): migrate StpLinearAnalyzer to BaseGraphParser (fix output closure, round linking, STP syntax)"
```

---

### Task 4: 端到端验证 + 回归

**Files:**
- 无新增（用临时脚本验证）

- [ ] **Step 1: 用 STP 实际求解生成的 CVC**

用以下脚本生成 LEA-128 r2 CVC 并交给 STP：
```bash
cd /home/asuka/CryptoPlatform/backend && python -c "
import sys, json
sys.path.insert(0, 'app')
from services.analyzers.stp_linear_analyzer import StpLinearAnalyzer
data = json.load(open('app/data/roundfunc_library.json'))
entry = next(e for e in data['entries'] if e['name'] == 'LEA-128')
g = entry['graph']
payload = {'basicParams': {'algorithmName': 'LEA-128', 'roundNum': 2,
    'blockSize': entry['branch_num']*entry['bitwidth'], 'branchNum': entry['branch_num']},
    'roundFunction': g}
res = StpLinearAnalyzer(payload).parse()
open('/tmp/linear_verify.cvc','w').write(res['cvc'])
print('CVC written:', res['file_path'])
"
```
Expected: 打印 CVC 路径，无异常

Run: `timeout 60 /usr/local/bin/stp /tmp/linear_verify.cvc 2>&1 | head -5`
Expected: 输出反例赋值（`ASSERT( v_... = 0x... )`），**无 `CVC syntax error`**；且反例中能看到输入掩码非全零（线性迹非平凡）

- [ ] **Step 2: 确认 CVC 关键片段**

Run: `grep -E "output1_r1 = v_|input1_r2 = output1_r1|/= " /tmp/linear_verify.cvc`
Expected: 至少各命中一条（输出闭合 / 轮间连接 / 合法不等于）

- [ ] **Step 3: 后端启动 + diff 回归**

Run: `cd /home/asuka/CryptoPlatform/backend/app && timeout 20 python -c "from main import app; print('APP BOOTS OK')"`
Expected: `APP BOOTS OK`

Run: `cd /home/asuka/CryptoPlatform/backend && python -m pytest tests/test_stp_diff_analyzer.py -v 2>/dev/null || echo "（无 diff 测试文件，跳过；若存在则须全 PASS）"`
Expected: PASS 或提示无 diff 测试文件

- [ ] **Step 4: 提交验证脚本（可选）**

```bash
git add -A backend/app/services/analyzers/ backend/app/services/operators/stp/ backend/app/api/linear_router.py backend/tests/
git commit -m "test: verify linear migration end-to-end with STP solver"
```
（若无实际改动，跳过本步。）

---

## 自检清单

- **Spec 覆盖**：Bug 1（Task 1）、Bug 2（Task 3 的 `_add_initial_non_zero_constraint`）、Bug 3（Task 2 plain-var + Task 3 emit_node）、Bug 4（Task 3 link_rounds）；文件清单逐项对应。
- **新增发现**：rotate `shift→offset` 与字长、modadd 字长修复（Task 2）已纳入。
- **类型一致**：`get_var`/`ensure_declaration`/`apply_constraints` 等签名在 Task 3 各处一致；`backend.weight_vars` 贯穿算子与 `_build_weight_constraints`。
- **无占位符**：每个 Step 含完整代码与预期输出。
