"""
约束构建器抽象接口

定义了不同求解后端（STP, MILP）需要实现的统一接口。
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field


@dataclass
class ConstraintResult:
    """
    约束构建结果

    存储构建过程中产生的所有信息，供求解器使用。
    """
    # 变量声明列表
    declarations: List[str] = field(default_factory=list)

    # 约束列表（格式取决于具体构建器）
    constraints: List[str] = field(default_factory=list)

    # 权重变量列表（用于 MILP 优化）
    weights: List[str] = field(default_factory=list)

    # 元数据（包含构建器特定的信息）
    metadata: Dict[str, Any] = field(default_factory=dict)


class ConstraintBuilder(ABC):
    """
    约束构建器抽象接口

    定义了图节点到约束的翻译接口。
    子类需要实现具体的约束生成逻辑（STP CVC 语法或 MILP 线性约束）。
    """

    @abstractmethod
    def declare_variable(self, var_name: str, width: int) -> None:
        """
        声明一个变量

        Args:
            var_name: 变量名
            width: 比特宽度
        """
        pass

    @abstractmethod
    def add_constraint(self, constraint: str) -> None:
        """
        添加一条约束

        Args:
            constraint: 约束表达式（格式取决于具体构建器）
        """
        pass

    @abstractmethod
    def add_weight(self, weight_var: str) -> None:
        """
        添加权重变量

        用于 MILP 优化目标。

        Args:
            weight_var: 权重变量名
        """
        pass

    @abstractmethod
    def link_rounds(self, r: int, output_vars: List[str], input_vars: List[str]) -> None:
        """
        连接相邻轮的变量

        Args:
            r: 当前轮次
            output_vars: 第 r 轮的输出变量列表
            input_vars: 第 r+1 轮的输入变量列表
        """
        pass

    @abstractmethod
    def build_xor(self, dst_var: str, src_vars: List[str], props: Dict) -> None:
        """
        构建 XOR 约束

        Args:
            dst_var: 目标变量
            src_vars: 源变量列表
            props: 节点属性
        """
        pass

    @abstractmethod
    def build_modadd(self, dst_var: str, src_vars: List[str], props: Dict) -> None:
        """
        构建模加约束

        Args:
            dst_var: 目标变量
            src_vars: 源变量列表
            props: 节点属性
        """
        pass

    @abstractmethod
    def build_sbox(self, dst_var: str, src_vars: List[str], props: Dict) -> None:
        """
        构建 S-box 约束

        Args:
            dst_var: 目标变量
            src_vars: 源变量列表
            props: 节点属性（可能包含概率信息）
        """
        pass

    @abstractmethod
    def build_rotate(self, dst_var: str, src_vars: List[str], props: Dict) -> None:
        """
        构建循环移位约束

        Args:
            dst_var: 目标变量
            src_vars: 源变量列表
            props: 节点属性（包含 offset, direction）
        """
        pass

    @abstractmethod
    def build_permute(self, dst_var: str, src_vars: List[str], props: Dict) -> None:
        """
        构建比特置换约束

        Args:
            dst_var: 目标变量
            src_vars: 源变量列表
            props: 节点属性
        """
        pass

    @abstractmethod
    def get_result(self) -> ConstraintResult:
        """
        获取构建结果

        Returns:
            ConstraintResult: 包含所有声明、约束和元数据
        """
        pass

    @abstractmethod
    def get_output_format(self) -> str:
        """
        返回输出格式

        Returns:
            str: 'cvc' 或 'milp'
        """
        pass

    @abstractmethod
    def add_initial_nonzero_constraint(self, input_vars: List[str]) -> None:
        """
        添加初始非零约束

        确保输入差分不全为零。

        Args:
            input_vars: 输入变量列表
        """
        pass