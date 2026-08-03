from utils.stp_expr import shift, bvxor, zero_bin
from ...operator_registry import OperatorRegistry
from ..shared.stp_linear import handle_xor_impl

@OperatorRegistry.register("xor", namespace="stp/linear", min_srcs=2)
def handle_stp_linear_xor(backend, dst, srcs, props):
    """线性 XOR：和差分公式完全一样，复用"""
    handle_xor_impl(backend, dst, srcs, props)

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
    word_size = backend.config.block_size // backend.config.branch_number
    
    inP_array = [f"{inP}_{i}" for i in range(word_size - 1, -1, -1)]
    
    # 🔑 关键区别：线性用转置矩阵
    outP_array = backend.config.matrix_transpose_mul(inP_array)
    
    inP_cascade = "@".join(inP_array)
    outP_cascade = "@".join(outP_array)
    
    backend.constraints.append(f"ASSERT({inP} = {inP_cascade});")
    backend.constraints.append(f"ASSERT({outP} = {outP_cascade});")