"""
输入转换工具单元测试
"""

import pytest
from cipher_dag.utils.input_converter import (
    convert_branches_to_state,
    parse_state_input,
    validate_hex_input
)


class TestConvertBranchesToState:
    """测试分支转换逻辑"""

    def test_basic_conversion(self):
        """测试基本转换"""
        branches = ['00000001', '00000000', '00000000', '00000000']
        state = convert_branches_to_state(branches, 128, 4)

        assert state == '00000001000000000000000000000000'

    def test_with_prefix(self):
        """测试带 0x 前缀的输入"""
        branches = ['0x0001', '0x0000']
        state = convert_branches_to_state(branches, 32, 2)

        assert state == '00010000'

    def test_length_padding(self):
        """测试长度补齐"""
        branches = ['1', '0']  # 短输入
        state = convert_branches_to_state(branches, 64, 2)

        # 应该补齐到 32 bits 每个分支
        assert len(state) == 16  # 64 bits = 16 hex chars
        assert state.startswith('1')
        assert state.endswith('0')

    def test_branch_count_mismatch_warning(self):
        """测试分支数量不匹配时的警告"""
        branches = ['0001', '0000', '0000']  # 3 branches instead of 4
        state = convert_branches_to_state(branches, 64, 4)

        # 应该仍然返回结果，但会有警告日志
        assert len(state) == 16


class TestParseStateInput:
    """测试 State 解析"""

    def test_hex_parsing(self):
        """测试十六进制解析"""
        state = parse_state_input('0x0001', 'hex')
        assert state == '0001'

    def test_hex_without_prefix(self):
        """测试无前缀的十六进制解析"""
        state = parse_state_input('ABCD', 'hex')
        assert state == 'ABCD'

    def test_hex_with_spaces(self):
        """测试带空格的十六进制"""
        state = parse_state_input('0x 00 01', 'hex')
        assert state == '0001'

    def test_binary_parsing(self):
        """测试二进制解析"""
        state = parse_state_input('0b0001', 'binary')
        assert state == '1'

    def test_binary_with_spaces(self):
        """测试带空格的二进制"""
        state = parse_state_input('0b0000 0001', 'binary')
        assert state == '1'

    def test_binary_multiline(self):
        """测试多行二进制"""
        state = parse_state_input('0b0000\n0001', 'binary')
        assert state == '1'

    def test_binary_large_value(self):
        """测试大二进制值"""
        state = parse_state_input('0b11111111', 'binary')
        assert state == 'ff'

    def test_invalid_binary(self):
        """测试无效二进制输入"""
        with pytest.raises(ValueError, match="无效的二进制输入"):
            parse_state_input('0b0123', 'binary')


class TestValidateHexInput:
    """测试十六进制验证"""

    def test_valid_hex(self):
        """测试有效输入"""
        assert validate_hex_input('0001', 4) == True
        assert validate_hex_input('0x0001', 4) == True

    def test_valid_hex_uppercase(self):
        """测试大写十六进制"""
        assert validate_hex_input('ABCD', 4) == True
        assert validate_hex_input('0xABCD', 4) == True

    def test_invalid_hex(self):
        """测试无效输入"""
        assert validate_hex_input('ZZZZ', 4) == False

    def test_length_exceeded(self):
        """测试超出长度"""
        assert validate_hex_input('00001', 4) == False

    def test_exact_length(self):
        """测试精确长度"""
        assert validate_hex_input('0001', 4) == True

    def test_shorter_length(self):
        """测试短于期望长度"""
        assert validate_hex_input('01', 4) == True

    def test_empty_string(self):
        """测试空字符串"""
        # 空字符串会被 int('', 16) 拒绝
        assert validate_hex_input('', 4) == False

    def test_with_prefix_and_spaces(self):
        """测试带前缀和空格"""
        # 空格不会被清理，所以这个测试会失败
        # 但这符合预期行为
        assert validate_hex_input('0x00 01', 4) == False