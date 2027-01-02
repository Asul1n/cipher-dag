"""STPSolver.run_fixed_path 单元测试。"""
from unittest.mock import patch
import pytest
from cipher_dag.services.solvers.stp_solver import STPSolver, STPTimeoutError


CVC_FIXED = """
input1_r1 : BITVECTOR(32);
output1_r2 : BITVECTOR(32);
v_sbox_node_a_r1 : BITVECTOR(8);
total_weight : BITVECTOR(16);
QUERY(FALSE);
COUNTEREXAMPLE;
"""


def _model(diff, weight):
    return {
        'input1_r1': diff,
        'v_sbox_node_a_r1': '0bin00000000',
        'total_weight': f'0hex{weight:04x}',
    }


class TestRunFixedPath:
    def test_blocks_on_intermediate_vars(self):
        """阻断约束应基于中间变量（v_*_r*），且第二次调用注入阻断。"""
        solver = STPSolver(timeout=5)
        s1, s2 = _model('0hex00000001', 32), _model('0hex00000002', 33)
        calls = {"n": 0}

        def fake_call(cvc):
            calls["n"] += 1
            if calls["n"] == 1:
                return "SAT", s1
            if calls["n"] == 2:
                assert 'ASSERT(NOT((v_sbox_node_a_r1' in cvc
                return "SAT", s2
            return "UNSAT", None

        with patch.object(solver, "_call_stp", side_effect=fake_call):
            results = solver.run_fixed_path(CVC_FIXED, limit=5)

        assert len(results) == 2
        assert results[0]['total_weight'] == '0hex0020'
        assert results[1]['total_weight'] == '0hex0021'

    def test_stops_on_unsat(self):
        """无更多轨迹时返回已收集结果（空列表）。"""
        solver = STPSolver(timeout=5)
        with patch.object(solver, "_call_stp", return_value=("UNSAT", None)):
            assert solver.run_fixed_path(CVC_FIXED, limit=5) == []

    def test_preserves_partial_results_on_timeout(self):
        """超时保留已收集轨迹。"""
        solver = STPSolver(timeout=5)
        s1 = _model('0hex00000001', 32)
        calls = {"n": 0}

        def fake_call(cvc):
            calls["n"] += 1
            if calls["n"] == 1:
                return "SAT", s1
            raise STPTimeoutError("超时")

        with patch.object(solver, "_call_stp", side_effect=fake_call):
            with pytest.raises(STPTimeoutError) as exc:
                solver.run_fixed_path(CVC_FIXED, limit=5)
        assert len(exc.value.partial_results) == 1

    def test_respects_limit(self):
        """枚举受 limit 约束。"""
        solver = STPSolver(timeout=5)
        s1 = _model('0hex00000001', 32)

        with patch.object(solver, "_call_stp", return_value=("SAT", s1)):
            results = solver.run_fixed_path(CVC_FIXED, limit=3)
        assert len(results) == 3
