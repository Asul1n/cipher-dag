# backend/tests/test_all_sat_ordered.py
""""所有路径"模式：按权重升序枚举全部特征。

背景（2026-09-20）：旧实现只阻断输入差分（每个输入差分仅返回任意一条），且
STP 返回顺序任意 —— 实测 Speck-32 4 轮阈值<=10 枚举 500 条时**漏掉权重 5 的最优
特征**（最小只到 7），前端"最大概率"因此失真。改为逐权重升序 + 全变量阻断。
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


def _enum(limit, max_weight, rounds=4):
    solver = STPSolver(timeout=300, save_results=False)
    cfg = SearchConfig(mode=SearchMode.ALL_SAT,
                       params={'limit': limit, 'maxWeight': max_weight})
    return solver.solve(_speck32_cvc(rounds), cfg, algorithm_name='Speck-32',
                        branch_num=2, round_num=rounds,
                        analysis_type='differential')


def test_all_sat_weight_ascending_best_first():
    """被 limit 截断时，留下的必须是权重最小的那批，且最优特征（2^-5）在其中。

    旧实现不排序：阈值<=10 枚举 500 条都漏掉权重 5。
    """
    out = _enum(limit=3, max_weight=8)
    weights = [int(s['total_weight'], 16) for s in out]
    assert len(weights) == 3
    assert weights == sorted(weights), f"未按权重升序: {weights}"
    assert weights[0] == 5, f"最优特征（权重 5）必须排在最前: {weights}"


def test_all_sat_exhaustive_within_threshold():
    """阈值内枚举完整：Speck-32 4 轮权重<=6 时共 8 条特征（1 条 w=5 + 7 条 w=6）。"""
    out = _enum(limit=100, max_weight=6)
    weights = sorted(int(s['total_weight'], 16) for s in out)
    assert weights == [5, 6, 6, 6, 6, 6, 6, 6], f"实际: {weights}"


def test_all_sat_no_duplicate_solutions():
    """全变量阻断 → 返回的特征两两不同（不会重复同一条）。"""
    out = _enum(limit=20, max_weight=8)
    keys = [tuple(sorted(s.items())) for s in out]
    assert len(keys) == len(set(keys)), "返回了重复特征"


def test_all_sat_enumerates_internal_variants_of_same_input_diff():
    """"所有路径"仍能拿到同一输入差分的不同内部变体——但需要 limit 超过"不同输入差分个数"。

    2026-09-20 起枚举改为两趟：第一趟每个输入差分只给一条代表（保证默认结果有多样性），
    第二趟才补齐内部变体。阈值 ≤8 时共有 134 个不同输入差分，故 limit 需 > 134。
    """
    out = _enum(limit=500, max_weight=8)
    by_input = {}
    for s in out:
        by_input.setdefault((s.get('input1_r1'), s.get('input2_r1')), []).append(s)
    assert any(len(v) > 1 for v in by_input.values()), \
        "未枚举到同一输入差分的多个内部变体"
