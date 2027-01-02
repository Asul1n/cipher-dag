"""
roundfunc Schema 单元测试
"""
import pytest
from pydantic import ValidationError


def test_roundfunc_graph_valid():
    from cipher_dag.schemas.roundfunc_schema import RoundFunctionGraph

    graph = RoundFunctionGraph(
        version=1,
        nodes=[{
            "id": "n1", "name": "XOR_1", "type": "xor",
            "x": 10, "y": 20,
            "props": {"bitwidth": 8},
        }],
        edges=[{
            "source": "n1", "sourcePort": "out",
            "target": "n2", "targetPort": "in",
        }],
    )
    assert graph.version == 1
    assert graph.nodes[0].id == "n1"
    assert graph.edges[0].source == "n1"


def test_roundfunc_graph_invalid_version():
    from cipher_dag.schemas.roundfunc_schema import RoundFunctionGraph

    with pytest.raises(ValidationError):
        RoundFunctionGraph(
            version=99,
            nodes=[],
            edges=[],
        )


def test_roundfunc_entry_valid():
    from cipher_dag.schemas.roundfunc_schema import RoundFunctionEntry

    entry = RoundFunctionEntry(
        id="uuid-1",
        name="AES Round",
        branch_num=4,
        bitwidth=8,
        tags=["SPN", "AES"],
        is_preset=False,
        source="custom",
        graph={"version": 1, "nodes": [], "edges": []},
    )
    assert entry.branch_num == 4
    assert entry.tags == ["SPN", "AES"]


def test_roundfunc_entry_invalid_source():
    from cipher_dag.schemas.roundfunc_schema import RoundFunctionEntry

    with pytest.raises(ValidationError):
        RoundFunctionEntry(
            id="uuid-1", name="x", branch_num=2, bitwidth=32,
            tags=[], is_preset=False, source="unknown",
            graph={"version": 1, "nodes": [], "edges": []},
        )
