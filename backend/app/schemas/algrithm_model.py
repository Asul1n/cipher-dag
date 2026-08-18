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
    roundFunction: RoundFunctionGraph
    # 多轮函数调度（新增，可选）
    roundFunctions: Optional[List[RoundFunctionGraph]] = Field(None, description="多轮函数集（按 ID 轮函数库展开）")
    roundCycle: Optional[List[int]] = Field(None, description="周期索引：轮 i 用 roundFunctions[roundCycle[(i-1)%len]]")
    isLastRoundDifferent: bool = Field(False, description="标记最后一轮是否不同")
    lastRoundFunction: Optional[RoundFunctionGraph] = Field(None, description="如果最后一轮不同，则包含其结构")
    mode: str = Field(..., description="分析模式: 'auto', 'fixed', 'constraint'")
    modeParams: Optional[Dict[str, Any]] = Field({}, description="模式特定参数")

    @model_validator(mode='after')
    def normalize_graph_ids(self) -> 'CipherRequest':
        """核心清洗逻辑：将所有图（主/多轮/末轮）edges 中的逻辑名称替换为 UUID"""
        def _normalize(graph: RoundFunctionGraph) -> None:
            name_to_id = {}
            for node in graph.nodes:
                if node.type.startswith("cipher-"):
                    node.type = node.type.replace("cipher-", "")
                if node.name:
                    name_to_id[node.name] = node.id
                inputs = node.ports.inputs if hasattr(node.ports, 'inputs') else node.ports.get('inputs', [])
                outputs = node.ports.outputs if hasattr(node.ports, 'outputs') else node.ports.get('outputs', [])
                for port in inputs + outputs:
                    port_name = port if isinstance(port, str) else port.get('name')
                    if port_name and node.name:
                        name_to_id[f"{node.name}_{port_name}"] = node.id
            id_to_node = {node.id: node for node in graph.nodes}
            for node in graph.nodes:
                if not hasattr(node, 'inputNames') or node.inputNames is None:
                    node.inputNames = []
            for edge in graph.edges:
                src_id = name_to_id.get(edge.source, edge.source)
                tgt_id = name_to_id.get(edge.target, edge.target)
                edge.source = src_id
                edge.target = tgt_id
                target_node = id_to_node.get(tgt_id)
                if target_node and src_id not in target_node.inputNames:
                    target_node.inputNames.append(src_id)

        _normalize(self.roundFunction)
        if self.roundFunctions:
            for g in self.roundFunctions:
                _normalize(g)
        if self.lastRoundFunction:
            _normalize(self.lastRoundFunction)
        return self

    @model_validator(mode='after')
    def validate_round_schedule(self) -> 'CipherRequest':
        """轮调度字段规则（对应设计文档 5.1 节）"""
        if (self.roundFunctions is None) != (self.roundCycle is None):
            raise ValueError("roundFunctions 与 roundCycle 必须同时提供")
        if self.roundFunctions is not None:
            if len(self.roundFunctions) == 0:
                raise ValueError("roundFunctions 不能为空")
            if not self.roundCycle or any(i < 0 or i >= len(self.roundFunctions) for i in self.roundCycle):
                raise ValueError("roundCycle 索引越界")
        if self.isLastRoundDifferent and self.lastRoundFunction is None:
            raise ValueError("末轮不同时必须提供 lastRoundFunction")
        return self