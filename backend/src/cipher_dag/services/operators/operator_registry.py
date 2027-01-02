from typing import Callable, Dict, List, Any, Optional
from functools import wraps
import warnings

class OperatorRegistry:
    """算子注册中心"""

    _HANDLERS: Dict[str, Callable] = {}
    _METADATA: Dict[str, Dict[str, Any]] = {}    # 存储算子元数据

    # --- 核心注册 ---

    @classmethod
    def register(cls, op_type: str, *, 
                 overwrite: bool = False,
                 description: str = "",
                 required_props: Optional[List[str]] = None,
                 min_srcs: int = 0,
                 namespace: Optional[str] = None):
        """
        装饰器：注册算子处理器。
        
        @param op_type:        算子类型标识（如 "xor", "modadd"）
        @param overwrite:      是否允许覆盖已有同名算子（默认 False，触发警告）
        @param description:    算子的人类可读描述
        @param required_props: 算子必须从 props 中读取的键名列表
        @param min_srcs:       算子要求的最少输入源数量
        @param namespace:      命名空间前缀（如 "dif", "cvc"），会自动拼接为 "namespace/op_type"
        """
        full_name = f"{namespace}/{op_type}" if namespace else op_type
        
        def decorator(func: Callable):
            # 1. 冲突检测
            if full_name in cls._HANDLERS and not overwrite:
                existing = cls._HANDLERS[full_name].__module__
                warnings.warn(
                    f"算子 '{full_name}' 已被模块 '{existing}' 注册，"
                    f"当前模块 '{func.__module__}' 的注册被忽略。",
                    RuntimeWarning, stacklevel=3
                )
                return func  # 不覆盖，直接返回原函数
            
            # 2. 记录元数据
            cls._METADATA[full_name] = {
                "description": description or func.__doc__ or "",
                "required_props": required_props or [],
                "min_srcs": min_srcs,
                "module": func.__module__,
                "func_name": func.__name__,
            }
            
            # 3. 注册处理器
            cls._HANDLERS[full_name] = func
            return func
        return decorator

    # --- 查询与调用 ---

    @classmethod
    def get_handler(cls, op_type: str, namespace: Optional[str] = None) -> Optional[Callable]:
        """获取算子处理器。支持自动拼接命名空间。"""
        full_name = f"{namespace}/{op_type}" if namespace else op_type
        return cls._HANDLERS.get(full_name)
    
    @classmethod
    def call(cls, op_type: str, backend: Any, dst: str, srcs: List[str], props: Dict,
             namespace: Optional[str] = None, strict: bool = True):
        """
        一键调用算子，自动做参数校验和错误包装。
        
        @param strict: 为 True 时，如果算子不存在或参数不足，抛出异常而非静默跳过。
        """
        full_name = f"{namespace}/{op_type}" if namespace else op_type
        handler = cls._HANDLERS.get(full_name)
        
        if handler is None:
            if strict:
                available = cls.list_names(namespace=namespace)
                raise KeyError(
                    f"算子 '{full_name}' 未注册。可用算子: {available}"
                )
            return None
        
        meta = cls._METADATA.get(full_name, {})
        
        # 参数校验
        if len(srcs) < meta.get("min_srcs", 0):
            raise ValueError(
                f"算子 '{full_name}' 要求至少 {meta['min_srcs']} 个输入源，"
                f"实际只提供了 {len(srcs)} 个: {srcs}"
            )
        
        missing_props = [p for p in meta.get("required_props", []) if p not in props]
        if missing_props:
            raise ValueError(
                f"算子 '{full_name}' 缺少必需的 props: {missing_props}"
            )
        
        # 执行
        return handler(backend, dst, srcs, props)
    
    # --- 发现与调试 ---
    
    @classmethod
    def list_names(cls, namespace: Optional[str] = None) -> List[str]:
        """列出所有已注册算子名。可过滤命名空间。"""
        if namespace is None:
            return sorted(cls._HANDLERS.keys())
        prefix = f"{namespace}/"
        return sorted([k for k in cls._HANDLERS.keys() if k.startswith(prefix)])
    
    @classmethod
    def get_metadata(cls, op_type: str, namespace: Optional[str] = None) -> Optional[Dict]:
        """获取算子元数据（描述、参数要求等）。"""
        full_name = f"{namespace}/{op_type}" if namespace else op_type
        return cls._METADATA.get(full_name)
    
    @classmethod
    def info(cls, namespace: Optional[str] = None) -> Dict[str, Dict]:
        """返回所有算子的完整信息字典，可用于前端下拉框或文档生成。"""
        if namespace is None:
            return dict(cls._METADATA)
        prefix = f"{namespace}/"
        return {k: v for k, v in cls._METADATA.items() if k.startswith(prefix)}
    
    # --- 运行时管理 ---
    
    @classmethod
    def unregister(cls, op_type: str, namespace: Optional[str] = None):
        """注销算子。用于测试隔离或热替换场景。"""
        full_name = f"{namespace}/{op_type}" if namespace else op_type
        cls._HANDLERS.pop(full_name, None)
        cls._METADATA.pop(full_name, None)
    
    @classmethod
    def clear(cls):
        """清空所有注册（主要用于单元测试的 setUp/tearDown）。"""
        cls._HANDLERS.clear()
        cls._METADATA.clear()
    
    @classmethod
    def is_registered(cls, op_type: str, namespace: Optional[str] = None) -> bool:
        return cls.get_handler(op_type, namespace=namespace) is not None