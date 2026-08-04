"""
MILP 约束构建器

使用 PuLP 库构建 MILP 模型，用于差分分析。
"""

import pulp
import math
import re
from typing import List, Dict, Any, Set, Optional
from loguru import logger
from .base import ConstraintBuilder, ConstraintResult


class MilpConstraintBuilder(ConstraintBuilder):
    """
    MILP 约束构建器

    使用 PuLP 库构建 MILP 模型，支持：
    - 最优差分路径搜索（概率最大化）
    - 最小活跃 S-box 搜索
    - 长轮数路径搜索
    """

    def __init__(self, config: Dict[str, Any]):
        """
        初始化 MILP 约束构建器

        Args:
            config: 配置字典，包含 block_size, default_width 等
        """
        self.config = config
        self.default_width = config.get('default_width', 32)

        # 创建 PuLP 问题实例
        self.problem = pulp.LpProblem(
            "DiffAnalysis",
            pulp.LpMinimize  # 默认最小化，具体目标由 set_objective 设置
        )

        # 变量池: name -> pulp.LpVariable
        self.variables: Dict[str, pulp.LpVariable] = {}

        # 已声明的变量集合
        self._declared_vars: Set[str] = set()

        # 约束列表（用于记录）
        self.constraints_list: List[str] = []

        # 权重变量（用于目标函数）
        self.weight_vars: List[pulp.LpVariable] = []

        # S-box 活跃指示变量
        self.sbox_active_vars: List[pulp.LpVariable] = []

        # 约束计数器（用于生成唯一约束名）
        self._constraint_idx = 0

        # 当前轮次
        self.current_round = 1

        # 目标函数类型
        self._objective_type: Optional[str] = None

    # ------------------------------------------------------------------ #
    #  变量声明
    # ------------------------------------------------------------------ #

    def declare_variable(self, var_name: str, width: int) -> None:
        """
        声明一个比特向量变量，分解为多个二进制变量

        对于 MILP，我们将 n-bit 变量分解为 n 个 0/1 变量。
        例如：x (32-bit) -> x_0, x_1, ..., x_31

        Args:
            var_name: 变量名
            width: 比特宽度
        """
        if var_name in self._declared_vars:
            return

        for i in range(width):
            bit_var = f"{var_name}_{i}"
            if bit_var not in self.variables:
                self.variables[bit_var] = pulp.LpVariable(
                    bit_var, cat='Binary'
                )

        self._declared_vars.add(var_name)

    def declare_integer_variable(self,
                                  var_name: str,
                                  low: int = 0,
                                  up: int = None) -> pulp.LpVariable:
        """
        声明整数变量（用于权重累加等）

        Args:
            var_name: 变量名
            low: 下界
            up: 上界

        Returns:
            pulp.LpVariable: 整数变量
        """
        if var_name not in self.variables:
            self.variables[var_name] = pulp.LpVariable(
                var_name,
                lowBound=low,
                upBound=up,
                cat='Integer'
            )
        return self.variables[var_name]

    def get_bit_variable(self, var_name: str, bit_idx: int) -> Optional[pulp.LpVariable]:
        """
        获取变量的某个比特

        Args:
            var_name: 变量名
            bit_idx: 比特索引

        Returns:
            pulp.LpVariable: 比特变量，如果不存在返回 None
        """
        bit_var = f"{var_name}_{bit_idx}"
        return self.variables.get(bit_var)

    # ------------------------------------------------------------------ #
    #  约束添加
    # ------------------------------------------------------------------ #

    def add_constraint(self, constraint: str) -> None:
        """
        添加一条约束（记录用）

        Args:
            constraint: 约束描述
        """
        self.constraints_list.append(constraint)

    def add_weight(self, weight_var: str) -> None:
        """
        添加权重变量

        Args:
            weight_var: 权重变量名
        """
        if weight_var not in self.variables:
            w_var = self.declare_integer_variable(weight_var, low=0)
            self.weight_vars.append(w_var)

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
            if not out_var or not in_var:
                continue

            # 确保变量已声明
            self.declare_variable(out_var, self.default_width)
            self.declare_variable(in_var, self.default_width)

            # 对每个比特添加等值约束
            for i in range(self.default_width):
                out_bit = self.get_bit_variable(out_var, i)
                in_bit = self.get_bit_variable(in_var, i)

                if out_bit and in_bit:
                    self._constraint_idx += 1
                    self.problem += (
                        out_bit == in_bit,
                        f"link_r{r}_bit{i}_{self._constraint_idx}"
                    )

            logger.info(f"轮间连接: {in_var} = {out_var} (round {r} -> {r+1})")

    # ------------------------------------------------------------------ #
    #  算子约束构建
    # ------------------------------------------------------------------ #

    def build_xor(self, dst_var: str, src_vars: List[str], props: Dict) -> None:
        """
        构建 XOR 约束

        XOR 约束：dst = src1 ⊕ src2 ⊕ ...

        对于比特 i: dst_i = src1_i + src2_i + ... (mod 2)

        MILP 线性化：dst_i = Σ src_i - 2·aux (aux 是辅助变量)

        Args:
            dst_var: 目标变量
            src_vars: 源变量列表
            props: 节点属性
        """
        width = props.get('width', self.default_width)

        # 确保变量已声明
        self.declare_variable(dst_var, width)
        for src in src_vars:
            self.declare_variable(src, width)

        for i in range(width):
            dst_bit = self.get_bit_variable(dst_var, i)
            src_bits = [self.get_bit_variable(src, i) for src in src_vars]

            if not dst_bit or not all(src_bits):
                continue

            # 创建辅助变量用于线性化
            aux = self._create_aux_variable(prefix=f"aux_xor_{i}", cat='Integer', up=len(src_vars) // 2)

            # 约束: dst = Σ src - 2·aux
            self._constraint_idx += 1
            self.problem += (
                dst_bit == pulp.lpSum(src_bits) - 2 * aux,
                f"xor_{dst_var}_bit{i}_{self._constraint_idx}"
            )

    def build_modadd(self, dst_var: str, src_vars: List[str], props: Dict) -> None:
        """
        构建模加约束

        模加的差分传播有专门的 MILP 模型。
        参考: Matsui 的 MILP 差分模型

        简化版本：只处理加法的进位传播

        Args:
            dst_var: 目标变量
            src_vars: 源变量列表（通常 2 个）
            props: 节点属性
        """
        width = props.get('width', self.default_width)

        if len(src_vars) < 2:
            logger.warning("模加需要至少 2 个源变量")
            return

        # 确保变量已声明
        self.declare_variable(dst_var, width)
        for src in src_vars:
            self.declare_variable(src, width)

        # 创建进位变量
        carry_vars = []
        for i in range(width):
            carry = self._create_aux_variable(prefix=f"carry_{i}", cat='Binary')
            carry_vars.append(carry)

        # 构建模加的差分传播约束（简化版）
        # 完整实现需要考虑差分传播的具体规则
        for i in range(width):
            if i == 0:
                # 最低位：dst[0] = src1[0] + src2[0] (mod 2)
                dst_bit = self.get_bit_variable(dst_var, i)
                src1_bit = self.get_bit_variable(src_vars[0], i)
                src2_bit = self.get_bit_variable(src_vars[1], i)

                aux = self._create_aux_variable(prefix=f"add_aux_{i}", cat='Binary')
                self.problem += dst_bit == src1_bit + src2_bit - 2 * aux
            else:
                # 高位：需要考虑进位
                # dst[i] = src1[i] + src2[i] + carry[i-1] (mod 2)
                dst_bit = self.get_bit_variable(dst_var, i)
                src1_bit = self.get_bit_variable(src_vars[0], i)
                src2_bit = self.get_bit_variable(src_vars[1], i)
                carry_prev = carry_vars[i - 1]

                aux = self._create_aux_variable(prefix=f"add_aux_{i}", cat='Integer', up=2)
                self.problem += dst_bit == src1_bit + src2_bit + carry_prev - 2 * aux

    def build_sbox(self, dst_var: str, src_vars: List[str], props: Dict) -> None:
        """
        构建 S-box 约束

        关键：引入活跃指示变量 active，表示 S-box 是否被激活

        Args:
            dst_var: 目标变量
            src_vars: 源变量列表
            props: 节点属性（可能包含概率信息）
        """
        width = props.get('width', 8)  # S-box 通常是 8-bit

        # 确保变量已声明
        if src_vars:
            self.declare_variable(src_vars[0], width)
        self.declare_variable(dst_var, width)

        # 创建活跃指示变量
        active_var = self._create_aux_variable(
            prefix=f"sbox_active_{dst_var}",
            cat='Binary'
        )
        self.sbox_active_vars.append(active_var)

        # 输入差分非零 ⟹ active = 1
        # 即：如果输入有任意比特为 1，则 active 必须为 1
        if src_vars:
            input_bits = [
                self.get_bit_variable(src_vars[0], i)
                for i in range(width)
            ]

            # active <= sum(input_bits)
            # 即：如果所有输入比特都是 0，active 必须是 0
            self._constraint_idx += 1
            self.problem += (
                active_var <= pulp.lpSum(input_bits),
                f"sbox_active_upper_{self._constraint_idx}"
            )

        # 存储 S-box 概率权重（如果提供）
        probability = props.get('probability')
        if probability is not None and probability > 0:
            weight = -int(math.log2(probability) * 100)  # 负对数概率，放大 100 倍
            self._add_sbox_weight(active_var, weight)

    def build_rotate(self, dst_var: str, src_vars: List[str], props: Dict) -> None:
        """
        构建循环移位约束

        Args:
            dst_var: 目标变量
            src_vars: 源变量列表
            props: 节点属性（包含 offset, direction）
        """
        width = props.get('width', self.default_width)
        offset = props.get('offset', 0)
        direction = props.get('direction', 'left')

        if not src_vars:
            return

        # 确保变量已声明
        self.declare_variable(dst_var, width)
        self.declare_variable(src_vars[0], width)

        src_var = src_vars[0]

        # 循环移位：直接映射比特位置
        for i in range(width):
            src_bit = self.get_bit_variable(src_var, i)
            dst_bit = self.get_bit_variable(dst_var, i)

            if not src_bit or not dst_bit:
                continue

            if direction == 'left':
                # 循环左移：(i + offset) % width
                src_idx = (i + offset) % width
            else:
                # 循环右移：(i - offset) % width
                src_idx = (i - offset) % width

            original_bit = self.get_bit_variable(src_var, src_idx)

            self._constraint_idx += 1
            self.problem += (
                dst_bit == original_bit,
                f"rotate_{dst_var}_bit{i}_{self._constraint_idx}"
            )

    def build_permute(self, dst_var: str, src_vars: List[str], props: Dict) -> None:
        """
        构建比特置换约束

        Args:
            dst_var: 目标变量
            src_vars: 源变量列表
            props: 节点属性
        """
        width = props.get('width', self.default_width)

        if not src_vars:
            return

        # 确保变量已声明
        self.declare_variable(dst_var, width)
        self.declare_variable(src_vars[0], width)

        # 比特置换：根据置换表映射比特
        # 这里使用简化的恒等映射，实际需要根据具体的置换表
        for i in range(width):
            src_bit = self.get_bit_variable(src_vars[0], i)
            dst_bit = self.get_bit_variable(dst_var, i)

            if src_bit and dst_bit:
                self._constraint_idx += 1
                self.problem += (
                    dst_bit == src_bit,
                    f"permute_{dst_var}_bit{i}_{self._constraint_idx}"
                )

    def build_node(self, node_type: str, dst_var: str, src_vars: List[str], props: Dict) -> None:
        """
        通用的节点构建方法

        Args:
            node_type: 节点类型
            dst_var: 目标变量
            src_vars: 源变量列表
            props: 节点属性
        """
        # 根据节点类型分发
        method_map = {
            'xor': self.build_xor,
            'modadd': self.build_modadd,
            'sbox': self.build_sbox,
            'rotate': self.build_rotate,
            'permute': self.build_permute,
        }

        handler = method_map.get(node_type)
        if handler:
            handler(dst_var, src_vars, props)
        else:
            logger.info(f"无 MILP 算子 {node_type}，跳过")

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

        # 确保变量已声明
        for var in input_vars:
            self.declare_variable(var, self.default_width)

        # 至少有一个输入比特为 1
        all_input_bits = []
        for var in input_vars:
            for i in range(self.default_width):
                bit = self.get_bit_variable(var, i)
                if bit:
                    all_input_bits.append(bit)

        if all_input_bits:
            self._constraint_idx += 1
            self.problem += (
                pulp.lpSum(all_input_bits) >= 1,
                f"initial_nonzero_{self._constraint_idx}"
            )
            logger.info(f"初始非零约束已添加: 至少 1 个输入比特为 1")

    # ------------------------------------------------------------------ #
    #  目标函数设置
    # ------------------------------------------------------------------ #

    def set_objective_max_probability(self) -> None:
        """最大化差分概率（最小化负对数概率和）"""
        self._objective_type = 'max_probability'

        # 目标：最小化权重和（即最大化概率）
        self.problem += pulp.lpSum(self.weight_vars), "Minimize_Negative_Log_Prob"

        logger.info(f"目标函数已设置: 最大化差分概率")

    def set_objective_min_active_sbox(self) -> None:
        """最小化活跃 S-box 数量"""
        self._objective_type = 'min_active_sbox'

        # 目标：最小化活跃 S-box 数量
        self.problem += pulp.lpSum(self.sbox_active_vars), "Minimize_Active_Sbox"

        logger.info(f"目标函数已设置: 最小化活跃 S-box 数量")

    # ------------------------------------------------------------------ #
    #  结果获取
    # ------------------------------------------------------------------ #

    def get_result(self) -> ConstraintResult:
        """
        获取构建结果

        Returns:
            ConstraintResult: 包含 PuLP 问题实例
        """
        return ConstraintResult(
            declarations=list(self.variables.keys()),
            constraints=self.constraints_list,
            weights=[v.name for v in self.weight_vars],
            metadata={
                'problem': self.problem,
                'sbox_active_count': len(self.sbox_active_vars),
                'objective_type': self._objective_type,
            }
        )

    def get_output_format(self) -> str:
        """返回输出格式"""
        return "milp"

    # ------------------------------------------------------------------ #
    #  导出功能
    # ------------------------------------------------------------------ #

    def export_lp_file(self, filepath: str) -> None:
        """
        导出为 .lp 文件

        Args:
            filepath: 文件路径
        """
        self.problem.writeLP(filepath)
        logger.info(f"已导出 MILP 模型: {filepath}")

    def export_mps_file(self, filepath: str) -> None:
        """
        导出为 .mps 文件

        Args:
            filepath: 文件路径
        """
        self.problem.writeMPS(filepath)
        logger.info(f"已导出 MILP 模型: {filepath}")

    # ------------------------------------------------------------------ #
    #  辅助方法
    # ------------------------------------------------------------------ #

    def _create_aux_variable(self,
                              prefix: str = "aux",
                              cat: str = 'Integer',
                              low: int = 0,
                              up: int = None) -> pulp.LpVariable:
        """
        创建辅助变量

        Args:
            prefix: 变量名前缀
            cat: 变量类型（'Binary', 'Integer', 'Continuous'）
            low: 下界
            up: 上界

        Returns:
            pulp.LpVariable: 辅助变量
        """
        self._constraint_idx += 1
        name = f"{prefix}_{self._constraint_idx}"

        if name not in self.variables:
            self.variables[name] = pulp.LpVariable(
                name,
                lowBound=low,
                upBound=up,
                cat=cat
            )

        return self.variables[name]

    def _add_sbox_weight(self, active_var: pulp.LpVariable, weight: float) -> None:
        """
        为 S-box 添加概率权重

        Args:
            active_var: 活跃指示变量
            weight: 权重值（负对数概率）
        """
        w_var = pulp.LpVariable(
            f"weight_{active_var.name}",
            lowBound=0,
            cat='Continuous'
        )

        # w >= weight * active
        self._constraint_idx += 1
        self.problem += (
            w_var >= weight * active_var,
            f"sbox_weight_{self._constraint_idx}"
        )

        self.weight_vars.append(w_var)

    # ------------------------------------------------------------------ #
    #  约束注入
    # ------------------------------------------------------------------ #

    def apply_constraints(self, constraints: List[Dict]) -> None:
        """
        应用用户约束到 MILP 模型

        Args:
            constraints: 约束列表
        """
        if not constraints:
            return

        logger.info(f"开始应用 {len(constraints)} 条用户约束到 MILP 模型")

        applied_count = 0

        for constraint in constraints:
            # 检查约束是否启用
            if not constraint.get('enabled', True):
                logger.debug(f"跳过禁用的约束: {constraint.get('id')}")
                continue

            # 解析目标变量
            var_name = self._resolve_constraint_var(constraint)
            if not var_name:
                logger.warning(f"无法解析约束目标: {constraint.get('targetId')}")
                continue

            # 获取约束的比特宽度
            width = constraint.get('width', self.default_width)

            # 确保变量已声明
            self.declare_variable(var_name, width)

            # 应用比特级约束
            bits = constraint.get('bits', [])
            for bit in bits:
                bit_value = bit.get('value')

                # 只对非自由比特添加约束
                if bit_value != 'free' and bit_value in (0, 1):
                    pos = bit.get('position')

                    # 获取比特变量
                    bit_var = self.get_bit_variable(var_name, pos)

                    if bit_var:
                        # 添加 MILP 约束: bit_var == bit_value
                        self._constraint_idx += 1
                        self.problem += (
                            bit_var == bit_value,
                            f"constraint_{var_name}_bit{pos}_{self._constraint_idx}"
                        )
                        applied_count += 1

                        logger.debug(f"MILP 约束: {var_name}_{pos} = {bit_value}")

        logger.info(f"用户约束应用到 MILP 完成，共应用 {applied_count} 个比特约束")

    def _resolve_constraint_var(self, constraint: Dict) -> str:
        """
        解析约束目标变量名

        Args:
            constraint: 约束对象

        Returns:
            变量名（如 "input1_r1", "output2_r3", "v_xor_node123_r2"）
        """
        target_id = constraint.get('targetId', '')
        round_idx = constraint.get('round', 1)

        # 根据目标类型生成变量名
        target_type = constraint.get('targetType')

        if target_type == 'input':
            # 输入变量: input{idx}_r{round}
            node_idx = self._get_node_index(target_id)
            return f"input{node_idx}_r{round_idx}"

        elif target_type == 'output':
            # 输出变量: output{idx}_r{round}
            node_idx = self._get_node_index(target_id)
            return f"output{node_idx}_r{round_idx}"

        else:
            # 中间节点: v_{sanitized_id}_r{round}
            # 将节点 ID 中的特殊字符替换为下划线
            sanitized_id = target_id.replace('-', '_').replace('.', '_')
            return f"v_{sanitized_id}_r{round_idx}"

    def _get_node_index(self, node_id: str) -> int:
        """
        获取节点索引号

        从节点 ID 中提取数字索引，例如：
        - "input-1" -> 1
        - "output-2" -> 2
        - "xor-node-123" -> 123

        Args:
            node_id: 节点 ID

        Returns:
            索引号，如果未找到数字则返回 1
        """
        # 使用正则表达式提取数字
        match = re.search(r'(\d+)', node_id)
        if match:
            return int(match.group(1))

        # 如果未找到数字，返回默认值 1
        return 1