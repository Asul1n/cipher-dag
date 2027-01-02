# backend/tests/unit/test_fixed_sides.py
"""「固定哪端」的纯函数：解析固定端、去重键、变量名、归一化。"""
import pytest

from cipher_dag.services.analyzers.fixed_sides import (
    Side,
    dedupe_side,
    normalize_branch_values,
    resolve_fixed_sides,
    side_var,
)


def test_resolve_input_only():
    assert resolve_fixed_sides(['0x1'], None) == (Side.INPUT,)


def test_resolve_output_only():
    assert resolve_fixed_sides(None, ['0x1']) == (Side.OUTPUT,)


def test_resolve_both():
    assert resolve_fixed_sides('0x1', '0x2') == (Side.INPUT, Side.OUTPUT)


def test_resolve_all_zero_value_still_counts_as_present():
    """固定成全 0 是合法输入，不能当"没填"。"""
    assert resolve_fixed_sides(['0x0', '0x0'], None) == (Side.INPUT,)


def test_resolve_nothing_raises():
    with pytest.raises(ValueError, match='至少需要固定一端'):
        resolve_fixed_sides([], '   ')


def test_resolve_error_mentions_kind():
    """报错要区分差分/掩码，便于前端定位。"""
    with pytest.raises(ValueError, match='掩码'):
        resolve_fixed_sides(None, None, kind='掩码')


def test_dedupe_side_is_the_free_side():
    assert dedupe_side((Side.INPUT,)) == 'output'
    assert dedupe_side((Side.OUTPUT,)) == 'input'
    assert dedupe_side(()) == 'input'                          # 自动搜索：两端全自由
    assert dedupe_side((Side.INPUT, Side.OUTPUT)) == 'input'   # 不该调用，保证全定义


def test_side_var_names():
    assert side_var(Side.INPUT, 2, 4) == 'input2_r1'
    assert side_var(Side.OUTPUT, 2, 4) == 'output2_r4'


def test_normalize_branch_values_from_list():
    assert normalize_branch_values(['0x1', '0x8'], 8, 64) == ['00000001', '00000008']


def test_normalize_branch_values_from_state_splits_by_branch_width():
    assert normalize_branch_values('0x0000000100000002', 8, 64) == ['00000001', '00000002']
