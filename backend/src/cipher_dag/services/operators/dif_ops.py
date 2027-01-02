from .operator_registry import OperatorRegistry

# ========== 基础线性算子 ==========


@OperatorRegistry.register(
    "xor",
    namespace="dif",
    description="差分异或约束，生成 BVXOR 断言",
    required_props=[],
    min_srcs=2,
)
def handle_dif_xor(backend, dst: str, srcs: list, props: dict):
    """异或约束，直接调用 backend 的 BVXOR"""
    if len(srcs) < 2:
        return
    # BVXOR 是链式的，但这里为了统一接口，假设 srcs[0] ^ srcs[1] -> dst
    # 如果有多输入，需要链式处理
    expr = srcs[0]
    for s in srcs[1:]:
        expr = f"BVXOR({expr}, {s})"
    backend.constraints.append(f"ASSERT({dst} = {expr});")

@OperatorRegistry.register(
    "equal",
    namespace="dif",
    description="等值约束",
    required_props=[],
    min_srcs=1,
)
def handle_dif_equal(backend, dst: str, srcs: list, props: dict):
    """等值约束"""
    if not srcs:
        return
    backend.constraints.append(f"ASSERT({dst} = {srcs[0]});")

@OperatorRegistry.register(
    "permute",
    namespace="dif",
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
    namespace="dif",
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
    namespace="dif",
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
    namespace="dif",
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

# ========== 非线性算子 ==========

@OperatorRegistry.register(
    "sbox",
    namespace="dif",
    description="S盒差分传播约束",
    required_props=["S_Constraint"],
    min_srcs=4,
)
def handle_dif_sbox(backend, dst: str, srcs: list, props: dict):
    """
    S盒层约束
    srcs: [inS, outS, inS1, outS1]
    props: {'S_Constraint': int, 'slice_range': (high, low)}
    """
    if len(srcs) < 4:
        return
    inS, outS, inS1, outS1 = srcs[0], srcs[1], srcs[2], srcs[3]
    S_Constraint = props.get('S_Constraint')
    if S_Constraint is None:
        return
    
    if backend.Sbox_bit != 8:
        # 非零输入激活S盒
        for i in range(backend.Sbox_bit):
            backend.constraints.append(
                f"ASSERT(BVGE(S["
                f"{'0bin' + '0'*(8-backend.Sbox_bit)}@{inS}@"
                f"{'0bin' + '0'*(8-backend.Sbox_bit)}@{outS}"
                f"], {inS1}[{S_Constraint - i}:{S_Constraint - i}]));"
            )
        # 输入汉明重量约束
        sum_terms = [f"0bin000@{inS1}[{S_Constraint - i}:{S_Constraint - i}]" 
                     for i in range(backend.Sbox_bit)]
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(4, {', '.join(sum_terms)}), "
            f"0bin000@(S["
            f"{'0bin' + '0'*(8-backend.Sbox_bit)}@{inS}@"
            f"{'0bin' + '0'*(8-backend.Sbox_bit)}@{outS}"
            f"])));"
        )
        # 非零输出激活S盒
        for i in range(backend.Sbox_bit):
            backend.constraints.append(
                f"ASSERT(BVGE(S["
                f"{'0bin' + '0'*(8-backend.Sbox_bit)}@{inS}@"
                f"{'0bin' + '0'*(8-backend.Sbox_bit)}@{outS}"
                f"], {outS1}[{S_Constraint - i}:{S_Constraint - i}]));"
            )
        sum_terms_out = [f"0bin000@{outS1}[{S_Constraint - i}:{S_Constraint - i}]" 
                         for i in range(backend.Sbox_bit)]
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(4, {', '.join(sum_terms_out)}), "
            f"0bin000@(S["
            f"{'0bin' + '0'*(8-backend.Sbox_bit)}@{inS}@"
            f"{'0bin' + '0'*(8-backend.Sbox_bit)}@{outS}"
            f"])));"
        )
    else:
        backend.constraints.append(
            f"ASSERT(NOT(S[{inS}@{outS}] = 0bin0));"
        )

@OperatorRegistry.register(
    "or",
    namespace="dif",
    description="OR 层差分传播约束",
    required_props=["S_Constraint"],
    min_srcs=6,
)
def handle_dif_or(backend, dst: str, srcs: list, props: dict):
    """
    OR 层约束
    srcs: [input1, input2, output1, input_1, input_2, output_1]
    """
    if len(srcs) < 6:
        return
    input1, input2, output1 = srcs[0], srcs[1], srcs[2]
    input_1, input_2, output_1 = srcs[3], srcs[4], srcs[5]
    S_Constraint = props.get('S_Constraint', 0)
    
    pad = '0' * (8 - 2 * backend.Sbox_bit)
    pad_out = '0' * (8 - backend.Sbox_bit)
    s_key = f"0bin{pad}@{input1}@{input2}@0bin{pad_out}@{output1}"
    
    for i in range(backend.Sbox_bit):
        backend.constraints.append(
            f"ASSERT(BVGE(S[{s_key}], {input_1}[{S_Constraint - i}:{S_Constraint - i}]));"
        )
    backend.constraints.append(
        f"ASSERT(BVGE(BVPLUS(4, 0bin000@{input_1}[{S_Constraint}:{S_Constraint}], "
        f"0bin000@{input_2}[{S_Constraint}:{S_Constraint}]), "
        f"0bin000@(S[{s_key}])));"
    )
    for i in range(backend.Sbox_bit):
        backend.constraints.append(
            f"ASSERT(BVGE(S[{s_key}], {output_1}[{S_Constraint - i}:{S_Constraint - i}]));"
        )
    backend.constraints.append(
        f"ASSERT(BVGE(BVPLUS(4, 0bin000@{output_1}[{S_Constraint}:{S_Constraint}]), "
        f"0bin000@(S[{s_key}])));"
    )


@OperatorRegistry.register(
    "and",
    namespace="dif",
    description="AND 层差分传播约束",
    required_props=["S_Constraint"],
    min_srcs=6,
)
def handle_dif_and(backend, dst: str, srcs: list, props: dict):
    """
    AND 层约束（与 OR 结构相同）
    srcs: [input1, input2, output1, input_1, input_2, output_1]
    """
    # 直接复用 OR 的逻辑，因为约束结构完全一致
    handle_dif_or(backend, dst, srcs, props)

@OperatorRegistry.register(
    "modadd",
    namespace="dif",
    description="模加差分传播约束（含权重计算）",
    required_props=["_node_id"],
    min_srcs=2,
)
def handle_dif_modadd(backend, dst: str, srcs: list, props: dict):
    """
    模加算子（已存在于 cvc_ops.py，这里展示如何完全迁移到 dif_ops）
    """
    if len(srcs) < 2:
        return
    in1, in2, out = srcs[0], srcs[1], dst
    node_id = props.get('_node_id', 'unknown').replace('-', '_')
    
    weight_vec_var = f"w_vec_{node_id}_r{backend.round_num if hasattr(backend, 'round_num') else 0}"
    weight_val_var = f"w_val_{node_id}_r{backend.round_num if hasattr(backend, 'round_num') else 0}"
    
    width = backend.Blocksize // backend.Branch_number
    if hasattr(backend, 'vm') and hasattr(backend.vm, 'declarations'):
        backend.vm.declarations.append(f"{weight_vec_var} : BITVECTOR({width});")
        backend.vm.declarations.append(f"{weight_val_var} : BITVECTOR(16);")
    
    constraints = backend.modulo_addition(
        In1=in1, In2=in2, Out1=out,
        weight_vec_var=weight_vec_var,
        weight_val_var=weight_val_var
    )
    backend.constraints.extend(constraints)
    if hasattr(backend, 'weights'):
        backend.weights.append(weight_val_var)

# ========== 高阶组合算子 ==========

@OperatorRegistry.register(
    "function_sbox",
    namespace="dif",
    description="对整个半块应用 S盒层",
    required_props=[],
    min_srcs=2,
)
def handle_function_sbox(backend, dst: str, srcs: list, props: dict):
    """
    对整个半块应用 S盒
    srcs: [InF, OutF]
    """
    if len(srcs) < 2:
        return
    InF, OutF = srcs[0], srcs[1]
    i = backend.Blocksize // backend.Branch_number // backend.Sbox_bit
    
    for num in range(i):
        high = backend.HalfofBlocksize - 1 - num * backend.Sbox_bit
        low = backend.HalfofBlocksize - backend.Sbox_bit - num * backend.Sbox_bit
        in_slice = f"{InF}[{high}:{low}]"
        out_slice = f"{OutF}[{high}:{low}]"
        S_Constraint = backend.HalfofBlocksize - 1 - num * backend.Sbox_bit
        
        handler = OperatorRegistry.get_handler("dif_sbox")
        if handler:
            handler(backend, dst, 
                   [in_slice, out_slice, InF, OutF],
                   {'S_Constraint': S_Constraint})

@OperatorRegistry.register(
    "function_or",
    namespace="dif",
    description="对整个半块应用 OR 层",
    required_props=[],
    min_srcs=3,
)
def handle_function_or(backend, dst: str, srcs: list, props: dict):
    """对整个半块应用 OR"""
    if len(srcs) < 3:
        return
    input1, input2, output = srcs[0], srcs[1], srcs[2]
    i = backend.Blocksize // backend.Branch_number // backend.Sbox_bit
    
    for num in range(i):
        high = backend.HalfofBlocksize - 1 - num * backend.Sbox_bit
        low = backend.HalfofBlocksize - backend.Sbox_bit - num * backend.Sbox_bit
        S_Constraint = high
        
        handler = OperatorRegistry.get_handler("dif_or")
        if handler:
            handler(backend, dst,
                   [f"{input1}[{high}:{low}]", f"{input2}[{high}:{low}]", 
                    f"{output}[{high}:{low}]", input1, input2, output],
                   {'S_Constraint': S_Constraint})

@OperatorRegistry.register(
    "function_and",
    namespace="dif",
    description="对整个半块应用 AND 层",
    required_props=[],
    min_srcs=3,
)
def handle_function_and(backend, dst: str, srcs: list, props: dict):
    """对整个半块应用 AND"""
    if len(srcs) < 3:
        return
    input1, input2, output = srcs[0], srcs[1], srcs[2]
    i = backend.Blocksize // backend.Branch_number // backend.Sbox_bit
    
    for num in range(i):
        high = backend.HalfofBlocksize - 1 - num * backend.Sbox_bit
        low = backend.HalfofBlocksize - backend.Sbox_bit - num * backend.Sbox_bit
        S_Constraint = high
        
        handler = OperatorRegistry.get_handler("dif_and")
        if handler:
            handler(backend, dst,
                   [f"{input1}[{high}:{low}]", f"{input2}[{high}:{low}]", 
                    f"{output}[{high}:{low}]", input1, input2, output],
                   {'S_Constraint': S_Constraint})