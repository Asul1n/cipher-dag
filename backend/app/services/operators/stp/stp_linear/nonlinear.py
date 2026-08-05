from app.utils.stp_expr import bvxor, zero_bin
from ...operator_registry import OperatorRegistry
from loguru import logger
from typing import List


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

    width = props.get('width', 32)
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