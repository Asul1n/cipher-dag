# backend/tests/test_stp_linear_two_pass.py
"""两趟 pass 纯 helper 单测（Task 1）。

覆盖 StpLinearAnalyzer 上四个 @staticmethod helper：
  - _rot_expr / _adjoint_rot_expr：旋转前向 / 伴随表达式
  - _combine_coeff / _xor_accum：系数组合

这些 helper 是通用双向系数流（coeff(W) = forward(W) ⊕ backward(W)）的基础。
"""
import json
import math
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


def _load_lea_payload(round_num=1):
    """从 roundfunc 库加载 LEA-128 真实图，构造分析 payload。"""
    lib_path = Path(__file__).resolve().parents[1] / "app" / "data" / "roundfunc_library.json"
    data = json.loads(lib_path.read_text(encoding="utf-8"))
    entry = next(e for e in data["entries"] if e["name"] == "LEA-128")
    return {
        "basicParams": {
            "algorithmName": "LEA-128",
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


# --------------------------------------------------------------------- #
#  Task 3：LEA-128 结构回归（4 分支两趟 pass 行为）
# --------------------------------------------------------------------- #

def test_lea_two_pass_structural(caplog):
    """LEA-128 4 分支：两趟 pass 生成 3 组 coeff 三元组，直通 Y3=X0，无 fallback。"""
    analyzer = StpLinearAnalyzer(_load_lea_payload(round_num=1))
    cvc = analyzer.parse()["cvc"]
    # 恰 3 个 coeff_out 声明
    assert cvc.count("coeff_out_") >= 3
    assert sum(1 for ln in cvc.splitlines()
               if ln.startswith("coeff_out_") and ln.endswith("BITVECTOR(32);")) == 3
    # 直通 Y3=X0：modadd_1 的输入1 = input1 ⊕ output4
    assert "BVXOR(input1_r1, output4_r1)" in cvc
    # ROL9 的伴随 ROTR9（数据 ROL9 → 掩码 ROTR9）
    assert "((output1_r1 >> 9)[31:0] | (output1_r1 << 23)[31:0])" in cvc
    # 无级联共享变量、无 fallback warning
    assert "coeff_cascade_" not in cvc
    assert "回退未修正" not in cvc
    assert not any("回退未修正" in r.message for r in caplog.records)


# --------------------------------------------------------------------- #
#  Task 4：8-bit Speck 型单 modadd 轮——全暴力精确核对
# --------------------------------------------------------------------- #
#  内联图镜像 Speck-32 拓扑（α=ROTR5、β=ROL3，word width=8），modadd 的
#  系数三元组由两趟 pass 生成：(α', β', γ') = (ROTR5(gx), gy⊕ROTR3(gyp),
#  gxp⊕gyp)。满轮相关 C = 2^-16 Σ(-1)^parity，权重 W = -log2|C| 必须为整数
#  且等于平台 total_weight 的最小可行值（SAT@W / UNSAT@(W-1)）。
# --------------------------------------------------------------------- #

def _ROTR5(v: int) -> int:
    return ((v >> 5) | (v << 3)) & 0xFF


def _ROL3(v: int) -> int:
    return ((v << 3) | (v >> 5)) & 0xFF


def _popcount(n: int) -> int:
    return bin(n).count('1')


def _brute_8bit_corr(gx: int, gy: int, gxp: int, gyp: int) -> float:
    """全暴力计算 Speck8 单轮 (x,y)->(x',y') 满轮相关。

    x' = ROTR5(x)+y (mod 256)，y' = x' ^ ROL3(y)；key 为常量不影响相关。
    """
    tot = 0
    for x in range(256):
        for y in range(256):
            xp = (_ROTR5(x) + y) & 0xFF
            yp = xp ^ _ROL3(y)
            s = (_popcount(gx & x) ^ _popcount(gy & y)
                 ^ _popcount(gxp & xp) ^ _popcount(gyp & yp)) & 1
            tot += -1 if s else 1
    return tot / (2 ** 16)


def _load_speck8_inline_payload():
    """内联 8-bit Speck 型单 modadd 轮图（镜像 Speck-32，α=ROTR5、β=ROL3）。"""
    nodes = [
        {"id": "n_x1", "name": "X1", "type": "plain-var",
         "props": {"name": "X1", "bitwidth": 8, "mode": "input"}},
        {"id": "n_x2", "name": "X2", "type": "plain-var",
         "props": {"name": "X2", "bitwidth": 8, "mode": "input"}},
        {"id": "n_rotA", "name": "rotA", "type": "rotate",
         "props": {"name": "rotA", "direction": "right", "offset": 5, "bitwidth": 8}},
        {"id": "n_rotB", "name": "rotB", "type": "rotate",
         "props": {"name": "rotB", "direction": "left", "offset": 3, "bitwidth": 8}},
        {"id": "n_mod", "name": "modadd_1", "type": "modadd",
         "props": {"name": "modadd_1", "bitwidth": 8}},
        {"id": "n_xorK", "name": "xor_1", "type": "xor",
         "props": {"name": "xor_1", "bitwidth": 8}},
        {"id": "n_k", "name": "K1", "type": "key-var",
         "props": {"name": "K1", "bitwidth": 8}},
        {"id": "n_y1", "name": "Y1", "type": "plain-var",
         "props": {"name": "Y1", "bitwidth": 8, "mode": "output"}},
        {"id": "n_xorR", "name": "xor_2", "type": "xor",
         "props": {"name": "xor_2", "bitwidth": 8}},
        {"id": "n_y2", "name": "Y2", "type": "plain-var",
         "props": {"name": "Y2", "bitwidth": 8, "mode": "output"}},
    ]
    edges = [
        {"source": "n_x1", "target": "n_rotA"},
        {"source": "n_x2", "target": "n_rotB"},
        {"source": "n_rotA", "target": "n_mod"},
        {"source": "n_x2", "target": "n_mod"},
        {"source": "n_mod", "target": "n_xorK"},
        {"source": "n_k", "target": "n_xorK"},
        {"source": "n_xorK", "target": "n_y1"},
        {"source": "n_rotB", "target": "n_xorR"},
        {"source": "n_xorK", "target": "n_xorR"},
        {"source": "n_xorR", "target": "n_y2"},
    ]
    return {
        "basicParams": {
            "algorithmName": "Speck8",
            "roundNum": 1,
            "blockSize": 16,
            "branchNum": 2,
        },
        "roundFunction": {"nodes": nodes, "edges": edges},
    }


def _run_stp(cvc: str) -> str:
    """写临时 CVC 并运行 stp，返回 stdout+stderr；stp 缺失则 pytest.skip。"""
    import shutil
    import subprocess
    import tempfile
    import os

    stp = shutil.which("stp")
    if not stp:
        pytest.skip("STP binary not available")
    fn = tempfile.mktemp(suffix=".cvc")
    with open(fn, "w") as f:
        f.write(cvc)
    try:
        p = subprocess.run([stp, fn], capture_output=True, text=True, timeout=120)
        return (p.stdout or "") + (p.stderr or "")
    finally:
        os.unlink(fn)


# 硬编码掩码四元组 (gx,gy,gxp,gyp) 及其满轮相关权重 W=-log2|C|。
# 全部为非平凡（无 0 掩码、无 gxp=gyp=0、无 gx=gy=0），C 经全暴力精确核对：
#   (0x01,0x05,0x40,0x48): C=+0.5      W=1
#   (0x21,0x0a,0x01,0x08): C=+0.25     W=2
#   (0x02,0x11,0x08,0x18): C=+0.125    W=3
#   (0x05,0x01,0x0c,0x21): C=+0.03125  W=5
SPECK8_QUARTETS = [
    (1, 0x01, 0x05, 0x40, 0x48),
    (2, 0x21, 0x0a, 0x01, 0x08),
    (3, 0x02, 0x11, 0x08, 0x18),
    (5, 0x05, 0x01, 0x0c, 0x21),
]


@pytest.mark.parametrize("W,gx,gy,gxp,gyp", SPECK8_QUARTETS)
def test_speck8_round_weight_matches_full_correlation(W, gx, gy, gxp, gyp):
    """8-bit Speck 型单 modadd 轮：平台权重 == -log2|满轮相关|。

    - 全暴力核对相关 C 恰为 ±2^-W（整数权重）。
    - fixed-path 后 total_weight 恰为 W：SAT。
    - total_weight ≤ W-1：UNSAT（W==1 时等价于 total_weight = 0）。
    """
    # 1. 全暴力核对整数权重
    C = _brute_8bit_corr(gx, gy, gxp, gyp)
    assert C != 0
    assert -math.log2(abs(C)) == pytest.approx(W, abs=1e-9)

    # 2. 平台 fixed-path 生成 CVC
    analyzer = StpLinearAnalyzer(_load_speck8_inline_payload())
    analyzer.set_fixed_path(
        "branch",
        [f"0x{gx:02x}", f"0x{gy:02x}"],
        [f"0x{gxp:02x}", f"0x{gyp:02x}"],
    )
    cvc = analyzer.parse()["cvc"]

    # 两趟 pass 生成了 8-bit 系数变量
    assert "coeff_in1_n_mod_r1 : BITVECTOR(8);" in cvc
    assert "coeff_in2_n_mod_r1 : BITVECTOR(8);" in cvc
    assert "coeff_out_n_mod_r1 : BITVECTOR(8);" in cvc

    # 3. 权重恰为 W → SAT（STP 输出 Invalid）
    sat_cvc = cvc.replace(
        "QUERY(FALSE);",
        f"ASSERT(total_weight = 0hex{W:04x});\nQUERY(FALSE);",
    )
    out = _run_stp(sat_cvc)
    assert "Invalid" in out, f"期望权重 {W} SAT，实际: {out[:300]}"

    # 4. 权重 ≤ W-1 → UNSAT（STP 输出 Valid）
    unsat_cvc = cvc.replace(
        "QUERY(FALSE);",
        f"ASSERT(BVLE(total_weight, 0hex{W - 1:04x}));\nQUERY(FALSE);",
    )
    out = _run_stp(unsat_cvc)
    assert "Valid" in out, f"期望权重 < {W} UNSAT，实际: {out[:300]}"
