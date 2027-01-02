"""
S-box 端到端工作流测试

验证 S-box 组件在完整分析流程中的集成
"""
import pytest
from fastapi.testclient import TestClient
from cipher_dag.main import app


client = TestClient(app)


def test_sbox_preset_integration():
    """测试预设 S-box 在差分分析中的集成"""

    # 1. 获取 AES 预设详情
    preset_response = client.get("/analyze/sbox/presets/aes")
    assert preset_response.status_code == 200

    preset_data = preset_response.json()
    assert preset_data['name'] == 'AES'
    assert preset_data['bitwidth'] == 8
    assert len(preset_data['table']) == 256
    assert 'analysis' in preset_data

    # 验证 AES S-box 的已知性质
    assert preset_data['analysis']['nonlinearity'] == 112
    assert preset_data['analysis']['differential_uniformity'] == 4


def test_custom_sbox_analysis_workflow():
    """测试自定义 S-box 完整分析流程"""

    # 创建恒等置换（4-bit）
    custom_table = list(range(16))

    # 分析自定义 S-box
    analyze_response = client.post("/analyze/sbox/analyze", json={
        "table": custom_table,
        "bitwidth": 4
    })

    assert analyze_response.status_code == 200
    result = analyze_response.json()

    # 验证分析结果结构
    assert 'nonlinearity' in result
    assert 'differential_uniformity' in result
    assert 'ddt' in result
    assert 'lat' in result

    # 恒等置换的性质
    assert result['nonlinearity'] == 0  # 恒等置换的非线性度为 0
    assert result['differential_uniformity'] == 16  # 4-bit 的最大值


def test_preset_list():
    """测试预设列表获取"""
    response = client.get("/analyze/sbox/presets")

    assert response.status_code == 200
    data = response.json()

    assert 'presets' in data
    presets = data['presets']

    # 验证至少有 AES 和 PRESENT
    assert 'aes' in presets
    assert 'present' in presets

    # 验证元数据结构
    aes_meta = presets['aes']
    assert aes_meta['bitwidth'] == 8
    assert 'description' in aes_meta


def test_invalid_custom_sbox():
    """测试无效的自定义 S-box 输入"""

    # 长度不匹配
    response = client.post("/analyze/sbox/analyze", json={
        "table": [0, 1, 2],  # 长度应为 4
        "bitwidth": 2
    })
    assert response.status_code == 400

    # 包含重复值
    response = client.post("/analyze/sbox/analyze", json={
        "table": [0, 1, 2, 2],  # 重复的 2
        "bitwidth": 2
    })
    assert response.status_code == 400

    # 值超出范围
    response = client.post("/analyze/sbox/analyze", json={
        "table": [0, 1, 2, 5],  # 5 超出 [0,3] 范围
        "bitwidth": 2
    })
    assert response.status_code == 400


def test_nonexistent_preset():
    """测试获取不存在的预设"""
    response = client.get("/analyze/sbox/presets/nonexistent_sbox")
    assert response.status_code == 404


def test_present_sbox_properties():
    """测试 PRESENT S-box 的已知性质"""
    response = client.get("/analyze/sbox/presets/present")

    assert response.status_code == 200
    data = response.json()

    assert data['name'] == 'PRESENT'
    assert data['bitwidth'] == 4
    assert len(data['table']) == 16

    # PRESENT S-box 的已知性质
    assert data['analysis']['nonlinearity'] == 4
    assert data['analysis']['differential_uniformity'] == 4


if __name__ == "__main__":
    # 运行测试
    pytest.main([__file__, "-v"])