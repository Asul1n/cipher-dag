# backend/tests/unit/test_round_schedule_parser.py
"""BaseGraphParser 图上下文与多图调度测试"""
import pytest
from services.analyzers.GraphParser import BaseGraphParser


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
