"""模加（modular addition）的 DLCT 计算工具。

笔记要点：
    z = x ⊞ y (n-bit 模加)，给定输入差分 (Δx, Δy) 与输出掩码 λz：
        DLCT(Δx, Δy, λz) = Pr[λz·((x⊞y) ⊕ ((x⊕Δx)⊞(y⊕Δy))) = 0] - 1/2

提供两种计算：
    - modadd_dlct_exact: 精确枚举（小位宽，2^(2n) 次）
    - modadd_dlct_estimate: 蒙特卡洛实验估计（大位宽，O(1/ε²) 样本）
"""

from typing import Dict, List
import numpy as np
from loguru import logger


def _ror(value: int, shift: int, n: int) -> int:
    """循环右移 n 位字。"""
    shift %= n
    return ((value >> shift) | (value << (n - shift))) & ((1 << n) - 1)


def _rol(value: int, shift: int, n: int) -> int:
    """循环左移 n 位字。"""
    shift %= n
    return ((value << shift) | (value >> (n - shift))) & ((1 << n) - 1)


def _parity(value: int) -> int:
    """奇偶校验：1 表示奇数个 1，0 表示偶数。"""
    p = 0
    while value:
        p ^= 1
        value &= value - 1
    return p


def modadd_dlct_exact(dx: int, dy: int, lz: int, n: int) -> float:
    """精确计算模加的 DLCT（枚举所有 x, y）。

    Args:
        dx: 输入差分 Δx
        dy: 输入差分 Δy
        lz: 输出掩码 λz
        n: 位宽

    Returns:
        DLCT 值，范围 [-0.5, 0.5]
    """
    if dx == 0 and dy == 0:
        return 0.0
    if lz == 0:
        return 0.0

    mask = (1 << n) - 1
    count = 0
    total = 1 << (2 * n)

    for x in range(1 << n):
        for y in range(1 << n):
            z1 = (x + y) & mask
            z2 = ((x ^ dx) + (y ^ dy)) & mask
            xor_output = z1 ^ z2
            if _parity(lz & xor_output) == 0:
                count += 1

    return count / total - 0.5


def modadd_dlct_estimate(dx: int, dy: int, lz: int, n: int,
                         num_samples: int = 20000,
                         rng: np.random.Generator = None) -> float:
    """蒙特卡洛估计模加的 DLCT。

    Args:
        dx: 输入差分 Δx
        dy: 输入差分 Δy
        lz: 输出掩码 λz
        n: 位宽
        num_samples: 采样数
        rng: 随机数生成器（可注入以便测试复现）

    Returns:
        DLCT 估计值
    """
    if dx == 0 and dy == 0:
        return 0.0
    if lz == 0:
        return 0.0

    if rng is None:
        rng = np.random.default_rng()

    mask = (1 << n) - 1
    xs = rng.integers(0, 1 << n, size=num_samples, dtype=np.int64)
    ys = rng.integers(0, 1 << n, size=num_samples, dtype=np.int64)

    z1 = (xs + ys) & mask
    z2 = ((xs ^ dx) + (ys ^ dy)) & mask
    xor_output = z1 ^ z2
    parity = np.bitwise_count(np.bitwise_and(lz, xor_output)) % 2

    count = int(np.count_nonzero(parity == 0))
    return count / num_samples - 0.5


def apply_arx_ops(ops: List[Dict], state: Dict[str, int], bitwidth: int) -> Dict[str, int]:
    """按依赖顺序执行 ARX 操作序列，返回最终状态。

    Args:
        ops: 操作序列（来自 arx.ops）
        state: 输入变量 -> 值 的映射
        bitwidth: 每个变量的位宽

    Returns:
        所有变量（含中间变量）的最终值
    """
    state = dict(state)
    mask = (1 << bitwidth) - 1

    for op in ops:
        op_name = op['op']
        out_var = op['output']

        if op_name == 'rotate':
            val = state[op['input']]
            shift = op.get('shift', 0)
            direction = op.get('direction', 'left')
            if direction == 'right':
                state[out_var] = _ror(val, shift, bitwidth)
            else:
                state[out_var] = _rol(val, shift, bitwidth)

        elif op_name == 'modadd':
            a = state[op['inputs'][0]]
            b = state[op['inputs'][1]]
            state[out_var] = (a + b) & mask

        elif op_name == 'xor':
            acc = 0
            for name in op['inputs']:
                acc ^= state[name]
            state[out_var] = acc

        elif op_name == 'copy':
            state[out_var] = state[op['input']]

        else:
            raise ValueError(f"不支持的 ARX 操作: {op_name}")

    return state
