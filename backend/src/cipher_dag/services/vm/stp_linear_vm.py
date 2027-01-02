# backend/app/services/vm/stp_linear_vm.py
from typing import Dict, List, Optional
from loguru import logger


class StpLinearVM:
    """
    线性分析变量管理器

    负责：
    - 管理线性掩码变量的声明
    - 追踪变量的轮次和分支信息
    - 处理变量间的依赖关系
    - 支持约束系统（固定特定掩码值）
    """

    def __init__(self, config: Dict = None):
        self.config = config or {}

        # 变量注册表：var_name -> metadata
        self.variables: Dict[str, Dict] = {}

        # 按轮次索引：round -> [var_names]
        self.round_vars: Dict[int, List[str]] = {}

        # 按类型索引：'input' | 'output' | 'intermediate' -> [var_names]
        self.type_vars: Dict[str, List[str]] = {
            'input': [],
            'output': [],
            'intermediate': []
        }

        # 约束值：var_name -> fixed_value
        self.fixed_values: Dict[str, str] = {}

        logger.info("线性变量管理器初始化完成")

    def register_variable(
        self,
        var_name: str,
        round_idx: int,
        var_type: str,
        branch_idx: Optional[int] = None
    ) -> None:
        """
        注册一个线性掩码变量

        Args:
            var_name: 变量名（如 "input_mask_1_r1"）
            round_idx: 轮次
            var_type: 变量类型
            branch_idx: 分支索引（可选，用于输入输出变量）
        """
        metadata = {
            'round': round_idx,
            'type': var_type,
            'branch': branch_idx,
            'is_fixed': False
        }

        self.variables[var_name] = metadata

        # 按轮次索引
        if round_idx not in self.round_vars:
            self.round_vars[round_idx] = []
        self.round_vars[round_idx].append(var_name)

        # 按类型索引
        if var_type in self.type_vars:
            self.type_vars[var_type].append(var_name)

        logger.debug(f"注册线性变量: {var_name} (round={round_idx}, type={var_type})")

    def fix_variable(self, var_name: str, value: str) -> None:
        """
        固定变量的值（用于约束系统）

        Args:
            var_name: 变量名
            value: 固定值（如 "0x80000000"）
        """
        if var_name not in self.variables:
            logger.warning(f"变量未注册: {var_name}")
            return

        self.fixed_values[var_name] = value
        self.variables[var_name]['is_fixed'] = True

        logger.info(f"固定变量值: {var_name} = {value}")

    def get_round_variables(self, round_idx: int) -> List[str]:
        """获取指定轮次的所有变量"""
        return self.round_vars.get(round_idx, [])

    def get_input_variables(self, round_idx: int) -> List[str]:
        """获取指定轮次的输入掩码变量"""
        return [
            var for var in self.round_vars.get(round_idx, [])
            if self.variables[var]['type'] == 'input'
        ]

    def get_output_variables(self, round_idx: int) -> List[str]:
        """获取指定轮次的输出掩码变量"""
        return [
            var for var in self.round_vars.get(round_idx, [])
            if self.variables[var]['type'] == 'output'
        ]

    def is_fixed(self, var_name: str) -> bool:
        """检查变量是否被固定"""
        return self.variables.get(var_name, {}).get('is_fixed', False)

    def get_fixed_value(self, var_name: str) -> Optional[str]:
        """获取变量的固定值"""
        return self.fixed_values.get(var_name)

    def clear(self) -> None:
        """清空所有变量"""
        self.variables.clear()
        self.round_vars.clear()
        self.type_vars = {'input': [], 'output': [], 'intermediate': []}
        self.fixed_values.clear()
        logger.info("变量管理器已清空")