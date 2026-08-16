# backend/app/services/analyzers/stp_linear_analyzer.py
from .GraphParser import BaseGraphParser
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
    """STP 线性密码分析器（图驱动，镜像 StpDiffAnalyzer）。"""

    def __init__(self, payload):
        super().__init__(payload)

        # 输入/输出索引（plain-var 按 name 数字排序）
        self._input_idx: Dict[str, int] = {}
        self._output_idx: Dict[str, int] = {}
        self._build_io_index()

        # 统一节点元数据：input / output / key / intermediate
        self._node_meta: Dict[str, Dict[str, Any]] = {}
        self._build_node_meta()

        # 声明注册表（每个变量在 CVC 中只声明一次）
        self._declared_vars: Set[str] = set()
        self.stp_declarations: List[str] = []

        # 用户约束
        self.user_constraints: List[Dict] = []

        # 固定路径掩码配置（固定 ΓX→ΓY）
        self._fixed_path: Optional[Dict] = None

        self.config = CipherConfig(
            block_size=self.block_size,
            rounds=self.round_num,
            branch_number=self.branch_num,
            sbox_bit=8,
            sbox_content=[],
            matrix=[],
            nonlinear_type='add'
        )

        self.vm = StpLinearVM(self.config)

        self.backend = StpBackendContext(config=self.config, vm=self.vm)

        logger.info(f"STP 线性分析器初始化完成: {self.algorithm_name}, rounds={self.round_num}")

    # ------------------------------------------------------------------ #
    #  用户约束
    # ------------------------------------------------------------------ #

    def set_fixed_path(self, input_mode: str, input_mask: Any, output_mask: Any) -> None:
        """设置固定路径掩码配置（固定 ΓX→ΓY）。"""
        self._fixed_path = {
            'input_mode': input_mode,
            'input_mask': input_mask,
            'output_mask': output_mask,
        }
        logger.info(f"设置固定路径: mode={input_mode}, input={input_mask}, output={output_mask}")

    def _normalize_branch_mask(self, mask: Any, width_hex: int) -> List[str]:
        """将输入/输出掩码规范化为逐分支十六进制字符串列表（不含前缀，长度=width_hex）。

        - 列表（branch 模式）→ 逐项规范化
        - 字符串（state 模式）→ 按分支位宽切分完整状态值
        """
        if isinstance(mask, list):
            values = mask
        else:
            hex_str = str(mask).lower()
            for prefix in ('0x', '0hex'):
                if hex_str.startswith(prefix):
                    hex_str = hex_str[len(prefix):]
            total_hex = self.block_size // 4
            hex_str = hex_str.zfill(total_hex)
            values = [hex_str[i:i + width_hex] for i in range(0, total_hex, width_hex)]

        result = []
        for v in values:
            hs = str(v).lower()
            for prefix in ('0x', '0hex'):
                if hs.startswith(prefix):
                    hs = hs[len(prefix):]
            result.append(hs.zfill(width_hex))
        return result

    def _apply_fixed_path_constraints(self) -> None:
        """注入固定输入输出掩码约束：逐分支固定 input{i}_r1 与 output{i}_rN。"""
        fp = self._fixed_path
        if not fp:
            return

        width_hex = self.default_width // 4
        input_values = self._normalize_branch_mask(fp['input_mask'], width_hex)
        output_values = self._normalize_branch_mask(fp['output_mask'], width_hex)

        if len(input_values) != len(self._input_idx):
            raise ValueError(
                f"输入掩码分支数 {len(input_values)} 与实际输入节点数 {len(self._input_idx)} 不符")
        if len(output_values) != len(self._output_idx):
            raise ValueError(
                f"输出掩码分支数 {len(output_values)} 与实际输出节点数 {len(self._output_idx)} 不符")

        # 固定输入掩码（第一轮输入）
        for nid, idx in sorted(self._input_idx.items(), key=lambda kv: kv[1]):
            var = self.get_var(nid, 1)
            self.ensure_declaration(var, self.default_width)
            self.backend.constraints.append(f"ASSERT({var} = 0hex{input_values[idx - 1]});")
            logger.info(f"固定输入掩码: {var} = 0hex{input_values[idx - 1]}")

        # 固定输出掩码（最后一轮输出）
        for nid, idx in sorted(self._output_idx.items(), key=lambda kv: kv[1]):
            var = self.get_var(nid, self.round_num)
            self.ensure_declaration(var, self.default_width)
            self.backend.constraints.append(f"ASSERT({var} = 0hex{output_values[idx - 1]});")
            logger.info(f"固定输出掩码: {var} = 0hex{output_values[idx - 1]}")

    def set_user_constraints(self, constraints: List[Dict]) -> None:
        self.user_constraints = constraints
        logger.info(f"设置用户约束: {len(constraints)} 条")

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
        target_id = constraint.get('targetId')
        round_idx = constraint.get('round', 1)
        return self.get_var(target_id, round_idx)

    def _build_constraint_statements(self, var_name: str, constraint: Dict) -> List[str]:
        bits = constraint.get('bits', [])
        width = constraint.get('width', self.default_width)
        is_full_fixed = all(b.get('value') != 'free' for b in bits) if bits else False

        if is_full_fixed:
            value_bits = []
            for i in range(width - 1, -1, -1):
                bit = next((b for b in bits if b.get('position') == i), None)
                if bit and bit.get('value') != 'free':
                    value_bits.append(str(bit['value']))
                else:
                    value_bits.append('0')
            return [f"ASSERT({var_name} = 0bin{''.join(value_bits)});"]
        else:
            statements = []
            for bit in bits:
                if bit.get('value') != 'free':
                    pos = bit.get('position')
                    val = bit.get('value')
                    statements.append(f"ASSERT({var_name}[{pos}:{pos}] = 0bin{val});")
            return statements

    # ------------------------------------------------------------------ #
    #  BaseGraphParser 钩子
    # ------------------------------------------------------------------ #

    def before_parse(self):
        self.backend.round_num = self.current_round
        self.backend.constraints.append(f"% --- Round {self.current_round} Start ---")

    def emit_node(self, node_id: str, node_type: str, inputs: List[str], props: Dict):
        """按拓扑序翻译单个节点；输出 plain-var 节点命中 stp/linear 的 plain-var 算子做闭合。"""
        r = self.current_round

        if node_type == 'sbox':
            self._handle_sbox_node(node_id, inputs, props)
            return

        local_props = self._normalize_props(props)

        dst_var = self.get_var(node_id, r)
        if dst_var:
            self.ensure_declaration(dst_var, self.default_width)

        if dst_var is None:
            logger.info(f"  -> 跳过 {node_id} (dst_var=None, key-var)")
            return

        src_vars = []
        for sid in inputs:
            snode = self.nodes.get(sid)
            v = self.get_var(sid, r)
            if v is not None:
                src_vars.append(v)
                self.ensure_declaration(v, self.default_width)

        logger.info(f"[R{r}] {node_id} type={node_type} -> dst_var={dst_var}, src_vars={src_vars}")

        handler = OperatorRegistry.get_handler(node_type, namespace="stp/linear")
        if handler:
            handler(self.backend, dst_var, src_vars, {**local_props, '_node_id': node_id})
        else:
            logger.info(f"  -> 无算子 {node_type}，仅保留声明")

    def link_rounds(self, r: int):
        """轮间连接：第 r 轮输出 = 第 r+1 轮输入（按分支）。"""
        for b in range(1, self.config.branch_number + 1):
            out_nid = None
            in_nid = None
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

    def after_parse(self, order: List[str]):
        if self.current_round < self.round_num:
            return

        self.apply_constraints()
        self._apply_fixed_path_constraints()
        self._add_initial_non_zero_constraint()

        all_content = []

        # 1. 算子产生的声明（weight_* 等）
        all_content.extend(self.backend.declarations)

        # 2. 中间/输入/输出变量声明
        all_content.extend(self.stp_declarations)

        # 3. 全部约束（含轮间连接、算子约束、初始非零）
        all_content.extend(self.backend.constraints)

        # 4. 权重累加
        if self.backend.weight_vars:
            all_content.extend(self._build_weight_constraints())

        # 5. 查询
        all_content.append("QUERY(FALSE);")
        all_content.append("COUNTEREXAMPLE;")

        result = self._write_cvc_file(all_content)
        logger.info(
            f"CVC 生成成功: {result['file_path']}, 共 {len(all_content)} 行, "
            f"声明 {len(self.stp_declarations)} 个, 约束 {len(self.backend.constraints)} 条"
        )
        return result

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

        zero_literal = f"0bin{'0' * self.default_width}"
        conditions = " OR ".join([f"({v} /= {zero_literal})" for v in input_vars])
        self.backend.constraints.append(f"ASSERT({conditions});")
        logger.info(f"初始非零约束: NOT( 所有输入掩码 = 0 )")

    def _build_weight_constraints(self) -> List[str]:
        # 注意：total_weight 与权重变量均为 16 位，与求解器最优搜索注入的
        # `ASSERT(total_weight = 0hex{w:04x})`（16 位）保持一致，否则 STP 类型不匹配。
        lines = []
        lines.append("total_weight : BITVECTOR(16);")

        if len(self.backend.weight_vars) == 1:
            weight_sum_expr = self.backend.weight_vars[0]
        elif len(self.backend.weight_vars) > 1:
            weight_sum_expr = f"BVPLUS(16, {', '.join(self.backend.weight_vars)})"
        else:
            weight_sum_expr = "0hex0000"

        lines.append(f"ASSERT(total_weight = {weight_sum_expr});")
        return lines

    # ------------------------------------------------------------------ #
    #  图 / 变量
    # ------------------------------------------------------------------ #

    def _build_io_index(self):
        """分配 input/output 索引：优先按 name 中的数字排序，无数字按节点 id 兜底。"""

        def extract_sort_key(node_id: str) -> tuple:
            name = self._extract(self.nodes.get(node_id), 'name', node_id)
            m = re.search(r'(\d+)', name)
            if m:
                return (0, int(m.group(1)), node_id)
            return (1, 0, node_id)

        inputs = []
        outputs = []
        for nid in self.nodes:
            if self._extract(self.nodes[nid], 'type', '') != 'plain-var':
                continue
            if self.in_degree.get(nid, 0) == 0:
                inputs.append(nid)
            elif len(self.adj.get(nid, [])) == 0:
                outputs.append(nid)

        for idx, nid in enumerate(sorted(inputs, key=extract_sort_key), 1):
            self._input_idx[nid] = idx
            logger.info(f"input 索引: {nid} → input{idx}")

        for idx, nid in enumerate(sorted(outputs, key=extract_sort_key), 1):
            self._output_idx[nid] = idx
            logger.info(f"output 索引: {nid} → output{idx}")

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

    def get_var(self, node_id: str, round_idx: int) -> Optional[str]:
        """统一变量名生成接口：input{idx}_r{r} / output{idx}_r{r} / v_{type}_{sanitized}_r{r}"""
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

    def ensure_declaration(self, var_name: Optional[str], width: Optional[int] = None):
        """幂等地注册变量声明，确保 CVC 先声明后使用。"""
        if var_name is None or var_name in self._declared_vars:
            return
        if width is None:
            width = self.default_width
        self.stp_declarations.append(f"{var_name} : BITVECTOR({width});")
        self._declared_vars.add(var_name)

    @staticmethod
    def _normalize_props(props: Any) -> Dict[str, Any]:
        if hasattr(props, 'model_dump'):
            return props.model_dump()
        if hasattr(props, 'dict'):
            return props.dict()
        if isinstance(props, dict):
            return props.copy()
        return {}

    # ------------------------------------------------------------------ #
    #  S-box
    # ------------------------------------------------------------------ #

    def _handle_sbox_node(self, node_id: str, inputs: List[str], props: Dict):
        r = self.current_round
        logger.info(f"处理 S-box 节点: {node_id} (round {r})")

        local_props = self._normalize_props(props)

        sbox_config = local_props.get('sboxConfig', {})
        if not sbox_config:
            sbox_config = local_props.get('sbox_config', {})
        bitwidth = sbox_config.get('bitwidth', 8)

        if not inputs:
            logger.warning(f"  S-box 节点 {node_id} 没有输入，跳过")
            return

        src_vars = []
        for sid in inputs:
            v = self.get_var(sid, r)
            if v is not None:
                src_vars.append(v)
                self.ensure_declaration(v, self.default_width)

        if not src_vars:
            logger.warning(f"  S-box 节点 {node_id} 无法获取输入变量，跳过")
            return

        dst_var = self.get_var(node_id, r)
        if dst_var:
            self.ensure_declaration(dst_var, self.default_width)

        if not dst_var:
            logger.warning(f"  S-box 节点 {node_id} 无法获取输出变量，跳过")
            return

        handler = OperatorRegistry.get_handler("sbox", namespace="stp/linear")
        if handler:
            sbox_props = {
                'sbox_bit': bitwidth,
                'sbox_config': sbox_config,
                '_node_id': node_id
            }
            handler(self.backend, dst_var, src_vars, sbox_props)
        else:
            constraint = f"ASSERT({dst_var} = {src_vars[0]});"
            self.backend.constraints.append(constraint)
            logger.info(f"  使用默认约束: {constraint}")

        logger.info(f"  S-box 节点 {node_id} 处理完成")

    # ------------------------------------------------------------------ #
    #  输出
    # ------------------------------------------------------------------ #

    def _write_cvc_file(self, content: List[str]) -> Dict[str, Any]:
        cvc_string = "\n".join(content)
        output_dir = os.path.join(os.path.dirname(__file__), "..", "..", "..", "generated_cvc")
        os.makedirs(output_dir, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{self.algorithm_name}_linear_r{self.round_num}_{timestamp}.cvc"
        file_path = os.path.join(output_dir, filename)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(cvc_string)

        return {
            "cvc": cvc_string,
            "weights": self.backend.weight_vars,
            "file_path": file_path
        }
