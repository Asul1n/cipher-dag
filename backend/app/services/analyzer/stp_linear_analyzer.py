# backend/app/services/analyzers/stp_linear_analyzer.py
from ..analyzers.GraphParser import BaseGraphParser
from schemas.cipher_config import CipherConfig
from services.operators import OperatorRegistry
from services.vm.stp_linear_vm import StpLinearVM
from typing import List, Dict, Any, Set, Optional
from loguru import logger
from core.backend_context import StpBackendContext
from datetime import datetime
import os
import re


class StpLinearAnalyzer(BaseGraphParser):
    """
    STP 线性密码分析器
    结构与 StpDiffAnalyzer 完全对齐，继承 BaseGraphParser 使用模板方法模式。
    """

    def __init__(self, payload):
        super().__init__(payload)

        self.node_var_map = {}
        self.declarations = []
        self.constraints = []
        self.weights = []

        self._input_idx: Dict[str, int] = {}
        self._output_idx: Dict[str, int] = {}
        self._build_io_index()

        # 自建统一节点元数据，消除与 vm.node_info 的不一致
        self._node_meta: Dict[str, Dict[str, Any]] = {}
        self._build_node_meta()

        # 自建声明注册表，确保每个变量在 CVC 中只声明一次
        self._declared_vars: Set[str] = set()
        self.stp_declarations: List[str] = []

        # 用户约束列表
        self.user_constraints: List[Dict] = []

        self.config = CipherConfig(
            block_size=self.block_size,
            rounds=self.round_num,
            branch_number=self.branch_num,
            sbox_bit=8,
            sbox_content=[],
            matrix=[],
            nonlinear_type='add'
        )

        logger.info("线性分析器 CipherConfig 初始化完成")

        # 兼容 StpLinearVM 可能的两种初始化签名
        try:
            self.vm = StpLinearVM(
                config=self.config,
                round_num=self.round_num,
                default_width=self.default_width
            )
        except TypeError:
            self.vm = StpLinearVM(self.config)
            logger.warning("StpLinearVM 不支持 round_num/default_width，回退到旧签名")

        self.backend = StpBackendContext(config=self.config, vm=self.vm)

        # 构建变量池（如果 VM 支持）
        if hasattr(self.vm, 'build_variable_pool'):
            self.vm.build_variable_pool(
                nodes=list(self.nodes.values()),
                adj=self.adj,
                in_degree=self.in_degree
            )
            logger.info("线性分析器变量池构建完成")

    # ------------------------------------------------------------------ #
    #  用户约束（与 DiffAnalyzer 完全对齐）
    # ------------------------------------------------------------------ #

    def set_user_constraints(self, constraints: List[Dict]) -> None:
        self.user_constraints = constraints
        logger.info(f"接收到 {len(constraints)} 条用户约束")

    def apply_constraints(self) -> None:
        if not self.user_constraints:
            return

        logger.info(f"开始应用 {len(self.user_constraints)} 条用户约束")
        for constraint in self.user_constraints:
            if not constraint.get('enabled', True):
                continue

            var_name = self._resolve_constraint_var(constraint)
            if not var_name:
                logger.warning(f"无法解析约束目标: {constraint.get('targetId')}")
                continue

            width = constraint.get('width', self.default_width)
            self.ensure_declaration(var_name, width)

            for stmt in self._build_constraint_statements(var_name, constraint):
                self.backend.constraints.append(stmt)
                logger.info(f"应用约束: {stmt}")

    def _resolve_constraint_var(self, constraint: Dict) -> Optional[str]:
        return self.get_var(constraint.get('targetId'), constraint.get('round', 1))

    def _build_constraint_statements(self, var_name: str, constraint: Dict) -> List[str]:
        bits = constraint.get('bits', [])
        width = constraint.get('width', self.default_width)

        is_full_fixed = all(b.get('value') != 'free' for b in bits) if bits else False

        if is_full_fixed:
            value_bits = []
            for i in range(width - 1, -1, -1):
                bit = next((b for b in bits if b.get('position') == i), None)
                value_bits.append(str(bit['value']) if bit and bit.get('value') != 'free' else '0')
            return [f"ASSERT({var_name} = 0bin{''.join(value_bits)});"]
        else:
            stmts = []
            for bit in bits:
                if bit.get('value') != 'free':
                    stmts.append(f"ASSERT({var_name}[{bit['position']}:{bit['position']}] = 0bin{bit['value']});")
            return stmts

    # ------------------------------------------------------------------ #
    #  BaseGraphParser 钩子实现（与 DiffAnalyzer 对齐）
    # ------------------------------------------------------------------ #

    def before_parse(self):
        self.backend.round_num = self.current_round
        self.backend.constraints.append(f"% --- Round {self.current_round} Start ---")

    def emit_node(self, node_id: str, node_type: str, inputs: List[str], props: Dict):
        r = self.current_round

        # 标准化 props
        if hasattr(props, 'model_dump'):
            local_props = props.model_dump()
        elif hasattr(props, 'dict'):
            local_props = props.dict()
        elif isinstance(props, dict):
            local_props = props.copy()
        else:
            local_props = {}

        # 目标变量：统一接口 + 自动声明
        dst_var = self.get_var(node_id, r)
        if dst_var:
            self.ensure_declaration(dst_var, self.default_width)

        if dst_var is None:
            logger.info(f"  -> 跳过 {node_id} (dst_var=None, key-var)")
            return

        # 源变量：统一接口 + 自动声明
        src_vars = []
        for sid in inputs:
            v = self.get_var(sid, r)
            if v is not None:
                src_vars.append(v)
                self.ensure_declaration(v, self.default_width)

        logger.info(f"[R{r}] {node_id} type={node_type} -> dst_var={dst_var}, src_vars={src_vars}")

        # 关键修改：算子调用签名与 DiffAnalyzer 对齐，传入 self.backend
        handler = OperatorRegistry.get_handler(node_type, namespace="stp/linear")
        if handler:
            logger.info(f"  -> 调用线性算子 {node_type}")
            handler(self.backend, dst_var, src_vars, {**local_props, '_node_id': node_id})
        else:
            logger.info(f"  -> 无线性算子 {node_type}，仅保留声明")

    def after_parse(self, order):
        # 只有最后一轮结束后才输出 CVC
        if self.current_round < self.round_num:
            return

        try:
            self.apply_constraints()
            self._add_initial_non_zero_constraint()

            all_content = []

            # 1. VM 生成的权重辅助声明（w_val, zhi 等）
            if hasattr(self.vm, 'declarations'):
                all_content.extend(self.vm.declarations)

            # 2. 中间变量声明（v_xor, v_modadd, input, output 等）
            all_content.extend(self.stp_declarations)

            # 2.5. Backend 声明的变量（权重变量等）
            if hasattr(self.backend, 'declarations'):
                all_content.extend(self.backend.declarations)

            # 3. 所有约束（含轮间连接、算子约束、初始约束、用户约束）
            all_content.extend(self.backend.constraints)

            # 4. 权重累加约束
            if self.backend.weights:
                all_content.extend(self._build_weight_constraints())
            else:
                # 即使没有权重变量，也要声明 total_weight（用于最优搜索）
                all_content.append("% --- Default Weight (no weights) ---")
                all_content.append("total_weight : BITVECTOR(16);")
                all_content.append("ASSERT(total_weight = 0hex0000);")

            # 5. 查询
            all_content.append("QUERY(FALSE);")
            all_content.append("COUNTEREXAMPLE;")

            result = self._write_cvc_file(all_content)
            logger.info(
                f"线性 CVC 生成成功: {result['file_path']}, "
                f"共 {len(all_content)} 行, 声明 {len(self.stp_declarations)} 个, "
                f"约束 {len(self.backend.constraints)} 条"
            )
            return result

        except Exception as e:
            logger.error(f"after_parse 失败: {e}")
            raise

    def link_rounds(self, r: int):
        """
        轮间连接：第 r 轮输出 = 第 r+1 轮输入。
        与 DiffAnalyzer 逻辑完全一致。
        """
        for b in range(1, self.config.branch_number + 1):
            out_nid = in_nid = None
            for nid, meta in self._node_meta.items():
                if meta.get('role') == 'output' and meta.get('idx') == b:
                    out_nid = nid
                if meta.get('role') == 'input' and meta.get('idx') == b:
                    in_nid = nid

            if not out_nid or not in_nid:
                logger.warning(f"轮间连接失败: 找不到分支 {b} 的 input/output 节点")
                continue

            cur_out = self.get_var(out_nid, round_idx=r)
            nxt_in = self.get_var(in_nid, round_idx=r + 1)
            if cur_out and nxt_in:
                self.backend.constraints.append(f"ASSERT({nxt_in} = {cur_out});")
                logger.info(f"轮间连接: {nxt_in} = {cur_out} (round {r} -> {r+1})")

    # ------------------------------------------------------------------ #
    #  辅助方法（与 DiffAnalyzer 对齐）
    # ------------------------------------------------------------------ #

    def _build_node_meta(self):
        for nid in self.get_topological_order():
            ntype = self._extract(self.nodes[nid], 'type', '')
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

    def _build_io_index(self):
        def extract_sort_key(node_id: str) -> tuple:
            name = self._extract(self.nodes.get(node_id), 'name', node_id)
            m = re.search(r'(\d+)', name)
            if m:
                return (0, int(m.group(1)), node_id)
            return (1, 0, node_id)

        inputs, outputs = [], []
        for nid in self.nodes:
            if self._extract(self.nodes[nid], 'type', '') != 'plain-var':
                continue
            if self.in_degree.get(nid, 0) == 0:
                inputs.append(nid)
            elif len(self.adj.get(nid, [])) == 0:
                outputs.append(nid)

        for idx, nid in enumerate(sorted(inputs, key=extract_sort_key), 1):
            self._input_idx[nid] = idx

        for idx, nid in enumerate(sorted(outputs, key=extract_sort_key), 1):
            self._output_idx[nid] = idx

    def get_var(self, node_id: str, round_idx: int) -> Optional[str]:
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

    def _add_initial_non_zero_constraint(self):
        input_vars = []
        for nid, meta in self._node_meta.items():
            if meta.get('role') == 'input':
                v = self.get_var(nid, round_idx=1)
                if v:
                    input_vars.append(v)

        if not input_vars:
            logger.warning("未找到输入节点，跳过初始非零约束")
            return

        zero_str = f"0bin{'0' * self.default_width}"
        conditions = " AND ".join([f"({v} = {zero_str})" for v in input_vars])
        self.backend.constraints.append(f"ASSERT(NOT({conditions}));")
        logger.info(f"初始非零约束已添加")

    def ensure_declaration(self, var_name: Optional[str], width: Optional[int] = None):
        if var_name is None or var_name in self._declared_vars:
            return
        if width is None:
            width = self.default_width
        self.stp_declarations.append(f"{var_name} : BITVECTOR({width});")
        self._declared_vars.add(var_name)

    def _build_weight_constraints(self) -> List[str]:
        lines = []
        lines.append("% --- Weight Accumulation Logic ---")
        lines.append("total_weight : BITVECTOR(16);")

        prev_sum = "0hex0000"
        for i, w_var in enumerate(self.backend.weights):
            step_var = f"w_sum_step_{i}"
            lines.append(f"{step_var} : BITVECTOR(16);")

            # 1-bit 切片需要扩展到 16-bit
            if "[" in w_var and ":" in w_var:
                w_extended = f"0bin{'0'*15}@{w_var}"
            else:
                w_extended = w_var

            lines.append(f"ASSERT({step_var} = BVPLUS(16, {prev_sum}, {w_extended}));")
            prev_sum = step_var

        lines.append(f"ASSERT(total_weight = {prev_sum});")

        limit_bin = format(self.backend.search_limit, '016b')
        lines.append(f"ASSERT(BVLE(total_weight, 0bin{limit_bin}));")
        return lines

    def _write_cvc_file(self, content: List[str]) -> Dict[str, Any]:
        cvc_string = "\n".join(content)
        output_dir = "generated_cvc"
        os.makedirs(output_dir, exist_ok=True)

        timestamp = datetime.now().strftime("%m%d_%H%M%S")
        filename = f"{self.algorithm_name}_linear_r{self.config.rounds}_{timestamp}.cvc"
        file_path = os.path.join(output_dir, filename)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(cvc_string)

        return {
            "cvc": cvc_string,
            "weights": self.backend.weights,
            "file_path": file_path
        }