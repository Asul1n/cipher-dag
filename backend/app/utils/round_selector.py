"""轮调度语义：select_round_graph(r) 决定第 r 轮用哪张轮函数图。"""

from typing import Any, Dict, List, Optional


def select_round_graph(payload: Dict[str, Any], r: int) -> Optional[Dict[str, Any]]:
    """按轮次选择轮函数图。r 从 1 开始。

    语义（对应设计文档 3.2 节）：
    - 无 roundFunctions → 每轮用 roundFunction
    - isLastRoundDifferent 且 r == roundNum → lastRoundFunction
    - 否则 roundFunctions[roundCycle[(r-1) % len(roundCycle)]]
    """
    round_functions: Optional[List[Dict[str, Any]]] = payload.get("roundFunctions") or None
    is_last_diff = bool(payload.get("isLastRoundDifferent", False))
    round_num = int(payload.get("basicParams", {}).get("roundNum", 1))

    if not round_functions:
        return payload.get("roundFunction")

    if is_last_diff and r == round_num:
        return payload.get("lastRoundFunction")

    round_cycle: List[int] = payload.get("roundCycle") or [0]
    gi = round_cycle[(r - 1) % len(round_cycle)]
    return round_functions[gi]
