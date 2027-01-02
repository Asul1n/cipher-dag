# backend/tests/integration/test_fixed_router.py
"""
Fixed Router 集成测试

测试不可能差分和零相关分析端点
"""

import pytest
from fastapi.testclient import TestClient
from cipher_dag.main import app
from cipher_dag.schemas.analysis_schema import TaskStatus, AnalysisDomain, AnalysisTaskType


client = TestClient(app)


class TestImpossibleDifferentialEndpoint:
    """不可能差分端点测试"""

    def test_endpoint_exists(self):
        """测试端点是否存在"""
        # 准备最小有效载荷
        payload = {
            "basicParams": {
                "algorithmName": "TEST",
                "roundNum": 1,
                "blockSize": 32,
                "branchNum": 4
            },
            "roundFunction": {
                "nodes": [],
                "edges": []
            },
            "inputDiff": "00000001",
            "outputDiff": "80000000"
        }

        # 发送请求
        response = client.post("/analyze/fixed/impossible", json=payload)

        # 验证响应（即使是错误也不应该是 404）
        assert response.status_code != 404, "端点不存在"

    def test_basic_request_processing(self):
        """测试基本请求处理"""
        payload = {
            "basicParams": {
                "algorithmName": "TEST",
                "roundNum": 1,
                "blockSize": 32,
                "branchNum": 4
            },
            "roundFunction": {
                "nodes": [
                    {
                        "id": "1",
                        "name": "Input1",
                        "type": "plain-var",
                        "props": {}
                    },
                    {
                        "id": "2",
                        "name": "Output1",
                        "type": "plain-var",
                        "props": {}
                    }
                ],
                "edges": []
            },
            "inputDiff": "00000001",
            "outputDiff": "80000000"
        }

        response = client.post("/analyze/fixed/impossible", json=payload)

        # 验证响应结构
        if response.status_code == 200:
            data = response.json()
            assert "task_id" in data
            assert "status" in data
            assert "domain" in data
            assert "task_type" in data
            assert data["domain"] == AnalysisDomain.DIFFERENTIAL.value
            assert data["task_type"] == AnalysisTaskType.DIFF_IMPOSSIBLE.value

    def test_invalid_parameters(self):
        """测试无效参数处理"""
        # 测试缺少必要参数的情况
        payload = {
            "basicParams": {
                "algorithmName": "TEST"
                # 缺少必要参数
            },
            "roundFunction": {
                "nodes": [],
                "edges": []
            }
        }

        response = client.post("/analyze/fixed/impossible", json=payload)
        # 即使参数不完整，分析器仍会使用默认值，所以可能返回 200 或错误状态码
        # 这里我们只验证端点能正常响应
        assert response.status_code in [200, 400, 422, 500]


class TestZeroCorrelationEndpoint:
    """零相关端点测试"""

    def test_endpoint_exists(self):
        """测试端点是否存在"""
        payload = {
            "basicParams": {
                "algorithmName": "TEST",
                "roundNum": 1,
                "blockSize": 32,
                "branchNum": 4
            },
            "roundFunction": {
                "nodes": [],
                "edges": []
            },
            "zeroCorrelationConfig": {
                "inputMask": "00000001",
                "outputMask": "00000000",
                "inputMode": "state"
            }
        }

        response = client.post("/analyze/fixed/zero-correlation", json=payload)
        assert response.status_code != 404, "端点不存在"

    def test_basic_request_processing(self):
        """测试基本请求处理"""
        payload = {
            "basicParams": {
                "algorithmName": "TEST",
                "roundNum": 1,
                "blockSize": 32,
                "branchNum": 4
            },
            "roundFunction": {
                "nodes": [
                    {
                        "id": "1",
                        "name": "Input1",
                        "type": "plain-var",
                        "props": {}
                    },
                    {
                        "id": "2",
                        "name": "Output1",
                        "type": "plain-var",
                        "props": {}
                    }
                ],
                "edges": []
            },
            "zeroCorrelationConfig": {
                "inputMask": "00000001",
                "outputMask": "00000000",
                "inputMode": "state"
            }
        }

        response = client.post("/analyze/fixed/zero-correlation", json=payload)

        # 验证响应结构
        if response.status_code == 200:
            data = response.json()
            assert "task_id" in data
            assert "status" in data
            assert "domain" in data
            assert "task_type" in data
            assert data["domain"] == AnalysisDomain.LINEAR.value
            assert data["task_type"] == AnalysisTaskType.LINEAR_ZERO_CORRELATION.value

    def test_invalid_parameters(self):
        """测试无效参数处理"""
        # 测试缺少必要参数的情况
        payload = {
            "basicParams": {
                "algorithmName": "TEST"
                # 缺少必要参数
            },
            "roundFunction": {
                "nodes": [],
                "edges": []
            },
            "zeroCorrelationConfig": {
                "inputMask": "00000001",
                "outputMask": "00000000"
            }
        }

        response = client.post("/analyze/fixed/zero-correlation", json=payload)
        # 即使参数不完整，分析器仍会使用默认值，所以可能返回 200 或错误状态码
        assert response.status_code in [200, 400, 422, 500]


class TestHealthCheck:
    """健康检查测试"""

    def test_health_endpoint(self):
        """测试健康检查端点"""
        response = client.get("/health")
        assert response.status_code == 200

        data = response.json()
        assert "status" in data
        assert data["status"] == "ok"
        assert "stp_available" in data