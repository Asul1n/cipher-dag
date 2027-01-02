# backend/app/services/dl_decomposition/speck32.py
"""SPECK32 轮函数与分块扫描。

移植自 /home/asuka/experiment/crypt/verify_impl/speck32.py（轮函数与分块索引数学
逐字保留，保证块划分一致、结果可与已有复现报告逐位对拍）：

- BLOCK = 2^24，块 c 内 x = (c << 8) | (idx >> 16)（c 给 x 的高 8 位），y = idx & 0xFFFF
- δ 打包：D = (x^x2) | ((y^y2) << 16)，低 16 位 x 侧、高 16 位 y 侧
"""
from __future__ import annotations

import numpy as np

M16 = 0xFFFF
BLOCK = 1 << 24          # 每块 2^24 个状态
TOTAL_BLOCKS = (1 << 32) // BLOCK       # 256
TOTAL_STATES = 1 << 32


def rotr(x, r):
    r &= 15
    return ((x >> r) | (x << (16 - r))) & M16


def rotl(x, r):
    r &= 15
    return ((x << r) | (x >> (16 - r))) & M16


def speck32_round(x, y):
    """无密钥轮函数：t = ROTR(x,7) ⊞ y ; x' = t ; y' = ROTL(y,2) ⊕ t"""
    t = (rotr(x, 7) + y) & M16
    return t, rotl(y, 2) ^ t


def speck32_enc(x, y, rounds):
    for _ in range(rounds):
        x, y = speck32_round(x, y)
    return x, y


def scan_block(c, dx, dy, mx, my, rounds, split_round):
    """扫描第 c 块（2^24 个状态），返回 (D, sign)。

    D    : 第 split_round 轮后的中间差分，打包成 int64（低 16 位 x 侧、高 16 位 y 侧）
    sign : 跑满 rounds 轮后按掩码 (mx,my) 的符号 1-2·parity，int64
    """
    idx = np.arange(BLOCK, dtype=np.int64)
    x = ((c << 8) | (idx >> 16)).astype(np.int32)
    y = (idx & M16).astype(np.int32)
    x2 = (x ^ dx).astype(np.int32)
    y2 = (y ^ dy).astype(np.int32)
    for _ in range(split_round):
        x, y = speck32_round(x, y)
        x2, y2 = speck32_round(x2, y2)
    D = (x ^ x2).astype(np.int64) | ((y ^ y2).astype(np.int64) << 16)
    for _ in range(rounds - split_round):
        x, y = speck32_round(x, y)
        x2, y2 = speck32_round(x2, y2)
    DX = (x ^ x2).astype(np.int64)
    DY = (y ^ y2).astype(np.int64)
    par = ((np.bitwise_count((DX & mx).astype(np.uint32)).astype(np.int64)
            + np.bitwise_count((DY & my).astype(np.uint32)).astype(np.int64)) & 1)
    # 必须 int64：1-2*par 在 uint8 下会回绕成 255（实验代码里的同款注释）
    sign = (1 - 2 * par).astype(np.int64)
    return D, sign
