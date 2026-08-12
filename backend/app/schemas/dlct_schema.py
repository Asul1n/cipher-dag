"""
DLCT (Double Linear Characteristics Table) Analysis Schema Definitions

该模块定义了 DLCT 分析的请求和响应模型，用于支持密码算法的线性分析。
"""

from pydantic import BaseModel, Field, field_validator
from typing import Dict, Any, Optional, List
from enum import Enum
import uuid


class SBoxDef(BaseModel):
    """结构化输入中的单个 S 盒定义。"""
    inputSize: int = Field(4, ge=1, le=20, description="S盒输入位宽")
    outputSize: int = Field(4, ge=1, le=20, description="S盒输出位宽")
    table: List[int] = Field(..., description="S盒查表（2^inputSize 项）")

    @field_validator("table")
    @classmethod
    def validate_table_length(cls, v: List[int], info):
        input_size = info.data.get("inputSize")
        if input_size is not None and len(v) != (1 << input_size):
            raise ValueError(
                f"S-box table length {len(v)} does not match 2^{input_size}={1 << input_size}"
            )
        return v


class LinearLayerConfig(BaseModel):
    """结构化输入中的线性层定义。"""
    type: str = Field("none", description="none | matrix | permutation | xor_rotations")
    matrix: Optional[List[List[int]]] = Field(None, description="GF(2) 矩阵，matrix[i][j] 表示输出位 i 依赖输入位 j")
    permTable: Optional[List[int]] = Field(None, description="置换表")
    rotations: Optional[List[int]] = Field(None, description="xor_rotations 的旋转量列表，L(B)=⊕ rotate(B, r)")
    bitwidth: int = Field(32, ge=1, le=64, description="线性层位宽")


class ARXOp(BaseModel):
    """ARX 操作序列中的单个操作。"""
    op: str = Field(..., description="modadd | rotate | xor")
    inputs: List[str] = Field(default_factory=list, description="操作输入变量名（modadd/xor 用）")
    input: Optional[str] = Field(None, description="单输入变量名（rotate 用）")
    output: str = Field(..., description="操作输出变量名")
    shift: Optional[int] = Field(None, description="rotate 的位移量")
    direction: Optional[str] = Field("left", description="rotate 方向：left | right")


class ARXMacro(BaseModel):
    """ARX 宏定义：可复用的子结构（如 ChaCha quarter round）。

    宏使用参数名 + 内部临时变量描述一组操作，可被多次绑定到不同变量。
    """
    params: List[str] = Field(..., description="宏参数变量名")
    ops: List[ARXOp] = Field(..., description="使用参数名和内部临时变量的操作序列")
    results: Dict[str, str] = Field(..., description="参数名 -> 最终值所在变量名")


class ARXApplication(BaseModel):
    """宏应用：把宏绑定到具体变量。"""
    macro: str = Field(..., description="宏名")
    bind: Dict[str, str] = Field(..., description="参数名 -> 具体变量名（就地更新）")


class ARXConfig(BaseModel):
    """ARX 结构的完整定义。

    ops 与 macros+applications 二选一（或并存，直接操作在前、宏展开在后）。
    """
    bitwidth: int = Field(32, ge=1, le=64, description="每个变量的位宽（统一位宽）")
    inputs: List[str] = Field(..., description="输入变量名列表")
    outputs: List[str] = Field(..., description="输出变量名列表")
    ops: List[ARXOp] = Field(default_factory=list, description="直接操作序列")
    macros: Optional[Dict[str, ARXMacro]] = Field(None, description="宏定义表")
    applications: Optional[List[ARXApplication]] = Field(None, description="宏应用列表")


class StructuredConfig(BaseModel):
    """结构化参数输入（与 roundFunction 二选一）。"""
    structure: str = Field("spn", description="sbox | spn | arx | feistel")
    sboxes: Optional[List[SBoxDef]] = Field(None, description="S盒层（sbox/spn 结构）")
    linearLayer: Optional[LinearLayerConfig] = Field(None, description="线性层（spn 结构）")
    arx: Optional[ARXConfig] = Field(None, description="ARX 结构（arx 结构）")


class MethodSelection(BaseModel):
    """方法选择依据，用于教学展示。"""
    detectedStructure: str = Field(..., description="结构识别结果：sbox/spn/arx/feistel")
    recommendedMethod: str = Field(..., description="推荐方法：walsh/structural/arx/milp")
    reasoning: str = Field(..., description="推荐理由（人类可读）")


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
    ARX = "arx"                        # ARX 模加/实验估计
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
    structuredConfig: Optional[StructuredConfig] = Field(
        None,
        description="结构化参数输入，与 roundFunction 二选一"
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
    methodSelection: Optional[MethodSelection] = Field(
        None,
        description="方法选择依据（教学展示）"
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