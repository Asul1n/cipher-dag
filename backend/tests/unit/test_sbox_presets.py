"""
预设 S-box 数据库测试
"""
import pytest


def test_get_aes_sbox():
    """测试获取 AES S-box"""
    from cipher_dag.services.sbox.presets import SBoxPresets

    aes_table = SBoxPresets.get('aes')

    assert len(aes_table) == 256
    assert aes_table[0] == 99  # AES S-box 的第一个值
    assert aes_table[1] == 124


def test_get_present_sbox():
    """测试获取 PRESENT S-box"""
    from cipher_dag.services.sbox.presets import SBoxPresets

    present_table = SBoxPresets.get('present')

    assert len(present_table) == 16
    assert present_table[0] == 0xC


def test_get_nonexistent_preset():
    """测试获取不存在的预设"""
    from cipher_dag.services.sbox.presets import SBoxPresets

    with pytest.raises(ValueError) as exc_info:
        SBoxPresets.get('nonexistent')

    assert "未找到预设" in str(exc_info.value)


def test_list_presets():
    """测试列出所有预设"""
    from cipher_dag.services.sbox.presets import SBoxPresets

    presets = SBoxPresets.list_all()

    assert 'aes' in presets
    assert 'present' in presets
    assert len(presets) >= 3


def test_preset_metadata():
    """测试预设元数据"""
    from cipher_dag.services.sbox.presets import SBoxPresets

    aes_meta = SBoxPresets.get_metadata('aes')

    assert aes_meta['bitwidth'] == 8
    assert aes_meta['name'] == 'AES'
    assert 'description' in aes_meta


def test_des_s1_sbox():
    """测试 DES S1 S-box"""
    from cipher_dag.services.sbox.presets import SBoxPresets

    des_s1 = SBoxPresets.get('des_s1')

    # DES S-box 是 6->4 bit，存储为 4 行 x 16 列
    assert len(des_s1) == 4
    assert len(des_s1[0]) == 16

    # 验证一些已知值
    assert des_s1[0][0] == 14
    assert des_s1[0][1] == 4


def test_aes_sbox_is_valid_permutation():
    """测试 AES S-box 是有效置换"""
    from cipher_dag.services.sbox.presets import SBoxPresets

    aes_table = SBoxPresets.get('aes')

    # 检查是有效置换（所有值唯一）
    assert len(set(aes_table)) == 256

    # 检查所有值在范围内
    for val in aes_table:
        assert 0 <= val < 256


def test_present_sbox_is_valid_permutation():
    """测试 PRESENT S-box 是有效置换"""
    from cipher_dag.services.sbox.presets import SBoxPresets

    present_table = SBoxPresets.get('present')

    # 检查是有效置换
    assert len(set(present_table)) == 16

    # 检查所有值在范围内
    for val in present_table:
        assert 0 <= val < 16