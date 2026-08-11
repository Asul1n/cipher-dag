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
        nodes_list = self._extract(rf, 'nodes', [])

        self.nodes: Dict[str, Any] = {}
        self.name_to_id: Dict[str, str] = {}  # name -> id 映射

        self.name_to_id: Dict[str, str] = {}  # name -> id 映射

        for n in nodes_list:
            raw_id = self._extract(n, 'id', None)
            if raw_id is None:
                continue
            str_id = str(raw_id)
            self.nodes[str_id] = n

            # 建立 name -> id 映射（edges 里用 name 引用）
            name = self._extract(n, 'name', str_id)
            self.name_to_id[str(name)] = str_id

        logger.info(f"GraphParser: 加载 {len(self.nodes)} 个节点")
        logger.info(f"GraphParser: name_to_id 映射={self.name_to_id}")
        if self.nodes:
            sample_key = list(self.nodes.keys())[0]
            sample_inputs = self._extract(self.nodes[sample_key], 'inputNames', [])
            logger.info(f"GraphParser: 示例节点 key={sample_key}, inputNames={sample_inputs}")

        # 图结构
        self.adj = defaultdict(list)          # id -> list of target ids
        self.reverse_adj = defaultdict(list)  # id -> list of source ids (前驱)
        self.in_degree = {nid: 0 for nid in self.nodes}

        self._build_graph(rf)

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

    def _build_graph(self, rf: Any):
        """
        从前端 edges 数组构建图。
        edges[i] = {"source": "X0", "target": "xor_1"}  （用 name，不是 id）
        """
        edges = self._extract(rf, 'edges', [])
        logger.info(f"GraphParser: 收到 {len(edges)} 条 edges")

        for edge in edges:
            src = str(self._extract(edge, 'source', ''))
            tgt = str(self._extract(edge, 'target', ''))

            # 优先按 id 查，否则按 name 映射到 id =====
            src_id = src if src in self.nodes else self.name_to_id.get(src)
            tgt_id = tgt if tgt in self.nodes else self.name_to_id.get(tgt)

            if not src_id or not tgt_id:
                logger.warning(f"Edge 引用未知: '{src}' -> '{tgt}' (name_to_id 有 {list(self.name_to_id.keys())})")
                continue

            if src_id not in self.nodes or tgt_id not in self.nodes:
                logger.warning(f"Edge 引用不在节点池中的 ID: {src_id} -> {tgt_id}")
                continue

            self.adj[src_id].append(tgt_id)
            self.reverse_adj[tgt_id].append(src_id)
            self.in_degree[tgt_id] += 1

        logger.info(f"GraphParser: 图构建完成")
        logger.info(f"GraphParser: in_degree={dict(self.in_degree)}")
        logger.info(f"GraphParser: adj={dict(self.adj)}")

    def get_node_inputs(self, node_id: str) -> List[str]:
        """
        返回指向 node_id 的所有前驱节点 id。
        不再读 node.inputNames（前端 JSON 没有这个字段）。
        """
        return list(self.reverse_adj.get(node_id, []))

    def get_topological_order(self) -> List[str]:
        local_in_degree = self.in_degree.copy()
        queue = deque([nid for nid, deg in local_in_degree.items() if deg == 0])
        order: List[str] = []

        logger.info(f"拓扑排序初始队列(入度=0): {list(queue)}")

        while queue:
            u = queue.popleft()
            order.append(u)
            for v in self.adj[u]:
                local_in_degree[v] -= 1
                if local_in_degree[v] == 0:
                    queue.append(v)

        if len(order) != len(self.nodes):
            remaining = set(self.nodes.keys()) - set(order)
            raise RuntimeError(f"图中存在环，剩余节点: {remaining}")

        logger.info(f"拓扑排序结果: {order}")
        return order

    def parse(self):
        order = self.get_topological_order()

        for r in range(1, self.round_num + 1):
            self.current_round = r
            self.before_parse()

            logger.info(f"--- 解析第 {r}/{self.round_num} 轮, order长度={len(order)} ---")

            for node_id in order:
                node = self.nodes[node_id]
                n_type = self._extract(node, 'type', 'unknown')
                n_props = self._extract(node, 'props', {})

                if hasattr(n_props, 'model_dump'):
                    n_props = n_props.model_dump()
                elif hasattr(n_props, 'dict'):
                    n_props = n_props.dict()

                inputs = self.get_node_inputs(node_id)

                logger.info(f"[R{r}] 节点 {node_id} type={n_type} inputs={inputs}")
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
    

