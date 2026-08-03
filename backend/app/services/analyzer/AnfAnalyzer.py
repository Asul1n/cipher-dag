# app/services/analyzer/AnfAnalyzer.py
from typing import List, Dict, Any
from collections import deque, defaultdict
from ..vm.VariableManager import VariableManager
from .AnfOperatorRegistry import AnfOperatorRegistry

class AnfAnalyzer:
    def __init__(self, payload: Any):
        self.nodes = {n.id: n for n in payload.nodes}
        self.vm = VariableManager()
        self.in_degree = {n_id: 0 for n_id in self.nodes.keys()}
        self.adj = defaultdict(list)
        self._build_graph()

    def _build_graph(self):
        for node_id, node in self.nodes.items():
            for src_id in node.inputNames:
                if src_id in self.nodes:
                    self.adj[src_id].append(node_id)
                    self.in_degree[node_id] += 1

    def _get_topological_order(self) -> List[str]:
        queue = deque([node_id for node_id, deg in self.in_degree.items() if deg == 0])
        order = []
        while queue:
            u_id = queue.popleft()
            order.append(u_id)
            for v_id in self.adj[u_id]:
                self.in_degree[v_id] -= 1
                if self.in_degree[v_id] == 0:
                    queue.append(v_id)
        return order

    def generate_sage_task(self):
        """生成发送给 Redis 的任务描述包"""
        # 1. 变量预处理：提取 x, k 并预留 alpha
        base_vars = self.vm.extract_variables(list(self.nodes.values()))
        full_vars = self.vm.generate_full_ring_vars(base_vars)
        
        # 2. 为节点注入变量索引
        self.vm.map_nodes_to_indices(list(self.nodes.values()), full_vars)
        
        # 3. 按照计算顺序打包操作
        order = self._get_topological_order()
        instructions = []
        for n_id in order:
            node = self.nodes[n_id]
            handler = AnfOperatorRegistry.get_handler(node.type)

            props_data = node.props if isinstance(node.props, dict) else node.props.dict()

            instructions.append({
                "node_id": n_id,
                "instruction": handler(node.inputNames, props_data)
            })

        return {
            "variables": full_vars,
            "instructions": instructions,
            "target_node": order[-1] if order else None
        }