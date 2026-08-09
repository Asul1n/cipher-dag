"""快速 Walsh-Hadamard 变换实现。

使用蝶形算法（Butterfly Algorithm）实现快速 Walsh-Hadamard 变换，
时间复杂度为 O(n log n)。
"""

import numpy as np


class FastWalshHadamardTransform:
    """快速 Walsh-Hadamard 变换类。

    实现快速 Walsh-Hadamard 变换及其逆变换，仅支持长度为 2^n 的向量。

    Methods:
        transform: 执行快速 Walsh-Hadamard 变换
        inverse_transform: 执行逆变换
    """

    @staticmethod
    def _is_power_of_two(n: int) -> bool:
        """检查整数 n 是否为 2 的幂次。

        Args:
            n: 待检查的整数

        Returns:
            如果 n 是 2 的幂次返回 True，否则返回 False
        """
        if n <= 0:
            return False
        return (n & (n - 1)) == 0

    @classmethod
    def transform(cls, f: np.ndarray) -> np.ndarray:
        """执行快速 Walsh-Hadamard 变换。

        使用蝶形算法计算函数 f 的 Walsh-Hadamard 变换系数 W。
        时间复杂度: O(n log n)

        Args:
            f: 输入函数值向量，长度必须为 2^n

        Returns:
            Walsh-Hadamard 变换系数向量 W

        Raises:
            ValueError: 如果输入长度不是 2 的幂次
        """
        # 确保输入为 numpy 数组
        f = np.asarray(f, dtype=np.float64).copy()
        n = len(f)

        # 验证输入长度
        if not cls._is_power_of_two(n):
            raise ValueError(
                f"输入长度必须为 2 的幂次，当前长度为 {n}"
            )

        # 蝶形算法实现
        h = 1
        while h < n:
            for i in range(0, n, h * 2):
                for j in range(i, i + h):
                    x = f[j]
                    y = f[j + h]
                    f[j] = x + y
                    f[j + h] = x - y
            h *= 2

        return f

    @classmethod
    def inverse_transform(cls, W: np.ndarray) -> np.ndarray:
        """执行快速 Walsh-Hadamard 逆变换。

        从 Walsh-Hadamard 系数 W 恢复原函数 f。
        由于 Walsh-Hadamard 变换是自逆的（归一化后），
        逆变换与正变换使用相同算法，只需乘以 1/n。

        Args:
            W: Walsh-Hadamard 变换系数向量，长度必须为 2^n

        Returns:
            恢复的原函数值向量 f

        Raises:
            ValueError: 如果输入长度不是 2 的幂次
        """
        n = len(W)

        # 验证输入长度
        if not cls._is_power_of_two(n):
            raise ValueError(
                f"输入长度必须为 2 的幂次，当前长度为 {n}"
            )

        # Walsh-Hadamard 变换是自逆的，只需除以 n
        return cls.transform(W) / n