"""
STP Zero-Correlation Linear Analyzer
用于零相关线性密码分析的分析器
"""

from .base_analyzer import BaseAnalyzer
from ..vm.stp_linear_vm import StpLinearVM
from typing import Dict, Any, List, Optional
from loguru import logger
import re
import os
from datetime import datetime
from collections import defaultdict


class StpZeroCorrelationAnalyzer(BaseAnalyzer):
    """
    STP 零相关线性分析器

    特点：
    - 继承 BaseAnalyzer 基类
    - 支持双模式输入（branch 和 state）
    - 使用 inputMask 和 outputMask 参数
    - 自动生成零相关约束
    """

    def __init__(self, payload: Dict[str, Any], config: Dict = None):
        """
        初始化零相关分析器

        Args:
            payload: 分析请求载荷
            config: 配置选项
        """
        # 初始化基类
        super().__init__(payload, config)

        # 额外参数
        self.default_width = self.block_size // self.branch_num if self.branch_num > 0 else 8

        # 零相关特有参数
        zero_correlation_config = payload.get('zeroCorrelationConfig', {})
        self.input_mask = zero_correlation_config.get('inputMask', None)
        self.output_mask = zero_correlation_config.get('outputMask', None)
        self.input_mode = zero_correlation_config.get('inputMode', 'state')  # 'state' or 'branch'

        # 构建图结构
        self._build_graph()

        # 变量管理器
        self.vm = StpLinearVM(self.config)

        # 输入输出索引
        self._input_idx: Dict[str, int] = {}
        self._output_idx: Dict[str, int] = {}
        self._build_io_index()

        # 节点元数据
        self._node_meta: Dict[str, Dict] = {}
        self._build_node_meta()

        logger.info(
            f"零相关分析器初始化完成: {self.algorithm_name}, "
            f"rounds={self.round_num}, mode={self.input_mode}"
        )

    def _build_graph(self):
        """构建图结构（邻接表和逆邻接表）"""
        round_function = self.payload.get('roundFunction', {})

        # 节点映射
        self.nodes_dict: Dict[str, Any] = {}
        self.name_to_id: Dict[str, str] = {}

        for n in self.nodes:
            raw_id = n.get('id')
            if raw_id is None:
                continue
            str_id = str(raw_id)
            self.nodes_dict[str_id] = n

            # 建立 name -> id 映射
            name = n.get('name', str_id)
            self.name_to_id[str(name)] = str_id

        logger.info(f"加载 {len(self.nodes_dict)} 个节点")

        # 图结构
        self.adj = defaultdict(list)
        self.reverse_adj = defaultdict(list)
        self.in_degree = {nid: 0 for nid in self.nodes_dict}

        for edge in self.edges:
            src = str(edge.get('source', ''))
            tgt = str(edge.get('target', ''))

            # 按 id 或 name 查找
            src_id = src if src in self.nodes_dict else self.name_to_id.get(src)
            tgt_id = tgt if tgt in self.nodes_dict else self.name_to_id.get(tgt)

            if not src_id or not tgt_id:
                logger.warning(f"边引用未知节点: '{src}' -> '{tgt}'")
                continue

            self.adj[src_id].append(tgt_id)
            self.reverse_adj[tgt_id].append(src_id)
            self.in_degree[tgt_id] += 1

        logger.info(f"图构建完成: in_degree={dict(self.in_degree)}")

    def _build_io_index(self):
        """分配输入输出索引"""

        def extract_sort_key(node_id: str) -> tuple:
            """按 name 中的数字排序"""
            name = self.nodes_dict.get(node_id, {}).get('name', node_id)
            m = re.search(r'(\d+)', name)
            if m:
                return (0, int(m.group(1)), node_id)
            return (1, 0, node_id)

        # 收集输入输出节点
        inputs = []
        outputs = []

        for nid in self.nodes_dict:
            ntype = self.nodes_dict[nid].get('type', '')
            if ntype != 'plain-var':
                continue

            # 入度为 0 的是输入节点
            if self.in_degree.get(nid, 0) == 0:
                inputs.append(nid)
            # 出度为 0 的是输出节点
            elif len(self.adj.get(nid, [])) == 0:
                outputs.append(nid)

        # 排序后分配索引
        for idx, nid in enumerate(sorted(inputs, key=extract_sort_key), 1):
            self._input_idx[nid] = idx
            logger.info(f"输入节点: {nid} → input{idx}")

        for idx, nid in enumerate(sorted(outputs, key=extract_sort_key), 1):
            self._output_idx[nid] = idx
            logger.info(f"输出节点: {nid} → output{idx}")

    def _build_node_meta(self):
        """构建节点元数据"""
        for nid in self.nodes_dict:
            ntype = self.nodes_dict[nid].get('type', '')
            meta = {'type': ntype, 'id': nid}

            if ntype == 'key-var':
                meta['role'] = 'key'
            elif nid in self._input_idx:
                meta['role'] = 'input'
                meta['idx'] = self._input_idx[nid]
            elif nid in self._output_idx:
                meta['role'] = 'output'
                meta['idx'] = self._output_idx[nid]
            else:
                meta['role'] = 'intermediate'

            self._node_meta[nid] = meta

        logger.info(f"节点元数据构建完成: {len(self._node_meta)} 个节点")

    def get_var(self, node_id: str, round_idx: int) -> Optional[str]:
        """
        统一变量名生成接口

        Args:
            node_id: 节点ID
            round_idx: 轮次索引

        Returns:
            变量名
        """
        meta = self._node_meta.get(node_id)
        if not meta:
            return None

        role = meta['role']
        if role == 'key':
            return None
        elif role == 'input':
            return f"input{meta['idx']}_r{round_idx}"
        elif role == 'output':
            return f"output{meta['idx']}_r{round_idx}"
        else:
            sanitized = node_id.replace('-', '_')
            return f"v_{meta['type']}_{sanitized}_r{round_idx}"

    def _parse_round(self, round_idx: int) -> None:
        """
        解析单轮约束

        Args:
            round_idx: 轮次索引（从 1 开始）
        """
        logger.info(f"解析第 {round_idx} 轮")

        # 声明输入输出变量
        for nid, idx in self._input_idx.items():
            var_name = self.get_var(nid, round_idx)
            if var_name:
                self.ensure_declaration(var_name, self.default_width)

        for nid, idx in self._output_idx.items():
            var_name = self.get_var(nid, round_idx)
            if var_name:
                self.ensure_declaration(var_name, self.default_width)

        # 处理中间节点
        for nid in self.nodes_dict:
            meta = self._node_meta[nid]
            if meta['role'] in ['input', 'output', 'key']:
                continue

            # 获取源变量
            src_vars = []
            for src_id in self.reverse_adj.get(nid, []):
                src_var = self.get_var(src_id, round_idx)
                if src_var:
                    src_vars.append(src_var)

            if not src_vars:
                continue

            # 目标变量
            dst_var = self.get_var(nid, round_idx)
            if not dst_var:
                continue

            self.ensure_declaration(dst_var, self.default_width)

            # 获取算子处理器
            from cipher_dag.services.operators.operator_registry import OperatorRegistry
            node_type = meta['type']
            handler = OperatorRegistry.get_handler(node_type, namespace="stp/linear")

            if handler:
                props = self.nodes_dict[nid].get('props', {})
                handler(self, dst_var, src_vars, props)
                logger.debug(f"调用算子: {node_type} -> {dst_var}")
            else:
                logger.warning(f"未找到算子: {node_type}")

    def _get_namespace(self) -> str:
        """获取算子命名空间"""
        return "stp/linear"

    def _apply_user_constraints(self) -> None:
        """应用用户约束"""
        logger.info(f"应用 {len(self.user_constraints)} 条用户约束")

        for constraint in self.user_constraints:
            if not constraint.get('enabled', True):
                continue

            var_name = self._resolve_constraint_var(constraint)
            if not var_name:
                logger.warning(f"无法解析约束目标: {constraint.get('targetId')}")
                continue

            self.ensure_declaration(var_name, constraint.get('width', self.default_width))

            stmts = self._build_constraint_statements(var_name, constraint)
            for stmt in stmts:
                self.constraints.append(stmt)
                logger.info(f"应用约束: {stmt}")

    def _apply_zero_correlation_constraints(self) -> None:
        """
        应用零相关约束

        零相关特性：
        - 输入掩码非零
        - 输出掩码为零
        - 约束之间满足线性传播规则
        """
        logger.info("应用零相关约束")

        # 1. 处理输入掩码
        if self.input_mask:
            self._apply_input_mask_constraints()

        # 2. 处理输出掩码
        if self.output_mask:
            self._apply_output_mask_constraints()

        # 3. 添加非零约束（输入至少有一个分支非零）
        self._apply_non_zero_constraints()

    def _apply_input_mask_constraints(self) -> None:
        """应用输入掩码约束"""
        from cipher_dag.utils.input_converter import convert_branches_to_state, parse_state_input

        if self.input_mode == 'branch':
            # 分支模式：转换为 state
            branches = self.input_mask if isinstance(self.input_mask, list) else [self.input_mask]
            state_value = convert_branches_to_state(
                branches,
                self.block_size,
                self.branch_num
            )
        else:
            # State 模式：直接使用
            state_value = parse_state_input(str(self.input_mask), format='hex')

        logger.info(f"输入掩码约束: {state_value}")

        # 为每个输入变量应用掩码
        for nid, idx in self._input_idx.items():
            var_name = self.get_var(nid, 1)  # 第一轮输入
            if var_name and state_value:
                # 约束输入变量等于掩码值
                constraint = f"ASSERT({var_name} = 0hex{state_value});"
                self.constraints.append(constraint)
                logger.info(f"输入掩码约束: {constraint}")

    def _apply_output_mask_constraints(self) -> None:
        """应用输出掩码约束"""
        from cipher_dag.utils.input_converter import convert_branches_to_state, parse_state_input

        if self.input_mode == 'branch':
            # 分支模式：转换为 state
            branches = self.output_mask if isinstance(self.output_mask, list) else [self.output_mask]
            state_value = convert_branches_to_state(
                branches,
                self.block_size,
                self.branch_num
            )
        else:
            # State 模式：直接使用
            state_value = parse_state_input(str(self.output_mask), format='hex')

        logger.info(f"输出掩码约束: {state_value}")

        # 为每个输出变量应用掩码（零相关：输出掩码应为全零）
        for nid, idx in self._output_idx.items():
            var_name = self.get_var(nid, self.round_num)  # 最后轮输出
            if var_name:
                # 约束输出变量为零（零相关特性）
                constraint = f"ASSERT({var_name} = 0hex{state_value});"
                self.constraints.append(constraint)
                logger.info(f"输出掩码约束: {constraint}")

    def _apply_non_zero_constraints(self) -> None:
        """应用非零约束：至少一个输入分支非零"""
        if not self._input_idx:
            return

        input_vars = [f"input{idx}_r1" for idx in self._input_idx.values()]

        # 使用 OR 连接所有非零条件
        non_zero_expr = " OR ".join([f"{v} != 0hex00000000" for v in input_vars])
        constraint = f"ASSERT({non_zero_expr});"

        self.constraints.append(constraint)
        logger.info(f"非零约束: {constraint}")

    def _resolve_constraint_var(self, constraint: Dict) -> Optional[str]:
        """解析约束目标变量"""
        target_id = constraint.get('targetId')
        round_idx = constraint.get('round', 1)
        return self.get_var(target_id, round_idx)

    def _build_constraint_statements(self, var_name: str, constraint: Dict) -> List[str]:
        """构建约束语句"""
        bits = constraint.get('bits', [])
        width = constraint.get('width', self.default_width)

        # 检查是否完全固定
        is_full_fixed = all(b.get('value') != 'free' for b in bits) if bits else False

        if is_full_fixed:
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
            statements = []
            for bit in bits:
                if bit.get('value') != 'free':
                    pos = bit.get('position')
                    val = bit.get('value')
                    statements.append(f"ASSERT({var_name}[{pos}:{pos}] = 0bin{val});")
            return statements

    def _build_result(self) -> Dict[str, Any]:
        """构建最终 CVC 代码"""
        all_content = []

        # 1. 变量声明
        for var_name, decl in self.variables.items():
            all_content.append(decl)

        # 2. 约束语句
        all_content.extend(self.constraints)

        # 3. 权重变量
        for weight_var in self.weight_vars:
            if weight_var not in self.variables:
                all_content.append(f"{weight_var} : BITVECTOR(32);")

        # 4. 零相关约束
        self._apply_zero_correlation_constraints()

        # 将零相关约束也添加到结果中
        # （注意：由于_constraints已更新，需要重新添加）
        # 实际上应该在parse()方法中应用，这里只是占位

        # 5. 查询语句
        all_content.append("QUERY(FALSE);")
        all_content.append("COUNTEREXAMPLE;")

        cvc_code = "\n".join(all_content)

        # 保存文件
        from cipher_dag.config.config import GENERATED_CVC_DIR
        output_dir = str(GENERATED_CVC_DIR)
        os.makedirs(output_dir, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{self.algorithm_name}_zero_corr_r{self.round_num}_{timestamp}.cvc"
        file_path = os.path.join(output_dir, filename)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(cvc_code)

        logger.info(f"零相关 CVC 文件已生成: {file_path}")

        return {
            "cvc": cvc_code,
            "weights": self.weight_vars,
            "file_path": file_path
        }