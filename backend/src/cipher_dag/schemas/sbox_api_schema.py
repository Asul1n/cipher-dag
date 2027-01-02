"""
S-box API 请求和响应模型
"""
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional


class SBoxAnalyzeRequest(BaseModel):
    """S盒分析请求"""
    table: List[int] = Field(..., description="S盒置换表")
    bitwidth: Optional[int] = Field(None, description="位宽（可选，自动推断）")


class SBoxAnalyzeResponse(BaseModel):
    """S盒分析响应"""
    nonlinearity: int = Field(..., description="非线性度")
    differential_uniformity: int = Field(..., description="差分均匀度")
    ddt: List[List[int]] = Field(..., description="差分分布表")
    lat: List[List[int]] = Field(..., description="线性逼近表")


class PresetInfo(BaseModel):
    """预设信息"""
    name: str
    bitwidth: int
    description: str
    nonlinearity: Optional[int] = None
    differential_uniformity: Optional[int] = None


class PresetListResponse(BaseModel):
    """预设列表响应"""
    presets: Dict[str, PresetInfo]


class PresetDetailResponse(BaseModel):
    """预设详情响应"""
    name: str
    bitwidth: int
    table: List[int]
    description: str
    analysis: SBoxAnalyzeResponse