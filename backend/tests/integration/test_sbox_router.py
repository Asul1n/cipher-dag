"""
S-box API 集成测试
"""
import pytest
from fastapi.testclient import TestClient
from cipher_dag.main import app


client = TestClient(app)


class TestSBoxAnalyze:
    """S-box 分析端点测试"""

    def test_analyze_custom_sbox_4bit(self):
        """测试分析 4-bit 自定义 S-box"""
        response = client.post("/analyze/sbox/analyze", json={
            "table": list(range(16)),
            "bitwidth": 4
        })

        assert response.status_code == 200
        data = response.json()

        assert "nonlinearity" in data
        assert "differential_uniformity" in data
        assert "ddt" in data
        assert "lat" in data

        # 恒等置换的差分均匀度应为 4（4-bit）
        assert data["nonlinearity"] >= 0
        assert data["differential_uniformity"] >= 1

    def test_analyze_custom_sbox_8bit(self):
        """测试分析 8-bit 自定义 S-box"""
        # 简单的 8-bit 恒等置换
        table = list(range(256))

        response = client.post("/analyze/sbox/analyze", json={
            "table": table,
            "bitwidth": 8
        })

        assert response.status_code == 200
        data = response.json()

        assert "nonlinearity" in data
        assert "differential_uniformity" in data

    def test_analyze_sbox_auto_bitwidth(self):
        """测试自动推断位宽"""
        response = client.post("/analyze/sbox/analyze", json={
            "table": list(range(16))
        })

        assert response.status_code == 200
        data = response.json()

        assert "nonlinearity" in data

    def test_analyze_invalid_table_length(self):
        """测试分析无效长度的置换表"""
        response = client.post("/analyze/sbox/analyze", json={
            "table": [0, 1, 2],  # 长度不是 2 的幂
            "bitwidth": 2
        })

        assert response.status_code == 400

    def test_analyze_invalid_table_values(self):
        """测试分析超出范围的值"""
        response = client.post("/analyze/sbox/analyze", json={
            "table": [0, 1, 2, 100],  # 100 超出 4-bit 范围
            "bitwidth": 2
        })

        assert response.status_code == 400

    def test_analyze_duplicate_values(self):
        """测试分析有重复值的置换表"""
        response = client.post("/analyze/sbox/analyze", json={
            "table": [0, 1, 1, 3],  # 1 重复
            "bitwidth": 2
        })

        assert response.status_code == 400

    def test_analyze_empty_table(self):
        """测试分析空置换表"""
        response = client.post("/analyze/sbox/analyze", json={
            "table": [],
            "bitwidth": 2
        })

        assert response.status_code == 400


class TestSBoxPresets:
    """S-box 预设端点测试"""

    def test_list_presets(self):
        """测试列出预设"""
        response = client.get("/analyze/sbox/presets")

        assert response.status_code == 200
        data = response.json()

        assert "presets" in data
        assert "aes" in data["presets"]
        assert "present" in data["presets"]

        # 验证预设结构
        aes_preset = data["presets"]["aes"]
        assert aes_preset["name"] == "AES"
        assert aes_preset["bitwidth"] == 8
        assert "description" in aes_preset

    def test_get_aes_preset_detail(self):
        """测试获取 AES 预设详情"""
        response = client.get("/analyze/sbox/presets/aes")

        assert response.status_code == 200
        data = response.json()

        assert data["name"] == "AES"
        assert data["bitwidth"] == 8
        assert len(data["table"]) == 256
        assert "analysis" in data

        # 验证 AES S-box 的已知性质
        analysis = data["analysis"]
        assert analysis["nonlinearity"] == 112
        assert analysis["differential_uniformity"] == 4

    def test_get_present_preset_detail(self):
        """测试获取 PRESENT 预设详情"""
        response = client.get("/analyze/sbox/presets/present")

        assert response.status_code == 200
        data = response.json()

        assert data["name"] == "PRESENT"
        assert data["bitwidth"] == 4
        assert len(data["table"]) == 16

    def test_get_des_s1_preset_detail(self):
        """测试获取 DES S1 预设详情"""
        response = client.get("/analyze/sbox/presets/des_s1")

        assert response.status_code == 200
        data = response.json()

        assert "DES" in data["name"]
        assert data["bitwidth"] == 6

    def test_get_nonexistent_preset(self):
        """测试获取不存在的预设"""
        response = client.get("/analyze/sbox/presets/nonexistent")

        assert response.status_code == 404


class TestSBoxIntegration:
    """S-box 端到端集成测试"""

    def test_analyze_then_compare_with_preset(self):
        """测试自定义分析与预设分析结果一致性"""
        # 1. 获取 AES 预设
        preset_response = client.get("/analyze/sbox/presets/aes")
        assert preset_response.status_code == 200
        preset_data = preset_response.json()

        # 2. 使用相同的表进行分析
        analyze_response = client.post("/analyze/sbox/analyze", json={
            "table": preset_data["table"],
            "bitwidth": 8
        })
        assert analyze_response.status_code == 200
        analyze_data = analyze_response.json()

        # 3. 验证结果一致
        assert analyze_data["nonlinearity"] == preset_data["analysis"]["nonlinearity"]
        assert analyze_data["differential_uniformity"] == preset_data["analysis"]["differential_uniformity"]

    def test_all_presets_accessible(self):
        """测试所有预设都可访问"""
        # 获取预设列表
        list_response = client.get("/analyze/sbox/presets")
        assert list_response.status_code == 200

        presets = list_response.json()["presets"]

        # 验证每个预设都可以获取详情
        for preset_name in presets.keys():
            detail_response = client.get(f"/analyze/sbox/presets/{preset_name}")
            assert detail_response.status_code == 200, f"预设 {preset_name} 获取失败"

            data = detail_response.json()
            assert "table" in data
            assert "analysis" in data