"""
S-box 密码学性质分析器

计算以下性质：
- 非线性度（Nonlinearity）
- 差分均匀度（Differential Uniformity）
- 差分分布表（DDT）
- 线性逼近表（LAT）
"""
import numpy as np
from typing import List, Dict, Tuple, Optional


class SBoxAnalyzer:
    """
    S盒密码学性质分析器

    使用 NumPy 优化计算性能
    """

    def __init__(self, sbox_table: List[int]):
        """
        初始化分析器

        Args:
            sbox_table: S盒置换表
        """
        self.table = np.array(sbox_table, dtype=np.uint16)
        self.n = len(sbox_table)
        self.m = int(np.log2(self.n)) if self.n > 0 else 0

        # 缓存
        self._ddt: Optional[np.ndarray] = None
        self._lat: Optional[np.ndarray] = None
        self._nonlinearity: Optional[int] = None
        self._diff_uniformity: Optional[int] = None

    def get_ddt(self) -> np.ndarray:
        """
        生成差分分布表（DDT）

        DDT[dx, dy] = #{x : S(x) ⊕ S(x⊕dx) = dy}

        Returns:
            n×n 的 numpy 数组
        """
        if self._ddt is not None:
            return self._ddt

        self._ddt = np.zeros((self.n, self.n), dtype=np.uint16)

        for x in range(self.n):
            for dx in range(self.n):
                dy = self.table[x] ^ self.table[x ^ dx]
                self._ddt[dx, dy] += 1

        return self._ddt

    def get_lat(self) -> np.ndarray:
        """
        生成线性逼近表（LAT）

        LAT[a, b] = #{x : a·x = b·S(x)} - n/2

        Returns:
            n×n 的 numpy 数组
        """
        if self._lat is not None:
            return self._lat

        self._lat = np.zeros((self.n, self.n), dtype=np.int16)

        for a in range(self.n):
            for b in range(self.n):
                count = 0
                for x in range(self.n):
                    # 计算内积的奇偶性
                    input_parity = bin(a & x).count('1') % 2
                    output_parity = bin(b & self.table[x]).count('1') % 2

                    if input_parity == output_parity:
                        count += 1

                # 偏差 = count - n/2
                self._lat[a, b] = count - self.n // 2

        return self._lat

    def nonlinearity(self) -> int:
        """
        计算非线性度

        非线性度 = max_distance_to_affine_functions
        通过 Walsh-Hadamard 变换计算

        Returns:
            非线性度值
        """
        if self._nonlinearity is not None:
            return self._nonlinearity

        # 对每个输出位计算 Walsh-Hadamard 变换
        max_abs_wht = 0

        for bit_pos in range(self.m):
            # 构造布尔函数
            f = np.array([
                (self.table[x] >> bit_pos) & 1
                for x in range(self.n)
            ], dtype=np.int8)

            # Walsh-Hadamard 变换
            wht = self._fwht(f)
            max_abs_wht = max(max_abs_wht, np.max(np.abs(wht)))

        # 非线性度 = (n - max_abs_wht) / 2
        self._nonlinearity = (self.n - max_abs_wht) // 2
        return self._nonlinearity

    def _fwht(self, f: np.ndarray) -> np.ndarray:
        """
        快速 Walsh-Hadamard 变换

        Args:
            f: 布尔函数（±1 表示）

        Returns:
            Walsh-Hadamard 变换结果
        """
        # 转换为 ±1 表示
        h = 1 - 2 * f.astype(np.int32)

        n = len(h)
        step = 1

        while step < n:
            for i in range(0, n, step * 2):
                for j in range(i, i + step):
                    # Butterfly operation
                    temp = h[j]
                    h[j] = temp + h[j + step]
                    h[j + step] = temp - h[j + step]
            step *= 2

        return h

    def differential_uniformity(self) -> int:
        """
        计算差分均匀度

        差分均匀度 = max_{α≠0, β} #{x : S(x) ⊕ S(x⊕α) = β}

        Returns:
            差分均匀度值
        """
        if self._diff_uniformity is not None:
            return self._diff_uniformity

        ddt = self.get_ddt()

        # 排除 α=0 的情况（第一行）
        self._diff_uniformity = int(np.max(ddt[1:, :]))

        return self._diff_uniformity

    def analyze(self) -> Dict:
        """
        执行完整分析

        Returns:
            包含所有分析结果的字典
        """
        return {
            'nonlinearity': self.nonlinearity(),
            'differential_uniformity': self.differential_uniformity(),
            'ddt': self.get_ddt().tolist(),
            'lat': self.get_lat().tolist(),
        }