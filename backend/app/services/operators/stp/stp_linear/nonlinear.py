from utils.stp_expr import bvxor, zero_bin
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
    constraint = f"ASSERT({out_var} = {in_var});"
    backend.constraints.append(constraint)

    # 添加权重变量（用于最优线性搜索）
    weight_var = f"weight_{out_var}"
    backend.ensure_declaration(weight_var, 32)

    # 权重约束：对于理想 S-box，权重为 0（完全线性）
    # 实际应用中应根据 LAT 计算
    backend.constraints.append(f"ASSERT({weight_var} = 0hex00000000);")
    backend.weight_vars.append(weight_var)

    logger.debug(f"S-box 线性约束已生成: {constraint}")


@OperatorRegistry.register("modadd", namespace="stp/linear", min_srcs=2)
def handle_stp_linear_modadd(backend, dst: str, srcs: List[str], props: dict):
    """
    线性分析中的 MODADD 约束生成

    原理：模加法的线性近似
    对于 z = x + y mod 2^n，有近似关系：
    Γz · z = Γx · x ⊕ Γy · y ⊕ bias

    其中 bias 取决于 Γx, Γy, Γz 的选择。
    """
    if len(srcs) < 2:
        logger.warning("MODADD 需要至少2个输入")
        return

    x_var, y_var = srcs[0], srcs[1]
    z_var = dst

    width = int(props.get('width', props.get('bitwidth', backend.config.word_size)))
    use_simple = props.get('use_simple_approx', True)

    if use_simple:
        _apply_simple_modadd_approx(backend, x_var, y_var, z_var, width)
    else:
        _apply_precise_modadd_approx(backend, x_var, y_var, z_var, width)


def _apply_simple_modadd_approx(backend, x_var: str, y_var: str, z_var: str, width: int):
    """
    简化 MODADD 线性近似

    使用 XOR 近似：Γz = Γx ⊕ Γy
    偏差：Prob(Γz·z = Γx·x ⊕ Γy·y) = 1/2 + ε

    对于基础分析，这是一个合理的简化。
    """
    logger.info(f"应用简单 MODADD 近似: {x_var} + {y_var} = {z_var}")

    # 线性约束：output_mask = input_mask1 XOR input_mask2
    constraint = f"ASSERT({z_var} = {bvxor(x_var, y_var)});"
    backend.constraints.append(constraint)

    # 添加权重变量（用于最优搜索）
    weight_var = f"weight_{z_var}"
    backend.ensure_declaration(weight_var, 32)

    # 权重约束：weight = |width/2|（近似）
    weight_val = width // 2
    backend.constraints.append(f"ASSERT({weight_var} = 0hex{weight_val:08X});")
    backend.weight_vars.append(weight_var)


def _apply_precise_modadd_approx(backend, x_var: str, y_var: str, z_var: str, width: int):
    """
    精确 MODADD 线性近似

    TODO: Implement precise approximation with carry bits
    For now, fall back to simple approximation
    """
    logger.warning("精确 MODADD 近似尚未实现，使用简化版")
    _apply_simple_modadd_approx(backend, x_var, y_var, z_var, width)