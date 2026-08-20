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


def test_rotate_ignores_mismatched_bitwidth():
    """rotate 走 validate=False：节点 bitwidth 与字宽不一致不报错，仍生成移位。"""
    from app.services.operators import OperatorRegistry
    backend = _backend(block_size=32, branch_number=2)  # word_size=16
    rotate = OperatorRegistry.get_handler("rotate", namespace="stp/linear")
    rotate(backend, "dst_r1", ["src_r1"],
           {"offset": 3, "direction": "left", "bitwidth": 8})
    assert any("<<" in c for c in backend.constraints)
