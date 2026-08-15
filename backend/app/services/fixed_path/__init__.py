"""固定路径分析处理器注册表：按 (domain, engine) 分派。"""
from typing import Dict, Tuple, Type
from services.fixed_path.differential_stp import FixedDifferentialStpHandler


FIXED_HANDLERS: Dict[Tuple[str, str], Type] = {
    ('differential', 'stp'): FixedDifferentialStpHandler,
    # 扩展位（后续版本）：
    # ('linear', 'stp'): FixedLinearStpHandler,
    # ('differential', 'milp'): FixedDifferentialMilpHandler,
}


def run_fixed_path(payload: dict) -> dict:
    """按 (domain, engine) 分派固定路径处理器，返回统一结果 dict。"""
    domain = payload.get('domain', 'differential')
    engine = payload.get('solverConfig', {}).get('engine', 'stp')
    handler_cls = FIXED_HANDLERS.get((domain, engine))
    if handler_cls is None:
        raise ValueError(f"不支持的固定路径分析类型: domain={domain}, engine={engine}")
    return handler_cls(payload).handle()
