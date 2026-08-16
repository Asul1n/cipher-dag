# backend/tests/test_stp_solver_weights.py
"""STP 求解器权重上界推导测试。"""
from services.solvers.stp_solver import STPSolver


def test_compute_max_weight_sums_weight_constants():
    """线性 CVC 的 weight_* 常量之和 = 理论最大权重。"""
    cvc = """
    weight_v_modadd_node_A_r1 : BITVECTOR(16);
    weight_v_modadd_node_B_r1 : BITVECTOR(16);
    ASSERT(weight_v_modadd_node_A_r1 = 0hex0010);
    ASSERT(weight_v_modadd_node_B_r1 = 0hex0008);
    total_weight : BITVECTOR(16);
    ASSERT(total_weight = BVPLUS(16, weight_v_modadd_node_A_r1, weight_v_modadd_node_B_r1));
    """
    assert STPSolver._compute_max_weight(cvc) == 0x10 + 0x08


def test_compute_max_weight_no_weight_constants_returns_zero():
    """无 weight_* 常量（如 diff 的 w_val_* 动态权重）→ 0，调用方回退默认。"""
    cvc = "a : BITVECTOR(8); ASSERT(a = 0bin00000000); QUERY(FALSE);"
    assert STPSolver._compute_max_weight(cvc) == 0
