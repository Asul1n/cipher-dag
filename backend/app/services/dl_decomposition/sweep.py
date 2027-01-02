# backend/app/services/dl_decomposition/sweep.py
"""SPECK32 DL 相关度的穷举计算 + δ 族分解。

一趟穷举 2^32（256 块 × 2^24），累积：
  1. corr_sum —— 相关度分子，C = corr_sum / 2^32（全程精确）
  2. δ 族     —— 在第 split_round 轮后的中间差分上分组

δ 族**不能**做全量直方图：实测 δ 空间随切点爆炸（k=1 每块 63 个 / k=2 约 1.95 万 /
k=3 达 264 万，全局可达 2^32）。故采用实验 decomp8.py 的 WATCH 思路推广：
先用 1 块（2^24，占全空间 0.4%）采样定出 top_k 候选 δ，再在全程用
searchsorted + bincount 精确累积这 K 个；长尾 = 总相关度 − Σ(已列)，因 corr_sum
全程精确，长尾的带符号合计也精确。
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, List, Optional

import numpy as np

from .speck32 import BLOCK, TOTAL_BLOCKS, scan_block


def pick_candidates(dx: int, dy: int, mx: int, my: int, rounds: int,
                    split_round: int, top_k: int) -> np.ndarray:
    """用第 0 块采样，按 |带符号贡献| 取前 top_k 个唯一 δ，返回有序 int64 数组。"""
    D, sign = scan_block(0, dx, dy, mx, my, rounds, split_round)
    deltas, inv = np.unique(D, return_inverse=True)
    # 同一 δ 往往同时出现 +1/-1 符号：必须先按 δ 聚合求净贡献 (c+ - c-)，
    # 再按 |acc| 排序，防止高概率强相消的 δ 挤占名额或出现重复 δ。
    acc = np.bincount(inv, weights=sign.astype(np.float64)).astype(np.int64)
    order = np.argsort(-np.abs(acc))[:top_k]
    return np.sort(deltas[order].astype(np.int64))


def sweep(dx: int, dy: int, mx: int, my: int, rounds: int, split_round: int,
          blocks: int = TOTAL_BLOCKS, workers: int = 4, top_k: int = 200,
          progress_cb: Optional[Callable[[int, int], None]] = None) -> dict:
    """穷举 blocks 块，返回相关度分子与 δ 族。

    `workers` 默认 **4**（不是 8）：单次 scan_block 峰值约 1.17 GB，峰值内存 ≈ workers × 1.2 GB。
    实测 8 并发会到约 11 GB、在 15 GB 机器上被 OOM 杀掉（表现为无 traceback 的静默退出）。
    4 并发约 4.7 GB，速度约 0.64 s/块（256 块 ≈ 2.7 分钟），是内存与速度的折中。
    """
    t0 = time.time()
    watched = pick_candidates(dx, dy, mx, my, rounds, split_round, top_k)
    k = len(watched)

    cnt = np.zeros(k, dtype=np.int64)
    acc = np.zeros(k, dtype=np.int64)
    corr_sum = 0
    done = 0

    def scan(c: int):
        return scan_block(c, dx, dy, mx, my, rounds, split_round)

    # 分块提交：一次最多 workers 个在飞，避免 ex.map(全部 256 块) 的保序缓冲。
    # 实测单次 scan_block 峰值约 1.17 GB（2^24 长的多个 int32/int64 数组 + 轮内临时量），
    # 若一次提交全部块，完成结果会按序缓冲 → 峰值可达 11 GB 而被 OOM 杀掉（无 traceback）。
    batch = max(1, workers)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for start in range(0, blocks, batch):
            chunk = range(start, min(start + batch, blocks))
            for D, sign in ex.map(scan, chunk):
                corr_sum += int(sign.sum())
                if k:
                    pos = np.searchsorted(watched, D)
                    np.clip(pos, 0, k - 1, out=pos)
                    hit = watched[pos] == D
                    if hit.any():
                        idx = pos[hit]
                        # bincount 需要 float 权重；这里所有整数都 < 2^53，float64 精确
                        cnt += np.bincount(idx, minlength=k).astype(np.int64)
                        acc += np.bincount(idx, weights=sign[hit].astype(np.float64),
                                           minlength=k).astype(np.int64)
                done += 1
                if progress_cb:
                    progress_cb(done, blocks)

    watched_cnt = int(cnt.sum())
    watched_acc = int(acc.sum())
    order = np.argsort(-np.abs(acc))
    families: List[dict] = [
        {"delta": int(watched[i]), "cnt": int(cnt[i]), "acc": int(acc[i])}
        for i in order
    ]
    return {
        "corr_sum": corr_sum,
        "samples": blocks * BLOCK,
        "families": families,
        "tail": {"cnt": blocks * BLOCK - watched_cnt, "acc": corr_sum - watched_acc},
        "elapsed_sec": time.time() - t0,
        "candidate_source": f"2^24 采样（占全空间 0.4%），top_k={top_k}",
    }
