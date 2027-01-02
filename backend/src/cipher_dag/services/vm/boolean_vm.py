from .base_vm import BaseVariableManager
from typing import List, Dict, Any

class BooleanVariableManager(BaseVariableManager):
    def build_variable_pool(self, nodes: List[Any], alpha_count: int = 500):
        found_inputs = set()
        found_keys = set()

        for node in nodes:
            if node.type == "plain-var":
                found_inputs.add(node.name)
            elif node.type == "key-var":
                found_keys.add(node.name)

        # 1. 排序基础变量
        sorted_inputs = sorted(list(found_inputs), key=self._natural_sort_key)
        sorted_keys = sorted(list(found_keys), key=self._natural_sort_key)
        
        # 2. 生成完整的变量池 [x0, x1, k0, alpha0, ...]
        base_vars = sorted_inputs + sorted_keys
        alphas = [f"alpha{i}" for i in range(alpha_count)]
        self.vars = base_vars + alphas
        
        # 3. 建立映射表 (NodeName -> Index)
        self.node_to_idx = {name: i for i, name in enumerate(self.vars)}
        
        return self.vars