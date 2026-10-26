"""固定路径 CVC 的权重上限注入。

概率阈值 2^-N 等价于 total_weight ≤ N。两个固定路径 handler 共用这段逻辑，
避免依赖具体分析器是否已经写出 BVLE 约束（线性分析器就没有）。
"""


def apply_weight_threshold(cvc: str, weight_threshold: int) -> str:
    """在最后一个 QUERY(FALSE); 前插入 total_weight ≤ N。

    - N <= 0：不限，原样返回。
    - CVC 里没有 total_weight 声明：无法按权重约束，原样返回。
    """
    if weight_threshold <= 0 or "total_weight : BITVECTOR" not in cvc:
        return cvc

    stmt = f"ASSERT(BVLE(total_weight, 0hex{weight_threshold:04x}));"
    query_idx = cvc.rfind("QUERY(FALSE);")
    if query_idx == -1:
        return cvc + "\n" + stmt + "\nQUERY(FALSE);\nCOUNTEREXAMPLE;"
    return cvc[:query_idx] + stmt + "\n" + cvc[query_idx:]
