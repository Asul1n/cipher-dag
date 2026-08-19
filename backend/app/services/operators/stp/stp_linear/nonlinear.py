from ...operator_registry import OperatorRegistry
from loguru import logger
from typing import List


@OperatorRegistry.register(
    "sbox",
    namespace="stp/linear",
    description="S盒线性传播约束",
    required_props=[],
    min_srcs=1,
)
def handle_stp_linear_sbox(backend, dst: str, srcs: List[str], props: dict):
    """
    S盒层线性约束

    原理：线性近似
    Γout · S(x) = Γin · x ⊕ bias

    对于线性分析，我们假设输入掩码和输出掩码的关系。
    在最简单的情况下，使用 XOR 近似。

    Args:
        backend: 后端上下文
        dst: 目标变量（输出掩码）
        srcs: 源变量列表 [input_mask]
        props: 配置属性，包括 sbox_bit 和 sbox_config
    """
    if len(srcs) < 1:
        logger.warning("S-box 需要至少1个输入")
        return

    in_var = srcs[0]
    out_var = dst

    # 提取 S-box 配置
    sbox_config = props.get('sbox_config', {})
    bitwidth = sbox_config.get('bitwidth', 8)

    logger.info(f"应用 S-box 线性近似: {in_var} -> {out_var} (bitwidth={bitwidth})")

    # 简化模型：假设输入掩码和输出掩码相同
    # 这是理想 S-box 的线性近似（实际应根据 DDT/LAT 计算）
    # TODO(linear-sbox): 线性 S-box 需按 LAT 建模（LS : ARRAY BITVECTOR(2*m) OF BITVECTOR(16)，
    # 全量填充 weight+1/0 + 按 bitwidth 切片）。数据源：SboxPresets.get(preset_name)。
    # 当前为理想 S-box 占位（out=in, 权重 0），对真实 S-box 不正确。延后另起子任务。
    constraint = f"ASSERT({out_var} = {in_var});"
    backend.constraints.append(constraint)

    # 添加权重变量（用于最优线性搜索）
    weight_var = f"weight_{out_var}"
    backend.ensure_declaration(weight_var, 16)

    # 权重约束：对于理想 S-box，权重为 0（完全线性）
    # 实际应用中应根据 LAT 计算
    backend.constraints.append(f"ASSERT({weight_var} = 0hex0000);")
    backend.weight_vars.append(weight_var)

    logger.debug(f"S-box 线性约束已生成: {constraint}")


@OperatorRegistry.register("modadd", namespace="stp/linear", min_srcs=2)
def handle_stp_linear_modadd(backend, dst: str, srcs: List[str], props: dict):
    """
    线性分析中的 MODADD 约束生成（进位感知模型）。

    原理：z = x + y mod 2^n 的线性近似由进位向量完全刻画（参考 chacha_lin(1).py:14-63）。
    - 引入进位向量 s : BITVECTOR(n+1)
    - 对每位 i 施加 8 条进位不等式，关联 x[i], y[i], z[i], s[i], s[i+1]
    - 最高位进位固定为 0：s[n] = 0
    - 线性相关权重 = 活跃进位位数：Σ_{j=1}^{n-1} s[j]

    Args:
        backend: 后端上下文
        dst: 目标变量（输出掩码）
        srcs: 源变量列表 [x_mask, y_mask]
        props: 配置属性（width/bitwidth 决定加法位宽）
    """
    if len(srcs) < 2:
        logger.warning("MODADD 需要至少2个输入")
        return

    x_var, y_var = srcs[0], srcs[1]
    z_var = dst
    width = int(props.get('width', props.get('bitwidth', backend.config.word_size)))

    s_var = f"carry_{z_var}"
    backend.ensure_declaration(s_var, width + 1)

    # 每位 i 的 8 条进位不等式（移植 chacha_lin(1).py:18-56）
    for i in range(width):
        si, sj = f"{s_var}[{i}:{i}]", f"{s_var}[{i + 1}:{i + 1}]"
        xi, yi, zi = f"{x_var}[{i}:{i}]", f"{y_var}[{i}:{i}]", f"{z_var}[{i}:{i}]"

        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{sj}, 0bin00@{yi}, 0bin00@{si}), BVPLUS(3, 0bin00@{zi}, 0bin00@{xi})));")
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{sj}, 0bin00@{zi}, 0bin00@{xi}), BVPLUS(3, 0bin00@{yi}, 0bin00@{si})));")
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{sj}, 0bin00@{zi}, 0bin00@{si}), BVPLUS(3, 0bin00@{xi}, 0bin00@{yi})));")
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{sj}, 0bin00@{xi}, 0bin00@{si}), BVPLUS(3, 0bin00@{zi}, 0bin00@{yi})));")
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{sj}, 0bin00@{zi}, 0bin00@{yi}), BVPLUS(3, 0bin00@{xi}, 0bin00@{si})));")
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{sj}, 0bin00@{xi}, 0bin00@{yi}), BVPLUS(3, 0bin00@{zi}, 0bin00@{si})));")
        backend.constraints.append(
            f"ASSERT(BVGE(BVPLUS(3, 0bin00@{zi}, 0bin00@{xi}, 0bin00@{yi}, 0bin00@{si}), 0bin00@{sj}));")
        backend.constraints.append(
            f"ASSERT(BVLE(BVPLUS(3, 0bin00@{sj}, 0bin00@{zi}, 0bin00@{xi}, 0bin00@{yi}, 0bin00@{si}), 0bin100));")

    # 最高位进位固定为 0
    backend.constraints.append(f"ASSERT({s_var}[{width}:{width}] = 0bin0);")

    # 动态权重 = 活跃进位位数（第 1..width-1 位）
    weight_var = f"weight_{z_var}"
    backend.ensure_declaration(weight_var, 16)
    terms = [f"0bin{'0' * 15}@{s_var}[{j}:{j}]" for j in range(1, width)]
    if terms:
        backend.constraints.append(f"ASSERT({weight_var} = BVPLUS(16, {', '.join(terms)}));")
    else:
        backend.constraints.append(f"ASSERT({weight_var} = 0hex0000);")
    backend.weight_vars.append(weight_var)

    logger.debug(f"MODADD 进位模型已生成: {x_var} + {y_var} = {z_var} (width={width})")