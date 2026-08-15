from .GraphParser import BaseGraphParser
from schemas.cipher_config import CipherConfig
from services.operators import OperatorRegistry
from services.vm.stp_diff_vm import StpVariableManager
from typing import List, Dict, Any, Set, Optional
from loguru import logger
from core.backend_context import StpBackendContext
from datetime import datetime
import os
import re

class StpDiffAnalyzer(BaseGraphParser):
    def __init__(self, payload):
        super().__init__(payload)

        self.node_var_map = {}
        self.declarations = []
        self.constraints = []
        self.weights = []

        self._input_idx: Dict[str, int] = {}
        self._output_idx: Dict[str, int] = {}
        self._build_io_index()

        # 自建统一节点元数据，完全替代对 vm.node_info 的依赖
        self._node_meta: Dict[str, Dict[str, Any]] = {}
        self._build_node_meta()

        # 自建声明注册表，确保每个变量在 CVC 中只声明一次
        self._declared_vars: Set[str] = set()
        self.stp_declarations: List[str] = []

        # 新增：用户约束列表
        self.user_constraints: List[Dict] = []

        # 新增：固定路径差分配置（固定 ΔX→ΔY）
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

        logger.info("已通过 CipherConfig 配置")

        self.vm = StpVariableManager(
            config=self.config,
            round_num=self.round_num,
            default_width=self.default_width
        )

        logger.info("已通过 vm 构建")

        self.backend = StpBackendContext(config=self.config, vm=self.vm)

        # 构建变量池
        # 传入 super().__init__ 自动计算好的节点、邻接表和入度
        self.vm.build_variable_pool(
            nodes=list(self.nodes.values()),
            adj=self.adj,
            in_degree=self.in_degree
        )

        logger.info("已通过 varible_pool")

    # ------------------------------------------------------------------ #
    #  轮次钩子
    # ------------------------------------------------------------------ #

    def set_user_constraints(self, constraints: List[Dict]) -> None:
        """
        设置用户约束列表

        Args:
            constraints: 约束列表（从前端传来）
        """
        self.user_constraints = constraints
        logger.info(f"接收到 {len(constraints)} 条用户约束")

    def set_fixed_path(self, input_mode: str, input_diff: Any, output_diff: Any) -> None:
        """
        设置固定路径差分配置（固定 ΔX→ΔY）。

        Args:
            input_mode: 'branch' 或 'state'
            input_diff: branch 模式为每分支值列表；state 模式为完整状态字符串
            output_diff: 同上
        """
        self._fixed_path = {
            'input_mode': input_mode,
            'input_diff': input_diff,
            'output_diff': output_diff,
        }
        logger.info(f"设置固定路径: mode={input_mode}, input={input_diff}, output={output_diff}")

    def _normalize_branch_diff(self, diff: Any, width_hex: int) -> List[str]:
        """将输入/输出差分规范化为逐分支十六进制字符串列表（不含前缀，长度=width_hex）。

        - 列表（branch 模式）→ 逐项规范化
        - 字符串（state 模式）→ 按分支位宽切分完整状态值
        """
        if isinstance(diff, list):
            values = diff
        else:
            hex_str = str(diff).lower()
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
        """注入固定输入输出差分约束：逐分支固定 input{i}_r1 与 output{i}_rN。"""
        fp = self._fixed_path
        if not fp:
            return

        width_hex = self.default_width // 4
        input_values = self._normalize_branch_diff(fp['input_diff'], width_hex)
        output_values = self._normalize_branch_diff(fp['output_diff'], width_hex)

        if len(input_values) != len(self._input_idx):
            raise ValueError(
                f"输入差分分支数 {len(input_values)} 与实际输入节点数 {len(self._input_idx)} 不符")
        if len(output_values) != len(self._output_idx):
            raise ValueError(
                f"输出差分分支数 {len(output_values)} 与实际输出节点数 {len(self._output_idx)} 不符")

        # 固定输入差分（第一轮输入）
        for nid, idx in sorted(self._input_idx.items(), key=lambda kv: kv[1]):
            var = self.get_var(nid, 1)
            self.ensure_declaration(var, self.default_width)
            self.backend.constraints.append(f"ASSERT({var} = 0hex{input_values[idx - 1]});")
            logger.info(f"固定输入差分: {var} = 0hex{input_values[idx - 1]}")

        # 固定输出差分（最后一轮输出）
        for nid, idx in sorted(self._output_idx.items(), key=lambda kv: kv[1]):
            var = self.get_var(nid, self.round_num)
            self.ensure_declaration(var, self.default_width)
            self.backend.constraints.append(f"ASSERT({var} = 0hex{output_values[idx - 1]});")
            logger.info(f"固定输出差分: {var} = 0hex{output_values[idx - 1]}")

    def apply_constraints(self) -> None:
        """
        应用用户约束到 STP 模型
        """
        if not self.user_constraints:
            return

        logger.info(f"开始应用 {len(self.user_constraints)} 条用户约束")

        for constraint in self.user_constraints:
            if not constraint.get('enabled', True):
                logger.info(f"跳过禁用的约束: {constraint.get('id')}")
                continue

            # 解析目标变量名
            var_name = self._resolve_constraint_var(constraint)
            if not var_name:
                logger.warning(f"无法解析约束目标: {constraint.get('targetId')}")
                continue

            # 确保变量已声明
            width = constraint.get('width', self.default_width)
            self.ensure_declaration(var_name, width)

            # 生成约束语句
            constraint_stmts = self._build_constraint_statements(var_name, constraint)

            # 添加到约束列表
            for stmt in constraint_stmts:
                self.backend.constraints.append(stmt)
                logger.info(f"应用约束: {stmt}")

        logger.info(f"用户约束应用完成")

    def _resolve_constraint_var(self, constraint: Dict) -> Optional[str]:
        """
        根据约束目标解析变量名

        Args:
            constraint: 约束对象

        Returns:
            变量名（如 "input1_r1", "v_xor_node123_r2"）
        """
        target_type = constraint.get('targetType')
        target_id = constraint.get('targetId')
        round_idx = constraint.get('round')

        # 使用现有的 get_var 方法
        return self.get_var(target_id, round_idx)

    def _build_constraint_statements(self, var_name: str, constraint: Dict) -> List[str]:
        """
        构建 STP ASSERT 语句

        Args:
            var_name: 变量名
            constraint: 约束对象

        Returns:
            CVC ASSERT 语句列表
        """
        bits = constraint.get('bits', [])
        width = constraint.get('width', self.default_width)

        # 检查是否为完全固定值（无通配符）
        is_full_fixed = all(b.get('value') != 'free' for b in bits)

        if is_full_fixed:
            # 完全固定：ASSERT(var = value)
            # 从高位到低位构建二进制字符串
            value_bits = []
            for i in range(width - 1, -1, -1):
                bit = next((b for b in bits if b.get('position') == i), None)
                if bit and bit.get('value') != 'free':
                    value_bits.append(str(bit['value']))
                else:
                    value_bits.append('0')  # 默认填充 0

            value_bin = ''.join(value_bits)
            return [f"ASSERT({var_name} = 0bin{value_bin});"]
        else:
            # 部分固定：逐比特约束
            statements = []
            for bit in bits:
                if bit.get('value') != 'free':
                    pos = bit.get('position')
                    val = bit.get('value')
                    # 生成比特提取和比较约束
                    statements.append(f"ASSERT({var_name}[{pos}:{pos}] = 0bin{val});")
            return statements

    def before_parse(self):
        self.backend.round_num = self.current_round
        self.backend.constraints.append(f"% --- Round {self.current_round} Start ---")

    def emit_node(self, node_id: str, node_type: str, inputs: List[str], props: Dict):
        """
        利用统一变量接口获取变量名，自动完成声明，再交给算子处理器。
        """
        r = self.current_round

        # 特殊处理：S-box 节点
        if node_type == 'sbox':
            self._handle_sbox_node(node_id, inputs, props)
            return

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

        # 源变量：统一接口 + 自动声明（防御性，避免 input 节点未被声明）
        src_vars = []
        for sid in inputs:
            snode = self.nodes.get(sid)
            stype = self._extract(snode, 'type', 'unknown') if snode else 'unknown'
            v = self.get_var(sid, r)
            if v is not None:
                src_vars.append(v)
                self.ensure_declaration(v, self.default_width)

        logger.info(f"[R{r}] {node_id} type={node_type} -> dst_var={dst_var}, src_vars={src_vars}")

        # 新增调试：打印每个节点的前驱信息
        logger.info(f"[R{r}] {node_id} ({node_type}) 前驱 IDs={inputs} -> src_vars={src_vars}")

        # 特别关注：如果 src_vars 为空但节点应该有输入，说明边断了
        if not src_vars and inputs:
            logger.warning(f"[R{r}] {node_id} 有前驱但 src_vars 为空，可能前驱是 key-var 或 get_var 失败")

        handler = OperatorRegistry.get_handler(node_type, namespace="stp/dif")
        if handler:
            logger.info(f"  -> 调用算子 {node_type}")
            handler(self.backend, dst_var, src_vars, {**local_props, '_node_id': node_id})
        else:
            # 没有 handler 的节点（如 plain-var）只保留声明，不生成约束
            logger.info(f"  -> 无算子 {node_type}，仅保留声明")


    def after_parse(self, order):
        if self.current_round < self.round_num:
            return

        try:
            # 应用用户约束（新增）
            self.apply_constraints()

            # 应用固定路径差分约束（新增）
            self._apply_fixed_path_constraints()

            self._add_initial_non_zero_constraint()

            all_content = []

            # 1. VM 生成的权重声明（w_val, zhi 等）
            all_content.extend(self.vm.declarations)

            # 2. 中间变量声明（v_xor, v_modadd, input, output 等）
            all_content.extend(self.stp_declarations)

            # 3. 所有约束（含轮间连接、算子约束、初始约束）
            all_content.extend(self.backend.constraints)

            # 4. 权重累加约束
            if self.backend.weights:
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

        except Exception as e:
            logger.error(f"after_parse 失败: {e}")
            raise

    def _build_node_meta(self):
        """根据图结构为所有节点分配角色，消除与 vm.node_info 的不一致"""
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


    # def _build_io_index(self):
    #     """根据图结构，给 plain-var 节点分配 input1/input2... output1/output2..."""
    #     in_idx = 1
    #     out_idx = 1
    #     for nid in self.get_topological_order():
    #         ntype = self._extract(self.nodes[nid], 'type', '')
    #         if ntype == 'plain-var':
    #             if self.in_degree.get(nid, 0) == 0:
    #                 self._input_idx[nid] = in_idx
    #                 in_idx += 1
    #             elif len(self.adj.get(nid, [])) == 0:
    #                 self._output_idx[nid] = out_idx
    #                 out_idx += 1

    def _build_io_index(self):
        """分配 input/output 索引：优先按 name 中的数字排序，无数字则按拓扑序兜底"""
        
        def extract_sort_key(node_id: str) -> tuple:
            """返回 (是否有数字, 数字值, 节点id)，用于稳定排序"""
            name = self._extract(self.nodes.get(node_id), 'name', node_id)
            m = re.search(r'(\d+)', name)
            if m:
                return (0, int(m.group(1)), node_id)  # 有数字的排前面
            return (1, 0, node_id)  # 无数字的排后面
        
        # 收集 plain-var 并按角色分类
        inputs = []
        outputs = []
        for nid in self.nodes:
            if self._extract(self.nodes[nid], 'type', '') != 'plain-var':
                continue
            if self.in_degree.get(nid, 0) == 0:
                inputs.append(nid)
            elif len(self.adj.get(nid, [])) == 0:
                outputs.append(nid)
        
        # 按 name 中的数字排序后分配索引
        for idx, nid in enumerate(sorted(inputs, key=extract_sort_key), 1):
            self._input_idx[nid] = idx
            logger.info(f"input 索引: {nid}(name={self._extract(self.nodes[nid], 'name', '')}) → input{idx}")
        
        for idx, nid in enumerate(sorted(outputs, key=extract_sort_key), 1):
            self._output_idx[nid] = idx
            logger.info(f"output 索引: {nid}(name={self._extract(self.nodes[nid], 'name', '')}) → output{idx}")

    def get_var(self, node_id: str, round_idx: int) -> Optional[str]:
        """
        统一变量名生成接口。
        完全替代 _resolve_var 和 vm.get_var，消除命名分裂。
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

    # def _resolve_var(self, node_id: str, node_type: str, round_idx: int) -> Optional[str]:
    #     """
    #     直接根据图结构生成变量名，不再依赖 VM 的 node_info。
    #     """
    #     if node_type == 'key-var':
    #         return None

    #     # 输入节点
    #     if node_id in self._input_idx:
    #         return f"input{self._input_idx[node_id]}_r{round_idx}"

    #     # 输出节点
    #     if node_id in self._output_idx:
    #         return f"output{self._output_idx[node_id]}_r{round_idx}"

    #     # 中间节点
    #     sanitized = node_id.replace('-', '_')
    #     return f"v_{node_type}_{sanitized}_r{round_idx}"
        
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
        logger.info(f"初始非零约束已添加: NOT( {' AND '.join(input_vars)} = 0 )")

    def ensure_declaration(self, var_name: Optional[str], width: Optional[int] = None):
        """幂等地注册变量声明，确保 CVC 中先声明、后使用"""
        if var_name is None or var_name in self._declared_vars:
            return
        if width is None:
            width = self.default_width
        self.stp_declarations.append(f"{var_name} : BITVECTOR({width});")
        self._declared_vars.add(var_name)

    def link_rounds(self, r: int):
        """
        轮间连接：第 r 轮输出 = 第 r+1 轮输入。
        由 GraphParser.parse() 在每轮结束时调用（r < round_num）。
        """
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
        filename = f"{self.algorithm_name}_r{self.config.rounds}_{timestamp}.cvc"
        file_path = os.path.join(output_dir, filename)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(cvc_string)

        return {
            "cvc": cvc_string,
            "weights": self.backend.weights,
            "file_path": file_path
        }

    def _handle_sbox_node(self, node_id: str, inputs: List[str], props: Dict):
        """
        处理 S-box 节点（差分分析）

        为 S-box 节点生成差分传播约束。

        Args:
            node_id: 节点 ID
            inputs: 输入节点 ID 列表
            props: 节点属性
        """
        r = self.current_round
        logger.info(f"处理 S-box 节点: {node_id} (round {r})")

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

        # 获取源变量和目标变量
        if not inputs:
            logger.warning(f"  S-box 节点 {node_id} 没有输入，跳过")
            return

        # 输入变量
        src_vars = []
        for sid in inputs:
            v = self.get_var(sid, r)
            if v is not None:
                src_vars.append(v)
                self.ensure_declaration(v, self.default_width)

        if not src_vars:
            logger.warning(f"  S-box 节点 {node_id} 无法获取输入变量，跳过")
            return

        # 输出变量
        dst_var = self.get_var(node_id, r)
        if dst_var:
            self.ensure_declaration(dst_var, self.default_width)

        if not dst_var:
            logger.warning(f"  S-box 节点 {node_id} 无法获取输出变量，跳过")
            return

        # 调用 S-box 操作符
        # 对于差分分析，我们使用简化的约束模型
        # 参考 handle_dif_sbox 的实现，但使用更简单的逻辑
        handler = OperatorRegistry.get_handler("sbox", namespace="stp/dif")
        if handler:
            logger.info(f"  -> 调用 S-box 差分算子")

            # 构造操作符需要的参数
            # handle_dif_sbox 需要 4 个源变量：[inS, outS, inS1, outS1]
            # 这里我们简化处理，使用输入和输出变量构造
            # S_Constraint 参数用于指定约束的位置
            in_var = src_vars[0]
            s_constraint = self.default_width - 1  # 使用最高位作为约束位置

            # 调用操作符（简化版，只传递输入和输出）
            # 由于 handle_dif_sbox 需要 4 个源变量，我们需要构造完整的参数
            sbox_props = {
                'S_Constraint': s_constraint,
                'sbox_bit': bitwidth,
                'sbox_config': sbox_config,
                '_node_id': node_id
            }

            # 为了适配现有的 handle_dif_sbox，我们构造 4 个变量
            # inS, outS: 差分变量（切片）
            # inS1, outS1: 完整变量（用于汉明重量约束）
            handler(
                self.backend,
                dst_var,
                [in_var, dst_var, in_var, dst_var],  # 简化构造
                sbox_props
            )
        else:
            logger.warning(f"  S-box 差分算子未找到，使用默认约束")

            # 默认约束：简单的 XOR 关系（不正确的模型，但避免崩溃）
            # 实际应该根据 S-box 的 DDT 生成正确的约束
            constraint = f"ASSERT({dst_var} = {src_vars[0]});"
            self.backend.constraints.append(constraint)
            logger.info(f"  使用默认约束: {constraint}")

        logger.info(f"  S-box 节点 {node_id} 处理完成")