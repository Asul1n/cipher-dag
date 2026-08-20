from utils.stp_expr import shift, bvxor, zero_bin
from ...operator_registry import OperatorRegistry
from ..shared.op_common import resolve_op_width
from ..shared.stp_linear import handle_xor_impl

@OperatorRegistry.register("xor", namespace="stp/linear", min_srcs=1)
def handle_stp_linear_xor(backend, dst, srcs, props):
    """线性 XOR：和差分公式完全一样，复用"""
    handle_xor_impl(backend, dst, srcs, props)

@OperatorRegistry.register("rotate", namespace="stp/linear", min_srcs=1)
def handle_stp_linear_rotate(backend, dst: str, srcs: list, props: dict):
    """
    线性分析中的循环移位：Γx' = ROTATE(Γx, n)，与差分一致。
    前端 props 用 offset 表示移位量，宽度取 backend.config.word_size。
    """
    if not srcs:
        return

    src_var = srcs[0]
    offset = int(props.get('offset', 0))
    direction = props.get('direction', 'left')  # 'left' or 'right'
    w = resolve_op_width(backend, props, "rotate", validate=False)

    offset = offset % w

    if offset == 0:
        constraint = f"ASSERT({dst} = {src_var});"
    elif direction == 'left':
        constraint = f"ASSERT({dst} = (({src_var} << {offset})[{w-1}:0] | ({src_var} >> {w - offset})[{w-1}:0]));"
    else:
        constraint = f"ASSERT({dst} = (({src_var} >> {offset})[{w-1}:0] | ({src_var} << {w - offset})[{w-1}:0]));"

    backend.constraints.append(constraint)

@OperatorRegistry.register("permute", namespace="stp/linear", min_srcs=1)
def handle_stp_linear_permute(backend, dst: str, srcs: list, props: dict):
    """
    线性置换算子。
    线性掩码传播使用转置矩阵 M^T。
    """
    if not srcs:
        return
    
    inP = srcs[0]
    outP = props.get('out_name', dst)
    word_size = resolve_op_width(backend, props, "permute", validate=False)
    
    inP_array = [f"{inP}_{i}" for i in range(word_size - 1, -1, -1)]
    
    # 🔑 关键区别：线性用转置矩阵
    outP_array = backend.config.matrix_transpose_mul(inP_array)
    
    inP_cascade = "@".join(inP_array)
    outP_cascade = "@".join(outP_array)
    
    backend.constraints.append(f"ASSERT({inP} = {inP_cascade});")
    backend.constraints.append(f"ASSERT({outP} = {outP_cascade});")

@OperatorRegistry.register("plain-var", namespace="stp/linear", min_srcs=0)
def handle_stp_linear_plain_var(backend, dst, srcs, props):
    """输入/输出变量节点。输出节点 src 非空 → 闭合等值约束。"""
    if srcs:
        backend.constraints.append(f"ASSERT({dst} = {srcs[0]});")