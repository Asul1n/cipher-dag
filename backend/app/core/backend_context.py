from typing import List


class StpBackendContext:
    """
    算子运行时环境。
    算子只认识这个对象，不认识 Analyzer，也不认识 dif.py。
    """

    def __init__(self, config, vm):
        self.config = config
        self.vm = vm
        self.constraints: List[str] = []
        self.weights: List[str] = []
        self.weight_vars: List[str] = []  # 权重变量列表
        self.declarations: List[str] = []  # 变量声明列表
        self.declared_vars: set = set()  # 已声明的变量集合
        self.round_num: int = 1
        self.search_limit: int = 128

    def add_constraint(self, stmt: str):
        self.constraints.append(stmt)

    def add_weight(self, var_name: str):
        self.weights.append(var_name)

    def ensure_declaration(self, var_name: str, bitwidth: int):
        """
        确保变量已声明，如果未声明则添加声明
        """
        if var_name not in self.declared_vars:
            self.declarations.append(f"{var_name} : BITVECTOR({bitwidth});")
            self.declared_vars.add(var_name)