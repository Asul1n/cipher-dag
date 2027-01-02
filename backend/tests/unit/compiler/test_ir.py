"""IR 不可变性与深度可哈希性测试。"""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from cipher_dag.compiler import (
    BoundaryKind,
    IRConstraint,
    IRNode,
    IRProgram,
    IRValue,
    OpKind,
    apply_boundaries,
    fixed_bits,
    fixed_value,
    lower_to_ir,
    nonzero_input,
    weight_upper,
)
from cipher_dag.compiler.ir import _freeze

from ._fixtures import edge, node, payload

PRESENT_SBOX = [0xC, 0x5, 0x6, 0xB, 0x9, 0x0, 0xA, 0xD, 0x3, 0xE, 0xF, 0x8, 0x4, 0x7, 0x1, 0x2]


def _sbox_permute_payload() -> dict:
    """2 分支 4-bit 图：X0 -> SBOX -> PERMUTE -> Y0, X1 -> Y1。"""
    graph = {
        "version": 1,
        "nodes": [
            node("x0", "X0", "plain-var", bitwidth=4, mode="input"),
            node("x1", "X1", "plain-var", bitwidth=4, mode="input"),
            node(
                "sb0",
                "S0",
                "sbox",
                bitwidth=4,
                sboxType="custom",
                customTable=PRESENT_SBOX,
            ),
            node("pm0", "P0", "permute", bitwidth=4, permTable=[1, 0, 3, 2]),
            node("y0", "Y0", "plain-var", bitwidth=4, mode="output"),
            node("y1", "Y1", "plain-var", bitwidth=4, mode="output"),
        ],
        "edges": [
            edge("x0", "sb0"),
            edge("sb0", "pm0"),
            edge("pm0", "y0"),
            edge("x1", "y1"),
        ],
    }
    return payload(graph, round_num=2, block_size=8, branch_num=2)


def test_ir_program_with_nested_tables_is_hashable_and_immutable():
    prog = lower_to_ir(_sbox_permute_payload())

    # 整棵 IRProgram 可哈希（含 SBOX 表、PERMUTE 表、io_map、round_links）
    digest = hash(prog)
    assert isinstance(digest, int)
    assert hash(prog) == digest

    sbox_nodes = [n for r in prog.rounds for n in r.nodes if n.op == OpKind.SBOX]
    perm_nodes = [n for r in prog.rounds for n in r.nodes if n.op == OpKind.PERMUTE]
    assert sbox_nodes and perm_nodes
    assert sbox_nodes[0].attr("sbox_table") == tuple(PRESENT_SBOX)
    assert isinstance(sbox_nodes[0].attr("sbox_table"), tuple)
    assert perm_nodes[0].attr("perm_table") == (1, 0, 3, 2)
    assert isinstance(perm_nodes[0].attr("perm_table"), tuple)
    # 每个 IRNode 可独立哈希
    for rnd in prog.rounds:
        for ir_node in rnd.nodes:
            hash(ir_node)

    # 不可变：修改任意字段抛 FrozenInstanceError
    with pytest.raises(FrozenInstanceError):
        prog.algorithm_name = "changed"  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        prog.rounds[0].template_index = 99  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        sbox_nodes[0].attrs = ()  # type: ignore[misc]


def test_same_input_produces_equal_ir_and_hash():
    a = lower_to_ir(_sbox_permute_payload())
    b = lower_to_ir(_sbox_permute_payload())
    assert a == b
    assert hash(a) == hash(b)

    # 结构完全一致且 io_map 为不可变嵌套元组
    assert isinstance(a.io_map, tuple)
    assert all(isinstance(k, str) and isinstance(v, tuple) for k, v in a.io_map)
    assert a.io_map == (("inputs", ("x0", "x1")), ("outputs", ("y0", "y1")))


def test_ir_node_normalizes_list_attrs_to_hashable_tuples():
    value = IRValue(name="v", width=4, round_idx=1, source_node_id="n", role="intermediate")
    node_obj = IRNode(
        id="r1_n",
        op=OpKind.SBOX,
        round_idx=1,
        inputs=(value,),
        outputs=(value,),
        attrs=(("sbox_table", list(range(16))),),
        source_node_id="n",
    )
    assert isinstance(node_obj.attr("sbox_table"), tuple)
    assert hash(node_obj) == hash(node_obj)


def test_constraint_fields_and_program_hashable_after_boundaries():
    prog = lower_to_ir(_sbox_permute_payload())
    constraints = [
        nonzero_input(prog, branches=[1]),
        fixed_value(prog.rounds[0].inputs[0], "0f"),
        fixed_bits(prog.rounds[-1].outputs[0], [(0, 1), (3, 0)]),
        weight_upper(prog, 7),
    ]
    bounded = apply_boundaries(prog, constraints)
    assert len(bounded.constraints) == 4
    assert [c.kind for c in bounded.constraints] == [
        BoundaryKind.NONZERO_INPUT,
        BoundaryKind.FIXED_VALUE,
        BoundaryKind.FIXED_BITS,
        BoundaryKind.WEIGHT_UPPER,
    ]
    assert bounded.constraints[2].bit_map == ((0, 1), (3, 0))
    assert isinstance(bounded.constraints[2].bit_map, tuple)
    hash(bounded)

    # 原程序保持不变
    assert prog.constraints == ()
    assert bounded != prog

    # 直接构造的约束同样不可变且可哈希
    c = IRConstraint(kind=BoundaryKind.NONZERO_INPUT, targets=(IRValue("v", 8, 1, "n", "input"),))
    with pytest.raises(FrozenInstanceError):
        c.bound = 1  # type: ignore[misc]
    hash(c)


def test_freeze_helper_recursively_converts_containers():
    assert _freeze({"a": [1, [2, 3]], "b": {4}}) == (("a", (1, (2, 3))), ("b", (4,)))


def test_ir_constraint_bit_map_normalized_and_hashable():
    value = IRValue(name="v", width=8, round_idx=1, source_node_id="n", role="input")
    constraint = IRConstraint(
        kind=BoundaryKind.FIXED_BITS,
        targets=(value,),
        bit_map=[[0, 1], [1, 0]],
    )
    assert constraint.bit_map == ((0, 1), (1, 0))
    assert isinstance(constraint.bit_map, tuple)
    assert all(isinstance(item, tuple) for item in constraint.bit_map)
    assert isinstance(hash(constraint), int)

    prog = lower_to_ir(_sbox_permute_payload())
    bounded = apply_boundaries(
        prog,
        [
            IRConstraint(
                kind=BoundaryKind.FIXED_BITS,
                targets=(prog.rounds[0].inputs[0],),
                bit_map=[[0, 1], [1, 0]],
            )
        ],
    )
    hash(bounded)


@pytest.mark.parametrize(
    "bit_map",
    [
        [[0, True]],
        [[True, 1]],
        [[0.0, 1]],
        [[0, 1.0]],
        [[-1, 0]],
        [[0, 2]],
        [[0, 1], [0, 0]],
        [[0]],
    ],
)
def test_ir_constraint_bit_map_rejects_invalid_entries(bit_map):
    value = IRValue(name="v", width=8, round_idx=1, source_node_id="n", role="input")
    with pytest.raises(ValueError):
        IRConstraint(kind=BoundaryKind.FIXED_BITS, targets=(value,), bit_map=bit_map)
