from pydantic import BaseModel, Field
from dataclasses import dataclass
from typing import List, Dict, Any, Optional, Union, Generic, TypeVar
from enum import Enum
from datetime import datetime
import uuid

class SearchMode(Enum):
    SINGLE = "single"      # 快速验证：找一个可行解
    ALL_SAT = "all_sat"    # 路径枚举：找所有满足条件的解
    OPTIMAL = "optimal"    # 最优搜索：寻找最小权重特征

@dataclass
class SearchConfig:
    mode: SearchMode
    params: Dict[str, Any]

class AnalysisDomain(str, Enum):
    """一级分类：分析领域"""
    DIFFERENTIAL = "differential"
    LINEAR = "linear"
    ALGEBRAIC = "algebraic"
    INTEGRAL = "integral"
    SIDE_CHANNEL = "side_channel"

class AnalysisTaskType(str, Enum):
    """二级分类：具体任务/搜索模式"""
    # 差分领域下的子模式
    DIFF_AUTO_SEARCH = "diff_auto_search"      # 自动化搜索
    DIFF_IMPOSSIBLE = "diff_impossible"        # 不可能差分
    DIFF_FIXED_PATH = "diff_fixed_path"        # 固定路径验证

    # 线性领域下的子模式
    LINEAR_AUTO_SEARCH = "linear_auto_search"  # 线性特征搜索
    LINEAR_ZERO_CORRELATION = "linear_zero_correlation"  # 零相关线性
    LINEAR_FIXED_PATH = "linear_fixed_path"      # 固定路径线性验证

    # 代数领域下的子模式
    ALG_BOOLEAN_SOLVE = "alg_boolean_solve"    # 布尔方程求解
    ALG_BIAS_COMPUTE = "alg_bias_compute"      # 偏差计算 (DATF)

    # 积分领域（Phase 2）
    INTEGRAL_ANALYZE = "integral_analyze"      # 积分分析

    # 通用模式
    FULL_SEARCH = "full_search"                # 全搜索模式

# --- 模式产物定义 ---

class SearchResultTrail(BaseModel):
    """搜索模式下的路径细节"""
    round_index: int
    input_pattern: str
    output_pattern: str
    probability: Optional[float] = None

class SearchModeResult(BaseModel):
    """搜索类任务的产物 (如不可能差分、全搜索)"""
    found_paths: List[List[SearchResultTrail]]
    total_count: int
    is_exhausted: bool = Field(..., description="是否完成全空间搜索")

class SolverCodeResult(BaseModel):
    """代码生成类任务的产物 (如 CVC/STP/Sage 代码)"""
    code_content: str
    target_engine: str  # "cvc4", "stp", "sage", "gurobi"
    node_to_symbol: Dict[str, str]

class AnalysisResponse(BaseModel):
    # 基础信息：每个任务都有
    job_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    status: str = Field("success", pattern="^(success|error|running)$")
    
    # 路由信息：决定前端如何渲染
    domain: str  # "differential", "linear", "algebraic"
    task_type: str  # "auto_search", "code_gen", "verification"
    
    # 核心数据：使用多态载荷（见下文）
    data: Optional[Any] = None 
    
    # 性能监控
    execution_ms: float
    timestamp: datetime = Field(default_factory=datetime.now)

class TaskStatus(str, Enum):
    """任务执行状态：侧重于系统层面"""
    SUCCESS = "success"     # 流程正常结束
    ERROR = "error"         # 代码崩溃或逻辑异常
    RUNNING = "running"     # 异步处理中（为以后接入 Celery 留余地）

class SolveStatus(str, Enum):
    """求解结果状态：侧重于数学层面"""
    SAT = "sat"             # 找到可行差分路径 (Invalid. in STP)
    UNSAT = "unsat"         # 证明不存在该差分路径 (Valid. in STP)
    TIMEOUT = "timeout"     # 搜索空间太大，求解超时
    UNKNOWN = "unknown"     # 求解器异常中断

class UniversalAnalysisResponse(BaseModel):
    """
    终极通用响应模型：已修复正则匹配导致的校验错误
    """
    # 基础元数据
    task_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = Field(default_factory=datetime.now)
    execution_time: float = Field(..., description="后端执行耗时(ms)")

    # 状态路由：改为 Enum 避免字符串正则匹配失败
    status: TaskStatus = Field(TaskStatus.SUCCESS)
    domain: AnalysisDomain
    task_type: AnalysisTaskType
    
    # 核心数据载荷
    # 建议将 data 定义为 Dict 或具体的模型，以便前端解析
    data: Optional[Dict[str, Any]] = Field(
        default=None, 
        description="包含 solve_status, solutions, cvc_code 等内容"
    )
    
    message: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        # 允许枚举类自动序列化为字符串
        use_enum_values = True

class IntegralConfig(BaseModel):
    """积分分析配置"""
    active_positions: List[int] = Field(..., description="ACTIVE 状态的比特位置")
    constant_positions: List[int] = Field(default_factory=list, description="CONSTANT 状态的比特位置")
    propagation_rounds: int = Field(..., description="传播轮数")