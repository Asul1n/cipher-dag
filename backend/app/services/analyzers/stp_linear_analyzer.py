# backend/app/services/analyzers/stp_linear_analyzer.py
from .GraphParser import BaseGraphParser
from schemas.cipher_config import CipherConfig
from services.operators import OperatorRegistry
from services.operators.stp.shared.op_common import canonical_linear_op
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

        # 输入/输出索引（基类 _activate_graph 已预计算，每轮激活时刷新）
        self._input_idx: Dict[str, int] = {}
        self._output_idx: Dict[str, int] = {}

        # 统一节点元数据：input / output / key / intermediate
        self._node_meta: Dict[str, Dict[str, Any]] = {}

        # 声明注册表（每个变量在 CVC 中只声明一次）
        self._declared_vars: Set[str] = set()
        self.stp_declarations: List[str] = []

        # 用户约束
        self.user_constraints: List[Dict] = []

        # 延迟的 modadd：轮级组合修复前不生成进位/权重约束
        self._deferred_modadds: List[Dict] = []

        # 级联（modadd 输出直进另一 modadd）/未处理线的共享自由变量缓存，key=(round, producer_nid)
        self._coeff_freevars: Dict[tuple, str] = {}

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

        round1_ctx = self.graph_ctx[self.schedule[0]]
        last_ctx = self.graph_ctx[self.schedule[self.round_num - 1]]

        # 分支映射：优先用第 1/末轮图 ctx 的分支顺序；空图（合成/旧单测直接注入
        # _input_idx/_output_idx 的场景）回退到旧索引映射，保证语义等价。
        input_map = round1_ctx['input_nodes'] or {idx: nid for nid, idx in self._input_idx.items()}
        output_map = last_ctx['output_nodes'] or {idx: nid for nid, idx in self._output_idx.items()}

        width_hex = self.default_width // 4
        input_values = self._normalize_branch_mask(fp['input_mask'], width_hex)
        # 输出掩码可选：留空则不注入输出约束（输出自由），与差分侧一致
        output_mask = fp.get('output_mask')
        output_values = (
            self._normalize_branch_mask(output_mask, width_hex) if output_mask else None
        )

        if len(input_values) != len(input_map):
            raise ValueError(
                f"输入掩码分支数 {len(input_values)} 与实际输入节点数 {len(input_map)} 不符")
        if output_values is not None and len(output_values) != len(output_map):
            raise ValueError(
                f"输出掩码分支数 {len(output_values)} 与实际输出节点数 {len(output_map)} 不符")

        # 固定输入掩码（第一轮输入，按第 1 轮图的分支顺序）
        for b in range(1, len(input_map) + 1):
            nid = input_map[b]
            var = f"input{b}_r1"
            self.ensure_declaration(var, self.default_width)
            self.backend.constraints.append(f"ASSERT({var} = 0hex{input_values[b - 1]});")
            logger.info(f"固定输入掩码: {var} = 0hex{input_values[b - 1]}")

        # 固定输出掩码（最后一轮输出，按第 N 轮图的分支顺序）；输出留空则跳过
        if output_values is None:
            logger.info("未提供输出掩码 → 输出自由，不注入输出约束")
            return
        for b in range(1, len(output_map) + 1):
            nid = output_map[b]
            var = f"output{b}_r{self.round_num}"
            self.ensure_declaration(var, self.default_width)
            self.backend.constraints.append(f"ASSERT({var} = 0hex{output_values[b - 1]});")
            logger.info(f"固定输出掩码: {var} = 0hex{output_values[b - 1]}")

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

        canonical = canonical_linear_op(node_type)
        if canonical == 'modadd':
            # modadd 三元组需按轮级双向系数流（前向⊕后向）生成，延迟到
            # round_completed 的 _apply_linear_two_pass 处理。
            self._deferred_modadds.append({
                'round': r,
                'node_id': node_id,
                'dst_var': dst_var,
                'src_nids': list(inputs),
                'src_vars': src_vars,
                'props': {**local_props, '_node_id': node_id},
            })
            logger.info(f"[R{r}] {node_id} modadd 延迟: dst={dst_var}")
            return

        OperatorRegistry.call(
            canonical, self.backend, dst_var, src_vars,
            {**local_props, '_node_id': node_id},
            namespace="stp/linear", strict=False)

    # ------------------------------------------------------------------ #
    #  轮级双向系数流（前向⊕后向 → modadd 系数三元组）
    # ------------------------------------------------------------------ #

    def round_completed(self, r: int):
        """每轮节点发射完毕后，对该轮所有 modadd 生成系数三元组。"""
        self._apply_linear_two_pass(r)

    def _apply_linear_two_pass(self, r: int) -> None:
        ctx = self._active_ctx
        pending = [d for d in self._deferred_modadds if d['round'] == r]
        if not pending:
            return
        width = self.default_width
        bwd = self._backward_pass(r, ctx, width)      # MUST complete before forward
        fwd = self._forward_pass(r, ctx, width, bwd)
        for d in pending:
            self._emit_modadd_coeffs(r, d, fwd, bwd, width)
        self._deferred_modadds = [d for d in self._deferred_modadds if d['round'] != r]

    def _data_srcs(self, r: int, nid: str) -> List[str]:
        """nid 的数据前驱（过滤 key-var；get_var 对 key 返回 None）。"""
        return [sid for sid in self._active_ctx['reverse_adj'].get(nid, [])
                if self.get_var(sid, r) is not None]

    def _backward_pass(self, r: int, ctx: Dict, width: int) -> Dict[str, Optional[str]]:
        bwd = {nid: None for nid in ctx['nodes']}
        for idx, nid in ctx['output_nodes'].items():
            bwd[nid] = f"output{idx}_r{r}"
        for nid in reversed(ctx['order']):
            cur = bwd[nid]
            if cur is None:
                continue
            ntype = ctx['nodes'][nid]['type']
            if ntype == 'rotate':
                srcs = self._data_srcs(r, nid)
                if srcs:
                    props = self._normalize_props(ctx['nodes'][nid].get('props', {}))
                    bwd[srcs[0]] = self._xor_accum(bwd[srcs[0]], self._adjoint_rot_expr(cur, props, width))
            elif ntype == 'xor':
                for sid in self._data_srcs(r, nid):
                    bwd[sid] = self._xor_accum(bwd[sid], cur)
            elif ntype == 'plain-var':
                srcs = self._data_srcs(r, nid)
                if srcs:
                    bwd[srcs[0]] = self._xor_accum(bwd[srcs[0]], cur)
            # modadd / key-var / other: no backward propagation
        return bwd

    def _forward_pass(self, r: int, ctx: Dict, width: int,
                      bwd: Dict[str, Optional[str]]) -> Dict[str, Optional[str]]:
        fwd = {nid: None for nid in ctx['nodes']}
        for idx, nid in ctx['input_nodes'].items():
            fwd[nid] = f"input{idx}_r{r}"
        for nid in ctx['order']:
            ntype = ctx['nodes'][nid]['type']
            if ntype == 'rotate':
                srcs = self._data_srcs(r, nid)
                if srcs:
                    props = self._normalize_props(ctx['nodes'][nid].get('props', {}))
                    coeff = self._combine_coeff(fwd[srcs[0]], bwd[srcs[0]])
                    if coeff is not None:
                        fwd[nid] = self._rot_expr(coeff, props, width)
            elif ntype == 'xor':
                terms = [self._combine_coeff(fwd[s], bwd[s]) for s in self._data_srcs(r, nid)]
                terms = [t for t in terms if t is not None]
                if terms:
                    acc = terms[0]
                    for t in terms[1:]:
                        acc = self._xor_accum(acc, t)
                    fwd[nid] = acc
            elif ntype == 'plain-var':
                srcs = self._data_srcs(r, nid)
                if srcs:
                    fwd[nid] = self._combine_coeff(fwd[srcs[0]], bwd[srcs[0]])
            # modadd: no forward
        return fwd

    def _wire_coeff(self, r: int, producer_nid: str, fwd, bwd) -> str:
        coeff = self._combine_coeff(fwd.get(producer_nid), bwd.get(producer_nid))
        if coeff is not None:
            return coeff
        # 级联（modadd 输出直进另一 modadd）或未处理线：共享自由变量
        key = (r, producer_nid)
        if key not in self._coeff_freevars:
            var = f"coeff_cascade_{str(producer_nid).replace('-', '_')}_r{r}"
            self.ensure_declaration(var, self.default_width)
            self._coeff_freevars[key] = var
            logger.warning(f"[R{r}] 级联/未处理线 {producer_nid}: 系数用共享自由变量 {var}")
        return self._coeff_freevars[key]

    def _materialize_coeff(self, var_name: str, expr: str, width: int) -> str:
        if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', expr):
            return expr                    # 裸变量（input/output/cascade）：已声明
        self.ensure_declaration(var_name, width)
        self.backend.constraints.append(f"ASSERT({var_name} = {expr});")
        return var_name

    def _emit_modadd_coeffs(self, r: int, d: Dict, fwd, bwd, width: int) -> None:
        data_nids = [sid for sid in d['src_nids'] if self.get_var(sid, r) is not None]
        ci1 = self._wire_coeff(r, data_nids[0], fwd, bwd)
        ci2 = (self._wire_coeff(r, data_nids[1], fwd, bwd) if len(data_nids) > 1
               else f"0bin{'0' * width}")   # 防御：第二输入只有 key
        co = self._wire_coeff(r, d['node_id'], fwd, bwd)
        ci1_var = self._materialize_coeff(f"coeff_in1_{str(d['node_id']).replace('-', '_')}_r{r}", ci1, width)
        ci2_var = self._materialize_coeff(f"coeff_in2_{str(d['node_id']).replace('-', '_')}_r{r}", ci2, width)
        co_var = self._materialize_coeff(f"coeff_out_{str(d['node_id']).replace('-', '_')}_r{r}", co, width)
        self.backend.constraints.append(f"% --- [R{r}] modadd {d['node_id']} 系数三元组 ---")
        OperatorRegistry.call('modadd', self.backend, co_var, [ci1_var, ci2_var],
                              d['props'], namespace="stp/linear", strict=False)

    # ------------------------------------------------------------------ #
    #  两趟 pass 系数流 helper（纯函数，供 forward/backward pass 复用）
    # ------------------------------------------------------------------ #

    @staticmethod
    def _rot_expr(expr: str, props: Dict[str, Any], width: int) -> str:
        """旋转前向表达式：data ROL(off) → 掩码 ROL(off)；data ROR(off) → 掩码 ROR(off)。

        - offset 先对 width 取模（STP 不接受 `>> width`/`<< width`）。
        - offset == 0 → 恒等，原样返回（避免 `>> width` 越界切片）。
        """
        direction = props.get('direction', 'left')
        offset = int(props.get('offset', 0)) % width
        if offset == 0:
            return expr
        w = width
        if direction == 'right':
            return (f"(({expr} >> {offset})[{w - 1}:0] | "
                    f"({expr} << {w - offset})[{w - 1}:0])")
        return (f"(({expr} << {offset})[{w - 1}:0] | "
                f"({expr} >> {w - offset})[{w - 1}:0])")

    @staticmethod
    def _adjoint_rot_expr(expr: str, props: Dict[str, Any], width: int) -> str:
        """旋转伴随表达式：data ROL(off) → 掩码 ROTR(off)；data ROR(off) → 掩码 ROL(off)。

        即 `_rot_expr` 的左右镜像：掩码沿线性层反向传播时旋转方向取反。
        """
        direction = props.get('direction', 'left')
        offset = int(props.get('offset', 0)) % width
        if offset == 0:
            return expr
        w = width
        if direction == 'right':
            # data ROR → 掩码 ROL（用左旋公式）
            return (f"(({expr} << {offset})[{w - 1}:0] | "
                    f"({expr} >> {w - offset})[{w - 1}:0])")
        # data ROL → 掩码 ROTR（用右旋公式）
        return (f"(({expr} >> {offset})[{w - 1}:0] | "
                f"({expr} << {w - offset})[{w - 1}:0])")

    @staticmethod
    def _combine_coeff(a: Optional[str], b: Optional[str]) -> Optional[str]:
        """合并同一条线的前向/后向系数：both → BVXOR，单个 → 该值，双 None → None。"""
        if a is not None and b is not None:
            return f"BVXOR({a}, {b})"
        if a is not None:
            return a
        return b

    @staticmethod
    def _xor_accum(existing: Optional[str], new: Optional[str]) -> Optional[str]:
        """系数累加：existing 为 None → new；否则 BVXOR(existing, new)。"""
        if existing is None:
            return new
        return f"BVXOR({existing}, {new})"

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
        round1_ctx = self.graph_ctx[self.schedule[0]]
        input_vars = [f"input{b}_r1" for b in sorted(round1_ctx['input_nodes'])]
        if not input_vars:
            logger.warning("未找到输入节点，跳过初始非零约束")
            return
        zero_literal = f"0bin{'0' * self.default_width}"
        conditions = " OR ".join([f"({v} /= {zero_literal})" for v in input_vars])
        self.backend.constraints.append(f"ASSERT({conditions});")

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
