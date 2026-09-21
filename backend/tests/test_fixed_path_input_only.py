# backend/tests/test_fixed_path_input_only.py
"""固定路径验证：只固定输入差分与轮数（输出差分可选）。

原先 `inputDiff`/`outputDiff` 都是硬性必填；本功能让输出差分可选：
- 留空 → 不注入输出约束，枚举从该输入出发的轨迹（探索输出差分分布）
- 另提供 `solverConfig.fixedStrategy='optimal'` → 不做枚举，改求最小权重
  （即"这个输入差分最好能走出多少概率、输出差分是什么"）
"""
import json
from pathlib import Path

import pytest

from app.services.fixed_path import run_fixed_path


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

def test_missing_input_diff_still_raises():
    """输入差分仍然必填。"""
    with pytest.raises(ValueError, match="inputDiff"):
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

    注意：枚举**不按权重排序**（STP 返回任意满足解），返回的可能是很差的轨迹
    （实测权重 ~44 起）。要"这个输入下最好能走多少"请用 optimal 策略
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
