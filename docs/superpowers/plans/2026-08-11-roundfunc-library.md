# 轮函数库与 Capture 再现修复 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 升级现有快照功能为后端持久化的轮函数库（内置 SPN/ARX 预设 + 用户自定义 + 元数据 + 标签），并用统一图数据格式重写 Capture 的保存/恢复，修复再现时的位置/连线问题。

**Architecture:** 定义唯一的规范轮函数图格式 `RoundFunctionGraph`（节点带位置/props、边按 ID+端口对接），分析导出、快照、轮函数库三处共用。后端新增 `roundfunc` 服务（本地 JSON 文件原子持久化 + 预设种子 + CRUD/migrate API）。前端新增统一导出/渲染 composable，作为"库加载"和"快照恢复"的唯一渲染入口，并升级 PropertyPanel 为轮函数库 UI。

**Tech Stack:** FastAPI + Pydantic（后端）、Vue 3 + Pinia + AntV X6 + Element Plus + Vitest（前端）。

---

## 文件结构

```
后端（新增）
  backend/app/schemas/roundfunc_schema.py        规范图 + 库条目 + API 模型
  backend/app/services/roundfunc/__init__.py
  backend/app/services/roundfunc/presets.py      内置预设模板（AES/PRESENT/SPECK/SIMON/CHAM）
  backend/app/services/roundfunc/library.py      LibraryStore：JSON 持久化 + 种子 + CRUD + migrate
  backend/app/api/roundfunc_router.py            REST API
  backend/tests/unit/test_roundfunc_schema.py
  backend/tests/unit/test_roundfunc_presets.py
  backend/tests/unit/test_roundfunc_library.py
  backend/tests/unit/test_roundfunc_api.py

后端（修改）
  backend/app/api/main_router.py                 include roundfunc_router
  .gitignore                                     忽略 backend/app/data/roundfunc_library.json

前端（新增）
  frontend/src/types/roundfunc.ts                类型定义
  frontend/src/utils/roundfuncGraph.ts           纯函数：元数据推断 + 旧快照迁移转换
  frontend/src/api/roundfunc.ts                  API 封装
  frontend/src/composables/useRoundFunctionGraph.ts  统一导出/渲染（X6 依赖）
  frontend/src/stores/useRoundFunctionStore.ts   库 Pinia store
  frontend/src/components/roundfunc/RoundFunctionSaveDialog.vue  保存/编辑弹窗
  frontend/src/utils/roundfuncGraph.test.ts      纯函数测试
  frontend/src/stores/useRoundFunctionStore.test.ts  store 测试

前端（修改）
  frontend/src/composables/useSnapshotActions.ts 改用规范格式 + 统一渲染器
  frontend/src/layout/canvas/PropertyPanel.vue   Workspace Mappings → 轮函数库 UI
  frontend/src/stores/useSnapshotStore.ts        迁移后删除
```

---

## Task 1: 后端 Schema 模型

**Files:**
- Create: `backend/app/schemas/roundfunc_schema.py`
- Test: `backend/tests/unit/test_roundfunc_schema.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/unit/test_roundfunc_schema.py`：

```python
"""
roundfunc Schema 单元测试
"""
import pytest
from pydantic import ValidationError


def test_roundfunc_graph_valid():
    from app.schemas.roundfunc_schema import RoundFunctionGraph

    graph = RoundFunctionGraph(
        version=1,
        nodes=[{
            "id": "n1", "name": "XOR_1", "type": "xor",
            "x": 10, "y": 20,
            "props": {"bitwidth": 8},
        }],
        edges=[{
            "source": "n1", "sourcePort": "out",
            "target": "n2", "targetPort": "in",
        }],
    )
    assert graph.version == 1
    assert graph.nodes[0].id == "n1"
    assert graph.edges[0].source == "n1"


def test_roundfunc_graph_invalid_version():
    from app.schemas.roundfunc_schema import RoundFunctionGraph

    with pytest.raises(ValidationError):
        RoundFunctionGraph(
            version=99,
            nodes=[],
            edges=[],
        )


def test_roundfunc_entry_valid():
    from app.schemas.roundfunc_schema import RoundFunctionEntry

    entry = RoundFunctionEntry(
        id="uuid-1",
        name="AES Round",
        branch_num=4,
        bitwidth=8,
        tags=["SPN", "AES"],
        is_preset=False,
        source="custom",
        graph={"version": 1, "nodes": [], "edges": []},
    )
    assert entry.branch_num == 4
    assert entry.tags == ["SPN", "AES"]


def test_roundfunc_entry_invalid_source():
    from app.schemas.roundfunc_schema import RoundFunctionEntry

    with pytest.raises(ValidationError):
        RoundFunctionEntry(
            id="uuid-1", name="x", branch_num=2, bitwidth=32,
            tags=[], is_preset=False, source="unknown",
            graph={"version": 1, "nodes": [], "edges": []},
        )
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && python -m pytest tests/unit/test_roundfunc_schema.py -v`
Expected: FAIL（`ModuleNotFoundError: No module named 'app.schemas.roundfunc_schema'`）

- [ ] **Step 3: 写实现**

创建 `backend/app/schemas/roundfunc_schema.py`：

```python
"""
roundfunc API 请求和响应模型
"""
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class RoundFunctionNode(BaseModel):
    """规范图节点"""
    id: str = Field(..., description="节点 ID")
    name: str = Field(default="", description="显示名")
    type: str = Field(..., description="节点类型")
    x: float = Field(default=0, description="横坐标")
    y: float = Field(default=0, description="纵坐标")
    props: Dict[str, Any] = Field(default_factory=dict, description="业务数据")


class RoundFunctionEdge(BaseModel):
    """规范图边"""
    source: str = Field(..., description="源节点 ID")
    sourcePort: str = Field(default="out", description="源端口")
    target: str = Field(..., description="目标节点 ID")
    targetPort: str = Field(default="in", description="目标端口")


class RoundFunctionGraph(BaseModel):
    """规范轮函数图格式"""
    version: int = Field(default=1, description="格式版本")
    nodes: List[RoundFunctionNode] = Field(default_factory=list, description="节点列表")
    edges: List[RoundFunctionEdge] = Field(default_factory=list, description="边列表")

    @field_validator("version")
    @classmethod
    def _validate_version(cls, v: int) -> int:
        if v != 1:
            raise ValueError(f"不支持的格式版本: {v}（当前仅支持 1）")
        return v


class RoundFunctionEntry(BaseModel):
    """轮函数库条目"""
    id: str = Field(..., description="唯一标识")
    name: str = Field(..., description="名称（允许重复）")
    branch_num: int = Field(0, description="分支数")
    bitwidth: int = Field(0, description="比特数")
    tags: List[str] = Field(default_factory=list, description="标签")
    is_preset: bool = Field(False, description="是否内置预设")
    source: Literal["preset", "custom", "migrated"] = Field("custom", description="来源")
    graph: RoundFunctionGraph = Field(..., description="规范轮函数图")
    created_at: Optional[str] = Field(None, description="创建时间 ISO")
    updated_at: Optional[str] = Field(None, description="更新时间 ISO")


class RoundFunctionCreateRequest(BaseModel):
    """新建条目请求（不含 id/时间戳，后端生成）"""
    name: str = Field(..., min_length=1, max_length=100)
    branch_num: int = Field(0)
    bitwidth: int = Field(0)
    tags: List[str] = Field(default_factory=list)
    source: Literal["preset", "custom", "migrated"] = Field("custom")
    graph: RoundFunctionGraph


class RoundFunctionUpdateRequest(BaseModel):
    """更新条目请求（所有字段可选）"""
    name: Optional[str] = Field(None)
    branch_num: Optional[int] = Field(None)
    bitwidth: Optional[int] = Field(None)
    tags: Optional[List[str]] = Field(None)
    graph: Optional[RoundFunctionGraph] = Field(None)


class RoundFunctionListResponse(BaseModel):
    """列表响应"""
    entries: List[RoundFunctionEntry]


class RoundFunctionDetailResponse(BaseModel):
    """详情响应"""
    entry: RoundFunctionEntry


class RoundFunctionMigrateRequest(BaseModel):
    """批量迁入请求"""
    entries: List[Dict[str, Any]] = Field(..., description="旧快照转换后的条目载荷（含 graph）")


class RoundFunctionMigrateResponse(BaseModel):
    """批量迁入响应"""
    migrated_ids: List[str] = Field(default_factory=list)
    skipped: int = Field(0)
```

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && python -m pytest tests/unit/test_roundfunc_schema.py -v`
Expected: PASS（4 tests passed）

- [ ] **Step 5: 提交**

```bash
git add backend/app/schemas/roundfunc_schema.py backend/tests/unit/test_roundfunc_schema.py
git commit -m "feat(backend): add roundfunc schema models"
```

---

## Task 2: 后端预设模板

**Files:**
- Create: `backend/app/services/roundfunc/__init__.py`
- Create: `backend/app/services/roundfunc/presets.py`
- Test: `backend/tests/unit/test_roundfunc_presets.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/unit/test_roundfunc_presets.py`：

```python
"""
roundfunc 预设模板测试
"""
import pytest


def _assert_valid_graph(graph):
    assert graph["version"] == 1
    assert len(graph["nodes"]) > 0
    assert len(graph["edges"]) > 0
    ids = {n["id"] for n in graph["nodes"]}
    assert len(ids) == len(graph["nodes"]), "节点 id 必须唯一"
    # 边引用的节点必须存在
    for e in graph["edges"]:
        assert e["source"] in ids, f"边起点不存在: {e['source']}"
        assert e["target"] in ids, f"边终点不存在: {e['target']}"


def test_presets_have_expected_entries():
    from app.services.roundfunc.presets import get_preset_entries

    entries = get_preset_entries()
    names = {e["name"] for e in entries}
    assert {"AES", "PRESENT", "SPECK", "SIMON", "CHAM"} <= names
    for e in entries:
        assert e["is_preset"] is True
        assert e["source"] == "preset"
        assert e["branch_num"] > 0
        assert e["bitwidth"] > 0
        assert e["tags"], "预设必须带标签"
        _assert_valid_graph(e["graph"])


def test_each_preset_graph_has_inputs_and_outputs():
    from app.services.roundfunc.presets import get_preset_entries

    for e in get_preset_entries():
        types = [n["type"] for n in e["graph"]["nodes"]]
        assert "plain-var" in types, f"{e['name']} 缺少 plain-var 节点"
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && python -m pytest tests/unit/test_roundfunc_presets.py -v`
Expected: FAIL（ModuleNotFoundError）

- [ ] **Step 3: 写实现**

创建 `backend/app/services/roundfunc/__init__.py`（空文件）。

创建 `backend/app/services/roundfunc/presets.py`。内置五个常用轮函数模板。用小工具函数生成节点/边字典，避免重复：

```python
"""
内置轮函数预设模板

每个模板是一条完整的规范图数据（RoundFunctionGraph）+ 元数据 + 标签。
预设只读"数据"，可编辑/删除的是存储在库中的副本；模板本体仅在种子时被写入。
"""
from typing import Any, Dict, List


def _n(nid: str, name: str, type_: str, x: int, y: int, **props: Any) -> Dict[str, Any]:
    """构造节点字典"""
    return {"id": nid, "name": name, "type": type_, "x": x, "y": y, "props": props}


def _e(src: str, sp: str, tgt: str, tp: str) -> Dict[str, str]:
    """构造边字典"""
    return {"source": src, "sourcePort": sp, "target": tgt, "targetPort": tp}


def _entry(name: str, branch_num: int, bitwidth: int, tags: List[str],
           graph: Dict[str, Any]) -> Dict[str, Any]:
    """构造库条目（不含 id/时间戳，种子时由 LibraryStore 生成）"""
    return {
        "name": name,
        "branch_num": branch_num,
        "bitwidth": bitwidth,
        "tags": tags,
        "is_preset": True,
        "source": "preset",
        "graph": graph,
    }


def _speck_round(bitwidth: int = 32) -> Dict[str, Any]:
    """SPECK 风格 2 分支 ARX 轮：x=(x<<<8 + y)^k, y=(y<<<3)^x"""
    bw = bitwidth
    nodes = [
        _n("in_x", "X", "plain-var", 60, 40, bitwidth=bw, mode="input"),
        _n("in_y", "Y", "plain-var", 60, 200, bitwidth=bw, mode="input"),
        _n("rot_x", "ROTL8", "rotate", 220, 40, bitwidth=bw, direction="left", offset=8),
        _n("rot_y", "ROTL3", "rotate", 220, 240, bitwidth=bw, direction="left", offset=3),
        _n("add", "ADD", "modadd", 380, 120, bitwidth=bw),
        _n("xor1", "XOR1", "xor", 540, 120, bitwidth=bw),
        _n("key", "K", "key-var", 400, 320, bitwidth=bw),
        _n("xor2", "XOR2", "xor", 540, 300, bitwidth=bw),
        _n("out_x", "X'", "plain-var", 700, 120, bitwidth=bw, mode="output"),
        _n("out_y", "Y'", "plain-var", 700, 300, bitwidth=bw, mode="output"),
    ]
    edges = [
        _e("in_x", "out", "rot_x", "in"),
        _e("rot_x", "out", "add", "in-l"),
        _e("in_y", "out", "add", "in-r"),
        _e("add", "out", "xor1", "in-l"),
        _e("key", "out", "xor1", "in-r"),
        _e("in_y", "out", "rot_y", "in"),
        _e("rot_y", "out", "xor2", "in-r"),
        _e("xor1", "out", "xor2", "in-l"),
        _e("xor1", "out", "out_x", "in"),
        _e("xor2", "out", "out_y", "in"),
    ]
    return {"version": 1, "nodes": nodes, "edges": edges}


def _simon_round(bitwidth: int = 32) -> Dict[str, Any]:
    """SIMON 风格 2 分支轮：x=(x<<<1 & x<<<8)^y^k, y=x^(y<<<3)"""
    bw = bitwidth
    nodes = [
        _n("in_x", "X", "plain-var", 60, 40, bitwidth=bw, mode="input"),
        _n("in_y", "Y", "plain-var", 60, 220, bitwidth=bw, mode="input"),
        _n("rot1", "ROTL1", "rotate", 220, 40, bitwidth=bw, direction="left", offset=1),
        _n("rot8", "ROTL8", "rotate", 220, 120, bitwidth=bw, direction="left", offset=8),
        _n("and", "AND", "xor", 380, 80, bitwidth=bw),  # 用 xor 节点替代 AND 占位（平台暂无 AND 算子）
        _n("xor_a", "XORA", "xor", 380, 220, bitwidth=bw),
        _n("key", "K", "key-var", 400, 320, bitwidth=bw),
        _n("xor_b", "XORB", "xor", 540, 200, bitwidth=bw),
        _n("rot3", "ROTL3", "rotate", 540, 320, bitwidth=bw, direction="left", offset=3),
        _n("xor_c", "XORC", "xor", 700, 240, bitwidth=bw),
        _n("out_x", "X'", "plain-var", 860, 200, bitwidth=bw, mode="output"),
        _n("out_y", "Y'", "plain-var", 860, 320, bitwidth=bw, mode="output"),
    ]
    edges = [
        _e("in_x", "out", "rot1", "in"),
        _e("in_x", "out", "rot8", "in"),
        _e("rot1", "out", "and", "in-l"),
        _e("rot8", "out", "and", "in-r"),
        _e("and", "out", "xor_a", "in-l"),
        _e("in_y", "out", "xor_a", "in-r"),
        _e("xor_a", "out", "xor_b", "in-l"),
        _e("key", "out", "xor_b", "in-r"),
        _e("in_y", "out", "rot3", "in"),
        _e("xor_b", "out", "xor_c", "in-l"),
        _e("rot3", "out", "xor_c", "in-r"),
        _e("xor_b", "out", "out_x", "in"),
        _e("xor_c", "out", "out_y", "in"),
    ]
    return {"version": 1, "nodes": nodes, "edges": edges}


def _cham_round(bitwidth: int = 32) -> Dict[str, Any]:
    """CHAM 风格 4 分支 ARX 轮（简化：每分支一次 rotate + xor 密钥，无重复端口目标）"""
    bw = bitwidth
    nodes = [
        _n("in0", "W0", "plain-var", 60, 40, bitwidth=bw, mode="input"),
        _n("in1", "W1", "plain-var", 60, 160, bitwidth=bw, mode="input"),
        _n("in2", "W2", "plain-var", 60, 280, bitwidth=bw, mode="input"),
        _n("in3", "W3", "plain-var", 60, 400, bitwidth=bw, mode="input"),
        _n("rot0", "ROTL", "rotate", 220, 40, bitwidth=bw, direction="left", offset=1),
        _n("rot1", "ROTL", "rotate", 220, 160, bitwidth=bw, direction="left", offset=1),
        _n("rot2", "ROTL", "rotate", 220, 280, bitwidth=bw, direction="left", offset=1),
        _n("rot3", "ROTL", "rotate", 220, 400, bitwidth=bw, direction="left", offset=1),
        _n("xor0", "XOR0", "xor", 400, 40, bitwidth=bw),
        _n("xor1", "XOR1", "xor", 400, 160, bitwidth=bw),
        _n("xor2", "XOR2", "xor", 400, 280, bitwidth=bw),
        _n("xor3", "XOR3", "xor", 400, 400, bitwidth=bw),
        _n("key0", "K0", "key-var", 400, 460, bitwidth=bw),
        _n("out0", "W0'", "plain-var", 560, 40, bitwidth=bw, mode="output"),
        _n("out1", "W1'", "plain-var", 560, 160, bitwidth=bw, mode="output"),
        _n("out2", "W2'", "plain-var", 560, 280, bitwidth=bw, mode="output"),
        _n("out3", "W3'", "plain-var", 560, 400, bitwidth=bw, mode="output"),
    ]
    edges = [
        _e("in0", "out", "rot0", "in"),
        _e("rot0", "out", "xor0", "in-l"),
        _e("key0", "out", "xor0", "in-r"),
        _e("in1", "out", "rot1", "in"),
        _e("rot1", "out", "xor1", "in-l"),
        _e("key0", "out", "xor1", "in-r"),
        _e("in2", "out", "rot2", "in"),
        _e("rot2", "out", "xor2", "in-l"),
        _e("key0", "out", "xor2", "in-r"),
        _e("in3", "out", "rot3", "in"),
        _e("rot3", "out", "xor3", "in-l"),
        _e("key0", "out", "xor3", "in-r"),
        _e("xor0", "out", "out0", "in"),
        _e("xor1", "out", "out1", "in"),
        _e("xor2", "out", "out2", "in"),
        _e("xor3", "out", "out3", "in"),
    ]
    return {"version": 1, "nodes": nodes, "edges": edges}


def _spn_round(name: str, bitwidth: int, sbox_preset: str, branches: int = 4) -> Dict[str, Any]:
    """通用 SPN 轮：branches 路 S盒 → 逐路异或密钥 → 输出"""
    bw = bitwidth
    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []
    for i in range(branches):
        base_x = 80 + i * 180
        nodes.append(_n(f"in{i}", f"P{i}", "plain-var", base_x, 40, bitwidth=bw, mode="input"))
        nodes.append(_n(f"sbox{i}", f"S{i}", "sbox", base_x, 140,
                        bitwidth=bw, sboxType="preset", presetName=sbox_preset))
        # 注意：S 盒节点 props 用前端 camelCase（sboxType/presetName），
        # 与 SBoxPropertyEditor 读取的字段一致；用 snake_case 会导致预设加载后 S 盒数据损坏。
        nodes.append(_n(f"key{i}", f"K{i}", "key-var", base_x - 60, 260, bitwidth=bw))
        nodes.append(_n(f"xor{i}", f"X{i}", "xor", base_x, 280, bitwidth=bw))
        nodes.append(_n(f"out{i}", f"C{i}", "plain-var", base_x, 380, bitwidth=bw, mode="output"))
        edges.append(_e(f"in{i}", "out", f"sbox{i}", "in"))
        edges.append(_e(f"sbox{i}", "out", f"xor{i}", "in-l"))
        edges.append(_e(f"key{i}", "out", f"xor{i}", "in-r"))
        edges.append(_e(f"xor{i}", "out", f"out{i}", "in"))
    return {"version": 1, "nodes": nodes, "edges": edges}


def _aes_round() -> Dict[str, Any]:
    """AES 风格 SPN 轮（4 路 8bit，AES S盒）"""
    return _spn_round("AES", 8, "aes", 4)


def _present_round() -> Dict[str, Any]:
    """PRESENT 风格 SPN 轮（4 路 4bit，PRESENT S盒）"""
    return _spn_round("PRESENT", 4, "present", 4)


def get_preset_entries() -> List[Dict[str, Any]]:
    """返回内置预设条目的模板列表（种子用）"""
    return [
        _entry("AES", 4, 8, ["SPN", "AES", "4路", "8bit"], _aes_round()),
        _entry("PRESENT", 4, 4, ["SPN", "PRESENT", "4路", "4bit"], _present_round()),
        _entry("SPECK", 2, 32, ["ARX", "SPECK", "2路", "32bit"], _speck_round(32)),
        _entry("SIMON", 2, 32, ["ARX", "SIMON", "2路", "32bit"], _simon_round(32)),
        _entry("CHAM", 4, 32, ["ARX", "CHAM", "4路", "32bit"], _cham_round(32)),
    ]
```

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && python -m pytest tests/unit/test_roundfunc_presets.py -v`
Expected: PASS（2 tests passed）

- [ ] **Step 5: 提交**

```bash
git add backend/app/services/roundfunc/ backend/tests/unit/test_roundfunc_presets.py
git commit -m "feat(backend): add roundfunc preset templates (AES/PRESENT/SPECK/SIMON/CHAM)"
```

---

## Task 3: 后端 LibraryStore

**Files:**
- Create: `backend/app/services/roundfunc/library.py`
- Test: `backend/tests/unit/test_roundfunc_library.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/unit/test_roundfunc_library.py`：

```python
"""
roundfunc LibraryStore 测试
"""
import json
import os

import pytest

from app.services.roundfunc.library import LibraryStore


@pytest.fixture
def store(tmp_path):
    """用临时路径构造一个全新 store"""
    return LibraryStore(path=str(tmp_path / "roundfunc_library.json"))


def test_seed_presets_on_first_run(store):
    entries = store.list_all()
    names = {e["name"] for e in entries}
    assert {"AES", "PRESENT", "SPECK", "SIMON", "CHAM"} <= names
    assert all(e["is_preset"] for e in entries)


def test_no_reseed_when_file_exists(store, tmp_path):
    path = tmp_path / "roundfunc_library.json"
    # 首次运行已写入 5 个预设；删除一个再重建 store，不应恢复
    deleted = next(e for e in store.list_all() if e["name"] == "AES")
    store.delete(deleted["id"])

    store2 = LibraryStore(path=str(path))
    names = {e["name"] for e in store2.list_all()}
    assert "AES" not in names


def test_create_and_get(store):
    entry = store.create({
        "name": "我的SPECK", "branch_num": 2, "bitwidth": 32,
        "tags": ["ARX"], "source": "custom",
        "graph": {"version": 1, "nodes": [{"id": "a", "type": "xor", "name": "x"}], "edges": []},
    })
    assert entry["id"]
    assert entry["source"] == "custom"
    fetched = store.get(entry["id"])
    assert fetched["name"] == "我的SPECK"


def test_update(store):
    entry = store.create({
        "name": "t", "branch_num": 2, "bitwidth": 32, "tags": [], "source": "custom",
        "graph": {"version": 1, "nodes": [], "edges": []},
    })
    updated = store.update(entry["id"], {"name": "t2", "tags": ["改"]})
    assert updated["name"] == "t2"
    assert updated["tags"] == ["改"]


def test_delete(store):
    entry = store.create({
        "name": "t", "branch_num": 2, "bitwidth": 32, "tags": [], "source": "custom",
        "graph": {"version": 1, "nodes": [], "edges": []},
    })
    assert store.delete(entry["id"]) is True
    assert store.delete(entry["id"]) is False
    assert store.get(entry["id"]) is None


def test_migrate(store):
    migrated_ids = store.migrate([
        {"name": "旧快照1", "branch_num": 0, "bitwidth": 0, "tags": ["迁移"],
         "source": "migrated",
         "graph": {"version": 1, "nodes": [{"id": "a", "type": "xor"}], "edges": []}},
    ])
    assert len(migrated_ids) == 1
    entry = store.get(migrated_ids[0])
    assert entry["source"] == "migrated"


def test_atomic_write(tmp_path):
    path = tmp_path / "roundfunc_library.json"
    LibraryStore(path=str(path))
    # 写入后不存在残留的 .tmp 文件
    assert not list(tmp_path.glob("*.tmp"))
    # 文件是合法 JSON
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert "entries" in data
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && python -m pytest tests/unit/test_roundfunc_library.py -v`
Expected: FAIL（ModuleNotFoundError）

- [ ] **Step 3: 写实现**

创建 `backend/app/services/roundfunc/library.py`：

```python
"""
轮函数库存储（LibraryStore）

本地 JSON 文件持久化，原子写入。首次运行（文件不存在）时写入内置预设种子；
文件已存在则不重写——用户删除的预设保持删除，只有后端数据重置才会回来。
"""
import json
import os
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

# 注意：必须用 `services.` 顶层导入（应用在 backend/app 目录下以 `python main.py` 运行，
# sys.path 只有 backend/app；`app.` 前缀仅 pytest 的 `python -m` 才可用）。
from services.roundfunc.presets import get_preset_entries

# backend/app/data/roundfunc_library.json
DATA_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data",
)
DEFAULT_STORE_PATH = os.path.join(DATA_DIR, "roundfunc_library.json")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class LibraryStore:
    """轮函数库存储"""

    def __init__(self, path: Optional[str] = None):
        self.path = path or DEFAULT_STORE_PATH
        self._lock = threading.Lock()
        self._entries: Dict[str, Dict[str, Any]] = {}
        self._load()

    # ---------- 读写 ----------

    def _load(self) -> None:
        if os.path.exists(self.path):
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._entries = {e["id"]: e for e in data.get("entries", [])}
        else:
            self._entries = {}
            for template in get_preset_entries():
                self._create_locked(template, is_preset=True)
            self._save_locked()

    def _save_locked(self) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(self.path), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"entries": list(self._entries.values())}, f,
                          ensure_ascii=False, indent=2)
            os.replace(tmp_path, self.path)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    # ---------- 查询 ----------

    def list_all(self) -> List[Dict[str, Any]]:
        return list(self._entries.values())

    def get(self, entry_id: str) -> Optional[Dict[str, Any]]:
        return self._entries.get(entry_id)

    # ---------- 写 ----------

    def _create_locked(self, payload: Dict[str, Any], is_preset: bool = False) -> Dict[str, Any]:
        now = _now()
        entry = {
            "id": str(uuid.uuid4()),
            "name": payload.get("name", "未命名"),
            "branch_num": payload.get("branch_num", 0),
            "bitwidth": payload.get("bitwidth", 0),
            "tags": payload.get("tags", []),
            "is_preset": is_preset,
            "source": payload.get("source", "custom"),
            "graph": payload.get("graph", {"version": 1, "nodes": [], "edges": []}),
            "created_at": now,
            "updated_at": now,
        }
        self._entries[entry["id"]] = entry
        return entry

    def create(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            entry = self._create_locked(payload)
            self._save_locked()
        return entry

    def update(self, entry_id: str, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        with self._lock:
            entry = self._entries.get(entry_id)
            if entry is None:
                return None
            for key in ("name", "branch_num", "bitwidth", "tags", "graph"):
                if key in payload:
                    entry[key] = payload[key]
            entry["updated_at"] = _now()
            self._save_locked()
            return entry

    def delete(self, entry_id: str) -> bool:
        with self._lock:
            if entry_id not in self._entries:
                return False
            del self._entries[entry_id]
            self._save_locked()
            return True

    def migrate(self, entries: List[Dict[str, Any]]) -> List[str]:
        """批量迁入，返回创建的 id 列表"""
        with self._lock:
            created = [self._create_locked(e) for e in entries]
            self._save_locked()
        return [e["id"] for e in created]
```

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && python -m pytest tests/unit/test_roundfunc_library.py -v`
Expected: PASS（7 tests passed）

- [ ] **Step 5: 忽略数据文件 + 提交**

把数据文件加入 `.gitignore`：

```gitignore
backend/app/data/
```

Run:

```bash
git add backend/app/services/roundfunc/library.py backend/tests/unit/test_roundfunc_library.py .gitignore
git commit -m "feat(backend): add roundfunc LibraryStore with JSON persistence and preset seeding"
```

---

## Task 4: 后端 API 路由

**Files:**
- Create: `backend/app/api/roundfunc_router.py`
- Modify: `backend/app/api/main_router.py`
- Test: `backend/tests/unit/test_roundfunc_api.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/unit/test_roundfunc_api.py`：

```python
"""
roundfunc API 测试
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    """用临时文件存储的 store 替换默认 store，避免污染真实数据。

    注意：应用内部用 `api.*`/`services.*` 顶层命名空间导入（backend/app 下运行），
    因此 monkeypatch 目标必须是 `api.roundfunc_router.store`（sys.modules 里应用实际用的模块）。
    若用 `app.api.roundfunc_router.store` 会触发该模块的二次导入，生成一个幽灵副本，
    patch 到副本上对端点无效，导致测试写入真实数据文件。
    """
    from services.roundfunc.library import LibraryStore

    tmp_store = LibraryStore(path=str(tmp_path / "test_roundfunc.json"))
    monkeypatch.setattr("api.roundfunc_router.store", tmp_store)
    return TestClient(app)


def test_list_presets(client):
    resp = client.get("/analyze/roundfunc")
    assert resp.status_code == 200
    data = resp.json()
    names = {e["name"] for e in data["entries"]}
    assert "AES" in names


def test_create_update_delete(client):
    # 创建
    resp = client.post("/analyze/roundfunc", json={
        "name": "测试", "branch_num": 2, "bitwidth": 32, "tags": ["测试"],
        "source": "custom",
        "graph": {"version": 1, "nodes": [{"id": "a", "type": "xor", "name": "x"}], "edges": []},
    })
    assert resp.status_code == 200
    entry = resp.json()
    entry_id = entry["id"]
    assert entry["name"] == "测试"

    # 更新
    resp = client.put(f"/analyze/roundfunc/{entry_id}", json={"name": "测试2"})
    assert resp.status_code == 200
    assert resp.json()["name"] == "测试2"

    # 删除
    resp = client.delete(f"/analyze/roundfunc/{entry_id}")
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True


def test_get_detail(client):
    resp = client.get("/analyze/roundfunc")
    entry_id = resp.json()["entries"][0]["id"]
    resp = client.get(f"/analyze/roundfunc/{entry_id}")
    assert resp.status_code == 200
    assert resp.json()["entry"]["id"] == entry_id


def test_migrate(client):
    resp = client.post("/analyze/roundfunc/migrate", json={
        "entries": [{
            "name": "旧快照", "branch_num": 0, "bitwidth": 0, "tags": ["迁移"],
            "source": "migrated",
            "graph": {"version": 1, "nodes": [{"id": "a", "type": "xor"}], "edges": []},
        }]
    })
    assert resp.status_code == 200
    assert len(resp.json()["migrated_ids"]) == 1


def test_create_invalid_graph_version(client):
    resp = client.post("/analyze/roundfunc", json={
        "name": "坏数据", "branch_num": 2, "bitwidth": 8, "tags": [],
        "source": "custom",
        "graph": {"version": 99, "nodes": [], "edges": []},
    })
    # 既有 app/main.py 的全局校验异常处理器返回 400（全应用约定），见下方 Step 3 的 main.py 修复
    assert resp.status_code == 400
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && python -m pytest tests/unit/test_roundfunc_api.py -v`
Expected: FAIL（ImportError / 404，`roundfunc_router` 尚未注册）

- [ ] **Step 3: 写实现**

创建 `backend/app/api/roundfunc_router.py`：

```python
"""
roundfunc API 路由
"""
from fastapi import APIRouter, HTTPException
from loguru import logger

from schemas.roundfunc_schema import (
    RoundFunctionCreateRequest,
    RoundFunctionDetailResponse,
    RoundFunctionEntry,
    RoundFunctionListResponse,
    RoundFunctionMigrateRequest,
    RoundFunctionMigrateResponse,
    RoundFunctionUpdateRequest,
)
from services.roundfunc.library import LibraryStore

router = APIRouter(prefix="/roundfunc", tags=["Round Function Library"])

store = LibraryStore()


def _to_entry_model(e):
    return RoundFunctionEntry(**e)


@router.get("", response_model=RoundFunctionListResponse)
async def list_roundfuncs():
    """列出全部条目"""
    return RoundFunctionListResponse(
        entries=[_to_entry_model(e) for e in store.list_all()]
    )


@router.get("/{entry_id}", response_model=RoundFunctionDetailResponse)
async def get_roundfunc(entry_id: str):
    """获取单条详情"""
    entry = store.get(entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="条目不存在")
    return RoundFunctionDetailResponse(entry=_to_entry_model(entry))


@router.post("", response_model=RoundFunctionEntry)
async def create_roundfunc(request: RoundFunctionCreateRequest):
    """新建条目"""
    entry = store.create(request.model_dump())
    logger.info(f"轮函数库新增条目: {entry['name']}")
    return _to_entry_model(entry)


@router.put("/{entry_id}", response_model=RoundFunctionEntry)
async def update_roundfunc(entry_id: str, request: RoundFunctionUpdateRequest):
    """更新条目"""
    entry = store.update(entry_id, request.model_dump(exclude_none=True))
    if entry is None:
        raise HTTPException(status_code=404, detail="条目不存在")
    return _to_entry_model(entry)


@router.delete("/{entry_id}")
async def delete_roundfunc(entry_id: str):
    """删除条目"""
    deleted = store.delete(entry_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="条目不存在")
    return {"deleted": True}


@router.post("/migrate", response_model=RoundFunctionMigrateResponse)
async def migrate_roundfuncs(request: RoundFunctionMigrateRequest):
    """批量迁入旧快照"""
    migrated_ids = store.migrate(request.entries)
    logger.info(f"轮函数库迁入 {len(migrated_ids)} 条旧快照")
    return RoundFunctionMigrateResponse(migrated_ids=migrated_ids, skipped=0)
```

修改 `backend/app/api/main_router.py`：

```python
from fastapi import APIRouter
from . import diff_router, linear_router, fixed_router, dlct_router, sbox_router, roundfunc_router

api_router = APIRouter()
api_router.include_router(diff_router.router)
api_router.include_router(linear_router.router)
api_router.include_router(fixed_router.router)
api_router.include_router(dlct_router.router)
api_router.include_router(sbox_router.router)
api_router.include_router(roundfunc_router.router)
```

**既有 bug 修复（必须，否则 roundfunc 的 field_validator 校验会 500）**：`backend/app/main.py` 的全局 `RequestValidationError` 处理器直接 `JSONResponse(content={"detail": exc.errors(), ...})`，Pydantic v2 的 `field_validator` 错误在 `ctx` 里含 `ValueError` 实例，`json.dumps` 无法序列化 → TypeError。修复：改用 `jsonable_encoder` 序列化，**保持 status 400 不变**（全应用对校验错误的既有约定，其他端点/前端依赖它）：

```python
from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from config.middlewar import register_cors
from api.main_router import api_router

app = FastAPI(title="CryptoPlatform Analysis API")

register_cors(app)

app.include_router(
    api_router,
    prefix="/analyze",
    tags=["Cryptography"]
)

@app.get("/")
async def root():
    return {"message": "Crypto Analysis Backend is running"}

@app.get("/health")
def health_check():
    import shutil
    stp_exists = shutil.which("stp") is not None
    return {
        "status": "ok",
        "stp_available": stp_exists,
        "stp_path": shutil.which("stp")
    }

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc):
    print(f"参数校验失败: {exc.errors()}")
    return JSONResponse(
        status_code=400,
        content={"detail": jsonable_encoder(exc.errors()), "body": exc.body},
    )
```

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && python -m pytest tests/unit/test_roundfunc_api.py -v`
Expected: PASS（5 tests passed）

- [ ] **Step 5: 提交**

```bash
git add backend/app/api/roundfunc_router.py backend/app/api/main_router.py backend/tests/unit/test_roundfunc_api.py
git commit -m "feat(backend): add roundfunc REST API router"
```

---

## Task 5: 前端规范类型 + 纯函数

**Files:**
- Create: `frontend/src/types/roundfunc.ts`
- Create: `frontend/src/utils/roundfuncGraph.ts`
- Test: `frontend/src/utils/roundfuncGraph.test.ts`

- [ ] **Step 1: 写失败测试**

创建 `frontend/src/utils/roundfuncGraph.test.ts`：

```ts
import { describe, it, expect } from 'vitest'
import {
  inferBranchNum,
  inferBitwidth,
  convertLegacySnapshotToEntry,
} from './roundfuncGraph'
import type { CanonicalNode } from '@/types/roundfunc'

const inputNode = (mode: 'input' | 'output', bitwidth = 8): CanonicalNode => ({
  id: `n-${Math.random()}`,
  name: 'X',
  type: 'plain-var',
  x: 0, y: 0,
  props: { bitwidth, mode },
})

describe('inferBranchNum', () => {
  it('counts only input-mode plain-var nodes', () => {
    const nodes = [
      inputNode('input'), inputNode('input'), inputNode('output'), inputNode('input'),
    ]
    expect(inferBranchNum(nodes)).toBe(3)
  })
})

describe('inferBitwidth', () => {
  it('returns most common bitwidth', () => {
    const nodes = [
      inputNode('input', 8), inputNode('input', 8), inputNode('input', 16), inputNode('input', 4),
    ]
    expect(inferBitwidth(nodes, 8)).toBe(8)
  })
  it('falls back when no bitwidth present', () => {
    expect(inferBitwidth([], 32)).toBe(32)
  })
})

describe('convertLegacySnapshotToEntry', () => {
  it('converts legacy raw cells to canonical entry', () => {
    const snap = {
      id: 'snap_1',
      name: '旧映射',
      timestamp: '2026/8/1',
      nodes: [
        {
          id: 'n1',
          type: 'xor',
          position: { x: 10, y: 20 },
          data: { name: 'XOR', bitwidth: 8 },
          size: { width: 100, height: 60 },
        },
        {
          id: 'n2',
          type: 'plain-var',
          position: { x: 200, y: 20 },
          data: { name: 'Y', bitwidth: 8, mode: 'input' },
          size: { width: 60, height: 26 },
        },
      ],
      edges: [
        { id: 'e1', source: { cell: 'n1', port: 'out' }, target: 'n2', data: {}, zIndex: 1 },
      ],
    } as any

    const entry = convertLegacySnapshotToEntry(snap)
    expect(entry).not.toBeNull()
    expect(entry!.name).toBe('旧映射')
    expect(entry!.source).toBe('migrated')
    expect(entry!.graph.nodes[0]!.x).toBe(10)
    expect(entry!.graph.nodes[0]!.props.bitwidth).toBe(8)
    // 边两端节点都存在，且 target 是字符串 id（无 port）→ 回退默认端口
    expect(entry!.graph.edges[0]!.sourcePort).toBe('out')
    expect(entry!.graph.edges[0]!.targetPort).toBe('in')
    expect(entry!.graph.edges[0]!.target).toBe('n2')
  })

  it('returns null when snapshot has no nodes', () => {
    const entry = convertLegacySnapshotToEntry({
      id: 's', name: '空', timestamp: 'x', nodes: [], edges: [],
    } as any)
    expect(entry).toBeNull()
  })
})
```

- [ ] **Step 2: 运行确认失败**

Run: `cd frontend && npx vitest run src/utils/roundfuncGraph.test.ts`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 写实现**

创建 `frontend/src/types/roundfunc.ts`：

```ts
/** 规范轮函数图类型 */

export interface CanonicalNode {
  id: string
  name: string
  type: string
  x: number
  y: number
  props: Record<string, any>
}

export interface CanonicalEdge {
  source: string
  sourcePort: string
  target: string
  targetPort: string
}

export interface CanonicalRoundFunction {
  version: 1
  nodes: CanonicalNode[]
  edges: CanonicalEdge[]
}

export interface RoundFunctionEntry {
  id: string
  name: string
  branchNum: number
  bitwidth: number
  tags: string[]
  isPreset: boolean
  source: 'preset' | 'custom' | 'migrated'
  graph: CanonicalRoundFunction
  createdAt?: string
  updatedAt?: string
}
```

创建 `frontend/src/utils/roundfuncGraph.ts`：

```ts
import type {
  CanonicalEdge,
  CanonicalNode,
  CanonicalRoundFunction,
  RoundFunctionEntry,
} from '@/types/roundfunc'

/** 旧快照中节点/边的形状（来自 useSnapshotStore） */
interface LegacySnapNode {
  id: string
  type?: string
  position?: { x?: number; y?: number }
  x?: number
  y?: number
  data?: Record<string, any>
  size?: { width?: number; height?: number }
}
interface LegacySnapEdge {
  id: string
  source: string | { cell?: string; port?: string }
  target: string | { cell?: string; port?: string }
  data?: Record<string, any>
  zIndex?: number
}
interface LegacySnapshot {
  id: string
  name: string
  timestamp: string
  nodes: LegacySnapNode[]
  edges: LegacySnapEdge[]
}

/** 推断分支数：input 模式的 plain-var 节点数 */
export function inferBranchNum(nodes: CanonicalNode[]): number {
  return nodes.filter(
    (n) => n.type === 'plain-var' && n.props.mode === 'input',
  ).length
}

/** 推断比特数：出现次数最多的 bitwidth，兜底用 fallback */
export function inferBitwidth(nodes: CanonicalNode[], fallback: number): number {
  const counts = new Map<number, number>()
  nodes.forEach((n) => {
    const bw = Number(n.props.bitwidth)
    if (!Number.isNaN(bw) && bw > 0) {
      counts.set(bw, (counts.get(bw) ?? 0) + 1)
    }
  })
  let best = fallback
  let bestCount = 0
  counts.forEach((count, bw) => {
    if (count > bestCount) {
      bestCount = count
      best = bw
    }
  })
  return best
}

/** 由节点结构生成默认标签 */
export function defaultTagsFor(
  branchNum: number,
  bitwidth: number,
  nodes: CanonicalNode[],
): string[] {
  const tags: string[] = []
  const hasSbox = nodes.some((n) => n.type === 'sbox')
  const hasModadd = nodes.some((n) => n.type === 'modadd')
  if (hasSbox) tags.push('SPN')
  if (hasModadd) tags.push('ARX')
  if (branchNum > 0) tags.push(`${branchNum}路`)
  if (bitwidth > 0) tags.push(`${bitwidth}bit`)
  return tags
}

/** 旧快照 → 库条目（尽力转换，端口缺失回退默认端口） */
export function convertLegacySnapshotToEntry(
  snap: LegacySnapshot,
): RoundFunctionEntry | null {
  const nodes: CanonicalNode[] = snap.nodes
    .filter((n) => n.id && n.type)
    .map((n) => ({
      id: String(n.id),
      name: String(n.data?.name || n.id),
      type: String(n.type).replace(/^cipher-/, ''),
      x: Number(n.position?.x ?? n.x ?? 100),
      y: Number(n.position?.y ?? n.y ?? 100),
      props: { ...(n.data ?? {}) },
    }))

  if (nodes.length === 0) return null

  const nodeIds = new Set(nodes.map((n) => n.id))
  const edges = snap.edges
    .filter((e) => e.source && e.target)
    .map((e): CanonicalEdge => {
      const src = typeof e.source === 'string' ? e.source : e.source?.cell
      const tgt = typeof e.target === 'string' ? e.target : e.target?.cell
      const srcPort =
        (typeof e.source === 'object' && e.source?.port) || 'out'
      const tgtPort =
        (typeof e.target === 'object' && e.target?.port) || 'in'
      return {
        source: String(src),
        sourcePort: srcPort,
        target: String(tgt),
        targetPort: tgtPort,
      }
    })
    // 只保留两端节点都存在的边
    .filter((e) => nodeIds.has(e.source) && nodeIds.has(e.target))

  const branchNum = inferBranchNum(nodes)
  const bitwidth = inferBitwidth(nodes, 8)

  return {
    id: `migrated_${snap.id}`,
    name: snap.name,
    branchNum,
    bitwidth,
    tags: defaultTagsFor(branchNum, bitwidth, nodes),
    isPreset: false,
    source: 'migrated',
    graph: { version: 1, nodes, edges },
  }
}

export type { CanonicalRoundFunction }
```

- [ ] **Step 4: 运行确认通过**

Run: `cd frontend && npx vitest run src/utils/roundfuncGraph.test.ts`
Expected: PASS（5 tests passed）

- [ ] **Step 5: 提交**

```bash
git add frontend/src/types/roundfunc.ts frontend/src/utils/roundfuncGraph.ts frontend/src/utils/roundfuncGraph.test.ts
git commit -m "feat(frontend): add roundfunc canonical types and pure helpers"
```

---

## Task 6: 前端 API 客户端

**Files:**
- Create: `frontend/src/api/roundfunc.ts`

- [ ] **Step 1: 写实现**

创建 `frontend/src/api/roundfunc.ts`（仿照 `frontend/src/api/sbox.ts`）：

```ts
/**
 * Round Function Library API 服务
 *
 * 前后端字段命名映射的唯一边界：
 *   - 前端使用 camelCase（branchNum / isPreset / createdAt / updatedAt）
 *   - 后端 Pydantic 使用 snake_case（branch_num / is_preset / created_at / updated_at）
 */
import axios from 'axios'
import type {
  CanonicalRoundFunction,
  RoundFunctionEntry,
} from '@/types/roundfunc'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

const apiClient = axios.create({
  baseURL: API_BASE,
  timeout: 60000
})

export interface CreateRoundFunctionPayload {
  name: string
  branchNum: number
  bitwidth: number
  tags: string[]
  source: 'preset' | 'custom' | 'migrated'
  graph: CanonicalRoundFunction
}

interface BackendEntry {
  id: string
  name: string
  branch_num: number
  bitwidth: number
  tags: string[]
  is_preset: boolean
  source: 'preset' | 'custom' | 'migrated'
  graph: CanonicalRoundFunction
  created_at?: string
  updated_at?: string
}

/** 后端 snake_case → 前端 camelCase */
function toEntry(raw: BackendEntry): RoundFunctionEntry {
  return {
    id: raw.id,
    name: raw.name,
    branchNum: raw.branch_num,
    bitwidth: raw.bitwidth,
    tags: raw.tags,
    isPreset: raw.is_preset,
    source: raw.source,
    graph: raw.graph,
    createdAt: raw.created_at,
    updatedAt: raw.updated_at,
  }
}

/** 前端 camelCase → 后端 snake_case（仅请求字段） */
function toBackend(payload: CreateRoundFunctionPayload): Record<string, unknown> {
  return {
    name: payload.name,
    branch_num: payload.branchNum,
    bitwidth: payload.bitwidth,
    tags: payload.tags,
    source: payload.source,
    graph: payload.graph,
  }
}

export function useRoundFuncApi() {
  async function fetchAll(): Promise<RoundFunctionEntry[]> {
    const response = await apiClient.get('/analyze/roundfunc')
    return (response.data.entries as BackendEntry[]).map(toEntry)
  }

  async function fetchOne(id: string): Promise<RoundFunctionEntry> {
    const response = await apiClient.get(`/analyze/roundfunc/${id}`)
    return toEntry(response.data.entry)
  }

  async function create(payload: CreateRoundFunctionPayload): Promise<RoundFunctionEntry> {
    const response = await apiClient.post('/analyze/roundfunc', toBackend(payload))
    return toEntry(response.data)
  }

  async function update(
    id: string,
    patch: Partial<Pick<RoundFunctionEntry, 'name' | 'branchNum' | 'bitwidth' | 'tags' | 'graph'>>
  ): Promise<RoundFunctionEntry> {
    const body: Record<string, unknown> = {}
    if (patch.name !== undefined) body.name = patch.name
    if (patch.branchNum !== undefined) body.branch_num = patch.branchNum
    if (patch.bitwidth !== undefined) body.bitwidth = patch.bitwidth
    if (patch.tags !== undefined) body.tags = patch.tags
    if (patch.graph !== undefined) body.graph = patch.graph
    const response = await apiClient.put(`/analyze/roundfunc/${id}`, body)
    return toEntry(response.data)
  }

  async function remove(id: string): Promise<void> {
    await apiClient.delete(`/analyze/roundfunc/${id}`)
  }

  async function migrate(entries: CreateRoundFunctionPayload[]): Promise<string[]> {
    const response = await apiClient.post('/analyze/roundfunc/migrate', {
      entries: entries.map(toBackend),
    })
    return response.data.migrated_ids
  }

  return { fetchAll, fetchOne, create, update, remove, migrate }
}
```

- [ ] **Step 2: 确认无类型错误**

Run: `cd frontend && npx vue-tsc --noEmit -p tsconfig.json`
Expected: 无 roundfunc.ts 相关错误

- [ ] **Step 3: 提交**

```bash
git add frontend/src/api/roundfunc.ts
git commit -m "feat(frontend): add roundfunc API client"
```

---

## Task 7: 前端统一渲染 composable

**Files:**
- Create: `frontend/src/composables/useRoundFunctionGraph.ts`

- [ ] **Step 1: 写实现**

创建 `frontend/src/composables/useRoundFunctionGraph.ts`：

```ts
import { shallowRef } from 'vue'
import { useNodeStore } from '@/stores/useNodeStore'
import { useEdgeStore } from '@/stores/useEdgeStore'
import { useX6Graph } from '@/hooks/useX6Graph'
import type {
  CanonicalEdge,
  CanonicalNode,
  CanonicalRoundFunction,
} from '@/types/roundfunc'

/**
 * 统一轮函数图导出/渲染器。
 * 库的"加载到画布"和快照的"恢复"共用本 composable，行为一致、只维护一处。
 */
export function useRoundFunctionGraph() {
  const nodeStore = useNodeStore()
  const edgeStore = useEdgeStore()
  const { graph } = useX6Graph()

  /** 从当前画布导出规范格式 */
  function exportCurrentToRoundFunction(): CanonicalRoundFunction {
    const instance = graph.value
    if (!instance) return { version: 1, nodes: [], edges: [] }

    const names: Record<string, string> = {}
    nodeStore.nodes.forEach((n) => {
      names[n.id] = n.data?.name || n.id
    })

    const nodes: CanonicalNode[] = instance.getNodes().map((x6Node: any) => {
      const data = x6Node.getData() || {}
      const pos = x6Node.position()
      return {
        id: String(x6Node.id),
        name: String(data.name || names[x6Node.id] || x6Node.id),
        type: String(x6Node.shape).replace('cipher-', ''),
        x: Number(pos.x),
        y: Number(pos.y),
        props: { ...data },
      }
    })

    const nodeIds = new Set(nodes.map((n) => n.id))
    const edges: CanonicalEdge[] = instance.getEdges().map((edge: any) => {
      const source = edge.getSource()
      const target = edge.getTarget()
      return {
        source: String(source?.cell ?? source),
        sourcePort: String(source?.port ?? 'out'),
        target: String(target?.cell ?? target),
        targetPort: String(target?.port ?? 'in'),
      }
    }).filter((e: CanonicalEdge) =>
      nodeIds.has(e.source) && nodeIds.has(e.target))

    return { version: 1, nodes, edges }
  }

  /** plain-var 按 mode 构造端口项 */
  function buildPlainVarPorts(mode: string): { items: { id: string; group: string }[] } {
    if (mode === 'output') return { items: [{ id: 'in', group: 'in' }] }
    return { items: [{ id: 'out', group: 'out' }] }
  }

  /** 从规范格式重建画布 */
  function renderRoundFunctionToGraph(canonical: CanonicalRoundFunction): void {
    const instance = graph.value
    if (!instance) return

    instance.clearCells()
    nodeStore.clearNodes()
    edgeStore.clearEdges()

    const cells: any[] = canonical.nodes.map((n) => {
      const shape = `cipher-${n.type}`
      return {
        id: n.id,
        shape,
        x: Number(n.x),
        y: Number(n.y),
        data: { ...n.props, name: n.name },
        ...(n.type === 'plain-var'
          ? { ports: buildPlainVarPorts(String(n.props.mode || 'input')) }
          : {}),
      }
    })

    const edges: any[] = canonical.edges.map((e) => ({
      // 关键：必须带 shape: 'edge'。X6 的 Model.fromJSON 对平铺数组的每个 cell 都要求
      // `shape` 已注册，否则直接 throw（曾导致"加载后画布空白"），且 handleLoadEntry 的
      // .catch(() => {}) 会静默吞掉该异常。
      shape: 'edge',
      source: { cell: e.source, port: e.sourcePort },
      target: { cell: e.target, port: e.targetPort },
      zIndex: 1,
    }))

    // 关键：不能传 { silent: true } —— X6 渲染调度器靠 model 的 'reseted'/'cell:added'
    // 事件创建视图，silent 会抑制这些事件导致画布空白（cell 存在于 model 但没有视图）。
    // 不带 silent 也不会触发 node:added（reset 内部对 collection.add 恒用 silent），
    // store 由下方手动同步，不会重复写入。抽出为 renderCellsIntoGraph 以便测试。
    instance.fromJSON([...cells, ...edges])

    canonical.nodes.forEach((n) => {
      nodeStore.addNode({
        id: n.id,
        type: n.type,
        shape: `cipher-${n.type}`,
        x: Number(n.x),
        y: Number(n.y),
        data: { ...n.props, name: n.name },
      })
    })

    instance.centerContent()
  }

  return {
    exportCurrentToRoundFunction,
    renderRoundFunctionToGraph,
    graph,
  }
}
```

- [ ] **Step 2: 确认无类型错误**

Run: `cd frontend && npx vue-tsc --noEmit -p tsconfig.json`
Expected: 无 useRoundFunctionGraph.ts 相关错误

- [ ] **Step 3: 提交**

```bash
git add frontend/src/composables/useRoundFunctionGraph.ts
git commit -m "feat(frontend): add unified round function export/render composable"
```

---

## Task 8: 重写 useSnapshotActions 用规范格式

**Files:**
- Modify: `frontend/src/composables/useSnapshotActions.ts`

- [ ] **Step 1: 重写保存/恢复**

修改 `frontend/src/composables/useSnapshotActions.ts`：

- 删除 `handleTakeSnapshot` / `handleRestore` 中所有"原始 X6 cell 序列化"逻辑，改为调用统一渲染器。
- `handleTakeSnapshot` 用 `useRoundFunctionGraph().exportCurrentToRoundFunction()` 得到规范格式，存入 `snapshotStore`（结构改为 `{ id, name, timestamp, graph }`）。
- `handleRestore` 用 `useRoundFunctionGraph().renderRoundFunctionToGraph(snap.graph)`。

替换后的完整文件：

```ts
// src/composables/useSnapshotActions.ts
import { useSnapshotStore } from '@/stores/useSnapshotStore'
import { useNodeStore } from '@/stores/useNodeStore'
import { useEdgeStore } from '@/stores/useEdgeStore'
import { ElMessageBox, ElMessage } from 'element-plus'
import type { Graph } from '@antv/x6'
import { type ShallowRef } from 'vue'
import { useRoundFunctionGraph } from '@/composables/useRoundFunctionGraph'
import { convertLegacySnapshotToEntry } from '@/utils/roundfuncGraph'
import type { CanonicalRoundFunction } from '@/types/roundfunc'

export function useSnapshotActions(graph: ShallowRef<Graph | undefined>) {
  const snapshotStore = useSnapshotStore()
  const nodeStore = useNodeStore()
  const edgeStore = useEdgeStore()
  const { exportCurrentToRoundFunction, renderRoundFunctionToGraph } = useRoundFunctionGraph()

  /** 1. 拍照保存快照（规范格式） */
  const handleTakeSnapshot = async () => {
    if (!graph.value) return

    try {
      const result = await ElMessageBox.prompt('请输入快照名称', 'SAVE_SNAPSHOT', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        inputValue: `MAP_${new Date().toLocaleTimeString()}`
      }) as { value: string }

      if (result.value) {
        const canonical = exportCurrentToRoundFunction()
        if (canonical.nodes.length === 0) {
          ElMessage.warning('画布为空，无法保存')
          return
        }
        snapshotStore.saveSnapshot(result.value, {
          id: `snap_${Date.now()}`,
          name: result.value,
          graph: canonical,
          timestamp: new Date().toLocaleString()
        })
        ElMessage.success('映射保存成功')
      }
    } catch (e) { /* 用户取消 */ }
  }

  /** 2. 加载/恢复快照（统一渲染器；兼容未迁移的旧原始 cell 快照） */
  const handleRestore = async (name: string) => {
    const snap = snapshotStore.savedSnapshots[name]
    if (!graph.value || !snap) return

    try {
      let canonical: CanonicalRoundFunction | null = null
      if (snap.graph && snap.graph.nodes) {
        canonical = snap.graph as CanonicalRoundFunction
      } else {
        // 迁移前遗留的旧结构（nodes/edges/viewport）：尽力转换为规范格式
        const legacy = convertLegacySnapshotToEntry(snap as any)
        canonical = legacy?.graph ?? null
      }

      if (!canonical || canonical.nodes.length === 0) {
        ElMessage.warning('该快照无可用节点数据')
        return
      }

      renderRoundFunctionToGraph(canonical)
      ElMessage.success(`映射 "${name}" 已加载`)
    } catch (err) {
      console.error('[Snapshot Debug] 恢复过程抛出异常:', err)
      ElMessage.error('渲染过程出错')
    }
  }

  /** 3. 重命名 */
  const handleRename = async (oldName: string) => {
    try {
      const result = await ElMessageBox.prompt('请输入新名称', 'RENAME', {
        inputValue: oldName
      }) as { value: string }

      if (result.value && result.value !== oldName) {
        snapshotStore.renameSnapshot(oldName, result.value)
        ElMessage.success('RENAMED_SUCCESSFULLY')
      }
    } catch (e) { /* 用户取消 */ }
  }

  /** 4. 新建画布 */
  const handleNewCanvas = () => {
    const instance = graph.value
    if (!instance) return

    ElMessageBox.confirm('确定要创建新画布吗？当前未保存的映射将丢失。', '新建画布', {
      type: 'warning'
    }).then(() => {
      instance.clearCells()
      nodeStore.$reset()
      edgeStore.clearEdges()
      instance.zoomTo(1)
      instance.center()
      ElMessage.info('画布已重置')
    }).catch(() => {})
  }

  /** 删除映射 */
  const handleDeleteSnapshot = (name: string) => {
    ElMessageBox.confirm(`确定要删除映射 "${name}" 吗？此操作不可恢复。`, '删除确认', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    }).then(() => {
      snapshotStore.deleteSnapshot(name)
      ElMessage.success('映射已删除')
    }).catch(() => {})
  }

  return {
    handleTakeSnapshot,
    handleDeleteSnapshot,
    handleRestore,
    handleRename,
    handleNewCanvas,
    snapshotStore
  }
}
```

- [ ] **Step 2: 同步更新快照 store 类型**

修改 `frontend/src/stores/useSnapshotStore.ts`，`GraphSnapshot` 的 `nodes`/`edges`/`viewport` 改为 `graph: CanonicalRoundFunction`：

```ts
// stores/useSnapshotStore.ts
import { defineStore } from 'pinia'
import type { CanonicalRoundFunction } from '@/types/roundfunc'

export interface GraphSnapshot {
    id: string
    name: string
    graph: CanonicalRoundFunction   // 规范格式
    timestamp: string
}

export const useSnapshotStore = defineStore('snapshot', {
    state: () => ({
        savedSnapshots: {} as Record<string, GraphSnapshot>,
    }),

    persist: {
        key: 'analysis-snapshots'
    },

    actions: {
        saveSnapshot(name: string, snapshot: GraphSnapshot) {
            this.savedSnapshots[name] = {
                ...snapshot,
                timestamp: new Date().toLocaleString()
            }
        },
        renameSnapshot(oldName: string, newName: string) {
            if (this.savedSnapshots[oldName]) {
                this.savedSnapshots[newName] = this.savedSnapshots[oldName]
                delete this.savedSnapshots[oldName]
            }
        },
        deleteSnapshot(id: string) {
            delete this.savedSnapshots[id]
        },
        getSnapshotList() {
            return Object.values(this.savedSnapshots).sort((a, b) =>
                new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime()
            )
        }
    }
})
```

- [ ] **Step 3: 确认无类型错误**

Run: `cd frontend && npx vue-tsc --noEmit -p tsconfig.json`
Expected: 无 snapshot 相关错误

- [ ] **Step 4: 提交**

```bash
git add frontend/src/composables/useSnapshotActions.ts frontend/src/stores/useSnapshotStore.ts
git commit -m "fix(frontend): rewrite snapshot save/restore to use canonical round function format"
```

---

## Task 9: 前端轮函数库 store

**Files:**
- Create: `frontend/src/stores/useRoundFunctionStore.ts`
- Test: `frontend/src/stores/useRoundFunctionStore.test.ts`

- [ ] **Step 1: 写失败测试**

创建 `frontend/src/stores/useRoundFunctionStore.test.ts`：

```ts
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useRoundFunctionStore } from './useRoundFunctionStore'
import type { RoundFunctionEntry } from '@/types/roundfunc'

vi.mock('@/api/roundfunc', () => {
  let seq = 0
  return {
    useRoundFuncApi: () => ({
      fetchAll: vi.fn(async () => {
        seq += 1
        return [{ id: `e-${seq}`, name: 'AES', branchNum: 4, bitwidth: 8, tags: ['SPN'], isPreset: true, source: 'preset', graph: { version: 1, nodes: [], edges: [] } }]
      }),
      create: vi.fn(async (p) => ({ id: 'new-1', ...p, isPreset: false })),
      update: vi.fn(async (id, patch) => ({ id, name: 'AES', branchNum: 4, bitwidth: 8, tags: ['SPN'], isPreset: true, source: 'preset', graph: { version: 1, nodes: [], edges: [] }, ...patch })),
      remove: vi.fn(async () => {}),
      migrate: vi.fn(async (entries: unknown[]) => entries.map((_, i) => `m-${i}`)),
    }),
  }
})

describe('useRoundFunctionStore', () => {
  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
  })

  it('fetchAll loads entries', async () => {
    const store = useRoundFunctionStore()
    await store.fetchAll()
    expect(store.entries.length).toBe(1)
    expect(store.entries[0]!.name).toBe('AES')
  })

  it('saveNew adds to entries', async () => {
    const store = useRoundFunctionStore()
    await store.saveNew({
      name: '我的', branchNum: 2, bitwidth: 32, tags: ['ARX'], source: 'custom',
      graph: { version: 1, nodes: [], edges: [] },
    })
    expect(store.entries.some((e) => e.name === '我的')).toBe(true)
  })

  it('filteredEntries filters by search and tag', async () => {
    const store = useRoundFunctionStore()
    store.entries = [
      { id: '1', name: 'AES', branchNum: 4, bitwidth: 8, tags: ['SPN'], isPreset: true, source: 'preset', graph: { version: 1, nodes: [], edges: [] } },
      { id: '2', name: 'SPECK', branchNum: 2, bitwidth: 32, tags: ['ARX'], isPreset: true, source: 'preset', graph: { version: 1, nodes: [], edges: [] } },
    ] as RoundFunctionEntry[]
    store.searchQuery = 'ARX'
    expect(store.filteredEntries.length).toBe(1)
    expect(store.filteredEntries[0]!.name).toBe('SPECK')
  })

  it('removeEntry deletes from entries', async () => {
    const store = useRoundFunctionStore()
    store.entries = [
      { id: '1', name: 'AES', branchNum: 4, bitwidth: 8, tags: ['SPN'], isPreset: true, source: 'preset', graph: { version: 1, nodes: [], edges: [] } },
    ] as RoundFunctionEntry[]
    await store.removeEntry('1')
    expect(store.entries.length).toBe(0)
  })
})
```

- [ ] **Step 2: 运行确认失败**

Run: `cd frontend && npx vitest run src/stores/useRoundFunctionStore.test.ts`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 写实现**

创建 `frontend/src/stores/useRoundFunctionStore.ts`：

```ts
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { useRoundFuncApi } from '@/api/roundfunc'
import type { CreateRoundFunctionPayload } from '@/api/roundfunc'
import type { RoundFunctionEntry } from '@/types/roundfunc'

export const useRoundFunctionStore = defineStore('roundFunction', () => {
  const api = useRoundFuncApi()
  const entries = ref<RoundFunctionEntry[]>([])
  const loading = ref(false)
  const searchQuery = ref('')
  const activeTag = ref('')

  const allTags = computed<string[]>(() => {
    const set = new Set<string>()
    entries.value.forEach((e) => e.tags.forEach((t) => set.add(t)))
    return Array.from(set).sort()
  })

  const filteredEntries = computed(() => {
    const q = searchQuery.value.trim().toLowerCase()
    return entries.value.filter((e) => {
      if (activeTag.value && !e.tags.includes(activeTag.value)) return false
      if (q) {
        const haystack = [e.name, ...e.tags].join(' ').toLowerCase()
        if (!haystack.includes(q)) return false
      }
      return true
    })
  })

  async function fetchAll() {
    loading.value = true
    try {
      entries.value = await api.fetchAll()
    } finally {
      loading.value = false
    }
  }

  async function saveNew(payload: CreateRoundFunctionPayload): Promise<RoundFunctionEntry> {
    const created = await api.create(payload)
    entries.value.push(created)
    return created
  }

  async function updateEntry(
    id: string,
    patch: Partial<Pick<RoundFunctionEntry, 'name' | 'branchNum' | 'bitwidth' | 'tags' | 'graph'>>
  ): Promise<void> {
    const updated = await api.update(id, patch)
    const idx = entries.value.findIndex((e) => e.id === id)
    if (idx !== -1) entries.value[idx] = updated
  }

  async function removeEntry(id: string): Promise<void> {
    await api.remove(id)
    entries.value = entries.value.filter((e) => e.id !== id)
  }

  async function migrate(legacy: CreateRoundFunctionPayload[]): Promise<string[]> {
    return api.migrate(legacy)
  }

  return {
    entries, loading, searchQuery, activeTag,
    allTags, filteredEntries,
    fetchAll, saveNew, updateEntry, removeEntry, migrate,
  }
})
```

- [ ] **Step 4: 运行确认通过**

Run: `cd frontend && npx vitest run src/stores/useRoundFunctionStore.test.ts`
Expected: PASS（4 tests passed）

- [ ] **Step 5: 提交**

```bash
git add frontend/src/stores/useRoundFunctionStore.ts frontend/src/stores/useRoundFunctionStore.test.ts
git commit -m "feat(frontend): add round function library pinia store"
```

---

## Task 10: PropertyPanel 轮函数库 UI

**Files:**
- Create: `frontend/src/components/roundfunc/RoundFunctionSaveDialog.vue`
- Modify: `frontend/src/layout/canvas/PropertyPanel.vue`

- [ ] **Step 1: 保存/编辑弹窗组件**

创建 `frontend/src/components/roundfunc/RoundFunctionSaveDialog.vue`（保存与编辑复用同一表单）：

```vue
<template>
  <el-dialog
    :model-value="visible"
    :title="mode === 'save' ? '保存到轮函数库' : '编辑轮函数条目'"
    width="480px"
    :close-on-click-modal="false"
    @update:model-value="(v: boolean) => emit('update:visible', v)"
  >
    <el-form label-position="top" size="small">
      <el-form-item label="名称（必填）">
        <el-input v-model="form.name" placeholder="例如：我的 SPECK 变体" />
      </el-form-item>
      <el-form-item label="分支数">
        <el-input-number v-model="form.branchNum" :min="1" :max="16" />
      </el-form-item>
      <el-form-item label="比特数">
        <el-input-number v-model="form.bitwidth" :min="1" :max="256" />
      </el-form-item>
      <el-form-item label="标签">
        <div class="tag-editor">
          <el-tag
            v-for="(tag, i) in form.tags"
            :key="`${tag}-${i}`"
            closable
            size="small"
            @close="form.tags.splice(i, 1)"
          >{{ tag }}</el-tag>
          <el-input
            v-if="tagInputVisible"
            ref="tagInputRef"
            v-model="newTag"
            size="small"
            style="width: 120px"
            @keyup.enter="confirmTag"
            @blur="confirmTag"
          />
          <el-button v-else size="small" @click="showTagInput">+ 标签</el-button>
        </div>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button size="small" @click="emit('update:visible', false)">取消</el-button>
      <el-button type="primary" size="small" :disabled="!form.name.trim()" @click="handleConfirm">
        {{ mode === 'save' ? '保存' : '保存修改' }}
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, reactive, watch, nextTick } from 'vue'

export interface RoundFunctionForm {
  name: string
  branchNum: number
  bitwidth: number
  tags: string[]
}

const props = defineProps<{
  visible: boolean
  mode: 'save' | 'edit'
  initial: RoundFunctionForm
}>()

const emit = defineEmits<{
  'update:visible': [v: boolean]
  confirm: [form: RoundFunctionForm]
}>()

const form = reactive<RoundFunctionForm>({
  name: '', branchNum: 1, bitwidth: 8, tags: [],
})

watch(
  () => props.visible,
  (v) => {
    if (v) {
      form.name = props.initial.name
      form.branchNum = props.initial.branchNum
      form.bitwidth = props.initial.bitwidth
      form.tags = [...props.initial.tags]
    }
  }
)

const newTag = ref('')
const tagInputVisible = ref(false)
const tagInputRef = ref<any>(null)

function showTagInput() {
  tagInputVisible.value = true
  nextTick(() => tagInputRef.value?.focus?.())
}

function confirmTag() {
  const tag = newTag.value.trim()
  if (tag && !form.tags.includes(tag)) form.tags.push(tag)
  newTag.value = ''
  tagInputVisible.value = false
}

function handleConfirm() {
  emit('confirm', { ...form })
}
</script>

<style scoped>
.tag-editor {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
}
</style>
```

- [ ] **Step 2: 改造 PropertyPanel**

修改 `frontend/src/layout/canvas/PropertyPanel.vue`：

- 引入 `useRoundFunctionStore`、`useRoundFunctionGraph`、`RoundFunctionSaveDialog`。
- 把 `v-else` 分支的 `.snapshot-manager` 区块整体替换为"轮函数库"区块（保留 `handleNewCanvas`、`handleTakeSnapshot` 的按钮语义，但保存走库流程）。
- 挂载时 `store.fetchAll()`；「保存当前画布」按钮 → 导出规范格式 → 推断元数据 → 打开保存弹窗 → `store.saveNew`。
- 卡片渲染 `store.filteredEntries`，显示标签 chips、来源徽标、元数据行；「加载」「编辑」「删除」按钮。
- 编辑 → 打开编辑弹窗（预填）→ `store.updateEntry`。

替换后的 `PropertyPanel.vue` 模板（snapshot-manager 部分）与 script 相关片段：

```vue
    <div v-else class="library-manager">
      <div class="panel-header">
        <span class="title">轮函数库</span>
      </div>

      <div class="global-actions">
        <div class="action-grid">
          <el-button type="primary" class="industrial-btn" @click="handleSaveToLibrary">
            <el-icon><Upload /></el-icon> 保存当前画布
          </el-button>
          <el-button class="industrial-btn" @click="handleNewCanvas">
            <el-icon><Delete /></el-icon> Clear
          </el-button>
        </div>
      </div>

      <el-input
        v-model="libraryStore.searchQuery"
        placeholder="搜索名称/标签"
        clearable
        size="small"
        class="library-search"
      />

      <div class="tag-filter-row">
        <el-tag
          v-for="tag in libraryStore.allTags"
          :key="tag"
          size="small"
          :effect="libraryStore.activeTag === tag ? 'dark' : 'plain'"
          class="tag-filter"
          @click="toggleTagFilter(tag)"
        >{{ tag }}</el-tag>
      </div>

      <div class="list-section">
        <div class="section-label">Stored Entries</div>
        <div v-if="libraryStore.filteredEntries.length > 0" class="library-list">
          <div v-for="entry in libraryStore.filteredEntries" :key="entry.id" class="library-card">
            <div class="card-top">
              <span class="card-name">{{ entry.name }}</span>
              <span class="source-badge" :class="entry.source">{{ sourceLabel(entry.source) }}</span>
            </div>
            <div class="card-meta">{{ entry.branchNum }}路 × {{ entry.bitwidth }}bit</div>
            <div class="card-tags">
              <el-tag v-for="tag in entry.tags" :key="tag" size="small" effect="plain">{{ tag }}</el-tag>
            </div>
            <div class="card-actions">
              <el-button size="small" type="primary" @click="handleLoadEntry(entry)">加载</el-button>
              <el-button size="small" @click="openEditDialog(entry)">编辑</el-button>
              <el-button size="small" type="danger" @click="handleDeleteEntry(entry)">删除</el-button>
            </div>
          </div>
        </div>
        <div v-else class="empty-tip">库为空，或没有匹配的条目。</div>
      </div>

      <RoundFunctionSaveDialog
        v-model:visible="dialogVisible"
        :mode="dialogMode"
        :initial="dialogInitial"
        @confirm="handleDialogConfirm"
      />
    </div>
```

script 片段（在现有 script 中新增）：

```ts
import { useRoundFunctionStore } from '@/stores/useRoundFunctionStore'
import { useRoundFunctionGraph } from '@/composables/useRoundFunctionGraph'
import { inferBranchNum, inferBitwidth, defaultTagsFor } from '@/utils/roundfuncGraph'
import RoundFunctionSaveDialog from '@/components/roundfunc/RoundFunctionSaveDialog.vue'
import { Upload } from '@element-plus/icons-vue'

const libraryStore = useRoundFunctionStore()
const { exportCurrentToRoundFunction, renderRoundFunctionToGraph } = useRoundFunctionGraph()

// 保存/编辑弹窗状态
const dialogVisible = ref(false)
const dialogMode = ref<'save' | 'edit'>('save')
const dialogInitial = ref({ name: '', branchNum: 1, bitwidth: 8, tags: [] })
let editingEntryId: string | null = null

onMounted(() => { libraryStore.fetchAll() })

/** 保存当前画布到库 */
async function handleSaveToLibrary() {
  const canonical = exportCurrentToRoundFunction()
  if (canonical.nodes.length === 0) {
    ElMessage.warning('画布为空，无法保存')
    return
  }
  const branchNum = inferBranchNum(canonical.nodes)
  const bitwidth = inferBitwidth(canonical.nodes, projectStore.exportConfig.blockSize / projectStore.exportConfig.branchNum || 8)
  dialogMode.value = 'save'
  editingEntryId.value = null
  dialogInitial.value = {
    name: `轮函数_${new Date().toLocaleTimeString()}`,
    branchNum,
    bitwidth,
    tags: defaultTagsFor(branchNum, bitwidth, canonical.nodes),
  }
  dialogVisible.value = true
  // 记住画布，确认时再导出一次以拿到最新图
  pendingSaveGraph.value = canonical
}

const pendingSaveGraph = ref<any>(null)

async function handleDialogConfirm(form: { name: string; branchNum: number; bitwidth: number; tags: string[] }) {
  if (dialogMode.value === 'save') {
    await libraryStore.saveNew({
      name: form.name,
      branchNum: form.branchNum,
      bitwidth: form.bitwidth,
      tags: form.tags,
      source: 'custom',
      graph: pendingSaveGraph.value,
    })
    ElMessage.success('已保存到轮函数库')
  } else if (editingEntryId.value) {
    await libraryStore.updateEntry(editingEntryId.value, {
      name: form.name, branchNum: form.branchNum, bitwidth: form.bitwidth, tags: form.tags,
    })
    ElMessage.success('已更新')
  }
  dialogVisible.value = false
}

function toggleTagFilter(tag: string) {
  libraryStore.activeTag = libraryStore.activeTag === tag ? '' : tag
}

function sourceLabel(source: string): string {
  return { preset: '预设', custom: '自定义', migrated: '迁移' }[source] ?? source
}

function handleLoadEntry(entry: any) {
  ElMessageBox.confirm(`加载 "${entry.name}" 将替换当前画布，确定？`, '加载轮函数', {
    type: 'warning'
  }).then(() => {
    renderRoundFunctionToGraph(entry.graph)
    ElMessage.success(`已加载 "${entry.name}"`)
  }).catch(() => {})
}

function openEditDialog(entry: any) {
  dialogMode.value = 'edit'
  editingEntryId.value = entry.id
  dialogInitial.value = {
    name: entry.name, branchNum: entry.branchNum, bitwidth: entry.bitwidth, tags: [...entry.tags],
  }
  dialogVisible.value = true
}

function handleDeleteEntry(entry: any) {
  ElMessageBox.confirm(`确定要删除 "${entry.name}" 吗？此操作不可恢复。`, '删除确认', {
    type: 'warning'
  }).then(async () => {
    await libraryStore.removeEntry(entry.id)
    ElMessage.success('已删除')
  }).catch(() => {})
}
```

同时在 `<script setup>` 中补充 `ElMessage`、`ElMessageBox`、`onMounted`、`ref` 等已在文件中的引入；若未引入 `projectStore`，补充 `useProjectStore`。在 `<style>` 中给 `.library-card`、`.tag-filter`、`.library-search`、`.source-badge` 加对应样式（沿用现有深色工业风变量，保持视觉一致）。

- [ ] **Step 3: 确认无类型错误**

Run: `cd frontend && npx vue-tsc --noEmit -p tsconfig.json`
Expected: 无 PropertyPanel 相关错误

- [ ] **Step 4: 提交**

```bash
git add frontend/src/components/roundfunc/RoundFunctionSaveDialog.vue frontend/src/layout/canvas/PropertyPanel.vue
git commit -m "feat(frontend): upgrade PropertyPanel to round function library UI"
```

---

## Task 11: 旧快照自动迁移

**Files:**
- Modify: `frontend/src/layout/canvas/PropertyPanel.vue`（挂载时触发迁移）
- Modify: `frontend/src/composables/useSnapshotActions.ts`（或独立 `utils` 提供迁移入口）

- [ ] **Step 1: 写迁移逻辑**

在 `frontend/src/utils/roundfuncGraph.ts` 末尾追加导出：

```ts
/** 读取 localStorage 旧快照并转成可迁入的条目载荷 */
export function collectLegacySnapshots(): CreateRoundFunctionPayload[] {
  const raw = localStorage.getItem('analysis-snapshots')
  if (!raw) return []
  try {
    const store = JSON.parse(raw)
    const snapshots = store?.savedSnapshots ?? store ?? {}
    const entries: CreateRoundFunctionPayload[] = []
    Object.values(snapshots).forEach((snap: any) => {
      const entry = convertLegacySnapshotToEntry(snap)
      if (entry) {
        entries.push({
          name: entry.name,
          branchNum: entry.branchNum,
          bitwidth: entry.bitwidth,
          tags: entry.tags,
          source: 'migrated',
          graph: entry.graph,
        })
      }
    })
    return entries
  } catch (e) {
    console.warn('解析旧快照失败', e)
    return []
  }
}

/** 执行迁移：转储 → 调 API → 清 localStorage */
export async function runSnapshotMigration(
  migrate: (entries: CreateRoundFunctionPayload[]) => Promise<string[]>,
): Promise<number> {
  const legacy = collectLegacySnapshots()
  if (legacy.length === 0) return 0
  const ids = await migrate(legacy)
  if (ids.length > 0) {
    localStorage.removeItem('analysis-snapshots')
  }
  return ids.length
}
```

并补充类型引入：`import type { CreateRoundFunctionPayload } from '@/api/roundfunc'`。

在 `PropertyPanel.vue` 的 `onMounted` 中触发：

```ts
onMounted(() => {
  libraryStore.fetchAll()
  runSnapshotMigration((entries) => libraryStore.migrate(entries))
    .then((count) => {
      if (count > 0) {
        ElMessage.success(`已迁移 ${count} 条旧快照`)
        libraryStore.fetchAll()
      }
    })
    .catch((e) => console.warn('旧快照迁移失败', e))
})
```

- [ ] **Step 2: 为 collectLegacySnapshots 补测试**

把 `frontend/src/utils/roundfuncGraph.test.ts` 顶部 import 改为引入 `collectLegacySnapshots`：

```ts
import {
  inferBranchNum,
  inferBitwidth,
  convertLegacySnapshotToEntry,
  collectLegacySnapshots,
} from './roundfuncGraph'
```

在文件末尾追加：

```ts
describe('collectLegacySnapshots', () => {
  it('reads and converts legacy localStorage snapshots', () => {
    localStorage.setItem('analysis-snapshots', JSON.stringify({
      savedSnapshots: {
        m1: {
          id: 'm1', name: '旧映射', timestamp: 'x',
          nodes: [{ id: 'n1', type: 'xor', position: { x: 1, y: 2 }, data: { bitwidth: 8 } }],
          edges: [],
        },
      },
    }))
    const entries = collectLegacySnapshots()
    expect(entries.length).toBe(1)
    expect(entries[0]!.source).toBe('migrated')
    localStorage.clear()
  })
})
```

- [ ] **Step 3: 运行前端测试**

Run: `cd frontend && npx vitest run src/utils/roundfuncGraph.test.ts src/stores/useRoundFunctionStore.test.ts`
Expected: PASS

- [ ] **Step 4: 移除旧快照 store 残留引用（可选清理）**

确认 `useSnapshotStore` 不再被 UI 使用后，删除 `frontend/src/stores/useSnapshotStore.ts` 与其在 PropertyPanel 的引用（PropertyPanel 的 library 区块已不再渲染旧快照列表）。若仍有引用，保留该文件仅作迁移读取源，不做删除。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/utils/roundfuncGraph.ts frontend/src/utils/roundfuncGraph.test.ts frontend/src/layout/canvas/PropertyPanel.vue
git commit -m "feat(frontend): migrate legacy localStorage snapshots into round function library"
```

---

## Task 12: 端到端验证

**Files:** 无（手动验证步骤）

- [ ] **Step 1: 启动后端**

Run: `cd backend && python -m uvicorn app.main:app --reload --port 8000`
Expected: 启动无报错，日志出现 `Uvicorn running on http://127.0.0.1:8000`

- [ ] **Step 2: 验证后端 API**

Run:
```bash
curl -s http://localhost:8000/analyze/roundfunc | python3 -m json.tool | head -30
```
Expected: 返回 entries 列表，含 AES/PRESENT/SPECK/SIMON/CHAM 五个预设，且每条含 `branchNum`、`bitwidth`、`tags`、`graph`

- [ ] **Step 3: 验证预设种子持久化**

Run: `ls backend/app/data/roundfunc_library.json`
Expected: 文件存在；删除一条后重启后端，该条不恢复

- [ ] **Step 4: 启动前端并手动验证**

Run: `cd frontend && npm run dev`
在浏览器中验证：

1. 画布上拖入若干节点（含 plain-var input/output、xor、rotate），摆好位置连线。
2. 点右侧「保存当前画布」→ 弹窗中分支数/比特数已自动推断、标签已生成 → 保存。
3. 点「Clear」清空画布 → 在库中看到新条目（自定义徽标）→ 点「加载」→ 节点位置、连线、端口与保存前一致。
4. 刷新页面 → 库条目仍在 → 再点「加载」→ 再现表现与刷新前一致（**验证修复"刷新后恶化"**）。
5. 加载内置预设（如 SPECK）→ 图正常渲染，2 路 × 32bit，标签显示 ARX。
6. 编辑某条目名称/标签 → 保存 → 卡片更新。
7. 删除某条目 → 确认后消失。
8. 若浏览器 localStorage 有旧快照 → 首次打开弹「已迁移 N 条旧快照」，库中出现「迁移」徽标条目。

- [ ] **Step 5: 运行全部相关测试**

Run: `cd backend && python -m pytest tests/unit/test_roundfunc_schema.py tests/unit/test_roundfunc_presets.py tests/unit/test_roundfunc_library.py tests/unit/test_roundfunc_api.py -v`
Expected: 全部 PASS

Run: `cd frontend && npx vitest run src/utils/roundfuncGraph.test.ts src/stores/useRoundFunctionStore.test.ts`
Expected: 全部 PASS

- [ ] **Step 6: 提交任何验证期修复**

```bash
git add -A
git commit -m "fix: address issues found during round function library end-to-end verification"
```

---

## 自检记录

**Spec 覆盖：**
- 规范图格式（§3.1）→ Task 1、5、7
- 库条目 + 元数据（§3.2）→ Task 1、5、9
- 后端服务/种子/原子写（§4）→ Task 2、3、4
- 统一渲染器 + 快照重写（§5.1-5.2）→ Task 7、8
- 元数据自动推断（§5.3）→ Task 5（纯函数）、10（接线）
- 库 UI（§5.4-5.5）→ Task 9、10
- 迁移（§6.1）→ Task 11
- 错误处理（§6.2）→ Task 8（画布不动）、10（toast）
- 测试（§7）→ Task 1-4、5、9、11
- 保留 S 盒预设（§5.1 注）→ 未改动 /analyze/sbox，满足

**类型一致性：**
- 后端字段用 snake_case（`branch_num`、`is_preset`、`created_at`），前端类型用 camelCase（`branchNum`、`isPreset`）。**字段映射已固化在 Task 6 的 `api/roundfunc.ts`**（`toEntry` / `toBackend` 两个纯映射函数），这是唯一映射边界：所有 API 返回经 `toEntry` 转 camelCase，所有请求载荷经 `toBackend` 转 snake_case。Task 9/10 的 store 与 UI 一律只接触 camelCase。
- 前后端嵌套 `graph` 字段名一致（`graph.nodes[].id/name/type/x/y/props`、`graph.edges[].source/sourcePort/target/targetPort`），无需映射。
- `migrated_ids`（API 响应）在 `api/roundfunc.ts` 的 `migrate` 中已直接取用，无需改名。
- `source` 枚举值（`preset/custom/migrated`）两端一致，无需映射。
