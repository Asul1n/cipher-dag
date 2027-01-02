"""GraphValidator 5 条静态诊断规则测试。"""

from __future__ import annotations

import json
from pathlib import Path

from cipher_dag.compiler import GraphValidator, validate_cipher_graph
from cipher_dag.services.roundfunc.presets import get_preset_entries

from ._fixtures import basic, edge, node, passthrough_graph, payload

PRESENT_SBOX = [0xC, 0x5, 0x6, 0xB, 0x9, 0x0, 0xA, 0xD, 0x3, 0xE, 0xF, 0x8, 0x4, 0x7, 0x1, 0x2]
LIB_PATH = Path(__file__).resolve().parents[3] / "app" / "data" / "roundfunc_library.json"


def _codes(result) -> set[str]:
    return {d.code for d in result.diagnostics}


def test_valid_passthrough_graph_passes():
    res = validate_cipher_graph(payload(passthrough_graph()))
    assert res.ok, res.diagnostics
    assert res.diagnostics == ()
    assert len(res.templates) == 1
    assert res.topo_order
    assert res.node_widths[0]["x0"] == 8
    assert res.edge_widths[0][("x0", "y0")] == 8


# ---------------------------------------------------------------------- #
# E001_CYCLE
# ---------------------------------------------------------------------- #
def test_e001_cycle_reports_all_nodes_on_cycle():
    graph = {
        "version": 1,
        "nodes": [
            node("x0", "X0", "plain-var", bitwidth=8, mode="input"),
            node("x1", "X1", "plain-var", bitwidth=8, mode="input"),
            node("a", "A", "xor", bitwidth=8),
            node("b", "B", "xor", bitwidth=8),
            node("y0", "Y0", "plain-var", bitwidth=8, mode="output"),
            node("y1", "Y1", "plain-var", bitwidth=8, mode="output"),
        ],
        "edges": [
            edge("x0", "a"),
            edge("b", "a"),
            edge("x1", "b"),
            edge("a", "b"),
            edge("a", "y0"),
            edge("b", "y1"),
        ],
    }
    res = validate_cipher_graph(payload(graph))
    assert not res.ok
    cycle_diags = [d for d in res.diagnostics if d.code == "E001_CYCLE"]
    assert {d.node_id for d in cycle_diags} == {"a", "b"}


# ---------------------------------------------------------------------- #
# E002_IO_COUNT
# ---------------------------------------------------------------------- #
def test_e002_io_count_mismatch():
    graph = {
        "version": 1,
        "nodes": [
            node("x0", "X0", "plain-var", bitwidth=8, mode="input"),
            node("y0", "Y0", "plain-var", bitwidth=8, mode="output"),
        ],
        "edges": [edge("x0", "y0")],
    }
    res = validate_cipher_graph(payload(graph, block_size=16, branch_num=2))
    assert not res.ok
    assert "E002_IO_COUNT" in _codes(res)
    assert any(d.code == "E002_IO_COUNT" and "PLAIN_IN" in d.message for d in res.diagnostics)
    assert any(d.code == "E002_IO_COUNT" and "PLAIN_OUT" in d.message for d in res.diagnostics)


def test_e002_multi_template_inconsistent_io():
    good = passthrough_graph(tag="A")
    bad = {
        "version": 1,
        "nodes": [
            node("b_x0", "X0", "plain-var", bitwidth=8, mode="input"),
            node("b_y0", "Y0", "plain-var", bitwidth=8, mode="output"),
        ],
        "edges": [edge("b_x0", "b_y0")],
    }
    p = payload(
        good,
        round_num=2,
        block_size=16,
        branch_num=2,
        roundFunctions=[good, bad],
        roundCycle=[0, 1],
    )
    res = validate_cipher_graph(p)
    assert not res.ok
    bad_diags = [d for d in res.diagnostics if d.code == "E002_IO_COUNT" and d.round_template == 1]
    assert bad_diags


# ---------------------------------------------------------------------- #
# E003_ARITY
# ---------------------------------------------------------------------- #
def test_e003_xor_single_data_input_invalid():
    graph = {
        "version": 1,
        "nodes": [
            node("x0", "X0", "plain-var", bitwidth=8, mode="input"),
            node("x1", "X1", "plain-var", bitwidth=8, mode="input"),
            node("xor", "XOR", "xor", bitwidth=8),
            node("y0", "Y0", "plain-var", bitwidth=8, mode="output"),
            node("y1", "Y1", "plain-var", bitwidth=8, mode="output"),
        ],
        "edges": [edge("x0", "xor"), edge("xor", "y0"), edge("x1", "y1")],
    }
    res = validate_cipher_graph(payload(graph))
    assert not res.ok
    assert any(d.code == "E003_ARITY" and d.node_id == "xor" for d in res.diagnostics)


def test_e003_xor_with_one_data_plus_key_or_const_is_valid_passthrough():
    for aux_type, aux_id in (("key-var", "k0"), ("constant", "c0")):
        graph = {
            "version": 1,
            "nodes": [
                node("x0", "X0", "plain-var", bitwidth=8, mode="input"),
                node("x1", "X1", "plain-var", bitwidth=8, mode="input"),
                node("xor", "XOR", "xor", bitwidth=8),
                node(aux_id, "AUX", aux_type, bitwidth=8, value="0x0f"),
                node("y0", "Y0", "plain-var", bitwidth=8, mode="output"),
                node("y1", "Y1", "plain-var", bitwidth=8, mode="output"),
            ],
            "edges": [
                edge("x0", "xor"),
                edge(aux_id, "xor", "out", "in-r"),
                edge("xor", "y0"),
                edge("x1", "y1"),
            ],
        }
        res = validate_cipher_graph(payload(graph))
        assert res.ok, res.diagnostics
        assert "E003_ARITY" not in _codes(res)


def test_e003_modadd_requires_two_data_inputs():
    graph = {
        "version": 1,
        "nodes": [
            node("x0", "X0", "plain-var", bitwidth=8, mode="input"),
            node("x1", "X1", "plain-var", bitwidth=8, mode="input"),
            node("add", "ADD", "modadd", bitwidth=8),
            node("y0", "Y0", "plain-var", bitwidth=8, mode="output"),
            node("y1", "Y1", "plain-var", bitwidth=8, mode="output"),
        ],
        "edges": [edge("x0", "add"), edge("add", "y0"), edge("x1", "y1")],
    }
    res = validate_cipher_graph(payload(graph))
    assert not res.ok
    assert any(d.code == "E003_ARITY" and d.node_id == "add" for d in res.diagnostics)


def test_e003_unknown_operator_and_dangling_edge():
    graph = {
        "version": 1,
        "nodes": [
            node("x0", "X0", "plain-var", bitwidth=8, mode="input"),
            node("x1", "X1", "plain-var", bitwidth=8, mode="input"),
            node("and0", "AND0", "and", bitwidth=8),
            node("y0", "Y0", "plain-var", bitwidth=8, mode="output"),
            node("y1", "Y1", "plain-var", bitwidth=8, mode="output"),
        ],
        "edges": [
            edge("x0", "and0"),
            edge("x1", "and0"),
            edge("and0", "y0"),
            edge("x1", "y1"),
            edge("ghost", "y1"),
        ],
    }
    res = validate_cipher_graph(payload(graph))
    assert not res.ok
    codes_nodes = {(d.code, d.node_id) for d in res.diagnostics}
    assert ("E003_ARITY", "and0") in codes_nodes
    assert any(d.code == "E003_ARITY" and "悬空边" in d.message for d in res.diagnostics)


def test_e003_source_node_with_incoming_edge_invalid():
    graph = {
        "version": 1,
        "nodes": [
            node("x0", "X0", "plain-var", bitwidth=8, mode="input"),
            node("x1", "X1", "plain-var", bitwidth=8, mode="input"),
            node("y0", "Y0", "plain-var", bitwidth=8, mode="output"),
            node("y1", "Y1", "plain-var", bitwidth=8, mode="output"),
        ],
        "edges": [edge("x0", "y0"), edge("y0", "x1"), edge("x1", "y1")],
    }
    res = validate_cipher_graph(payload(graph))
    assert not res.ok
    assert any(d.code == "E003_ARITY" and d.node_id == "x1" for d in res.diagnostics)


# ---------------------------------------------------------------------- #
# E004_WIDTH_MISMATCH
# ---------------------------------------------------------------------- #
def test_e004_xor_input_widths_must_match():
    graph = {
        "version": 1,
        "nodes": [
            node("x0", "X0", "plain-var", bitwidth=8, mode="input"),
            node("x1", "X1", "plain-var", bitwidth=16, mode="input"),
            node("xor", "XOR", "xor", bitwidth=8),
            node("y0", "Y0", "plain-var", bitwidth=8, mode="output"),
            node("y1", "Y1", "plain-var", bitwidth=16, mode="output"),
        ],
        "edges": [
            edge("x0", "xor"),
            edge("x1", "xor"),
            edge("xor", "y0"),
            edge("x1", "y1"),
        ],
    }
    res = validate_cipher_graph(payload(graph, block_size=16, branch_num=2))
    assert not res.ok
    assert any(d.code == "E004_WIDTH_MISMATCH" and d.node_id == "xor" for d in res.diagnostics)


def test_e004_modadd_width_mismatch_including_key():
    graph = {
        "version": 1,
        "nodes": [
            node("x0", "X0", "plain-var", bitwidth=8, mode="input"),
            node("x1", "X1", "plain-var", bitwidth=8, mode="input"),
            node("add", "ADD", "modadd", bitwidth=8),
            node("k0", "K0", "key-var", bitwidth=16),
            node("y0", "Y0", "plain-var", bitwidth=8, mode="output"),
            node("y1", "Y1", "plain-var", bitwidth=8, mode="output"),
        ],
        "edges": [
            edge("x0", "add"),
            edge("k0", "add"),
            edge("add", "y0"),
            edge("x1", "y1"),
        ],
    }
    res = validate_cipher_graph(payload(graph))
    assert not res.ok
    assert any(d.code == "E004_WIDTH_MISMATCH" for d in res.diagnostics)


# ---------------------------------------------------------------------- #
# E005_ATTR_RANGE
# ---------------------------------------------------------------------- #
def _graph_with_unary(op_type: str, **props) -> dict:
    width = props.get("bitwidth", 8)
    return {
        "version": 1,
        "nodes": [
            node("x0", "X0", "plain-var", bitwidth=width, mode="input"),
            node("x1", "X1", "plain-var", bitwidth=width, mode="input"),
            node("op", "OP", op_type, **props),
            node("y0", "Y0", "plain-var", bitwidth=width, mode="output"),
            node("y1", "Y1", "plain-var", bitwidth=width, mode="output"),
        ],
        "edges": [edge("x0", "op"), edge("op", "y0"), edge("x1", "y1")],
    }


def test_e005_rotate_offset_range():
    bad = validate_cipher_graph(payload(_graph_with_unary("rotate", bitwidth=8, offset=8, direction="left")))
    assert not bad.ok
    assert any(d.code == "E005_ATTR_RANGE" and d.node_id == "op" for d in bad.diagnostics)

    neg = validate_cipher_graph(payload(_graph_with_unary("rotate", bitwidth=8, offset=-1, direction="left")))
    assert not neg.ok
    assert any(d.code == "E005_ATTR_RANGE" for d in neg.diagnostics)

    good = validate_cipher_graph(payload(_graph_with_unary("rotate", bitwidth=8, offset=7, direction="left")))
    assert good.ok, good.diagnostics


def test_e005_sbox_width_limit_and_table_length():
    too_wide = _graph_with_unary("sbox", bitwidth=13, sboxType="custom", customTable=[0])
    res = validate_cipher_graph(payload(too_wide, block_size=26, branch_num=2))
    assert not res.ok
    assert any(d.code == "E005_ATTR_RANGE" and "width=13" in d.message for d in res.diagnostics)

    bad_table = _graph_with_unary(
        "sbox", bitwidth=4, sboxType="custom", customTable=PRESENT_SBOX[:-1]
    )
    res2 = validate_cipher_graph(payload(bad_table, block_size=8, branch_num=2))
    assert not res2.ok
    assert any(d.code == "E005_ATTR_RANGE" and "表长" in d.message for d in res2.diagnostics)

    bad_value = _graph_with_unary(
        "sbox", bitwidth=4, sboxType="custom", customTable=[0] * 15 + [16]
    )
    res3 = validate_cipher_graph(payload(bad_value, block_size=8, branch_num=2))
    assert not res3.ok
    assert any(d.code == "E005_ATTR_RANGE" and "越界" in d.message for d in res3.diagnostics)

    good = _graph_with_unary(
        "sbox", bitwidth=4, sboxType="custom", customTable=PRESENT_SBOX
    )
    res4 = validate_cipher_graph(payload(good, block_size=8, branch_num=2))
    assert res4.ok, res4.diagnostics


def test_e005_sbox_preset_resolution():
    good = _graph_with_unary("sbox", bitwidth=4, sboxType="preset", presetName="present")
    res = validate_cipher_graph(payload(good, block_size=8, branch_num=2))
    assert res.ok, res.diagnostics
    assert res.templates[0].node_attrs["op"] == (("sbox_table", tuple(PRESENT_SBOX)),)


def test_e005_permute_must_be_bijection():
    bad_dup = _graph_with_unary("permute", bitwidth=4, permTable=[0, 1, 1, 3])
    res = validate_cipher_graph(payload(bad_dup, block_size=8, branch_num=2))
    assert not res.ok
    assert any(d.code == "E005_ATTR_RANGE" and "双射" in d.message for d in res.diagnostics)

    bad_range = _graph_with_unary("permute", bitwidth=4, permTable=[0, 1, 2, 4])
    res2 = validate_cipher_graph(payload(bad_range, block_size=8, branch_num=2))
    assert not res2.ok
    assert any(d.code == "E005_ATTR_RANGE" for d in res2.diagnostics)

    bad_len = _graph_with_unary("permute", bitwidth=4, permTable=[0, 1, 2])
    res3 = validate_cipher_graph(payload(bad_len, block_size=8, branch_num=2))
    assert not res3.ok
    assert any(d.code == "E005_ATTR_RANGE" and "表长" in d.message for d in res3.diagnostics)

    good = _graph_with_unary("permute", bitwidth=4, permTable=[1, 0, 3, 2])
    res4 = validate_cipher_graph(payload(good, block_size=8, branch_num=2))
    assert res4.ok, res4.diagnostics


# ---------------------------------------------------------------------- #
# 真实预设回归
# ---------------------------------------------------------------------- #
def test_real_preset_speck32_validates():
    entries = {e["name"]: e for e in get_preset_entries()}
    entry = entries["SPECK"]
    p = payload(
        entry["graph"],
        round_num=2,
        block_size=entry["branch_num"] * entry["bitwidth"],
        branch_num=entry["branch_num"],
    )
    res = GraphValidator(p).validate()
    assert res.ok, res.diagnostics
    assert res.templates[0].node_widths["in_x"] == 32


def test_real_library_lea128_validates():
    data = json.loads(LIB_PATH.read_text(encoding="utf-8"))
    entry = next(e for e in data["entries"] if e["name"] == "LEA-128")
    p = payload(
        entry["graph"],
        round_num=2,
        block_size=entry["branch_num"] * entry["bitwidth"],
        branch_num=entry["branch_num"],
    )
    res = GraphValidator(p).validate()
    assert res.ok, res.diagnostics
    assert len(res.templates[0].input_nodes) == 4
    assert len(res.templates[0].output_nodes) == 4
    assert res.topo_order


def test_real_library_speck32_validates():
    data = json.loads(LIB_PATH.read_text(encoding="utf-8"))
    entry = next(e for e in data["entries"] if e["name"] == "Speck-32")
    p = payload(
        entry["graph"],
        round_num=2,
        block_size=entry["branch_num"] * entry["bitwidth"],
        branch_num=entry["branch_num"],
    )
    res = validate_cipher_graph(p)
    assert res.ok, res.diagnostics
    assert set(res.templates[0].node_widths.values()) == {16}


# ---------------------------------------------------------------------- #
# 审稿回归：S-Box 前端导出格式兼容
# ---------------------------------------------------------------------- #
def test_sbox_preset_not_overridden_by_empty_custom_table():
    graph = {
        "version": 1,
        "nodes": [
            node(
                "op",
                "OP",
                "sbox",
                bitwidth=4,
                sboxType="preset",
                presetName="present",
                customTable=[],
            ),
            node("x0", "X0", "plain-var", bitwidth=4, mode="input"),
            node("x1", "X1", "plain-var", bitwidth=4, mode="input"),
            node("y0", "Y0", "plain-var", bitwidth=4, mode="output"),
            node("y1", "Y1", "plain-var", bitwidth=4, mode="output"),
        ],
        "edges": [edge("x0", "op"), edge("op", "y0"), edge("x1", "y1")],
    }
    res = validate_cipher_graph(payload(graph, block_size=8, branch_num=2))
    assert res.ok, res.diagnostics
    assert res.templates[0].node_attrs["op"] == (("sbox_table", tuple(PRESENT_SBOX)),)


def test_sbox_content_export_field_supported():
    graph = {
        "version": 1,
        "nodes": [
            node("op", "OP", "sbox", bitwidth=4, sbox_content=PRESENT_SBOX),
            node("x0", "X0", "plain-var", bitwidth=4, mode="input"),
            node("x1", "X1", "plain-var", bitwidth=4, mode="input"),
            node("y0", "Y0", "plain-var", bitwidth=4, mode="output"),
            node("y1", "Y1", "plain-var", bitwidth=4, mode="output"),
        ],
        "edges": [edge("x0", "op"), edge("op", "y0"), edge("x1", "y1")],
    }
    res = validate_cipher_graph(payload(graph, block_size=8, branch_num=2))
    assert res.ok, res.diagnostics
    assert res.templates[0].node_attrs["op"] == (("sbox_table", tuple(PRESENT_SBOX)),)


def test_sbox_none_top_level_falls_back_to_nested_config():
    graph = {
        "version": 1,
        "nodes": [
            node(
                "op",
                "OP",
                "sbox",
                bitwidth=4,
                presetName=None,
                sboxType=None,
                sboxConfig={"presetName": "present"},
            ),
            node("x0", "X0", "plain-var", bitwidth=4, mode="input"),
            node("x1", "X1", "plain-var", bitwidth=4, mode="input"),
            node("y0", "Y0", "plain-var", bitwidth=4, mode="output"),
            node("y1", "Y1", "plain-var", bitwidth=4, mode="output"),
        ],
        "edges": [edge("x0", "op"), edge("op", "y0"), edge("x1", "y1")],
    }
    res = validate_cipher_graph(payload(graph, block_size=8, branch_num=2))
    assert res.ok, res.diagnostics
    assert res.templates[0].node_attrs["op"] == (("sbox_table", tuple(PRESENT_SBOX)),)


# ---------------------------------------------------------------------- #
# 审稿回归：basicParams 合法性
# ---------------------------------------------------------------------- #
def test_basic_params_invalid_values_rejected():
    for override in (
        {"branchNum": 0},
        {"branchNum": -1},
        {"branchNum": True},
        {"blockSize": 0},
        {"blockSize": 15},
        {"blockSize": -16},
        {"blockSize": 16.5},
        {"roundNum": 0},
        {"roundNum": "abc"},
    ):
        p = payload(passthrough_graph())
        p["basicParams"].update(override)
        res = validate_cipher_graph(p)
        assert not res.ok, f"expected failure for {override}"
        assert "E002_IO_COUNT" in _codes(res) or "E004_WIDTH_MISMATCH" in _codes(res)


def test_basic_params_width_must_match_graph_input_width():
    p = payload(passthrough_graph(width=4), block_size=16, branch_num=2)
    res = validate_cipher_graph(p)
    assert not res.ok
    assert "E004_WIDTH_MISMATCH" in _codes(res)


# ---------------------------------------------------------------------- #
# 审稿回归：轮调度合法性前移到 Pass 1
# ---------------------------------------------------------------------- #
def test_invalid_round_schedule_rejected_in_pass1():
    g = passthrough_graph()
    cases = [
        {"roundFunctions": [g], "roundCycle": [5]},
        {"roundFunctions": [g], "roundCycle": [-1]},
        {"roundFunctions": [g], "roundCycle": ["a"]},
        {"roundFunctions": [], "roundCycle": [0]},
    ]
    for extra in cases:
        p = payload(g, **extra)
        res = validate_cipher_graph(p)
        assert not res.ok, f"expected failure for {extra}"
        assert any(d.code == "E002_IO_COUNT" for d in res.diagnostics)

    p_last = payload(
        g,
        roundFunctions=[g],
        roundCycle=[0],
        isLastRoundDifferent=True,
    )
    res_last = validate_cipher_graph(p_last)
    assert not res_last.ok
    assert any(d.code == "E002_IO_COUNT" and "lastRoundFunction" in d.message for d in res_last.diagnostics)


# ---------------------------------------------------------------------- #
# 审稿回归：重复边
# ---------------------------------------------------------------------- #
def test_duplicate_edge_rejected():
    graph = {
        "version": 1,
        "nodes": [
            node("x0", "X0", "plain-var", bitwidth=8, mode="input"),
            node("x1", "X1", "plain-var", bitwidth=8, mode="input"),
            node("xor", "XOR", "xor", bitwidth=8),
            node("y0", "Y0", "plain-var", bitwidth=8, mode="output"),
            node("y1", "Y1", "plain-var", bitwidth=8, mode="output"),
        ],
        "edges": [
            edge("x0", "xor"),
            edge("x0", "xor"),
            edge("xor", "y0"),
            edge("x1", "y1"),
        ],
    }
    res = validate_cipher_graph(payload(graph))
    assert not res.ok
    dup_diags = [d for d in res.diagnostics if d.code == "E003_ARITY" and "重复边" in d.message]
    assert dup_diags
    # 重复边不得计入 XOR 入度
    assert any(d.code == "E003_ARITY" and d.node_id == "xor" for d in res.diagnostics)


# ---------------------------------------------------------------------- #
# 审稿回归：严格属性类型检查
# ---------------------------------------------------------------------- #
def test_strict_attribute_types_and_bitwidth():
    for bad_offset in (True, 3.5, "3"):
        res = validate_cipher_graph(
            payload(_graph_with_unary("rotate", bitwidth=8, offset=bad_offset, direction="left"))
        )
        assert not res.ok
        assert any(d.code == "E005_ATTR_RANGE" and d.node_id == "op" for d in res.diagnostics)

    for bad_offset in (True, 3.5):
        res = validate_cipher_graph(
            payload(_graph_with_unary("rotate", bitwidth=8, offset=bad_offset, direction="left"))
        )
        assert any(d.code == "E005_ATTR_RANGE" for d in res.diagnostics)

    for bad_table in ([True, 1, 2, 3], [0, 1.0, 2, 3]):
        res = validate_cipher_graph(
            payload(_graph_with_unary("permute", bitwidth=4, permTable=bad_table), block_size=8, branch_num=2)
        )
        assert not res.ok
        assert any(d.code == "E005_ATTR_RANGE" for d in res.diagnostics)

    for bad_sbox in ([True] + list(PRESENT_SBOX[1:]), [1.0] + list(PRESENT_SBOX[1:])):
        res = validate_cipher_graph(
            payload(
                _graph_with_unary("sbox", bitwidth=4, sboxType="custom", customTable=bad_sbox),
                block_size=8,
                branch_num=2,
            )
        )
        assert not res.ok
        assert any(d.code == "E005_ATTR_RANGE" for d in res.diagnostics)

    for bad_bw in (True, 1.5, 0, -8):
        res = validate_cipher_graph(
            payload(_graph_with_unary("rotate", bitwidth=bad_bw, offset=1, direction="left"))
        )
        assert not res.ok
        assert any(d.code == "E004_WIDTH_MISMATCH" for d in res.diagnostics)
