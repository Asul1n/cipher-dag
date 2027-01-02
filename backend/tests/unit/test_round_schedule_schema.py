"""CipherRequest 轮调度字段与 select_round_graph 纯函数测试"""
import pytest
from cipher_dag.schemas.algrithm_model import CipherRequest
from cipher_dag.utils.round_selector import select_round_graph


def _graph(suffix: str) -> dict:
    return {
        "nodes": [{"id": f"i{suffix}", "name": f"in{suffix}", "type": "plain-var",
                   "ports": {"inputs": [], "outputs": ["out"]},
                   "props": {"mode": "input", "bitwidth": 8}}],
        "edges": [],
    }


def _basic(round_num=4):
    return {"algorithmName": "Test", "blockSize": 32, "branchNum": 1,
            "roundNum": round_num, "roundFunction": "F"}


def _req(**kw):
    base = dict(
        basicParams=_basic(),
        roundFunction=_graph("a"),
        mode="auto",
        isLastRoundDifferent=False,
    )
    base.update(kw)
    return base


class TestSelectRoundGraph:
    def test_no_round_functions_returns_default(self):
        p = _req()
        for r in (1, 2, 3):
            assert select_round_graph(p, r) is p["roundFunction"]

    def test_cycle_alternation(self):
        p = _req(roundFunctions=[_graph("a"), _graph("b")], roundCycle=[0, 1])
        assert select_round_graph(p, 1)["nodes"][0]["name"] == "ina"
        assert select_round_graph(p, 2)["nodes"][0]["name"] == "inb"
        assert select_round_graph(p, 3)["nodes"][0]["name"] == "ina"
        assert select_round_graph(p, 4)["nodes"][0]["name"] == "inb"

    def test_last_round_override(self):
        # 注：计划原断言 (p, 3) == "inb" 与权威语义矛盾——roundCycle=[0,1] 时
        # 第 3 轮必为 "ina"（见 test_cycle_alternation），末轮覆盖仅作用于 r==roundNum(4)。
        p = _req(roundFunctions=[_graph("a"), _graph("b")], roundCycle=[0, 1],
                 isLastRoundDifferent=True, lastRoundFunction=_graph("z"))
        assert select_round_graph(p, 1)["nodes"][0]["name"] == "ina"
        assert select_round_graph(p, 3)["nodes"][0]["name"] == "ina"
        assert select_round_graph(p, 4)["nodes"][0]["name"] == "inz"


class TestCipherRequestValidation:
    def test_co_required(self):
        with pytest.raises(ValueError):
            CipherRequest(**_req(roundFunctions=[_graph("a")]))

    def test_cycle_index_out_of_range(self):
        with pytest.raises(ValueError):
            CipherRequest(**_req(roundFunctions=[_graph("a"), _graph("b")], roundCycle=[0, 5]))

    def test_last_round_requires_graph(self):
        with pytest.raises(ValueError):
            CipherRequest(**_req(roundFunctions=[_graph("a")], roundCycle=[0],
                                 isLastRoundDifferent=True))

    def test_normalizes_all_graphs(self):
        # 带 cipher- 前缀的节点在所有图里都应被清洗
        req = CipherRequest(**_req(
            roundFunctions=[_graph("a")], roundCycle=[0],
            roundFunction={"nodes": [{"id": "x", "name": "x", "type": "cipher-xor",
                                      "ports": {"inputs": ["in"], "outputs": ["out"]},
                                      "props": {}}], "edges": []}))
        assert req.roundFunction.nodes[0].type == "xor"
        assert req.roundFunctions[0].nodes[0].type == "plain-var"
