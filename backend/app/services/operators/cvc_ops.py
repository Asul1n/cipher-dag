from .operator_registry import OperatorRegistry
from typing import List, Dict

@OperatorRegistry.register("xor")
def handle_xor(context, dst: str, srcs: List[str], props: Dict):
    """
    处理异或 (XOR) 逻辑。
    
    @param context: 翻译上下文对象，用于存储生成的约束、声明和全局状态。
    @param dst:     目标变量名，代表当前操作的输出结果。
    @param srcs:    源变量名列表，包含所有参与异或运算的输入节点。
    @param props:   属性字典，本算子中通常不使用，仅作为标准接口保留。
    """
    if not srcs: return
    expr = srcs[0]
    for s in srcs[1:]:
        expr = f"BVXOR({expr}, {s})"
    context.constraints.append(f"ASSERT({dst} = {expr});")

@OperatorRegistry.register("rotate")
def handle_rotate(backend, dst: str, srcs: List[str], props: Dict):
    """
    处理循环移位 (Rotation) 逻辑。
    
    @param backend: 翻译上下文，利用其 solver 执行位级移位操作。
    @param dst:     目标变量名，存放移位后的结果。
    @param srcs:    输入变量名列表，包含被移位的原始节点。
    @param props:   属性字典，必须包含 'offset' (位数) 和 'direction' (方向)。
    """
    if not srcs: return
    offset = props.get('offset', 0)
    direction = props.get('direction', 'left')
    
    expr = (backend.solver.cyclic_left_shift(srcs[0], offset) 
            if direction == 'left' else 
            backend.solver.cyclic_right_shift(srcs[0], offset))
    backend.constraints.append(f"ASSERT({dst} = {expr});")

@OperatorRegistry.register("modadd")
def handle_modadd(backend, dst: str, srcs: List[str], props: Dict):
    """
    处理模加 (Modulo Addition) 逻辑。
    直接复用 dif.py 中 Difference 类的原生 modulo_addition 方法。
    
    @param backend: 翻译上下文，利用其 solver (Difference 实例) 执行模加差分建模。
    @param dst:     目标变量名，代表当前模加操作的输出差分。
    @param srcs:    源变量名列表，包含两个参与模加的输入差分节点。
    @param props:   属性字典，包含用于生成唯一权重变量名的 '_node_id'。
    """
    if len(srcs) < 2:
        return

    # 1. 准备变量名
    in1 = srcs[0]
    in2 = srcs[1]
    out = dst
    node_id = props.get('_node_id', 'unknown').replace('-', '_')

    # 2. 准备权重相关的中间变量名
    # 模加是非线性操作，需要计算权重（概率损失）来评估路径
    weight_vec_var = f"w_vec_{node_id}_r{backend.round_num}"
    weight_val_var = f"w_val_{node_id}_r{backend.round_num}"

    # 3. 在声明区注册这些中间变量
    # 权重向量位宽等于分支位宽，权重数值通常用 16 位表示
    width = backend.default_width
    backend.vm.declarations.append(f"{weight_vec_var} : BITVECTOR({width});")
    backend.vm.declarations.append(f"{weight_val_var} : BITVECTOR(16);")

    # 4. 🌟 直接调用你 dif.py 里的函数生成约束列表
    # 该函数会返回包含传播约束和权重计算的 ASSERT 语句列表
    modadd_constraints = backend.solver.modulo_addition(
        In1=in1, 
        In2=in2, 
        Out1=out, 
        weight_vec_var=weight_vec_var, 
        weight_val_var=weight_val_var
    )

    # 5. 将生成的约束和权重统计变量存入上下文
    backend.constraints.extend(modadd_constraints)
    backend.weights.append(weight_val_var)