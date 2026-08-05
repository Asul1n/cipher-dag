# backend/app/services/analyzers/stp_linear_analyzer.py
from .base_analyzer import BaseAnalyzer
from ..vm.stp_linear_vm import StpLinearVM
from typing import Dict, Any, List
from loguru import logger


class StpLinearAnalyzer(BaseAnalyzer):
    """
    STP 线性密码分析器
    使用线性掩码传播进行线性特征搜索
    """

    def __init__(self, payload: Dict[str, Any], config: Dict = None):
        super().__init__(payload, config)

        # 使用线性变量管理器
        self.vm = StpLinearVM(self.config)

        logger.info("STP 线性分析器初始化完成")

    def _get_namespace(self) -> str:
        """算子命名空间：stp/linear"""
        return "stp/linear"

    def _parse_round(self, round_idx: int) -> None:
        """
        解析单轮的线性约束

        TODO: Implement in next tasks
        """
        pass

    def _build_result(self) -> Dict[str, Any]:
        """
        构建最终的 CVC 代码

        TODO: Implement in next tasks
        """
        return {}

    def _apply_user_constraints(self) -> None:
        """
        应用用户约束

        TODO: Implement in next tasks
        """
        pass