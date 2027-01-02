# backend/tests/test_base_analyzer.py
import pytest
from cipher_dag.services.analyzers.base_analyzer import BaseAnalyzer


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


def test_get_var():
    """Test variable name generation"""
    payload = {
        "basicParams": {
            "algorithmName": "TestAlgo",
            "roundNum": 2,
            "blockSize": 64,
            "branchNum": 2
        },
        "roundFunction": {
            "nodes": [
                {"id": "input1", "type": "input", "label": "input1"},
                {"id": "output1", "type": "output", "label": "output1"},
                {"id": "xor1", "type": "xor", "label": "xor1"}
            ],
            "edges": []
        }
    }

    analyzer = ConcreteAnalyzer(payload)

    # Test input variable
    var_name = analyzer.get_var("input1", 1)
    assert var_name == "input1_r1"

    # Test output variable
    var_name = analyzer.get_var("output1", 2)
    assert var_name == "output1_r2"

    # Test intermediate node
    var_name = analyzer.get_var("xor1", 1)
    assert var_name == "v_xor_xor1_r1"


class MockAnalyzer(BaseAnalyzer):
    """Mock analyzer for testing parse workflow"""

    def __init__(self, payload):
        super().__init__(payload)
        self.parse_called = False
        self.rounds_parsed = []

    def _parse_round(self, round_idx: int) -> None:
        self.rounds_parsed.append(round_idx)

    def _get_namespace(self) -> str:
        return "test/namespace"

    def _build_result(self) -> dict:
        return {
            "variables": list(self.variables.keys()),
            "constraints": self.constraints,
            "rounds_parsed": self.rounds_parsed
        }

    def _apply_user_constraints(self) -> None:
        # Add a test constraint
        self.constraints.append("TEST CONSTRAINT")


def test_parse_template_method():
    """Test parse method orchestrates workflow correctly"""
    payload = {
        "basicParams": {
            "algorithmName": "TestAlgo",
            "roundNum": 3,
            "blockSize": 64,
            "branchNum": 2
        },
        "roundFunction": {
            "nodes": [],
            "edges": []
        }
    }

    analyzer = MockAnalyzer(payload)
    # Set user constraints to trigger _apply_user_constraints
    analyzer.set_user_constraints([{"test": "constraint"}])
    result = analyzer.parse()

    # Check workflow executed correctly
    assert len(analyzer.rounds_parsed) == 3
    assert 1 in analyzer.rounds_parsed
    assert 2 in analyzer.rounds_parsed
    assert 3 in analyzer.rounds_parsed

    # Check user constraints applied
    assert "TEST CONSTRAINT" in result["constraints"]

    # Check result structure
    assert "variables" in result
    assert "constraints" in result