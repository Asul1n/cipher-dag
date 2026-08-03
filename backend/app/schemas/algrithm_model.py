from pydantic import BaseModel, Field, model_validator
from typing import List, Dict, Any, Optional, Union
from .graph_models import GraphEdge, GraphNode

class BasicParams(BaseModel):
    """基础分析参数，包含算法的元数据"""
    algorithmName: str = Field(..., description="算法名称，如 'LEA'")
    blockSize: int = Field(..., description="分组大小，如 128 bit", ge=1)
    branchNum: int = Field(..., description="分支数量，如 4", ge=1)
    roundFunction: str = Field(..., description="轮函数的代数描述，如 'F(x) = ...'")
    roundNum: int = Field(..., description="分析的轮数", ge=1)
    note: str = Field("", description="算法注释")

class RoundFunctionGraph(BaseModel):
    """描述一轮函数内部的图结构"""
    nodes: List[GraphNode]
    edges: List[GraphEdge]

class CipherRequest(BaseModel):
    basicParams: BasicParams
    roundFunction: RoundFunctionGraph = Field(..., description="用于分析的主轮函数结构")
    isLastRoundDifferent: bool = Field(..., description="标记最后一轮是否不同")
    lastRoundFunction: Optional[RoundFunctionGraph] = Field(None, description="如果最后一轮不同，则包含其结构")
    mode: str = Field(..., description="分析模式: 'auto', 'fixed', 'constraint'")
    modeParams: Optional[Dict[str, Any]] = Field({}, description="模式特定参数")

    @model_validator(mode='after')
    def normalize_graph_ids(self) -> 'CipherRequest':
        """
        核心清洗逻辑：将 edges 中的逻辑名称全部替换为 UUID
        """
        # 1. 建立映射表 (类似原 Parser 中的逻辑)
        name_to_id = {}
        for node in self.roundFunction.nodes:
            # 兼容前端前缀：cipher-xor -> xor
            if node.type.startswith("cipher-"):
                node.type = node.type.replace("cipher-", "")

            if node.name:
                name_to_id[node.name] = node.id

            # 记录端口映射：NodeName_PortName -> NodeID
            # 前端格式如：XOR_1_out -> node_id_123
            inputs = node.ports.inputs if hasattr(node.ports, 'inputs') else node.ports.get('inputs', [])
            outputs = node.ports.outputs if hasattr(node.ports, 'outputs') else node.ports.get('outputs', [])
            
            for port in inputs + outputs:
                port_name = port if isinstance(port, str) else port.get('name')
                if port_name and node.name:
                    name_to_id[f"{node.name}_{port_name}"] = node.id

        # 核心转换：将 Edges 转换为节点的 inputNames (用于拓扑排序)
        # 初始化所有节点的 inputNames 为空列表
        id_to_node = {node.id: node for node in self.roundFunction.nodes}
        for node in self.roundFunction.nodes:
            if not hasattr(node, 'inputNames') or node.inputNames is None:
                node.inputNames = []

        for edge in self.roundFunction.edges:
            # 这里的 edge.source 和 edge.target 可能是 "XOR1_out" 这种字符串
            src_id = name_to_id.get(edge.source, edge.source)
            tgt_id = name_to_id.get(edge.target, edge.target)

            # 更新 Edge 对象（为了保持一致性）
            edge.source = src_id
            edge.target = tgt_id

            # 将来源 ID 注入到目标节点的输入列表中
            target_node = id_to_node.get(tgt_id)
            if target_node:
                if src_id not in target_node.inputNames:
                    target_node.inputNames.append(src_id)

        return self