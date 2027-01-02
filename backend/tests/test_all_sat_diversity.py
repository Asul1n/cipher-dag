# backend/tests/test_all_sat_diversity.py
""""所有路径"枚举的两项改进（2026-09-20）：

1. 按输入差分去重：同一输入差分的内部变体不再刷屏，默认结果先给多样性；
   提高 limit 后仍能拿到全部内部变体。
2. 截断标记：撞上 limit 时置 `last_all_sat_truncated`，供前端提示用户调大上限。

背景：4 轮 Speck-32 阈值 ≤7 共 48 条特征，其中 w=6 档 7 条里有 6 条共享同一
输入差分；默认 limit=10 时旧实现返回的 10 条只有 3 个不同输入差分。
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
    solver = STPSolver(timeout=600, save_results=False)
    out = solver.solve(_speck32_cvc(rounds),
                       SearchConfig(mode=SearchMode.ALL_SAT,
                                    params={'limit': limit, 'maxWeight': max_weight}),
                       algorithm_name='Speck-32', branch_num=2, round_num=rounds,
                       analysis_type='differential')
    return solver, out


def _diffs(out):
    return [(o.get('input1_r1'), o.get('input2_r1')) for o in out]


def test_all_sat_dedupes_input_diffs():
    """limit=10 时，10 条应覆盖 10 个不同输入差分（旧实现只有 3 个）。"""
    _, out = _enum(limit=10, max_weight=7)
    diffs = _diffs(out)
    assert len(out) == 10
    assert len(set(diffs)) == 10, f"输入差分应互不相同，实际: {diffs}"


def test_all_sat_still_returns_internal_variants_when_limit_is_high():
    """提高 limit 后仍能拿到全部特征：阈值 ≤7 共 48 条（含同输入差分的内部变体）。"""
    _, out = _enum(limit=500, max_weight=7)
    assert len(out) == 48, f"阈值 ≤7 应穷举出 48 条，实际 {len(out)}"
    diffs = _diffs(out)
    assert len(set(diffs)) < len(diffs), "48 条里应存在同输入差分的内部变体"


def test_all_sat_truncated_flag_true_when_limit_binds():
    """撞上 limit → truncated=True。"""
    solver, out = _enum(limit=10, max_weight=7)
    assert len(out) == 10
    assert solver.last_all_sat_truncated is True


def test_all_sat_truncated_flag_false_when_exhausted():
    """枚举穷尽（未撞 limit）→ truncated=False。"""
    solver, out = _enum(limit=500, max_weight=7)
    assert len(out) == 48
    assert solver.last_all_sat_truncated is False
