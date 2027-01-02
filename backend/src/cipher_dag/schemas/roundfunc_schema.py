"""
roundfunc API 请求和响应模型
"""
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class RoundFunctionNode(BaseModel):
    """规范图节点"""
    id: str = Field(..., description="节点 ID")
    name: str = Field(default="", description="显示名")
    type: str = Field(..., description="节点类型")
    x: float = Field(default=0, description="横坐标")
    y: float = Field(default=0, description="纵坐标")
    props: Dict[str, Any] = Field(default_factory=dict, description="业务数据")


class RoundFunctionEdge(BaseModel):
    """规范图边"""
    source: str = Field(..., description="源节点 ID")
    sourcePort: str = Field(default="out", description="源端口")
    target: str = Field(..., description="目标节点 ID")
    targetPort: str = Field(default="in", description="目标端口")


class RoundFunctionGraph(BaseModel):
    """规范轮函数图格式"""
    version: int = Field(default=1, description="格式版本")
    nodes: List[RoundFunctionNode] = Field(default_factory=list, description="节点列表")
    edges: List[RoundFunctionEdge] = Field(default_factory=list, description="边列表")

    @field_validator("version")
    @classmethod
    def _validate_version(cls, v: int) -> int:
        if v != 1:
            raise ValueError(f"不支持的格式版本: {v}（当前仅支持 1）")
        return v


class RoundFunctionEntry(BaseModel):
    """轮函数库条目"""
    id: str = Field(..., description="唯一标识")
    name: str = Field(..., description="名称（允许重复）")
    branch_num: int = Field(0, description="分支数")
    bitwidth: int = Field(0, description="比特数")
    tags: List[str] = Field(default_factory=list, description="标签")
    is_preset: bool = Field(False, description="是否内置预设")
    source: Literal["preset", "custom", "migrated"] = Field("custom", description="来源")
    graph: RoundFunctionGraph = Field(..., description="规范轮函数图")
    created_at: Optional[str] = Field(None, description="创建时间 ISO")
    updated_at: Optional[str] = Field(None, description="更新时间 ISO")


class RoundFunctionCreateRequest(BaseModel):
    """新建条目请求（不含 id/时间戳，后端生成）"""
    name: str = Field(..., min_length=1, max_length=100)
    branch_num: int = Field(0)
    bitwidth: int = Field(0)
    tags: List[str] = Field(default_factory=list)
    source: Literal["preset", "custom", "migrated"] = Field("custom")
    graph: RoundFunctionGraph


class RoundFunctionUpdateRequest(BaseModel):
    """更新条目请求（所有字段可选）"""
    name: Optional[str] = Field(None)
    branch_num: Optional[int] = Field(None)
    bitwidth: Optional[int] = Field(None)
    tags: Optional[List[str]] = Field(None)
    graph: Optional[RoundFunctionGraph] = Field(None)


class RoundFunctionListResponse(BaseModel):
    """列表响应"""
    entries: List[RoundFunctionEntry]


class RoundFunctionDetailResponse(BaseModel):
    """详情响应"""
    entry: RoundFunctionEntry


class RoundFunctionMigrateRequest(BaseModel):
    """批量迁入请求"""
    entries: List[Dict[str, Any]] = Field(..., description="旧快照转换后的条目载荷（含 graph）")


class RoundFunctionMigrateResponse(BaseModel):
    """批量迁入响应"""
    migrated_ids: List[str] = Field(default_factory=list)
    skipped: int = Field(0)
