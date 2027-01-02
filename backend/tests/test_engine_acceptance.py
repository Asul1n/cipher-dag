# backend/tests/test_engine_acceptance.py
"""引擎对研究基准的逐位对拍（硬验收）。

锚点数值全部来自实验库笔记：
- 换差分路线能否更强 / 九轮差分线性分解 / 十轮差分线性区分器（keyless 真值）
- 区分器改进成果汇总 §1–§2（100-key 均值与校准）
- 00-前史/keyindep C1（r=3 全枚举 8 key 逐位相同 0.968994141）
- 十一轮三切拼接-多配置（C11 keyless；lin_fixout 的 q 是 2^12 抽样，精确值为 0.5）
- 复现报告-SPECK32四轮差分线性（δ=8100/8102 处 Pr=2^-7）
- 掩码对差分线性相关度的影响（8 轮最优掩码 (0008,0008) = 2^-6.649）

全部为 slow：先 backend/engine/build.sh 再 `pytest -m slow`。
"""
import math

import pytest

from cipher_dag.services.dl_engine import runner

requires_engine = pytest.mark.skipif(
    not runner.engine_available(), reason="引擎未构建：backend/engine/build.sh")


def log2abs(c: float) -> float:
    return math.log2(abs(c))


@requires_engine
@pytest.mark.slow
def test_keyless_8r_2800_0010_mask0008():
    res = runner.run_engine("correlate", {
        "dx": "2800", "dy": "0010", "mx": "0008", "my": "0008",
        "rounds": 8, "mode": "keyless"})
    assert log2abs(res["corr"]) == pytest.approx(-4.8276, abs=2e-3)


@requires_engine
@pytest.mark.slow
def test_keyless_9r_2800_0010_mask5820():
    res = runner.run_engine("correlate", {
        "dx": "2800", "dy": "0010", "mx": "5820", "my": "4020",
        "rounds": 9, "mode": "keyless"})
    assert log2abs(res["corr"]) == pytest.approx(-6.8295, abs=2e-3)


@requires_engine
@pytest.mark.slow
def test_keyless_10r_0211_0a04_mask7020():
    res = runner.run_engine("correlate", {
        "dx": "0211", "dy": "0a04", "mx": "7020", "my": "6020",
        "rounds": 10, "mode": "keyless"})
    assert log2abs(res["corr"]) == pytest.approx(-10.7868, abs=2e-3)


@requires_engine
@pytest.mark.slow
def test_keyed_100key_8r_mean():
    res = runner.run_engine("correlate", {
        "dx": "2800", "dy": "0010", "mx": "5820", "my": "4020",
        "rounds": 8, "mode": "keyed", "n": 100, "seed": 20261008})
    assert log2abs(res["mean"]) == pytest.approx(-4.8916, abs=1e-2)
    assert res["n"] == 100


@requires_engine
@pytest.mark.slow
def test_keyed_r3_keyindep_c1():
    """前史 keyindep C1：r=3 全枚举 8 key 逐位相同 0.968994141（key 无关）。"""
    res = runner.run_engine("correlate", {
        "dx": "8100", "dy": "8102", "mx": "0008", "my": "0008",
        "rounds": 3, "mode": "keyed", "n": 3})
    for k in res["keys"]:
        assert abs(k["corr"]) == pytest.approx(0.968994141, abs=1e-6)


@requires_engine
@pytest.mark.slow
def test_delta_dist_0211_r4_top_is_paper_trail():
    res = runner.run_engine("delta-dist", {
        "dx": "0211", "dy": "0a04", "rounds": 4, "topk": 5, "threshold": 10})
    top = res["rows"][0]
    assert top["delta"] == "81028100"  # δ=(8100,8102)：论文那条 trail
    # 精确计数对拍实验库 branches_threshold.json：count=33552896（log2prob=-7.00007；
    # 论文的 2^-7 是 trail 估计，非精确值——研究侧「实测/估计 0.97~1.07」的口径）
    assert top["count"] == 33552896
    assert top["prob"] == pytest.approx(33552896 / 2 ** 32, abs=1e-15)


@requires_engine
@pytest.mark.slow
def test_lin_corr_mu0002_lam7020_r2():
    res = runner.run_engine("lin-corr", {
        "mus": ["00020000"], "lam": "60207020", "rounds": 2})
    # 精确值 0.5；研究侧 lin_fixout 的 0.503906 是 2^12 抽样估计（差 0.29σ，一致）
    assert res["rows"][0]["q"] == pytest.approx(0.5, abs=1e-9)


@requires_engine
@pytest.mark.slow
def test_mask_scan_8r_best_pair_mask():
    res = runner.run_engine("mask-scan", {
        "dx": "0211", "dy": "0a04", "rounds": 8})
    best = res["pairs"][0]  # 已按 |C| 降序
    assert best["mask"] == "00080008"
    assert log2abs(best["c"]) == pytest.approx(-6.649, abs=2e-3)


@requires_engine
@pytest.mark.slow
def test_three_cut_consistency_and_c11():
    res = runner.run_engine("three-cut", {
        "dx": "0211", "dy": "0a04", "lam": "60207020",
        "r1": 4, "rm": 5, "r2": 2, "deltas": ["81028100"], "mus": ["00020000"],
        "mode": "keyless"})
    row = res["rows"][0]
    # p 精确（对拍 branches_threshold.json 的 count=33552896）
    assert row["p"] == pytest.approx(33552896 / 2 ** 32, abs=1e-15)
    # b 与 correlate 直算逐位一致（同一内核，确定性输出）
    direct = runner.run_engine("correlate", {
        "dx": "8100", "dy": "8102", "mx": "0000", "my": "0002",
        "rounds": 5, "mode": "keyless"})
    assert row["b"] == direct["corr"]
    assert row["c"] == pytest.approx(row["p"] * row["b"] * row["q"] ** 2, rel=1e-12)
    # C11 keyless（0211/0a04 + 7020/6020，11 轮）= 2^-16.7948
    assert log2abs(res["c_total_keyless"]) == pytest.approx(-16.7948, abs=2e-3)
