# backend/tests/test_linear_correlation.py
"""线性相关度的符号计算。

背景：平台原先把线性 trail 的相关度按**绝对值**相加（Σ|c|），而真实相关度是
**带符号**之和（Σc，会相消）。实测 Speck-32 4 轮某组掩码差 9.1 倍（端到端复现见
test_fixed_path_input_only.py::test_linear_reports_signed_sum_and_abs_bound_separately）。
"""
import math

import pytest

from cipher_dag.services.linear_correlation import (
    aggregate_correlation,
    collect_triples,
    modadd_corr,
    trail_correlation,
)


def test_modadd_corr_degenerate_is_one():
    """a=b=c=0 → 恒等近似，相关度为 1。"""
    assert modadd_corr(0, 0, 0, 16) == pytest.approx(1.0, abs=1e-12)


def test_modadd_corr_known_signed_value():
    """论文那条 SPECK32 1 轮线性近似的模加三元组：0x1000/0x1000/0x1800 → -0.5。

    （等价于 (0008,0008) → (5820,4020) 的 1 轮相关，绝对值为 2^-1、符号为负。）
    """
    assert modadd_corr(0x1000, 0x1000, 0x1800, 16) == pytest.approx(-0.5, abs=1e-12)


def test_modadd_corr_can_be_positive():
    """存在正相关的三元组（不该被一律取负）。

    (1,1,1)：线性式 = x₀⊕y₀⊕(x+y)₀ = x₀⊕y₀⊕x₀⊕y₀ = 0 → 相关恒为 +1。
    （对比 (0,0,1)：线性式 = (x+y)₀ = x₀⊕y₀ 是平衡的 → 相关为 0。）
    """
    assert modadd_corr(0x0001, 0x0001, 0x0001, 16) == pytest.approx(1.0, abs=1e-12)
    assert modadd_corr(0x0000, 0x0000, 0x0001, 16) == pytest.approx(0.0, abs=1e-12)


def test_modadd_corr_magnitude_is_power_of_two():
    """模加线性相关的绝对值必为 2^-w。"""
    c = modadd_corr(0x0010, 0x001B, 0x001A, 16)
    assert c != 0
    w = -math.log2(abs(c))
    assert abs(w - round(w)) < 1e-9


def test_collect_triples_groups_by_node_and_round():
    sol = {
        "coeff_in1_node_A_r1": "0x0010",
        "coeff_in2_node_A_r1": "0x001B",
        "coeff_out_node_A_r1": "0x001A",
        "coeff_in1_node_A_r2": "0x0001",
        "coeff_in2_node_A_r2": "0x0002",
        "coeff_out_node_A_r2": "0x0003",
        "input1_r1": "0x0008",          # 非 coeff_*，应被忽略
    }
    triples = sorted(collect_triples(sol))
    assert triples == [(0x0001, 0x0002, 0x0003), (0x0010, 0x001B, 0x001A)]


def test_trail_correlation_multiplies_triples():
    """一条 trail 的相关度 = 各模加三元组相关度之积。"""
    sol = {
        "coeff_in1_node_A_r1": "0x1000",
        "coeff_in2_node_A_r1": "0x1000",
        "coeff_out_node_A_r1": "0x1800",   # 相关 -0.5
        "coeff_in1_node_A_r2": "0x0001",
        "coeff_in2_node_A_r2": "0x0001",
        "coeff_out_node_A_r2": "0x0001",   # 相关 +1.0
    }
    assert trail_correlation(sol) == pytest.approx(-0.5, abs=1e-12)


def test_trail_correlation_none_without_triples():
    assert trail_correlation({"input1_r1": "0x1"}) is None


def test_aggregate_is_signed_sum_not_absolute():
    """聚合必须是带符号和：两条等幅异号的 trail 应相消为 0，而非相加为 2^-w 的两倍。"""
    neg = {
        "coeff_in1_node_A_r1": "0x1000",
        "coeff_in2_node_A_r1": "0x1000",
        "coeff_out_node_A_r1": "0x1800",   # -0.5
    }
    pos = {
        "coeff_in1_node_A_r1": "0x0001",
        "coeff_in2_node_A_r1": "0x0001",
        "coeff_out_node_A_r1": "0x0001",   # +1.0
    }
    signed, abs_sum, per = aggregate_correlation([neg, pos])
    assert per == [pytest.approx(-0.5), pytest.approx(1.0)]
    assert signed == pytest.approx(0.5, abs=1e-12)     # -0.5 + 1.0
    assert abs_sum == pytest.approx(1.5, abs=1e-12)    # 0.5 + 1.0（旧口径）
    # 关键：两者不同，说明旧口径会高估
    assert abs_sum > abs(signed)


def test_aggregate_skips_uncomputable_trails():
    signed, abs_sum, per = aggregate_correlation([{"input1_r1": "0x1"}])
    assert signed == 0.0 and abs_sum == 0.0 and per == [None]
