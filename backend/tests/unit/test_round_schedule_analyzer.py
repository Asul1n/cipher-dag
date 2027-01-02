# backend/tests/unit/test_round_schedule_analyzer.py
"""Stp 分析器多轮函数端到端（生成 CVC 结构断言）"""
from cipher_dag.services.analyzers.stp_diff_analyzer import StpDiffAnalyzer
from cipher_dag.services.analyzers.stp_linear_analyzer import StpLinearAnalyzer
from cipher_dag.services.analyzers.unified_diff_analyzer import UnifiedDiffAnalyzer


def _gn(nid, name, ntype, **props):
    return {"id": nid, "name": name, "type": ntype,
            "ports": {"inputs": [], "outputs": ["out"]}, "props": props}


def _edge(s, t, sp="out", tp="in"):
    return {"source": s, "sourcePort": sp, "target": t, "targetPort": tp}


def _arx_graph(tag):
    """2 分支 ARX：x=x^k, y=y, 输出(x,y)。tag 区分节点 id 避免跨图重名。"""
    return {
        "nodes": [
            _gn(f"{tag}_xin", "X0", "plain-var", mode="input", bitwidth=8),
            _gn(f"{tag}_yin", "X1", "plain-var", mode="input", bitwidth=8),
            _gn(f"{tag}_key", "K", "key-var", bitwidth=8),
            _gn(f"{tag}_xor", "XOR", "xor", bitwidth=8),
            _gn(f"{tag}_xout", "Y0", "plain-var", mode="output", bitwidth=8),
            _gn(f"{tag}_yout", "Y1", "plain-var", mode="output", bitwidth=8),
        ],
        "edges": [
            _edge(f"{tag}_xin", f"{tag}_xor"), _edge(f"{tag}_key", f"{tag}_xor", "out", "in-r"),
            _edge(f"{tag}_xor", f"{tag}_xout"), _edge(f"{tag}_yin", f"{tag}_yout"),
        ],
    }


def _basic(round_num=4):
    return {"algorithmName": "BalletLike", "blockSize": 16, "branchNum": 2,
            "roundNum": round_num, "roundFunction": "F"}


def _payload(g_a, g_b, round_num=4, last=None):
    p = {"basicParams": _basic(round_num), "roundFunction": g_a,
         "roundFunctions": [g_a, g_b], "roundCycle": [0, 1],
         "isLastRoundDifferent": last is not None,
         "mode": "auto"}
    if last is not None:
        p["lastRoundFunction"] = last
    return p


def _cvc(analyzer):
    return analyzer.parse()["cvc"]


class TestStpDiffMultiRound:
    def test_alternation_emits_both_graphs(self):
        a, b = _arx_graph("A"), _arx_graph("B")
        p = _payload(a, b, round_num=4)
        cvc = _cvc(StpDiffAnalyzer(p))
        assert "v_xor_A_xor_r1" in cvc      # 第 1 轮用图 A
        assert "v_xor_B_xor_r2" in cvc      # 第 2 轮用图 B
        assert "v_xor_A_xor_r3" in cvc      # 第 3 轮用图 A
        assert "v_xor_B_xor_r4" in cvc      # 第 4 轮用图 B

    def test_cross_round_link_by_branch(self):
        a, b = _arx_graph("A"), _arx_graph("B")
        p = _payload(a, b, round_num=2)
        cvc = _cvc(StpDiffAnalyzer(p))
        assert "ASSERT(input1_r2 = output1_r1);" in cvc
        assert "ASSERT(input2_r2 = output2_r1);" in cvc

    def test_last_round_uses_last_graph(self):
        a, b, z = _arx_graph("A"), _arx_graph("B"), _arx_graph("Z")
        p = _payload(a, b, round_num=3, last=z)
        cvc = _cvc(StpDiffAnalyzer(p))
        assert "v_xor_Z_xor_r3" in cvc

    def test_single_graph_backward_compat(self):
        a = _arx_graph("A")
        p = {"basicParams": _basic(2), "roundFunction": a, "mode": "auto"}
        cvc = _cvc(StpDiffAnalyzer(p))
        assert "v_xor_A_xor_r1" in cvc
        assert "v_xor_A_xor_r2" in cvc


class TestStpLinearMultiRound:
    def test_alternation_emits_both_graphs(self):
        a, b = _arx_graph("A"), _arx_graph("B")
        p = _payload(a, b, round_num=4)
        cvc = _cvc(StpLinearAnalyzer(p))
        assert "v_xor_A_xor_r1" in cvc
        assert "v_xor_B_xor_r2" in cvc
        assert "v_xor_A_xor_r3" in cvc
        assert "v_xor_B_xor_r4" in cvc

    def test_cross_round_link_by_branch(self):
        a, b = _arx_graph("A"), _arx_graph("B")
        p = _payload(a, b, round_num=2)
        cvc = _cvc(StpLinearAnalyzer(p))
        assert "ASSERT(input1_r2 = output1_r1);" in cvc


class TestUnifiedDiffMultiRound:
    def test_get_var_uses_base_meta(self):
        a = _arx_graph("A")
        p = {"basicParams": _basic(1), "roundFunction": a, "mode": "auto"}
        an = UnifiedDiffAnalyzer(p)
        assert an.get_var("A_xin", 1) == "input1_r1"
        assert an.get_var("A_xor", 1) == "v_xor_A_xor_r1"

    def test_link_pairs_cross_graph(self):
        a, b = _arx_graph("A"), _arx_graph("B")
        p = _payload(a, b, round_num=2)
        an = UnifiedDiffAnalyzer(p)
        pairs = an.link_vars_by_branch(1, 2)
        assert ("output1_r1", "input1_r2") in pairs
        assert ("output2_r1", "input2_r2") in pairs
