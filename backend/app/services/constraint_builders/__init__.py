# constraint_builders 模块
# 约束构建器，用于不同后端（STP, MILP）的约束生成

from .base import ConstraintBuilder, ConstraintResult

__all__ = ['ConstraintBuilder', 'ConstraintResult']