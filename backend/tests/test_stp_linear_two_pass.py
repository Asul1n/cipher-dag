# backend/tests/test_stp_linear_two_pass.py
"""两趟 pass 纯 helper 单测（Task 1）。

覆盖 StpLinearAnalyzer 上四个 @staticmethod helper：
  - _rot_expr / _adjoint_rot_expr：旋转前向 / 伴随表达式
  - _combine_coeff / _xor_accum：系数组合

这些 helper 是通用双向系数流（coeff(W) = forward(W) ⊕ backward(W)）的基础。
"""
import json
from pathlib import Path

import pytest

from app.services.analyzers.stp_linear_analyzer import StpLinearAnalyzer


def _load_speck_payload(round_num=1):
    """从 roundfunc 库加载 Speck-32 图。"""
    lib_path = Path(__file__).resolve().parents[1] / "app" / "data" / "roundfunc_library.json"
    data = json.loads(lib_path.read_text(encoding="utf-8"))
    entry = next(e for e in data["entries"] if e["name"] == "Speck-32")
    return {
        "basicParams": {
            "algorithmName": "Speck-32",
            "roundNum": round_num,
            "blockSize": entry["branch_num"] * entry["bitwidth"],
            "branchNum": entry["branch_num"],
        },
        "roundFunction": entry["graph"],
    }


@pytest.fixture
def analyzer():
    return StpLinearAnalyzer(_load_speck_payload(round_num=1))


# --------------------------------------------------------------------- #
#  _rot_expr：旋转前向表达式（data ROL/ROR → 掩码同向旋转）
# --------------------------------------------------------------------- #

def test_rot_expr_left_2(analyzer):
    assert analyzer._rot_expr("a", {"direction": "left", "offset": 2}, 16) == \
        "((a << 2)[15:0] | (a >> 14)[15:0])"


def test_rot_expr_right_2(analyzer):
    assert analyzer._rot_expr("a", {"direction": "right", "offset": 2}, 16) == \
        "((a >> 2)[15:0] | (a << 14)[15:0])"


def test_rot_expr_offset_mod_width(analyzer):
    assert analyzer._rot_expr("a", {"direction": "left", "offset": 18}, 16) == \
        "((a << 2)[15:0] | (a >> 14)[15:0])"


def test_rot_expr_offset_zero_identity(analyzer):
    assert analyzer._rot_expr("a", {"direction": "left", "offset": 0}, 16) == "a"


# --------------------------------------------------------------------- #
#  _adjoint_rot_expr：旋转伴随表达式（data ROL → 掩码 ROTR，data ROR → 掩码 ROL）
# --------------------------------------------------------------------- #

def test_adjoint_rot_expr_left_mirrors_right(analyzer):
    assert analyzer._adjoint_rot_expr("a", {"direction": "left", "offset": 2}, 16) == \
        "((a >> 2)[15:0] | (a << 14)[15:0])"


def test_adjoint_rot_expr_right_mirrors_left(analyzer):
    assert analyzer._adjoint_rot_expr("a", {"direction": "right", "offset": 2}, 16) == \
        "((a << 2)[15:0] | (a >> 14)[15:0])"


def test_adjoint_rot_expr_offset_zero_identity(analyzer):
    assert analyzer._adjoint_rot_expr("a", {"direction": "left", "offset": 0}, 16) == "a"


# --------------------------------------------------------------------- #
#  _combine_coeff：合并前向/后向系数
# --------------------------------------------------------------------- #

def test_combine_coeff_both_non_none(analyzer):
    assert analyzer._combine_coeff("x", "y") == "BVXOR(x, y)"


def test_combine_coeff_first_none(analyzer):
    assert analyzer._combine_coeff(None, "y") == "y"


def test_combine_coeff_second_none(analyzer):
    assert analyzer._combine_coeff("x", None) == "x"


def test_combine_coeff_both_none(analyzer):
    assert analyzer._combine_coeff(None, None) is None


# --------------------------------------------------------------------- #
#  _xor_accum：系数累加
# --------------------------------------------------------------------- #

def test_xor_accum_none_existing(analyzer):
    assert analyzer._xor_accum(None, "x") == "x"


def test_xor_accum_both(analyzer):
    assert analyzer._xor_accum("x", "y") == "BVXOR(x, y)"
