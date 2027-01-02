# backend/tests/test_fixed_path_input_only.py
"""固定路径验证：只固定输入差分与轮数（输出差分可选）。

原先 `inputDiff`/`outputDiff` 都是硬性必填；本功能让输出差分可选：
- 留空 → 不注入输出约束，枚举从该输入出发的轨迹（探索输出差分分布）
- 另提供 `solverConfig.fixedStrategy='optimal'` → 不做枚举，改求最小权重
  （即"这个输入差分最好能走出多少概率、输出差分是什么"）
"""
import json
import math
from pathlib import Path

import pytest

from cipher_dag.services.fixed_path import run_fixed_path
from cipher_dag.services.linear_correlation import trail_correlation


def _speck32_payload(**over):
    lib_path = Path(__file__).resolve().parents[1] / "app" / "data" / "roundfunc_library.json"
    entry = next(e for e in json.loads(lib_path.read_text(encoding="utf-8"))["entries"]
                 if e["name"] == "Speck-32")
    # 库图没有 ports 字段（前端 exportGraph 会补），CipherRequest 要求它
    graph = json.loads(json.dumps(entry["graph"]))
    for node in graph["nodes"]:
        node.setdefault("ports", {"inputs": [], "outputs": []})
    payload = {
        "basicParams": {
            "algorithmName": "Speck-32",
            "roundNum": 4,
            "blockSize": entry["branch_num"] * entry["bitwidth"],
            "branchNum": entry["branch_num"],
            "roundFunction": "Generated from graph",
        },
        "roundFunction": graph,
        "mode": "fixed",
        "isLastRoundDifferent": False,
        "domain": "differential",
        "inputMode": "branch",
        "solverConfig": {"engine": "stp", "timeout": 300},
    }
    payload.update(over)
    return payload


# ---------- 参数校验 ----------

def test_neither_side_raises():
    """两端都留空才报错（原先只校验输入；现在只固定输出也合法）。"""
    with pytest.raises(ValueError, match="至少需要固定一端"):
        run_fixed_path({
            "domain": "differential",
            "solverConfig": {"engine": "stp"},
            "inputMode": "state",
        })


def test_missing_output_diff_is_now_allowed():
    """输出差分留空不再报错——这是本次新增的能力。"""
    # 只做参数校验层面的验证：进入 handler 后不应因缺 outputDiff 抛错。
    res = run_fixed_path(_speck32_payload(inputDiff=["0x2800", "0x0010"]))
    assert res["output_fixed"] is False
    assert res["solve_status"] in ("sat", "unsat")


# ---------- 语义：枚举 ----------

def test_input_only_enumerates_trails_from_that_input():
    """固定输入 (2800,0010)、输出自由 → 能枚举出轨迹，且它们确实都从该输入出发。

    枚举按权重升序（见 test_input_only_enumerate_respects_weight_threshold），
    去重键是自由端（输出差分），故返回的是一批"输出差分互不相同"的代表。
    要"这个输入下最好能走多少"用 optimal 策略
    （见 test_optimal_strategy_returns_min_weight_for_that_input）。
    """
    res = run_fixed_path(_speck32_payload(
        inputDiff=["0x2800", "0x0010"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 20},
    ))
    assert res["output_fixed"] is False
    assert res["strategy"] == "enumerate"
    assert res["solve_status"] == "sat"
    assert res["trail_count"] >= 1
    # 输入确实被锁住：每条轨迹的输入差分都是给定的那组
    for m in res["solutions"]:
        assert m["input1_r1"] == "0x2800"
        assert m["input2_r1"] == "0x0010"


def test_output_fixed_behavior_unchanged():
    """输出也给定时，行为与原来一致（且标记 output_fixed=True）。"""
    res = run_fixed_path(_speck32_payload(
        inputDiff=["0x2800", "0x0010"],
        outputDiff=["0x8000", "0x840A"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 20},
    ))
    assert res["output_fixed"] is True
    assert res["strategy"] == "enumerate"
    assert res["solve_status"] == "sat"
    assert res["total_probability"] == pytest.approx(2.0 ** -5, rel=0.05)


# ---------- 语义：求最优 ----------

def test_optimal_strategy_returns_min_weight_for_that_input():
    """固定输入 + optimal 策略 → 直接给最小权重（4 轮从 (2800,0010) 出发应为 5）。"""
    res = run_fixed_path(_speck32_payload(
        inputDiff=["0x2800", "0x0010"],
        solverConfig={"engine": "stp", "timeout": 300, "fixedStrategy": "optimal"},
    ))
    assert res["strategy"] == "optimal"
    assert res["output_fixed"] is False
    assert res["solve_status"] == "sat"
    assert res["trail_count"] == 1
    assert int(res["solutions"][0]["total_weight"], 16) == 5
    # 最优解的输出差分应等于 4 轮最优路径的输出
    assert res["solutions"][0]["output1_r4"] == "0x8000"
    assert res["solutions"][0]["output2_r4"] == "0x840A"


def test_input_only_enumerate_respects_weight_threshold():
    """只固定输入 + 枚举 + 权重阈值 8 → 返回的路径全部 weight ≤ 8 且按升序。

    用论文输入 (0211,0a04)：该输入 4 轮的最小权重是 7（论文的 2^-7），
    故阈值 8 下应恰好返回那一条（而不是任意枚举出的 2^-47 级路径）。
    """
    res = run_fixed_path(_speck32_payload(
        inputDiff=["0x0211", "0x0a04"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 100,
                      "fixedStrategy": "enumerate", "weightThreshold": 8},
    ))
    assert res["output_fixed"] is False
    assert res["weights_sorted"] is True
    weights = [int(m["total_weight"], 16) for m in res["solutions"]]
    assert weights, "阈值 8 下应至少返回那条 2^-7"
    assert max(weights) <= 8, f"超出阈值的路径: {weights}"
    assert weights == sorted(weights), f"应按权重升序: {weights}"
    assert weights[0] == 7


def test_input_only_enumerate_without_threshold_gives_best_limit():
    """不给阈值（0）→ 只给最好的 limit 条，仍按升序。"""
    res = run_fixed_path(_speck32_payload(
        inputDiff=["0x2800", "0x0010"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 3,
                      "fixedStrategy": "enumerate"},
    ))
    weights = [int(m["total_weight"], 16) for m in res["solutions"]]
    assert len(weights) <= 3
    assert weights == sorted(weights)
    assert weights[0] == 5, f"该输入最优为 5，实际 {weights}"


def test_output_fixed_still_arbitrary_order():
    """输入输出都固定时保持原语义（阻塞枚举，不排序）→ weights_sorted=False。"""
    res = run_fixed_path(_speck32_payload(
        inputDiff=["0x2800", "0x0010"],
        outputDiff=["0x8000", "0x840A"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 10},
    ))
    assert res["output_fixed"] is True
    assert res["weights_sorted"] is False


def test_linear_input_only_optimal():
    """线性侧同样支持：只固定输入掩码 + optimal → 1 轮最小权重 1。

    依据：论文那条 1 轮线性路径 (0008,0008) → (5820,4020) 权重 1（相关 2^-1），
    故固定输入掩码 (0008,0008)、1 轮、求最优 → 应得最小权重 1。
    """
    payload = _speck32_payload(
        domain="linear",
        inputDiff=["0x0008", "0x0008"],
        solverConfig={"engine": "stp", "timeout": 300, "fixedStrategy": "optimal"},
    )
    payload["basicParams"]["roundNum"] = 1
    res = run_fixed_path(payload)
    assert res["output_fixed"] is False
    assert res["strategy"] == "optimal"
    assert res["solve_status"] == "sat"
    assert int(res["solutions"][0]["total_weight"], 16) == 1


def test_optimal_strategy_is_cheaper_than_enumerating():
    """求最优只需几次 STP 调用，不该走枚举路径。"""
    res = run_fixed_path(_speck32_payload(
        inputDiff=["0x2800", "0x0010"],
        solverConfig={"engine": "stp", "timeout": 300, "fixedStrategy": "optimal",
                      "pathLimit": 100},
    ))
    assert res["trail_count"] == 1


# ---------- 线性相关度的符号：Σc 与旧口径 Σ|c| ----------

@pytest.fixture(scope="module")
def speck32_linear_fixed_4r():
    """Speck-32 4 轮、输入输出掩码都固定的一次真实枚举（模块内复用，省一次 STP）。

    掩码 (0008,0008) → (5820,4020) 取自论文那条 1 轮线性路径的 4 轮延伸。
    """
    return run_fixed_path(_speck32_payload(
        domain="linear",
        inputDiff=["0x0008", "0x0008"],
        outputDiff=["0x5820", "0x4020"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 60},
    ))


def test_linear_reports_signed_sum_and_abs_bound_separately(speck32_linear_fixed_4r):
    """线性相关度是**带符号**和：Σc 与旧的 Σ|c| 必须分开报，且会相差数倍。

    实测该组掩码 60 条轨迹：Σc = +2^-23.80，Σ|c| = 2^-20.61 —— 旧口径高估 9.1 倍。
    """
    res = speck32_linear_fixed_4r
    assert res["solve_status"] == "sat"
    signed, abs_sum = res["total_correlation"], res["abs_total_correlation"]

    assert abs_sum > abs(signed)                      # Σ|c| 严格大于 |Σc|（确有相消）
    assert abs(abs_sum / signed) == pytest.approx(9.1, abs=0.2)
    # 两个口径各有一个 2^· 文本形式，且上界那个不带符号前缀
    assert res["correlation_power2"].startswith(("+", "-"))
    assert res["abs_correlation_power2"].startswith("2^-")
    assert res["total_bias"] == res["correlation_power2"]


def test_each_trail_correlation_matches_its_weight(speck32_linear_fixed_4r):
    """交叉校验：新模块算的 |c_trail| 必须等于求解器自己记的 2^-weight。

    这是 modadd_corr 与求解器权重模型「同一套记账」的证据；符号由新模块另定。
    """
    sols = speck32_linear_fixed_4r["solutions"]
    assert sols
    signs = set()
    for sol in sols:
        c = trail_correlation(sol, width=16)
        assert c is not None, "modadd 三元组应从解里完整取到"
        weight = int(sol["total_weight"], 16)
        assert abs(c) == pytest.approx(2.0 ** -weight, rel=1e-9)
        signs.add(c > 0)
    assert signs == {True, False}, "相消的前提是两种符号都出现"


# ---------- 概率阈值：两端固定与 optimal ----------

def test_both_sides_threshold_prunes_high_weight_trails():
    """两端固定 + 阈值低于最优权重 → 阈值内无解。"""
    res = run_fixed_path(_speck32_payload(
        inputDiff=["0x2800", "0x0010"],
        outputDiff=["0x8000", "0x840A"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 20,
                      "fixedStrategy": "enumerate", "weightThreshold": 4},
    ))
    assert res["input_fixed"] is True and res["output_fixed"] is True
    assert res["solutions"] == []
    assert res["solve_status"] == "unsat"


def test_both_sides_threshold_keeps_trails_within_bound():
    """两端固定 + 阈值 5（该路径最优权重）→ 至少返回最优轨迹，且全部 ≤ 5。"""
    res = run_fixed_path(_speck32_payload(
        inputDiff=["0x2800", "0x0010"],
        outputDiff=["0x8000", "0x840A"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 20,
                      "fixedStrategy": "enumerate", "weightThreshold": 5},
    ))
    weights = [int(m["total_weight"], 16) for m in res["solutions"]]
    assert weights, "阈值 5 下应至少返回最优轨迹"
    assert max(weights) <= 5, f"超出阈值的路径: {weights}"


def test_optimal_threshold_below_min_weight_is_unsat():
    """optimal + 阈值 4（最优权重为 7）→ unsat。"""
    res = run_fixed_path(_speck32_payload(
        inputDiff=["0x0211", "0x0a04"],
        solverConfig={"engine": "stp", "timeout": 300,
                      "fixedStrategy": "optimal", "weightThreshold": 4},
    ))
    assert res["solve_status"] == "unsat"
    assert res["solutions"] == []


def test_optimal_threshold_at_min_weight_returns_best():
    """optimal + 阈值 7（该输入最小权重）→ 返回那条轨迹。"""
    res = run_fixed_path(_speck32_payload(
        inputDiff=["0x0211", "0x0a04"],
        solverConfig={"engine": "stp", "timeout": 300,
                      "fixedStrategy": "optimal", "weightThreshold": 7},
    ))
    assert res["solve_status"] == "sat"
    assert res["trail_count"] == 1
    assert int(res["solutions"][0]["total_weight"], 16) == 7
