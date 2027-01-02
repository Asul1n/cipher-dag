# backend/tests/unit/test_round_schedule_parser.py
"""BaseGraphParser 图上下文与多图调度测试"""
import pytest
from cipher_dag.services.analyzers.GraphParser import BaseGraphParser


class _DummyParser(BaseGraphParser):
    def before_parse(self): pass
    def emit_node(self, node_id, node_type, inputs, props): pass
    def after_parse(self, order): return order
    def link_rounds(self, r): pass


def _payload(nodes, edges, round_num=2, **extra):
    p = {
        "basicParams": {"algorithmName": "T", "blockSize": 32, "branchNum": 2,
                        "roundNum": round_num, "roundFunction": "F"},
        "roundFunction": {"nodes": nodes, "edges": edges},
        "mode": "auto",
    }
    p.update(extra)
    return p


def _gn(nid, name, ntype, **props):
    return {"id": nid, "name": name, "type": ntype,
            "ports": {"inputs": [], "outputs": ["out"]}, "props": props}


class TestGraphCtx:
    def test_builds_ctx_with_topo_order(self):
        nodes = [
            _gn("n_in", "X0", "plain-var", mode="input", bitwidth=8),
            _gn("n_xor", "XOR", "xor", bitwidth=8),
            _gn("n_out", "Y0", "plain-var", mode="output", bitwidth=8),
        ]
        edges = [{"source": "X0", "sourcePort": "out", "target": "XOR", "targetPort": "in"},
                 {"source": "XOR", "sourcePort": "out", "target": "Y0", "targetPort": "in"}]
        parser = _DummyParser(_payload(nodes, edges))
        assert parser._active_order[0] == "n_in"
        assert parser._active_order[-1] == "n_out"
        # get_var 断言在 Task 3（基类 get_var）里覆盖


class TestSchedule:
    def test_alternation_selects_graphs(self):
        nodes_a = [_gn("a_in", "X0", "plain-var", mode="input", bitwidth=8),
                   _gn("a_out", "Y0", "plain-var", mode="output", bitwidth=8)]
        nodes_b = [_gn("b_in", "X0", "plain-var", mode="input", bitwidth=8),
                   _gn("b_out", "Y0", "plain-var", mode="output", bitwidth=8)]
        edges_a = [{"source": "X0", "target": "Y0", "sourcePort": "out", "targetPort": "in"}]
        payload = _payload(
            nodes_a, edges_a, round_num=4,
            roundFunctions=[{"nodes": nodes_a, "edges": edges_a},
                            {"nodes": nodes_b, "edges": edges_a}],
            roundCycle=[0, 1], lastRoundFunction={"nodes": nodes_b, "edges": edges_a},
            isLastRoundDifferent=True,
        )
        parser = _DummyParser(payload)
        # 末轮图追加在池尾（index=len(roundFunctions)=2）
        assert parser.schedule == [0, 1, 0, 2]

    def test_activate_switches_nodes(self):
        nodes_a = [_gn("a_in", "X0", "plain-var", mode="input", bitwidth=8)]
        nodes_b = [_gn("b_in", "X0", "plain-var", mode="input", bitwidth=8)]
        edges = []
        payload = _payload(
            nodes_a, edges, round_num=2,
            roundFunctions=[{"nodes": nodes_a, "edges": edges},
                            {"nodes": nodes_b, "edges": edges}],
            roundCycle=[0, 1],
        )
        parser = _DummyParser(payload)
        parser._activate_graph(0)
        assert "a_in" in parser.nodes
        parser._activate_graph(1)
        assert "b_in" in parser.nodes

    def test_single_graph_backward_compat(self):
        nodes = [_gn("n_in", "X0", "plain-var", mode="input", bitwidth=8)]
        payload = _payload(nodes, [], round_num=3)
        parser = _DummyParser(payload)
        assert parser.schedule == [0, 0, 0]
        assert len(parser.graph_ctx) == 1


class TestStructuralValidation:
    def test_branch_count_mismatch_raises(self):
        g2 = {"nodes": [_gn("a0", "X0", "plain-var", mode="input", bitwidth=8),
                        _gn("a1", "Y0", "plain-var", mode="output", bitwidth=8)],
              "edges": [{"source": "X0", "target": "Y0", "sourcePort": "out", "targetPort": "in"}]}
        g4 = {"nodes": [_gn("b0", "X0", "plain-var", mode="input", bitwidth=8),
                        _gn("b1", "X1", "plain-var", mode="input", bitwidth=8),
                        _gn("b2", "X2", "plain-var", mode="input", bitwidth=8),
                        _gn("b3", "X3", "plain-var", mode="input", bitwidth=8),
                        _gn("b4", "Y0", "plain-var", mode="output", bitwidth=8),
                        _gn("b5", "Y1", "plain-var", mode="output", bitwidth=8),
                        _gn("b6", "Y2", "plain-var", mode="output", bitwidth=8),
                        _gn("b7", "Y3", "plain-var", mode="output", bitwidth=8)],
              "edges": []}
        p = _payload(g2, [], round_num=2,
                     roundFunctions=[g2, g4], roundCycle=[0, 1])
        with pytest.raises(ValueError, match="分支"):
            _DummyParser(p)
