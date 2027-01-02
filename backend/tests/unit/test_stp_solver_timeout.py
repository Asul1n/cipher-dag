"""STPSolver 超时行为单元测试。

验证 _call_stp 超时抛 STPTimeoutError，而不是返回 "TIMEOUT" 字符串；
并验证 all-sat 模式保留超时前已收集的部分路径。
"""

import subprocess
from unittest.mock import patch

import pytest

from cipher_dag.services.solvers.stp_solver import STPSolver, STPTimeoutError
from cipher_dag.schemas.analysis_schema import SearchConfig, SearchMode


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


class TestTotalDeadline:
    """整体求解预算：多次 STP 调用的总时长被 self.timeout 约束。"""

    def test_all_sat_stops_within_total_deadline(self):
        import time as time_mod
        solver = STPSolver(timeout=0.5)
        config = SearchConfig(mode=SearchMode.ALL_SAT, params={"limit": 100})

        def slow_subprocess(*args, **kwargs):
            time_mod.sleep(0.4)  # 每次 400ms，第 3 次调用时总预算已耗尽
            class P:
                stdout = "Invalid.\nASSERT(input1_r1 := 0bin0001);\n"
                stderr = ""
            return P()

        start = time_mod.monotonic()
        with patch("subprocess.run", side_effect=slow_subprocess):
            with pytest.raises(STPTimeoutError):
                solver.solve(CVC_SAMPLE, config, algorithm_name="T", branch_num=2, round_num=1)
        elapsed = time_mod.monotonic() - start

        # 总时长应接近并受 0.5s 预算约束（允许 subprocess 的 1s 下限带来少量溢出）
        assert elapsed < 2.0, f"总时长 {elapsed:.2f}s 远超预算"

    def test_fixed_path_respects_deadline_budget(self):
        """固定路径直接调用 run_fixed_path 时，通过 deadline_budget() 仍受总超时约束。"""
        import time as time_mod
        cvc_with_mid = """
input1_r1 : BITVECTOR(32);
v_xor_1_r1 : BITVECTOR(32);
QUERY(FALSE);
COUNTEREXAMPLE;
"""
        solver = STPSolver(timeout=0.3)

        def slow_subprocess(*args, **kwargs):
            time_mod.sleep(0.25)
            class P:
                stdout = "Invalid.\nASSERT(v_xor_1_r1 := 0hex00000001);\n"
                stderr = ""
            return P()

        with patch("subprocess.run", side_effect=slow_subprocess):
            with pytest.raises(STPTimeoutError) as exc_info:
                with solver.deadline_budget():
                    solver.run_fixed_path(cvc_with_mid, limit=50)
        # 至少收集了 1 条路径后在预算耗尽时立刻抛出超时，且预算退出后恢复为 None
        assert len(exc_info.value.partial_results) >= 1
        assert solver._deadline is None
