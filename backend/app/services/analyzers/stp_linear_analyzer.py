# backend/app/services/analyzers/stp_linear_analyzer.py
from .base_analyzer import BaseAnalyzer
from ..vm.stp_linear_vm import StpLinearVM
from typing import Dict, Any, List, Optional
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

        使用节点 label 作为变量名，确保与 get_var 一致

        Args:
            round_idx: 轮次（从1开始）
        """
        word_size = self.block_size // self.branch_num

        # 遍历输入节点 (category='input' 或 type 包含 'input')
        input_nodes = [
            n for n in self.nodes
            if n.get('category') == 'input' or 'input' in n.get('type', '')
        ]
        for node in input_nodes:
            var_name = self.get_var(node.get('id'), round_idx)
            if var_name:
                self.ensure_declaration(var_name, word_size)
                self.vm.register_variable(var_name, round_idx, 'input', None)

        # 遍历输出节点
        output_nodes = [
            n for n in self.nodes
            if n.get('category') == 'output' or 'output' in n.get('type', '')
        ]
        for node in output_nodes:
            var_name = self.get_var(node.get('id'), round_idx)
            if var_name:
                self.ensure_declaration(var_name, word_size)
                self.vm.register_variable(var_name, round_idx, 'output', None)

        logger.debug(f"第 {round_idx} 轮变量声明完成: {len(input_nodes)} 输入, {len(output_nodes)} 输出")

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
        node_category = node.get('category', '')
        node_id = node.get('id', '')

        # 跳过输入输出节点（已在 _declare_round_variables 中处理）
        if node_category in ['input', 'output'] or 'input' in node_type or 'output' in node_type:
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
        """
        import os
        from datetime import datetime

        all_content = []

        # 1. 变量声明
        for var_name, decl in self.variables.items():
            all_content.append(f"{decl}")

        # 2. 约束语句
        all_content.extend(self.constraints)

        # 3. 权重变量声明和约束（如果有）
        for weight_var in self.weight_vars:
            if weight_var not in self.variables:
                all_content.append(f"{weight_var} : BITVECTOR(32);")

        # 4. 添加初始非零约束（至少一个输入掩码非零）
        first_round_inputs = self.vm.get_input_variables(1)
        if first_round_inputs:
            non_zero_expr = " OR ".join([f"{var} != 0hex0" for var in first_round_inputs])
            all_content.append(f"ASSERT({non_zero_expr});")
            logger.info(f"添加初始非零约束: {len(first_round_inputs)} 个输入掩码")

        # 5. 查询语句
        all_content.append("QUERY(FALSE);")
        all_content.append("COUNTEREXAMPLE;")

        cvc_code = "\n".join(all_content)

        # 保存 CVC 文件
        output_dir = os.path.join(os.path.dirname(__file__), "..", "..", "..", "generated_cvc")
        os.makedirs(output_dir, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{self.algorithm_name}_linear_r{self.round_num}_{timestamp}.cvc"
        file_path = os.path.join(output_dir, filename)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(cvc_code)

        logger.info(f"CVC 文件已生成: {file_path}")

        return {
            "cvc": cvc_code,
            "weights": self.weight_vars,
            "file_path": file_path
        }

    def _apply_user_constraints(self) -> None:
        """
        应用用户约束

        支持：
        - 固定掩码值（free/fixed）
        - 比特级约束
        """
        if not self.user_constraints:
            return

        logger.info(f"应用 {len(self.user_constraints)} 条用户约束")

        for constraint in self.user_constraints:
            if not constraint.get('enabled', True):
                continue

            # 解析目标变量
            var_name = self._resolve_constraint_var(constraint)
            if not var_name:
                logger.warning(f"无法解析约束目标: {constraint.get('targetId')}")
                continue

            # 确保变量已声明
            width = constraint.get('width', self.block_size // self.branch_num)
            self.ensure_declaration(var_name, width)

            # 生成约束语句
            constraint_stmts = self._build_constraint_statements(var_name, constraint)
            for stmt in constraint_stmts:
                self.constraints.append(stmt)
                logger.info(f"应用线性约束: {stmt}")

        logger.info("用户约束应用完成")

    def _resolve_constraint_var(self, constraint: Dict) -> Optional[str]:
        """
        根据约束目标解析变量名
        """
        target_id = constraint.get('targetId')
        round_idx = constraint.get('round', 1)

        return self.get_var(target_id, round_idx)

    def _build_constraint_statements(self, var_name: str, constraint: Dict) -> List[str]:
        """
        构建 STP ASSERT 语句
        """
        bits = constraint.get('bits', [])
        width = constraint.get('width', self.block_size // self.branch_num)

        # 检查是否为完全固定值（无通配符）
        is_full_fixed = all(b.get('value') != 'free' for b in bits) if bits else False

        if is_full_fixed:
            # 完全固定：ASSERT(var = value)
            value_bits = []
            for i in range(width - 1, -1, -1):
                bit = next((b for b in bits if b.get('position') == i), None)
                if bit and bit.get('value') != 'free':
                    value_bits.append(str(bit['value']))
                else:
                    value_bits.append('0')

            value_bin = ''.join(value_bits)
            return [f"ASSERT({var_name} = 0bin{value_bin});"]
        else:
            # 部分固定：逐比特约束
            statements = []
            for bit in bits:
                if bit.get('value') != 'free':
                    pos = bit.get('position')
                    val = bit.get('value')
                    statements.append(f"ASSERT({var_name}[{pos}:{pos}] = 0bin{val});")
            return statements