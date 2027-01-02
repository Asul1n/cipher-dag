# backend/tests/test_dl_decomp_sweep.py
"""穷举累积与 δ 族（采样定候选 + 全程精确累积）。

用小 blocks / 小 top_k 做秒级验证；完整 2^32 见 Task 7（慢测）。
"""
import numpy as np

from cipher_dag.services.dl_decomposition.speck32 import BLOCK
from cipher_dag.services.dl_decomposition.sweep import pick_candidates, sweep


def test_pick_candidates_returns_at_most_top_k_sorted_unique():
    w = pick_candidates(0x8100, 0x8102, 0x0008, 0x0008, rounds=4, split_round=4, top_k=5)
    assert w.dtype == np.int64
    assert len(w) <= 5
    assert np.array_equal(w, np.sort(w))
    assert len(set(w.tolist())) == len(w)


def test_pick_candidates_cancels_mixed_signs_and_dedupes(monkeypatch):
    """同一 δ 同时出现 +1/-1 符号时必须先聚合相消再排序，且结果绝不重复。"""
    # delta=1: +100 与 -100 完全相消（净贡献 0）；delta=2: +40 与 -10（净贡献 +30）；delta=3: -50（净贡献 -50）
    D = np.array([1] * 200 + [2] * 50 + [3] * 50, dtype=np.int64)
    sign = np.array([1] * 100 + [-1] * 100 + [1] * 40 + [-1] * 10 + [-1] * 50, dtype=np.int64)

    monkeypatch.setattr(
        "cipher_dag.services.dl_decomposition.sweep.scan_block",
        lambda *args, **kwargs: (D, sign),
    )
    w = pick_candidates(0, 0, 0, 0, rounds=4, split_round=1, top_k=2)
    # 净贡献排序应选中 delta=3 (|-50|) 与 delta=2 (|+30|)，淘汰完全相消的 delta=1 (|0|)
    assert w.tolist() == [2, 3]
    assert len(set(w.tolist())) == len(w)


def test_sweep_corr_sum_matches_manual_accumulation():
    """corr_sum 必须等于逐块手算之和。"""
    dx, dy, mx, my = 0x8100, 0x8102, 0x0008, 0x0008
    res = sweep(dx, dy, mx, my, rounds=4, split_round=4, blocks=2, workers=2, top_k=5)
    manual = 0
    for c in range(2):
        from cipher_dag.services.dl_decomposition.speck32 import scan_block
        _, sign = scan_block(c, dx, dy, mx, my, 4, 4)
        manual += int(sign.sum())
    assert res["corr_sum"] == manual
    assert res["samples"] == 2 * BLOCK


def test_sweep_tail_identity_holds():
    """长尾恒等式：tail.acc == corr_sum - Σ(watched.acc)，带符号不丢。"""
    res = sweep(0x8100, 0x8102, 0x0008, 0x0008, rounds=4, split_round=4,
                blocks=2, workers=2, top_k=5)
    watched_acc = sum(f["acc"] for f in res["families"])
    assert res["tail"]["acc"] == res["corr_sum"] - watched_acc
    watched_cnt = sum(f["cnt"] for f in res["families"])
    assert res["tail"]["cnt"] == res["samples"] - watched_cnt


def test_sweep_progress_callback_monotonic():
    seen = []
    sweep(0x8100, 0x8102, 0x0008, 0x0008, rounds=4, split_round=2,
          blocks=4, workers=2, top_k=3, progress_cb=lambda d, t: seen.append((d, t)))
    assert seen == [(1, 4), (2, 4), (3, 4), (4, 4)]


def test_sweep_families_sorted_by_abs_contribution():
    res = sweep(0x8100, 0x8102, 0x0008, 0x0008, rounds=4, split_round=4,
                blocks=2, workers=2, top_k=10)
    accs = [abs(f["acc"]) for f in res["families"]]
    assert accs == sorted(accs, reverse=True)


def test_sweep_zero_difference_is_degenerate():
    """Δ=0 时所有状态的中间差分都是 0，相关度分子 = 2^32（未除）。"""
    res = sweep(0, 0, 0xFFFF, 0xFFFF, rounds=2, split_round=1,
                blocks=1, workers=1, top_k=3)
    assert res["corr_sum"] == BLOCK
    assert res["families"][0]["delta"] == 0
    assert res["families"][0]["cnt"] == BLOCK
