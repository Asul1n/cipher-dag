from abc import ABC, abstractmethod
from collections import deque, defaultdict
from typing import List, Any, Dict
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

        rf = self._extract(payload, 'roundFunction', {})

        # 图结构：构建独立上下文（单图模式 → 只有一张图）
        ctx = self._build_graph_ctx(rf)
        self.graph_ctx = [ctx]
        self.schedule = [0] * self.round_num
        self._active_order = ctx['order']
        self._active_ctx = ctx
        self.nodes = ctx['nodes']
        self.name_to_id = ctx['name_to_id']
        self.adj = ctx['adj']
        self.reverse_adj = ctx['reverse_adj']
        self.in_degree = ctx['in_degree']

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

    def _activate_graph(self, gi: int) -> None:
        """切换到图池第 gi 张图（Task 3 完整实现，当前为占位）"""
        raise NotImplementedError("Task 3 实现")

    def parse(self):
        order = self.get_topological_order()
        for r in range(1, self.round_num + 1):
            self.current_round = r
            self.before_parse()
            for node_id in order:
                node = self.nodes[node_id]
                n_type = self._extract(node, 'type', 'unknown')
                n_props = self._extract(node, 'props', {})
                if hasattr(n_props, 'model_dump'):
                    n_props = n_props.model_dump()
                elif hasattr(n_props, 'dict'):
                    n_props = n_props.dict()
                inputs = self.get_node_inputs(node_id)
                self.emit_node(node_id, n_type, inputs, n_props)
            if r < self.round_num:
                self.link_rounds(r)
        return self.after_parse(order)
    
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

    @abstractmethod
    def link_rounds(self, r: int):
        """
        轮间连接钩子。
        基类不再提供默认实现，因为不同分析模式（差分/线性/MILP）
        和不同命名规则下，连接逻辑完全不同。
        """
        pass
    

