# backend/tests/test_diff_search_fixes.py
"""差分搜索三个缺陷的回归测试（2026-09-20 诊断）。

根因：4 轮 Speck-32 最优差分（2^-5）在 optimal 模式能找到，但
  1. all_sat（前端"所有路径"）忽略 maxWeight、且不做权重最优化 →
     返回任意路径（实测权重 22~40），前端"最大概率"显示成 2^-22。
  2. stp_solver 日志用 64-weight 算概率 → 权重 5 打印成 2^-59。
  3. _compute_max_weight 只认 weight_*，差分权重变量是 w_val_* → 恒返回 0。
"""
import json
from pathlib import Path

from cipher_dag.services.analyzers.stp_diff_analyzer import StpDiffAnalyzer
from cipher_dag.services.solvers.stp_solver import STPSolver
from cipher_dag.schemas.analysis_schema import SearchConfig, SearchMode


def _speck32_cvc(rounds=4):
    lib_path = Path(__file__).resolve().parents[1] / "app" / "data" / "roundfunc_library.json"
    data = json.loads(lib_path.read_text(encoding="utf-8"))
    entry = next(e for e in data["entries"] if e["name"] == "Speck-32")
    payload = {
        "basicParams": {
            "algorithmName": "Speck-32",
            "roundNum": rounds,
            "blockSize": entry["branch_num"] * entry["bitwidth"],
            "branchNum": entry["branch_num"],
        },
        "roundFunction": entry["graph"],
    }
    return StpDiffAnalyzer(payload).parse()["cvc"]


def test_compute_max_weight_recognizes_w_val_vars():
    """差分权重变量名是 w_val_*（非 weight_*），上界推导必须认它。

    修复前 _compute_max_weight 对差分 CVC 恒返回 0 → 最优搜索回退 128。
    """
    cvc = """
    w_val_node_A_r1 : BITVECTOR(16);
    ASSERT(w_val_node_A_r1 = BVPLUS(16, 0bin000000000000000@zhi_A[1:1], 0bin000000000000000@zhi_A[2:2], 0bin000000000000000@zhi_A[3:3]));
    total_weight : BITVECTOR(16);
    ASSERT(total_weight = BVPLUS(16, w_val_node_A_r1));
    QUERY(FALSE);
    """
    assert STPSolver._compute_max_weight(cvc) == 3


def test_compute_max_weight_still_handles_weight_vars():
    """原有 weight_*（线性路径）行为不能被破坏。"""
    cvc = """
    weight_v_modadd_A_r1 : BITVECTOR(16);
    ASSERT(weight_v_modadd_A_r1 = BVPLUS(16, 0bin000000000000000@carry_a[1:1], 0bin000000000000000@carry_a[2:2]));
    QUERY(FALSE);
    """
    assert STPSolver._compute_max_weight(cvc) == 2


def test_all_sat_honors_max_weight():
    """all_sat（前端"所有路径"）必须遵守用户权重阈值。

    4 轮 Speck-32 最小权重为 5，故 maxWeight=5 时返回的每条路径权重都应是 5；
    修复前该模式完全忽略阈值，返回任意路径（权重 22~40）。
    """
    cvc = _speck32_cvc(4)
    solver = STPSolver(timeout=300, save_results=False)
    cfg = SearchConfig(mode=SearchMode.ALL_SAT,
                       params={'limit': 10, 'maxWeight': 5})
    out = solver.solve(cvc, cfg, algorithm_name='Speck-32', branch_num=2,
                       round_num=4, analysis_type='differential')
    assert out, "all_sat 应至少返回一条满足阈值的路径"
    weights = [int(s['total_weight'], 16) for s in out]
    assert max(weights) <= 5, f"存在超过阈值的路径: {weights}"


def test_diff_probability_log_is_2_pow_minus_weight(tmp_path):
    """差分概率日志应是 2^-w（w=总权重），而不是 2^-(64-w)。"""
    from loguru import logger

    cvc = _speck32_cvc(4)
    solver = STPSolver(timeout=300, save_results=True)
    solver.results_dir = tmp_path          # 避免污染仓库 generated_cvc
    msgs = []
    sink_id = logger.add(lambda m: msgs.append(str(m)), format="{message}")
    try:
        cfg = SearchConfig(mode=SearchMode.OPTIMAL,
                           params={'maxWeight': 128, 'step': 1})
        out = solver.solve(cvc, cfg, algorithm_name='Speck-32', branch_num=2,
                           round_num=4, analysis_type='differential')
    finally:
        logger.remove(sink_id)

    assert out and int(out[0]['total_weight'], 16) == 5
    joined = "\n".join(msgs)
    assert "差分概率: 2^-5" in joined
    assert "2^-59" not in joined
