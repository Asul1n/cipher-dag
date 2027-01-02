from abc import ABC, abstractmethod
from collections import deque, defaultdict
import re
from typing import List, Any, Dict, Optional
from loguru import logger

class BaseGraphParser(ABC):
    """
    抽象计算图解析基类
    使用模版方法模式定义了解析流程，子类只需实现具体的节点翻译逻辑。
    """
    def __init__(self, payload: Any):
        # ─── 防御性提取（兼容 Pydantic v1/v2 / dict）───
        self.payload = payload

        bp = self._extract(payload, 'basicParams', {})
        self.round_num = self._extract(bp, 'roundNum', 1)
        self.algorithm_name = self._extract(bp, 'algorithmName', 'Unknown')
        self.block_size = self._extract(bp, 'blockSize', 128)
        self.branch_num = self._extract(bp, 'branchNum', 4)

        if self.branch_num <= 0:
            raise ValueError(f"branchNum 必须 > 0, 当前为 {self.branch_num}")

        self.default_width = self.block_size // self.branch_num
        self.current_round = 1

        # 图池：默认 roundFunction，或 roundFunctions[]（末轮图追加到池尾）
        self.graph_payloads = self._collect_graph_payloads(payload)
        self.schedule = self._build_schedule(payload)
        self.graph_ctx = [self._build_graph_ctx(rf) for rf in self.graph_payloads]

        # 每图预计算 io/元数据（分支号 → 节点）
        # 注意：用 _compute_node_meta 而非 _build_node_meta —— 后者是 Stp 子类
        # 现有的无参方法名（Task 4 才删除），基类 ctx 构建器必须改名避免冲突。
        for ctx in self.graph_ctx:
            self._compute_io(ctx)
            self._compute_node_meta(ctx)

        # 跨图结构一致性（设计文档 5.2 节）：全部分支数/宽度一致
        self._validate_graph_consistency()

        # 激活第 1 轮使用的图（子类 __init__ 依赖 self.nodes 等）
        self._activate_graph(self.schedule[0])

    @staticmethod
    def _extract(obj: Any, field: str, default: Any = None) -> Any:
        """兼容 Pydantic v1/v2 / dict / object"""
        if obj is None:
            return default
        if hasattr(obj, 'model_dump'):
            return obj.model_dump().get(field, default)
        if hasattr(obj, 'dict'):
            return obj.dict().get(field, default)
        if hasattr(obj, field):
            return getattr(obj, field)
        if isinstance(obj, dict):
            return obj.get(field, default)
        return default

    def _build_graph_ctx(self, rf: Any) -> Dict[str, Any]:
        """从前端 edges 数组构建独立图上下文。

        返回 {"nodes", "name_to_id", "adj", "reverse_adj", "in_degree", "order"}
        """
        nodes: Dict[str, Any] = {}
        name_to_id: Dict[str, str] = {}
        for n in self._extract(rf, 'nodes', []):
            raw_id = self._extract(n, 'id', None)
            if raw_id is None:
                continue
            str_id = str(raw_id)
            nodes[str_id] = n
            name = self._extract(n, 'name', str_id)
            name_to_id[str(name)] = str_id

        adj = defaultdict(list)
        reverse_adj = defaultdict(list)
        in_degree = {nid: 0 for nid in nodes}

        for edge in self._extract(rf, 'edges', []):
            src = str(self._extract(edge, 'source', ''))
            tgt = str(self._extract(edge, 'target', ''))
            src_id = src if src in nodes else name_to_id.get(src)
            tgt_id = tgt if tgt in nodes else name_to_id.get(tgt)
            if not src_id or not tgt_id:
                logger.warning(f"Edge 引用未知: '{src}' -> '{tgt}'")
                continue
            if src_id not in nodes or tgt_id not in nodes:
                logger.warning(f"Edge 引用不在节点池中的 ID: {src_id} -> {tgt_id}")
                continue
            adj[src_id].append(tgt_id)
            reverse_adj[tgt_id].append(src_id)
            in_degree[tgt_id] += 1

        ctx = {
            'nodes': nodes,
            'name_to_id': name_to_id,
            'adj': adj,
            'reverse_adj': reverse_adj,
            'in_degree': in_degree,
        }
        ctx['order'] = self._topo_sort(ctx)
        return ctx

    def get_node_inputs(self, node_id: str) -> List[str]:
        """
        返回指向 node_id 的所有前驱节点 id。
        不再读 node.inputNames（前端 JSON 没有这个字段）。
        """
        return list(self.reverse_adj.get(node_id, []))

    def _topo_sort(self, ctx: Dict[str, Any]) -> List[str]:
        local_in_degree = ctx['in_degree'].copy()
        queue = deque([nid for nid, deg in local_in_degree.items() if deg == 0])
        order: List[str] = []
        while queue:
            u = queue.popleft()
            order.append(u)
            for v in ctx['adj'][u]:
                local_in_degree[v] -= 1
                if local_in_degree[v] == 0:
                    queue.append(v)
        if len(order) != len(ctx['nodes']):
            remaining = set(ctx['nodes'].keys()) - set(order)
            raise RuntimeError(f"图中存在环，剩余节点: {remaining}")
        return order

    def get_topological_order(self) -> List[str]:
        """返回当前激活图的拓扑序（图池构建时已缓存）"""
        return self._active_order

    def _collect_graph_payloads(self, payload: Any) -> List[Any]:
        rf = self._extract(payload, 'roundFunction', {})
        round_functions = self._extract(payload, 'roundFunctions', None)
        is_last_diff = bool(self._extract(payload, 'isLastRoundDifferent', False))
        last_round = self._extract(payload, 'lastRoundFunction', None)
        pool = list(round_functions) if round_functions else [rf]
        if is_last_diff and last_round is not None:
            pool.append(last_round)  # 末轮图固定在池尾
        return pool

    def _build_schedule(self, payload: Any) -> List[int]:
        round_functions = self._extract(payload, 'roundFunctions', None)
        round_cycle = self._extract(payload, 'roundCycle', None) or [0]
        is_last_diff = bool(self._extract(payload, 'isLastRoundDifferent', False))
        pool_len = len(round_functions) if round_functions else 1
        schedule: List[int] = []
        for r in range(1, self.round_num + 1):
            if is_last_diff and r == self.round_num:
                schedule.append(pool_len)          # 末轮图在池尾
            elif round_functions:
                schedule.append(round_cycle[(r - 1) % len(round_cycle)])
            else:
                schedule.append(0)
        return schedule

    def _compute_io(self, ctx: Dict[str, Any]) -> None:
        """给 ctx 计算 input/output 索引与分支映射。

        ctx['input_idx']: node_id -> 分支号；ctx['input_nodes']: 分支号 -> node_id
        （output 同理）。分支号 = 输入/输出 plain-var 按名称数字排序后的序号。
        """
        ctx['input_idx'] = {}
        ctx['output_idx'] = {}
        ctx['input_nodes'] = {}
        ctx['output_nodes'] = {}

        def sort_key(nid: str) -> tuple:
            name = self._extract(ctx['nodes'][nid], 'name', nid)
            m = re.search(r'(\d+)', str(name))
            if m:
                return (0, int(m.group(1)), nid)
            return (1, 0, nid)

        inputs, outputs = [], []
        for nid in ctx['nodes']:
            if self._extract(ctx['nodes'][nid], 'type', '') != 'plain-var':
                continue
            if ctx['in_degree'].get(nid, 0) == 0:
                inputs.append(nid)
            elif len(ctx['adj'].get(nid, [])) == 0:
                outputs.append(nid)

        for idx, nid in enumerate(sorted(inputs, key=sort_key), 1):
            ctx['input_idx'][nid] = idx
            ctx['input_nodes'][idx] = nid
        for idx, nid in enumerate(sorted(outputs, key=sort_key), 1):
            ctx['output_idx'][nid] = idx
            ctx['output_nodes'][idx] = nid

    def _compute_node_meta(self, ctx: Dict[str, Any]) -> None:
        """给 ctx 构建 node_meta：{node_id: {'role':..., 'idx':..., 'type':...}}"""
        ctx['node_meta'] = {}
        for nid in ctx['order']:
            ntype = self._extract(ctx['nodes'][nid], 'type', '')
            meta: Dict[str, Any] = {'type': ntype, 'id': nid}
            if ntype == 'key-var':
                meta['role'] = 'key'
            elif nid in ctx['input_idx']:
                meta['role'] = 'input'
                meta['idx'] = ctx['input_idx'][nid]
            elif nid in ctx['output_idx']:
                meta['role'] = 'output'
                meta['idx'] = ctx['output_idx'][nid]
            else:
                meta['role'] = 'intermediate'
            ctx['node_meta'][nid] = meta

    def _validate_graph_consistency(self) -> None:
        """所有轮函数图输入/输出分支数必须 = branchNum，分支宽度一致。"""
        if len(self.graph_ctx) <= 1:
            return
        ref_in = len(self.graph_ctx[0]['input_nodes'])
        ref_out = len(self.graph_ctx[0]['output_nodes'])
        ref_bw = self._graph_branch_width(self.graph_ctx[0])
        for i, ctx in enumerate(self.graph_ctx[1:], start=1):
            if len(ctx['input_nodes']) != ref_in or len(ctx['output_nodes']) != ref_out:
                raise ValueError(
                    f"轮函数图 {i} 分支数与第 0 图不一致: "
                    f"{len(ctx['input_nodes'])}进/{len(ctx['output_nodes'])}出 vs "
                    f"{ref_in}进/{ref_out}出（branchNum={self.branch_num}）")
            bw = self._graph_branch_width(ctx)
            if bw != ref_bw:
                raise ValueError(f"轮函数图 {i} 分支宽度 {bw} 与第 0 图 {ref_bw} 不一致")

    def _graph_branch_width(self, ctx: Dict[str, Any]) -> Optional[int]:
        """图分支宽度：取输入 plain-var 的 bitwidth（兼容 dict 与 Pydantic 模型节点）"""
        widths = set()
        for b in sorted(ctx['input_nodes']):
            nid = ctx['input_nodes'][b]
            props = self._extract(ctx['nodes'][nid], 'props', {})
            if hasattr(props, 'model_dump'):
                props = props.model_dump()
            widths.add(int(props.get('bitwidth', self.default_width)))
        return next(iter(widths)) if widths else self.default_width

    def _activate_graph(self, gi: int) -> None:
        """切换到图池第 gi 张图（指针切换，无重建）"""
        ctx = self.graph_ctx[gi]
        self.nodes = ctx['nodes']
        self.name_to_id = ctx['name_to_id']
        self.adj = ctx['adj']
        self.reverse_adj = ctx['reverse_adj']
        self.in_degree = ctx['in_degree']
        self._active_order = ctx['order']
        self._active_ctx = ctx
        self._input_idx = ctx['input_idx']
        self._output_idx = ctx['output_idx']
        self._node_meta = ctx['node_meta']

    def get_var(self, node_id: str, round_idx: int, ctx: Optional[Dict[str, Any]] = None) -> Optional[str]:
        """统一变量名生成：input{idx}_r{r} / output{idx}_r{r} / v_{type}_{sanitized}_r{r}

        ctx 缺省用当前激活图；跨图查询时显式传目标图上下文。
        """
        target = ctx if ctx is not None else self._active_ctx
        meta = target.get('node_meta', {}).get(node_id)
        if not meta:
            return None
        role = meta.get('role')
        if role == 'key':
            return None
        elif role == 'input':
            return f"input{meta['idx']}_r{round_idx}"
        elif role == 'output':
            return f"output{meta['idx']}_r{round_idx}"
        sanitized = str(node_id).replace('-', '_')
        return f"v_{meta['type']}_{sanitized}_r{round_idx}"

    def parse(self):
        for r in range(1, self.round_num + 1):
            self.current_round = r
            self._activate_graph(self.schedule[r - 1])
            self.before_parse()
            for node_id in self._active_order:
                node = self.nodes[node_id]
                n_type = self._extract(node, 'type', 'unknown')
                n_props = self._extract(node, 'props', {})
                if hasattr(n_props, 'model_dump'):
                    n_props = n_props.model_dump()
                elif hasattr(n_props, 'dict'):
                    n_props = n_props.dict()
                inputs = self.get_node_inputs(node_id)
                self.emit_node(node_id, n_type, inputs, n_props)
            self.round_completed(r)
            if r < self.round_num:
                self.link_rounds(r)
        return self.after_parse(self._active_order)
    
    # ─── 抽象钩子 ───

    @abstractmethod
    def before_parse(self):
        """子类初始化本轮环境"""
        pass

    @abstractmethod
    def emit_node(self, node_id: str, node_type: str, inputs: List[str], props: Dict):
        """子类翻译单个节点"""
        pass

    @abstractmethod
    def after_parse(self, order: List[str]) -> Any:
        """子类全局收尾（只调用一次）"""
        pass

    def round_completed(self, r: int):
        """每轮节点发射完毕后回调（默认无操作）。子类可覆盖做轮级收尾。"""
        pass

    def link_vars_by_branch(self, out_r: int, in_r: int) -> List[tuple]:
        """跨图按分支配对第 out_r 轮输出与第 in_r 轮输入变量名。

        命名不变量：output{b}_r{out_r} -> input{b}_r{in_r}，分支号 b 与
        每图 io 索引一致（名称数字排序），保证不同图之间按相同分支对接。
        """
        cur = self.graph_ctx[self.schedule[out_r - 1]]
        nxt = self.graph_ctx[self.schedule[in_r - 1]]
        pairs: List[tuple] = []
        for b in range(1, self.branch_num + 1):
            out_nid = cur.get('output_nodes', {}).get(b)
            in_nid = nxt.get('input_nodes', {}).get(b)
            if not out_nid or not in_nid:
                logger.warning(f"轮间连接失败: 分支 {b} 缺 input/output 节点")
                continue
            pairs.append((f"output{b}_r{out_r}", f"input{b}_r{in_r}"))
        return pairs

    def link_rounds(self, r: int):
        """默认轮间连接：ASSERT(input{b}_r{r+1} = output{b}_r{r})，供 STP 后端复用"""
        for ov, iv in self.link_vars_by_branch(r, r + 1):
            self.backend.constraints.append(f"ASSERT({iv} = {ov});")


