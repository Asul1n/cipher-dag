"""
差分概率计算器

计算差分路径的精确概率。
"""

import math
from typing import Dict, List, Optional
from loguru import logger


class ProbabilityCalculator:
    """
    差分概率计算器

    根据差分分布表（DDT）计算路径的精确概率。
    """

    def __init__(self, sbox_ddt: Optional[Dict[int, Dict[int, float]]] = None):
        """
        初始化概率计算器

        Args:
            sbox_ddt: S-box 差分分布表
                格式: {input_diff: {output_diff: probability}}
        """
        self.ddt = sbox_ddt or {}

    def calculate_path_probability(self,
                                     solution: Dict[str, str],
                                     sbox_positions: List[Dict[str, str]]) -> float:
        """
        计算差分路径的精确概率

        Args:
            solution: 求解器返回的变量赋值
            sbox_positions: S-box 位置信息
                [{'input_var': 'x_0', 'output_var': 'y_0'}, ...]

        Returns:
            float: 差分路径概率
        """
        if not self.ddt:
            logger.warning("未提供 S-box DDT，无法计算精确概率")
            return 0.0

        log_prob = 0.0
        active_sbox_count = 0

        for sbox in sbox_positions:
            input_diff = self._extract_diff_value(solution, sbox.get('input_var', ''))
            output_diff = self._extract_diff_value(solution, sbox.get('output_var', ''))

            if input_diff == 0:
                # 输入差分为零，S-box 未激活
                continue

            active_sbox_count += 1

            # 查找 DDT
            if input_diff in self.ddt and output_diff in self.ddt[input_diff]:
                prob = self.ddt[input_diff][output_diff]
                if prob > 0:
                    log_prob += math.log2(prob)

        if active_sbox_count == 0:
            return 1.0  # 无活跃 S-box，概率为 1

        return 2 ** log_prob

    def calculate_probability_bits(self, solution: Dict[str, str],
                                     sbox_positions: List[Dict[str, str]]) -> float:
        """
        计算差分概率的比特表示

        Args:
            solution: 求解器返回的变量赋值
            sbox_positions: S-box 位置信息

        Returns:
            float: 概率比特表示（如 -15.6 表示 2^-15.6）
        """
        if not self.ddt:
            return 0.0

        log_prob = 0.0

        for sbox in sbox_positions:
            input_diff = self._extract_diff_value(solution, sbox.get('input_var', ''))
            output_diff = self._extract_diff_value(solution, sbox.get('output_var', ''))

            if input_diff == 0:
                continue

            if input_diff in self.ddt and output_diff in self.ddt[input_diff]:
                prob = self.ddt[input_diff][output_diff]
                if prob > 0:
                    log_prob += math.log2(prob)

        return log_prob

    def count_active_sbox(self, solution: Dict[str, str],
                          sbox_positions: List[Dict[str, str]]) -> int:
        """
        统计活跃 S-box 数量

        Args:
            solution: 求解器返回的变量赋值
            sbox_positions: S-box 位置信息

        Returns:
            int: 活跃 S-box 数量
        """
        count = 0

        for sbox in sbox_positions:
            input_diff = self._extract_diff_value(solution, sbox.get('input_var', ''))
            if input_diff != 0:
                count += 1

        return count

    def _extract_diff_value(self, solution: Dict[str, str], var_prefix: str) -> int:
        """
        从解中提取差分值

        Args:
            solution: 求解器返回的变量赋值
            var_prefix: 变量前缀

        Returns:
            int: 差分值（整数）
        """
        # 尝试直接查找变量（比特向量格式：0bin0101...）
        if var_prefix in solution:
            val_str = solution[var_prefix]
            if val_str.startswith('0bin'):
                # 二进制格式
                bitstring = val_str[4:]
                return int(bitstring, 2)
            elif val_str.startswith('0hex'):
                # 十六进制格式
                hex_str = val_str[4:]
                return int(hex_str, 16)

        # 尝试从分离的比特变量中提取
        bits = []
        for i in range(8):  # 假设 8-bit S-box
            bit_var = f"{var_prefix}_{i}"
            if bit_var in solution:
                val = solution[bit_var]
                if isinstance(val, str):
                    bits.append(int(float(val)))
                else:
                    bits.append(int(val))

        if bits:
            # 转为整数
            value = 0
            for i, bit in enumerate(bits):
                value |= (bit << i)
            return value

        return 0

    @staticmethod
    def format_probability(prob: float) -> str:
        """
        格式化概率显示

        Args:
            prob: 概率值

        Returns:
            str: 格式化后的概率字符串
        """
        if prob >= 0.01:
            return f"{prob * 100:.2f}%"
        elif prob > 0:
            return f"{prob:.2e}"
        else:
            return "0"