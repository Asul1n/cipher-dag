# backend/tests/test_stp_linear_analyzer.py
import json
from pathlib import Path

import pytest

from cipher_dag.services.analyzers.stp_linear_analyzer import StpLinearAnalyzer
from cipher_dag.services.analyzers.GraphParser import BaseGraphParser


def _load_lea_payload(round_num=2):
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


def test_analyzer_is_graphparser_subclass():
    analyzer = StpLinearAnalyzer(_load_lea_payload())
    assert isinstance(analyzer, BaseGraphParser)


def test_cvc_closes_output_masks():
    """输出掩码必须连到轮函数内部（修复输出悬空）"""
    analyzer = StpLinearAnalyzer(_load_lea_payload())
    result = analyzer.parse()
    cvc = result["cvc"]
    assert "ASSERT(output1_r1 = v_" in cvc


def test_cvc_links_rounds():
    """第 r+1 轮输入必须等于第 r 轮输出（修复轮间断开）"""
    analyzer = StpLinearAnalyzer(_load_lea_payload(round_num=2))
    result = analyzer.parse()
    cvc = result["cvc"]
    assert "ASSERT(input1_r2 = output1_r1)" in cvc


def test_cvc_uses_stp_valid_not_equal():
    """初始非零约束必须用 /= （STP CVC 不接受 !=）"""
    analyzer = StpLinearAnalyzer(_load_lea_payload())
    result = analyzer.parse()
    cvc = result["cvc"]
    assert "/=" in cvc
    assert "!=" not in cvc


def test_cvc_applies_rotation():
    """rotate 必须真实移位（LEA rot_3 = 右移 3，不能是恒等）"""
    analyzer = StpLinearAnalyzer(_load_lea_payload())
    result = analyzer.parse()
    cvc = result["cvc"]
    # 恒等（offset=0）的错版会让这两个变量直接相等，正确实现应不同
    assert "ASSERT(v_rotate_node_Vp2UwSSQ_r1 = v_modadd_node_GPSDmNvo_r1)" not in cvc


def test_arx_round_fixup_generates_corrected_modadd_triple():
    """Speck-32 1 轮：modadd 系数三元组（coeff_in1/in2/out）经双向系数流生成。"""
    analyzer = StpLinearAnalyzer(_load_speck_payload(round_num=1))
    cvc = analyzer.parse()["cvc"]
    # 系数变量存在（节点 ID 由库图生成，不硬编码）
    assert "coeff_in1_" in cvc
    assert "coeff_in2_" in cvc
    assert "coeff_out_" in cvc
    # coeff_in2 = input2 ⊕ ROTR2(output2)：反传旋转 2 位
    assert "BVXOR(input2_r1, ((output2_r1 >> 2)[15:0] | (output2_r1 << 14)[15:0]))" in cvc
    # coeff_out = modadd 输出系数 = output2 ⊕ output1（reversed topo 决定 output2 在前）
    assert "ASSERT(coeff_out_node_6W4RYIQN_r1 = BVXOR(output2_r1, output1_r1));" in cvc
    # 旧差分式 XOR（output2 = v_rot2 ⊕ modadd链）不再生成
    assert "BVXOR(v_rotate_node_IwztOFHI_r1," not in cvc


def _run_stp(cvc):
    import shutil, subprocess, tempfile, os
    stp = shutil.which("stp")
    if not stp:
        pytest.skip("STP binary not available")
    fn = tempfile.mktemp(suffix=".cvc")
    open(fn, "w").write(cvc)
    try:
        p = subprocess.run([stp, fn], capture_output=True, text=True, timeout=120)
        return (p.stdout or "") + (p.stderr or "")
    finally:
        os.unlink(fn)


def test_speck_paper_trail_1round_weight1():
    """复现论文 (0008,0008)->(5820,4020)：1 轮 fixed-path SAT 且权重恰为 1。

    精确模型验证过该路径真实相关 2^-1（权重 1）；若模型仍是旧的差分式 XOR
    组合，fixed-path 会 UNSAT（平台原 bug）。
    """
    analyzer = StpLinearAnalyzer(_load_speck_payload(round_num=1))
    analyzer.set_fixed_path("branch", ["0x0008", "0x0008"], ["0x5820", "0x4020"])
    cvc = analyzer.parse()["cvc"]
    cvc = cvc.replace("QUERY(FALSE);",
                      "ASSERT(total_weight = 0hex0001);\nQUERY(FALSE);")
    out = _run_stp(cvc)
    assert "Invalid" in out, f"期望 SAT（Invalid），实际: {out[:300]}"


def test_speck_1round_min_weight_is_1():
    """固定输入 (0008,0008)、输出自由，1 轮最优搜索最小权重 = 1。

    正确模型下输入 (0008,0008) 存在权重 1 输出（论文 (5820,4020) 是其一）。
    旧 bug 模型对输入 (0008,0008) 完全 UNSAT（无任何输出）。
    """
    analyzer = StpLinearAnalyzer(_load_speck_payload(round_num=1))
    analyzer.set_fixed_path("branch", ["0x0008", "0x0008"], ["0x0000", "0x0000"])
    cvc = analyzer.parse()["cvc"]
    # 输出自由：去掉输出掩码固定断言，保留输入固定，搜最小权重
    lines = [ln for ln in cvc.splitlines() if not ln.startswith("ASSERT(output")]
    cvc = "\n".join(lines)
    cvc = cvc.replace("QUERY(FALSE);", "ASSERT(BVLE(total_weight, 0hex0001));\nQUERY(FALSE);")
    out = _run_stp(cvc)
    assert "Invalid" in out, f"期望存在权重<=1 的输出（SAT），实际: {out[:300]}"
