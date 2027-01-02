# backend/tests/test_linear_operators.py
from cipher_dag.services.operators import OperatorRegistry
from cipher_dag.core.backend_context import StpBackendContext
from cipher_dag.schemas.cipher_config import CipherConfig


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


def test_modadd_carry_model():
    """MODADD 进位感知模型：声明 carry 向量、8 条进位不等式、动态权重（非常量）。"""
    backend = _backend(block_size=32, branch_number=2)  # word_size=16
    handler = OperatorRegistry.get_handler("modadd", namespace="stp/linear")
    handler(backend, "dst_r1", ["x_r1", "y_r1"], {"bitwidth": 16})

    declarations = " ".join(backend.declarations)
    constraints = " ".join(backend.constraints)

    # 进位向量声明（16 位加法 → 17 位 carry）
    assert "carry_dst_r1 : BITVECTOR(17);" in declarations
    # 最高位进位固定 0
    assert "ASSERT(carry_dst_r1[16:16] = 0bin0);" in constraints
    # 进位不等式存在，不再用 z = x ⊕ y 的简化近似
    assert "BVGE" in constraints
    assert "ASSERT(dst_r1 = BVXOR(x_r1, y_r1));" not in constraints
    # 权重是动态 BVPLUS，非常量
    assert "ASSERT(weight_dst_r1 = BVPLUS(16," in constraints
    assert "0hex0008" not in constraints
    assert len(backend.weight_vars) == 1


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


def test_modadd_weight_bits_mapped():
    """权重 BVPLUS 项来自 carry[1]..carry[width-1]，不含第 0 位与最高进位。"""
    backend = _backend(block_size=32, branch_number=2)  # word_size=16
    handler = OperatorRegistry.get_handler("modadd", namespace="stp/linear")
    handler(backend, "dst_r1", ["x_r1", "y_r1"], {"bitwidth": 16})

    wline = next(c for c in backend.constraints if c.startswith("ASSERT(weight_dst_r1"))
    assert "carry_dst_r1[0:0]" not in wline           # 不含第 0 位
    assert "carry_dst_r1[16:16]" not in wline          # 不含最高进位
    for j in range(1, 16):
        assert f"carry_dst_r1[{j}:{j}]" in wline       # 含 1..15
