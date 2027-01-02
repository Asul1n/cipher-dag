"""STPSolver 二分最优权重搜索测试。"""
import re
from unittest.mock import patch

from cipher_dag.services.exporters.extractor import parse_weight_value
from cipher_dag.services.solvers.stp_solver import STPSolver, STPTimeoutError


def _extract_weight_bound(cvc: str):
    """从注入的 BVLE(total_weight, 0hexxxxx) 提取权重上界。"""
    m = re.search(r'BVLE\(total_weight, 0hex([0-9a-f]{4})\)', cvc)
    assert m, f"未找到 BVLE 注入约束: {cvc[-300:]}"
    return int(m.group(1), 16)


def test_binary_search_finds_min_weight_fast():
    """真实最小权重=5：二分在 ≤8 次调用内找到最小权重解。"""
    solver = STPSolver(timeout=60)
    calls = {"n": 0}

    def fake_call(cvc):
        calls["n"] += 1
        w = _extract_weight_bound(cvc)
        return ("SAT", {"total_weight": f"0hex{w:04x}"}) if w >= 5 else ("UNSAT", None)

    with patch.object(solver, "_call_stp", side_effect=fake_call):
        result = solver._run_optimal_search_binary("CVC...", 128)

    assert calls["n"] <= 8  # ceil(log2(129)) + 1
    assert result, "应找到解"
    w = parse_weight_value(result[0]["total_weight"])
    assert w >= 5


def test_binary_search_no_solution_returns_empty():
    """上界内无解 → 返回 []。"""
    solver = STPSolver(timeout=60)
    with patch.object(solver, "_call_stp", return_value=("UNSAT", None)):
        result = solver._run_optimal_search_binary("CVC", 128)
    assert result == []


def test_binary_search_timeout_propagates():
    """超时应向上传播 STPTimeoutError（与线性最优一致）。"""
    solver = STPSolver(timeout=5)
    with patch.object(solver, "_call_stp", side_effect=STPTimeoutError("timeout")):
        try:
            solver._run_optimal_search_binary("CVC", 128)
            assert False, "应抛 STPTimeoutError"
        except STPTimeoutError:
            pass
