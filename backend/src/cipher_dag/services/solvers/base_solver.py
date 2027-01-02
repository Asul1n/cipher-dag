# -*- coding: utf-8 -*-
"""
求解器抽象接口

定义了不同求解器后端需要实现的统一接口。
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Optional
from cipher_dag.schemas.analysis_schema import SolveStatus
from cipher_dag.services.constraint_builders.base import ConstraintResult


class BaseSolver(ABC):
    """
    求解器抽象接口

    定义了求解器的统一接口，支持 STP 和 MILP 等不同后端。
    """

    @abstractmethod
    def solve(self, constraints: ConstraintResult, config: Dict) -> List[Dict[str, str]]:
        """
        执行求解

        Args:
            constraints: 约束构建结果
            config: 求解配置

        Returns:
            List[Dict[str, str]]: 变量赋值列表（可能多个解）
        """
        pass

    @abstractmethod
    def get_status(self) -> SolveStatus:
        """
        获取最近一次求解状态

        Returns:
            SolveStatus: 求解状态
        """
        pass

    @abstractmethod
    def get_objective_value(self) -> Optional[float]:
        """
        获取目标函数值（仅 MILP 有意义）

        Returns:
            Optional[float]: 目标函数值
        """
        pass