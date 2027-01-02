from ...operator_registry import OperatorRegistry
from cipher_dag.utils.stp_expr import shift, bvxor

# ========== 非线性算子 ==========

@OperatorRegistry.register(
    "sbox",
    namespace="stp/dif",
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
    namespace="stp/dif",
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
    namespace="stp/dif",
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
    namespace="stp/dif",
    description="模加差分传播约束（含权重计算）",
    required_props=["_node_id"],
    min_srcs=2,
)
def handle_dif_modadd(backend, dst: str, srcs: list, props: dict):
    if len(srcs) < 2:
        return
    in1, in2, out = srcs[0], srcs[1], dst
    node_id = props.get('_node_id', 'unknown').replace('-', '_')
    r = backend.round_num
    word_size = backend.config.word_size

    weight_vec_var = f"w_vec_{node_id}_r{r}"
    weight_val_var = f"w_val_{node_id}_r{r}"

    backend.vm.add_custom_declaration(weight_vec_var, word_size)  
    backend.vm.add_custom_declaration(weight_val_var, 16)           
    
    s_in1 = shift(in1, 1, word_size)
    s_in2 = shift(in2, 1, word_size)
    s_out = shift(out, 1, word_size)

    xor1 = bvxor(f"~{s_in1}", s_in2)
    xor2 = bvxor(f"~{s_in1}", s_out)
    xor3 = bvxor(in1, bvxor(in2, bvxor(out, shift(in2, 1, word_size))))

    zero = "0bin" + "0" * word_size
    backend.constraints.append(
        f"ASSERT((({xor1} & {xor2}) & ({xor3})) = {zero});"
    )

    # 3. 生成权重约束（内联原 dif.py Weight 的逻辑）
    zhi = f"zhi_{node_id}_r{r}"
    backend.vm.add_custom_declaration(zhi, word_size)

    backend.constraints.append(
        "ASSERT(" + zhi + "= ~("
        + bvxor(f"~{s_in1}", s_in2) + "&"
        + bvxor(f"~{s_in1}", s_out) + "));"
    )

    sum_str = f"ASSERT({weight_val_var} = BVPLUS(16"
    for j in range(word_size):
        sum_str += f", 0bin{'0'*15}@{zhi}[{j}:{j}]"
    sum_str += "));"
    backend.constraints.append(sum_str)

    # 4. 记录权重（走正规接口）
    backend.add_weight(weight_val_var)  # 🔴 改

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