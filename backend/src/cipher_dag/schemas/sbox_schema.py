"""
S盒数据模型和验证器
"""
from pydantic import BaseModel, Field, field_validator, model_validator
from typing import List, Optional, Literal
import hashlib


class SBoxConfig(BaseModel):
    """
    S盒配置模型

    支持两种模式：
    1. preset: 预设标准 S 盒（AES, DES, PRESENT 等）
    2. custom: 自定义置换表输入
    """
    sbox_type: Literal['preset', 'custom'] = Field(
        default='preset',
        description="S盒类型：preset（预设）或 custom（自定义）"
    )

    bitwidth: int = Field(
        ge=1,
        le=16,
        description="S盒位宽（1-16 bit）"
    )

    # 预设模式字段
    preset_name: Optional[str] = Field(
        default=None,
        description="预设 S 盒名称（如 'aes', 'des', 'present'）"
    )

    # 自定义模式字段
    custom_table: Optional[List[int]] = Field(
        default=None,
        description="自定义置换表"
    )

    # 派生属性
    table_size: int = Field(
        default=0,
        description="置换表大小（2^bitwidth）"
    )

    @model_validator(mode='after')
    def validate_config(self):
        """验证配置完整性"""
        # 计算表大小
        self.table_size = 2 ** self.bitwidth

        # 预设模式必须有 preset_name
        if self.sbox_type == 'preset' and not self.preset_name:
            raise ValueError("预设模式必须指定 preset_name")

        # 自定义模式必须有 custom_table
        if self.sbox_type == 'custom' and not self.custom_table:
            raise ValueError("自定义模式必须提供 custom_table")

        return self

    @field_validator('custom_table')
    @classmethod
    def validate_custom_table(cls, v, info):
        """验证自定义置换表"""
        if v is None:
            return v

        # 获取 bitwidth（可能还未设置，使用默认值）
        bitwidth = info.data.get('bitwidth', 8)
        expected_size = 2 ** bitwidth

        # 检查长度
        if len(v) != expected_size:
            raise ValueError(
                f"置换表长度应为 {expected_size}，实际为 {len(v)}"
            )

        # 检查值范围
        for i, val in enumerate(v):
            if not (0 <= val < expected_size):
                raise ValueError(
                    f"索引 {i} 的值 {val} 超出范围 [0, {expected_size-1}]"
                )

        # 检查唯一性（确保是有效置换）
        if len(set(v)) != expected_size:
            raise ValueError(
                "置换表存在重复值，不是有效的置换"
            )

        return v

    def get_table_hash(self) -> str:
        """获取置换表的哈希值（用于缓存键）"""
        if self.sbox_type == 'preset':
            return f"preset_{self.preset_name}"
        else:
            table_str = ','.join(map(str, self.custom_table or []))
            return hashlib.md5(table_str.encode()).hexdigest()