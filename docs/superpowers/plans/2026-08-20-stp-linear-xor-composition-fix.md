# STP 线性 XOR 掩码组合修复实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 修复 `stp/linear` 的 XOR 掩码组合错误（差分式传播 → 正确线性传播），使平台能复现论文 (0008,0008)→(5820,4020) 权重 1，且线性结果与真实相关一致。

**Architecture:** 在 `StpLinearAnalyzer` 做轮级正确组合：modadd 发射延迟到每轮节点发完后，用正确三元组 `(ROTR7(Γx), Γy⊕ROTR2(Γy'), Γx'⊕Γy')` 重喂进位模型；XOR 算子（线性）≥2 输入不再复用差分 `dst=src1⊕src2`。modadd 进位模型与 rotate 算子不动，`stp/diff` 不动。

**Tech Stack:** Python 3.13, STP solver, pytest, loguru。

参考设计：`docs/superpowers/specs/2026-08-20-stp-linear-xor-composition-fix-design.md`

---

## 关键事实（实现时对照）

正确单轮线性模型（已用 8-bit 全暴力验证 0 误差）：

```
C(Γx,Γy → Γx',Γy') = modaddCorr( ROTR7(Γx),  Γy ⊕ ROTR2(Γy'),  Γx' ⊕ Γy' )
```

- 旋转：掩码随数据同向旋转（`ROTR7(Γx)`）→ **现有 rotate 算子已正确，不动**。
- XOR（y' 支）：输出掩码 Γy' 反传 → modadd 的 y 输入掩码加 `ROTR2(Γy')`、输出掩码加 `Γy'`。
- 正确模型**允许 Γx' ≠ Γy'**（论文 0x5820≠0x4020），不能用"三线等值"修。

Speck-32 图结构（`roundfunc_library.json`）：
- X1→rot_2(ROTR7)→modadd；X2→rot_1(ROL2)→xor_2；modadd→xor_1(key-xor, 恒等)→Y1 且 xor_1→xor_2→Y2。
- xor_1 单输入 → `dst=srcs[0]`（正确，保留）；xor_2 双输入 → 旧 `dst=src1⊕src2`（错误，改掉）。

## 文件结构

- Modify: `backend/app/services/analyzers/GraphParser.py` — 加 `round_completed` 每轮钩子（默认无操作）。
- Modify: `backend/app/services/operators/stp/stp_linear/linear.py` — `handle_stp_linear_xor` ≥2 输入改正确语义。
- Modify: `backend/app/services/analyzers/stp_linear_analyzer.py` — modadd 延迟 + 轮级修正 fixup。
- Modify/Test: `backend/tests/test_stp_linear_analyzer.py` — 新增 Speck payload helper + CVC 内容断言 + STP SAT 断言。
- 测试运行：`cd backend && PYTHONPATH=app python -m pytest tests/ -x -q`（STP 位于 `/usr/local/bin/stp`）。

---

### Task 1: `BaseGraphParser` 增加 `round_completed` 每轮钩子

**Files:**
- Modify: `backend/app/services/analyzers/GraphParser.py:271-288`（parse 循环）
- Modify: `backend/app/services/analyzers/GraphParser.py:290-305`（钩子方法区）

- [ ] **Step 1: 在 `parse()` 的每轮节点发射循环后调用钩子**

在 `GraphParser.py` 的 `parse()` 中，把：

```python
            inputs = self.get_node_inputs(node_id)
            self.emit_node(node_id, n_type, inputs, n_props)
            if r < self.round_num:
                self.link_rounds(r)
```

改为：

```python
            inputs = self.get_node_inputs(node_id)
            self.emit_node(node_id, n_type, inputs, n_props)
            self.round_completed(r)
            if r < self.round_num:
                self.link_rounds(r)
```

- [ ] **Step 2: 新增默认无操作的 `round_completed` 方法**

在 `# ─── 抽象钩子 ───` 区（`after_parse` 方法之后）新增：

```python
    def round_completed(self, r: int):
        """每轮节点发射完毕后回调（默认无操作）。子类可覆盖做轮级收尾。"""
        pass
```

- [ ] **Step 3: 跑差分相关测试确认无回归**

Run: `cd backend && PYTHONPATH=app python -m pytest tests/test_stp_linear_analyzer.py tests/test_stp_diff_analyzer.py -q 2>/dev/null || PYTHONPATH=app python -m pytest tests/test_stp_linear_analyzer.py -q`
Expected: 现有线性分析器测试通过（钩子为 no-op，不影响行为）。

- [ ] **Step 4: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add backend/app/services/analyzers/GraphParser.py && git commit -m "feat(parser): add round_completed per-round hook (no-op)"
```

---

### Task 2: 修正 `stp/linear` XOR 算子的多输入语义

**Files:**
- Modify: `backend/app/services/operators/stp/stp_linear/linear.py:6-9`

- [ ] **Step 1: 改写 `handle_stp_linear_xor`**

把 `linear.py` 里的：

```python
@OperatorRegistry.register("xor", namespace="stp/linear", min_srcs=1)
def handle_stp_linear_xor(backend, dst, srcs, props):
    """线性 XOR：和差分公式完全一样，复用"""
    handle_xor_impl(backend, dst, srcs, props)
```

替换为：

```python
@OperatorRegistry.register("xor", namespace="stp/linear", min_srcs=1)
def handle_stp_linear_xor(backend, dst, srcs, props):
    """
    线性 XOR 掩码传播（不再复用差分公式）。

    线性掩码过 XOR：输出掩码反传到各输入、累积进非线性（modadd）三元组，
    由 StpLinearAnalyzer 轮级组合修复处理（见 _apply_linear_round_fixup）。
    - 单输入（如密钥 XOR，key 为常量）：掩码恒等通过 dst = srcs[0]。
    - ≥2 输入（真实 y'-XOR）：不生成 dst = src1 ⊕ src2（那是差分规则，线性下错误），
      仅依赖 dst 已在 emit_node 声明；反传贡献在分析器 fixup 中吸收。
    """
    if len(srcs) == 1:
        backend.constraints.append(f"ASSERT({dst} = {srcs[0]});")
    elif len(srcs) >= 2:
        logger.warning(
            f"线性 XOR 多输入节点 {dst}: 掩码反传由轮级组合处理，"
            f"此处不生成 dst = src1 ⊕ src2（差分规则不适用于线性）")
```

- [ ] **Step 2: 确认不再 import 未用的 `handle_xor_impl`**

检查 `linear.py` 顶部，若 `from ..shared.stp_linear import handle_xor_impl` 已无引用则删除该 import。同时确认 `logger` 已 import（`from loguru import logger`）。

- [ ] **Step 3: 跑算子测试确认 rotate/modadd/plain-var 不受影响**

Run: `cd backend && PYTHONPATH=app python -m pytest tests/test_linear_operators.py tests/test_linear_op_generic.py -q`
Expected: 全部通过（这些测试不直接断言 XOR ≥2 输入的差分式）。

- [ ] **Step 4: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add backend/app/services/operators/stp/stp_linear/linear.py && git commit -m "fix(linear): stop reusing differential XOR rule for >=2 src masks"
```

---

### Task 3: `StpLinearAnalyzer` 延迟 modadd 发射 + 轮级组合修复

**Files:**
- Modify: `backend/app/services/analyzers/stp_linear_analyzer.py:34-51`（`__init__`）
- Modify: `backend/app/services/analyzers/stp_linear_analyzer.py:190-222`（`emit_node`）
- Modify: `backend/app/services/analyzers/stp_linear_analyzer.py`（新增方法）

- [ ] **Step 1: `__init__` 增加延迟队列**

在 `__init__` 中（`self.user_constraints: List[Dict] = []` 之后）加：

```python
        # 延迟的 modadd：轮级组合修复前不生成进位/权重约束
        self._deferred_modadds: List[Dict] = []
```

- [ ] **Step 2: `emit_node` 中 modadd 改为延迟记录**

在 `emit_node` 中，把：

```python
    canonical = canonical_linear_op(node_type)
    OperatorRegistry.call(
        canonical, self.backend, dst_var, src_vars,
        {**local_props, '_node_id': node_id},
        namespace="stp/linear", strict=False)
```

替换为：

```python
    canonical = canonical_linear_op(node_type)
    if canonical == 'modadd':
        # modadd 三元组需按轮级组合修复（XOR 反传累积）后生成，延迟到
        # round_completed 的 _apply_linear_round_fixup 处理。
        self._deferred_modadds.append({
            'round': r,
            'node_id': node_id,
            'dst_var': dst_var,
            'src_nids': list(inputs),
            'src_vars': src_vars,
            'props': {**local_props, '_node_id': node_id},
        })
        logger.info(f"[R{r}] {node_id} modadd 延迟: dst={dst_var}")
        return

    OperatorRegistry.call(
        canonical, self.backend, dst_var, src_vars,
        {**local_props, '_node_id': node_id},
        namespace="stp/linear", strict=False)
```

- [ ] **Step 3: 新增 `round_completed` 覆盖 + ARX 结构检测 + fixup 方法**

在 `stp_linear_analyzer.py` 中新增以下方法（放在 `after_parse` 之前）：

```python
    # ------------------------------------------------------------------ #
    #  轮级线性组合修复（XOR 反传累积进 modadd 三元组）
    # ------------------------------------------------------------------ #

    def round_completed(self, r: int):
        """每轮节点发射完毕后，修正该轮 modadd 的三元组。"""
        self._apply_linear_round_fixup(r)

    def _find_arx_partners(self, r: int, modadd_nid: str, src_nids: List[str]):
        """检测 2 分支 ARX 轮模式，返回 (out1_nid, out2_nid, y_dir, y_off) 或 None。

        - out1：modadd 输出链（可经密钥 XOR）到达的 plain-var 输出（x'）。
        - y 支旋转：modadd 第二输入节点的 rotate 后继。
        - out2：y 支旋转链到达的 plain-var 输出（y'）。
        仅当轮恰好 2 进 2 出时判定，避免误伤 4 分支等结构（回退旧行为）。
        """
        ctx = self._active_ctx
        if len(ctx['input_nodes']) != 2 or len(ctx['output_nodes']) != 2:
            return None
        nodes, adj, output_idx = ctx['nodes'], ctx['adj'], ctx.get('output_idx', {})

        def find_output_plainvar(start_nid):
            stack, visited = [start_nid], set()
            while stack:
                nid = stack.pop()
                if nid in visited:
                    continue
                visited.add(nid)
                if nid in output_idx:
                    return nid
                stack.extend(adj.get(nid, []))
            return None

        out1_nid = find_output_plainvar(modadd_nid)
        if out1_nid is None:
            return None
        if len(src_nids) < 2:
            return None
        y_in_nid = src_nids[1]
        rot_nid = None
        for s in adj.get(y_in_nid, []):
            if nodes.get(s, {}).get('type') == 'rotate':
                rot_nid = s
                break
        if rot_nid is None:
            return None
        out2_nid = find_output_plainvar(rot_nid)
        if out2_nid is None:
            return None
        rot_props = nodes[rot_nid].get('props', {})
        if hasattr(rot_props, 'model_dump'):
            rot_props = rot_props.model_dump()
        return (out1_nid, out2_nid,
                rot_props.get('direction', 'left'), int(rot_props.get('offset', 0)))

    def _apply_linear_round_fixup(self, r: int):
        """对该轮每个延迟 modadd 生成修正三元组：

        a = 第一输入掩码（v_rotate，随数据旋转，已正确）
        b = 第二输入掩码 ⊕ adjoint_rotate(output2)          # Γy ⊕ ROTR2(Γy')
        c = modadd 输出掩码 ⊕ output2                        # Γx' ⊕ Γy'
        """
        pending = [d for d in self._deferred_modadds if d['round'] == r]
        if not pending:
            return
        width = self.default_width

        for d in pending:
            partners = self._find_arx_partners(r, d['node_id'], d['src_nids'])
            if partners is None:
                logger.warning(
                    f"[R{r}] modadd {d['node_id']} 未匹配 2 分支 ARX 模式，"
                    f"回退未修正三元组；该结构线性结果可能不正确")
                OperatorRegistry.call(
                    'modadd', self.backend, d['dst_var'], d['src_vars'],
                    d['props'], namespace="stp/linear", strict=False)
                continue

            out1_nid, out2_nid, direction, offset = partners
            out1_var = self.get_var(out1_nid, r)
            out2_var = self.get_var(out2_nid, r)
            if not out1_var or not out2_var:
                logger.warning(f"[R{r}] modadd {d['node_id']} 输出变量解析失败，回退")
                OperatorRegistry.call(
                    'modadd', self.backend, d['dst_var'], d['src_vars'],
                    d['props'], namespace="stp/linear", strict=False)
                continue

            tag = str(d['node_id']).replace('-', '_')
            y_corr = f"y_corr_{tag}_r{r}"
            z_corr = f"z_corr_{tag}_r{r}"
            self.ensure_declaration(y_corr, width)
            self.ensure_declaration(z_corr, width)

            # y 支旋转的伴随反传：data ROL(off) → 掩码 ROTR(off)；data ROTR → ROTL
            if direction == 'left':
                rot_expr = (f"(({out2_var} >> {offset})[{width - 1}:0] | "
                            f"({out2_var} << {width - offset})[{width - 1}:0])")
            else:
                rot_expr = (f"(({out2_var} << {offset})[{width - 1}:0] | "
                            f"({out2_var} >> {width - offset})[{width - 1}:0])")

            y_var = d['src_vars'][1] if len(d['src_vars']) > 1 else f"0bin{'0' * width}"
            z_var = d['dst_var']
            self.backend.constraints.append(
                f"% --- [R{r}] modadd {d['node_id']} 修正三元组 ---")
            self.backend.constraints.append(
                f"ASSERT({y_corr} = BVXOR({y_var}, {rot_expr}));")
            self.backend.constraints.append(
                f"ASSERT({z_corr} = BVXOR({z_var}, {out2_var}));")
            OperatorRegistry.call(
                'modadd', self.backend, z_corr, [d['src_vars'][0], y_corr],
                d['props'], namespace="stp/linear", strict=False)
            logger.info(f"[R{r}] modadd {d['node_id']} 修正三元组: "
                        f"({d['src_vars'][0]}, {y_corr}, {z_corr})")

        self._deferred_modadds = [d for d in self._deferred_modadds if d['round'] != r]
```

- [ ] **Step 4: 跑现有线性测试确认无回归（除预期待修的 alias 测试）**

Run: `cd backend && PYTHONPATH=app python -m pytest tests/test_stp_linear_analyzer.py tests/test_linear_operators.py -q`
Expected: 通过（LEA-128 4 分支走 fallback，`carry_v_add_`/`weight_v_add_` 仍生成）。

- [ ] **Step 5: 手动 dump Speck-32 1 轮 CVC 检查修正内容**

Run:
```bash
cd /home/asuka/CryptoPlatform && PYTHONPATH=backend/app python3 - <<'EOF'
import sys, json
sys.path.insert(0, 'backend')
from pathlib import Path
from app.services.analyzers.stp_linear_analyzer import StpLinearAnalyzer
lib = json.loads(Path('backend/app/data/roundfunc_library.json').read_text())
e = next(x for x in lib['entries'] if x['name'] == 'Speck-32')
p = {"basicParams": {"algorithmName":"Speck-32","roundNum":1,"blockSize":32,"branchNum":2},
     "roundFunction": e['graph']}
a = StpLinearAnalyzer(p); a.set_fixed_path('branch', ["0x0008","0x0008"], ["0x5820","0x4020"])
cvc = a.parse()['cvc']
for ln in cvc.splitlines():
    if any(k in ln for k in ('y_corr','z_corr','BVXOR','output2_r1','total_weight')):
        print(ln)
EOF
```
Expected 输出包含：
- `ASSERT(y_corr_node_6W4RYIQN_r1 = BVXOR(input2_r1, ((output2_r1 >> 2)[15:0] | (output2_r1 << 14)[15:0])));`
- `ASSERT(z_corr_node_6W4RYIQN_r1 = BVXOR(v_modadd_node_6W4RYIQN_r1, output2_r1));`
- 不再出现 `BVXOR(v_rotate_node_IwztOFHI_r1,`（旧差分式 y'-XOR）。

- [ ] **Step 6: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add backend/app/services/analyzers/stp_linear_analyzer.py && git commit -m "fix(linear): round-level modadd triple correction with XOR back-propagation"
```

---

### Task 4: 测试——CVC 内容断言 + STP 复现论文路径

**Files:**
- Modify: `backend/tests/test_stp_linear_analyzer.py`

- [ ] **Step 1: 新增 Speck payload helper**

在 `test_stp_linear_analyzer.py` 顶部 `_load_lea_payload` 后新增：

```python
def _load_speck_payload(round_num=1):
    """从 roundfunc 库加载 Speck-32 图。"""
    lib_path = Path(__file__).resolve().parents[1] / "app" / "data" / "roundfunc_library.json"
    data = json.loads(lib_path.read_text(encoding="utf-8"))
    entry = next(e for e in data["entries"] if e["name"] == "Speck-32")
    return {
        "basicParams": {
            "algorithmName": "Speck-32",
            "roundNum": round_num,
            "blockSize": entry["branch_num"] * entry["bitwidth"],
            "branchNum": entry["branch_num"],
        },
        "roundFunction": entry["graph"],
    }
```

- [ ] **Step 2: 新增 CVC 内容断言测试**

```python
def test_arx_round_fixup_generates_corrected_modadd_triple():
    """Speck-32 1 轮：modadd 三元组被修正（y_corr/z_corr + XOR 反传），
    旧差分式 y'-XOR 不再生成。"""
    analyzer = StpLinearAnalyzer(_load_speck_payload(round_num=1))
    cvc = analyzer.parse()["cvc"]
    # 修正变量存在（节点 ID 由库图生成，不硬编码）
    assert "y_corr_" in cvc
    assert "z_corr_" in cvc
    # y_corr = input2 ⊕ ROTR2(output2)：反传旋转 2 位
    assert "BVXOR(input2_r1, ((output2_r1 >> 2)[15:0] | (output2_r1 << 14)[15:0]))" in cvc
    # z_corr = modadd 输出 ⊕ output2（= Γx' ⊕ Γy'）
    assert "BVXOR(v_modadd_node_" in cvc and "output2_r1)" in cvc
    # 旧差分式 XOR（output2 = v_rot2 ⊕ modadd链）不再生成
    assert "BVXOR(v_rotate_node_IwztOFHI_r1," not in cvc
```

- [ ] **Step 3: 新增 STP SAT 测试（复现论文路径，权重 1）**

```python
def _run_stp(cvc):
    import shutil, subprocess, tempfile, os
    stp = shutil.which("stp")
    if not stp:
        pytest.skip("STP binary not available")
    fn = tempfile.mktemp(suffix=".cvc")
    open(fn, "w").write(cvc)
    try:
        p = subprocess.run([stp, fn], capture_output=True, text=True, timeout=120)
        return (p.stdout or "") + (p.stderr or "")
    finally:
        os.unlink(fn)


def test_speck_paper_trail_1round_weight1():
    """复现论文 (0008,0008)->(5820,4020)：1 轮 fixed-path SAT 且权重恰为 1。

    精确模型验证过该路径真实相关 2^-1（权重 1）；若模型仍是旧的差分式 XOR
    组合，fixed-path 会 UNSAT（平台原 bug）。
    """
    analyzer = StpLinearAnalyzer(_load_speck_payload(round_num=1))
    analyzer.set_fixed_path("branch", ["0x0008", "0x0008"], ["0x5820", "0x4020"])
    cvc = analyzer.parse()["cvc"]
    cvc = cvc.replace("QUERY(FALSE);",
                      "ASSERT(total_weight = 0hex0001);\nQUERY(FALSE);")
    out = _run_stp(cvc)
    assert "Invalid" in out, f"期望 SAT（Invalid），实际: {out[:300]}"
```

（`Invalid` 是 STP 对 `QUERY(FALSE)` 在约束可满足时的输出；`Valid` 表示 UNSAT。）

- [ ] **Step 4: 跑新增测试**

Run: `cd backend && PYTHONPATH=app python -m pytest tests/test_stp_linear_analyzer.py -q -k "arx_round_fixup or speck_paper_trail"`
Expected: 两个测试通过。

- [ ] **Step 5: 跑全量线性测试并修复受影响断言**

Run: `cd backend && PYTHONPATH=app python -m pytest tests/test_stp_linear_analyzer.py tests/test_linear_operators.py tests/test_linear_op_generic.py tests/test_stp_linear_vm.py -q`
- 若 `test_alias_dispatches_through_emit_node`（LEA-128）失败：LEA-128 4 分支应走 fallback，`carry_v_add_` 仍生成。若确实失败，说明 LEA 图被误判为 2 分支，检查 `_find_arx_partners` 的 `len(input_nodes)!=2` 守卫。
- 其余断言若因权重变量名变化失败（`weight_v_modadd_*` → `weight_z_corr_*`），更新断言匹配新命名。

- [ ] **Step 6: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add backend/tests/test_stp_linear_analyzer.py && git commit -m "test(linear): assert corrected modadd triple + reproduce paper trail weight 1"
```

---

### Task 5: 端到端验证 + 对照精确模型

**Files:**
- Test: `backend/tests/test_stp_linear_analyzer.py`（新增一条回归）

- [ ] **Step 1: 新增"固定输入找最小权重输出"回归测试**

输入 `(0008,0008)` 固定、输出自由、1 轮，最小权重应为 1（论文路径 (5820,4020) 或 (7020,6020) 都是权重 1 输出）。

```python
def test_speck_1round_min_weight_is_1():
    """固定输入 (0008,0008)、输出自由，1 轮最优搜索最小权重 = 1。

    正确模型下输入 (0008,0008) 存在权重 1 输出（论文 (5820,4020) 是其一）。
    旧 bug 模型对输入 (0008,0008) 完全 UNSAT（无任何输出）。
    """
    analyzer = StpLinearAnalyzer(_load_speck_payload(round_num=1))
    analyzer.set_fixed_path("branch", ["0x0008", "0x0008"], ["0x0000", "0x0000"])
    cvc = analyzer.parse()["cvc"]
    # 输出自由：去掉输出掩码固定断言，保留输入固定，搜最小权重
    lines = [ln for ln in cvc.splitlines() if not ln.startswith("ASSERT(output")]
    cvc = "\n".join(lines)
    cvc = cvc.replace("QUERY(FALSE);", "ASSERT(BVLE(total_weight, 0hex0001));\nQUERY(FALSE);")
    out = _run_stp(cvc)
    assert "Invalid" in out, f"期望存在权重<=1 的输出（SAT），实际: {out[:300]}"
```

（说明：`set_fixed_path` 固定输入 `(0008,0008)`、输出临时 `0x0000`，随后剥离 `ASSERT(output*_r1 = ...)` 让输出自由，用 `total_weight <= 1` 探测是否存在权重 1 输出。旧 bug 模型对输入 `(0008,0008)` 完全 UNSAT，此测试即回归保护。）

- [ ] **Step 2: 用独立精确模型核对平台结果（内联脚本）**

Run:
```bash
python3 - <<'EOF'
# 进位链 DP 精确计算 SPECK32 单轮线性相关（8-bit 全暴力校验过 0 误差）
def modadd_corr(a,b,c,n):
    dp={0:1}
    for i in range(n):
        ai,bi,ci=(a>>i)&1,(b>>i)&1,(c>>i)&1
        ndp={0:0,1:0}
        for car,s in dp.items():
            for xi in (0,1):
                for yi in (0,1):
                    zi=xi^yi^car
                    co=(xi&yi)|(xi&car)|(yi&car)
                    sign=1 if (ai*xi+bi*yi+ci*zi)%2==0 else -1
                    ndp[co]+=s*sign
        dp=ndp
    return (dp[0]+dp[1])/(2**(2*n))
def srr(v,k,n): k%=n; return ((v>>k)|(v<<(n-k)))&((1<<n)-1)
def one16(gx,gy,gx1,gy1):
    a=srr(gx,7,16); b=gy^srr(gy1,2,16); c=gx1^gy1
    return modadd_corr(a,b,c,16)
c=one16(0x0008,0x0008,0x5820,0x4020)
assert abs(abs(c)-0.5) < 1e-9, c   # 相关 2^-1，权重 1
print(f"(0008,0008)->(5820,4020) corr={c} weight=1  ✓")
EOF
```
Expected: `(0008,0008)->(5820,4020) corr=-0.5 weight=1  ✓`（与平台 STP 结果一致）。

- [ ] **Step 3: 跑全量后端测试**

Run: `cd backend && PYTHONPATH=app python -m pytest tests/ -q`
Expected: 全部通过（含差分路径回归）。

- [ ] **Step 4: Commit**

```bash
cd /home/asuka/CryptoPlatform && git add backend/tests/test_stp_linear_analyzer.py && git commit -m "test(linear): min-weight regression + cross-check true correlation"
```

---

### Task 6: 更新记忆与文档（原 6 轮 trail 结论失效）

**Files:**
- Modify: `/home/asuka/.claude/projects/-home-asuka-CryptoPlatform/memory/speck32-linear-verification.md`

- [ ] **Step 1: 更新 Speck 线性验证记忆**

原记忆宣称"Speck-32 6 轮 min weight=34 已验证、与参考模型逐轮一致"。本次已证明该 trail（(0x728E,0x14A7)→…→(0x43B6,0x4867)）在真实线性模型下每跳相关为 0（参考模型用了同样错误的 XOR 差分式组合）。把记忆改为：

- 记录根因：`stp/linear` XOR 曾复用差分公式，导致线性结果失真；已修复（轮级 modadd 三元组 + XOR 反传）。
- 记录新基准：`(0008,0008)→(5820,4020)` 1 轮权重 1（复现论文 2^-1）。
- 删除/修正"6 轮最小权重 34"为"旧模型产物，已失效"。

- [ ] **Step 2: 跑最后一遍关键测试确认绿**

Run: `cd backend && PYTHONPATH=app python -m pytest tests/test_stp_linear_analyzer.py -q`
Expected: 全绿。

- [ ] **Step 3: Commit（若有代码残留）**

```bash
cd /home/asuka/CryptoPlatform && git status --short
```
若无未提交改动则跳过；若有，提交。

---

## 自审记录（写完后已核对）

- **Spec 覆盖**：XOR 差分式→正确线性 ✓（Task 2/3）；modadd 进位模型不动 ✓；rotate 不动 ✓；stp/diff 不动 ✓（未改 diff 文件）；验收 1（论文路径 SAT 权重 1）✓（Task 4 Step 3）；验收 2（min weight 1）✓（Task 5）；原 6 轮 trail 失效 ✓（Task 6）。
- **占位符扫描**：无 TBD/TODO；每步含完整代码与命令。
- **类型一致性**：`_deferred_modadds` 键名 `round/node_id/dst_var/src_nids/src_vars/props` 在 Task 3 emit_node 写入、fixup 读取处一致；`_find_arx_partners` 返回 4 元组 `(out1_nid, out2_nid, direction, offset)`，fixup 解包一致；`round_completed(r)` 在基类声明、分析器覆盖，签名一致。
