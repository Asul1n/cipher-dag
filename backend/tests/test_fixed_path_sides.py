# backend/tests/test_fixed_path_sides.py
"""固定路径「固定哪端」：只固定输入 / 只固定输出 / 两端都固定（差分 + 线性）。

关键语义：
- 只固定一端时，统计值（概率和/相关和）只是"已枚举轨迹之和"，不是真实值
  → 结果里 `input_fixed` / `output_fixed` 供前端提示。
- 枚举去重键 = **自由端**：只固定输出 → 每个输入差分一条代表。
"""
import json
from pathlib import Path

import pytest

from cipher_dag.services.fixed_path import run_fixed_path


def _speck32_payload(**over):
    lib_path = Path(__file__).resolve().parents[1] / "app" / "data" / "roundfunc_library.json"
    entry = next(e for e in json.loads(lib_path.read_text(encoding="utf-8"))["entries"]
                 if e["name"] == "Speck-32")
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
    """两端都留空 → 报错（原先只校验输入）。"""
    with pytest.raises(ValueError, match="至少需要固定一端"):
        run_fixed_path(_speck32_payload())


# ---------- 只固定输出（差分） ----------

def test_output_only_enumerates_reachable_inputs():
    """只固定输出差分 (8000,840A) → 枚举 4 轮能到达它的路径。

    实测：20 条 / 0.79s，权重 5→11 升序，输入差分互不相同。
    """
    res = run_fixed_path(_speck32_payload(
        outputDiff=["0x8000", "0x840A"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 20},
    ))
    assert res["output_fixed"] is True
    assert res["input_fixed"] is False
    assert res["solve_status"] == "sat"
    assert res["trail_count"] >= 5

    # 每条解的最终输出都等于给定值
    for m in res["solutions"]:
        assert m["output1_r4"] == "0x8000"
        assert m["output2_r4"] == "0x840A"

    # 去重键 = 自由端（输入）→ 输入差分互不相同
    inputs = [(m["input1_r1"], m["input2_r1"]) for m in res["solutions"]]
    assert len(set(inputs)) == len(inputs), f"输入差分应互不相同: {inputs}"

    # 权重升序（第一趟按权重分层）
    weights = [int(m["total_weight"], 16) for m in res["solutions"]]
    assert weights == sorted(weights)


def test_output_only_optimal_gives_min_weight_and_its_input():
    """只固定输出 + optimal → 最小权重那条及其输入差分（实测 4 轮为 5）。"""
    res = run_fixed_path(_speck32_payload(
        outputDiff=["0x8000", "0x840A"],
        solverConfig={"engine": "stp", "timeout": 300, "fixedStrategy": "optimal"},
    ))
    assert res["strategy"] == "optimal"
    assert res["trail_count"] == 1
    assert int(res["solutions"][0]["total_weight"], 16) == 5
    assert res["solutions"][0]["output1_r4"] == "0x8000"


def test_output_only_respects_weight_threshold():
    """只固定输出 + 权重阈值 → 返回的路径权重全部 ≤ 阈值。"""
    res = run_fixed_path(_speck32_payload(
        outputDiff=["0x8000", "0x840A"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 50,
                      "fixedStrategy": "enumerate", "weightThreshold": 6},
    ))
    weights = [int(m["total_weight"], 16) for m in res["solutions"]]
    assert weights, "阈值 6 下应至少有一条（实测最优为 5）"
    assert max(weights) <= 6, f"超出阈值的路径: {weights}"


# ---------- 固定端标记的三种组合 ----------

def test_fixed_flags_for_all_three_combinations():
    both = run_fixed_path(_speck32_payload(
        inputDiff=["0x2800", "0x0010"], outputDiff=["0x8000", "0x840A"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 5},
    ))
    assert both["input_fixed"] is True and both["output_fixed"] is True

    input_only = run_fixed_path(_speck32_payload(
        inputDiff=["0x2800", "0x0010"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 5},
    ))
    assert input_only["input_fixed"] is True and input_only["output_fixed"] is False

    output_only = run_fixed_path(_speck32_payload(
        outputDiff=["0x8000", "0x840A"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 5},
    ))
    assert output_only["input_fixed"] is False and output_only["output_fixed"] is True


# ---------- 行为变更：只固定输入现在按"输出差分"去重 ----------

def test_input_only_now_dedupes_by_output_diff():
    """只固定输入 (2800,0010) → 第一趟按**输出差分**去重（自由端）。

    变更前：阻断被固定的输入 → 立刻 UNSAT → 每档权重只出 1 条。
    变更后：每个输出差分出一条代表（这才是"探索输出差分分布"）。
    """
    res = run_fixed_path(_speck32_payload(
        inputDiff=["0x2800", "0x0010"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 20},
    ))
    assert res["input_fixed"] is True and res["output_fixed"] is False
    outputs = [(m["output1_r4"], m["output2_r4"]) for m in res["solutions"]]
    assert len(set(outputs)) == len(outputs), f"输出差分应互不相同: {outputs}"
    # 输入仍被锁住
    for m in res["solutions"]:
        assert m["input1_r1"] == "0x2800"
        assert m["input2_r1"] == "0x0010"


# ---------- 线性：只固定输出掩码 ----------

def test_linear_output_only_enumerates_reachable_masks():
    """线性只固定输出掩码 (5820,4020) → 枚举能到达它的输入掩码。

    实测：15 条 / 1.60s，权重全 = 5，输入掩码互不相同。
    """
    res = run_fixed_path(_speck32_payload(
        domain="linear",
        outputDiff=["0x5820", "0x4020"],
        solverConfig={"engine": "stp", "timeout": 300, "pathLimit": 15},
    ))
    assert res["output_fixed"] is True and res["input_fixed"] is False
    assert res["solve_status"] == "sat"
    assert res["trail_count"] >= 5
    for m in res["solutions"]:
        assert m["output1_r4"] == "0x5820"
        assert m["output2_r4"] == "0x4020"
    inputs = [(m["input1_r1"], m["input2_r1"]) for m in res["solutions"]]
    assert len(set(inputs)) == len(inputs)
    # 线性侧照旧给出带符号相关与上界两个口径
    assert res["total_correlation"] is not None
    assert res["abs_total_correlation"] is not None


def test_linear_neither_side_raises_with_mask_wording():
    with pytest.raises(ValueError, match="掩码"):
        run_fixed_path(_speck32_payload(domain="linear"))
