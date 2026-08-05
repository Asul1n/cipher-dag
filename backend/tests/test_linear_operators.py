# backend/tests/test_linear_operators.py
import pytest
from app.services.analyzers.stp_linear_analyzer import StpLinearAnalyzer


def test_rotate_linear_operator():
    """Test ROTATE operator registration and execution"""
    payload = {
        "basicParams": {
            "algorithmName": "TestRotate",
            "roundNum": 1,
            "blockSize": 32,
            "branchNum": 1
        },
        "roundFunction": {
            "nodes": [
                {"id": "input1", "type": "input", "label": "input1"},
                {"id": "rotate1", "type": "rotate", "label": "rotate1",
                 "props": {"shift": 3, "direction": "left"}},
                {"id": "output1", "type": "output", "label": "output1"}
            ],
            "edges": [
                {"source": "input1", "target": "rotate1"},
                {"source": "rotate1", "target": "output1"}
            ]
        }
    }

    analyzer = StpLinearAnalyzer(payload)
    result = analyzer.parse()

    # Check constraint generated
    assert len(analyzer.constraints) > 0
    assert any("<<" in c for c in analyzer.constraints)


def test_rotate_right_linear_operator():
    """Test ROTATE operator with right rotation"""
    payload = {
        "basicParams": {
            "algorithmName": "TestRotateRight",
            "roundNum": 1,
            "blockSize": 32,
            "branchNum": 1
        },
        "roundFunction": {
            "nodes": [
                {"id": "input1", "type": "input", "label": "input1"},
                {"id": "rotate1", "type": "rotate", "label": "rotate1",
                 "props": {"shift": 5, "direction": "right", "width": 32}},
                {"id": "output1", "type": "output", "label": "output1"}
            ],
            "edges": [
                {"source": "input1", "target": "rotate1"},
                {"source": "rotate1", "target": "output1"}
            ]
        }
    }

    analyzer = StpLinearAnalyzer(payload)
    result = analyzer.parse()

    # Check constraint generated
    assert len(analyzer.constraints) > 0
    # Right rotation should use >> operator
    assert any(">>" in c for c in analyzer.constraints)