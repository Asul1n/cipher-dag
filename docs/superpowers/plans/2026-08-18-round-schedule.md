# Round Schedule（多轮函数调度）实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让平台支持"固定周期交替"轮函数（BALLET 类）：`CipherRequest` 增加 `roundFunctions`+`roundCycle`，`BaseGraphParser` 按轮从图池选图，前端复用轮函数库 + 调度编辑器。首期覆盖 diff/linear（含 MILP 统一差分）。

**Architecture:** 后端把 `BaseGraphParser` 从"单图每轮重放"改为"图池预构建 + 按轮调度激活"，跨图按分支号连接；`CipherRequest` 增量加两个可选字段并真正落地已有 `isLastRoundDifferent`。前端加库条目→分析图转换层 + 调度 store + 调度编辑器，导出时展开为自包含载荷。关键不变量：所有轮函数图分支数/宽度一致，分支编号规则统一（`input{b}_r{r}`/`output{b}_r{r}`）。

**Tech Stack:** Python/FastAPI/Pydantic, STP/MILP, Vue3/TypeScript/X6, vitest/pytest。

**规格:** `docs/superpowers/specs/2026-08-18-round-schedule-design.md`

---

## 背景事实（工程师必读）

- 分析请求模型 `backend/app/schemas/algrithm_model.py::CipherRequest`：单 `roundFunction` + `roundNum` + `isLastRoundDifferent`/`lastRoundFunction`（**从未被分析器实现**）。
- `backend/app/services/analyzers/GraphParser.py::BaseGraphParser`：`parse()` 每轮重放同一 `self.nodes`，轮间 `link_rounds(r)` 按分支号连接。
- `StpDiffAnalyzer` 与 `StpLinearAnalyzer` 的 `_build_io_index`/`_build_node_meta`/`get_var`/`link_rounds`/`ensure_declaration` **逐字相同**（分支号按 plain-var 节点名里的数字排序）。`UnifiedDiffAnalyzer`（MILP 引擎，`diff_router.py:66-68`）有自己的 `get_var`（按拓扑序即时算索引）与 builder 式 `link_rounds`。
- `diff_router` STP 路径把载荷包成 `CipherRequest` 再传分析器；`linear_router` 直接传 dict。`BaseGraphParser._extract()` 兼容 dict/Pydantic 模型。
- 库条目格式 `CanonicalRoundFunction`（`frontend/src/types/roundfunc.ts`）：节点 `{id,name,type,x,y,props}`、边 `{source,sourcePort,target,targetPort}`（按 ID）。分析导出格式（`useExportGraph.exportGraph`）：节点 `{id,name,type,ports,props}`、边 `{source:name,source_port,target:name,target_port}`（按名称）。
- 端口推导复用 `frontend/src/composables/portResolver.ts::generatePorts(node)`，读取 `node.type` 与 `node.data.props.mode`/`node.data.ports`。

---

## 文件结构

**后端新增：**
- `backend/app/utils/round_selector.py` — `select_round_graph(payload, r)` 纯函数（调度语义权威实现）

**后端修改：**
- `backend/app/schemas/algrithm_model.py` — `CipherRequest` 加字段 + 校验 + 全部图 normalize
- `backend/app/services/analyzers/GraphParser.py` — 图池/调度/激活/跨图连接/get_var
- `backend/app/services/analyzers/stp_diff_analyzer.py` — 删重复方法、`__init__` 简化、`after_parse` 图感知
- `backend/app/services/analyzers/stp_linear_analyzer.py` — 同上
- `backend/app/services/analyzers/unified_diff_analyzer.py` — `get_var`/`link_rounds` 走基类

**前端新增：**
- `frontend/src/utils/libraryGraphConverter.ts` — 库条目图 → 分析图
- `frontend/src/stores/useRoundScheduleStore.ts` — 调度状态
- `frontend/src/components/analysis/RoundScheduleEditor.vue` — 调度编辑器 UI
- `frontend/src/composables/roundScheduleExport.ts` — `expandRoundSchedule` 纯函数（可测）

**前端修改：**
- `frontend/src/composables/useExportGraph.ts` — 导出集成
- 轮函数库面板（接编辑器）

**测试：**
- `backend/tests/unit/test_round_schedule_schema.py`
- `backend/tests/unit/test_round_schedule_parser.py`
- `backend/tests/unit/test_round_schedule_analyzer.py`
- `frontend/src/utils/libraryGraphConverter.test.ts`
- `frontend/src/stores/useRoundScheduleStore.test.ts`
- `frontend/src/composables/roundScheduleExport.test.ts`

---

## Task 1: 数据模型扩展（schema）

**Files:**
- Modify: `backend/app/schemas/algrithm_model.py`
- Test: `backend/tests/unit/test_round_schedule_schema.py`

- [ ] **Step 1: 写失败测试**

```python
# backend/tests/unit/test_round_schedule_schema.py
"""CipherRequest 轮调度字段与 select_round_graph 纯函数测试"""
import pytest
from schemas.algrithm_model import CipherRequest
from utils.round_selector import select_round_graph


def _graph(suffix: str) -> dict:
    return {
        "nodes": [{"id": f"i{suffix}", "name": f"in{suffix}", "type": "plain-var",
                   "ports": {"inputs": [], "outputs": ["out"]},
                   "props": {"mode": "input", "bitwidth": 8}}],
        "edges": [],
    }


def _basic(round_num=4):
    return {"algorithmName": "Test", "blockSize": 32, "branchNum": 1,
            "roundNum": round_num, "roundFunction": "F"}


def _req(**kw):
    base = dict(
        basicParams=_basic(),
        roundFunction=_graph("a"),
        mode="auto",
        isLastRoundDifferent=False,
    )
    base.update(kw)
    return base


class TestSelectRoundGraph:
    def test_no_round_functions_returns_default(self):
        p = _req()
        for r in (1, 2, 3):
            assert select_round_graph(p, r) is p["roundFunction"]

    def test_cycle_alternation(self):
        p = _req(roundFunctions=[_graph("a"), _graph("b")], roundCycle=[0, 1])
        assert select_round_graph(p, 1)["nodes"][0]["name"] == "ina"
        assert select_round_graph(p, 2)["nodes"][0]["name"] == "inb"
        assert select_round_graph(p, 3)["nodes"][0]["name"] == "ina"
        assert select_round_graph(p, 4)["nodes"][0]["name"] == "inb"

    def test_last_round_override(self):
        p = _req(roundFunctions=[_graph("a"), _graph("b")], roundCycle=[0, 1],
                 isLastRoundDifferent=True, lastRoundFunction=_graph("z"))
        assert select_round_graph(p, 1)["nodes"][0]["name"] == "ina"
        assert select_round_graph(p, 3)["nodes"][0]["name"] == "inb"
        assert select_round_graph(p, 4)["nodes"][0]["name"] == "inz"


class TestCipherRequestValidation:
    def test_co_required(self):
        with pytest.raises(ValueError):
            CipherRequest(**_req(roundFunctions=[_graph("a")]))

    def test_cycle_index_out_of_range(self):
        with pytest.raises(ValueError):
            CipherRequest(**_req(roundFunctions=[_graph("a"), _graph("b")], roundCycle=[0, 5]))

    def test_last_round_requires_graph(self):
        with pytest.raises(ValueError):
            CipherRequest(**_req(roundFunctions=[_graph("a")], roundCycle=[0],
                                 isLastRoundDifferent=True))

    def test_normalizes_all_graphs(self):
        # 带 cipher- 前缀的节点在所有图里都应被清洗
        req = CipherRequest(**_req(
            roundFunctions=[_graph("a")], roundCycle=[0],
            roundFunction={"nodes": [{"id": "x", "name": "x", "type": "cipher-xor",
                                      "ports": {"inputs": ["in"], "outputs": ["out"]},
                                      "props": {}}], "edges": []}))
        assert req.roundFunction.nodes[0].type == "xor"
        assert req.roundFunctions[0].nodes[0].type == "plain-var"
```

- [ ] **Step 2: 运行验证失败**

Run: `cd backend && python -m pytest tests/unit/test_round_schedule_schema.py -v`
Expected: `ModuleNotFoundError: No module named 'utils.round_selector'`

- [ ] **Step 3: 实现 `round_selector.py`**

```python
# backend/app/utils/round_selector.py
"""轮调度语义：select_round_graph(r) 决定第 r 轮用哪张轮函数图。"""

from typing import Any, Dict, List, Optional


def select_round_graph(payload: Dict[str, Any], r: int) -> Optional[Dict[str, Any]]:
    """按轮次选择轮函数图。r 从 1 开始。

    语义（对应设计文档 3.2 节）：
    - 无 roundFunctions → 每轮用 roundFunction
    - isLastRoundDifferent 且 r == roundNum → lastRoundFunction
    - 否则 roundFunctions[roundCycle[(r-1) % len(roundCycle)]]
    """
    round_functions: Optional[List[Dict[str, Any]]] = payload.get("roundFunctions") or None
    is_last_diff = bool(payload.get("isLastRoundDifferent", False))
    round_num = int(payload.get("basicParams", {}).get("roundNum", 1))

    if not round_functions:
        return payload.get("roundFunction")

    if is_last_diff and r == round_num:
        return payload.get("lastRoundFunction")

    round_cycle: List[int] = payload.get("roundCycle") or [0]
    gi = round_cycle[(r - 1) % len(round_cycle)]
    return round_functions[gi]
```

- [ ] **Step 4: 实现 schema 扩展**

在 `backend/app/schemas/algrithm_model.py` 里改 `CipherRequest`：

```python
class CipherRequest(BaseModel):
    basicParams: BasicParams
    roundFunction: RoundFunctionGraph
    # 多轮函数调度（新增，可选）
    roundFunctions: Optional[List[RoundFunctionGraph]] = Field(None, description="多轮函数集（按 ID 轮函数库展开）")
    roundCycle: Optional[List[int]] = Field(None, description="周期索引：轮 i 用 roundFunctions[roundCycle[(i-1)%len]]")
    isLastRoundDifferent: bool = Field(False, description="标记最后一轮是否不同")
    lastRoundFunction: Optional[RoundFunctionGraph] = Field(None, description="如果最后一轮不同，则包含其结构")
    mode: str = Field(..., description="分析模式: 'auto', 'fixed', 'constraint'")
    modeParams: Optional[Dict[str, Any]] = Field({}, description="模式特定参数")
```

把现有 `normalize_graph_ids` 改为遍历所有图，并新增一个校验 validator。在 `normalize_graph_ids` 内部抽一个 `_normalize_graph(graph)` 私有辅助（复用现有逻辑）：

```python
    @model_validator(mode='after')
    def normalize_graph_ids(self) -> 'CipherRequest':
        """核心清洗逻辑：将所有图（主/多轮/末轮）edges 中的逻辑名称替换为 UUID"""
        def _normalize(graph: RoundFunctionGraph) -> None:
            name_to_id = {}
            for node in graph.nodes:
                if node.type.startswith("cipher-"):
                    node.type = node.type.replace("cipher-", "")
                if node.name:
                    name_to_id[node.name] = node.id
                inputs = node.ports.inputs if hasattr(node.ports, 'inputs') else node.ports.get('inputs', [])
                outputs = node.ports.outputs if hasattr(node.ports, 'outputs') else node.ports.get('outputs', [])
                for port in inputs + outputs:
                    port_name = port if isinstance(port, str) else port.get('name')
                    if port_name and node.name:
                        name_to_id[f"{node.name}_{port_name}"] = node.id
            id_to_node = {node.id: node for node in graph.nodes}
            for node in graph.nodes:
                if not hasattr(node, 'inputNames') or node.inputNames is None:
                    node.inputNames = []
            for edge in graph.edges:
                src_id = name_to_id.get(edge.source, edge.source)
                tgt_id = name_to_id.get(edge.target, edge.target)
                edge.source = src_id
                edge.target = tgt_id
                target_node = id_to_node.get(tgt_id)
                if target_node and src_id not in target_node.inputNames:
                    target_node.inputNames.append(src_id)

        _normalize(self.roundFunction)
        if self.roundFunctions:
            for g in self.roundFunctions:
                _normalize(g)
        if self.lastRoundFunction:
            _normalize(self.lastRoundFunction)
        return self

    @model_validator(mode='after')
    def validate_round_schedule(self) -> 'CipherRequest':
        """轮调度字段规则（对应设计文档 5.1 节）"""
        if (self.roundFunctions is None) != (self.roundCycle is None):
            raise ValueError("roundFunctions 与 roundCycle 必须同时提供")
        if self.roundFunctions is not None:
            if len(self.roundFunctions) == 0:
                raise ValueError("roundFunctions 不能为空")
            if not self.roundCycle or any(i < 0 or i >= len(self.roundFunctions) for i in self.roundCycle):
                raise ValueError("roundCycle 索引越界")
        if self.isLastRoundDifferent and self.lastRoundFunction is None:
            raise ValueError("末轮不同时必须提供 lastRoundFunction")
        return self
```

注意：原 `normalize_graph_ids` 的循环体被抽成 `_normalize`，行为不变，只是扩展到多图。保留 `RoundFunctionGraph`/`GraphNode`/`GraphEdge` 导入不变。

- [ ] **Step 5: 运行验证通过**

Run: `cd backend && python -m pytest tests/unit/test_round_schedule_schema.py -v`
Expected: 全部 PASS

- [ ] **Step 6: 回归 + 提交**

Run: `cd backend && python -m pytest tests/unit -q 2>&1 | tail -5`
Expected: 现有测试全绿（无 `lastRoundFunction`/`roundFunctions` 的旧载荷行为不变）。

```bash
git add backend/app/utils/round_selector.py backend/app/schemas/algrithm_model.py backend/tests/unit/test_round_schedule_schema.py
git commit -m "feat(schema): add roundFunctions/roundCycle + round schedule validator

select_round_graph(r) 纯函数：周期取模 + 末轮覆盖 + 向后兼容。
CipherRequest 校验 roundFunctions/roundCycle 同存同缺、索引越界、末轮必填。
normalize_graph_ids 扩展到所有图（主/多轮/末轮）。"
```

---

## Task 2: 基类图上下文重构（行为保持）

**Files:**
- Modify: `backend/app/services/analyzers/GraphParser.py`
- Test: `backend/tests/unit/test_round_schedule_parser.py`

把 `_build_graph` 重构为返回独立上下文 `_build_graph_ctx(rf)`，`__init__` 用上下文填充实例属性。行为不变，为多图打基础。

- [ ] **Step 1: 写失败测试**

```python
# backend/tests/unit/test_round_schedule_parser.py
"""BaseGraphParser 图上下文与多图调度测试"""
import pytest
from services.analyzers.GraphParser import BaseGraphParser


class _DummyParser(BaseGraphParser):
    def before_parse(self): pass
    def emit_node(self, node_id, node_type, inputs, props): pass
    def after_parse(self, order): return order
    def link_rounds(self, r): pass


def _payload(nodes, edges, round_num=2, **extra):
    p = {
        "basicParams": {"algorithmName": "T", "blockSize": 32, "branchNum": 2,
                        "roundNum": round_num, "roundFunction": "F"},
        "roundFunction": {"nodes": nodes, "edges": edges},
        "mode": "auto",
    }
    p.update(extra)
    return p


def _gn(nid, name, ntype, **props):
    return {"id": nid, "name": name, "type": ntype,
            "ports": {"inputs": [], "outputs": ["out"]}, "props": props}


class TestGraphCtx:
    def test_builds_ctx_with_topo_order(self):
        nodes = [
            _gn("n_in", "X0", "plain-var", mode="input", bitwidth=8),
            _gn("n_xor", "XOR", "xor", bitwidth=8),
            _gn("n_out", "Y0", "plain-var", mode="output", bitwidth=8),
        ]
        edges = [{"source": "X0", "sourcePort": "out", "target": "XOR", "targetPort": "in"},
                 {"source": "XOR", "sourcePort": "out", "target": "Y0", "targetPort": "in"}]
        parser = _DummyParser(_payload(nodes, edges))
        assert parser._active_order[0] == "n_in"
        assert parser._active_order[-1] == "n_out"
        # get_var 断言在 Task 3（基类 get_var）里覆盖
```

- [ ] **Step 2: 运行验证失败**

Run: `cd backend && python -m pytest tests/unit/test_round_schedule_parser.py::TestGraphCtx -v`
Expected: FAIL — 当前 `BaseGraphParser` 没有 `_active_order` 属性。

- [ ] **Step 3: 重构 `BaseGraphParser`**

在 `GraphParser.py` 中：

1. `__init__` 里把原来对 `self.nodes/name_to_id/adj/reverse_adj/in_degree` 的直接构建替换为：

```python
        # 图结构：构建独立上下文（单图模式 → 只有一张图）
        ctx = self._build_graph_ctx(rf)
        self.graph_ctx = [ctx]
        self.schedule = [0] * self.round_num
        self._active_order = ctx['order']
        self._active_ctx = ctx
        self.nodes = ctx['nodes']
        self.name_to_id = ctx['name_to_id']
        self.adj = ctx['adj']
        self.reverse_adj = ctx['reverse_adj']
        self.in_degree = ctx['in_degree']

2. 把 `_build_graph` 方法整体替换为 `_build_graph_ctx(rf)`，逻辑不变、返回 dict：

```python
    def _build_graph_ctx(self, rf: Any) -> Dict[str, Any]:
        """从前端 edges 数组构建独立图上下文。

        返回 {"nodes", "name_to_id", "adj", "reverse_adj", "in_degree", "order"}
        """
        nodes: Dict[str, Any] = {}
        name_to_id: Dict[str, str] = {}
        for n in self._extract(rf, 'nodes', []):
            raw_id = self._extract(n, 'id', None)
            if raw_id is None:
                continue
            str_id = str(raw_id)
            nodes[str_id] = n
            name = self._extract(n, 'name', str_id)
            name_to_id[str(name)] = str_id

        adj = defaultdict(list)
        reverse_adj = defaultdict(list)
        in_degree = {nid: 0 for nid in nodes}

        for edge in self._extract(rf, 'edges', []):
            src = str(self._extract(edge, 'source', ''))
            tgt = str(self._extract(edge, 'target', ''))
            src_id = src if src in nodes else name_to_id.get(src)
            tgt_id = tgt if tgt in nodes else name_to_id.get(tgt)
            if not src_id or not tgt_id:
                logger.warning(f"Edge 引用未知: '{src}' -> '{tgt}'")
                continue
            if src_id not in nodes or tgt_id not in nodes:
                logger.warning(f"Edge 引用不在节点池中的 ID: {src_id} -> {tgt_id}")
                continue
            adj[src_id].append(tgt_id)
            reverse_adj[tgt_id].append(src_id)
            in_degree[tgt_id] += 1

        ctx = {
            'nodes': nodes,
            'name_to_id': name_to_id,
            'adj': adj,
            'reverse_adj': reverse_adj,
            'in_degree': in_degree,
        }
        ctx['order'] = self._topo_sort(ctx)
        return ctx
```

3. 把 `get_topological_order` 改为读缓存、把环检测逻辑抽成 `_topo_sort(ctx)`：

```python
    def _topo_sort(self, ctx: Dict[str, Any]) -> List[str]:
        local_in_degree = ctx['in_degree'].copy()
        queue = deque([nid for nid, deg in local_in_degree.items() if deg == 0])
        order: List[str] = []
        while queue:
            u = queue.popleft()
            order.append(u)
            for v in ctx['adj'][u]:
                local_in_degree[v] -= 1
                if local_in_degree[v] == 0:
                    queue.append(v)
        if len(order) != len(ctx['nodes']):
            remaining = set(ctx['nodes'].keys()) - set(order)
            raise RuntimeError(f"图中存在环，剩余节点: {remaining}")
        return order

    def get_topological_order(self) -> List[str]:
        """返回当前激活图的拓扑序（图池构建时已缓存）"""
        return self._active_order
```

4. `parse()` 保持原状（Task 3 才改为按轮激活），但 `order` 取值改为 `self._active_order`：

```python
    def parse(self):
        order = self.get_topological_order()
        for r in range(1, self.round_num + 1):
            self.current_round = r
            self.before_parse()
            for node_id in order:
                node = self.nodes[node_id]
                n_type = self._extract(node, 'type', 'unknown')
                n_props = self._extract(node, 'props', {})
                if hasattr(n_props, 'model_dump'):
                    n_props = n_props.model_dump()
                elif hasattr(n_props, 'dict'):
                    n_props = n_props.dict()
                inputs = self.get_node_inputs(node_id)
                self.emit_node(node_id, n_type, inputs, n_props)
            if r < self.round_num:
                self.link_rounds(r)
        return self.after_parse(order)
```

5. 新增 `_activate_graph`（Task 3 用，现在先加空操作版本避免子类差异；本任务只需暴露）：

```python
    def _activate_graph(self, gi: int) -> None:
        """切换到图池第 gi 张图（Task 3 完整实现，当前为占位）"""
        raise NotImplementedError("Task 3 实现")
```

不要调用它，只定义。如果怕未定义引用，直接跳过本小步也行——但 `_activate_graph` 会被 Task 3 用到，先定义空占位。

- [ ] **Step 4: 运行验证通过**

Run: `cd backend && python -m pytest tests/unit/test_round_schedule_parser.py::TestGraphCtx -v`
Expected: PASS

- [ ] **Step 5: 回归 + 提交**

Run: `cd backend && python -m pytest tests/unit tests/integration -q 2>&1 | tail -5`
Expected: 现有测试全绿（行为保持）。

```bash
git add backend/app/services/analyzers/GraphParser.py backend/tests/unit/test_round_schedule_parser.py
git commit -m "refactor(parser): extract per-graph context (behavior-preserving)

_build_graph -> _build_graph_ctx 返回独立上下文（nodes/adj/拓扑序），
get_topological_order 读缓存，为 Task 3 图池/调度打底。"
```

---

## Task 3: 基类多图池 + 调度 + 激活

**Files:**
- Modify: `backend/app/services/analyzers/GraphParser.py`
- Test: `backend/tests/unit/test_round_schedule_parser.py`

图池、调度表、`_activate_graph`、基类 `get_var`（带 ctx）、每图 io/meta 预计算。

- [ ] **Step 1: 写失败测试**

```python
# 追加到 backend/tests/unit/test_round_schedule_parser.py
class TestSchedule:
    def test_alternation_selects_graphs(self):
        nodes_a = [_gn("a_in", "X0", "plain-var", mode="input", bitwidth=8),
                   _gn("a_out", "Y0", "plain-var", mode="output", bitwidth=8)]
        nodes_b = [_gn("b_in", "X0", "plain-var", mode="input", bitwidth=8),
                   _gn("b_out", "Y0", "plain-var", mode="output", bitwidth=8)]
        edges_a = [{"source": "X0", "target": "Y0", "sourcePort": "out", "targetPort": "in"}]
        payload = _payload(
            nodes_a, edges_a, round_num=4,
            roundFunctions=[{"nodes": nodes_a, "edges": edges_a},
                            {"nodes": nodes_b, "edges": edges_a}],
            roundCycle=[0, 1], lastRoundFunction={"nodes": nodes_b, "edges": edges_a},
            isLastRoundDifferent=True,
        )
        parser = _DummyParser(payload)
        # 末轮图追加在池尾（index=len(roundFunctions)=2）
        assert parser.schedule == [0, 1, 0, 2]

    def test_activate_switches_nodes(self):
        nodes_a = [_gn("a_in", "X0", "plain-var", mode="input", bitwidth=8)]
        nodes_b = [_gn("b_in", "X0", "plain-var", mode="input", bitwidth=8)]
        edges = []
        payload = _payload(
            nodes_a, edges, round_num=2,
            roundFunctions=[{"nodes": nodes_a, "edges": edges},
                            {"nodes": nodes_b, "edges": edges}],
            roundCycle=[0, 1],
        )
        parser = _DummyParser(payload)
        parser._activate_graph(0)
        assert "a_in" in parser.nodes
        parser._activate_graph(1)
        assert "b_in" in parser.nodes

    def test_single_graph_backward_compat(self):
        nodes = [_gn("n_in", "X0", "plain-var", mode="input", bitwidth=8)]
        payload = _payload(nodes, [], round_num=3)
        parser = _DummyParser(payload)
        assert parser.schedule == [0, 0, 0]
        assert len(parser.graph_ctx) == 1
```

- [ ] **Step 2: 运行验证失败**

Run: `cd backend && python -m pytest tests/unit/test_round_schedule_parser.py::TestSchedule -v`
Expected: FAIL — `parser.schedule` 不存在（AttributeError）。

- [ ] **Step 3: 实现图池/调度/激活**

在 `GraphParser.py`：

1. `__init__` 里把 Task 2 的图构建替换为收集多图：

```python
        # 图池：默认 roundFunction，或 roundFunctions[]（末轮图追加到池尾）
        self.graph_payloads = self._collect_graph_payloads(payload)
        self.schedule = self._build_schedule(payload)
        self.graph_ctx = [self._build_graph_ctx(rf) for rf in self.graph_payloads]

        # 每图预计算 io/元数据（分支号 → 节点）
        # 注意：用 _compute_node_meta 而非 _build_node_meta —— 后者是 Stp 子类
        # 现有的无参方法名（Task 4 才删除），基类 ctx 构建器必须改名避免冲突。
        for ctx in self.graph_ctx:
            self._compute_io(ctx)
            self._compute_node_meta(ctx)

        # 激活第 1 轮使用的图（子类 __init__ 依赖 self.nodes 等）
        self._activate_graph(self.schedule[0])
```

2. 新增 `_collect_graph_payloads` 与 `_build_schedule`（语义镜像 `select_round_graph`）：

```python
    def _collect_graph_payloads(self, payload: Any) -> List[Any]:
        rf = self._extract(payload, 'roundFunction', {})
        round_functions = self._extract(payload, 'roundFunctions', None)
        is_last_diff = bool(self._extract(payload, 'isLastRoundDifferent', False))
        last_round = self._extract(payload, 'lastRoundFunction', None)
        pool = list(round_functions) if round_functions else [rf]
        if is_last_diff and last_round is not None:
            pool.append(last_round)  # 末轮图固定在池尾
        return pool

    def _build_schedule(self, payload: Any) -> List[int]:
        round_functions = self._extract(payload, 'roundFunctions', None)
        round_cycle = self._extract(payload, 'roundCycle', None) or [0]
        is_last_diff = bool(self._extract(payload, 'isLastRoundDifferent', False))
        pool_len = len(round_functions) if round_functions else 1
        schedule: List[int] = []
        for r in range(1, self.round_num + 1):
            if is_last_diff and r == self.round_num:
                schedule.append(pool_len)          # 末轮图在池尾
            elif round_functions:
                schedule.append(round_cycle[(r - 1) % len(round_cycle)])
            else:
                schedule.append(0)
        return schedule
```

3. 实现 `_compute_io`（分支号按 plain-var 节点名数字排序——与 Stp 分析器原逻辑一致）：

```python
    def _compute_io(self, ctx: Dict[str, Any]) -> None:
        """给 ctx 计算 input/output 索引与分支映射。

        ctx['input_idx']: node_id -> 分支号；ctx['input_nodes']: 分支号 -> node_id
        （output 同理）。分支号 = 输入/输出 plain-var 按名称数字排序后的序号。
        """
        ctx['input_idx'] = {}
        ctx['output_idx'] = {}
        ctx['input_nodes'] = {}
        ctx['output_nodes'] = {}

        def sort_key(nid: str) -> tuple:
            name = self._extract(ctx['nodes'][nid], 'name', nid)
            m = re.search(r'(\d+)', str(name))
            if m:
                return (0, int(m.group(1)), nid)
            return (1, 0, nid)

        inputs, outputs = [], []
        for nid in ctx['nodes']:
            if self._extract(ctx['nodes'][nid], 'type', '') != 'plain-var':
                continue
            if ctx['in_degree'].get(nid, 0) == 0:
                inputs.append(nid)
            elif len(ctx['adj'].get(nid, [])) == 0:
                outputs.append(nid)

        for idx, nid in enumerate(sorted(inputs, key=sort_key), 1):
            ctx['input_idx'][nid] = idx
            ctx['input_nodes'][idx] = nid
        for idx, nid in enumerate(sorted(outputs, key=sort_key), 1):
            ctx['output_idx'][nid] = idx
            ctx['output_nodes'][idx] = nid
```

4. 实现 `_compute_node_meta`（角色：input/output/key/intermediate；改名避免与 Stp 子类无参 `_build_node_meta()` 冲突）：

```python
    def _compute_node_meta(self, ctx: Dict[str, Any]) -> None:
        """给 ctx 构建 node_meta：{node_id: {'role':..., 'idx':..., 'type':...}}"""
        ctx['node_meta'] = {}
        for nid in ctx['order']:
            ntype = self._extract(ctx['nodes'][nid], 'type', '')
            meta: Dict[str, Any] = {'type': ntype, 'id': nid}
            if ntype == 'key-var':
                meta['role'] = 'key'
            elif nid in ctx['input_idx']:
                meta['role'] = 'input'
                meta['idx'] = ctx['input_idx'][nid]
            elif nid in ctx['output_idx']:
                meta['role'] = 'output'
                meta['idx'] = ctx['output_idx'][nid]
            else:
                meta['role'] = 'intermediate'
            ctx['node_meta'][nid] = meta
```

5. 实现 `_activate_graph`（替换 Task 2 的占位）并更新 `parse()`：

```python
    def _activate_graph(self, gi: int) -> None:
        """切换到图池第 gi 张图（指针切换，无重建）"""
        ctx = self.graph_ctx[gi]
        self.nodes = ctx['nodes']
        self.name_to_id = ctx['name_to_id']
        self.adj = ctx['adj']
        self.reverse_adj = ctx['reverse_adj']
        self.in_degree = ctx['in_degree']
        self._active_order = ctx['order']
        self._active_ctx = ctx
        self._input_idx = ctx['input_idx']
        self._output_idx = ctx['output_idx']
        self._node_meta = ctx['node_meta']

    def parse(self):
        for r in range(1, self.round_num + 1):
            self.current_round = r
            self._activate_graph(self.schedule[r - 1])
            self.before_parse()
            for node_id in self._active_order:
                node = self.nodes[node_id]
                n_type = self._extract(node, 'type', 'unknown')
                n_props = self._extract(node, 'props', {})
                if hasattr(n_props, 'model_dump'):
                    n_props = n_props.model_dump()
                elif hasattr(n_props, 'dict'):
                    n_props = n_props.dict()
                inputs = self.get_node_inputs(node_id)
                self.emit_node(node_id, n_type, inputs, n_props)
            if r < self.round_num:
                self.link_rounds(r)
        return self.after_parse(self._active_order)
```

6. 新增基类 `get_var`（带可选 ctx，供跨图查名）：

```python
    def get_var(self, node_id: str, round_idx: int, ctx: Optional[Dict[str, Any]] = None) -> Optional[str]:
        """统一变量名生成：input{idx}_r{r} / output{idx}_r{r} / v_{type}_{sanitized}_r{r}

        ctx 缺省用当前激活图；跨图查询时显式传目标图上下文。
        """
        target = ctx if ctx is not None else self._active_ctx
        meta = target.get('node_meta', {}).get(node_id)
        if not meta:
            return None
        role = meta.get('role')
        if role == 'key':
            return None
        elif role == 'input':
            return f"input{meta['idx']}_r{round_idx}"
        elif role == 'output':
            return f"output{meta['idx']}_r{round_idx}"
        sanitized = str(node_id).replace('-', '_')
        return f"v_{meta['type']}_{sanitized}_r{round_idx}"
```

注意：需在文件顶部 `import re`（`_compute_io` 用到），以及 `get_node_inputs` 仍用 `self.reverse_adj`（激活后正确）。

- [ ] **Step 4: 运行验证通过**

Run: `cd backend && python -m pytest tests/unit/test_round_schedule_parser.py -v`
Expected: 全部 PASS

- [ ] **Step 5: 提交**

```bash
git add backend/app/services/analyzers/GraphParser.py backend/tests/unit/test_round_schedule_parser.py
git commit -m "feat(parser): multi-graph pool + round schedule + per-round activation

图池收集（roundFunction/roundFunctions[]/lastRoundFunction），
schedule 预计算，_activate_graph 指针切换，基类 get_var 带 ctx，
每图预计算 io/分支映射/node_meta。"
```

---

## Task 4: StpDiff/StpLinear 迁移到基类 + 跨图轮间连接

**Files:**
- Modify: `backend/app/services/analyzers/stp_diff_analyzer.py`
- Modify: `backend/app/services/analyzers/stp_linear_analyzer.py`
- Test: `backend/tests/unit/test_round_schedule_analyzer.py`

删两个 Stp 分析器里与基类重复的方法，`after_parse` 的输入/输出变量用对应轮图 ctx，新增 `link_vars_by_branch` 并在基类提供默认 `link_rounds`。

- [ ] **Step 1: 写失败测试**

```python
# backend/tests/unit/test_round_schedule_analyzer.py
"""Stp 分析器多轮函数端到端（生成 CVC 结构断言）"""
from services.analyzers.stp_diff_analyzer import StpDiffAnalyzer
from services.analyzers.stp_linear_analyzer import StpLinearAnalyzer


def _gn(nid, name, ntype, **props):
    return {"id": nid, "name": name, "type": ntype,
            "ports": {"inputs": [], "outputs": ["out"]}, "props": props}


def _edge(s, t, sp="out", tp="in"):
    return {"source": s, "sourcePort": sp, "target": t, "targetPort": tp}


def _arx_graph(tag):
    """2 分支 ARX：x=x^k, y=y, 输出(x,y)。tag 区分节点 id 避免跨图重名。"""
    return {
        "nodes": [
            _gn(f"{tag}_xin", "X0", "plain-var", mode="input", bitwidth=8),
            _gn(f"{tag}_yin", "X1", "plain-var", mode="input", bitwidth=8),
            _gn(f"{tag}_key", "K", "key-var", bitwidth=8),
            _gn(f"{tag}_xor", "XOR", "xor", bitwidth=8),
            _gn(f"{tag}_xout", "Y0", "plain-var", mode="output", bitwidth=8),
            _gn(f"{tag}_yout", "Y1", "plain-var", mode="output", bitwidth=8),
        ],
        "edges": [
            _edge(f"{tag}_xin", f"{tag}_xor"), _edge(f"{tag}_key", f"{tag}_xor", "out", "in-r"),
            _edge(f"{tag}_xor", f"{tag}_xout"), _edge(f"{tag}_yin", f"{tag}_yout"),
        ],
    }


def _basic(round_num=4):
    return {"algorithmName": "BalletLike", "blockSize": 16, "branchNum": 2,
            "roundNum": round_num, "roundFunction": "F"}


def _payload(g_a, g_b, round_num=4, last=None):
    p = {"basicParams": _basic(round_num), "roundFunction": g_a,
         "roundFunctions": [g_a, g_b], "roundCycle": [0, 1],
         "isLastRoundDifferent": last is not None,
         "mode": "auto"}
    if last is not None:
        p["lastRoundFunction"] = last
    return p


def _cvc(analyzer):
    return analyzer.parse()["cvc"]


class TestStpDiffMultiRound:
    def test_alternation_emits_both_graphs(self):
        a, b = _arx_graph("A"), _arx_graph("B")
        p = _payload(a, b, round_num=4)
        cvc = _cvc(StpDiffAnalyzer(p))
        assert "v_xor_A_xor_r1" in cvc      # 第 1 轮用图 A
        assert "v_xor_B_xor_r2" in cvc      # 第 2 轮用图 B
        assert "v_xor_A_xor_r3" in cvc      # 第 3 轮用图 A
        assert "v_xor_B_xor_r4" in cvc      # 第 4 轮用图 B

    def test_cross_round_link_by_branch(self):
        a, b = _arx_graph("A"), _arx_graph("B")
        p = _payload(a, b, round_num=2)
        cvc = _cvc(StpDiffAnalyzer(p))
        assert "ASSERT(input1_r2 = output1_r1);" in cvc
        assert "ASSERT(input2_r2 = output2_r1);" in cvc

    def test_last_round_uses_last_graph(self):
        a, b, z = _arx_graph("A"), _arx_graph("B"), _arx_graph("Z")
        p = _payload(a, b, round_num=3, last=z)
        cvc = _cvc(StpDiffAnalyzer(p))
        assert "v_xor_Z_xor_r3" in cvc

    def test_single_graph_backward_compat(self):
        a = _arx_graph("A")
        p = {"basicParams": _basic(2), "roundFunction": a, "mode": "auto"}
        cvc = _cvc(StpDiffAnalyzer(p))
        assert "v_xor_A_xor_r1" in cvc
        assert "v_xor_A_xor_r2" in cvc


class TestStpLinearMultiRound:
    def test_alternation_emits_both_graphs(self):
        a, b = _arx_graph("A"), _arx_graph("B")
        p = _payload(a, b, round_num=4)
        cvc = _cvc(StpLinearAnalyzer(p))
        assert "v_xor_A_xor_r1" in cvc
        assert "v_xor_B_xor_r2" in cvc
        assert "v_xor_A_xor_r3" in cvc
        assert "v_xor_B_xor_r4" in cvc

    def test_cross_round_link_by_branch(self):
        a, b = _arx_graph("A"), _arx_graph("B")
        p = _payload(a, b, round_num=2)
        cvc = _cvc(StpLinearAnalyzer(p))
        assert "ASSERT(input1_r2 = output1_r1);" in cvc
```

- [ ] **Step 2: 运行验证失败**

Run: `cd backend && python -m pytest tests/unit/test_round_schedule_analyzer.py -v`
Expected: FAIL（多重失败可接受：要么方法未删报冲突，要么轮间连接连到同图/错误图）。

- [ ] **Step 3: 基类新增 `link_vars_by_branch` + 默认 `link_rounds`**

在 `GraphParser.py` 追加：

```python
    def link_vars_by_branch(self, out_r: int, in_r: int) -> List[tuple]:
        """跨图按分支配对第 out_r 轮输出与第 in_r 轮输入变量名。

        命名不变量：output{b}_r{out_r} -> input{b}_r{in_r}，分支号 b 与
        每图 io 索引一致（名称数字排序），保证不同图之间按相同分支对接。
        """
        cur = self.graph_ctx[self.schedule[out_r - 1]]
        nxt = self.graph_ctx[self.schedule[in_r - 1]]
        pairs: List[tuple] = []
        for b in range(1, self.branch_num + 1):
            out_nid = cur.get('output_nodes', {}).get(b)
            in_nid = nxt.get('input_nodes', {}).get(b)
            if not out_nid or not in_nid:
                logger.warning(f"轮间连接失败: 分支 {b} 缺 input/output 节点")
                continue
            pairs.append((f"output{b}_r{out_r}", f"input{b}_r{in_r}"))
        return pairs

    def link_rounds(self, r: int):
        """默认轮间连接：ASSERT(input{b}_r{r+1} = output{b}_r{r})，供 STP 后端复用"""
        for ov, iv in self.link_vars_by_branch(r, r + 1):
            self.backend.constraints.append(f"ASSERT({iv} = {ov});")
```

注意：默认 `link_rounds` 用 `self.backend`——仅 StpDiff/StpLinear 继承；UnifiedDiff 覆盖之。

- [ ] **Step 4: 迁移 `StpDiffAnalyzer`**

在 `stp_diff_analyzer.py`：
1. **删除** `_build_io_index`、`_build_node_meta`、`get_var`、`link_rounds` 四个方法（基类已提供，逐字等价）。
2. `__init__` 里删除两行调用（基类已预计算）：

```python
        # 删除下面两行（基类 _activate_graph 已构建）：
        # self._build_io_index()
        # self._build_node_meta()
```

3. `_apply_fixed_path_constraints` 改为图感知：输入用第 1 轮图 ctx、输出用第 N 轮图 ctx。把原来的两段循环体替换为：

```python
        round1_ctx = self.graph_ctx[self.schedule[0]]
        last_ctx = self.graph_ctx[self.schedule[self.round_num - 1]]

        # 固定输入差分（第一轮输入，按第 1 轮图的分支顺序）
        for b in range(1, len(round1_ctx['input_nodes']) + 1):
            nid = round1_ctx['input_nodes'][b]
            var = f"input{b}_r1"
            self.ensure_declaration(var, self.default_width)
            self.backend.constraints.append(f"ASSERT({var} = 0hex{input_values[b - 1]});")
            logger.info(f"固定输入差分: {var} = 0hex{input_values[b - 1]}")

        # 固定输出差分（最后一轮输出，按第 N 轮图的分支顺序）
        for b in range(1, len(last_ctx['output_nodes']) + 1):
            nid = last_ctx['output_nodes'][b]
            var = f"output{b}_r{self.round_num}"
            self.ensure_declaration(var, self.default_width)
            self.backend.constraints.append(f"ASSERT({var} = 0hex{output_values[b - 1]});")
            logger.info(f"固定输出差分: {var} = 0hex{output_values[b - 1]}")
```

（保持方法顶部 `len(input_values) != len(self._input_idx)` 校验，`self._input_idx` 现在来自激活图——需改为 `len(round1_ctx['input_nodes'])` 以图感知。）

4. `_add_initial_non_zero_constraint` 改为用第 1 轮图的输入节点：

```python
    def _add_initial_non_zero_constraint(self):
        round1_ctx = self.graph_ctx[self.schedule[0]]
        input_vars = [f"input{b}_r1" for b in sorted(round1_ctx['input_nodes'])]
        if not input_vars:
            logger.warning("未找到输入节点，跳过初始非零约束")
            return
        zero_str = f"0bin{'0' * self.default_width}"
        conditions = " AND ".join([f"({v} = {zero_str})" for v in input_vars])
        self.backend.constraints.append(f"ASSERT(NOT({conditions}));")
```

- [ ] **Step 5: 迁移 `StpLinearAnalyzer`**

`stp_linear_analyzer.py` 做同样四件事：删除 `_build_io_index`/`_build_node_meta`/`get_var`/`link_rounds`；`__init__` 删两行；`_apply_fixed_path_constraints` 图感知（同 Step 4 差分版，`input_values`→掩码即可，方法与差分版仅变量名 `input_mask`/`output_mask` 不同）；`_add_initial_non_zero_constraint` 改为：

```python
    def _add_initial_non_zero_constraint(self):
        round1_ctx = self.graph_ctx[self.schedule[0]]
        input_vars = [f"input{b}_r1" for b in sorted(round1_ctx['input_nodes'])]
        if not input_vars:
            logger.warning("未找到输入节点，跳过初始非零约束")
            return
        zero_literal = f"0bin{'0' * self.default_width}"
        conditions = " OR ".join([f"({v} /= {zero_literal})" for v in input_vars])
        self.backend.constraints.append(f"ASSERT({conditions});")
```

- [ ] **Step 6: 运行验证通过**

Run: `cd backend && python -m pytest tests/unit/test_round_schedule_analyzer.py -v`
Expected: 全部 PASS

- [ ] **Step 7: 回归 + 提交**

Run: `cd backend && python -m pytest tests/unit tests/integration -q 2>&1 | tail -8`
Expected: 现有差分/线性/固定路径测试全绿（单图行为不变，`_apply_fixed_path_constraints`/`_add_initial_non_zero_constraint` 语义等价）。

```bash
git add backend/app/services/analyzers/GraphParser.py backend/app/services/analyzers/stp_diff_analyzer.py backend/app/services/analyzers/stp_linear_analyzer.py backend/tests/unit/test_round_schedule_analyzer.py
git commit -m "feat(analyzer): migrate Stp analyzers to base graph pool + cross-round link

删重复 io/node_meta/get_var/link_rounds；after_parse 的输入/输出变量
按第1/末轮图 ctx 解析；link_vars_by_branch 跨图按分支号连接。"
```

---

## Task 5: UnifiedDiffAnalyzer 跨图支持

**Files:**
- Modify: `backend/app/services/analyzers/unified_diff_analyzer.py`
- Test: `backend/tests/unit/test_round_schedule_analyzer.py`

- [ ] **Step 1: 写失败测试**

```python
# 追加到 backend/tests/unit/test_round_schedule_analyzer.py
from services.analyzers.unified_diff_analyzer import UnifiedDiffAnalyzer


class TestUnifiedDiffMultiRound:
    def test_get_var_uses_base_meta(self):
        a = _arx_graph("A")
        p = {"basicParams": _basic(1), "roundFunction": a, "mode": "auto"}
        an = UnifiedDiffAnalyzer(p)
        assert an.get_var("A_xin", 1) == "input1_r1"
        assert an.get_var("A_xor", 1) == "v_xor_A_xor_r1"

    def test_link_pairs_cross_graph(self):
        a, b = _arx_graph("A"), _arx_graph("B")
        p = _payload(a, b, round_num=2)
        an = UnifiedDiffAnalyzer(p)
        pairs = an.link_vars_by_branch(1, 2)
        assert ("output1_r1", "input1_r2") in pairs
        assert ("output2_r1", "input2_r2") in pairs
```

- [ ] **Step 2: 运行验证失败**

Run: `cd backend && python -m pytest tests/unit/test_round_schedule_analyzer.py::TestUnifiedDiffMultiRound -v`
Expected: FAIL — `get_var("A_xin",1)` 当前返回基于拓扑序的索引，且 `A_xor` 无 node_meta 概念。

- [ ] **Step 3: 迁移 `UnifiedDiffAnalyzer`**

在 `unified_diff_analyzer.py`：
1. **删除** `get_var`、`_get_input_idx`、`_get_output_idx` 三个方法（改用基类 `get_var`，分支索引规则与 Stp 一致）。
2. `link_rounds` 改为跨图配对：

```python
    def link_rounds(self, r: int):
        """轮间连接：跨图按分支配对，交给约束构建器"""
        pairs = self.link_vars_by_branch(r, r + 1)
        if not pairs:
            logger.warning(f"轮间连接为空: round {r} -> {r + 1}")
            return
        output_vars = [ov for ov, _ in pairs]
        input_vars = [iv for _, iv in pairs]
        self.builder.link_rounds(r, output_vars, input_vars)
```

3. `after_parse` 里 `_add_initial_nonzero` 的输入收集改用第 1 轮图 ctx：

```python
        round1_ctx = self.graph_ctx[self.schedule[0]]
        input_vars = [f"input{b}_r1" for b in sorted(round1_ctx['input_nodes'])]
        self.builder.add_initial_nonzero_constraint(input_vars)
```

（原实现遍历 `order` 找 plain-var 输入，替换为统一分支规则。）

- [ ] **Step 4: 运行验证通过**

Run: `cd backend && python -m pytest tests/unit/test_round_schedule_analyzer.py -v`
Expected: 全部 PASS

- [ ] **Step 5: 提交**

```bash
git add backend/app/services/analyzers/unified_diff_analyzer.py backend/tests/unit/test_round_schedule_analyzer.py
git commit -m "feat(analyzer): unified diff cross-graph support via base branch maps

get_var 走基类（统一分支索引），link_rounds 用 link_vars_by_branch。"
```

---

## Task 6: 跨图结构一致性校验

**Files:**
- Modify: `backend/app/services/analyzers/GraphParser.py`
- Test: `backend/tests/unit/test_round_schedule_parser.py`

- [ ] **Step 1: 写失败测试**

```python
# 追加到 backend/tests/unit/test_round_schedule_parser.py
import pytest


class TestStructuralValidation:
    def test_branch_count_mismatch_raises(self):
        g2 = {"nodes": [_gn("a0", "X0", "plain-var", mode="input", bitwidth=8),
                        _gn("a1", "Y0", "plain-var", mode="output", bitwidth=8)],
              "edges": [{"source": "X0", "target": "Y0", "sourcePort": "out", "targetPort": "in"}]}
        g4 = {"nodes": [_gn("b0", "X0", "plain-var", mode="input", bitwidth=8),
                        _gn("b1", "X1", "plain-var", mode="input", bitwidth=8),
                        _gn("b2", "X2", "plain-var", mode="input", bitwidth=8),
                        _gn("b3", "X3", "plain-var", mode="input", bitwidth=8),
                        _gn("b4", "Y0", "plain-var", mode="output", bitwidth=8),
                        _gn("b5", "Y1", "plain-var", mode="output", bitwidth=8),
                        _gn("b6", "Y2", "plain-var", mode="output", bitwidth=8),
                        _gn("b7", "Y3", "plain-var", mode="output", bitwidth=8)],
              "edges": []}
        p = _payload(g2, [], round_num=2,
                     roundFunctions=[g2, g4], roundCycle=[0, 1])
        with pytest.raises(ValueError, match="分支"):
            _DummyParser(p)
```

- [ ] **Step 2: 运行验证失败**

Run: `cd backend && python -m pytest tests/unit/test_round_schedule_parser.py::TestStructuralValidation -v`
Expected: FAIL — 当前不抛错。

- [ ] **Step 3: 在 `_build_schedule` 之后加一致性校验**

`__init__` 中构建完 `graph_ctx` 后、`_activate_graph` 前插入：

```python
        # 跨图结构一致性（设计文档 5.2 节）：全部分支数/宽度一致
        self._validate_graph_consistency()
```

实现：

```python
    def _validate_graph_consistency(self) -> None:
        """所有轮函数图输入/输出分支数必须 = branchNum，分支宽度一致。"""
        if len(self.graph_ctx) <= 1:
            return
        ref_in = len(self.graph_ctx[0]['input_nodes'])
        ref_out = len(self.graph_ctx[0]['output_nodes'])
        ref_bw = self._graph_branch_width(self.graph_ctx[0])
        for i, ctx in enumerate(self.graph_ctx[1:], start=1):
            if len(ctx['input_nodes']) != ref_in or len(ctx['output_nodes']) != ref_out:
                raise ValueError(
                    f"轮函数图 {i} 分支数与第 0 图不一致: "
                    f"{len(ctx['input_nodes'])}进/{len(ctx['output_nodes'])}出 vs "
                    f"{ref_in}进/{ref_out}出（branchNum={self.branch_num}）")
            bw = self._graph_branch_width(ctx)
            if bw != ref_bw:
                raise ValueError(f"轮函数图 {i} 分支宽度 {bw} 与第 0 图 {ref_bw} 不一致")

    def _graph_branch_width(self, ctx: Dict[str, Any]) -> Optional[int]:
        """图分支宽度：取输入 plain-var 的 bitwidth（兼容 dict 与 Pydantic 模型节点）"""
        widths = set()
        for b in sorted(ctx['input_nodes']):
            nid = ctx['input_nodes'][b]
            props = self._extract(ctx['nodes'][nid], 'props', {})
            if hasattr(props, 'model_dump'):
                props = props.model_dump()
            widths.add(int(props.get('bitwidth', self.default_width)))
        return next(iter(widths)) if widths else self.default_width
```

- [ ] **Step 4: 运行验证通过**

Run: `cd backend && python -m pytest tests/unit/test_round_schedule_parser.py -v`
Expected: 全部 PASS

- [ ] **Step 5: 提交**

```bash
git add backend/app/services/analyzers/GraphParser.py backend/tests/unit/test_round_schedule_parser.py
git commit -m "feat(parser): validate cross-graph branch/width consistency"
```

---

## Task 7: 前端转换器 + 调度 store

**Files:**
- Create: `frontend/src/utils/libraryGraphConverter.ts`
- Create: `frontend/src/stores/useRoundScheduleStore.ts`
- Test: `frontend/src/utils/libraryGraphConverter.test.ts`
- Test: `frontend/src/stores/useRoundScheduleStore.test.ts`

- [ ] **Step 1: 写失败测试（转换器）**

```ts
// frontend/src/utils/libraryGraphConverter.test.ts
import { describe, it, expect } from 'vitest'
import { libraryGraphToAnalysisGraph } from './libraryGraphConverter'

describe('libraryGraphToAnalysisGraph', () => {
  const canonical = {
    version: 1 as const,
    nodes: [
      { id: 'in0', name: 'X0', type: 'plain-var', x: 0, y: 0,
        props: { mode: 'input', bitwidth: 8 } },
      { id: 'xor0', name: 'XOR', type: 'xor', x: 100, y: 0, props: { bitwidth: 8 } },
      { id: 'out0', name: 'Y0', type: 'plain-var', x: 200, y: 0,
        props: { mode: 'output', bitwidth: 8 } },
    ],
    edges: [
      { source: 'in0', sourcePort: 'out', target: 'xor0', targetPort: 'in-l' },
      { source: 'xor0', sourcePort: 'out', target: 'out0', targetPort: 'in' },
    ],
  }

  it('derives ports from type/props and names edges by node name', () => {
    const g = libraryGraphToAnalysisGraph(canonical)
    expect(g.nodes.find(n => n.id === 'in0')?.ports).toEqual({ inputs: [], outputs: ['out'] })
    expect(g.nodes.find(n => n.id === 'xor0')?.ports).toEqual({ inputs: ['in-l', 'in-r'], outputs: ['out'] })
    expect(g.nodes.find(n => n.id === 'out0')?.ports).toEqual({ inputs: ['in'], outputs: [] })
    expect(g.edges[0]).toEqual({ source: 'X0', source_port: 'out', target: 'XOR', target_port: 'in-l' })
    expect(g.edges[1]).toEqual({ source: 'XOR', source_port: 'out', target: 'Y0', target_port: 'in' })
  })

  it('drops edges referencing unknown nodes', () => {
    const g = libraryGraphToAnalysisGraph({
      version: 1,
      nodes: [canonical.nodes[0]],
      edges: [{ source: 'ghost', sourcePort: 'out', target: 'in0', targetPort: 'in' }],
    })
    expect(g.edges).toEqual([])
  })
})
```

- [ ] **Step 2: 运行验证失败**

Run: `cd frontend && npx vitest run src/utils/libraryGraphConverter.test.ts`
Expected: FAIL — 模块不存在。

- [ ] **Step 3: 实现转换器**

```ts
// frontend/src/utils/libraryGraphConverter.ts
import type { CanonicalRoundFunction } from '@/types/roundfunc'
import { generatePorts } from '@/composables/portResolver'

export interface AnalysisGraphNode {
  id: string
  name: string
  type: string
  ports: { inputs: string[]; outputs: string[] }
  props: Record<string, any>
}

export interface AnalysisGraphEdge {
  source: string
  source_port?: string
  target: string
  target_port?: string
}

export interface AnalysisGraph {
  nodes: AnalysisGraphNode[]
  edges: AnalysisGraphEdge[]
}

/**
 * 库条目规范图（按 ID，渲染格式）→ 分析导出图（按名称，端口/边形状与
 * useExportGraph.exportGraph 一致），供 CipherRequest.roundFunctions 嵌入。
 */
export function libraryGraphToAnalysisGraph(
  canonical: CanonicalRoundFunction,
): AnalysisGraph {
  const nameById: Record<string, string> = {}
  const nodes: AnalysisGraphNode[] = canonical.nodes.map((n) => {
    nameById[n.id] = n.name
    const ports = generatePorts({ type: n.type, data: { props: n.props } })
    return {
      id: n.id,
      name: n.name,
      type: n.type,
      ports: { inputs: ports.inputs, outputs: ports.outputs },
      props: { ...n.props },
    }
  })
  const edges = canonical.edges
    .filter((e) => nameById[e.source] && nameById[e.target])
    .map((e) => ({
      source: nameById[e.source],
      source_port: e.sourcePort,
      target: nameById[e.target],
      target_port: e.targetPort,
    }))
  return { nodes, edges }
}
```

- [ ] **Step 4: 写失败测试（store）**

```ts
// frontend/src/stores/useRoundScheduleStore.test.ts
import { describe, it, expect, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useRoundScheduleStore } from './useRoundScheduleStore'

const entry = {
  id: 'e1', name: '偶数轮', branchNum: 2, bitwidth: 8, tags: [],
  isPreset: false, source: 'custom' as const,
  graph: { version: 1 as const, nodes: [], edges: [] },
}

describe('useRoundScheduleStore', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('adds/removes slots', () => {
    const s = useRoundScheduleStore()
    s.addSlot()
    s.addSlot()
    expect(s.slots.length).toBe(2)
    s.removeSlot(0)
    expect(s.slots.length).toBe(1)
  })

  it('snapshots entry graph on selection (deep copy)', () => {
    const s = useRoundScheduleStore()
    s.setSlotEntry(0, entry)
    expect(s.slots[0].name).toBe('偶数轮')
    expect(s.slots[0].graph).not.toBe(entry.graph)
    expect(s.slots[0].entryId).toBe('e1')
    entry.graph.nodes.push({ id: 'x', name: 'X', type: 'xor', x: 0, y: 0, props: {} })
    expect(s.slots[0].graph.nodes.length).toBe(0)
  })

  it('toggles last round', () => {
    const s = useRoundScheduleStore()
    s.setLastRoundEntry(entry)
    expect(s.lastRound?.name).toBe('偶数轮')
    s.clearLastRound()
    expect(s.lastRound).toBeNull()
    expect(s.useLastRound).toBe(false)
  })
})
```

- [ ] **Step 5: 实现 store**

```ts
// frontend/src/stores/useRoundScheduleStore.ts
import { ref } from 'vue'
import { defineStore } from 'pinia'
import type { CanonicalRoundFunction, RoundFunctionEntry } from '@/types/roundfunc'

export interface ScheduleSlot {
  name: string
  source: 'canvas' | 'library'
  entryId?: string
  graph?: CanonicalRoundFunction
}

function snapshotGraph(graph: CanonicalRoundFunction): CanonicalRoundFunction {
  return JSON.parse(JSON.stringify(graph))
}

export const useRoundScheduleStore = defineStore('roundSchedule', () => {
  const enabled = ref(false)
  const slots = ref<ScheduleSlot[]>([])
  const useLastRound = ref(false)
  const lastRound = ref<ScheduleSlot | null>(null)

  function addSlot(): void {
    slots.value.push({ name: '当前画布', source: 'canvas' })
  }
  function removeSlot(index: number): void {
    slots.value.splice(index, 1)
  }
  function setSlotEntry(index: number, entry: RoundFunctionEntry): void {
    slots.value[index] = {
      name: entry.name,
      source: 'library',
      entryId: entry.id,
      graph: snapshotGraph(entry.graph),
    }
  }
  function setSlotCanvas(index: number): void {
    slots.value[index] = { name: '当前画布', source: 'canvas' }
  }
  function setLastRoundEntry(entry: RoundFunctionEntry): void {
    useLastRound.value = true
    lastRound.value = {
      name: entry.name,
      source: 'library',
      entryId: entry.id,
      graph: snapshotGraph(entry.graph),
    }
  }
  function clearLastRound(): void {
    useLastRound.value = false
    lastRound.value = null
  }
  function reset(): void {
    enabled.value = false
    slots.value = []
    useLastRound.value = false
    lastRound.value = null
  }

  return {
    enabled, slots, useLastRound, lastRound,
    addSlot, removeSlot, setSlotEntry, setSlotCanvas,
    setLastRoundEntry, clearLastRound, reset,
  }
})
```

- [ ] **Step 6: 运行验证通过**

Run: `cd frontend && npx vitest run src/utils/libraryGraphConverter.test.ts src/stores/useRoundScheduleStore.test.ts`
Expected: 全部 PASS

- [ ] **Step 7: 提交**

```bash
git add frontend/src/utils/libraryGraphConverter.ts frontend/src/stores/useRoundScheduleStore.ts frontend/src/utils/libraryGraphConverter.test.ts frontend/src/stores/useRoundScheduleStore.test.ts
git commit -m "feat(frontend): library-graph converter + round schedule store"
```

---

## Task 8: 导出集成（可测纯函数 + useExportGraph 接线）

**Files:**
- Create: `frontend/src/composables/roundScheduleExport.ts`
- Modify: `frontend/src/composables/useExportGraph.ts`
- Test: `frontend/src/composables/roundScheduleExport.test.ts`

- [ ] **Step 1: 写失败测试**

```ts
// frontend/src/composables/roundScheduleExport.test.ts
import { describe, it, expect } from 'vitest'
import { expandRoundSchedule } from './roundScheduleExport'
import type { ScheduleSlot } from '@/stores/useRoundScheduleStore'

const slot: ScheduleSlot = { name: 'A', source: 'library', graph: { version: 1, nodes: [], edges: [] } }

describe('expandRoundSchedule', () => {
  it('returns null for empty slots', () => {
    expect(expandRoundSchedule([], false, null, () => null)).toBeNull()
  })

  it('expands cycle + last round', () => {
    const r = expandRoundSchedule([slot], true, { ...slot, name: '末轮' }, (s) =>
      s.name === '末轮' ? 'graphZ' as any : 'graphA' as any,
    )!
    expect(r.roundFunctions).toEqual(['graphA'])
    expect(r.roundCycle).toEqual([0])
    expect(r.isLastRoundDifferent).toBe(true)
    expect(r.lastRoundFunction).toBe('graphZ')
  })

  it('returns null when a slot conversion fails', () => {
    const bad: ScheduleSlot = { name: '坏', source: 'canvas' }
    expect(expandRoundSchedule([bad], false, null, () => null)).toBeNull()
  })
})
```

- [ ] **Step 2: 运行验证失败**

Run: `cd frontend && npx vitest run src/composables/roundScheduleExport.test.ts`
Expected: FAIL — 模块不存在。

- [ ] **Step 3: 实现纯函数**

```ts
// frontend/src/composables/roundScheduleExport.ts
import type { AnalysisGraph } from '@/utils/libraryGraphConverter'
import type { ScheduleSlot } from '@/stores/useRoundScheduleStore'

export interface RoundSchedulePayload {
  roundFunctions: AnalysisGraph[]
  roundCycle: number[]
  isLastRoundDifferent: boolean
  lastRoundFunction: AnalysisGraph | null
}

/**
 * 把调度槽位展开为 CipherRequest 的 roundFunctions/roundCycle/末轮字段。
 * toGraph 把单个槽位转成分析图（画布走现有导出、库条目走转换器）。
 * 任一槽位转换失败 → 返回 null（调用方阻断导出）。
 */
export function expandRoundSchedule(
  slots: ScheduleSlot[],
  useLastRound: boolean,
  lastRound: ScheduleSlot | null,
  toGraph: (slot: ScheduleSlot) => AnalysisGraph | null,
): RoundSchedulePayload | null {
  if (!slots.length) return null

  const roundFunctions = slots.map((s) => toGraph(s))
  if (roundFunctions.some((g) => !g)) return null
  const roundCycle = slots.map((_, i) => i)

  let isLastRoundDifferent = false
  let lastRoundFunction: AnalysisGraph | null = null
  if (useLastRound && lastRound) {
    const g = toGraph(lastRound)
    if (!g) return null
    isLastRoundDifferent = true
    lastRoundFunction = g
  }

  return {
    roundFunctions: roundFunctions as AnalysisGraph[],
    roundCycle,
    isLastRoundDifferent,
    lastRoundFunction,
  }
}
```

- [ ] **Step 4: 接线 `useExportGraph`**

在 `useExportGraph.ts`：
1. 顶部导入：

```ts
import { useRoundScheduleStore } from '@/stores/useRoundScheduleStore'
import { libraryGraphToAnalysisGraph } from '@/utils/libraryGraphConverter'
import { expandRoundSchedule } from './roundScheduleExport'
```

2. 在 `exportGraph()` 返回前构造调度载荷。把当前 `roundFunction`（画布导出）抽成一个局部 `canvasGraph`，然后：

```ts
        const schedule = useRoundScheduleStore()

        const roundFunction = { nodes, edges }   // 现有画布导出

        let roundFunctions: ReturnType<typeof libraryGraphToAnalysisGraph>[] | undefined
        let roundCycle: number[] | undefined
        let isLastRoundDifferent = false
        let lastRoundFunction: ReturnType<typeof libraryGraphToAnalysisGraph> | null = null

        if (schedule.enabled && schedule.slots.length) {
          const expanded = expandRoundSchedule(
            schedule.slots,
            schedule.useLastRound,
            schedule.lastRound,
            (s) => {
              if (s.source === 'canvas') return roundFunction
              return s.graph ? libraryGraphToAnalysisGraph(s.graph) : null
            },
          )
          if (!expanded) {
            ElMessage.error('轮函数调度导出失败：请检查每个槽位是否已选择轮函数')
            return null
          }
          roundFunctions = expanded.roundFunctions
          roundCycle = expanded.roundCycle
          isLastRoundDifferent = expanded.isLastRoundDifferent
          lastRoundFunction = expanded.lastRoundFunction
        }

        return {
          basicParams: { /* 不变 */ },
          roundFunction,
          ...(roundFunctions !== undefined ? { roundFunctions, roundCycle } : {}),
          isLastRoundDifferent,
          ...(lastRoundFunction ? { lastRoundFunction } : {}),
          mode: 'auto',
          modeParams: { /* 不变 */ },
        }
```

注意：`roundFunction` 字段始终保留（后端必填），调度存在时后端用 `roundFunctions`。`GraphData` 接口需在 `frontend/src/composables/useExportGraph.ts` 里扩展 `roundFunctions?`/`roundCycle?`/`lastRoundFunction?`。

- [ ] **Step 5: 运行验证通过**

Run: `cd frontend && npx vitest run src/composables/roundScheduleExport.test.ts src/utils/libraryGraphConverter.test.ts src/stores/useRoundScheduleStore.test.ts`
Expected: 全部 PASS

- [ ] **Step 6: 前端全量测试回归**

Run: `cd frontend && npx vitest run 2>&1 | tail -10`
Expected: 现有测试全绿。

- [ ] **Step 7: 提交**

```bash
git add frontend/src/composables/roundScheduleExport.ts frontend/src/composables/useExportGraph.ts frontend/src/composables/roundScheduleExport.test.ts
git commit -m "feat(frontend): expand round schedule into analysis payload"
```

---

## Task 9: 调度编辑器 UI

**Files:**
- Create: `frontend/src/components/analysis/RoundScheduleEditor.vue`
- Modify: 轮函数库所在面板（把编辑器挂进去）

- [ ] **Step 1: 创建编辑器组件**

```vue
<!-- frontend/src/components/analysis/RoundScheduleEditor.vue -->
<template>
  <div class="round-schedule-editor" data-testid="round-schedule-editor">
    <el-divider content-position="left">轮函数调度</el-divider>

    <el-switch v-model="schedule.enabled" active-text="启用多轮函数" />

    <template v-if="schedule.enabled">
      <div
        v-for="(slot, i) in schedule.slots"
        :key="i"
        class="schedule-slot"
      >
        <el-select
          :model-value="slot.entryId || '__canvas__'"
          placeholder="选择轮函数"
          style="width: 220px"
          @update:model-value="onSlotChange(i, $event)"
        >
          <el-option label="当前画布" value="__canvas__" />
          <el-option
            v-for="e in library.entries"
            :key="e.id"
            :label="e.name"
            :value="e.id"
          />
        </el-select>
        <el-button size="small" @click="schedule.removeSlot(i)">✕</el-button>
      </div>
      <el-button size="small" @click="schedule.addSlot()">＋ 周期槽</el-button>

      <div class="schedule-last-round">
        <el-switch v-model="schedule.useLastRound" active-text="末轮不同" />
        <el-select
          v-if="schedule.useLastRound"
          :model-value="schedule.lastRound?.entryId || ''"
          placeholder="选择末轮轮函数"
          style="width: 220px"
          @update:model-value="onLastRoundChange"
        >
          <el-option
            v-for="e in library.entries"
            :key="e.id"
            :label="e.name"
            :value="e.id"
          />
        </el-select>
      </div>

      <div class="schedule-preview">
        <el-tag v-for="pv in preview" :key="pv.round" size="small" class="preview-tag">
          第{{ pv.round }}轮→{{ pv.name }}
        </el-tag>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { ElMessage } from 'element-plus'
import { useRoundScheduleStore } from '@/stores/useRoundScheduleStore'
import { useRoundFunctionStore } from '@/stores/useRoundFunctionStore'
import { useProjectStore } from '@/stores/useProjectStore'
import type { RoundFunctionEntry } from '@/types/roundfunc'

const schedule = useRoundScheduleStore()
const library = useRoundFunctionStore()
const project = useProjectStore()

const preview = computed(() => {
  const roundNum = project.config.roundNum || 1
  const result: { round: number; name: string }[] = []
  for (let r = 1; r <= roundNum; r++) {
    if (schedule.useLastRound && r === roundNum && schedule.lastRound) {
      result.push({ round: r, name: schedule.lastRound.name })
    } else if (schedule.slots.length) {
      const slot = schedule.slots[(r - 1) % schedule.slots.length]
      result.push({ round: r, name: slot.name })
    }
  }
  return result
})

function onSlotChange(i: number, val: string): void {
  if (val === '__canvas__') schedule.setSlotCanvas(i)
  else {
    const e = library.entries.find((x: RoundFunctionEntry) => x.id === val)
    if (e) schedule.setSlotEntry(i, e)
  }
}

function onLastRoundChange(val: string): void {
  const e = library.entries.find((x: RoundFunctionEntry) => x.id === val)
  if (e) schedule.setLastRoundEntry(e)
  else ElMessage.warning('请选择末轮轮函数')
}
</script>
```

- [ ] **Step 2: 挂到轮函数库面板**

找到轮函数库 UI 所在组件（`PropertyPanel` 里的轮函数库区域），在其内部 `<RoundScheduleEditor />` 上方补充：

```vue
<RoundScheduleEditor />
```

并在该组件 `<script setup>` 里 `import RoundScheduleEditor from '@/components/analysis/RoundScheduleEditor.vue'`。

- [ ] **Step 3: 手动冒烟验证**

1. `cd backend && uvicorn app.main:app --reload`（或项目惯用启动方式）启动后端。
2. `cd frontend && npm run dev` 启动前端。
3. 轮函数库面板 → 启用"多轮函数" → 加两个周期槽，分别选"偶数轮"、"奇数轮"库条目 → 打开"末轮不同"选末轮条目 → 预览表显示按 roundNum 循环。
4. 发起一次差分分析，确认后端收到 `roundFunctions`/`roundCycle`/`lastRoundFunction` 且生成 CVC 无报错。

- [ ] **Step 4: 提交**

```bash
git add frontend/src/components/analysis/RoundScheduleEditor.vue
git commit -m "feat(frontend): round schedule editor UI in round function panel"
```

---

## Self-Review 检查

**规格覆盖：**
- 数据模型（roundFunctions/roundCycle/末轮）→ Task 1
- 分析器图池/调度/激活/跨图连接 → Task 3, 4
- 统一差分 → Task 5
- 结构一致性校验 → Task 6
- 前端转换器/调度 store/编辑器/导出 → Task 7, 8, 9
- 测试（调度语义/图池跨轮/E2E/BALLET 式/回归看门）→ Task 1 单测、Task 3-6 E2E、Task 6 校验、全任务回归步骤

**已知风险与缓解：**
- `_apply_fixed_path_constraints`/`_add_initial_non_zero_constraint` 改为图感知后语义必须等价于单图情形——Task 4 Step 7 回归覆盖（现有固定路径测试）。
- `vm.build_variable_pool` 仍基于第 1 轮图构建（声明由 `ensure_declaration` 权威兜底）——单图回归验证不引入重复声明问题。
- UnifiedDiff 分支索引改为基类规则（名称数字排序），与 Stp 统一——Task 5 单测覆盖。

**类型一致性：**
- 变量命名不变量 `input{b}_r{r}`/`output{b}_r{r}` 贯穿 Task 3/4/5（`link_vars_by_branch`、`get_var`、`_add_initial_non_zero_constraint` 全部一致）。
- 前端 `AnalysisGraph` 类型贯穿 Task 7/8（`libraryGraphToAnalysisGraph` → `expandRoundSchedule` → `useExportGraph`）。
