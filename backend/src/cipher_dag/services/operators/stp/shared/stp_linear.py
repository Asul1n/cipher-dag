from cipher_dag.utils.stp_expr import shift, bvxor, zero_bin


def handle_xor_impl(backend, dst: str, srcs: list, props: dict):
    """XOR 的具体实现，被差分和线性同时调用"""
    if len(srcs) == 1:
        # 差分场景：只剩一个数据输入（另一个是 key，差分为 0）
        backend.constraints.append(f"ASSERT({dst} = {srcs[0]});")
    elif len(srcs) >= 2:
        expr = srcs[0]
        for s in srcs[1:]:
            expr = bvxor(expr, s)
        backend.constraints.append(f"ASSERT({dst} = {expr});")
    # len(srcs) == 0 时保持静默（无有效输入）


def handle_equal_impl(backend, dst: str, srcs: list, props: dict):
    """等值约束"""
    if not srcs:
        return
    backend.constraints.append(f"ASSERT({dst} = {srcs[0]});")