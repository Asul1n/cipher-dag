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


def test_modadd_simple_approx():
    """Test MODADD simple XOR approximation"""
    payload = {
        "basicParams": {
            "algorithmName": "TestMODADD",
            "roundNum": 1,
            "blockSize": 32,
            "branchNum": 2
        },
        "roundFunction": {
            "nodes": [
                {"id": "input1", "type": "input", "label": "input1"},
                {"id": "input2", "type": "input", "label": "input2"},
                {"id": "add1", "type": "modadd", "label": "add1",
                 "props": {"use_simple_approx": True, "width": 32}},
                {"id": "output1", "type": "output", "label": "output1"}
            ],
            "edges": [
                {"source": "input1", "target": "add1"},
                {"source": "input2", "target": "add1"},
                {"source": "add1", "target": "output1"}
            ]
        }
    }

    analyzer = StpLinearAnalyzer(payload)
    result = analyzer.parse()

    # Check constraint generated (should use XOR)
    assert len(analyzer.constraints) > 0
    assert any("BVXOR" in c for c in analyzer.constraints)

    # Check weight variable added
    assert len(analyzer.weight_vars) > 0