# backend/app/services/dl_decomposition/theory.py
"""论文方法侧：M 矩阵（Theorem 1）+ H 软矩阵（Corollary 3）+ 引理 2 反推。

构件来源（两个文件，缺一不可）：
- build_M / build_H / bit / rotR / marg_rotR：取自 verify_impl/speck32_model.py
- eval_H（**单轮** 16 位 H 链）：取自 verify_impl/split_method.py 第 7-11 行

⚠️ **不要**照搬 speck32_model.py 的 evaluate()：那是复现报告 §3.1 记录的维度错误第一版，
它把 rounds×16 个 H 串成一条长链（4 轮 = 64 矩阵），返回 2^90.7 量级而非 0.4250835451。
正确做法是：差分前推 rounds-1 轮（每轮的翻转概率用引理 2 逐位反推），
再对**最后一轮模加**做一次 16 位 H 链。

SPECK32 轮函数：t = ROTR(x,7) ⊞ y ; x' = t ; y' = ROTL(y,2) ⊕ t   (n=16)
"""
from __future__ import annotations

import numpy as np

N = 16
M16 = 0xFFFF


def rotR(v, s):
    s &= 15
    return ((v >> s) | (v << (16 - s))) & M16


def bit(v, i):
    return (v >> i) & 1


def build_M(a, b, lam):
    """M_{a,b,λ}：4x4 进位转移矩阵（Theorem 1）。"""
    M = np.zeros((4, 4), dtype=np.int64)
    for c in (0, 1):
        for d in (0, 1):
            sign = 1 if ((a ^ b ^ c ^ d) & lam) == 0 else -1
            for x in (0, 1):
                for y in (0, 1):
                    u = (x & y) ^ (x & c) ^ (y & c)
                    v = ((x ^ a) & (y ^ b)) ^ ((x ^ a) * d) ^ ((y ^ b) * d)
                    M[2 * u + v, 2 * c + d] += sign
    return M


def build_H(p, q, lam, gam):
    """H_{λ,γ}^{p,q} = Σ_{a,b} (-1)^{γb} w(a)w'(b) M_{a,b,λ}（Corollary 3）。"""
    H = np.zeros((4, 4), dtype=np.float64)
    for a in (0, 1):
        wa = (1 - a) - ((-1) ** a) * p
        for b in (0, 1):
            wb = (1 - b) - ((-1) ** b) * q
            sgn = -1.0 if (gam and b) else 1.0
            H += sgn * wa * wb * build_M(a, b, lam)
    return H


def marg_rotR(m, s):
    s &= 15
    return np.array([m[(i + s) % N] for i in range(N)])


def eval_H(pa, pb, lam, gam):
    """**单轮**模加的 16 位 H 链：2^-2n (1,1,1,1) Π_k H_k (1,0,0,0)^T。

    形状取自 split_method.py 的 eval_H —— 这是与"64 矩阵长链"错误版本的分水岭。
    """
    v = np.array([1.0, 0, 0, 0])
    for k in range(N):
        v = build_H(pa[k], pb[k], bit(lam, k), bit(gam, k)) @ v
    return float(v.sum()) / 2 ** (2 * N)


def dl_correlation(dx, dy, mx, my, rounds):
    """DL 相关度 C(Δ,λ,r)。支持任意轮数与任意掩码（掩码按论文口径给出）。

    差分前推 rounds-1 轮，每轮的翻转概率用**引理 2** 逐输出位反推：
        输出位 i 的翻转概率 = (1 - C(λ=e_i, γ=0)) / 2
        y 支位 i 的翻转概率 = (1 - C(λ=e_i, γ=ROTR(e_i,2))) / 2
    再对最后一轮模加做一次 16 位 H 链。
    """
    px = np.array([bit(dx, i) for i in range(N)], dtype=float)
    py = np.array([bit(dy, i) for i in range(N)], dtype=float)
    for _ in range(rounds - 1):
        pa, pb = marg_rotR(px, 7), py.copy()
        nx = np.zeros(N)
        ny = np.zeros(N)
        for i in range(N):
            e = 1 << i
            nx[i] = (1 - eval_H(pa, pb, e, 0)) / 2
            ny[i] = (1 - eval_H(pa, pb, e, rotR(e, 2))) / 2
        px, py = nx, ny
    pa, pb = marg_rotR(px, 7), py.copy()
    return eval_H(pa, pb, mx ^ my, rotR(my, 2))
