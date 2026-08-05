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

    def _declare_round_variables(self, round_idx: int) -> None:
        """
        声明该轮的输入输出变量

        Args:
            round_idx: 轮次（从1开始）
        """
        word_size = self.block_size // self.branch_num

        for branch_idx in range(1, self.branch_num + 1):
            # 输入变量：input_mask_i_rj
            input_var = f"input_mask_{branch_idx}_r{round_idx}"
            self.ensure_declaration(input_var, word_size)
            self.vm.register_variable(input_var, round_idx, 'input', branch_idx)

            # 输出变量：output_mask_i_rj
            output_var = f"output_mask_{branch_idx}_r{round_idx}"
            self.ensure_declaration(output_var, word_size)
            self.vm.register_variable(output_var, round_idx, 'output', branch_idx)

        logger.debug(f"第 {round_idx} 轮变量声明完成: {self.branch_num * 2} 个变量")

    def _get_namespace(self) -> str:
        """算子命名空间：stp/linear"""
        return "stp/linear"

    def _parse_round(self, round_idx: int) -> None:
        """
        解析单轮的线性约束

        核心逻辑：
        1. 声明该轮的输入输出变量
        2. 遍历节点，根据节点类型调用对应的线性算子
        """
        logger.info(f"解析第 {round_idx} 轮线性约束")

        # 1. 声明输入输出变量
        self._declare_round_variables(round_idx)

        # 2. 处理节点操作
        for node in self.nodes:
            self._process_node(node, round_idx)

    def _process_node(self, node: Dict, round_idx: int) -> None:
        """
        处理单个节点的线性约束
        根据节点类型调用注册的算子处理函数
        """
        node_type = node.get('type', '')
        node_id = node.get('id', '')

        # 跳过输入输出节点（已在 _declare_round_variables 中处理）
        if node_type in ['input', 'output']:
            return

        # 获取源变量
        src_vars = self._get_source_vars(node, round_idx)
        if not src_vars:
            return

        # 目标变量
        dst_var = self.get_var(node_id, round_idx)

        # 声明目标变量
        word_size = self.block_size // self.branch_num
        self.ensure_declaration(dst_var, word_size)

        # 获取算子处理器
        from app.services.operators.operator_registry import OperatorRegistry
        handler = OperatorRegistry.get_handler(node_type, namespace=self._get_namespace())

        if handler:
            props = node.get('props', {})
            handler(self, dst_var, src_vars, props)
            logger.debug(f"调用线性算子: {node_type} -> {dst_var}")
        else:
            logger.warning(f"未找到线性算子: {node_type}, node_id={node_id}")

    def _get_source_vars(self, node: Dict, round_idx: int) -> List[str]:
        """获取节点的源变量列表"""
        src_vars = []
        node_id = node.get('id', '')

        # 找到所有指向该节点的边
        edges_in = [e for e in self.edges if e.get('target') == node_id]

        for edge in edges_in:
            src_node_id = edge.get('source')
            src_var = self.get_var(src_node_id, round_idx)
            if src_var:
                src_vars.append(src_var)

        return src_vars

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