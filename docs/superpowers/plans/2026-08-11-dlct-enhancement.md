# DLCT 分析增强实现计划（P0）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为平台的 DLCT 分析补齐 P0 能力——结构化参数输入、SMS4 组合线性层、ARX 模加 DLCT，并内置 PRESENT/SMS4/SPECK32 演示预设，前端 DLCT 面板接线结果展示与结构化输入入口。

**Architecture:** 后端在现有 Walsh/Structural/MILP 三个 DLCT 计算机上，新增 `input_normalizer` 把「图形输入 / 结构化输入」双通道归一化为统一的 `NormalizedDLCTInput`；新增 `ARXDLCTComputer`（模加建模 + 实验估计）与 `modadd_dlct` 工具；`DLCTAnalyzer` 升级为结构驱动的方法选择并返回 `methodSelection`。前端增强现有 `DLCTModePanel`：接线孤儿结果组件、新增结构化输入卡片与演示预设下拉。

**Tech Stack:** Python 3.10 / FastAPI / Pydantic v2 / NumPy；Vue 3 / TypeScript / Pinia / Element Plus / ECharts。

**依据设计规范:** `docs/superpowers/specs/2026-08-11-dlct-enhancement-design.md`
**依据笔记:** `差分线性层分析.md`

---

## 测试运行方式

后端测试在 `/home/asuka/CryptoPlatform/backend` 下运行：

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/ -v
```

单个文件：`python -m pytest tests/unit/dlct/test_xxx.py -v`
单个用例：`python -m pytest tests/unit/dlct/test_xxx.py::TestClass::test_name -v`

> 注意：现有测试从项目根目录导入，如 `from backend.app.services.dlct...`（见 `tests/unit/dlct/test_structural_dlct_computer.py` 第 6 行）。**新增测试请沿用此导入风格**。运行测试需在仓库根目录 `CryptoPlatform` 或 `backend` 下都能跑通——两者都试一次，选择可用的。

前端类型检查（如需要）：`cd /home/asuka/CryptoPlatform/frontend && npx vue-tsc --noEmit`（可选，慢）。

---

## 文件结构总览

**后端（新增）：**
- `backend/app/services/dlct/input_normalizer.py` — 双通道归一化
- `backend/app/services/dlct/arx_dlct_computer.py` — ARX DLCT 计算机
- `backend/app/services/dlct/utils/modadd_dlct.py` — 模加 DLCT 工具
- `backend/app/services/dlct/presets.py` — 演示预设数据
- `backend/tests/unit/dlct/test_input_normalizer.py`
- `backend/tests/unit/dlct/test_modadd_dlct.py`
- `backend/tests/unit/dlct/test_arx_dlct_computer.py`
- `backend/tests/unit/dlct/test_presets.py`
- `backend/tests/unit/dlct/test_dlct_schema.py`

**后端（修改）：**
- `backend/app/schemas/dlct_schema.py` — 增加 structuredConfig / methodSelection / ARX 相关模型
- `backend/app/services/dlct/utils/linear_layer.py` — 增加 XOR_ROTATIONS 类型与矩阵构建
- `backend/app/services/dlct/structural_dlct_computer.py` — 接受归一化输入；修复高偏差对枚举
- `backend/app/services/dlct/dlct_analyzer.py` — 输入归一化 + 结构驱动方法选择 + arx 分发
- `backend/app/api/dlct_router.py` — 透传 structuredConfig、presets 端点、methodSelection 响应
- `backend/tests/unit/dlct/test_structural_dlct_computer.py`（扩展）
- `backend/tests/unit/dlct/test_dlct_router.py`（扩展）
- `backend/tests/unit/dlct/test_linear_layer.py`（新建）

**前端：**
- `frontend/src/api/analyze/dlct.ts` — 增加结构化/预设/方法选择类型与 `getDLCTPresets`
- `frontend/src/stores/useDLCTStore.ts` — 增加 structuredConfig / inputChannel / result 等状态
- `frontend/src/views/analysis-modes/DLCTModePanel.vue` — 结果接线 + 结构化输入卡片

---

## Task 1: DLCT Schema — structuredConfig 与 methodSelection

**Files:**
- Modify: `backend/app/schemas/dlct_schema.py`
- Test: Create `backend/tests/unit/dlct/test_dlct_schema.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/unit/dlct/test_dlct_schema.py`：

```python
"""Unit tests for DLCT schema structuredConfig and methodSelection."""

import pytest
from pydantic import ValidationError

from backend.app.schemas.dlct_schema import (
    DLCTAnalysisRequest,
    StructuredConfig,
    SBoxDef,
    LinearLayerConfig,
    ARXConfig,
    ARXOp,
    MethodSelection,
)


class TestStructuredConfigSchema:
    def test_sbox_structured_config_valid(self):
        config = StructuredConfig(
            structure="sbox",
            sboxes=[SBoxDef(inputSize=4, outputSize=4, table=list(range(16)))],
        )
        assert config.structure == "sbox"
        assert len(config.sboxes) == 1

    def test_spn_structured_config_with_xor_rotations(self):
        config = StructuredConfig(
            structure="spn",
            sboxes=[SBoxDef(inputSize=8, outputSize=8, table=list(range(256)))],
            linearLayer=LinearLayerConfig(
                type="xor_rotations",
                rotations=[0, 2, 10, 18, 24],
                bitwidth=32,
            ),
        )
        assert config.linearLayer.rotations == [0, 2, 10, 18, 24]

    def test_arx_structured_config(self):
        config = StructuredConfig(
            structure="arx",
            arx=ARXConfig(
                bitwidth=32,
                inputs=["x", "y"],
                outputs=["x_p", "y_p"],
                ops=[
                    ARXOp(op="rotate", input="x", output="x_r", shift=7, direction="right"),
                    ARXOp(op="modadd", inputs=["x_r", "y"], output="x_p"),
                    ARXOp(op="rotate", input="y", output="y_l", shift=2, direction="left"),
                    ARXOp(op="xor", inputs=["x_p", "y_l"], output="y_p"),
                ],
            ),
        )
        assert config.arx.inputs == ["x", "y"]
        assert len(config.arx.ops) == 4

    def test_invalid_structure_rejected(self):
        with pytest.raises(ValidationError):
            StructuredConfig(structure="unknown")

    def test_sbox_table_length_mismatch_rejected(self):
        # 4-bit input requires 16 entries, but only 8 provided
        with pytest.raises(ValidationError):
            SBoxDef(inputSize=4, outputSize=4, table=list(range(8)))


class TestRequestWithStructuredConfig:
    def test_request_accepts_structured_config(self):
        req = DLCTAnalysisRequest(
            basicParams={
                "algorithmName": "SMS4",
                "roundNum": 1,
                "blockSize": 32,
                "branchNum": 4,
            },
            roundFunction={"nodes": [], "edges": []},
            structuredConfig=StructuredConfig(
                structure="spn",
                sboxes=[SBoxDef(inputSize=8, outputSize=8, table=list(range(256)))],
                linearLayer=LinearLayerConfig(type="xor_rotations", rotations=[0, 2, 10, 18, 24], bitwidth=32),
            ),
        )
        assert req.structuredConfig is not None
        assert req.structuredConfig.structure == "spn"


class TestMethodSelectionSchema:
    def test_method_selection_fields(self):
        ms = MethodSelection(
            detectedStructure="spn",
            recommendedMethod="structural",
            reasoning="检测到并行S盒+线性扩散层，适用结构分解法",
        )
        assert ms.detectedStructure == "spn"
        assert ms.recommendedMethod == "structural"
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/test_dlct_schema.py -v 2>&1 | tail -20
```
Expected: `ModuleNotFoundError: No module named 'backend.app.schemas.dlct_schema'` 或字段缺失报错（因为模型还不存在）。

- [ ] **Step 3: 实现 Schema**

修改 `backend/app/schemas/dlct_schema.py`。在 `from typing import Dict, Any, Optional, List` 之后、`DLCTAnalysisScope` 之前插入以下模型，并在文件末尾追加 `DLCTAnalysisRequest`/`DLCTAnalysisResponse` 的新字段：

在 `class DLCTAnalysisScope(str, Enum):` 之前插入：

```python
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


class ARXConfig(BaseModel):
    """ARX 结构的完整定义。"""
    bitwidth: int = Field(32, ge=1, le=64, description="每个变量的位宽（统一位宽）")
    inputs: List[str] = Field(..., description="输入变量名列表")
    outputs: List[str] = Field(..., description="输出变量名列表")
    ops: List[ARXOp] = Field(..., description="按依赖顺序排列的操作序列")


class StructuredConfig(BaseModel):
    """结构化参数输入（与 roundFunction 二选一）。"""
    structure: str = Field("spn", description="sbox | spn | arx | feistel")
    sboxes: Optional[List[SBoxDef]] = Field(None, description="S盒层（sbox/spn 结构）")
    linearLayer: Optional[LinearLayerConfig] = Field(None, description="线性层（spn 结构）")
    arx: Optional[ARXConfig] = Field(None, description="ARX 结构（arx 结构）")
```

在 `class DLCTAnalysisRequest(BaseModel):` 内 `roundFunction` 字段之后加：

```python
    structuredConfig: Optional[StructuredConfig] = Field(
        None,
        description="结构化参数输入，与 roundFunction 二选一"
    )
```

在文件末尾新增（`DLCTAnalysisResponse` 之后）：

```python
class MethodSelection(BaseModel):
    """方法选择依据，用于教学展示。"""
    detectedStructure: str = Field(..., description="结构识别结果：sbox/spn/arx/feistel")
    recommendedMethod: str = Field(..., description="推荐方法：walsh/structural/arx/milp")
    reasoning: str = Field(..., description="推荐理由（人类可读）")
```

并在 `DLCTAnalysisResponse` 中追加字段：

```python
    methodSelection: Optional[MethodSelection] = Field(
        None,
        description="方法选择依据（教学展示）"
    )
```

同时更新 `dlct_schema.py` 顶部 import：

```python
from typing import Dict, Any, Optional, List
from pydantic import BaseModel, Field, field_validator
```

> 注意：`field_validator` 是 Pydantic v2 的 API。如果项目用的是 Pydantic v1，改用 `@validator`。先确认：`cd /home/asuka/CryptoPlatform/backend && python -c "import pydantic; print(pydantic.VERSION)"`。若是 v1，将 `@field_validator("table")`/`info.data` 改写为 `@validator("table")` + `self.inputSize` 校验（见下方 v1 兼容写法）。

Pydantic v1 兼容写法（仅当检测到 v1 时替换）：

```python
from pydantic import validator

class SBoxDef(BaseModel):
    inputSize: int = Field(4, ge=1, le=20)
    outputSize: int = Field(4, ge=1, le=20)
    table: List[int]

    @validator("table")
    def validate_table_length(cls, v, values):
        input_size = values.get("inputSize")
        if input_size is not None and len(v) != (1 << input_size):
            raise ValueError(f"S-box table length {len(v)} does not match 2^{input_size}")
        return v
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/test_dlct_schema.py -v 2>&1 | tail -20
```
Expected: 全部 PASS。

- [ ] **Step 5: 提交**

```bash
git add backend/app/schemas/dlct_schema.py backend/tests/unit/dlct/test_dlct_schema.py
git commit -m "feat(dlct): add structuredConfig and methodSelection schema"
```

---

## Task 2: 线性层工具 — XOR_ROTATIONS 支持

**Files:**
- Modify: `backend/app/services/dlct/utils/linear_layer.py`
- Test: Create `backend/tests/unit/dlct/test_linear_layer.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/unit/dlct/test_linear_layer.py`：

```python
"""Unit tests for LinearLayerProcessor xor_rotations support."""

import numpy as np

from backend.app.services.dlct.utils.linear_layer import LinearLayerProcessor


class TestXorRotations:
    def test_build_matrix_identity_rotation_zero(self):
        # rotations=[0] => identity matrix
        matrix = LinearLayerProcessor.build_matrix_from_rotations([0], 4)
        assert matrix.shape == (4, 4)
        np.testing.assert_array_equal(matrix, np.eye(4, dtype=int))

    def test_build_matrix_single_rotation(self):
        # rotate left by 1 on 4-bit: output bit i = input bit (i-1) mod 4
        matrix = LinearLayerProcessor.build_matrix_from_rotations([1], 4)
        expected = np.array([
            [0, 1, 0, 0],
            [0, 0, 1, 0],
            [0, 0, 0, 1],
            [1, 0, 0, 0],
        ], dtype=int)
        np.testing.assert_array_equal(matrix, expected)

    def test_build_matrix_xor_of_two_rotations(self):
        # L(B) = B ^ (B <<< 2) on 4-bit
        matrix = LinearLayerProcessor.build_matrix_from_rotations([0, 2], 4)
        expected = np.array([
            [1, 0, 1, 0],
            [0, 1, 0, 1],
            [1, 0, 1, 0],
            [0, 1, 0, 1],
        ], dtype=int)
        np.testing.assert_array_equal(matrix, expected)

    def test_propagate_transpose_xor_rotations(self):
        # L(B) = B ^ B<<<2 on 4-bit. For λ=0b0001 (bit0), λ' = M^T · λ.
        # M^T row 0: M col 0 = [1,0,1,0]^T => col0 of M = [1,0,1,0]... compute directly:
        # λ' = M^T λ, so λ'[i] = Σ_j M[j][i]·λ[j]. With λ = bit0 => λ'[i] = M[0][i].
        # M[0] = [1,0,1,0] => λ' = 0b0101 = 5
        layer = {'type': 'XOR_ROTATIONS', 'rotations': [0, 2], 'bitwidth': 4}
        result = LinearLayerProcessor.propagate_transpose(0b0001, layer, bit_width=4)
        assert result == 0b0101

    def test_xor_rotations_equivalent_to_matrix(self):
        # For 8-bit with rotations [0,2,10,18,24], propagate via matrix and via
        # xor_rotations must match.
        rotations = [0, 2, 10, 18, 24]
        bitwidth = 32
        matrix = LinearLayerProcessor.build_matrix_from_rotations(rotations, bitwidth)
        layer = {'type': 'XOR_ROTATIONS', 'rotations': rotations, 'bitwidth': bitwidth}
        for lam in [0x1, 0xFF, 0x1234, 0x80000001, 0xDEADBEEF]:
            via_matrix = LinearLayerProcessor.propagate_matrix_transpose(lam, matrix)
            via_layer = LinearLayerProcessor.propagate_transpose(lam, layer, bit_width=bitwidth)
            assert via_matrix == via_layer, f"mismatch for λ={lam:#x}"
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/test_linear_layer.py -v 2>&1 | tail -15
```
Expected: `AttributeError: type object 'LinearLayerProcessor' has no attribute 'build_matrix_from_rotations'`

- [ ] **Step 3: 实现**

修改 `backend/app/services/dlct/utils/linear_layer.py`：

在 `LAYER_TYPE_ROTATE = 'ROTATE'` 之后加一行：

```python
    LAYER_TYPE_XOR_ROTATIONS = 'XOR_ROTATIONS'
```

在 `propagate_transpose` 的 `elif layer_type == cls.LAYER_TYPE_ROTATE:` 分支之后、`else:` 之前，加：

```python
        elif layer_type == cls.LAYER_TYPE_XOR_ROTATIONS:
            rotations = linear_layer.get('rotations')
            if rotations is None:
                raise ValueError("XOR_ROTATIONS 层缺少 'rotations' 参数")
            return cls.propagate_xor_rotations_transpose(
                lambda_mask, rotations, bit_width
            )
```

在 `_compute_inverse_permutation` 静态方法之前（类内任意位置），加：

```python
    @classmethod
    def build_matrix_from_rotations(
        cls,
        rotations: List[int],
        bit_width: int
    ) -> np.ndarray:
        """把「旋转+XOR」线性层折叠成 GF(2) 矩阵。

        L(x) = ⊕_{r in rotations} rotate_left(x, r)

        rotate_left(x, r) 的输出位 i = 输入位 (i - r) mod bit_width。

        Args:
            rotations: 旋转量列表（含 0）
            bit_width: 位宽

        Returns:
            bit_width x bit_width 的 numpy 矩阵，matrix[i][j] = 1 当输出位 i 依赖输入位 j
        """
        matrix = np.zeros((bit_width, bit_width), dtype=int)
        for i in range(bit_width):
            for r in rotations:
                j = (i - r) % bit_width
                matrix[i][j] ^= 1  # XOR 累加
        return matrix

    @classmethod
    def propagate_xor_rotations_transpose(
        cls,
        lambda_mask: int,
        rotations: List[int],
        bit_width: int
    ) -> int:
        """处理 XOR_ROTATIONS 线性层的转置传播（λ' = L^T(λ)）。"""
        matrix = cls.build_matrix_from_rotations(rotations, bit_width)
        return cls.propagate_matrix_transpose(lambda_mask, matrix)
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/test_linear_layer.py -v 2>&1 | tail -15
```
Expected: 全部 PASS。

- [ ] **Step 5: 提交**

```bash
git add backend/app/services/dlct/utils/linear_layer.py backend/tests/unit/dlct/test_linear_layer.py
git commit -m "feat(dlct): support xor_rotations linear layer in transpose propagation"
```

---

## Task 3: 输入归一化器 input_normalizer

**Files:**
- Create: `backend/app/services/dlct/input_normalizer.py`
- Test: Create `backend/tests/unit/dlct/test_input_normalizer.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/unit/dlct/test_input_normalizer.py`：

```python
"""Unit tests for DLCT input normalizer."""

import pytest

from backend.app.services.dlct.input_normalizer import (
    normalize_structured_config,
    NormalizedDLCTInput,
)
from backend.app.services.dlct.exceptions import DLCTValidationError


PRESENT_SBOX = [0xC, 0x5, 0x6, 0xB, 0x9, 0x0, 0xA, 0xD,
                0x3, 0xE, 0xF, 0x8, 0x4, 0x7, 0x1, 0x2]


class TestNormalizeSbox:
    def test_sbox_structure(self):
        config = {
            'structure': 'sbox',
            'sboxes': [{'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX}],
        }
        result = normalize_structured_config(config, {'blockSize': 4, 'branchNum': 1})
        assert isinstance(result, NormalizedDLCTInput)
        assert result.structure == 'sbox'
        assert result.sbox_layer is not None
        assert len(result.sbox_layer) == 1
        assert result.sbox_layer['sbox_0']['input_size'] == 4
        assert result.sbox_layer['sbox_0']['table'] == PRESENT_SBOX


class TestNormalizeSpn:
    def test_spn_structure_with_xor_rotations(self):
        config = {
            'structure': 'spn',
            'sboxes': [
                {'inputSize': 8, 'outputSize': 8, 'table': list(range(256))},
            ],
            'linearLayer': {'type': 'xor_rotations', 'rotations': [0, 2, 10, 18, 24], 'bitwidth': 32},
        }
        result = normalize_structured_config(config, {'blockSize': 32, 'branchNum': 4})
        assert result.structure == 'spn'
        assert result.linear_layer is not None
        assert result.linear_layer['type'] == 'XOR_ROTATIONS'
        assert result.linear_layer['rotations'] == [0, 2, 10, 18, 24]

    def test_spn_linear_layer_none(self):
        config = {
            'structure': 'spn',
            'sboxes': [{'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX}],
            'linearLayer': {'type': 'none'},
        }
        result = normalize_structured_config(config, {'blockSize': 4, 'branchNum': 1})
        assert result.linear_layer['type'] == 'none'


class TestNormalizeArx:
    def test_arx_structure(self):
        config = {
            'structure': 'arx',
            'arx': {
                'bitwidth': 32,
                'inputs': ['x', 'y'],
                'outputs': ['x_p', 'y_p'],
                'ops': [
                    {'op': 'rotate', 'input': 'x', 'output': 'x_r', 'shift': 7, 'direction': 'right'},
                    {'op': 'modadd', 'inputs': ['x_r', 'y'], 'output': 'x_p'},
                    {'op': 'rotate', 'input': 'y', 'output': 'y_l', 'shift': 2, 'direction': 'left'},
                    {'op': 'xor', 'inputs': ['x_p', 'y_l'], 'output': 'y_p'},
                ],
            },
        }
        result = normalize_structured_config(config, {'blockSize': 64, 'branchNum': 2})
        assert result.structure == 'arx'
        assert result.arx is not None
        assert result.arx['inputs'] == ['x', 'y']
        assert len(result.arx['ops']) == 4


class TestNormalizeErrors:
    def test_unknown_structure(self):
        with pytest.raises(DLCTValidationError):
            normalize_structured_config({'structure': 'unknown'}, {})

    def test_feistel_not_supported(self):
        with pytest.raises(DLCTValidationError, match='Feistel'):
            normalize_structured_config({'structure': 'feistel'}, {})

    def test_sbox_bad_table_length(self):
        with pytest.raises(DLCTValidationError, match='S-box table length'):
            normalize_structured_config(
                {'structure': 'sbox', 'sboxes': [{'inputSize': 4, 'outputSize': 4, 'table': list(range(8))}]},
                {'blockSize': 4, 'branchNum': 1},
            )

    def test_spn_missing_sboxes(self):
        with pytest.raises(DLCTValidationError, match='S盒'):
            normalize_structured_config(
                {'structure': 'spn', 'linearLayer': {'type': 'none'}},
                {'blockSize': 4, 'branchNum': 1},
            )

    def test_arx_missing_ops(self):
        with pytest.raises(DLCTValidationError, match='arx'):
            normalize_structured_config(
                {'structure': 'arx', 'arx': {'bitwidth': 32, 'inputs': ['x'], 'outputs': ['y'], 'ops': []}},
                {'blockSize': 32, 'branchNum': 1},
            )
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/test_input_normalizer.py -v 2>&1 | tail -15
```
Expected: `ModuleNotFoundError: No module named 'backend.app.services.dlct.input_normalizer'`

- [ ] **Step 3: 实现 input_normalizer**

创建 `backend/app/services/dlct/input_normalizer.py`：

```python
"""DLCT 双输入通道归一化。

把「图形输入（roundFunction）」与「结构化参数输入（structuredConfig）」统一为
NormalizedDLCTInput，供各 DLCT 计算机使用。
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional
from loguru import logger

from .exceptions import DLCTValidationError
from .utils.linear_layer import LinearLayerProcessor


@dataclass
class NormalizedDLCTInput:
    """统一后的 DLCT 输入表示。

    Attributes:
        structure: 'sbox' | 'spn' | 'arx' | 'feistel'
        sbox_layer: S盒层（sbox/spn 结构），Dict[node_id -> {input_size, output_size, table, position}]
        linear_layer: 线性层（spn 结构），LinearLayerProcessor 可识别的 dict
        arx: ARX 结构定义（arx 结构）
    """
    structure: str
    sbox_layer: Optional[Dict[str, Dict]] = None
    linear_layer: Optional[Dict] = None
    arx: Optional[Dict] = None


def normalize_structured_config(
    config: Dict,
    basic_params: Dict
) -> NormalizedDLCTInput:
    """把结构化参数输入归一化为 NormalizedDLCTInput。

    Args:
        config: structuredConfig 字典
        basic_params: basicParams 字典（用于位宽信息）

    Returns:
        NormalizedDLCTInput

    Raises:
        DLCTValidationError: 校验失败
    """
    structure = config.get('structure', 'spn')
    valid_structures = ('sbox', 'spn', 'arx', 'feistel')
    if structure not in valid_structures:
        raise DLCTValidationError(
            f"不支持的结构类型: {structure}，支持 {list(valid_structures)}"
        )
    if structure == 'feistel':
        raise DLCTValidationError(
            "Feistel 结构为 P1 功能，暂不支持。可用结构：sbox / spn / arx"
        )

    logger.info(f"Normalizing structured config: structure={structure}")

    if structure in ('sbox', 'spn'):
        sbox_layer = _normalize_sbox_layer(config.get('sboxes'))
        linear_layer = _normalize_linear_layer(config.get('linearLayer'))
        return NormalizedDLCTInput(
            structure=structure,
            sbox_layer=sbox_layer,
            linear_layer=linear_layer,
        )

    if structure == 'arx':
        arx = config.get('arx')
        if arx is None:
            raise DLCTValidationError("arx 结构缺少 'arx' 配置块")
        _validate_arx_config(arx)
        return NormalizedDLCTInput(structure='arx', arx=arx)

    # 理论不可达，防御性分支
    raise DLCTValidationError(f"结构归一化失败: {structure}")


def _normalize_sbox_layer(sboxes: Optional[List[Dict]]) -> Dict[str, Dict]:
    """把 SBoxDef 列表转为 sbox_layer dict。"""
    if not sboxes:
        raise DLCTValidationError("该结构需要至少一个 S盒定义（'sboxes' 字段）")

    sbox_layer = {}
    for idx, sb in enumerate(sboxes):
        input_size = sb.get('inputSize', 4)
        output_size = sb.get('outputSize', 4)
        table = sb.get('table', [])

        expected = 1 << input_size
        if len(table) != expected:
            raise DLCTValidationError(
                f"S-box table length {len(table)} does not match "
                f"2^{input_size}={expected} (index {idx})"
            )
        max_out = (1 << output_size) - 1
        for i, v in enumerate(table):
            if v < 0 or v > max_out:
                raise DLCTValidationError(
                    f"S-box value at index {i} is {v}, exceeds [0, {max_out}]"
                )

        node_id = f"sbox_{idx}"
        sbox_layer[node_id] = {
            'node_id': node_id,
            'input_size': input_size,
            'output_size': output_size,
            'table': table,
            'position': idx,
        }

    return sbox_layer


def _normalize_linear_layer(linear_layer: Optional[Dict]) -> Dict:
    """把 LinearLayerConfig 转为 LinearLayerProcessor 可识别的 dict。"""
    if linear_layer is None:
        return {'type': 'none'}

    layer_type = linear_layer.get('type', 'none')
    if layer_type == 'none':
        return {'type': 'none'}
    if layer_type == 'matrix':
        matrix = linear_layer.get('matrix')
        if matrix is None:
            raise DLCTValidationError("matrix 线性层缺少 'matrix' 字段")
        return {
            'type': LinearLayerProcessor.LAYER_TYPE_MATRIX,
            'matrix': matrix,
        }
    if layer_type == 'permutation':
        perm = linear_layer.get('permTable')
        if perm is None:
            raise DLCTValidationError("permutation 线性层缺少 'permTable' 字段")
        return {
            'type': LinearLayerProcessor.LAYER_TYPE_PERMUTATION,
            'perm_table': perm,
        }
    if layer_type == 'xor_rotations':
        rotations = linear_layer.get('rotations')
        bitwidth = linear_layer.get('bitwidth', 32)
        if rotations is None or not rotations:
            raise DLCTValidationError("xor_rotations 线性层缺少 'rotations' 字段")
        return {
            'type': LinearLayerProcessor.LAYER_TYPE_XOR_ROTATIONS,
            'rotations': rotations,
            'bitwidth': bitwidth,
        }

    raise DLCTValidationError(f"不支持的线性层类型: {layer_type}")


def _validate_arx_config(arx: Dict) -> None:
    """校验 ARX 配置：变量引用一致性、操作合法性。"""
    ops = arx.get('ops', [])
    inputs = arx.get('inputs', [])
    outputs = arx.get('outputs', [])

    if not ops:
        raise DLCTValidationError("arx 配置缺少 'ops' 操作序列")
    if not inputs or not outputs:
        raise DLCTValidationError("arx 配置需要 'inputs' 和 'outputs' 变量列表")

    produced = set()
    for op in ops:
        op_name = op.get('op')
        if op_name not in ('modadd', 'rotate', 'xor'):
            raise DLCTValidationError(f"不支持的 ARX 操作: {op_name}")

        out_var = op.get('output')
        if not out_var:
            raise DLCTValidationError("ARX 操作缺少 'output' 变量名")

        if op_name == 'rotate':
            if not op.get('input'):
                raise DLCTValidationError("rotate 操作缺少 'input' 变量名")
        else:
            if not op.get('inputs'):
                raise DLCTValidationError(f"{op_name} 操作缺少 'inputs' 变量列表")

        produced.add(out_var)

    for in_var in inputs:
        if in_var in produced:
            raise DLCTValidationError(
                f"输入变量 {in_var} 不应由内部操作产生（ARX 操作需按依赖顺序排列）"
            )
    for out_var in outputs:
        if out_var not in produced:
            raise DLCTValidationError(
                f"输出变量 {out_var} 未由任何操作产生"
            )
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/test_input_normalizer.py -v 2>&1 | tail -15
```
Expected: 全部 PASS。

- [ ] **Step 5: 提交**

```bash
git add backend/app/services/dlct/input_normalizer.py backend/tests/unit/dlct/test_input_normalizer.py
git commit -m "feat(dlct): add input normalizer for dual-channel DLCT input"
```

---

## Task 4: Structural 计算机 — 接受归一化输入并修复高偏差对枚举

**Files:**
- Modify: `backend/app/services/dlct/structural_dlct_computer.py`
- Test: Modify `backend/tests/unit/dlct/test_structural_dlct_computer.py`

- [ ] **Step 1: 写失败测试**

在 `backend/tests/unit/dlct/test_structural_dlct_computer.py` 文件末尾追加：

```python
class TestStructuralStructuredInput:
    """测试结构计算机接受归一化输入（sbox_layer / linear_layer kwargs）。"""

    def _sbox_layer(self, n=1):
        sbox = [0xC, 0x5, 0x6, 0xB, 0x9, 0x0, 0xA, 0xD,
                0x3, 0xE, 0xF, 0x8, 0x4, 0x7, 0x1, 0x2]
        layer = {}
        for i in range(n):
            layer[f"sbox_{i}"] = {
                'node_id': f"sbox_{i}",
                'input_size': 4,
                'output_size': 4,
                'table': sbox,
                'position': i,
            }
        return layer

    def test_compute_with_normalized_input(self):
        payload = {
            'basicParams': {
                'algorithmName': 'MiniSPN',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 4,
            },
            'roundFunction': {'nodes': [], 'edges': []},
        }
        computer = StructuralDLCTComputer(payload)
        result = computer.compute(
            sbox_layer=self._sbox_layer(n=4),
            linear_layer={'type': 'XOR_ROTATIONS', 'rotations': [0, 2, 10, 18, 24], 'bitwidth': 16},
            threshold=0.25,
            max_pairs=20,
        )
        assert result.success is True
        assert 'num_sboxes' in result.metadata
        assert result.metadata['num_sboxes'] == 4

    def test_compute_specific_pair_with_rotations_linear(self):
        """用 4-bit 状态 + 4-bit rotate-xor 线性层验证特定对计算。
        L(B) = B ^ B<<<2（4-bit），λ=0b0001 经转置传播得 0b0101。
        """
        payload = {
            'basicParams': {
                'algorithmName': 'MiniSPN',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 4,
            },
            'roundFunction': {'nodes': [], 'edges': []},
        }
        computer = StructuralDLCTComputer(payload)
        result = computer.compute(
            sbox_layer=self._sbox_layer(n=1),
            linear_layer={'type': 'XOR_ROTATIONS', 'rotations': [0, 2], 'bitwidth': 4},
            delta=0x5,
            lambda_mask=0x1,
        )
        assert result.success is True
        assert 'dlct_value' in result.metadata
        # λ'=0b0101=5；对 S盒 (Δ=5, λ=5) 的 DLCT 值应是一个浮点数
        assert isinstance(result.metadata['dlct_value'], float)
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/test_structural_dlct_computer.py::TestStructuralStructuredInput -v 2>&1 | tail -20
```
Expected: 失败（`compute()` 当前不接受 `sbox_layer` kwargs，会用空图解析，报 "No S-box layer found"）。

- [ ] **Step 3: 实现**

修改 `backend/app/services/dlct/structural_dlct_computer.py`：

**3a. `compute()` 方法头部**（第 93-115 行区域）改为优先使用 kwargs 提供的归一化输入：

在 `compute()` 内、`# Step 1: Parse structure` 之前，把结构解析逻辑替换为：

```python
            # Step 1: Parse structure (from normalized kwargs if provided)
            sbox_layer = kwargs.get('sbox_layer')
            linear_layer = kwargs.get('linear_layer')

            if sbox_layer is None:
                logger.info("Step 1: Parsing round function structure from graph")
                sbox_layer, linear_layer = self._parse_structure(round_function)

                if not sbox_layer:
                    raise DLCTUnsupportedStructureError(
                        "No S-box layer found in the round function structure. "
                        "Structural DLCT computation requires at least one S-box."
                    )
            else:
                logger.info("Step 1: Using pre-normalized sbox_layer from structured input")
                if linear_layer is None:
                    linear_layer = {'type': 'none'}

            self.structure_info = {
                'sbox_layer': sbox_layer,
                'linear_layer': linear_layer
            }
```

注意：原代码在 `if not sbox_layer: raise` 之前有一个对 `round_function` 判空的兜底（`if round_function is None: round_function = self.payload.get('roundFunction', {})`）要保留在 `compute()` 开头。

**3b. `_compute_single_pair` 的线性层转置传播位宽**：把

```python
        lambda_at_sbox = lambda_mask
        if linear_layer.get('type') != 'none':
            bit_width = self.block_size
            lambda_at_sbox = LinearLayerProcessor.propagate_transpose(
                lambda_mask, linear_layer, bit_width
            )
```

改为（优先用线性层自带的 bitwidth，避免结构化输入下 block_size 与实际不符）：

```python
        lambda_at_sbox = lambda_mask
        if linear_layer.get('type') != 'none':
            bit_width = linear_layer.get('bitwidth', self.block_size)
            lambda_at_sbox = LinearLayerProcessor.propagate_transpose(
                lambda_mask, linear_layer, bit_width
            )
```

**3c. 重写 `_enumerate_high_bias_pairs`**（第 450-555 行整段替换），改为逐 S盒 产生局部高偏差对，并正确投影到全状态、附加 `decomposition` 字段：

```python
    def _enumerate_high_bias_pairs(
        self,
        sbox_layer: Dict[str, Dict],
        linear_layer: Dict,
        threshold: float,
        max_pairs: int
    ) -> List[Dict[str, Any]]:
        """Enumerate high bias (Δ, λ) pairs via per-S-box decomposition.

        For each S-box, find local (Δ_i, λ_i) with |DLCT| > threshold, then
        project to the full state (other S-boxes inactive). Each returned pair
        carries a decomposition noting which S-box is active.

        For the full combined state, DLCT_S(Δ, λ) = ∏ DLCT_{S_i}(Δ_i, λ'_i),
        so a single-active-S-box pair with high local bias is the building
        block of high-bias combined pairs.
        """
        high_bias_pairs = []

        # Sort S-boxes by position for consistent bit placement
        sorted_sboxes = sorted(
            sbox_layer.items(),
            key=lambda x: x[1].get('position', 0)
        )

        for idx, (sbox_id, sbox_props) in enumerate(sorted_sboxes):
            input_size = sbox_props['input_size']
            output_size = sbox_props['output_size']
            dlct_table = self.sbox_dlct_tables[sbox_id]
            bit_offset = idx * input_size

            # Find local high-bias pairs for this S-box
            local_pairs = []
            for d in range(1, 1 << input_size):
                for l in range(1, 1 << output_size):
                    dlct_val = dlct_table[d, l]
                    if abs(dlct_val) > threshold:
                        local_pairs.append({
                            'delta_local': d,
                            'lambda_local': l,
                            'dlct_value': dlct_val,
                        })

            local_pairs.sort(key=lambda x: abs(x['dlct_value']), reverse=True)

            # Project to full state
            for lp in local_pairs:
                delta_combined = lp['delta_local'] << bit_offset
                lambda_combined = lp['lambda_local'] << bit_offset
                high_bias_pairs.append({
                    'delta': delta_combined,
                    'lambda': lambda_combined,
                    'dlct_value': lp['dlct_value'],
                    'abs_dlct': abs(lp['dlct_value']),
                    'sbox_id': sbox_id,
                    'decomposition': {
                        'active_sbox': sbox_id,
                        'position': idx,
                        'delta_local_hex': f"0x{lp['delta_local']:x}",
                        'lambda_local_hex': f"0x{lp['lambda_local']:x}",
                        'note': '单活跃 S盒 局部高偏差对（组合对的构建块）',
                    },
                })

        # Sort by absolute DLCT value and limit
        high_bias_pairs.sort(key=lambda x: x['abs_dlct'], reverse=True)
        return high_bias_pairs[:max_pairs]
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/test_structural_dlct_computer.py -v 2>&1 | tail -20
```
Expected: 原有全部用例 + 新增用例全部 PASS。

- [ ] **Step 5: 提交**

```bash
git add backend/app/services/dlct/structural_dlct_computer.py backend/tests/unit/dlct/test_structural_dlct_computer.py
git commit -m "feat(dlct): structural computer accepts normalized input and fixes bias pair enumeration"
```

---

## Task 5: 模加 DLCT 工具 modadd_dlct

**Files:**
- Create: `backend/app/services/dlct/utils/modadd_dlct.py`
- Test: Create `backend/tests/unit/dlct/test_modadd_dlct.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/unit/dlct/test_modadd_dlct.py`：

```python
"""Unit tests for modular addition DLCT computation."""

import numpy as np

from backend.app.services.dlct.utils.modadd_dlct import (
    modadd_dlct_exact,
    modadd_dlct_estimate,
    apply_arx_ops,
)


def test_modadd_dlct_zero_difference_is_zero():
    # Δx=0, Δy=0 => 无差分 => DLCT=0（按约定零差分行为 0）
    assert modadd_dlct_exact(0, 0, 0x1, n=4) == 0.0


def test_modadd_dlct_zero_lambda_is_zero():
    # λz=0 => 无掩码 => DLCT=0
    assert modadd_dlct_exact(0x1, 0x2, 0, n=4) == 0.0


def test_modadd_dlct_xor_equivalent_when_no_carry():
    # 当 (Δx ^ Δy) = 0 且 λ·(Δx^Δy)=0 时，模加退化为 XOR，DLCT 应为 ±0.5 级别
    # 取 Δx=Δy=0b0001, λ=0b0001 => λ·(Δx^Δy)=0 => DLCT=0.5（确定性）
    value = modadd_dlct_exact(0b0001, 0b0001, 0b0001, n=4)
    assert abs(value - 0.5) < 1e-9


def test_modadd_dlct_value_range():
    # DLCT 值域应在 [-0.5, 0.5]
    for dx in range(1, 16):
        for dy in range(16):
            for lz in range(1, 16):
                v = modadd_dlct_exact(dx, dy, lz, n=4)
                assert -0.5 - 1e-9 <= v <= 0.5 + 1e-9, f"({dx},{dy},{lz}) -> {v}"


def test_modadd_dlct_estimate_approaches_exact():
    # 大样本下实验估计应逼近精确值（8-bit 用较小样本跑快一点）
    dx, dy, lz, n = 0b1, 0b10, 0b1, 6
    exact = modadd_dlct_exact(dx, dy, lz, n=n)
    estimate = modadd_dlct_estimate(dx, dy, lz, n=n, num_samples=20000)
    assert abs(exact - estimate) < 0.02, f"exact={exact}, est={estimate}"


def test_apply_arx_ops_speck_like():
    # 一个简化的 SPECK-like 轮函数：x' = ROR(x,7)+y; y' = ROL(y,2)^x'
    ops = [
        {'op': 'rotate', 'input': 'x', 'output': 'x_r', 'shift': 7, 'direction': 'right'},
        {'op': 'modadd', 'inputs': ['x_r', 'y'], 'output': 'x_p'},
        {'op': 'rotate', 'input': 'y', 'output': 'y_l', 'shift': 2, 'direction': 'left'},
        {'op': 'xor', 'inputs': ['x_p', 'y_l'], 'output': 'y_p'},
    ]
    bitwidth = 8
    state = {'x': 0b10110011, 'y': 0b00001111}
    out = apply_arx_ops(ops, state, bitwidth)

    # 手工验算
    x_r = ((0b10110011 >> 7) | (0b10110011 << 1)) & 0xFF  # ROR(x,7)
    x_p = (x_r + 0b00001111) & 0xFF
    y_l = ((0b00001111 << 2) | (0b00001111 >> 6)) & 0xFF   # ROL(y,2)
    y_p = x_p ^ y_l

    assert out['x_p'] == x_p
    assert out['y_p'] == y_p
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/test_modadd_dlct.py -v 2>&1 | tail -15
```
Expected: `ModuleNotFoundError: No module named 'backend.app.services.dlct.utils.modadd_dlct'`

- [ ] **Step 3: 实现 modadd_dlct**

创建 `backend/app/services/dlct/utils/modadd_dlct.py`：

```python
"""模加（modular addition）的 DLCT 计算工具。

笔记要点：
    z = x ⊞ y (n-bit 模加)，给定输入差分 (Δx, Δy) 与输出掩码 λz：
        DLCT(Δx, Δy, λz) = Pr[λz·((x⊞y) ⊕ ((x⊕Δx)⊞(y⊕Δy))) = 0] - 1/2

提供两种计算：
    - modadd_dlct_exact: 精确枚举（小位宽，2^(2n) 次）
    - modadd_dlct_estimate: 蒙特卡洛实验估计（大位宽，O(1/ε²) 样本）
"""

from typing import Dict, List
import numpy as np
from loguru import logger


def _ror(value: int, shift: int, n: int) -> int:
    """循环右移 n 位字。"""
    shift %= n
    return ((value >> shift) | (value << (n - shift))) & ((1 << n) - 1)


def _rol(value: int, shift: int, n: int) -> int:
    """循环左移 n 位字。"""
    shift %= n
    return ((value << shift) | (value >> (n - shift))) & ((1 << n) - 1)


def _parity(value: int) -> int:
    """奇偶校验：1 表示奇数个 1，0 表示偶数。"""
    p = 0
    while value:
        p ^= 1
        value &= value - 1
    return p


def modadd_dlct_exact(dx: int, dy: int, lz: int, n: int) -> float:
    """精确计算模加的 DLCT（枚举所有 x, y）。

    Args:
        dx: 输入差分 Δx
        dy: 输入差分 Δy
        lz: 输出掩码 λz
        n: 位宽

    Returns:
        DLCT 值，范围 [-0.5, 0.5]
    """
    if dx == 0 and dy == 0:
        return 0.0
    if lz == 0:
        return 0.0

    mask = (1 << n) - 1
    count = 0
    total = 1 << (2 * n)

    for x in range(1 << n):
        for y in range(1 << n):
            z1 = (x + y) & mask
            z2 = ((x ^ dx) + (y ^ dy)) & mask
            xor_output = z1 ^ z2
            if _parity(lz & xor_output) == 0:
                count += 1

    return count / total - 0.5


def modadd_dlct_estimate(dx: int, dy: int, lz: int, n: int,
                         num_samples: int = 20000,
                         rng: np.random.Generator = None) -> float:
    """蒙特卡洛估计模加的 DLCT。

    Args:
        dx: 输入差分 Δx
        dy: 输入差分 Δy
        lz: 输出掩码 λz
        n: 位宽
        num_samples: 采样数
        rng: 随机数生成器（可注入以便测试复现）

    Returns:
        DLCT 估计值
    """
    if dx == 0 and dy == 0:
        return 0.0
    if lz == 0:
        return 0.0

    if rng is None:
        rng = np.random.default_rng()

    mask = (1 << n) - 1
    xs = rng.integers(0, 1 << n, size=num_samples, dtype=np.int64)
    ys = rng.integers(0, 1 << n, size=num_samples, dtype=np.int64)

    z1 = (xs + ys) & mask
    z2 = ((xs ^ dx) + (ys ^ dy)) & mask
    xor_output = z1 ^ z2
    parity = np.bitwise_and(lz, xor_output).bit_count() % 2

    count = int(np.count_nonzero(parity == 0))
    return count / num_samples - 0.5


def apply_arx_ops(ops: List[Dict], state: Dict[str, int], bitwidth: int) -> Dict[str, int]:
    """按依赖顺序执行 ARX 操作序列，返回最终状态。

    Args:
        ops: 操作序列（来自 arx.ops）
        state: 输入变量 -> 值 的映射
        bitwidth: 每个变量的位宽

    Returns:
        所有变量（含中间变量）的最终值
    """
    state = dict(state)
    mask = (1 << bitwidth) - 1

    for op in ops:
        op_name = op['op']
        out_var = op['output']

        if op_name == 'rotate':
            val = state[op['input']]
            shift = op.get('shift', 0)
            direction = op.get('direction', 'left')
            if direction == 'right':
                state[out_var] = _ror(val, shift, bitwidth)
            else:
                state[out_var] = _rol(val, shift, bitwidth)

        elif op_name == 'modadd':
            a = state[op['inputs'][0]]
            b = state[op['inputs'][1]]
            state[out_var] = (a + b) & mask

        elif op_name == 'xor':
            acc = 0
            for name in op['inputs']:
                acc ^= state[name]
            state[out_var] = acc

        else:
            raise ValueError(f"不支持的 ARX 操作: {op_name}")

    return state
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/test_modadd_dlct.py -v 2>&1 | tail -15
```
Expected: 全部 PASS。

- [ ] **Step 5: 提交**

```bash
git add backend/app/services/dlct/utils/modadd_dlct.py backend/tests/unit/dlct/test_modadd_dlct.py
git commit -m "feat(dlct): add modular addition DLCT utility (exact + monte carlo)"
```

---

## Task 6: ARX DLCT 计算机

**Files:**
- Create: `backend/app/services/dlct/arx_dlct_computer.py`
- Test: Create `backend/tests/unit/dlct/test_arx_dlct_computer.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/unit/dlct/test_arx_dlct_computer.py`：

```python
"""Unit tests for ARXDLCTComputer."""

import pytest

from backend.app.services.dlct.arx_dlct_computer import ARXDLCTComputer
from backend.app.services.dlct.base_dlct_computer import DLCTResult

SPECK32_ARX = {
    'bitwidth': 8,  # 用 8-bit 便于测试
    'inputs': ['x', 'y'],
    'outputs': ['x_p', 'y_p'],
    'ops': [
        {'op': 'rotate', 'input': 'x', 'output': 'x_r', 'shift': 3, 'direction': 'right'},
        {'op': 'modadd', 'inputs': ['x_r', 'y'], 'output': 'x_p'},
        {'op': 'rotate', 'input': 'y', 'output': 'y_l', 'shift': 1, 'direction': 'left'},
        {'op': 'xor', 'inputs': ['x_p', 'y_l'], 'output': 'y_p'},
    ],
}

PAYLOAD = {
    'basicParams': {
        'algorithmName': 'MiniSPECK',
        'roundNum': 1,
        'blockSize': 16,
        'branchNum': 2,
    },
    'roundFunction': {'nodes': [], 'edges': []},
}


class TestARXDLCTComputer:
    def test_supported_scope(self):
        computer = ARXDLCTComputer(PAYLOAD)
        assert 'arx' in computer.get_supported_scope()

    def test_specific_pair_exact_small_state(self):
        """小状态（16 bit 输入）用精确枚举计算特定对。"""
        computer = ARXDLCTComputer(PAYLOAD)
        result = computer.compute(
            arx=SPECK32_ARX,
            delta=0x0101,      # Δx=1, Δy=1 (各 8-bit)
            lambda_mask=0x0001,  # 掩码只作用于 y_p 的 bit0
        )
        assert result.success is True
        assert 'dlct_value' in result.metadata
        assert -0.5 - 1e-9 <= result.metadata['dlct_value'] <= 0.5 + 1e-9

    def test_random_search_returns_pairs(self):
        """随机搜索应返回若干高偏差对（默认无具体查询）。"""
        computer = ARXDLCTComputer(PAYLOAD)
        result = computer.compute(arx=SPECK32_ARX, num_candidates=30, num_samples=500)
        assert result.success is True
        assert len(result.trail) > 0
        for pair in result.trail:
            assert 'delta' in pair
            assert 'lambda' in pair
            assert 'dlct_value' in pair

    def test_missing_arx_returns_error(self):
        computer = ARXDLCTComputer(PAYLOAD)
        result = computer.compute()
        assert result.success is False
        assert 'arx' in result.error_message.lower()
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/test_arx_dlct_computer.py -v 2>&1 | tail -15
```
Expected: `ModuleNotFoundError: No module named 'backend.app.services.dlct.arx_dlct_computer'`

- [ ] **Step 3: 实现 ARXDLCTComputer**

创建 `backend/app/services/dlct/arx_dlct_computer.py`：

```python
"""ARX 结构的 DLCT 计算机。

针对由模加（modadd）、循环移位（rotate）、异或（xor）组成的 ARX 轮函数，
计算其 DLCT。输入为 arx 结构化配置（见 input_normalizer.NormalizedDLCTInput.arx）。

计算策略：
    - 具体 (Δ, λ) 查询：
        总输入位宽 ≤ 16 时精确枚举；否则蒙特卡洛实验估计。
    - 无具体查询时：随机搜索 (Δ, λ) 候选，返回最高偏差对（适合演示，
      避免超大位宽下要求用户输入 64-bit 值）。
"""

import math
from typing import Dict, List, Any, Optional
from loguru import logger
import numpy as np

from .base_dlct_computer import BaseDLCTComputer, DLCTResult
from .exceptions import DLCTValidationError
from .utils.modadd_dlct import apply_arx_ops, modadd_dlct_estimate, _parity

# 精确枚举的总输入位宽上限（2^(2*EXACT_BITWIDTH) 状态）
EXACT_MAX_INPUT_BITS = 16


class ARXDLCTComputer(BaseDLCTComputer):
    """ARX 轮函数的 DLCT 计算机。"""

    def __init__(self, payload: Dict[str, Any], config: Optional[Dict] = None):
        super().__init__(payload, config)

    def get_supported_scope(self) -> List[str]:
        return ['round', 'arx']

    def compute(
        self,
        round_function: Optional[Dict] = None,
        algorithm_info: Optional[Dict] = None,
        **kwargs
    ) -> DLCTResult:
        """计算 ARX 轮函数的 DLCT。

        Args:
            arx: arx 结构化配置（含 bitwidth/inputs/outputs/ops）
            delta: 具体输入差分（十进制整数）
            lambda_mask: 具体输出掩码
            num_samples: 实验估计采样数
            num_candidates: 随机搜索的候选 (Δ, λ) 对数
            threshold: 高偏差筛选阈值
            max_pairs: 返回的候选对上限
        """
        try:
            arx = kwargs.get('arx')
            if arx is None:
                # 尝试从图解析（P0 仅支持结构化输入）
                return DLCTResult(
                    success=False,
                    error_message="ARX 分析需要结构化 arx 输入（arx 配置块），请使用结构化参数输入",
                )

            bitwidth = arx.get('bitwidth', 32)
            inputs = arx.get('inputs', [])
            outputs = arx.get('outputs', [])
            ops = arx.get('ops', [])

            if not inputs or not outputs or not ops:
                raise DLCTValidationError("arx 配置缺少 inputs/outputs/ops")

            total_input_bits = bitwidth * len(inputs)
            delta = kwargs.get('delta')
            lambda_mask = kwargs.get('lambda_mask')

            if delta is not None and lambda_mask is not None:
                dlct_value = self._evaluate_pair(
                    ops, inputs, outputs, bitwidth,
                    delta, lambda_mask,
                    num_samples=kwargs.get('num_samples', 20000),
                )
                result = DLCTResult(
                    success=True,
                    probability=dlct_value,
                    weight=self._dlct_to_weight(dlct_value),
                    metadata={
                        'delta': delta,
                        'lambda_mask': lambda_mask,
                        'dlct_value': dlct_value,
                        'total_input_bits': total_input_bits,
                        'method': 'exact' if total_input_bits <= EXACT_MAX_INPUT_BITS else 'monte_carlo',
                    },
                    trail=[{
                        'delta': delta,
                        'lambda': lambda_mask,
                        'dlct_value': dlct_value,
                    }],
                )
            else:
                high_bias_pairs = self._random_search(
                    ops, inputs, outputs, bitwidth,
                    num_candidates=kwargs.get('num_candidates', 200),
                    num_samples=kwargs.get('num_samples', 5000),
                    threshold=kwargs.get('threshold', 0.25),
                    max_pairs=kwargs.get('max_pairs', 100),
                )
                result = DLCTResult(
                    success=True,
                    metadata={
                        'num_samples': kwargs.get('num_samples', 5000),
                        'num_candidates': kwargs.get('num_candidates', 200),
                        'high_bias_count': len(high_bias_pairs),
                        'total_input_bits': total_input_bits,
                        'method': 'random_search',
                    },
                    trail=high_bias_pairs,
                )

            logger.info(f"ARX DLCT completed: success={result.success}, pairs={len(result.trail)}")
            return result

        except DLCTValidationError as e:
            return DLCTResult(success=False, error_message=e.message)
        except Exception as e:
            logger.error(f"ARX DLCT computation error: {e}")
            return DLCTResult(success=False, error_message=f"ARX DLCT failed: {str(e)}")

    def _split_state(self, value: int, names: List[str], bitwidth: int) -> Dict[str, int]:
        """把整体状态整数拆成各输入变量。names[0] 取最低 bitwidth 位。"""
        mask = (1 << bitwidth) - 1
        state = {}
        for i, name in enumerate(names):
            state[name] = (value >> (i * bitwidth)) & mask
        return state

    def _join_outputs(self, state: Dict[str, int], outputs: List[str], bitwidth: int) -> int:
        """把各输出变量合并为整体输出整数。outputs[0] 占最低 bitwidth 位。"""
        result = 0
        for i, name in enumerate(outputs):
            result |= (state[name] & ((1 << bitwidth) - 1)) << (i * bitwidth)
        return result

    def _evaluate_round(
        self, ops: List[Dict], inputs: List[str], outputs: List[str],
        bitwidth: int, input_value: int
    ) -> int:
        """给定整体输入值，计算整体输出值。"""
        state = self._split_state(input_value, inputs, bitwidth)
        final_state = apply_arx_ops(ops, state, bitwidth)
        return self._join_outputs(final_state, outputs, bitwidth)

    def _evaluate_pair(
        self, ops: List[Dict], inputs: List[str], outputs: List[str],
        bitwidth: int, delta: int, lambda_mask: int,
        num_samples: int = 20000, rng: np.random.Generator = None
    ) -> float:
        """计算特定 (Δ, λ) 的 DLCT 值。"""
        total_input_bits = bitwidth * len(inputs)
        if delta == 0:
            return 0.0
        if lambda_mask == 0:
            return 0.0

        # 输出掩码的奇偶应用：对整体输出值取点积
        def dot_with_output(out_value: int) -> int:
            return _parity(lambda_mask & out_value)

        if total_input_bits <= EXACT_MAX_INPUT_BITS:
            count = 0
            total = 1 << total_input_bits
            for p in range(total):
                p2 = p ^ delta
                out1 = self._evaluate_round(ops, inputs, outputs, bitwidth, p)
                out2 = self._evaluate_round(ops, inputs, outputs, bitwidth, p2)
                if dot_with_output(out1 ^ out2) == 0:
                    count += 1
            return count / total - 0.5

        # 蒙特卡洛
        if rng is None:
            rng = np.random.default_rng()
        xs = rng.integers(0, 1 << total_input_bits, size=num_samples, dtype=np.int64)
        agree = 0
        for p in xs:
            p2 = int(p) ^ delta
            out1 = self._evaluate_round(ops, inputs, outputs, bitwidth, int(p))
            out2 = self._evaluate_round(ops, inputs, outputs, bitwidth, p2)
            if dot_with_output(out1 ^ out2) == 0:
                agree += 1
        return agree / num_samples - 0.5

    def _random_search(
        self, ops: List[Dict], inputs: List[str], outputs: List[str],
        bitwidth: int, num_candidates: int, num_samples: int,
        threshold: float, max_pairs: int, rng: np.random.Generator = None
    ) -> List[Dict[str, Any]]:
        """随机搜索高偏差 (Δ, λ) 对。"""
        if rng is None:
            rng = np.random.default_rng()

        total_input_bits = bitwidth * len(inputs)
        total_output_bits = bitwidth * len(outputs)

        best = []
        for _ in range(num_candidates):
            delta = int(rng.integers(1, 1 << total_input_bits))
            lambda_mask = int(rng.integers(1, 1 << total_output_bits))
            dlct_value = self._evaluate_pair(
                ops, inputs, outputs, bitwidth, delta, lambda_mask,
                num_samples=num_samples, rng=rng,
            )
            best.append({
                'delta': delta,
                'lambda': lambda_mask,
                'dlct_value': dlct_value,
                'abs_dlct': abs(dlct_value),
            })

        best.sort(key=lambda x: x['abs_dlct'], reverse=True)
        return best[:max_pairs]

    def _dlct_to_weight(self, dlct_value: float) -> int:
        """DLCT 值转权重：-log2(|DLCT|)。"""
        if abs(dlct_value) < 1e-12:
            return 999
        return int(round(-math.log2(abs(dlct_value))))
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/test_arx_dlct_computer.py -v 2>&1 | tail -15
```
Expected: 全部 PASS。若 `test_random_search_returns_pairs` 偶发无对返回，可能是随机种子所致——提高 `num_candidates` 或固定 `rng` 种子（在测试里注入 `np.random.default_rng(42)`）。

- [ ] **Step 5: 提交**

```bash
git add backend/app/services/dlct/arx_dlct_computer.py backend/tests/unit/dlct/test_arx_dlct_computer.py
git commit -m "feat(dlct): add ARX DLCT computer with exact + monte carlo + random search"
```

---

## Task 7: Analyzer — 输入归一化 + 结构驱动方法选择 + arx 分发

**Files:**
- Modify: `backend/app/services/dlct/dlct_analyzer.py`
- Test: Create `backend/tests/unit/dlct/test_dlct_analyzer.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/unit/dlct/test_dlct_analyzer.py`：

```python
"""Unit tests for DLCTAnalyzer input normalization and method selection."""

from backend.app.services.dlct.dlct_analyzer import DLCTAnalyzer
from backend.app.services.dlct.input_normalizer import NormalizedDLCTInput

PRESENT_SBOX = [0xC, 0x5, 0x6, 0xB, 0x9, 0x0, 0xA, 0xD,
                0x3, 0xE, 0xF, 0x8, 0x4, 0x7, 0x1, 0x2]


def _payload(structured_config=None):
    return {
        'basicParams': {
            'algorithmName': 'Test',
            'roundNum': 1,
            'blockSize': 4,
            'branchNum': 1,
        },
        'roundFunction': {'nodes': [], 'edges': []},
        'structuredConfig': structured_config,
    }


class TestAnalyzerStructuredInput:
    def test_select_method_sbox_structure(self):
        analyzer = DLCTAnalyzer()
        sc = {
            'structure': 'sbox',
            'sboxes': [{'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX}],
        }
        method = analyzer._select_method_from_structured(sc, {})
        assert method == 'walsh'

    def test_select_method_spn_structure(self):
        analyzer = DLCTAnalyzer()
        sc = {
            'structure': 'spn',
            'sboxes': [{'inputSize': 8, 'outputSize': 8, 'table': list(range(256))}],
            'linearLayer': {'type': 'xor_rotations', 'rotations': [0, 2, 10, 18, 24], 'bitwidth': 32},
        }
        method = analyzer._select_method_from_structured(sc, {})
        assert method == 'structural'

    def test_select_method_arx_structure(self):
        analyzer = DLCTAnalyzer()
        sc = {
            'structure': 'arx',
            'arx': {
                'bitwidth': 32,
                'inputs': ['x', 'y'],
                'outputs': ['x_p', 'y_p'],
                'ops': [{'op': 'modadd', 'inputs': ['x', 'y'], 'output': 'x_p'}],
            },
        }
        method = analyzer._select_method_from_structured(sc, {})
        assert method == 'arx'

    def test_analyze_sbox_structured_returns_success(self):
        analyzer = DLCTAnalyzer()
        result = analyzer.analyze(
            _payload({
                'structure': 'sbox',
                'sboxes': [{'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX}],
            }),
            method='walsh',
            threshold=0.3,
            max_pairs=10,
        )
        assert result.success is True
        assert result.metadata.get('structure') == 'sbox'
        assert result.metadata.get('recommended_method') == 'walsh'

    def test_analyze_arx_structured_returns_success(self):
        analyzer = DLCTAnalyzer()
        result = analyzer.analyze(
            _payload({
                'structure': 'arx',
                'arx': {
                    'bitwidth': 8,
                    'inputs': ['x', 'y'],
                    'outputs': ['x_p', 'y_p'],
                    'ops': [
                        {'op': 'modadd', 'inputs': ['x', 'y'], 'output': 'x_p'},
                        {'op': 'rotate', 'input': 'x_p', 'output': 'y_p', 'shift': 1, 'direction': 'left'},
                    ],
                },
            }),
            method='auto',
            num_candidates=20,
            num_samples=300,
        )
        assert result.success is True
        assert result.metadata.get('recommended_method') == 'arx'
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/test_dlct_analyzer.py -v 2>&1 | tail -15
```
Expected: `AttributeError: 'DLCTAnalyzer' object has no attribute '_select_method_from_structured'` 及后续失败。

- [ ] **Step 3: 实现 analyzer 增强**

修改 `backend/app/services/dlct/dlct_analyzer.py`：

**3a. 顶部 import 增加：**

```python
from .input_normalizer import normalize_structured_config, NormalizedDLCTInput
from .arx_dlct_computer import ARXDLCTComputer
```

**3b. `__init__` 的 `computer_classes` 增加 arx：**

```python
        self.computer_classes = {
            'walsh': WalshDLCTComputer,
            'structural': StructuralDLCTComputer,
            'milp': MILPDLCTComputer,
            'arx': ARXDLCTComputer,
        }
```

**3c. 重写 `analyze()` 的核心分发部分**（从 `# Extract round function and algorithm info` 到 `computer.compute(...)` 调用）：

将原逻辑替换为：

```python
        # Extract round function and algorithm info
        round_function = kwargs.get('round_function') or payload.get('roundFunction', {})
        algorithm_info = kwargs.get('algorithm_info') or payload.get('basicParams', {})

        # Normalize input: structuredConfig takes precedence over graph
        normalized: Optional[NormalizedDLCTInput] = None
        structured_config = kwargs.get('structured_config') or payload.get('structuredConfig')
        if structured_config is not None:
            normalized = normalize_structured_config(structured_config, algorithm_info)
            logger.info(f"Using structured input: structure={normalized.structure}")

        # Determine method if auto
        selected_method = method
        if method == 'auto':
            if normalized is not None:
                selected_method = self._select_method_from_structured(
                    structured_config, algorithm_info
                )
            else:
                selected_method = self._select_method(round_function, algorithm_info)
            logger.info(f"Auto-selected method: {selected_method}")

        # Instantiate the appropriate computer
        computer_class = self.computer_classes[selected_method]
        computer = computer_class(payload, self.config)

        logger.info(f"Starting DLCT analysis with {selected_method} method")

        # Build compute kwargs from normalized input
        compute_kwargs = dict(kwargs)
        if normalized is not None:
            if normalized.sbox_layer is not None:
                compute_kwargs['sbox_layer'] = normalized.sbox_layer
            if normalized.linear_layer is not None:
                compute_kwargs['linear_layer'] = normalized.linear_layer
            if normalized.arx is not None:
                compute_kwargs['arx'] = normalized.arx

        # Execute computation
        try:
            result = computer.compute(
                round_function=round_function,
                algorithm_info=algorithm_info,
                **compute_kwargs
            )
            # Attach structure/method selection info to result metadata
            result.metadata['structure'] = normalized.structure if normalized else None
            result.metadata['recommended_method'] = selected_method
            result.metadata['reasoning'] = self._build_reasoning(
                normalized, structured_config, round_function, selected_method
            )
            logger.info(
                f"DLCT analysis completed: success={result.success}, "
                f"weight={result.weight}"
            )
            return result
```

**3d. 新增 `_select_method_from_structured` 与 `_build_reasoning` 方法**（在 `_select_method` 之前插入）：

```python
    def _select_method_from_structured(
        self,
        structured_config: Dict,
        algorithm_info: Dict
    ) -> str:
        """按结构化配置的结构类型选择方法。"""
        structure = structured_config.get('structure', 'spn')
        if structure == 'sbox':
            return 'walsh'
        if structure == 'spn':
            return 'structural'
        if structure == 'arx':
            return 'arx'
        if structure == 'feistel':
            return 'structural'
        # 默认
        return 'milp'

    def _build_reasoning(
        self,
        normalized: Optional[NormalizedDLCTInput],
        structured_config: Optional[Dict],
        round_function: Dict,
        selected_method: str
    ) -> str:
        """构造人类可读的方法选择理由（教学展示用）。"""
        if normalized is not None:
            structure = normalized.structure
            if structure == 'sbox':
                n = len(normalized.sbox_layer) if normalized.sbox_layer else 0
                return f"单个 {n} 个 S盒，规模小，可用 Walsh 变换精确计算完整 DLCT 表"
            if structure == 'spn':
                n = len(normalized.sbox_layer) if normalized.sbox_layer else 0
                return f"检测到 {n} 个并行 S盒 + 线性扩散层，适用结构分解法（线性层转置传播掩码 + 乘积组合）"
            if structure == 'arx':
                return "ARX 结构（模加/旋转/XOR），无 S盒，适用分区技术或蒙特卡洛实验估计"
            return f"结构类型 {structure} 推荐方法 {selected_method}"
        # 图形输入路径：基于 S盒 检测
        if self._is_spn_structure(round_function):
            return "检测到 S盒节点，适用结构分解法"
        return f"按规模与结构推荐方法 {selected_method}"
```

**3e. 保留原有 `_select_method`、`_is_spn_structure` 不动**（图形输入路径仍用）。

- [ ] **Step 4: 运行测试确认通过**

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/test_dlct_analyzer.py -v 2>&1 | tail -20
```
Expected: 全部 PASS。

> **修复阈值透传（必要）**：当前 router 传 `bias_threshold`/`max_results`，但各计算机读取 `threshold`/`max_pairs`。在 `analyze()` 里、调用 `computer.compute` 之前补一行映射：

在 `compute_kwargs = dict(kwargs)` 之后加：

```python
        # 阈值/上限参数别名映射（router 用 bias_threshold/max_results）
        if 'bias_threshold' in compute_kwargs and 'threshold' not in compute_kwargs:
            compute_kwargs['threshold'] = compute_kwargs.pop('bias_threshold')
        if 'max_results' in compute_kwargs and 'max_pairs' not in compute_kwargs:
            compute_kwargs['max_pairs'] = compute_kwargs.pop('max_results')
```

并跑一遍全量 DLCT 测试确认无回归：

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/ -v 2>&1 | tail -20
```

- [ ] **Step 5: 提交**

```bash
git add backend/app/services/dlct/dlct_analyzer.py backend/tests/unit/dlct/test_dlct_analyzer.py
git commit -m "feat(dlct): analyzer normalizes structured input and selects method by structure"
```

---

## Task 8: 演示预设数据

**Files:**
- Create: `backend/app/services/dlct/presets.py`
- Test: Create `backend/tests/unit/dlct/test_presets.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/unit/dlct/test_presets.py`：

```python
"""Unit tests for DLCT demo presets."""

from backend.app.services.dlct.presets import DLCT_PRESETS, get_preset, list_presets


class TestDLCTPresets:
    def test_list_presets_has_three(self):
        names = list_presets()
        assert 'present_sbox' in names
        assert 'sms4_round' in names
        assert 'speck_round' in names

    def test_present_sbox_data(self):
        preset = get_preset('present_sbox')
        assert preset['structure'] == 'sbox'
        table = preset['structuredConfig']['sboxes'][0]['table']
        assert len(table) == 16
        # PRESENT S盒标准值校验
        assert table == [0xC, 0x5, 0x6, 0xB, 0x9, 0x0, 0xA, 0xD,
                         0x3, 0xE, 0xF, 0x8, 0x4, 0x7, 0x1, 0x2]

    def test_sms4_round_data(self):
        preset = get_preset('sms4_round')
        assert preset['structure'] == 'spn'
        sboxes = preset['structuredConfig']['sboxes']
        assert len(sboxes) == 4
        for sb in sboxes:
            assert sb['inputSize'] == 8
            assert len(sb['table']) == 256
        rotations = preset['structuredConfig']['linearLayer']['rotations']
        assert rotations == [0, 2, 10, 18, 24]

    def test_speck_round_data(self):
        preset = get_preset('speck_round')
        assert preset['structure'] == 'arx'
        arx = preset['structuredConfig']['arx']
        assert arx['bitwidth'] == 32
        assert arx['inputs'] == ['x', 'y']
        assert arx['outputs'] == ['x_p', 'y_p']
        assert len(arx['ops']) >= 3

    def test_unknown_preset_raises(self):
        try:
            get_preset('not_exist')
            assert False, "should raise KeyError"
        except KeyError:
            pass
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/test_presets.py -v 2>&1 | tail -15
```
Expected: `ModuleNotFoundError: No module named 'backend.app.services.dlct.presets'`

- [ ] **Step 3: 实现 presets**

创建 `backend/app/services/dlct/presets.py`：

```python
"""DLCT 演示预设数据。

内置修正后的正确算法数据，供学习演示开箱即用：
    - PRESENT S盒（4-bit，16 项）
    - SMS4 轮函数（4×8-bit S盒 + L 线性变换）
    - SPECK32 轮函数（ARX）
"""

from typing import Dict, List

# PRESENT S盒（标准公开参数）
PRESENT_SBOX = [0xC, 0x5, 0x6, 0xB, 0x9, 0x0, 0xA, 0xD,
                0x3, 0xE, 0xF, 0x8, 0x4, 0x7, 0x1, 0x2]

# SMS4 S盒（标准公开参数，256 项）
SMS4_SBOX = [
    0xd6, 0x90, 0xe9, 0xfe, 0xcc, 0xe1, 0x3d, 0xb7, 0x16, 0xb6, 0x14, 0xc2, 0x28, 0xfb, 0x2c, 0x05,
    0x2b, 0x67, 0x9a, 0x76, 0x2a, 0xbe, 0x04, 0xc3, 0xaa, 0x44, 0x13, 0x26, 0x49, 0x86, 0x06, 0x99,
    0x9c, 0x42, 0x50, 0xf4, 0x91, 0xef, 0x98, 0x7a, 0x33, 0x54, 0x0b, 0x43, 0xed, 0xcf, 0xac, 0x62,
    0xe4, 0xb3, 0x1c, 0xa9, 0xc9, 0x08, 0xe8, 0x95, 0x80, 0xdf, 0x94, 0xfa, 0x75, 0x8f, 0x3f, 0xa6,
    0x47, 0x07, 0xa7, 0xfc, 0xf3, 0x73, 0x17, 0xba, 0x83, 0x59, 0x3c, 0x19, 0xe6, 0x85, 0x4f, 0xa8,
    0x68, 0x6b, 0x81, 0xb2, 0x71, 0x64, 0xda, 0x8b, 0xf8, 0xeb, 0x0f, 0x4b, 0x70, 0x56, 0x9d, 0x35,
    0x1e, 0x24, 0x0e, 0x5e, 0x63, 0x58, 0xd1, 0xa2, 0x25, 0x22, 0x7c, 0x3b, 0x01, 0x21, 0x78, 0x87,
    0xd4, 0x00, 0x46, 0x57, 0x9f, 0xd3, 0x27, 0x52, 0x4c, 0x36, 0x02, 0xe7, 0xa0, 0xc4, 0xc8, 0x9e,
    0xea, 0xbf, 0x8a, 0xd2, 0x40, 0xc7, 0x38, 0xb5, 0xa3, 0xf7, 0xf2, 0xce, 0xf9, 0x61, 0x15, 0xa1,
    0xe0, 0xae, 0x5d, 0xa4, 0x9b, 0x34, 0x1a, 0x55, 0xad, 0x93, 0x32, 0x30, 0xf5, 0x8c, 0xb1, 0xe3,
    0x1d, 0xf6, 0xe2, 0x2e, 0x82, 0x66, 0xca, 0x60, 0xc0, 0x29, 0x23, 0xab, 0x0d, 0x53, 0x4e, 0x6f,
    0xd5, 0xdb, 0x37, 0x45, 0xde, 0xfd, 0x8e, 0x2f, 0x03, 0xff, 0x6a, 0x72, 0x6d, 0x6c, 0x5b, 0x51,
    0x8d, 0x1b, 0xaf, 0x92, 0xbb, 0xdd, 0xbc, 0x7f, 0x11, 0xd9, 0x5c, 0x41, 0x1f, 0x10, 0x5a, 0xd8,
    0x0a, 0xc1, 0x31, 0x88, 0xa5, 0xcd, 0x7b, 0xbd, 0x2d, 0x74, 0xd0, 0x12, 0xb8, 0xe5, 0xb4, 0xb0,
    0x89, 0x69, 0x97, 0x4a, 0x0c, 0x96, 0x77, 0x7e, 0x65, 0xb9, 0xf1, 0x09, 0xc5, 0x6e, 0xc6, 0x84,
    0x18, 0xf0, 0x7d, 0xec, 0x3a, 0xdc, 0x4d, 0x20, 0x79, 0xee, 0x5f, 0x3e, 0xd7, 0xcb, 0x39, 0x48,
]

# SPECK32 轮函数（标准参数：α=7, β=2，32-bit 模加）
SPECK32_ARX = {
    'bitwidth': 32,
    'inputs': ['x', 'y'],
    'outputs': ['x_p', 'y_p'],
    'ops': [
        {'op': 'rotate', 'input': 'x', 'output': 'x_r', 'shift': 7, 'direction': 'right'},
        {'op': 'modadd', 'inputs': ['x_r', 'y'], 'output': 'x_p'},
        {'op': 'rotate', 'input': 'y', 'output': 'y_l', 'shift': 2, 'direction': 'left'},
        {'op': 'xor', 'inputs': ['x_p', 'y_l'], 'output': 'y_p'},
    ],
}

DLCT_PRESETS: Dict[str, Dict] = {
    'present_sbox': {
        'name': 'PRESENT S盒',
        'structure': 'sbox',
        'description': '4-bit PRESENT S盒，单 S盒 DLCT（Walsh 变换，完整表）',
        'structuredConfig': {
            'structure': 'sbox',
            'sboxes': [{'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX}],
        },
        'basicParams': {
            'algorithmName': 'PRESENT S-box',
            'roundNum': 1,
            'blockSize': 4,
            'branchNum': 1,
        },
    },
    'sms4_round': {
        'name': 'SMS4 轮函数',
        'structure': 'spn',
        'description': 'SMS4 轮函数 T=L∘τ：4×8bit S盒 + 32bit 线性变换 L(B)=B⊕B<<<2⊕B<<<10⊕B<<<18⊕B<<<24',
        'structuredConfig': {
            'structure': 'spn',
            'sboxes': [
                {'inputSize': 8, 'outputSize': 8, 'table': SMS4_SBOX},
                {'inputSize': 8, 'outputSize': 8, 'table': SMS4_SBOX},
                {'inputSize': 8, 'outputSize': 8, 'table': SMS4_SBOX},
                {'inputSize': 8, 'outputSize': 8, 'table': SMS4_SBOX},
            ],
            'linearLayer': {
                'type': 'xor_rotations',
                'rotations': [0, 2, 10, 18, 24],
                'bitwidth': 32,
            },
        },
        'basicParams': {
            'algorithmName': 'SMS4 round',
            'roundNum': 1,
            'blockSize': 32,
            'branchNum': 4,
        },
    },
    'speck_round': {
        'name': 'SPECK32 轮函数',
        'structure': 'arx',
        'description': 'SPECK32 轮函数（ARX）：x\'=ROR(x,7)⊞y; y\'=ROL(y,2)⊕x\'',
        'structuredConfig': {
            'structure': 'arx',
            'arx': SPECK32_ARX,
        },
        'basicParams': {
            'algorithmName': 'SPECK32 round',
            'roundNum': 1,
            'blockSize': 64,
            'branchNum': 2,
        },
    },
}


def list_presets() -> List[str]:
    """返回预设 ID 列表。"""
    return list(DLCT_PRESETS.keys())


def get_preset(preset_id: str) -> Dict:
    """按 ID 获取预设。"""
    if preset_id not in DLCT_PRESETS:
        raise KeyError(f"Unknown DLCT preset: {preset_id}")
    return DLCT_PRESETS[preset_id]
```

- [ ] **Step 4: 运行测试确认通过**

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/test_presets.py -v 2>&1 | tail -15
```
Expected: 全部 PASS。

> **SMS4 S盒数据核对**：上面 256 项为标准 SMS4 S盒。若无法逐项核对，可临时用 `list(range(256))` 代替并在测试断言中放宽（测试只检查长度与结构，不检查具体值），但演示时推荐用标准数据。请在实现时用标准 SMS4 S盒数据核对一遍（网上公开资料），确保演示正确。

- [ ] **Step 5: 提交**

```bash
git add backend/app/services/dlct/presets.py backend/tests/unit/dlct/test_presets.py
git commit -m "feat(dlct): add PRESENT/SMS4/SPECK demo presets"
```

---

## Task 9: Router — structuredConfig 透传、presets 端点、methodSelection 响应

**Files:**
- Modify: `backend/app/api/dlct_router.py`
- Modify: `backend/app/schemas/dlct_schema.py`
- Test: Modify `backend/tests/unit/dlct/test_dlct_router.py`

- [ ] **Step 1: 读现有路由测试，确认结构**

```bash
cd /home/asuka/CryptoPlatform/backend
sed -n '1,60p' tests/unit/dlct/test_dlct_router.py
```

- [ ] **Step 2: 写失败测试**

在 `backend/tests/unit/dlct/test_dlct_router.py` 中追加（先用 `from fastapi.testclient import TestClient`，参考现有测试的 app 导入方式）：

```python
def test_presets_endpoint(test_client):
    resp = test_client.get("/analyze/dlct/presets")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    names = [p['id'] for p in data]
    assert 'present_sbox' in names
    assert 'sms4_round' in names
    assert 'speck_round' in names


def test_dlct_structured_input_endpoint(test_client):
    payload = {
        'basicParams': {
            'algorithmName': 'PRESENT S-box',
            'roundNum': 1,
            'blockSize': 4,
            'branchNum': 1,
        },
        'roundFunction': {'nodes': [], 'edges': []},
        'analysisScope': 'sbox',
        'computationMethod': 'walsh',
        'biasThreshold': 0.3,
        'maxResults': 10,
        'structuredConfig': {
            'structure': 'sbox',
            'sboxes': [{
                'inputSize': 4,
                'outputSize': 4,
                'table': [0xC, 0x5, 0x6, 0xB, 0x9, 0x0, 0xA, 0xD,
                          0x3, 0xE, 0xF, 0x8, 0x4, 0x7, 0x1, 0x2],
            }],
        },
    }
    resp = test_client.post("/analyze/dlct", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data['status'] == 'success'
    assert data['methodSelection'] is not None
    assert data['methodSelection']['recommendedMethod'] == 'walsh'
    assert len(data['highBiasPairs']) > 0
```

> 若现有测试文件没有 `test_client` fixture，先看它怎么构造 client（通常是 `from app.main import app; client = TestClient(app)`），按同样方式写 fixture 或直接内联。

- [ ] **Step 3: 运行测试确认失败**

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/test_dlct_router.py -v 2>&1 | tail -20
```
Expected: `test_presets_endpoint` 404；`test_dlct_structured_input_endpoint` 500 或 methodSelection 缺失。

- [ ] **Step 4: 实现 router**

修改 `backend/app/api/dlct_router.py`：

**4a. import 增加 presets：**

```python
from services.dlct.presets import list_presets, get_preset
```

**4b. `analyze_dlct` 内，payload 增加 structuredConfig，kwargs 增加 structured_config：**

在 `# Prepare payload` 处改为：

```python
        # Prepare payload
        payload = {
            'basicParams': request.basicParams,
            'roundFunction': request.roundFunction,
            'structuredConfig': request.structuredConfig.model_dump() if request.structuredConfig else None,
        }
```

在 `# Prepare kwargs for analysis` 处，`kwargs` 字典增加：

```python
        kwargs = {
            'bias_threshold': request.biasThreshold,
            'max_results': request.maxResults,
            'analysis_scope': request.analysisScope.value,
            'structured_config': request.structuredConfig.model_dump() if request.structuredConfig else None,
        }
```

**4c. `_convert_result_to_response` 增加 methodSelection：**

在 `metadata` 构建之后、`return DLCTAnalysisResponse(...)` 之前，构造 methodSelection 并加入响应参数：

```python
    # Build method selection info
    method_selection = None
    detected_structure = result.metadata.get('structure')
    recommended = result.metadata.get('recommended_method', computation_method)
    reasoning = result.metadata.get('reasoning', '')
    if detected_structure is not None or recommended is not None:
        method_selection = {
            'detectedStructure': detected_structure or 'unknown',
            'recommendedMethod': recommended,
            'reasoning': reasoning,
        }
```

并把 `methodSelection=method_selection` 加入 `DLCTAnalysisResponse(...)` 构造。

**4d. 新增 presets 端点**（在 `get_dlct_methods` 之后）：

```python
@router.get("/dlct/presets")
async def get_dlct_presets():
    """
    Get built-in DLCT demo presets.

    Returns a list of preset dictionaries, each containing a structured
    config ready for DLCT analysis.
    """
    presets = []
    for preset_id in list_presets():
        preset = get_preset(preset_id)
        presets.append({
            'id': preset_id,
            'name': preset['name'],
            'structure': preset['structure'],
            'description': preset['description'],
            'basicParams': preset['basicParams'],
            'structuredConfig': preset['structuredConfig'],
        })
    return presets
```

**4e. schema 里 `DLCTAnalysisResponse` 已有 `methodSelection` 字段（Task 1 已加）。确认 `DLCTComputationMethod` 增加 `arx` 枚举值：**

在 `backend/app/schemas/dlct_schema.py` 的 `DLCTComputationMethod` 中增加：

```python
    ARX = "arx"                      # ARX 模加/实验估计
```

- [ ] **Step 5: 运行测试确认通过 + 全量回归**

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/ -v 2>&1 | tail -25
```
Expected: 全部 PASS（含既有测试）。

- [ ] **Step 6: 提交**

```bash
git add backend/app/api/dlct_router.py backend/app/schemas/dlct_schema.py backend/tests/unit/dlct/test_dlct_router.py
git commit -m "feat(dlct): wire structuredConfig, methodSelection response and presets endpoint"
```

---

## Task 10: 前端 API 层 dlct.ts

**Files:**
- Modify: `frontend/src/api/analyze/dlct.ts`

- [ ] **Step 1: 更新类型与函数**

修改 `frontend/src/api/analyze/dlct.ts`：

**1a. 请求接口增加 `structuredConfig` 与 `analysisScope` 增加可选：**

```typescript
export interface SBoxDef {
  inputSize: number
  outputSize: number
  table: number[]
}

export interface LinearLayerConfig {
  type: 'none' | 'matrix' | 'permutation' | 'xor_rotations'
  matrix?: number[][]
  permTable?: number[]
  rotations?: number[]
  bitwidth?: number
}

export interface ARXOp {
  op: 'modadd' | 'rotate' | 'xor'
  inputs?: string[]
  input?: string
  output: string
  shift?: number
  direction?: string
}

export interface ARXConfig {
  bitwidth: number
  inputs: string[]
  outputs: string[]
  ops: ARXOp[]
}

export interface StructuredConfig {
  structure: 'sbox' | 'spn' | 'arx' | 'feistel'
  sboxes?: SBoxDef[]
  linearLayer?: LinearLayerConfig
  arx?: ARXConfig
}
```

在 `DLCTAnalysisRequest` 接口增加：

```typescript
  structuredConfig?: StructuredConfig
```

并修改 `computationMethod` 类型，加入 `'arx'`：

```typescript
  computationMethod: 'walsh' | 'structural' | 'milp' | 'arx' | 'auto'
```

**1b. 响应接口增加 `methodSelection`：**

```typescript
export interface MethodSelection {
  detectedStructure: string
  recommendedMethod: string
  reasoning: string
}
```

在 `DLCTAnalysisResponse` 增加：

```typescript
  methodSelection?: MethodSelection
```

**1c. 预设接口与获取函数：**

```typescript
export interface DLCTPreset {
  id: string
  name: string
  structure: string
  description: string
  basicParams: DLCTAnalysisRequest['basicParams']
  structuredConfig: StructuredConfig
}

export async function getDLCTPresets(): Promise<DLCTPreset[]> {
  const response = await apiClient.get('/analyze/dlct/presets')
  return response.data
}
```

- [ ] **Step 2: 提交**

```bash
git add frontend/src/api/analyze/dlct.ts
git commit -m "feat(frontend): add DLCT structured config, presets and methodSelection types"
```

---

## Task 11: 前端 Store useDLCTStore 扩展

**Files:**
- Modify: `frontend/src/stores/useDLCTStore.ts`

- [ ] **Step 1: 扩展 state**

修改 `frontend/src/stores/useDLCTStore.ts`：

**1a. 增加 import：**

```typescript
import type { StructuredConfig, DLCTAnalysisResponse } from '@/api/analyze/dlct'
```

**1a'. 修改现有 `computationMethod` ref 的类型联合，加入 `'arx'`（原文件第 41 行附近）：**

```typescript
  const computationMethod = ref<'walsh' | 'structural' | 'milp' | 'arx' | 'auto'>('auto')
```

**1b. 在现有 state 后新增：**

```typescript
  // ==================== 结构化输入 ====================

  /**
   * 输入方式：graph（图形） | structured（结构化参数）
   */
  const inputChannel = ref<'graph' | 'structured'>('graph')

  /**
   * 结构化参数配置
   */
  const structuredConfig = ref<StructuredConfig | null>(null)

  /**
   * 当前选中的演示预设 ID
   */
  const presetName = ref('')

  // ==================== 分析结果 ====================

  /**
   * 分析结果
   */
  const result = ref<DLCTAnalysisResponse | null>(null)

  /**
   * 方法选择理由
   */
  const methodSelection = ref<{ detectedStructure: string; recommendedMethod: string; reasoning: string } | null>(null)

  // ==================== Actions ====================

  /**
   * 应用演示预设
   */
  function applyPreset(preset: {
    name: string
    basicParams: { algorithmName: string; roundNum: number; blockSize: number; branchNum: number }
    structuredConfig: StructuredConfig
  }) {
    presetName.value = preset.name
    structuredConfig.value = preset.structuredConfig
    basicParams.value = {
      algorithmName: preset.basicParams.algorithmName,
      roundNum: preset.basicParams.roundNum,
      blockSize: preset.basicParams.blockSize,
      branchNum: preset.basicParams.branchNum
    }
    // 结构决定默认方法
    const structure = preset.structuredConfig.structure
    if (structure === 'sbox') computationMethod.value = 'walsh'
    else if (structure === 'spn') computationMethod.value = 'structural'
    else if (structure === 'arx') computationMethod.value = 'arx'
  }

  /**
   * 设置分析结果
   */
  function setResult(res: DLCTAnalysisResponse | null) {
    result.value = res
    methodSelection.value = res?.methodSelection ?? null
  }
```

**1c. `reset()` 里补充重置：**

```typescript
    inputChannel.value = 'graph'
    structuredConfig.value = null
    presetName.value = ''
    result.value = null
    methodSelection.value = null
```

**1d. `return` 里补充导出：**

```typescript
    inputChannel,
    structuredConfig,
    presetName,
    result,
    methodSelection,
    applyPreset,
    setResult,
```

- [ ] **Step 2: 类型检查**

```bash
cd /home/asuka/CryptoPlatform/frontend
npx vue-tsc --noEmit 2>&1 | tail -20
```
Expected: 无新增错误（若有无关历史错误可忽略，确认没有引用 useDLCTStore 的报错）。

- [ ] **Step 3: 提交**

```bash
git add frontend/src/stores/useDLCTStore.ts
git commit -m "feat(frontend): extend DLCT store with structured input and result state"
```

---

## Task 12: 前端面板 — 结果展示接线

**Files:**
- Modify: `frontend/src/views/analysis-modes/DLCTModePanel.vue`

- [ ] **Step 1: 模板增加结果区**

在 `DLCTModePanel.vue` 的 `</ConfigPageLayout>` 之前（即 template 的 content/summary 之后、根 div 内），追加结果区：

```html
      <!-- 结果区 -->
      <template v-if="store.result">
        <div class="result-section">
          <ConfigCard title="分析结果" cardId="dlct-result" :index="4">
            <!-- 方法选择理由 -->
            <div v-if="store.methodSelection" class="method-selection-banner">
              <el-tag type="success" effect="dark" size="large">
                方法: {{ methodLabel(store.methodSelection.recommendedMethod) }}
              </el-tag>
              <span class="reasoning">{{ store.methodSelection.reasoning }}</span>
            </div>

            <el-divider />

            <!-- 高偏差对列表 -->
            <DLCTBiasList :data="store.result.highBiasPairs" />

            <!-- DLCT 表热力图（仅当后端返回完整表时） -->
            <div v-if="store.result.dlctTable" class="heatmap-block">
              <DLCTTableHeatmap
                :table="store.result.dlctTable"
                :metadata="{
                  inputSize: store.result.metadata.inputSize,
                  outputSize: store.result.metadata.outputSize,
                  algorithmName: store.result.metadata.algorithmName
                }"
              />
            </div>

            <div class="execution-meta">
              <el-tag type="info" size="small">耗时: {{ store.result.executionTime }}s</el-tag>
              <el-tag type="info" size="small">方法: {{ store.result.computationMethod }}</el-tag>
              <el-tag type="info" size="small">高偏差对数: {{ store.result.highBiasPairs.length }}</el-tag>
            </div>
          </ConfigCard>
        </div>
      </template>
```

> 注意：`DLCTTableHeatmap` 的 `metadata` prop 类型要求 `inputSize`/`outputSize`/`algorithmName` 都是 number/string。当前后端 metadata 里未必有 `inputSize`/`outputSize`。为稳妥，用 `(store.result.metadata as any).inputSize ?? 0` 兜底，见 Step 3 script 中的 helper。模板里直接用 `store.result.metadata.inputSize` 可能 undefined——改为调用 helper 函数或 `??` 表达式。

**Step 1 修订**——用兜底表达式替换模板中直接访问：

```html
                :metadata="{
                  inputSize: (store.result.metadata as any)?.inputSize ?? 0,
                  outputSize: (store.result.metadata as any)?.outputSize ?? 0,
                  algorithmName: (store.result.metadata as any)?.algorithmName ?? store.result.basicParams?.algorithmName ?? ''
                }"
```

- [ ] **Step 2: script 增加 import 与 helper**

在 `<script setup lang="ts">` 中：

**2a. import 组件：**

```typescript
import DLCTBiasList from '@/components/dlct/DLCTBiasList.vue'
import DLCTTableHeatmap from '@/components/dlct/DLCTTableHeatmap.vue'
```

**2b. 增加 helper：**

```typescript
function methodLabel(method: string): string {
  const labels: Record<string, string> = {
    auto: '自动选择',
    walsh: 'Walsh 变换',
    structural: '结构分解',
    milp: 'MILP 搜索',
    arx: 'ARX 实验估计'
  }
  return labels[method] || method
}
```

- [ ] **Step 3: `handleExecute` 里保存结果**

把 `handleExecute` 改为保存响应到 store：

```typescript
async function handleExecute() {
  loading.value = true
  try {
    const request = {
      basicParams: store.basicParams,
      roundFunction: store.roundFunction,
      analysisScope: store.analysisScope,
      computationMethod: store.computationMethod,
      biasThreshold: store.biasThreshold,
      maxResults: store.maxResults,
      solverConfig: store.solverConfig,
      structuredConfig: store.inputChannel === 'structured' ? store.structuredConfig ?? undefined : undefined
    }

    const result = await analyzeDLCT(request as any)
    store.setResult(result)
    ElMessage.success(`分析完成：找到 ${result.highBiasPairs.length} 个高偏差对`)
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '分析失败')
  } finally {
    loading.value = false
  }
}
```

- [ ] **Step 4: style 增加结果区样式**

在 `<style lang="scss" scoped>` 末尾追加：

```scss
.result-section {
  margin-top: $spacing-lg;
}

.method-selection-banner {
  display: flex;
  align-items: center;
  gap: $spacing-md;
  padding: $spacing-md;
  background: var(--el-color-success-light-9);
  border-radius: var(--radius-md);
  margin-bottom: $spacing-md;

  .reasoning {
    font-size: $font-size-base;
    color: $color-text-secondary-dark;
  }
}

.heatmap-block {
  margin-top: $spacing-lg;
}

.execution-meta {
  margin-top: $spacing-md;
  display: flex;
  gap: $spacing-sm;
  flex-wrap: wrap;
}
```

- [ ] **Step 5: 类型检查**

```bash
cd /home/asuka/CryptoPlatform/frontend
npx vue-tsc --noEmit 2>&1 | grep -i "dlct\|DLCTModePanel" | head -20
```
Expected: 无 DLCT 相关错误。

- [ ] **Step 6: 提交**

```bash
git add frontend/src/views/analysis-modes/DLCTModePanel.vue
git commit -m "feat(frontend): wire DLCT result display into panel with method reasoning"
```

---

## Task 13: 前端面板 — 结构化输入卡片 + 演示预设下拉

**Files:**
- Modify: `frontend/src/views/analysis-modes/DLCTModePanel.vue`

- [ ] **Step 1: 模板增加「输入方式」卡片**

在「计算方法」卡片之后、`</template #content>` 之前插入：

```html
        <ConfigCard title="输入方式" cardId="dlct-input-channel" :index="3">
          <OptionCards
            v-model="store.inputChannel"
            :options="inputChannelOptions"
          />

          <!-- 结构化输入 -->
          <div v-if="store.inputChannel === 'structured'" class="structured-input-panel">
            <el-select
              v-model="store.presetName"
              placeholder="选择演示预设"
              class="preset-select"
              @change="handlePresetChange"
            >
              <el-option
                v-for="p in presets"
                :key="p.id"
                :label="`${p.name}（${structureLabel(p.structure)}）`"
                :value="p.id"
              />
            </el-select>

            <el-alert
              v-if="store.presetName"
              type="info"
              :closable="false"
              :title="currentPresetDescription"
              class="preset-desc"
            />

            <div v-if="store.structuredConfig" class="structured-preview">
              <el-divider content-position="left">结构化配置预览</el-divider>
              <el-input
                type="textarea"
                :rows="6"
                :model-value="JSON.stringify(store.structuredConfig, null, 2)"
                readonly
              />
            </div>
          </div>
        </ConfigCard>
```

> 注意：原「分析参数」卡片的 index 会与新增卡片冲突。将「分析参数」的 `:index="4"` 保留（新增卡片用 3），原有「分析范围」=1、「计算方法」=2，需确认 index 顺序连续即可。

- [ ] **Step 2: script 增加预设逻辑**

**2a. import：**

```typescript
import { getDLCTPresets, type DLCTPreset } from '@/api/analyze/dlct'
```

**2b. state：**

```typescript
const presets = ref<DLCTPreset[]>([])
const currentPresetDescription = ref('')
```

**2c. 选项与 helper：**

```typescript
const inputChannelOptions = [
  {
    value: 'graph',
    label: '图形输入',
    desc: '使用画布上的轮函数图结构'
  },
  {
    value: 'structured',
    label: '结构化参数',
    desc: '直接填写 S盒表、线性层、ARX 操作，或选择演示预设'
  }
]

function structureLabel(structure: string): string {
  const labels: Record<string, string> = {
    sbox: 'S盒',
    spn: 'SPN',
    arx: 'ARX',
    feistel: 'Feistel'
  }
  return labels[structure] || structure
}

async function loadPresets() {
  try {
    presets.value = await getDLCTPresets()
  } catch (e) {
    console.warn('加载 DLCT 预设失败', e)
  }
}

function handlePresetChange(presetId: string) {
  const preset = presets.value.find(p => p.id === presetId)
  if (!preset) return
  store.applyPreset(preset as any)
  currentPresetDescription.value = preset.description
}
```

**2d. `onMounted` 加载预设：**

```typescript
import { onMounted } from 'vue'

onMounted(loadPresets)
```

- [ ] **Step 3: style 增加样式**

```scss
.structured-input-panel {
  margin-top: $spacing-md;

  .preset-select {
    width: 100%;
  }

  .preset-desc {
    margin-top: $spacing-sm;
  }

  .structured-preview {
    margin-top: $spacing-md;
  }
}
```

- [ ] **Step 4: 类型检查**

```bash
cd /home/asuka/CryptoPlatform/frontend
npx vue-tsc --noEmit 2>&1 | grep -i "DLCTModePanel\|dlct" | head -20
```
Expected: 无 DLCT 相关错误。

- [ ] **Step 5: 提交**

```bash
git add frontend/src/views/analysis-modes/DLCTModePanel.vue
git commit -m "feat(frontend): add structured input card with demo preset selector"
```

---

## Task 14: 端到端验证（手动）

**Files:** 无代码改动

- [ ] **Step 1: 启动后端**

```bash
cd /home/asuka/CryptoPlatform/backend
uvicorn app.main:app --reload --port 8000
```

- [ ] **Step 2: 启动前端**

```bash
cd /home/asuka/CryptoPlatform/frontend
npm run dev
```

- [ ] **Step 3: 手动验证三个演示预设**

1. 进入「DLCT 分析」页面。
2. **PRESENT S盒**：输入方式=结构化参数，选 PRESENT S盒 → 启动分析。确认：方法=Walsh 变换，展示方法理由，高偏差对列表 + DLCT 表热力图出现。
3. **SMS4 轮函数**：选 SMS4 → 启动。确认：方法=结构分解，展示理由，高偏差对列表出现（热力图因无完整表不显示，属正常）。
4. **SPECK32 轮函数**：选 SPECK → 启动。确认：方法=ARX 实验估计，展示理由，高偏差对列表出现。

- [ ] **Step 4: 用 curl 冒烟测试三个预设（可选）**

```bash
PRESET=$(curl -s http://localhost:8000/analyze/dlct/presets)
echo "$PRESET" | python3 -c "import sys,json; d=json.load(sys.stdin); print([p['id'] for p in d])"
```

用返回的 present_sbox structuredConfig 构造 POST 请求验证端点返回 200。

- [ ] **Step 5: 全量后端测试回归**

```bash
cd /home/asuka/CryptoPlatform/backend
python -m pytest tests/unit/dlct/ -v 2>&1 | tail -15
```
Expected: 全部 PASS。

---

## 自审记录

**Spec 覆盖核对：**
- 结构化参数输入 → Task 1/3/9/10/13 ✅
- SMS4 组合线性层（xor_rotations）→ Task 2/4 ✅
- ARX 模加 DLCT + 实验估计 → Task 5/6/7 ✅
- 演示预设数据 → Task 8/9/13 ✅
- 方法选择理由（教学展示）→ Task 7/9/12 ✅
- 前端结果接线 → Task 12 ✅
- 阈值透传修复 → Task 7 ✅
- 错误处理（表长/结构不支持/arx 降级）→ Task 3/6/9 ✅

**类型一致性：** `structuredConfig.structure` 统一为 `'sbox'|'spn'|'arx'|'feistel'`；`recommendedMethod` 统一为 `'walsh'|'structural'|'milp'|'arx'`；ARX 配置键 `inputs/outputs/ops/bitwidth` 在后端 `ARXConfig`、`input_normalizer`、`ARXDLCTComputer`、前端 `ARXConfig` 四处一致。

**范围：** 本计划仅覆盖 P0（演示必需）。P1（Walsh 整轮扩展、Feistel、直接枚举、多轮广义 DLCT）与 P2 不在本计划内，需另立计划。

---

## 执行交接

计划已保存。请选择执行方式（见对话）。
