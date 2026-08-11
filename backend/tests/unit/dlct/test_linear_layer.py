"""线性层转置传播工具的单元测试。"""

import pytest
import numpy as np
from backend.app.services.dlct.utils.linear_layer import LinearLayerProcessor


class TestLinearLayerProcessor:
    """测试 LinearLayerProcessor 类。"""

    def test_propagate_permutation_transpose_simple(self):
        """测试简单置换的转置传播。"""
        # 逆序置换：bit 0↔3, bit 1↔2
        perm_table = [3, 2, 1, 0]
        lambda_mask = 0b0001  # 只有 bit 0 激活
        bit_width = 4

        # 逆置换：bit 0→3 的逆是 bit 3→0
        # 所以 bit 0 激活 → bit 3 激活
        result = LinearLayerProcessor.propagate_permutation_transpose(
            lambda_mask, perm_table, bit_width
        )

        assert result == 0b1000  # bit 3 激活

    def test_propagate_permutation_transpose_multiple_bits(self):
        """测试多个比特激活的置换转置传播。"""
        perm_table = [3, 2, 1, 0]  # 逆序置换
        lambda_mask = 0b1101  # bit 0, 2, 3 激活
        bit_width = 4

        result = LinearLayerProcessor.propagate_permutation_transpose(
            lambda_mask, perm_table, bit_width
        )

        # bit 0 → bit 3
        # bit 2 → bit 1
        # bit 3 → bit 0
        # 结果：bit 0, 1, 3 激活 → 0b1011
        assert result == 0b1011

    def test_propagate_permutation_transpose_identity(self):
        """测试恒等置换。"""
        perm_table = [0, 1, 2, 3]  # 恒等置换
        lambda_mask = 0b1010
        bit_width = 4

        result = LinearLayerProcessor.propagate_permutation_transpose(
            lambda_mask, perm_table, bit_width
        )

        # 恒等置换的逆还是恒等置换，掩码不变
        assert result == lambda_mask

    def test_propagate_matrix_transpose_identity(self):
        """测试单位矩阵的转置传播。"""
        matrix = np.eye(4, dtype=int)
        lambda_mask = 0b1010

        result = LinearLayerProcessor.propagate_matrix_transpose(
            lambda_mask, matrix
        )

        # 单位矩阵的转置还是单位矩阵，掩码不变
        assert result == lambda_mask

    def test_propagate_matrix_transpose_simple(self):
        """测试简单矩阵的转置传播。"""
        # 创建一个简单的置换矩阵（交换 bit 0 和 bit 1）
        matrix = np.array([
            [0, 1, 0, 0],  # bit 0 ← bit 1
            [1, 0, 0, 0],  # bit 1 ← bit 0
            [0, 0, 1, 0],  # bit 2 ← bit 2
            [0, 0, 0, 1],  # bit 3 ← bit 3
        ], dtype=int)

        lambda_mask = 0b0011  # bit 0 和 bit 1 激活

        result = LinearLayerProcessor.propagate_matrix_transpose(
            lambda_mask, matrix
        )

        # 矩阵的转置：
        # M^T = [[0, 1, 0, 0],
        #        [1, 0, 0, 0],
        #        [0, 0, 1, 0],
        #        [0, 0, 0, 1]]
        # 这是一个对称矩阵，所以转置等于原矩阵
        # λ' = M^T @ λ
        # bit 0 = 0*λ0 + 1*λ1 + 0*λ2 + 0*λ3 = λ1 = 1
        # bit 1 = 1*λ0 + 0*λ1 + 0*λ2 + 0*λ3 = λ0 = 1
        # 结果：bit 0 和 bit 1 激活 → 0b0011
        assert result == 0b0011

    def test_propagate_matrix_transpose_non_symmetric(self):
        """测试非对称矩阵的转置传播。"""
        # 创建一个非对称矩阵
        # bit 0 ← bit 1
        # bit 1 ← bit 0
        # bit 2 ← bit 0 + bit 1（异或）
        matrix = np.array([
            [0, 1, 0],  # bit 0 ← bit 1
            [1, 0, 0],  # bit 1 ← bit 0
            [1, 1, 0],  # bit 2 ← bit 0 + bit 1
        ], dtype=int)

        lambda_mask = 0b001  # 只有 bit 0 激活

        result = LinearLayerProcessor.propagate_matrix_transpose(
            lambda_mask, matrix
        )

        # M^T = [[0, 1, 1],
        #        [1, 0, 1],
        #        [0, 0, 0]]
        # λ' = M^T @ λ
        # λ'0 = 0*λ0 + 1*λ1 + 1*λ2 = 0
        # λ'1 = 1*λ0 + 0*λ1 + 1*λ2 = 1*1 + 0 + 0 = 1
        # λ'2 = 0*λ0 + 0*λ1 + 0*λ2 = 0
        # 结果：只有 bit 1 激活 → 0b010
        assert result == 0b010

    def test_propagate_transpose_permutation(self):
        """测试 propagate_transpose 方法的置换类型。"""
        perm_table = [3, 2, 1, 0]
        linear_layer = {
            'type': LinearLayerProcessor.LAYER_TYPE_PERMUTATION,
            'perm_table': perm_table
        }
        lambda_mask = 0b0001
        bit_width = 4

        result = LinearLayerProcessor.propagate_transpose(
            lambda_mask, linear_layer, bit_width
        )

        assert result == 0b1000

    def test_propagate_transpose_matrix(self):
        """测试 propagate_transpose 方法的矩阵类型。"""
        matrix = np.eye(4, dtype=int)
        linear_layer = {
            'type': LinearLayerProcessor.LAYER_TYPE_MATRIX,
            'matrix': matrix
        }
        lambda_mask = 0b1010

        result = LinearLayerProcessor.propagate_transpose(
            lambda_mask, linear_layer
        )

        assert result == lambda_mask

    def test_propagate_transpose_xor(self):
        """测试 propagate_transpose 方法的 XOR 类型。"""
        linear_layer = {
            'type': LinearLayerProcessor.LAYER_TYPE_XOR
        }
        lambda_mask = 0b1010

        result = LinearLayerProcessor.propagate_transpose(
            lambda_mask, linear_layer
        )

        # XOR 操作保持掩码不变
        assert result == lambda_mask

    def test_propagate_transpose_rotate(self):
        """测试 propagate_transpose 方法的 ROTATE 类型。"""
        linear_layer = {
            'type': LinearLayerProcessor.LAYER_TYPE_ROTATE,
            'shift': 2,
            'direction': 'left'
        }
        lambda_mask = 0b1010

        result = LinearLayerProcessor.propagate_transpose(
            lambda_mask, linear_layer
        )

        # ROTATE 操作保持掩码不变
        assert result == lambda_mask

    def test_propagate_transpose_unknown_type(self):
        """测试未知的线性层类型。"""
        linear_layer = {
            'type': 'UNKNOWN'
        }
        lambda_mask = 0b1010

        with pytest.raises(ValueError, match="未知的线性层类型"):
            LinearLayerProcessor.propagate_transpose(
                lambda_mask, linear_layer
            )

    def test_propagate_transpose_missing_perm_table(self):
        """测试缺少置换表的置换层。"""
        linear_layer = {
            'type': LinearLayerProcessor.LAYER_TYPE_PERMUTATION
        }
        lambda_mask = 0b1010

        with pytest.raises(ValueError, match="缺少 'perm_table' 参数"):
            LinearLayerProcessor.propagate_transpose(
                lambda_mask, linear_layer
            )

    def test_propagate_transpose_missing_matrix(self):
        """测试缺少矩阵的矩阵层。"""
        linear_layer = {
            'type': LinearLayerProcessor.LAYER_TYPE_MATRIX
        }
        lambda_mask = 0b1010

        with pytest.raises(ValueError, match="缺少 'matrix' 参数"):
            LinearLayerProcessor.propagate_transpose(
                lambda_mask, linear_layer
            )

    def test_compute_inverse_permutation(self):
        """测试逆置换计算。"""
        perm_table = [3, 2, 1, 0]
        inverse_perm = LinearLayerProcessor._compute_inverse_permutation(perm_table)

        # 原置换：0→3, 1→2, 2→1, 3→0
        # 逆置换：3→0, 2→1, 1→2, 0→3
        # 所以 inverse_perm = [3, 2, 1, 0]（自逆）
        assert inverse_perm == [3, 2, 1, 0]

    def test_compute_inverse_permutation_complex(self):
        """测试复杂置换的逆置换计算。"""
        perm_table = [2, 0, 3, 1]  # bit 0→2, bit 1→0, bit 2→3, bit 3→1
        inverse_perm = LinearLayerProcessor._compute_inverse_permutation(perm_table)

        # 逆置换：2→0, 0→1, 3→2, 1→3
        # 所以 inverse_perm = [1, 3, 0, 2]
        assert inverse_perm == [1, 3, 0, 2]

    def test_apply_permutation_direct(self):
        """测试直接应用置换（非转置）。"""
        perm_table = [3, 2, 1, 0]  # 逆序
        lambda_mask = 0b0001  # bit 0 激活
        bit_width = 4

        result = LinearLayerProcessor.apply_permutation_direct(
            lambda_mask, perm_table, bit_width
        )

        # bit 0 → bit 3
        assert result == 0b1000

    def test_permutation_inverse_relation(self):
        """测试置换和逆置换的关系。"""
        perm_table = [3, 2, 1, 0]
        lambda_mask = 0b1010
        bit_width = 4

        # 应用置换
        direct_result = LinearLayerProcessor.apply_permutation_direct(
            lambda_mask, perm_table, bit_width
        )

        # 应用转置（逆置换）应该能恢复原掩码
        transpose_result = LinearLayerProcessor.propagate_permutation_transpose(
            direct_result, perm_table, bit_width
        )

        assert transpose_result == lambda_mask

    def test_propagate_matrix_transpose_all_zeros(self):
        """测试全零掩码的矩阵转置传播。"""
        matrix = np.array([
            [1, 1, 0],
            [1, 0, 1],
            [0, 1, 1]
        ], dtype=int)

        lambda_mask = 0b000

        result = LinearLayerProcessor.propagate_matrix_transpose(
            lambda_mask, matrix
        )

        # 全零掩码传播后还是全零
        assert result == 0b000

    def test_propagate_permutation_transpose_all_zeros(self):
        """测试全零掩码的置换转置传播。"""
        perm_table = [3, 2, 1, 0]
        lambda_mask = 0b0000
        bit_width = 4

        result = LinearLayerProcessor.propagate_permutation_transpose(
            lambda_mask, perm_table, bit_width
        )

        # 全零掩码传播后还是全零
        assert result == 0b0000

    def test_propagate_matrix_transpose_large_bits(self):
        """测试大位宽的矩阵转置传播。"""
        # 8x8 单位矩阵
        matrix = np.eye(8, dtype=int)
        lambda_mask = 0b10101010  # 交替激活

        result = LinearLayerProcessor.propagate_matrix_transpose(
            lambda_mask, matrix
        )

        assert result == lambda_mask

    def test_propagate_permutation_8_bits(self):
        """测试 8 位置换的转置传播。"""
        # 8 位逆序置换
        perm_table = [7, 6, 5, 4, 3, 2, 1, 0]
        lambda_mask = 0b00000001  # 只有 bit 0 激活
        bit_width = 8

        result = LinearLayerProcessor.propagate_permutation_transpose(
            lambda_mask, perm_table, bit_width
        )

        # bit 0 → bit 7
        assert result == 0b10000000


class TestLinearLayerProcessorIntegration:
    """集成测试：测试线性层处理器的实际应用场景。"""

    def test_aes_sbox_permutation_layer(self):
        """测试类似 AES 的置换层传播。"""
        # 简化的 AES ShiftRows 置换（仅 16 位示例）
        # Row 0: 0, 4, 8, 12 → 0, 4, 8, 12（不移位）
        # Row 1: 1, 5, 9, 13 → 5, 9, 13, 1（左移 1）
        # Row 2: 2, 6, 10, 14 → 10, 14, 2, 6（左移 2）
        # Row 3: 3, 7, 11, 15 → 15, 3, 7, 11（左移 3）

        # 简化版本：仅考虑前 4 位
        perm_table = [0, 1, 2, 3]  # 恒等置换
        lambda_mask = 0b1111
        bit_width = 4

        result = LinearLayerProcessor.propagate_permutation_transpose(
            lambda_mask, perm_table, bit_width
        )

        assert result == lambda_mask

    def test_mix_column_matrix(self):
        """测试类似 AES MixColumns 的矩阵传播。"""
        # 简化的 MixColumns 矩阵（仅 2x2）
        # MixColumns 在有限域 GF(2^8) 上操作
        # 这里简化为模 2 矩阵
        matrix = np.array([
            [1, 1],
            [1, 0]
        ], dtype=int)

        lambda_mask = 0b01  # 只有 bit 0 激活

        result = LinearLayerProcessor.propagate_matrix_transpose(
            lambda_mask, matrix
        )

        # M^T = [[1, 1],
        #        [1, 0]]
        # λ' = M^T @ λ = [[1, 1], [1, 0]] @ [[1], [0]] = [[1], [1]]
        # 结果：bit 0 和 bit 1 激活 → 0b11
        assert result == 0b11

    def test_cascade_permutations(self):
        """测试级联置换的传播。"""
        # 第一层置换
        perm1 = [1, 0]  # 交换 bit 0 和 bit 1
        # 第二层置换
        perm2 = [1, 0]  # 再次交换

        lambda_mask = 0b01
        bit_width = 2

        # 第一次传播
        result1 = LinearLayerProcessor.propagate_permutation_transpose(
            lambda_mask, perm1, bit_width
        )

        # 第二次传播
        result2 = LinearLayerProcessor.propagate_permutation_transpose(
            result1, perm2, bit_width
        )

        # 两次交换等于恒等操作
        assert result2 == lambda_mask

class TestXorRotations:
    """测试 XOR_ROTATIONS 线性层（旋转+XOR 组合）的矩阵构建与转置传播。"""

    def test_build_matrix_identity_rotation_zero(self):
        # rotations=[0] => identity matrix
        matrix = LinearLayerProcessor.build_matrix_from_rotations([0], 4)
        assert matrix.shape == (4, 4)
        np.testing.assert_array_equal(matrix, np.eye(4, dtype=int))

    def test_build_matrix_single_rotation(self):
        # rotate left by 1 on 4-bit: output bit i = input bit (i-1) mod 4
        # ROL(b3 b2 b1 b0, 1) = b2 b1 b0 b3，即 bit0→bit1, bit1→bit2, bit2→bit3, bit3→bit0
        # 矩阵 matrix[out][in]=1：out0←in3, out1←in0, out2←in1, out3←in2
        matrix = LinearLayerProcessor.build_matrix_from_rotations([1], 4)
        expected = np.array([
            [0, 0, 0, 1],
            [1, 0, 0, 0],
            [0, 1, 0, 0],
            [0, 0, 1, 0],
        ], dtype=int)
        np.testing.assert_array_equal(matrix, expected)

    def test_build_matrix_xor_of_two_rotations(self):
        # L(B) = B ^ (B <<< 2) on 4-bit
        matrix = LinearLayerProcessor.build_matrix_from_rotations([0, 2], 4)
        expected = np.array([
            [1, 0, 1, 0],
            [0, 1, 0, 1],
            [1, 0, 1, 0],
            [0, 1, 0, 1],
        ], dtype=int)
        np.testing.assert_array_equal(matrix, expected)

    def test_propagate_transpose_xor_rotations(self):
        # L(B) = B ^ B<<<2 on 4-bit. λ' = M^T λ; with λ=bit0 => λ'[i] = M[0][i].
        # M[0] = [1,0,1,0] => λ' = 0b0101 = 5
        layer = {'type': 'XOR_ROTATIONS', 'rotations': [0, 2], 'bitwidth': 4}
        result = LinearLayerProcessor.propagate_transpose(0b0001, layer, bit_width=4)
        assert result == 0b0101

    def test_xor_rotations_equivalent_to_matrix(self):
        # 8-bit rotations via matrix and via xor_rotations must match
        rotations = [0, 2, 10, 18, 24]
        bitwidth = 32
        matrix = LinearLayerProcessor.build_matrix_from_rotations(rotations, bitwidth)
        layer = {'type': 'XOR_ROTATIONS', 'rotations': rotations, 'bitwidth': bitwidth}
        for lam in [0x1, 0xFF, 0x1234, 0x80000001, 0xDEADBEEF]:
            via_matrix = LinearLayerProcessor.propagate_matrix_transpose(lam, matrix)
            via_layer = LinearLayerProcessor.propagate_transpose(lam, layer, bit_width=bitwidth)
            assert via_matrix == via_layer, f"mismatch for λ={lam:#x}"


class TestPropagateForward:
    """测试线性层正向传播（S盒层掩码 → 轮函数输出掩码）。"""

    def test_forward_permutation(self):
        # 逆序置换 perm=[3,2,1,0]：forward 直接把 bit0 → bit3
        perm = [3, 2, 1, 0]
        layer = {'type': 'PERMUTATION', 'perm_table': perm}
        result = LinearLayerProcessor.propagate_forward(0b0001, layer, bit_width=4)
        assert result == 0b1000

    def test_forward_permutation_inverse_of_transpose(self):
        # forward 与 transpose 应互为逆
        perm = [2, 0, 3, 1]
        layer = {'type': 'PERMUTATION', 'perm_table': perm}
        for mask in [0b1, 0b101, 0b1111]:
            fwd = LinearLayerProcessor.propagate_forward(mask, layer, bit_width=4)
            back = LinearLayerProcessor.propagate_transpose(fwd, layer, bit_width=4)
            assert back == mask, f"mask={mask:b}"

    def test_forward_matrix(self):
        # 交换矩阵：M = [[0,1],[1,0]]，forward: bit0 → bit1
        matrix = np.array([[0, 1], [1, 0]], dtype=int)
        layer = {'type': 'MATRIX', 'matrix': matrix}
        result = LinearLayerProcessor.propagate_forward(0b01, layer, bit_width=2)
        assert result == 0b10

    def test_forward_xor_rotations(self):
        # L(B)=B ^ B<<<2（4-bit）。λ=0b0101 => L = 0b0101 ^ 0b0101<<<2
        # 0b0101 <<<2 = 0b0101 (rotate 4-bit by 2: 0101->0101) 实际上：
        # rotate_left(0b0101, 2) on 4 bits: 0b0101 -> bits: [1,0,1,0] rotate left 2 -> [1,0,1,0] = 0b0101
        layer = {'type': 'XOR_ROTATIONS', 'rotations': [0, 2], 'bitwidth': 4}
        result = LinearLayerProcessor.propagate_forward(0b0101, layer, bit_width=4)
        # 0b0101 ^ 0b0101 = 0
        assert result == 0b0000

    def test_forward_none(self):
        layer = {'type': 'none'}
        assert LinearLayerProcessor.propagate_forward(0b1010, layer, bit_width=4) == 0b1010
