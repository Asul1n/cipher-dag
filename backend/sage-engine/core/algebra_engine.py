from sage.all import *

class BooleanAlgebraEngine:
    """通用的布尔代数运算引擎，运行在 Sage 环境中"""
    _registry = {}

    @classmethod
    def register(cls, op_type):
        def wrapper(handler):
            cls._registry[op_type] = handler
            return handler
        return wrapper

    @classmethod
    def evaluate(cls, op_type, inputs, props, ctx):
        handler = cls._registry.get(op_type)
        if not handler:
            # 默认透传第一个输入，若无输入则返回 0
            return inputs[0] if inputs else ctx.ring(0)
        return handler(inputs, props, ctx)

@BooleanAlgebraEngine.register('xor')
def handle_xor(inputs, props, ctx):
    return sum(inputs)

@BooleanAlgebraEngine.register('and')
def handle_and(inputs, props, ctx):
    res = ctx.ring(1)
    for i in inputs:
        res *= i
    
    # 论文 Algorithm 2: 如果多项式太复杂，应用过渡规则
    # 这里的阈值可以根据实验调整，通常项数超过 2 就替换
    if ctx.mode == "DATF" and (len(res.monomials()) > 1 or res.degree() > 1):
        return ctx.apply_transitional_rule(res)
    return res

@BooleanAlgebraEngine.register('not')
def handle_not(inputs, props, ctx):
    return inputs[0] + ctx.ring(1)

@BooleanAlgebraEngine.register('constant')
def handle_constant(inputs, props, ctx):
    val = int(props.get('value', 0))
    return ctx.ring(val % 2)