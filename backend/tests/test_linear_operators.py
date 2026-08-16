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
