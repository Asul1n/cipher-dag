# backend/app/services/analyzers/stp_impossible_analyzer.py

from .base_analyzer import BaseAnalyzer
from typing import Dict, Any, List, Optional
from loguru import logger


class StpImpossibleAnalyzer(BaseAnalyzer):
    """
    不可能差分分析器

    核心逻辑：
    1. 固定输入差分 ΔX 和输出差分 ΔY
    2. 生成约束：如果存在路径，则 SAT（STP 返回 Invalid）
    3. 如果 UNSAT（STP 返回 Valid），则证明该差分组合不可能存在

    与安全性分析平台的差异：
    - 原平台：遍历所有单比特差分组合
    - AnaPlatform：用户指定具体的差分组合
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

        # 提取不可能差分特有参数
        self.input_diff = payload.get('inputDiff')
        self.output_diff = payload.get('outputDiff')

        # 处理双模式输入
        input_mode = payload.get('inputMode', 'state')

        if input_mode == 'branch':
            # 分支输入模式：转换为目标状态
            from cipher_dag.utils.input_converter import convert_branches_to_state
            input_branches = payload.get('inputBranches', [])
            output_branches = payload.get('outputBranches', [])

            self.input_diff = convert_branches_to_state(
                input_branches, self.block_size, self.branch_num
            )
            self.output_diff = convert_branches_to_state(
                output_branches, self.block_size, self.branch_num
            )

        logger.info(
            f"不可能差分分析器初始化: "
            f"input_diff={self.input_diff}, "
            f"output_diff={self.output_diff}"
        )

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
        import re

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
                handler = OperatorRegistry.get_handler(node_type, namespace="stp/dif")

                if handler:
                    props = self.nodes[nid].get('props', {})
                    # 创建一个简化的 backend 对象
                    from cipher_dag.core.backend_context import StpBackendContext
                    if not hasattr(self, 'backend'):
                        from cipher_dag.schemas.cipher_config import CipherConfig
                        config = CipherConfig(
                            block_size=self.block_size,
                            rounds=self.round_num,
                            branch_number=self.branch_num,
                            sbox_bit=8,
                            sbox_content=[],
                            matrix=[],
                            nonlinear_type='add'
                        )
                        self.backend = StpBackendContext(config=config)

                    handler(self.backend, dst_var, src_vars, {**props, '_node_id': nid})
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

    def _apply_impossible_constraints(self) -> None:
        """
        应用不可能差分的特殊约束

        固定输入差分：ASSERT(input_r1 = input_diff)
        固定输出差分：ASSERT(output_rN = output_diff)
        """
        if not self.input_diff or not self.output_diff:
            logger.warning("缺少输入或输出差分，跳过不可能差分约束")
            return

        # 固定输入差分（第一轮输入）
        # 假设输入节点命名为 input1_r1, input2_r1 等
        for nid, idx in self._input_idx.items():
            var_name = self.get_var(nid, 1)
            if var_name and idx == 1:
                # 提取对应的差分值（假设 input_diff 是完整状态）
                # 对于分支输入，需要根据索引提取对应部分
                bits_per_branch = self.default_width
                hex_chars_per_branch = bits_per_branch // 4

                start_pos = (idx - 1) * hex_chars_per_branch
                end_pos = idx * hex_chars_per_branch

                if len(self.input_diff) >= end_pos:
                    branch_diff = self.input_diff[start_pos:end_pos]
                else:
                    branch_diff = self.input_diff

                # 固定输入差分
                constraint = f"ASSERT({var_name} = 0hex{branch_diff});"
                self.constraints.append(constraint)
                logger.info(f"添加输入差分约束: {constraint}")

        # 固定输出差分（最后一轮输出）
        for nid, idx in self._output_idx.items():
            var_name = self.get_var(nid, self.round_num)
            if var_name and idx == 1:
                # 提取对应的差分值
                bits_per_branch = self.default_width
                hex_chars_per_branch = bits_per_branch // 4

                start_pos = (idx - 1) * hex_chars_per_branch
                end_pos = idx * hex_chars_per_branch

                if len(self.output_diff) >= end_pos:
                    branch_diff = self.output_diff[start_pos:end_pos]
                else:
                    branch_diff = self.output_diff

                # 固定输出差分
                constraint = f"ASSERT({var_name} = 0hex{branch_diff});"
                self.constraints.append(constraint)
                logger.info(f"添加输出差分约束: {constraint}")

    def _build_result(self) -> Dict[str, Any]:
        """
        构建最终 CVC 代码

        不可能差分分析需要特殊的查询语句：
        - 不需要最小化权重
        - 只需要验证路径是否存在
        """
        import os
        from datetime import datetime

        all_content = []

        # 1. 变量声明
        for var_name, decl in self.variables.items():
            all_content.append(decl)

        # 2. 约束语句
        all_content.extend(self.constraints)

        # 3. 应用不可能差分约束
        self._apply_impossible_constraints()

        # 4. 初始非零约束
        if self._input_idx:
            input_vars = [f"input{idx}_r1" for idx in self._input_idx.values()]
            # 使用正确的32位零常量表示
            zero_str = f"0hex{'0' * (self.default_width // 4)}"
            non_zero_expr = " OR ".join([f"{v} != {zero_str}" for v in input_vars])
            all_content.append(f"ASSERT({non_zero_expr});")

        # 5. 查询语句（验证是否存在路径）
        all_content.append("QUERY(FALSE);")
        all_content.append("COUNTEREXAMPLE;")

        cvc_code = "\n".join(all_content)

        # 保存文件
        from cipher_dag.config.config import GENERATED_CVC_DIR
        output_dir = str(GENERATED_CVC_DIR)
        os.makedirs(output_dir, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{self.algorithm_name}_impossible_r{self.round_num}_{timestamp}.cvc"
        file_path = os.path.join(output_dir, filename)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(cvc_code)

        logger.info(f"不可能差分 CVC 文件已生成: {file_path}")

        return {
            "cvc": cvc_code,
            "file_path": file_path,
            "input_diff": self.input_diff,
            "output_diff": self.output_diff
        }

    def _get_namespace(self) -> str:
        """算子命名空间"""
        return "stp/dif"

    def _parse_round(self, round_idx: int) -> None:
        """
        解析单轮约束（复用差分分析器逻辑）

        注意：不可能差分使用与差分分析相同的约束生成逻辑，
        只是额外固定了输入输出差分
        """
        # 已整合到 parse() 方法中
        pass

    def _apply_user_constraints(self) -> None:
        """应用用户约束"""
        # 已在上面的方法中实现
        pass