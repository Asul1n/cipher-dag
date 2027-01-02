"""
S-box Schema 单元测试
"""
import pytest
from pydantic import ValidationError


def test_sbox_config_preset_mode():
    """测试预设模式配置"""
    from cipher_dag.schemas.sbox_schema import SBoxConfig

    config = SBoxConfig(
        sbox_type='preset',
        bitwidth=8,
        preset_name='aes'
    )

    assert config.sbox_type == 'preset'
    assert config.bitwidth == 8
    assert config.preset_name == 'aes'


def test_sbox_config_custom_mode_validation():
    """测试自定义模式验证"""
    from cipher_dag.schemas.sbox_schema import SBoxConfig

    # 有效的自定义置换表
    valid_table = list(range(16))
    config = SBoxConfig(
        sbox_type='custom',
        bitwidth=4,
        custom_table=valid_table
    )

    assert config.sbox_type == 'custom'
    assert config.custom_table == valid_table


def test_sbox_config_invalid_bitwidth():
    """测试无效的位宽"""
    from cipher_dag.schemas.sbox_schema import SBoxConfig

    with pytest.raises(ValidationError) as exc_info:
        SBoxConfig(
            sbox_type='custom',
            bitwidth=20,  # 超出范围
            custom_table=[]
        )

    assert "bitwidth" in str(exc_info.value)


def test_sbox_config_invalid_table_length():
    """测试无效的置换表长度"""
    from cipher_dag.schemas.sbox_schema import SBoxConfig

    with pytest.raises(ValidationError) as exc_info:
        SBoxConfig(
            sbox_type='custom',
            bitwidth=4,
            custom_table=[0, 1, 2]  # 长度应为 16
        )

    assert "置换表长度" in str(exc_info.value)


def test_sbox_config_duplicate_values():
    """测试置换表中的重复值"""
    from cipher_dag.schemas.sbox_schema import SBoxConfig

    with pytest.raises(ValidationError) as exc_info:
        SBoxConfig(
            sbox_type='custom',
            bitwidth=4,
            custom_table=[0, 1, 2, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]
        )

    assert "重复值" in str(exc_info.value)


def test_sbox_config_out_of_range_values():
    """测试超出范围的置换表值"""
    from cipher_dag.schemas.sbox_schema import SBoxConfig

    with pytest.raises(ValidationError) as exc_info:
        SBoxConfig(
            sbox_type='custom',
            bitwidth=4,
            custom_table=[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 16]
        )

    assert "超出范围" in str(exc_info.value)


def test_sbox_config_preset_requires_name():
    """测试预设模式必须指定 preset_name"""
    from cipher_dag.schemas.sbox_schema import SBoxConfig

    with pytest.raises(ValidationError) as exc_info:
        SBoxConfig(
            sbox_type='preset',
            bitwidth=8
        )

    assert "preset_name" in str(exc_info.value) or "预设模式" in str(exc_info.value)


def test_sbox_config_custom_requires_table():
    """测试自定义模式必须提供 custom_table"""
    from cipher_dag.schemas.sbox_schema import SBoxConfig

    with pytest.raises(ValidationError) as exc_info:
        SBoxConfig(
            sbox_type='custom',
            bitwidth=4
        )

    assert "custom_table" in str(exc_info.value) or "自定义模式" in str(exc_info.value)


def test_sbox_config_table_size_calculation():
    """测试 table_size 的自动计算"""
    from cipher_dag.schemas.sbox_schema import SBoxConfig

    config = SBoxConfig(
        sbox_type='preset',
        bitwidth=8,
        preset_name='aes'
    )

    assert config.table_size == 256  # 2^8

    config2 = SBoxConfig(
        sbox_type='custom',
        bitwidth=4,
        custom_table=list(range(16))
    )

    assert config2.table_size == 16  # 2^4


def test_sbox_config_get_table_hash():
    """测试哈希值生成"""
    from cipher_dag.schemas.sbox_schema import SBoxConfig

    # 预设模式的哈希
    config1 = SBoxConfig(
        sbox_type='preset',
        bitwidth=8,
        preset_name='aes'
    )
    hash1 = config1.get_table_hash()
    assert hash1 == "preset_aes"

    # 自定义模式的哈希
    config2 = SBoxConfig(
        sbox_type='custom',
        bitwidth=4,
        custom_table=list(range(16))
    )
    hash2 = config2.get_table_hash()
    assert len(hash2) == 32  # MD5 哈希长度