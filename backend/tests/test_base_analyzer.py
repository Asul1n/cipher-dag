# backend/tests/test_base_analyzer.py
import pytest
from services.analyzers.base_analyzer import BaseAnalyzer


class ConcreteAnalyzer(BaseAnalyzer):
    """Test implementation of BaseAnalyzer"""

    def _parse_round(self, round_idx: int) -> None:
        pass

    def _get_namespace(self) -> str:
        return "test/namespace"

    def _build_result(self) -> dict:
        return {"test": "result"}

    def _apply_user_constraints(self) -> None:
        pass


def test_base_analyzer_init():
    """Test BaseAnalyzer initializes with payload correctly"""
    payload = {
        "basicParams": {
            "algorithmName": "TestAlgo",
            "roundNum": 2,
            "blockSize": 64,
            "branchNum": 2
        },
        "roundFunction": {
            "nodes": [
                {"id": "input1", "type": "input", "label": "input1"}
            ],
            "edges": []
        }
    }

    analyzer = ConcreteAnalyzer(payload)

    assert analyzer.algorithm_name == "TestAlgo"
    assert analyzer.round_num == 2
    assert analyzer.block_size == 64
    assert analyzer.branch_num == 2
    assert len(analyzer.nodes) == 1