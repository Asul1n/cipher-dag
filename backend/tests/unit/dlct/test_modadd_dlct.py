"""Unit tests for modular addition DLCT computation."""

import numpy as np

from backend.app.services.dlct.utils.modadd_dlct import (
    modadd_dlct_exact,
    modadd_dlct_estimate,
    apply_arx_ops,
)


def test_modadd_dlct_zero_difference_is_zero():
    # Δx=0, Δy=0 => 无差分 => DLCT=0（按约定零差分行为 0）
    assert modadd_dlct_exact(0, 0, 0x1, n=4) == 0.0


def test_modadd_dlct_zero_lambda_is_zero():
    # λz=0 => 无掩码 => DLCT=0
    assert modadd_dlct_exact(0x1, 0x2, 0, n=4) == 0.0


def test_modadd_dlct_xor_equivalent_when_no_carry():
    # 当 (Δx ^ Δy) = 0 且 λ·(Δx^Δy)=0 时，模加退化为 XOR，DLCT 应为 0.5（确定性）
    # Δx=Δy=0b0001 => Δx^Δy=0 => λ·0=0 => 恒成立 => DLCT=0.5
    value = modadd_dlct_exact(0b0001, 0b0001, 0b0001, n=4)
    assert abs(value - 0.5) < 1e-9


def test_modadd_dlct_value_range():
    # DLCT 值域应在 [-0.5, 0.5]
    for dx in range(1, 16):
        for dy in range(16):
            for lz in range(1, 16):
                v = modadd_dlct_exact(dx, dy, lz, n=4)
                assert -0.5 - 1e-9 <= v <= 0.5 + 1e-9, f"({dx},{dy},{lz}) -> {v}"


def test_modadd_dlct_estimate_approaches_exact():
    # 大样本下实验估计应逼近精确值（6-bit 用中等样本跑快一点）
    dx, dy, lz, n = 0b1, 0b10, 0b1, 6
    exact = modadd_dlct_exact(dx, dy, lz, n=n)
    estimate = modadd_dlct_estimate(dx, dy, lz, n=n, num_samples=30000, rng=np.random.default_rng(42))
    assert abs(exact - estimate) < 0.03, f"exact={exact}, est={estimate}"


def test_apply_arx_ops_speck_like():
    # 一个简化的 SPECK-like 轮函数：x' = ROR(x,7)+y; y' = ROL(y,2)^x'
    ops = [
        {'op': 'rotate', 'input': 'x', 'output': 'x_r', 'shift': 7, 'direction': 'right'},
        {'op': 'modadd', 'inputs': ['x_r', 'y'], 'output': 'x_p'},
        {'op': 'rotate', 'input': 'y', 'output': 'y_l', 'shift': 2, 'direction': 'left'},
        {'op': 'xor', 'inputs': ['x_p', 'y_l'], 'output': 'y_p'},
    ]
    bitwidth = 8
    state = {'x': 0b10110011, 'y': 0b00001111}
    out = apply_arx_ops(ops, state, bitwidth)

    # 手工验算
    x_r = ((0b10110011 >> 7) | (0b10110011 << 1)) & 0xFF  # ROR(x,7)
    x_p = (x_r + 0b00001111) & 0xFF
    y_l = ((0b00001111 << 2) | (0b00001111 >> 6)) & 0xFF   # ROL(y,2)
    y_p = x_p ^ y_l

    assert out['x_p'] == x_p
    assert out['y_p'] == y_p
