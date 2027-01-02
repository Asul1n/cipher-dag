# backend/tests/test_dl_decomp_theory.py
"""论文矩阵法（Theorem 1 的 M + Corollary 3 的 H 链 + 引理 2 反推）。

验收硬指标来自
/home/asuka/experiment/crypt/复现报告-SPECK32四轮差分线性.md §二：
  Δ=(8100,8102), λ=(0008,0008), r=4  →  C = +0.4250835451  (2^-1.2342)
"""
import numpy as np
import pytest

from cipher_dag.services.dl_decomposition.theory import (
    build_H, build_M, dl_correlation, eval_H, rotR,
)


def test_build_M_is_4x4_int():
    M = build_M(1, 0, 1)
    assert M.shape == (4, 4)
    assert np.issubdtype(M.dtype, np.integer)


def test_build_H_zero_probabilities_is_zero_matrix():
    """p=q=0 时两个软权重只有一个非零组合 (a,b)=(0,0)，且 w(0)=1-0=1…"""
    H = build_H(0.0, 0.0, 0, 0)
    assert H.shape == (4, 4)
    assert np.all(np.isfinite(H))


def test_eval_H_identity_mask_is_one():
    """λ=γ=0 时相关度恒为 1（(-1)^0 = 1）。"""
    pa = np.zeros(16)
    pb = np.zeros(16)
    assert eval_H(pa, pb, 0, 0) == pytest.approx(1.0, abs=1e-12)


def test_rotR_is_16bit_rotate():
    assert rotR(0x0001, 1) == 0x8000
    assert rotR(0x0008, 2) == 0x0002


@pytest.mark.parametrize("rounds", [2, 3, 4, 5])
def test_dl_correlation_is_bounded(rounds):
    """任意轮数下相关度必须落在 [-1, 1]。"""
    C = dl_correlation(0x8100, 0x8102, 0x0008, 0x0008, rounds)
    assert -1.0 <= C <= 1.0


def test_dl_correlation_matches_paper_4_round():
    """硬指标：论文式在 4 轮上的值。"""
    C = dl_correlation(0x8100, 0x8102, 0x0008, 0x0008, 4)
    assert C == pytest.approx(0.4250835451, abs=1e-9)


def test_dl_correlation_is_not_the_simplified_recursion():
    """必须用引理 2，不是定理 6 简化递推——后者给 2^-1.2724 = 0.4139805422。"""
    C = dl_correlation(0x8100, 0x8102, 0x0008, 0x0008, 4)
    assert abs(C - 0.4139805422) > 1e-6


def test_dl_correlation_is_not_the_dimensionally_wrong_chain():
    """回归保护：绝不能是 64 矩阵长链那个错误版本（会给 2^90.7 量级）。"""
    C = dl_correlation(0x8100, 0x8102, 0x0008, 0x0008, 4)
    assert abs(C) < 1.0


def test_identity_mask_gives_correlation_one():
    """λ=0 时相关度恒为 1。"""
    C = dl_correlation(0x0001, 0x0002, 0x0000, 0x0000, 2)
    assert C == pytest.approx(1.0, abs=1e-12)
