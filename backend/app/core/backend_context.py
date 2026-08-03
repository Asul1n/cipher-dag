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
        self.round_num: int = 1
        self.search_limit: int = 128

    def add_constraint(self, stmt: str):
        self.constraints.append(stmt)

    def add_weight(self, var_name: str):
        self.weights.append(var_name)