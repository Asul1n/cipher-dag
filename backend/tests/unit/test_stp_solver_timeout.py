"""STPSolver 超时行为单元测试。

验证 _call_stp 超时抛 STPTimeoutError，而不是返回 "TIMEOUT" 字符串；
并验证 all-sat 模式保留超时前已收集的部分路径。
"""

import subprocess
from unittest.mock import patch

import pytest

from services.solvers.stp_solver import STPSolver, STPTimeoutError
from schemas.analysis_schema import SearchConfig, SearchMode


CVC_SAMPLE = """
input1_r1 : BITVECTOR(32);
QUERY(FALSE);
COUNTEREXAMPLE;
"""


class TestSTPTimeout:
    def test_call_stp_timeout_raises_not_string(self):
        """超时应抛 STPTimeoutError，而不是返回字符串 'TIMEOUT'。"""
        solver = STPSolver(timeout=5)

        with patch("subprocess.run", side_effect=subprocess.TimeoutExpired(cmd="stp", timeout=5)):
            with pytest.raises(STPTimeoutError):
                solver._call_stp(CVC_SAMPLE)

    def test_single_mode_propagates_timeout(self):
        """SINGLE 模式超时应向上传播异常，而不是返回空解。"""
        solver = STPSolver(timeout=5)
        config = SearchConfig(mode=SearchMode.SINGLE, params={})

        with patch("subprocess.run", side_effect=subprocess.TimeoutExpired(cmd="stp", timeout=5)):
            with pytest.raises(STPTimeoutError):
                solver.solve(CVC_SAMPLE, config, algorithm_name="Test", branch_num=2, round_num=1)

    def test_all_sat_preserves_partial_results_on_timeout(self):
        """all-sat 超时前已收集的路径应保留在异常里。"""
        solver = STPSolver(timeout=5)
        config = SearchConfig(mode=SearchMode.ALL_SAT, params={"limit": 5})

        # 前两次调用返回 SAT（带模型），第三次超时
        sat_model = {"input1_r1": "0bin0001", "total_weight": "0hex0001"}
        real_call = solver._call_stp

        call_count = {"n": 0}

        def fake_call(cvc):
            call_count["n"] += 1
            if call_count["n"] <= 2:
                return "SAT", dict(sat_model)
            raise STPTimeoutError("STP 求解超时 (>5s)")

        with patch.object(solver, "_call_stp", side_effect=fake_call):
            with pytest.raises(STPTimeoutError) as exc_info:
                solver.solve(CVC_SAMPLE, config, algorithm_name="Test", branch_num=2, round_num=1)

        # 超时前已收集 2 条路径
        assert len(exc_info.value.partial_results) == 2
