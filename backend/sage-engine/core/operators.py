# sage-engine/core/operators.py
from sage.all import *
from typing import Dict, Any, Callable

# 处理器签名: (指令数据, 已计算节点结果集, 布尔环对象)
SageOpHandler = Callable[[Dict[str, Any], Dict[str, Any], Any], Any]

class SageOperatorRegistry:
    _registry: Dict[str, SageOpHandler] = {}

    @classmethod
    def register(cls, op_type: str):
        def wrapper(handler: SageOpHandler):
            cls._registry[op_type] = handler
            return handler
        return wrapper

    @classmethod
    def get_handler(cls, op_type: str):
        return cls._registry.get(op_type)

# --- 注册具体算子 ---

@SageOperatorRegistry.register('var')
def handle_var(instr, results, R):
    # 通过 VariableManager 分配的索引直接获取变量
    return R.gens()[instr["idx"]]

@SageOperatorRegistry.register('xor')
def handle_xor(instr, results, R):
    return sum(results[inp_id] for inp_id in instr["inputs"])

@SageOperatorRegistry.register('and')
def handle_and(instr, results, R):
    res = R(1)
    for inp_id in instr["inputs"]:
        res *= results[inp_id]
    return res

@SageOperatorRegistry.register('not')
def handle_not(instr, results, R):
    return results[instr["inputs"][0]] + 1

@SageOperatorRegistry.register('constant')
def handle_const(instr, results, R):
    return R(instr["value"])