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
