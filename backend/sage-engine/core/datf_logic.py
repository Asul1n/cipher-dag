from sage.all import *
from .algebra_engine import BooleanAlgebraEngine

class DATFContext:
    def __init__(self, variables, ring):
        self.ring = ring
        self.mode = "DATF"
        self.Q = []  # 存储 (alpha, expression) 关系集合
        self.alpha_pool = [v for v in ring.gens() if str(v).startswith('alpha')]
        self.alpha_idx = 0

    def apply_transitional_rule(self, poly):
        """实现论文中的 Transitional Rule: 引入新变量 alpha 替换复杂多项式"""
        if self.alpha_idx >= len(self.alpha_pool):
            raise RuntimeError("Alpha variables pool exhausted!")
        
        new_var = self.alpha_pool[self.alpha_idx]
        self.Q.append((new_var, poly))
        self.alpha_idx += 1
        return new_var

class DATFAnalyzer:
    def __init__(self, nodes, variables):
        self.nodes = nodes
        # 预留足够的 alpha 过渡变量
        self.var_names = variables + [f'alpha_{i}' for i in range(1000)]
        self.ring = BooleanPolynomialRing(len(self.var_names), self.var_names)
        self.ctx = DATFContext(variables, self.ring)
        self.results = {} # 存储节点 ID 到 Sage 多项式的映射

    def analyze(self, topo_order):
        """按照拓扑排序执行自动化分析 (Algorithm 2)"""
        for node_id in topo_order:
            node = self.nodes[node_id]
            # 获取输入节点的计算结果
            inputs = [self.results[src_id] for src_id in node['inputNames'] if src_id in self.results]
            
            # 处理变量节点
            if node['type'] in ['plain-var', 'key-var']:
                self.results[node_id] = self.ring(node['name'])
                continue
                
            # 调用引擎计算
            res = BooleanAlgebraEngine.evaluate(node['type'], inputs, node.get('props', {}), self.ctx)
            self.results[node_id] = res
            
        return self.results, self.ctx.Q