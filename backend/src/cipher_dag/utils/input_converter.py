"""
输入转换工具模块

用于在分支输入模式和整轮 State 输入模式之间转换。
"""

from typing import List
from loguru import logger


def convert_branches_to_state(
    branches: List[str],
    block_size: int,
    branch_num: int
) -> str:
    """
    将分支输入转换为完整 State

    Args:
        branches: 分支值列表（十六进制字符串）
        block_size: 分组长度（bits）
        branch_num: 分支数

    Returns:
        完整状态（十六进制字符串）

    Example:
        >>> convert_branches_to_state(['00000001', '00000000'], 64, 2)
        '0000000100000000'
    """
    bits_per_branch = block_size // branch_num
    hex_chars_per_branch = bits_per_branch // 4

    if len(branches) != branch_num:
        logger.warning(
            f"分支数量不匹配: 期望 {branch_num}, 实际 {len(branches)}"
        )
        # Pad missing branches with zeros
        while len(branches) < branch_num:
            branches.append('0')
        # Truncate if too many
        branches = branches[:branch_num]

    state_parts = []
    for i, branch in enumerate(branches):
        # 移除 0x 前缀（如果有）
        clean_branch = branch.replace('0x', '').replace('0X', '')

        # 补齐到固定长度（右侧补0，表示低位）
        padded = clean_branch.ljust(hex_chars_per_branch, '0')

        # 验证长度
        if len(padded) != hex_chars_per_branch:
            logger.warning(
                f"分支 {i+1} 长度不匹配: 期望 {hex_chars_per_branch}, 实际 {len(padded)}"
            )

        state_parts.append(padded)

    return ''.join(state_parts)


def parse_state_input(state_str: str, format: str = 'hex') -> str:
    """
    解析 State 输入

    Args:
        state_str: 状态字符串（可能带 0x 或 0b 前缀）
        format: 输入格式 ('hex' 或 'binary')

    Returns:
        标准化的十六进制字符串

    Example:
        >>> parse_state_input('0x0001', 'hex')
        '0001'
        >>> parse_state_input('0b0001', 'binary')
        '1'
    """
    if format == 'hex':
        # 移除前缀和空格
        clean = state_str.replace('0x', '').replace('0X', '').replace(' ', '')
        return clean
    else:
        # 二进制转十六进制
        binary = state_str.replace('0b', '').replace(' ', '').replace('\n', '')
        try:
            value = int(binary, 2)
            return hex(value)[2:]
        except ValueError as e:
            logger.error(f"二进制解析失败: {state_str}")
            raise ValueError(f"无效的二进制输入: {e}")


def validate_hex_input(value: str, expected_length: int) -> bool:
    """
    验证十六进制输入

    Args:
        value: 十六进制字符串
        expected_length: 期望的十六进制字符数

    Returns:
        是否有效
    """
    try:
        # 移除前缀
        clean = value.replace('0x', '').replace('0X', '')

        # 验证是否为有效十六进制
        int(clean, 16)

        # 验证长度
        return len(clean) <= expected_length
    except ValueError:
        return False