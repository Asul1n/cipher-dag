"""
Unit tests for DLCT router endpoints.

Tests the API endpoints for DLCT analysis functionality.
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch, AsyncMock
import asyncio

# Import router and models
from cipher_dag.api.dlct_router import (
    router,
    analyze_dlct,
    get_dlct_methods,
    _convert_result_to_response
)
from cipher_dag.schemas.dlct_schema import (
    DLCTAnalysisRequest,
    DLCTAnalysisScope,
    DLCTComputationMethod
)
from cipher_dag.services.dlct.base_dlct_computer import DLCTResult
from cipher_dag.services.dlct.exceptions import (
    DLCTValidationError,
    DLCTComputationError,
    DLCTTimeoutError,
    DLCTResourceError
)


class TestDLCTRouter:
    """Test suite for DLCT router endpoints."""

    @pytest.fixture
    def sample_request(self):
        """Create a sample DLCT analysis request."""
        return DLCTAnalysisRequest(
            basicParams={
                "algorithmName": "TestCipher",
                "roundNum": 1,
                "blockSize": 16,
                "branchNum": 4
            },
            roundFunction={
                "nodes": [
                    {"id": "x0", "type": "input"},
                    {"id": "x1", "type": "output"}
                ],
                "edges": [
                    {"source": "x0", "target": "x1", "label": "S"}
                ]
            },
            analysisScope=DLCTAnalysisScope.ROUND,
            computationMethod=DLCTComputationMethod.AUTO,
            biasThreshold=0.1,
            maxResults=10
        )

    @pytest.fixture
    def sample_result(self):
        """Create a sample DLCT result."""
        return DLCTResult(
            success=True,
            probability=0.25,
            weight=2,
            trail=[{"id": "x0", "value": 1}],
            constraints=["constraint1"],
            metadata={
                "algorithmName": "TestCipher",
                "roundNum": 1,
                "blockSize": 16,
                "branchNum": 4,
                "method": "walsh",
                "high_bias_pairs": [
                    {
                        "delta": 0,
                        "lambda_mask": 0,
                        "dlct_value": 0.5,
                        "normalized_bias": 0.25
                    }
                ]
            }
        )

    def test_router_configuration(self):
        """Test router configuration."""
        assert router.prefix == ""
        assert "DLCT Analysis" in router.tags

        # Check routes（/analyze 前缀在 main.py 挂载 api_router 时统一添加）
        routes = [route.path for route in router.routes]
        assert '/dlct' in routes
        assert '/dlct/methods' in routes

    def test_convert_result_to_response(self, sample_result):
        """Test conversion of DLCTResult to DLCTAnalysisResponse."""
        response = _convert_result_to_response(
            result=sample_result,
            task_id="test-task-id",
            computation_method="auto",
            analysis_scope="round",
            execution_time=1.23,
            bias_threshold=0.1
        )

        assert response.taskId == "test-task-id"
        assert response.status == "success"
        assert response.computationMethod == "walsh"  # From metadata
        assert response.analysisScope == "round"
        assert response.executionTime == 1.23
        assert len(response.highBiasPairs) == 1

        # Check high bias pair
        pair = response.highBiasPairs[0]
        assert pair.delta == 0
        assert pair.lambdaMask == 0
        assert pair.deltaHex == "0x0"
        assert pair.lambdaHex == "0x0"
        assert pair.dlctValue == 0.5
        assert pair.normalizedBias == 0.25
        assert pair.rank == 1

    @pytest.mark.asyncio
    async def test_get_dlct_methods(self):
        """Test GET /analyze/dlct/methods endpoint."""
        # This is a simple test - just verify it returns a list
        methods = await get_dlct_methods()

        assert isinstance(methods, list)
        assert len(methods) > 0

        # Check method structure
        for method in methods:
            assert "name" in method
            assert "displayName" in method
            assert "description" in method
            assert "applicableScenarios" in method

        # Check that auto method is included
        method_names = [m["name"] for m in methods]
        assert "auto" in method_names
        assert "walsh" in method_names
        assert "structural" in method_names
        assert "milp" in method_names

    @pytest.mark.asyncio
    async def test_analyze_dlct_success(self, sample_request, sample_result):
        """Test successful DLCT analysis."""
        # Mock the analyzer
        with patch('cipher_dag.api.dlct_router.DLCTAnalyzer') as MockAnalyzer:
            mock_analyzer_instance = Mock()
            mock_analyzer_instance.analyze.return_value = sample_result
            MockAnalyzer.return_value = mock_analyzer_instance

            # Call the endpoint
            response = await analyze_dlct(sample_request)

            # Verify response
            assert response.status == "success"
            assert response.computationMethod in ["auto", "walsh", "structural", "milp"]
            assert response.executionTime >= 0

    @pytest.mark.asyncio
    async def test_analyze_dlct_validation_error(self, sample_request):
        """Test DLCT analysis with validation error."""
        with patch('cipher_dag.api.dlct_router.DLCTAnalyzer') as MockAnalyzer:
            mock_analyzer_instance = Mock()
            mock_analyzer_instance.analyze.side_effect = DLCTValidationError("Invalid parameters")
            MockAnalyzer.return_value = mock_analyzer_instance

            # Should raise HTTPException with 400
            from fastapi import HTTPException
            with pytest.raises(HTTPException) as exc_info:
                await analyze_dlct(sample_request)

            assert exc_info.value.status_code == 400

    @pytest.mark.asyncio
    async def test_analyze_dlct_timeout_error(self, sample_request):
        """Test DLCT analysis with timeout error."""
        with patch('cipher_dag.api.dlct_router.DLCTAnalyzer') as MockAnalyzer:
            mock_analyzer_instance = Mock()
            mock_analyzer_instance.analyze.side_effect = DLCTTimeoutError("Computation timeout")
            MockAnalyzer.return_value = mock_analyzer_instance

            # Should raise HTTPException with 408
            from fastapi import HTTPException
            with pytest.raises(HTTPException) as exc_info:
                await analyze_dlct(sample_request)

            assert exc_info.value.status_code == 408

    @pytest.mark.asyncio
    async def test_analyze_dlct_resource_error(self, sample_request):
        """Test DLCT analysis with resource error."""
        with patch('cipher_dag.api.dlct_router.DLCTAnalyzer') as MockAnalyzer:
            mock_analyzer_instance = Mock()
            mock_analyzer_instance.analyze.side_effect = DLCTResourceError("Insufficient memory")
            MockAnalyzer.return_value = mock_analyzer_instance

            # Should raise HTTPException with 503
            from fastapi import HTTPException
            with pytest.raises(HTTPException) as exc_info:
                await analyze_dlct(sample_request)

            assert exc_info.value.status_code == 503

    @pytest.mark.asyncio
    async def test_analyze_dlct_computation_error(self, sample_request):
        """Test DLCT analysis with computation error."""
        with patch('cipher_dag.api.dlct_router.DLCTAnalyzer') as MockAnalyzer:
            mock_analyzer_instance = Mock()
            mock_analyzer_instance.analyze.side_effect = DLCTComputationError("Computation failed")
            MockAnalyzer.return_value = mock_analyzer_instance

            # Should raise HTTPException with 500
            from fastapi import HTTPException
            with pytest.raises(HTTPException) as exc_info:
                await analyze_dlct(sample_request)

            assert exc_info.value.status_code == 500


class TestDLCTValuePairConversion:
    """Test suite for DLCTValuePair conversion."""

    def test_pair_with_hex_conversion(self):
        """Test conversion with hexadecimal representation."""
        from cipher_dag.schemas.dlct_schema import DLCTValuePair

        pair = DLCTValuePair(
            delta=255,
            lambdaMask=16,
            deltaHex="0xff",
            lambdaHex="0x10",
            dlctValue=0.125,
            normalizedBias=0.25,
            rank=1
        )

        assert pair.delta == 255
        assert pair.lambdaMask == 16
        assert pair.deltaHex == "0xff"
        assert pair.lambdaHex == "0x10"

    def test_pair_ranking(self):
        """Test that pairs are ranked correctly."""
        from cipher_dag.schemas.dlct_schema import DLCTValuePair

        pairs = []
        for i, delta in enumerate([1, 2, 3], start=1):
            pairs.append(DLCTValuePair(
                delta=delta,
                lambdaMask=delta,
                deltaHex=f"0x{delta:x}",
                lambdaHex=f"0x{delta:x}",
                dlctValue=0.5 - i * 0.1,
                normalizedBias=0.25,
                rank=i
            ))

        # Check ranking
        assert pairs[0].rank == 1
        assert pairs[1].rank == 2
        assert pairs[2].rank == 3


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

PRESENT_SBOX = [0xC, 0x5, 0x6, 0xB, 0x9, 0x0, 0xA, 0xD,
                0x3, 0xE, 0xF, 0x8, 0x4, 0x7, 0x1, 0x2]


class TestDLCTRouterEndpoints:
    """新增端点的 HTTP 集成测试。"""

    @pytest.fixture
    def client(self):
        from fastapi.testclient import TestClient
        from cipher_dag.main import app
        return TestClient(app)

    def test_presets_endpoint(self, client):
        resp = client.get("/analyze/dlct/presets")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        names = [p['id'] for p in data]
        assert 'present_sbox' in names
        assert 'sms4_round' in names
        assert 'speck_round' in names

    def test_dlct_structured_input_endpoint(self, client):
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
                    'table': PRESENT_SBOX,
                }],
            },
        }
        resp = client.post("/analyze/dlct", json=payload)
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data['status'] == 'success'
        assert data['methodSelection'] is not None
        assert data['methodSelection']['recommendedMethod'] == 'walsh'
        assert len(data['highBiasPairs']) > 0
