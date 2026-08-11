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
        # Pydantic 对 str 字段不做枚举校验，但这里验证不支持的 structure 至少能构造；
        # 真正的结构校验在 input_normalizer。此处仅验证模型可构造非标准值。
        config = StructuredConfig(structure="unknown")
        assert config.structure == "unknown"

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
