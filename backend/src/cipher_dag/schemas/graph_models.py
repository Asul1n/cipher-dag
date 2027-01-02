from pydantic import BaseModel, Field, model_validator
from typing import List, Dict, Any, Optional, Union

# 1. 基础位置模型
class Position(BaseModel):
    x: float
    y: float

# 2. 端口模型 (对应 plainVar 的动态端口)
class GraphNodePorts(BaseModel):
    """描述节点的输入和输出端口"""
    inputs: List[str]
    outputs: List[str]

# 3. 灵活的属性模型 
# 密码分析中不同算子的 props 差异很大，建议定义几个通用字段，其余用 Dict 兼容
class NodeProps(BaseModel):
    bitwidth: Optional[int] = 32
    name: Optional[str] = None
    value: Optional[str] = None  # 针对 constant
    direction: Optional[str] = None  # 针对 rotate
    offset: Optional[int] = None
    mode: Optional[str] = None  # 'input' 或 'output'
    
    # 允许额外的业务字段
    class Config:
        extra = "allow"

# 4. 节点模型
class GraphNode(BaseModel):
    """图结构中的单个节点"""
    id: str = Field(..., description="节点ID")
    name: str = Field(..., description="节点的名称，如 'X0', 'XOR1'")
    type: str = Field(..., description="节点类型")
    ports: GraphNodePorts = Field(..., description="节点的输入输出端口定义")
    props: NodeProps
    # 新增可选字段，用于接收拓扑解析
    inputNames: List[str] = Field(default_factory=list) 

    class Config:
        extra = "allow" # 允许额外的业务字

# 5. 连线模型
class GraphEdge(BaseModel):
    source: str = Field(..., description="源节点ID或端口ID")
    target: str = Field(..., description="目标节点ID或端口ID")
    bitwidth: Optional[int] = None # 后端校验位宽时使用


