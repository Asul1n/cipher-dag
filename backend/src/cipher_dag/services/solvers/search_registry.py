from typing import Callable, Dict, Any, Optional, List
from dataclasses import dataclass
import warnings


@dataclass
class SearchContext:
    """一次搜索的统一上下文（solver 模式与 pipeline 模式共用）。"""
    mode: str
    payload: dict
    cvc: Optional[str] = None
    analyzer_result: Optional[dict] = None
    solver: Any = None
    config: Any = None
    algorithm_name: str = ''
    branch_num: int = 4
    round_num: int = 1
    analysis_type: str = 'differential'


class SearchRegistry:
    """搜索模式注册中心（仿 OperatorRegistry）。

    - handler 签名：``handler(ctx: SearchContext) -> Any``
    - kind：'solver'（走分析器→cvc→求解器）或 'pipeline'（直接吃 payload，如 fixed）
    - metadata（description / params_schema / engine）经 info() 暴露给前端
    """

    _HANDLERS: Dict[str, Callable] = {}
    _METADATA: Dict[str, Dict[str, Any]] = {}
    _ALIASES: Dict[str, str] = {
        'best': 'optimal',   # 前端 best -> optimal
        'all': 'all_sat',    # 前端 all -> all_sat
        'auto': 'all_sat',   # 前端 auto -> all_sat
    }

    # --- 核心注册 ---

    @classmethod
    def register(cls, mode: str, *, kind: str = 'solver', description: str = '',
                 params_schema: Optional[dict] = None, engine: str = 'stp',
                 overwrite: bool = False):
        """装饰器：注册搜索模式 handler。"""
        def decorator(func: Callable):
            if mode in cls._HANDLERS and not overwrite:
                existing = cls._HANDLERS[mode].__module__
                warnings.warn(
                    f"搜索模式 '{mode}' 已被模块 '{existing}' 注册，当前模块 "
                    f"'{func.__module__}' 的注册被忽略。", RuntimeWarning, stacklevel=3)
                return func
            cls._METADATA[mode] = {
                'kind': kind,
                'description': description or func.__doc__ or '',
                'params_schema': params_schema or {},
                'engine': engine,
                'module': func.__module__,
                'func_name': func.__name__,
            }
            cls._HANDLERS[mode] = func
            return func
        return decorator

    # --- 查询与调用 ---

    @classmethod
    def canonical(cls, mode: str) -> str:
        """跟随别名返回规范模式名。"""
        return cls._ALIASES.get(mode, mode)

    @classmethod
    def resolve(cls, mode: str):
        """返回 (handler, metadata)；跟随别名。未知模式返回 (None, None)。"""
        canonical = cls.canonical(mode)
        return cls._HANDLERS.get(canonical), cls._METADATA.get(canonical)

    @classmethod
    def call(cls, mode: str, ctx: SearchContext):
        handler, _ = cls.resolve(mode)
        if handler is None:
            raise KeyError(
                f"搜索模式 '{mode}' 未注册。可用模式: {cls.list_names()}")
        return handler(ctx)

    @classmethod
    def is_registered(cls, mode: str) -> bool:
        return cls.resolve(mode)[0] is not None

    # --- 发现与调试 ---

    @classmethod
    def list_names(cls) -> List[str]:
        return sorted(cls._HANDLERS.keys())

    @classmethod
    def aliases(cls) -> Dict[str, str]:
        return dict(cls._ALIASES)

    @classmethod
    def info(cls) -> Dict[str, Dict]:
        return dict(cls._METADATA)

    # --- 运行时管理 ---

    @classmethod
    def unregister(cls, mode: str):
        cls._HANDLERS.pop(mode, None)
        cls._METADATA.pop(mode, None)

    @classmethod
    def clear(cls):
        cls._HANDLERS.clear()
        cls._METADATA.clear()


# --- 内建模式 handler ---

@SearchRegistry.register('single', description='单路径验证：找一个可行解')
def search_single(ctx: SearchContext):
    status, model = ctx.solver._call_stp(ctx.cvc)
    return [model] if model else []


@SearchRegistry.register('all_sat', description='全路径枚举：按权重升序枚举所有特征',
                         params_schema={'limit': 'int', 'max_weight': 'int'})
def search_all_sat(ctx: SearchContext):
    """按权重升序枚举所有特征（真正的"所有路径"）。

    - max_weight（用户权重阈值）生效：枚举只覆盖 0..max_weight 各权重层。
      此前该模式只读 limit，max_weight 被完全忽略，权重上界仅剩 CVC 里硬编码的
      search_limit(128)，于是返回任意路径（实测 Speck-32 4 轮返回权重 22~40），
      前端"最大概率"因此显示 2^-22 而非真正的 2^-5。
    - 升序枚举保证最优解在最前（不排序时会漏掉最优解）。
    """
    params = getattr(ctx.config, 'params', {}) or {}
    limit = int(params.get('limit', 10))
    max_w = int(params.get('max_weight', 0))
    return ctx.solver._run_all_sat(ctx.cvc, limit, max_w)


@SearchRegistry.register('optimal', description='最优权重搜索：寻找最小权重特征',
                         params_schema={'strategy': ['linear', 'binary'],
                                        'max_weight': 'int', 'step': 'int'})
def search_optimal(ctx: SearchContext):
    from loguru import logger
    params = getattr(ctx.config, 'params', {}) or {}
    strategy = params.get('strategy', 'linear')
    max_w = int(params.get('max_weight', 0))
    step = int(params.get('step', 1))
    if max_w <= 0:
        computed = ctx.solver._compute_max_weight(ctx.cvc)
        max_w = computed if computed > 0 else 128
        logger.info(f"未指定 max_weight，推导上界 max_w={max_w} (computed={computed})")
    if strategy == 'binary':
        return ctx.solver._run_optimal_search_binary(ctx.cvc, max_w)
    return ctx.solver._run_optimal_search(ctx.cvc, max_w, step)


@SearchRegistry.register('fixed', kind='pipeline', description='固定路径验证')
def search_fixed(ctx: SearchContext):
    from cipher_dag.services.fixed_path import run_fixed_path
    return run_fixed_path(ctx.payload)
