# app/services/analyzer/AnfOperatorRegistry.py
from typing import List, Dict, Any, Callable

# 处理器现在返回的是一个描述操作的字典
AnfHandler = Callable[[List[str], Dict[str, Any]], Dict[str, Any]]

class AnfOperatorRegistry:
    _registry: Dict[str, AnfHandler] = {}

    @classmethod
    def register(cls, operator_type: str):
        def wrapper(handler: AnfHandler):
            cls._registry[operator_type] = handler
            return handler
        return wrapper

    @classmethod
    def get_handler(cls, operator_type: str) -> AnfHandler:
        # 默认透传第一个输入
        return cls._registry.get(operator_type, lambda inputs, props: {"op": "pass", "inputs": inputs})

@AnfOperatorRegistry.register('xor')
def handle_xor(inputs, props):
    return {"op": "xor", "inputs": inputs}

@AnfOperatorRegistry.register('and')
def handle_and(inputs, props):
    return {"op": "and", "inputs": inputs}

@AnfOperatorRegistry.register('not')
def handle_not(inputs, props):
    return {"op": "not", "inputs": inputs}

@AnfOperatorRegistry.register('constant')
def handle_constant(inputs, props):
    return {"op": "constant", "value": int(props.get('value', 0)) % 2}

@AnfOperatorRegistry.register('plain-var')
@AnfOperatorRegistry.register('key-var')
def handle_variable(inputs, props):
    # 使用 VariableManager 分配的索引
    return {"op": "var", "idx": props.get('var_idx')}