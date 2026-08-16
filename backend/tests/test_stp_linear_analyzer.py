# backend/tests/test_stp_linear_analyzer.py
import json
from pathlib import Path

from app.services.analyzers.stp_linear_analyzer import StpLinearAnalyzer
from app.services.analyzers.GraphParser import BaseGraphParser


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
