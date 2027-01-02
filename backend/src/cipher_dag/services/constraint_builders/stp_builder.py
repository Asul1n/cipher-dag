"""
STP 约束构建器

生成 STP/CVC 格式的约束，用于差分分析。
"""

from typing import List, Dict, Any, Set, Optional
from loguru import logger
from .base import ConstraintBuilder, ConstraintResult


class StpConstraintBuilder(ConstraintBuilder):
    """
    STP 约束构建器

    生成 CVC 语法的约束，复用现有的 StpBackendContext 和算子注册表。
    """

    def __init__(self, config: Dict[str, Any]):
        """
        初始化 STP 约束构建器

        Args:
            config: 配置字典，包含 block_size, default_width 等
        """
        self.config = config
        self.default_width = config.get('default_width', 32)

        # 变量声明相关
        self._declared_vars: Set[str] = set()
        self.stp_declarations: List[str] = []

        # 约束列表
        self.constraints: List[str] = []

        # 权重列表
        self.weights: List[str] = []

        # 临时导入，避免循环依赖
        from cipher_dag.services.vm.stp_diff_vm import StpVariableManager
        from cipher_dag.core.backend_context import StpBackendContext
        from cipher_dag.schemas.cipher_config import CipherConfig

        # 创建配置
        cipher_config = CipherConfig(
            block_size=config.get('block_size', 128),
            rounds=config.get('round_num', 1),
            branch_number=config.get('branch_num', 4),
            sbox_bit=8,
            sbox_content=[],
            matrix=[],
            nonlinear_type='add'
        )

        self.cipher_config = cipher_config

        # 创建 VM 和 Backend（用于算子调用）
        self.vm = StpVariableManager(
            config=cipher_config,
            round_num=config.get('round_num', 1),
            default_width=self.default_width
        )

        self.backend = StpBackendContext(config=cipher_config, vm=self.vm)

        # 当前轮次（用于生成约束时）
        self.current_round = 1

    # ------------------------------------------------------------------ #
    #  变量声明
    # ------------------------------------------------------------------ #

    def declare_variable(self, var_name: str, width: int) -> None:
        """声明一个比特向量变量"""
        self.ensure_declaration(var_name, width)

    def ensure_declaration(self, var_name: str, width: Optional[int] = None) -> None:
        """
        幂等地注册变量声明，确保 CVC 中先声明、后使用

        Args:
            var_name: 变量名
            width: 比特宽度（默认使用 default_width）
        """
        if var_name is None or var_name in self._declared_vars:
            return
        if width is None:
            width = self.default_width
        self.stp_declarations.append(f"{var_name} : BITVECTOR({width});")
        self._declared_vars.add(var_name)

    # ------------------------------------------------------------------ #
    #  约束添加
    # ------------------------------------------------------------------ #

    def add_constraint(self, constraint: str) -> None:
        """添加一条约束"""
        self.constraints.append(constraint)

    def add_weight(self, weight_var: str) -> None:
        """添加权重变量"""
        self.weights.append(weight_var)

    # ------------------------------------------------------------------ #
    #  轮次连接
    # ------------------------------------------------------------------ #

    def link_rounds(self, r: int, output_vars: List[str], input_vars: List[str]) -> None:
        """
        连接相邻轮的变量

        Args:
            r: 当前轮次
            output_vars: 第 r 轮的输出变量列表
            input_vars: 第 r+1 轮的输入变量列表
        """
        for out_var, in_var in zip(output_vars, input_vars):
            if out_var and in_var:
                constraint = f"ASSERT({in_var} = {out_var});"
                self.constraints.append(constraint)
                logger.info(f"轮间连接: {in_var} = {out_var} (round {r} -> {r+1})")

    # ------------------------------------------------------------------ #
    #  算子约束构建
    # ------------------------------------------------------------------ #

    def build_xor(self, dst_var: str, src_vars: List[str], props: Dict) -> None:
        """构建 XOR 约束"""
        from cipher_dag.services.operators import OperatorRegistry

        handler = OperatorRegistry.get_handler("xor", namespace="stp/dif")
        if handler:
            handler(self.backend, dst_var, src_vars, props)
        else:
            logger.warning(f"未找到 XOR 算子处理器")

    def build_modadd(self, dst_var: str, src_vars: List[str], props: Dict) -> None:
        """构建模加约束"""
        from cipher_dag.services.operators import OperatorRegistry

        handler = OperatorRegistry.get_handler("modadd", namespace="stp/dif")
        if handler:
            handler(self.backend, dst_var, src_vars, props)
        else:
            logger.warning(f"未找到 MODADD 算子处理器")

    def build_sbox(self, dst_var: str, src_vars: List[str], props: Dict) -> None:
        """构建 S-box 约束"""
        from cipher_dag.services.operators import OperatorRegistry

        handler = OperatorRegistry.get_handler("sbox", namespace="stp/dif")
        if handler:
            handler(self.backend, dst_var, src_vars, props)
        else:
            logger.warning(f"未找到 S-box 算子处理器")

    def build_rotate(self, dst_var: str, src_vars: List[str], props: Dict) -> None:
        """构建循环移位约束"""
        from cipher_dag.services.operators import OperatorRegistry

        handler = OperatorRegistry.get_handler("rotate", namespace="stp/dif")
        if handler:
            handler(self.backend, dst_var, src_vars, props)
        else:
            logger.warning(f"未找到 ROTATE 算子处理器")

    def build_permute(self, dst_var: str, src_vars: List[str], props: Dict) -> None:
        """构建比特置换约束"""
        from cipher_dag.services.operators import OperatorRegistry

        handler = OperatorRegistry.get_handler("permute", namespace="stp/dif")
        if handler:
            handler(self.backend, dst_var, src_vars, props)
        else:
            logger.warning(f"未找到 PERMUTE 算子处理器")

    def build_node(self, node_type: str, dst_var: str, src_vars: List[str], props: Dict) -> None:
        """
        通用的节点构建方法

        Args:
            node_type: 节点类型
            dst_var: 目标变量
            src_vars: 源变量列表
            props: 节点属性
        """
        from cipher_dag.services.operators import OperatorRegistry

        handler = OperatorRegistry.get_handler(node_type, namespace="stp/dif")
        if handler:
            handler(self.backend, dst_var, src_vars, props)
        else:
            # 没有 handler 的节点只保留声明
            logger.info(f"无算子 {node_type}，仅保留声明")

    # ------------------------------------------------------------------ #
    #  初始约束
    # ------------------------------------------------------------------ #

    def add_initial_nonzero_constraint(self, input_vars: List[str]) -> None:
        """
        添加初始非零约束

        Args:
            input_vars: 输入变量列表
        """
        if not input_vars:
            logger.warning("未找到输入节点，跳过初始非零约束")
            return

        zero_str = f"0bin{'0' * self.default_width}"
        conditions = " AND ".join([f"({v} = {zero_str})" for v in input_vars])
        constraint = f"ASSERT(NOT({conditions}));"
        self.constraints.append(constraint)
        logger.info(f"初始非零约束已添加: NOT( {' AND '.join(input_vars)} = 0 )")

    # ------------------------------------------------------------------ #
    #  结果获取
    # ------------------------------------------------------------------ #

    def get_result(self) -> ConstraintResult:
        """
        获取构建结果

        Returns:
            ConstraintResult: 包含声明、约束和权重
        """
        all_content = []

        # 1. VM 生成的权重声明
        all_content.extend(self.vm.declarations)

        # 2. 中间变量声明
        all_content.extend(self.stp_declarations)

        # 3. 所有约束
        all_content.extend(self.constraints)

        # 4. 权重累加约束
        if self.weights:
            all_content.extend(self._build_weight_constraints())

        return ConstraintResult(
            declarations=self.stp_declarations,
            constraints=all_content,
            weights=self.weights,
            metadata={
                'vm_declarations': self.vm.declarations,
                'backend_constraints': self.backend.constraints,
                'backend_weights': self.backend.weights,
            }
        )

    def get_output_format(self) -> str:
        """返回输出格式"""
        return "cvc"

    # ------------------------------------------------------------------ #
    #  辅助方法
    # ------------------------------------------------------------------ #

    def _build_weight_constraints(self) -> List[str]:
        """构建权重累加约束"""
        lines = []
        lines.append("% --- Weight Accumulation Logic ---")
        lines.append("total_weight : BITVECTOR(16);")

        prev_sum = "0hex0000"
        for i, w_var in enumerate(self.backend.weights):
            step_var = f"w_sum_step_{i}"
            lines.append(f"{step_var} : BITVECTOR(16);")

            # 1-bit 切片需要扩展到 16-bit
            if "[" in w_var and ":" in w_var:
                w_extended = f"0bin{'0'*15}@{w_var}"
            else:
                w_extended = w_var

            lines.append(f"ASSERT({step_var} = BVPLUS(16, {prev_sum}, {w_extended}));")
            prev_sum = step_var

        lines.append(f"ASSERT(total_weight = {prev_sum});")

        limit_bin = format(self.backend.search_limit, '016b')
        lines.append(f"ASSERT(BVLE(total_weight, 0bin{limit_bin}));")
        return lines