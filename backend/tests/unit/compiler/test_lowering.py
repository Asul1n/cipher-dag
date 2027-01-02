"""Lowering 多轮展开与 BoundaryPass 测试。"""

from __future__ import annotations

import pytest

from cipher_dag.compiler import (
    BoundaryKind,
    BoundaryPass,
    CompileError,
    OpKind,
    apply_boundaries,
    fixed_bits,
    fixed_value,
    lower_to_ir,
    nonzero_input,
    weight_upper,
)

from ._fixtures import basic, edge, node, passthrough_graph, payload


def _tagged_graph(tag: str) -> dict:
    """带 tag 的 2 分支图，用于验证多模板调度选择。"""
    return {
        "version": 1,
        "nodes": [
            node(f"{tag}_x0", "X0", "plain-var", bitwidth=8, mode="input"),
            node(f"{tag}_x1", "X1", "plain-var", bitwidth=8, mode="input"),
            node(f"{tag}_y0", "Y0", "plain-var", bitwidth=8, mode="output"),
            node(f"{tag}_y1", "Y1", "plain-var", bitwidth=8, mode="output"),
        ],
        "edges": [
            edge(f"{tag}_x0", f"{tag}_y0"),
            edge(f"{tag}_x1", f"{tag}_y1"),
        ],
    }


def _cycle_payload() -> dict:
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
    return payload(graph)


def test_lower_single_template_multi_round():
    graph = {
        "version": 1,
        "nodes": [
            node("x0", "X0", "plain-var", bitwidth=8, mode="input"),
            node("x1", "X1", "plain-var", bitwidth=8, mode="input"),
            node("rot", "ROT", "rotate", bitwidth=8, offset=3, direction="left"),
            node("y0", "Y0", "plain-var", bitwidth=8, mode="output"),
            node("y1", "Y1", "plain-var", bitwidth=8, mode="output"),
        ],
        "edges": [
            edge("x0", "rot"),
            edge("rot", "y0"),
            edge("x1", "y1"),
        ],
    }
    p = payload(graph, round_num=3, block_size=16, branch_num=2)
    prog = lower_to_ir(p)

    assert prog.algorithm_name == "TestCipher"
    assert prog.block_size == 16
    assert prog.branch_num == 2
    assert prog.word_width == 8
    assert prog.round_num == 3
    assert len(prog.rounds) == 3
    assert [r.round_idx for r in prog.rounds] == [1, 2, 3]
    assert [r.template_index for r in prog.rounds] == [0, 0, 0]

    # 每轮节点都生成确定性 SSA 名称
    r1 = prog.rounds[0]
    assert [v.name for v in r1.inputs] == ["input1_r1", "input2_r1"]
    assert [v.name for v in r1.outputs] == ["output1_r1", "output2_r1"]
    rot_nodes = [n for n in r1.nodes if n.op == OpKind.ROTATE]
    assert len(rot_nodes) == 1
    assert rot_nodes[0].attr("offset") == 3
    assert rot_nodes[0].attr("direction") == "left"
    assert rot_nodes[0].outputs[0].name == "v_rotate_rot_r1"

    # round_links：上一轮 outputs[i] -> 下一轮 inputs[i]
    assert len(prog.round_links) == (3 - 1) * 2
    for i, (out_val, in_val) in enumerate(prog.round_links):
        r_idx = i // 2
        branch = i % 2
        assert out_val == prog.rounds[r_idx].outputs[branch]
        assert in_val == prog.rounds[r_idx + 1].inputs[branch]
        assert out_val.name == f"output{branch + 1}_r{r_idx + 1}"
        assert in_val.name == f"input{branch + 1}_r{r_idx + 2}"

    # io_map 是不可变嵌套元组
    assert isinstance(prog.io_map, tuple)
    assert prog.io_map == (("inputs", ("x0", "x1")), ("outputs", ("y0", "y1")))
    assert all(isinstance(v, tuple) for _, v in prog.io_map)
    assert prog.constraints == ()
    hash(prog)


def test_lower_multi_template_round_cycle_and_last_round():
    a = _tagged_graph("A")
    b = _tagged_graph("B")
    z = _tagged_graph("Z")
    p = payload(
        a,
        round_num=5,
        block_size=16,
        branch_num=2,
        roundFunctions=[a, b],
        roundCycle=[0, 1],
        isLastRoundDifferent=True,
        lastRoundFunction=z,
    )
    prog = lower_to_ir(p)

    assert len(prog.rounds) == 5
    assert [r.template_index for r in prog.rounds] == [0, 1, 0, 1, 2]
    expected_prefixes = ["A", "B", "A", "B", "Z"]
    for rnd, prefix in zip(prog.rounds, expected_prefixes):
        assert rnd.inputs[0].source_node_id == f"{prefix}_x0"
        assert rnd.outputs[0].source_node_id == f"{prefix}_y0"
        assert all(n.source_node_id.startswith(f"{prefix}_") for n in rnd.nodes)

    # 跨轮首尾对齐
    assert len(prog.round_links) == (5 - 1) * 2
    for r_idx in range(4):
        assert prog.round_links[r_idx * 2] == (
            prog.rounds[r_idx].outputs[0],
            prog.rounds[r_idx + 1].inputs[0],
        )
        assert prog.round_links[r_idx * 2 + 1] == (
            prog.rounds[r_idx].outputs[1],
            prog.rounds[r_idx + 1].inputs[1],
        )
    # io_map outputs 取末轮模板节点
    assert prog.io_map == (("inputs", ("A_x0", "A_x1")), ("outputs", ("Z_y0", "Z_y1")))
    hash(prog)


def test_lower_multi_template_without_last_round():
    a = _tagged_graph("A")
    b = _tagged_graph("B")
    p = payload(
        a,
        round_num=4,
        block_size=16,
        branch_num=2,
        roundFunctions=[a, b],
        roundCycle=[1, 0],
    )
    prog = lower_to_ir(p)
    assert [r.template_index for r in prog.rounds] == [1, 0, 1, 0]


def test_boundary_pass_injects_all_four_constraint_kinds():
    prog = lower_to_ir(payload(passthrough_graph(), round_num=2))

    c_nonzero = nonzero_input(prog, branches=[1])
    c_fixed = fixed_value(prog.rounds[0].inputs[1], "ff")
    c_bits = fixed_bits(prog.rounds[-1].outputs[0], [(0, 1), (7, 0)])
    c_weight = weight_upper(prog, 12)

    bounded = apply_boundaries(prog, [c_nonzero, c_fixed, c_bits, c_weight])

    assert prog.constraints == ()
    assert len(bounded.constraints) == 4
    assert set(c.kind for c in bounded.constraints) == {
        BoundaryKind.NONZERO_INPUT,
        BoundaryKind.FIXED_VALUE,
        BoundaryKind.FIXED_BITS,
        BoundaryKind.WEIGHT_UPPER,
    }
    assert bounded.constraints[0].targets == (prog.rounds[0].inputs[0],)
    assert bounded.constraints[1].hex_value == "ff"
    assert bounded.constraints[2].bit_map == ((0, 1), (7, 0))
    assert bounded.constraints[3].bound == 12
    assert bounded.rounds == prog.rounds
    hash(bounded)

    # BoundaryPass 包装与链式追加
    bounded2 = BoundaryPass.apply(prog, [c_nonzero])
    assert len(bounded2.constraints) == 1
    bounded3 = BoundaryPass.apply(bounded2, [c_weight])
    assert [c.kind for c in bounded3.constraints] == [
        BoundaryKind.NONZERO_INPUT,
        BoundaryKind.WEIGHT_UPPER,
    ]


def test_lower_invalid_graph_raises_compile_error():
    with pytest.raises(CompileError) as exc_info:
        lower_to_ir(_cycle_payload())
    err = exc_info.value
    assert isinstance(err, ValueError)
    assert isinstance(err.diagnostics, tuple)
    codes = {d.code for d in err.diagnostics}
    assert "E001_CYCLE" in codes
    assert {d.node_id for d in err.diagnostics if d.code == "E001_CYCLE"} == {"a", "b"}


def test_lower_width_mismatch_raises_compile_error():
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
    with pytest.raises(CompileError) as exc_info:
        lower_to_ir(payload(graph))
    assert any(d.code == "E004_WIDTH_MISMATCH" for d in exc_info.value.diagnostics)


def test_lower_constraints_argument_preserved():
    prog0 = lower_to_ir(payload(passthrough_graph()))
    constraint = nonzero_input(prog0.rounds[0].inputs[0])
    prog1 = lower_to_ir(payload(passthrough_graph()), constraints=[constraint])
    assert prog1.constraints == (constraint,)


def test_fixed_value_validates_hex_and_normalizes_prefix():
    prog = lower_to_ir(payload(passthrough_graph()))
    target = prog.rounds[0].inputs[0]

    assert fixed_value(target, "0xFF").hex_value == "ff"
    assert fixed_value(target, "0hex0f").hex_value == "0f"

    for bad in ("", "   ", "0x", "0hex", "zz", "0x100", "-1"):
        with pytest.raises(ValueError):
            fixed_value(target, bad)
    with pytest.raises(ValueError):
        fixed_value(target, None)
    with pytest.raises(ValueError):
        fixed_value(target, 255)  # type: ignore[arg-type]


def test_fixed_bits_validates_strict_ints_and_width():
    prog = lower_to_ir(payload(passthrough_graph()))
    target = prog.rounds[-1].outputs[0]

    assert fixed_bits(target, [(0, 1), (7, 0)]).bit_map == ((0, 1), (7, 0))
    for bad in (
        [(True, 1)],
        [(0, True)],
        [(0.0, 1)],
        [(0, 1.0)],
        [(-1, 0)],
        [(8, 0)],
        [(0, 2)],
        [(1, 0), (1, 1)],
    ):
        with pytest.raises(ValueError):
            fixed_bits(target, bad)


def test_weight_upper_rejects_non_strict_ints():
    prog = lower_to_ir(payload(passthrough_graph()))
    for bad in (-1, True, False, 1.5, "3", None):
        with pytest.raises(ValueError):
            weight_upper(prog, bad)  # type: ignore[arg-type]
    assert weight_upper(prog, 0).bound == 0


def test_apply_boundaries_validates_constraint_fields_and_targets():
    from cipher_dag.compiler import IRConstraint, IRValue

    prog = lower_to_ir(payload(passthrough_graph()))
    target = prog.rounds[0].inputs[0]
    foreign = IRValue(name="foreign", width=8, round_idx=1, source_node_id="ghost", role="input")

    bad_constraints = [
        IRConstraint(kind=BoundaryKind.FIXED_VALUE, targets=(target,)),
        IRConstraint(kind=BoundaryKind.FIXED_VALUE, targets=(target,), hex_value=""),
        IRConstraint(kind=BoundaryKind.FIXED_VALUE, targets=(target,), hex_value="zz"),
        IRConstraint(kind=BoundaryKind.FIXED_VALUE, targets=(target,), hex_value="0x100"),
        IRConstraint(kind=BoundaryKind.FIXED_BITS, targets=(target,), bit_map=((8, 0),)),
        IRConstraint(kind=BoundaryKind.WEIGHT_UPPER, targets=(target,)),
        IRConstraint(kind=BoundaryKind.WEIGHT_UPPER, targets=(target,), bound=-1),
        IRConstraint(kind=BoundaryKind.WEIGHT_UPPER, targets=(target,), bound=True),  # type: ignore[arg-type]
        IRConstraint(kind=BoundaryKind.NONZERO_INPUT, targets=(foreign,)),
        IRConstraint(kind="bogus", targets=(target,)),  # type: ignore[arg-type]
    ]
    for constraint in bad_constraints:
        with pytest.raises(ValueError):
            apply_boundaries(prog, [constraint])
        with pytest.raises(ValueError):
            BoundaryPass.apply(prog, [constraint])

    # 合法直接构造的约束会被归一化后注入
    ok = apply_boundaries(
        prog,
        [IRConstraint(kind=BoundaryKind.FIXED_VALUE, targets=(target,), hex_value="0xAB")],
    )
    assert ok.constraints[0].hex_value == "ab"


def test_lower_invalid_basic_params_raises_compile_error():
    for bad_basic in (
        {"blockSize": 16, "branchNum": 0, "roundNum": 1},
        {"blockSize": 0, "branchNum": 2, "roundNum": 1},
        {"blockSize": 16, "branchNum": 2, "roundNum": 0},
        {"blockSize": 16, "branchNum": 2, "roundNum": "abc"},
        {"blockSize": 16, "branchNum": True, "roundNum": 1},
    ):
        p = payload(passthrough_graph())
        p["basicParams"] = bad_basic
        with pytest.raises(CompileError):
            lower_to_ir(p)
