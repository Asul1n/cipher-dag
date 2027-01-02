"""编译器单元测试共用的图与 payload 构造辅助。"""

from __future__ import annotations

from typing import Any, Dict, List


def node(nid: str, name: str, ntype: str, **props: Any) -> Dict[str, Any]:
    return {"id": nid, "name": name, "type": ntype, "props": props}


def edge(src: str, tgt: str, source_port: str = "out", target_port: str = "in") -> Dict[str, Any]:
    return {"source": src, "sourcePort": source_port, "target": tgt, "targetPort": target_port}


def basic(
    round_num: int = 1,
    block_size: int = 16,
    branch_num: int = 2,
    algorithm: str = "TestCipher",
) -> Dict[str, Any]:
    return {
        "algorithmName": algorithm,
        "blockSize": block_size,
        "branchNum": branch_num,
        "roundNum": round_num,
        "roundFunction": "F",
    }


def passthrough_graph(
    tag: str = "",
    width: int = 8,
    branch_num: int = 2,
) -> Dict[str, Any]:
    """branch_num 路直通轮图（plain-var input -> plain-var output）。"""
    prefix = f"{tag}_" if tag else ""
    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []
    for i in range(branch_num):
        in_id = f"{prefix}x{i}"
        out_id = f"{prefix}y{i}"
        nodes.append(node(in_id, f"X{i}", "plain-var", bitwidth=width, mode="input"))
        nodes.append(node(out_id, f"Y{i}", "plain-var", bitwidth=width, mode="output"))
        edges.append(edge(in_id, out_id))
    return {"version": 1, "nodes": nodes, "edges": edges}


def payload(
    graph: Dict[str, Any],
    round_num: int = 1,
    block_size: int = 16,
    branch_num: int = 2,
    **extra: Any,
) -> Dict[str, Any]:
    data: Dict[str, Any] = {
        "basicParams": basic(round_num=round_num, block_size=block_size, branch_num=branch_num),
        "roundFunction": graph,
        "mode": "auto",
    }
    data.update(extra)
    return data
