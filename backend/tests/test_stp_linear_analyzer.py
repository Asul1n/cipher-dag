# backend/tests/test_stp_linear_analyzer.py
import pytest
from app.services.analyzers.stp_linear_analyzer import StpLinearAnalyzer


def test_linear_analyzer_init():
    """Test StpLinearAnalyzer initialization"""
    payload = {
        "basicParams": {
            "algorithmName": "TestARX",
            "roundNum": 2,
            "blockSize": 64,
            "branchNum": 2
        },
        "roundFunction": {
            "nodes": [
                {"id": "input1", "type": "input", "label": "input1"},
                {"id": "input2", "type": "input", "label": "input2"},
                {"id": "xor1", "type": "xor", "label": "xor1"},
                {"id": "output1", "type": "output", "label": "output1"}
            ],
            "edges": [
                {"source": "input1", "target": "xor1"},
                {"source": "input2", "target": "xor1"},
                {"source": "xor1", "target": "output1"}
            ]
        }
    }

    analyzer = StpLinearAnalyzer(payload)

    assert analyzer.algorithm_name == "TestARX"
    assert analyzer.round_num == 2
    assert analyzer._get_namespace() == "stp/linear"
    assert analyzer.vm is not None