from ..shared.stp_linear import handle_xor_impl, handle_equal_impl
from ...operator_registry import OperatorRegistry

@OperatorRegistry.register("plain-var", namespace="stp/dif", min_srcs=0)
def handle_plain_var(backend, dst, srcs, props):
    """
    输入/输出变量节点。
    输入节点（如 X0）：dst=input1_r1，无 src，无约束。
    输出节点（如 Y0）：dst=output1_r1，src=[v_rotate_xxx_r1]，
    但等值约束应由图连接自然产生，或由 link_rounds 处理，这里不重复生成。
    """
    if srcs:
        backend.constraints.append(f"ASSERT({dst} = {srcs[0]});")

@OperatorRegistry.register(
        "xor", 
        namespace="stp/dif", 
        required_props=[],
        min_srcs=2)
def handle_stp_diff_xor(backend, dst, srcs, props):
    """差分 XOR：直接复用共享实现"""
    handle_xor_impl(backend, dst, srcs, props)

@OperatorRegistry.register(
    "equal",
    namespace="stp/dif",
    description="等值约束",
    required_props=[],
    min_srcs=1,
)
def handle_stp_dif_equal(backend, dst: str, srcs: list, props: dict):
    """等值约束"""
    handle_equal_impl(backend, dst, srcs, props)

@OperatorRegistry.register("rotate", namespace="stp/dif", min_srcs=1)
def handle_rotate(backend, dst, srcs, props):
    """
    循环移位。
    公式：(src << offset)[w-1:0] | (src >> (w-offset))[w-1:0]
    """
    if not srcs:
        return

    offset = props.get('offset', 0)
    direction = props.get('direction', 'left')
    w = backend.config.word_size

    src = srcs[0]

    # 处理边界情况：旋转 0 或 width 位等于不旋转
    offset = offset % w

    if offset == 0:
        # 旋转 0 位，直接赋值
        backend.constraints.append(f"ASSERT({dst} = {src});")
    elif direction == 'left':
        # 循环左移：高位移出部分补到低位
        expr = f"(({src} << {offset})[{w-1}:0] | ({src} >> {w - offset})[{w-1}:0])"
        backend.constraints.append(f"ASSERT({dst} = {expr});")
    else:
        # 循环右移
        expr = f"(({src} >> {offset})[{w-1}:0] | ({src} << {w - offset})[{w-1}:0])"
        backend.constraints.append(f"ASSERT({dst} = {expr});")

@OperatorRegistry.register(
    "permute",
    namespace="stp/dif",
    description="比特级置换 (Permutation)",
    required_props=[],
    min_srcs=1,
)
def handle_dif_permute(backend, dst: str, srcs: list, props: dict):
    """
    比特级置换 (Permutation)
    props 需包含: 'out_name' (输出变量名，因为置换可能有多个输出)
    """
    if not srcs:
        return
    inP = srcs[0]
    outP = props.get('out_name', dst)
    
    inP_array = [
        f"{inP}_{i}"
        for i in range(backend.Blocksize // backend.Branch_number - 1, -1, -1)
    ]
    outP_array = backend.DIF_Matrix_mul(inP_array)
    inP_cascade = "@".join(inP_array)
    outP_cascade = "@".join(outP_array)
    
    backend.constraints.append(f"ASSERT({inP} = {inP_cascade});")
    backend.constraints.append(f"ASSERT({outP} = {outP_cascade});")

@OperatorRegistry.register(
    "p_layer_1",
    namespace="stp/dif",
    description="一分支恒等置换",
    required_props=[],
    min_srcs=1,
)
def handle_p_layer_1(backend, dst: str, srcs: list, props: dict):
    """一分支，恒等映射"""
    if not srcs:
        return
    backend.constraints.append(f"ASSERT({dst} = {srcs[0]});")

@OperatorRegistry.register(
    "p_layer_2",
    namespace="stp/dif",
    description="二分支线性置换",
    required_props=["branch_idx"],
    min_srcs=2,
)
def handle_p_layer_2(backend, dst: str, srcs: list, props: dict):
    """二分支置换"""
    if len(srcs) < 2:
        return
    out = backend.DIF_Matrix_mul(srcs[:2])
    # props 中需指明当前是 outP1 还是 outP2
    idx = props.get('branch_idx', 0)
    backend.constraints.append(f"ASSERT({dst} = {out[idx]});")


@OperatorRegistry.register(
    "p_layer_4",
    namespace="stp/dif",
    description="四分支线性置换（修复原代码赋值bug）",
    required_props=["branch_idx"],
    min_srcs=4,
)
def handle_p_layer_4(backend, dst: str, srcs: list, props: dict):
    """四分支置换（修复了原代码的赋值bug）"""
    if len(srcs) < 4:
        return
    out = backend.DIF_Matrix_mul(srcs[:4])
    idx = props.get('branch_idx', 0)
    backend.constraints.append(f"ASSERT({dst} = {out[idx]});")