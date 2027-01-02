"""快速 Walsh-Hadamard 变换单元测试。"""

import numpy as np
import pytest
import time

from cipher_dag.services.dlct.utils import FastWalshHadamardTransform


class TestFastWalshHadamardTransform:
    """FastWalshHadamardTransform 测试类。"""

    def test_is_power_of_two(self):
        """测试 2 的幂次检查。"""
        # 正例
        assert FastWalshHadamardTransform._is_power_of_two(1) is True
        assert FastWalshHadamardTransform._is_power_of_two(2) is True
        assert FastWalshHadamardTransform._is_power_of_two(4) is True
        assert FastWalshHadamardTransform._is_power_of_two(8) is True
        assert FastWalshHadamardTransform._is_power_of_two(16) is True
        assert FastWalshHadamardTransform._is_power_of_two(1024) is True

        # 反例
        assert FastWalshHadamardTransform._is_power_of_two(0) is False
        assert FastWalshHadamardTransform._is_power_of_two(-1) is False
        assert FastWalshHadamardTransform._is_power_of_two(3) is False
        assert FastWalshHadamardTransform._is_power_of_two(5) is False
        assert FastWalshHadamardTransform._is_power_of_two(6) is False
        assert FastWalshHadamardTransform._is_power_of_two(7) is False

    def test_transform_invalid_length(self):
        """测试非 2 的幂次长度输入抛出异常。"""
        f = np.array([1, 2, 3])  # 长度为 3，不是 2 的幂次

        with pytest.raises(ValueError, match="输入长度必须为 2 的幂次"):
            FastWalshHadamardTransform.transform(f)

    def test_inverse_transform_invalid_length(self):
        """测试逆变换非 2 的幂次长度输入抛出异常。"""
        W = np.array([1, 2, 3])  # 长度为 3，不是 2 的幂次

        with pytest.raises(ValueError, match="输入长度必须为 2 的幂次"):
            FastWalshHadamardTransform.inverse_transform(W)

    def test_inverse_recover_original(self):
        """测试逆变换能恢复原函数。"""
        rng = np.random.default_rng(42)
        # 测试不同长度
        for n in [2, 4, 8, 16, 32]:
            f_original = rng.standard_normal(n)
            W = FastWalshHadamardTransform.transform(f_original)
            f_recovered = FastWalshHadamardTransform.inverse_transform(W)

            # 检查恢复结果
            np.testing.assert_allclose(
                f_recovered,
                f_original,
                rtol=1e-10,
                atol=1e-12,
                err_msg=f"逆变换未能正确恢复原函数（n={n}）"
            )

    def test_small_scale_correctness_n2(self):
        """测试 n=2 的 Walsh 变换正确性。"""
        # n=2: 手动计算
        # 输入 f = [a, b]
        # W = [a+b, a-b]
        f = np.array([3.0, 1.0])
        W_expected = np.array([4.0, 2.0])

        W_actual = FastWalshHadamardTransform.transform(f)

        np.testing.assert_allclose(W_actual, W_expected)

    def test_small_scale_correctness_n4(self):
        """测试 n=4 的 Walsh 变换正确性。"""
        # n=4: 手动计算
        # 输入 f = [a, b, c, d]
        # 第 1 轮 (h=1):
        #   f[0]=a+b, f[1]=a-b
        #   f[2]=c+d, f[3]=c-d
        # 第 2 轮 (h=2):
        #   f[0]=(a+b)+(c+d)=a+b+c+d
        #   f[2]=(a+b)-(c+d)=a+b-c-d
        #   f[1]=(a-b)+(c-d)=a-b+c-d
        #   f[3]=(a-b)-(c-d)=a-b-c+d
        # W = [a+b+c+d, a-b+c-d, a+b-c-d, a-b-c+d]
        a, b, c, d = 1.0, 2.0, 3.0, 4.0
        f = np.array([a, b, c, d])

        W_expected = np.array([
            a + b + c + d,      # 10
            a - b + c - d,      # -2
            a + b - c - d,      # -4
            a - b - c + d       # 0
        ])

        W_actual = FastWalshHadamardTransform.transform(f)

        np.testing.assert_allclose(W_actual, W_expected)

    def test_small_scale_correctness_n8(self):
        """测试 n=8 的 Walsh 变换正确性。"""
        # n=8: 验证变换与逆变换的对偶性
        f = np.array([1, 2, 3, 4, 5, 6, 7, 8], dtype=np.float64)

        W = FastWalshHadamardTransform.transform(f)
        f_recovered = FastWalshHadamardTransform.inverse_transform(W)

        np.testing.assert_allclose(f_recovered, f)

    def test_orthogonality(self):
        """测试 Walsh-Hadamard 矩阵的正交性。"""
        # Walsh-Hadamard 矩阵 H 满足 H * H^T = n * I
        # 因此 W = H * f，f = H^T * W / n
        n = 8
        rng = np.random.default_rng(42)
        f = rng.standard_normal(n)

        W = FastWalshHadamardTransform.transform(f)
        f_recovered = FastWalshHadamardTransform.inverse_transform(W)

        np.testing.assert_allclose(f_recovered, f, rtol=1e-10, atol=1e-12)

    def test_performance_n16(self):
        """测试 n=16 的性能（应小于 1 秒）。"""
        n = 2 ** 16  # 65536

        rng = np.random.default_rng(42)
        f = rng.standard_normal(n)

        start_time = time.time()
        W = FastWalshHadamardTransform.transform(f)
        elapsed_time = time.time() - start_time

        # 性能要求：小于 1 秒
        assert elapsed_time < 1.0, (
            f"n=16 的变换耗时 {elapsed_time:.3f}s，超过 1 秒限制"
        )

        # 验证变换结果的正确性（含 atol 防止接近 0 的浮点舍入误差误报）
        f_recovered = FastWalshHadamardTransform.inverse_transform(W)
        np.testing.assert_allclose(f_recovered, f, rtol=1e-10, atol=1e-12)

    def test_performance_multiple_sizes(self):
        """测试多个规模下的性能。"""
        rng = np.random.default_rng(42)
        sizes = [2**8, 2**10, 2**12, 2**14]

        for n in sizes:
            f = rng.standard_normal(n)

            start_time = time.time()
            W = FastWalshHadamardTransform.transform(f)
            elapsed_time = time.time() - start_time

            # 验证正确性
            f_recovered = FastWalshHadamardTransform.inverse_transform(W)
            np.testing.assert_allclose(f_recovered, f, rtol=1e-10, atol=1e-12)

            # 打印性能信息（不强制时间限制，仅记录）
            print(f"n={n:6d} (2^{int(np.log2(n)):2d}): {elapsed_time:.4f}s")

    def test_constant_input(self):
        """测试常数输入的变换结果。"""
        # 常数输入 f = [c, c, c, ...]
        # 只有第 0 个 Walsh 系数非零，等于 n*c
        n = 8
        c = 5.0
        f = np.full(n, c)

        W = FastWalshHadamardTransform.transform(f)

        W_expected = np.zeros(n)
        W_expected[0] = n * c

        np.testing.assert_allclose(W, W_expected)

    def test_single_element(self):
        """测试单元素变换。"""
        f = np.array([42.0])
        W = FastWalshHadamardTransform.transform(f)

        # n=1 时，W = f
        np.testing.assert_allclose(W, f)

        # 逆变换
        f_recovered = FastWalshHadamardTransform.inverse_transform(W)
        np.testing.assert_allclose(f_recovered, f)

    def test_different_dtypes(self):
        """测试不同数据类型的输入。"""
        n = 8

        # 测试整数输入
        f_int = np.array([1, 2, 3, 4, 5, 6, 7, 8])
        W_int = FastWalshHadamardTransform.transform(f_int)
        f_recovered = FastWalshHadamardTransform.inverse_transform(W_int)
        np.testing.assert_allclose(f_recovered, f_int.astype(np.float64))

        # 测试浮点输入
        f_float = np.array([1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5])
        W_float = FastWalshHadamardTransform.transform(f_float)
        f_recovered = FastWalshHadamardTransform.inverse_transform(W_float)
        np.testing.assert_allclose(f_recovered, f_float)