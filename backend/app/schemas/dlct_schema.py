"""
DLCT (Double Linear Characteristics Table) Analysis Schema Definitions

该模块定义了 DLCT 分析的请求和响应模型，用于支持密码算法的线性分析。
"""

from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List
from enum import Enum
import uuid


class DLCTAnalysisScope(str, Enum):
    """分析范围枚举"""
    SBOX = "sbox"                      # S盒级别分析
    ROUND = "round"                    # 单轮分析
    MULTI_ROUND = "multi_round"        # 多轮分析


class DLCTComputationMethod(str, Enum):
    """计算方法枚举"""
    WALSH = "walsh"                    # Walsh 变换方法
    STRUCTURAL = "structural"          # 结构化方法
    MILP = "milp"                      # MILP 优化方法
    AUTO = "auto"                      # 自动选择最优方法


class DLCTAnalysisRequest(BaseModel):
    """
    DLCT 分析请求模型

    包含基本参数、轮函数配置和分析选项。
    """
    basicParams: Dict[str, Any] = Field(
        ...,
        description="算法基本参数，包含算法名称、轮数等"
    )
    roundFunction: Dict[str, Any] = Field(
        ...,
        description="轮函数图数据，包含节点和边的信息"
    )
    analysisScope: DLCTAnalysisScope = Field(
        DLCTAnalysisScope.ROUND,
        description="分析范围：sbox/round/multi_round"
    )
    computationMethod: DLCTComputationMethod = Field(
        DLCTComputationMethod.AUTO,
        description="计算方法：walsh/structural/milp/auto"
    )
    biasThreshold: Optional[float] = Field(
        0.1,
        ge=0.0,
        le=0.5,
        description="偏差阈值，用于筛选高偏差对，范围 [0.0, 0.5]"
    )
    maxResults: Optional[int] = Field(
        100,
        ge=1,
        le=1000,
        description="最大返回结果数量，范围 [1, 1000]"
    )
    specificQuery: Optional[Dict[str, int]] = Field(
        None,
        description="特定查询参数，用于查询特定的输入输出差分"
    )
    solverConfig: Optional[Dict[str, Any]] = Field(
        None,
        description="求解器配置，如超时时间、优化参数等"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "basicParams": {
                    "algorithmName": "SMS4",
                    "roundNum": 1,
                    "blockSize": 128
                },
                "roundFunction": {
                    "nodes": [
                        {"id": "x0", "type": "input"},
                        {"id": "x1", "type": "output"}
                    ],
                    "edges": [
                        {"from": "x0", "to": "x1", "label": "S"}
                    ]
                },
                "analysisScope": "round",
                "computationMethod": "auto",
                "biasThreshold": 0.1,
                "maxResults": 100
            }
        }


class DLCTValuePair(BaseModel):
    """
    高偏差对模型

    表示 DLCT 表中的高偏差输入输出对。
    """
    delta: int = Field(
        ...,
        description="输入差分（十进制表示）"
    )
    lambdaMask: int = Field(
        ...,
        description="输出线性掩码（十进制表示）"
    )
    deltaHex: str = Field(
        ...,
        description="输入差分（十六进制表示）"
    )
    lambdaHex: str = Field(
        ...,
        description="输出线性掩码（十六进制表示）"
    )
    dlctValue: float = Field(
        ...,
        description="DLCT 表项值"
    )
    normalizedBias: float = Field(
        ...,
        ge=0.0,
        le=0.5,
        description="归一化偏差值，范围 [0.0, 0.5]"
    )
    rank: int = Field(
        ...,
        ge=1,
        description="偏差排名，从 1 开始"
    )
    decomposition: Optional[Dict[str, Any]] = Field(
        None,
        description="分解信息，包含中间分析结果"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "delta": 5,
                "lambdaMask": 3,
                "deltaHex": "0x5",
                "lambdaHex": "0x3",
                "dlctValue": 0.125,
                "normalizedBias": 0.25,
                "rank": 1,
                "decomposition": {
                    "method": "walsh",
                    "rounds": [1, 2, 3]
                }
            }
        }


class DLCTAnalysisResponse(BaseModel):
    """
    DLCT 分析响应模型

    包含分析结果、高偏差对和元数据信息。
    """
    taskId: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        description="任务唯一标识符"
    )
    status: str = Field(
        "success",
        description="任务状态：success/error/running"
    )
    computationMethod: str = Field(
        ...,
        description="实际使用的计算方法"
    )
    analysisScope: str = Field(
        ...,
        description="分析范围"
    )
    executionTime: float = Field(
        ...,
        ge=0.0,
        description="执行时间（秒）"
    )
    dlctTable: Optional[List[List[float]]] = Field(
        None,
        description="完整的 DLCT 表（可选）"
    )
    highBiasPairs: List[DLCTValuePair] = Field(
        default_factory=list,
        description="高偏差对列表"
    )
    intermediateResults: Optional[Dict[str, Any]] = Field(
        None,
        description="中间结果，用于调试和验证"
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="元数据信息，包含算法名称、轮数等"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "taskId": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
                "status": "success",
                "computationMethod": "walsh",
                "analysisScope": "round",
                "executionTime": 1.234,
                "dlctTable": [
                    [0.5, 0.125, 0.0],
                    [0.125, 0.25, 0.125],
                    [0.0, 0.125, 0.5]
                ],
                "highBiasPairs": [
                    {
                        "delta": 0,
                        "lambdaMask": 0,
                        "deltaHex": "0x0",
                        "lambdaHex": "0x0",
                        "dlctValue": 0.5,
                        "normalizedBias": 0.5,
                        "rank": 1
                    }
                ],
                "metadata": {
                    "algorithmName": "SMS4",
                    "roundNum": 1,
                    "totalPairs": 256
                }
            }
        }