from typing import List, Dict, Set
import re

class VariableManager:
    """
    负责管理前端输入的变量（x, k）以及算法中间变量（alpha）。
    该组件运行在 app 侧，确保分发给 sage-engine 的变量索引一致。
    """
    
    def __init__(self):
        self.input_vars: List[str] = []  # 显式输入的变量，如 x0, x1
        self.key_vars: List[str] = []    # 密钥变量，如 k0, k1
        self.alpha_prefix = "alpha"      # DATF 算法的中间过渡变量前缀

    def extract_variables(self, nodes: List[Dict]) -> List[str]:
        """
        从前端传来的节点列表中提取所有原始变量名。
        """
        found_inputs = set()
        found_keys = set()

        for node in nodes:
            node_type = node.type
            node_name = node.name
            
            if node_type == "plain-var":  # 明文输入节点
                found_inputs.add(node_name)
            elif node_type == "key-var":   # 密钥输入节点
                found_keys.add(node_name)

        # 排序以保证每次生成的多项式环变量顺序一致
        self.input_vars = sorted(list(found_inputs), key=self._natural_sort_key)
        self.key_vars = sorted(list(found_keys), key=self._natural_sort_key)
        
        # 返回基础变量池：明文变量 + 密钥变量
        return self.input_vars + self.key_vars

    def generate_full_ring_vars(self, base_vars: List[str], alpha_count: int = 500) -> List[str]:
        """
        生成完整的 SageMath 多项式环变量列表。
        按照 [明文, 密钥, alpha] 的顺序排列。
        """
        alphas = [f"{self.alpha_prefix}{i}" for i in range(alpha_count)]
        return base_vars + alphas

    def _natural_sort_key(self, s: str):
        """实现自然排序，确保 x10 在 x2 后面"""
        return [int(text) if text.isdigit() else text.lower()
                for text in re.split('([0-9]+)', s)]

    @staticmethod
    def map_nodes_to_indices(nodes: List[Dict], var_list: List[str]) -> List[Dict]:
        """
        将节点中的变量名转换为变量池中的索引，减少 sage-engine 的解析压力。
        """
        var_map = {name: i for i, name in enumerate(var_list)}
        for node in nodes:
            if "name" in node and node["name"] in var_map:
                node["var_idx"] = var_map[node["name"]]
        return nodes