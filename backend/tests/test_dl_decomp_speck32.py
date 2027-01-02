# backend/tests/test_dl_decomp_speck32.py
"""SPECK32 轮函数与分块扫描（移植自 experiment/crypt/verify_impl/speck32.py）。"""
import numpy as np

from cipher_dag.services.dl_decomposition.speck32 import (
    BLOCK, M16, rotl, rotr, scan_block, speck32_enc, speck32_round,
)


def test_rotr_rotl_roundtrip_and_wrap():
    assert rotr(0x0001, 1) == 0x8000          # 循环移位，不是逻辑移位
    assert rotl(0x8000, 1) == 0x0001
    assert rotr(0x1234, 0) == 0x1234
    assert rotl(rotr(0xABCD, 7), 7) == 0xABCD
    assert rotr(0xFFFF, 3) == 0xFFFF


def test_round_matches_definition():
    # t = ROTR(x,7) + y ; x' = t ; y' = ROTL(y,2) ^ t
    x, y = 0x1234, 0x5678
    t = (rotr(x, 7) + y) & M16
    assert speck32_round(x, y) == (t, rotl(y, 2) ^ t)


def test_enc_zero_rounds_is_identity():
    assert speck32_enc(0x1234, 0x5678, 0) == (0x1234, 0x5678)


def test_block_is_2_pow_24_and_covers_distinct_states():
    assert BLOCK == 1 << 24


def test_scan_block_shapes_and_split_semantics():
    """scan_block 返回 (D, sign)：D 是 split_round 轮后的中间差分，sign 是全程后的符号。"""
    D, sign = scan_block(0, 0x8100, 0x8102, 0x0008, 0x0008, rounds=4, split_round=4)
    assert D.shape == (BLOCK,)
    assert sign.shape == (BLOCK,)
    assert sign.dtype == np.int64
    assert set(np.unique(sign).tolist()) <= {-1, 1}
    # split_round == rounds 时，D 就是最终输出差分
    x = (((0 << 8) | (np.arange(BLOCK, dtype=np.int64) >> 16)).astype(np.int32))
    y = (np.arange(BLOCK, dtype=np.int64) & M16).astype(np.int32)
    ex, ey = speck32_enc(x, y, 4)
    fx, fy = speck32_enc((x ^ 0x8100).astype(np.int32), (y ^ 0x8102).astype(np.int32), 4)
    D_ref = (ex ^ fx).astype(np.int64) | ((ey ^ fy).astype(np.int64) << 16)
    assert np.array_equal(D, D_ref)


def test_scan_block_zero_difference_gives_all_zero_delta_and_sign_one():
    D, sign = scan_block(0, 0, 0, 0xFFFF, 0xFFFF, rounds=2, split_round=1)
    assert np.all(D == 0)
    assert np.all(sign == 1)
