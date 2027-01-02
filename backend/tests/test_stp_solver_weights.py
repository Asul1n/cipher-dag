# backend/tests/test_stp_solver_weights.py
"""STP 求解器权重上界推导测试。"""
from cipher_dag.services.solvers.stp_solver import STPSolver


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


def test_compute_max_weight_counts_bvplus_terms():
    """动态权重 weight_x = BVPLUS(16, <bit terms>) → 上界按项数计；total_weight 聚合不重复计。"""
    cvc = """
    carry_a : BITVECTOR(17);
    weight_v_modadd_node_A_r1 : BITVECTOR(16);
    ASSERT(weight_v_modadd_node_A_r1 = BVPLUS(16, 0bin000000000000000@carry_a[1:1], 0bin000000000000000@carry_a[2:2], 0bin000000000000000@carry_a[3:3]));
    total_weight : BITVECTOR(16);
    ASSERT(total_weight = BVPLUS(16, weight_v_modadd_node_A_r1));
    QUERY(FALSE);
    """
    assert STPSolver._compute_max_weight(cvc) == 3


def test_normalize_solver_params_camelcase():
    """前端 camelCase maxWeight → 后端 snake_case max_weight（snake 优先，不覆盖）。"""
    norm = STPSolver._normalize_solver_params({'maxWeight': 4, 'step': 2})
    assert norm['max_weight'] == 4
    assert norm['maxWeight'] == 4
    assert norm['step'] == 2


def test_normalize_solver_params_prefers_existing_snake():
    """已有 snake_case 键时不被 camelCase 覆盖。"""
    norm = STPSolver._normalize_solver_params({'maxWeight': 4, 'max_weight': 8})
    assert norm['max_weight'] == 8
