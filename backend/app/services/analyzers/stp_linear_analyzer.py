# backend/app/services/analyzers/stp_linear_analyzer.py
from .base_analyzer import BaseAnalyzer
from ..vm.stp_linear_vm import StpLinearVM
from typing import Dict, Any, List, Optional
from loguru import logger
import re


class StpLinearAnalyzer(BaseAnalyzer):
    """
    STP 线性密码分析器
    参考 StpDiffAnalyzer 的实现，使用基于图结构的节点判断
    """

    def __init__(self, payload: Dict[str, Any], config: Dict = None):
        # 不调用 super().__init__()，因为我们要自己构建图结构
        self.payload = payload
        self.config = config or {}

        # 提取基本参数
        basic_params = payload.get('basicParams', {})
        self.algorithm_name = basic_params.get('algorithmName', 'Unknown')
        self.round_num = int(basic_params.get('roundNum', 1))
        self.block_size = int(basic_params.get('blockSize', 32))
        self.branch_num = int(basic_params.get('branchNum', 4))

        if self.branch_num <= 0:
            raise ValueError(f"branchNum 必须 > 0, 当前为 {self.branch_num}")

        self.default_width = self.block_size // self.branch_num

        # 提取图数据
        round_function = payload.get('roundFunction', {})
        self.nodes: Dict[str, Any] = {}
        self.name_to_id: Dict[str, str] = {}

        nodes_list = round_function.get('nodes', [])
        for n in nodes_list:
            raw_id = n.get('id')
            if raw_id is None:
                continue
            str_id = str(raw_id)
            self.nodes[str_id] = n

            # 建立 name -> id 映射
            name = n.get('name', str_id)
            self.name_to_id[str(name)] = str_id

        logger.info(f"加载 {len(self.nodes)} 个节点")

        # 图结构
        from collections import defaultdict
        self.adj = defaultdict(list)          # id -> list of target ids
        self.reverse_adj = defaultdict(list)  # id -> list of source ids
        self.in_degree = {nid: 0 for nid in self.nodes}

        self._build_graph(round_function)

        # 输入输出索引（参考 StpDiffAnalyzer）
        self._input_idx: Dict[str, int] = {}
        self._output_idx: Dict[str, int] = {}
        self._build_io_index()

        # 节点元数据
        self._node_meta: Dict[str, Dict] = {}
        self._build_node_meta()

        # 约束系统
        self.user_constraints: List[Dict] = []

        # 结果存储
        self.variables: Dict[str, str] = {}
        self.constraints: List[str] = []
        self.weight_vars: List[str] = []

        # 变量管理器
        self.vm = StpLinearVM(self.config)

        logger.info(f"STP 线性分析器初始化完成: {self.algorithm_name}, rounds={self.round_num}")

    def _build_graph(self, round_function: Dict):
        """构建图结构"""
        from collections import defaultdict

        edges = round_function.get('edges', [])
        logger.info(f"收到 {len(edges)} 条边")

        for edge in edges:
            src = str(edge.get('source', ''))
            tgt = str(edge.get('target', ''))

            # 按 id 或 name 查找
            src_id = src if src in self.nodes else self.name_to_id.get(src)
            tgt_id = tgt if tgt in self.nodes else self.name_to_id.get(tgt)

            if not src_id or not tgt_id:
                logger.warning(f"边引用未知节点: '{src}' -> '{tgt}'")
                continue

            self.adj[src_id].append(tgt_id)
            self.reverse_adj[tgt_id].append(src_id)
            self.in_degree[tgt_id] += 1

        logger.info(f"图构建完成: in_degree={dict(self.in_degree)}")

    def _build_io_index(self):
        """分配输入输出索引（参考 StpDiffAnalyzer）"""

        def extract_sort_key(node_id: str) -> tuple:
            """按 name 中的数字排序"""
            name = self.nodes.get(node_id, {}).get('name', node_id)
            m = re.search(r'(\d+)', name)
            if m:
                return (0, int(m.group(1)), node_id)
            return (1, 0, node_id)

        # 收集 plain-var 节点
        inputs = []
        outputs = []

        for nid in self.nodes:
            ntype = self.nodes[nid].get('type', '')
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
        for nid in self.nodes:
            ntype = self.nodes[nid].get('type', '')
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
        """统一变量名生成接口（参考 StpDiffAnalyzer）"""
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

    def set_user_constraints(self, constraints: List[Dict]) -> None:
        """设置用户约束"""
        self.user_constraints = constraints
        logger.info(f"设置用户约束: {len(constraints)} 条")

    def parse(self) -> Dict[str, Any]:
        """解析图并生成约束"""
        logger.info("开始图解析...")

        # 每轮处理
        for round_idx in range(1, self.round_num + 1):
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
            for nid in self.nodes:
                meta = self._node_meta[nid]
                if meta['role'] in ['input', 'output', 'key']:
                    continue

                # 特殊处理：S-box 节点
                if meta['type'] == 'sbox':
                    # 获取源变量
                    src_vars = []
                    for src_id in self.reverse_adj.get(nid, []):
                        src_var = self.get_var(src_id, round_idx)
                        if src_var:
                            src_vars.append(src_var)

                    # 目标变量
                    dst_var = self.get_var(nid, round_idx)
                    if dst_var:
                        props = self.nodes[nid].get('props', {})
                        self._handle_sbox_node_linear(nid, src_vars, dst_var, props)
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
                from services.operators.operator_registry import OperatorRegistry
                node_type = meta['type']
                handler = OperatorRegistry.get_handler(node_type, namespace="stp/linear")

                if handler:
                    props = self.nodes[nid].get('props', {})
                    handler(self, dst_var, src_vars, props)
                    logger.debug(f"调用算子: {node_type} -> {dst_var}")
                else:
                    logger.warning(f"未找到算子: {node_type}")

        # 应用用户约束
        if self.user_constraints:
            self._apply_user_constraints()

        # 构建结果
        result = self._build_result()

        logger.info(f"图解析完成: {len(self.constraints)} 条约束")
        return result

    def ensure_declaration(self, var_name: str, width: int) -> None:
        """确保变量已声明"""
        if var_name not in self.variables:
            decl = f"{var_name} : BITVECTOR({width});"
            self.variables[var_name] = decl
            logger.debug(f"声明变量: {decl}")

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
        import os
        from datetime import datetime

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

        # 4. 计算总权重（用于最优搜索）
        if self.weight_vars:
            # 声明 total_weight 变量
            all_content.append("total_weight : BITVECTOR(32);")

            # 添加权重求和约束
            if len(self.weight_vars) == 1:
                # 只有一个权重变量，直接赋值
                weight_sum_expr = self.weight_vars[0]
            elif len(self.weight_vars) > 1:
                # 多个权重变量，使用 BVPLUS 累加
                # STP 语法：BVPLUS(width, var1, var2, ...)
                weight_sum_expr = f"BVPLUS(32, {', '.join(self.weight_vars)})"
            else:
                # 没有权重变量（不应该发生）
                weight_sum_expr = "0hex00000000"

            all_content.append(f"ASSERT(total_weight = {weight_sum_expr});")

        # 5. 初始非零约束
        if self._input_idx:
            input_vars = [f"input{idx}_r1" for idx in self._input_idx.values()]
            # 使用正确的32位零常量表示: 0hex00000000 或 0bin后面32个0
            non_zero_expr = " OR ".join([f"{v} != 0hex00000000" for v in input_vars])
            all_content.append(f"ASSERT({non_zero_expr});")

        # 6. 查询语句
        all_content.append("QUERY(FALSE);")
        all_content.append("COUNTEREXAMPLE;")

        cvc_code = "\n".join(all_content)

        # 保存文件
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

    def _get_namespace(self) -> str:
        """算子命名空间"""
        return "stp/linear"

    def _parse_round(self, round_idx: int) -> None:
        """已整合到 parse() 方法中"""
        pass

    def _declare_round_variables(self, round_idx: int) -> None:
        """已整合到 parse() 方法中"""
        pass

    def _process_node(self, node: Dict, round_idx: int) -> None:
        """已整合到 parse() 方法中"""
        pass

    def _handle_sbox_node_linear(self, node_id: str, src_vars: List[str], dst_var: str, props: Dict):
        """
        处理 S-box 节点（线性分析）

        为 S-box 节点生成线性传播约束。

        Args:
            node_id: 节点 ID
            src_vars: 输入变量列表
            dst_var: 输出变量
            props: 节点属性
        """
        logger.info(f"处理 S-box 节点（线性）: {node_id}")

        # 标准化 props
        if hasattr(props, 'model_dump'):
            local_props = props.model_dump()
        elif hasattr(props, 'dict'):
            local_props = props.dict()
        elif isinstance(props, dict):
            local_props = props.copy()
        else:
            local_props = {}

        # 提取 S-box 配置
        sbox_config = local_props.get('sboxConfig', {})
        if not sbox_config:
            # 尝试从 props 中直接获取
            sbox_config = local_props.get('sbox_config', {})

        bitwidth = sbox_config.get('bitwidth', 8)
        logger.info(f"  S-box 配置: bitwidth={bitwidth}, config={sbox_config}")

        # 检查输入变量
        if not src_vars:
            logger.warning(f"  S-box 节点 {node_id} 没有输入变量，跳过")
            return

        # 确保输出变量已声明
        self.ensure_declaration(dst_var, self.default_width)

        # 调用 S-box 线性操作符
        from services.operators.operator_registry import OperatorRegistry
        handler = OperatorRegistry.get_handler("sbox", namespace="stp/linear")

        if handler:
            logger.info(f"  -> 调用 S-box 线性算子")

            # 构造操作符需要的参数
            sbox_props = {
                'sbox_bit': bitwidth,
                'sbox_config': sbox_config,
                '_node_id': node_id
            }

            handler(self, dst_var, src_vars, sbox_props)
        else:
            logger.warning(f"  S-box 线性算子未找到，使用默认约束")

            # 默认约束：简单的 XOR 关系
            # 实际应该根据 S-box 的 LAT 生成正确的约束
            constraint = f"ASSERT({dst_var} = {src_vars[0]});"
            self.constraints.append(constraint)
            logger.info(f"  使用默认约束: {constraint}")

        logger.info(f"  S-box 节点 {node_id} 处理完成（线性）")