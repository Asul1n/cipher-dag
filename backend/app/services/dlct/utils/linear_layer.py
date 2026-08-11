"""线性层转置传播工具。

用于 DLCT 分析中的结构分解法，实现线性层的转置传播。
"""

import numpy as np
from typing import Dict, List, Optional
from loguru import logger


class LinearLayerProcessor:
    """线性层处理器。

    实现线性层的转置传播，用于 DLCT 分析中的结构分解法。

    核心理论：
        如果 F(x) = L(G(x))，其中 L 是线性变换，
        则 DLCT_F(Δ, λ) = DLCT_G(Δ, L^T(λ))
        因为 λ·L(x) = (L^T λ)·x

    支持的线性层类型：
        - PERMUTATION: 置换层（转置为逆置换）
        - MATRIX: 矩阵线性层（转置为矩阵的转置）
        - XOR: 异或层（通常保持掩码不变）
        - ROTATE: 旋转层（保持掩码不变）
    """

    # 线性层类型常量
    LAYER_TYPE_PERMUTATION = 'PERMUTATION'
    LAYER_TYPE_MATRIX = 'MATRIX'
    LAYER_TYPE_XOR = 'XOR'
    LAYER_TYPE_ROTATE = 'ROTATE'
    LAYER_TYPE_XOR_ROTATIONS = 'XOR_ROTATIONS'

    @classmethod
    def propagate_transpose(
        cls,
        lambda_mask: int,
        linear_layer: Dict,
        bit_width: int = 32
    ) -> int:
        """执行线性层的转置传播。

        根据线性层类型调用不同的传播方法。

        Args:
            lambda_mask: 输入的线性掩码（lambda）
            linear_layer: 线性层定义字典，包含：
                - 'type': 层类型（PERMUTATION, MATRIX, XOR, ROTATE）
                - 'perm_table': 置换表（仅 PERMUTATION 类型需要）
                - 'matrix': 矩阵（仅 MATRIX 类型需要）
                - 'shift': 旋转位数（仅 ROTATE 类型需要）
                - 'direction': 旋转方向（仅 ROTATE 类型需要）
            bit_width: 位宽，默认为 32

        Returns:
            传播后的线性掩码

        Raises:
            ValueError: 如果线性层类型未知或参数缺失
        """
        layer_type = linear_layer.get('type')

        if layer_type == cls.LAYER_TYPE_PERMUTATION:
            perm_table = linear_layer.get('perm_table')
            if perm_table is None:
                raise ValueError("PERMUTATION 层缺少 'perm_table' 参数")
            return cls.propagate_permutation_transpose(
                lambda_mask, perm_table, bit_width
            )

        elif layer_type == cls.LAYER_TYPE_MATRIX:
            matrix = linear_layer.get('matrix')
            if matrix is None:
                raise ValueError("MATRIX 层缺少 'matrix' 参数")
            return cls.propagate_matrix_transpose(lambda_mask, matrix)

        elif layer_type == cls.LAYER_TYPE_XOR:
            # XOR 操作通常保持掩码不变（在单活跃掩码假设下）
            logger.debug(f"XOR 层：掩码保持不变 {lambda_mask:#x}")
            return lambda_mask

        elif layer_type == cls.LAYER_TYPE_ROTATE:
            # ROTATE 操作：掩码也需要相应旋转（但这通常在传播前处理）
            # 在转置传播中，旋转保持不变（自逆操作）
            shift = linear_layer.get('shift', 0)
            direction = linear_layer.get('direction', 'left')
            logger.debug(f"ROTATE 层：掩码保持不变 {lambda_mask:#x} (shift={shift}, dir={direction})")
            return lambda_mask

        elif layer_type == cls.LAYER_TYPE_XOR_ROTATIONS:
            rotations = linear_layer.get('rotations')
            if rotations is None:
                raise ValueError("XOR_ROTATIONS 层缺少 'rotations' 参数")
            return cls.propagate_xor_rotations_transpose(
                lambda_mask, rotations, bit_width
            )

        else:
            raise ValueError(f"未知的线性层类型: {layer_type}")

    @classmethod
    def propagate_permutation_transpose(
        cls,
        lambda_mask: int,
        perm_table: List[int],
        bit_width: int
    ) -> int:
        """处理置换层的转置传播。

        置换的转置是逆置换（inverse permutation）。

        Args:
            lambda_mask: 输入的线性掩码
            perm_table: 置换表，perm_table[i] 表示原位置 i 的比特移到的新位置
            bit_width: 位宽

        Returns:
            应用逆置换后的线性掩码

        Example:
            >>> perm_table = [3, 2, 1, 0]  # 逆序置换
            >>> lambda_mask = 0b1101  # bit 0, 2, 3 激活
            >>> # 原置换：bit 0→3, bit 1→2, bit 2→1, bit 3→0
            >>> # 逆置换：bit 3→0, bit 2→1, bit 1→2, bit 0→3
            >>> # 结果：bit 3, 2, 0 激活 → 0b1101
        """
        # 计算逆置换表
        inverse_perm = cls._compute_inverse_permutation(perm_table)

        # 应用逆置换到掩码
        result_mask = 0
        for i in range(min(len(perm_table), bit_width)):
            if (lambda_mask >> i) & 1:
                # 如果原位置 i 的比特为 1，则在新位置 inverse_perm[i] 设置为 1
                if inverse_perm[i] < bit_width:
                    result_mask |= (1 << inverse_perm[i])

        logger.debug(
            f"置换转置传播：{lambda_mask:#x} -> {result_mask:#x} "
            f"(perm={perm_table}, inverse={inverse_perm})"
        )

        return result_mask

    @classmethod
    def propagate_matrix_transpose(
        cls,
        lambda_mask: int,
        matrix: np.ndarray
    ) -> int:
        """处理矩阵线性层的转置传播。

        公式：λ' = M^T @ λ（模 2 矩阵乘法）

        Args:
            lambda_mask: 输入的线性掩码（表示为整数）
            matrix: 线性变换矩阵（numpy 数组）

        Returns:
            应用转置矩阵乘法后的线性掩码

        Example:
            >>> matrix = np.eye(4, dtype=int)  # 单位矩阵
            >>> lambda_mask = 0b1010
            >>> # 单位矩阵的转置还是单位矩阵，掩码不变
            >>> result = propagate_matrix_transpose(0b1010, matrix)
            >>> result == 0b1010
            True
        """
        # 确保矩阵是 numpy 数组
        matrix = np.asarray(matrix, dtype=int)

        # 获取矩阵维度
        n_rows, n_cols = matrix.shape

        # 将 lambda_mask 转换为向量
        lambda_vector = np.zeros((n_cols, 1), dtype=int)
        for i in range(min(n_cols, 64)):  # 假设最多 64 位
            if (lambda_mask >> i) & 1:
                lambda_vector[i, 0] = 1

        # 计算转置矩阵
        matrix_transpose = matrix.T

        # 执行模 2 矩阵乘法：λ' = M^T @ λ
        result_vector = np.mod(np.dot(matrix_transpose, lambda_vector), 2)

        # 将结果向量转换回整数掩码
        result_mask = 0
        for i in range(min(n_rows, 64)):
            if result_vector[i, 0] & 1:
                result_mask |= (1 << i)

        logger.debug(
            f"矩阵转置传播：{lambda_mask:#x} -> {result_mask:#x} "
            f"(matrix shape: {matrix.shape})"
        )

        return result_mask

    @classmethod
    def propagate_forward(
        cls,
        lambda_mask: int,
        linear_layer: Dict,
        bit_width: int = 32
    ) -> int:
        """执行线性层的正向传播（非转置）。

        转置传播用于「输入掩码 → S盒层掩码」（DLCT 分析 λ' = L^T(λ)）。
        正向传播用于「S盒层掩码 → 轮函数输出掩码」（展示轮函数级的 λ = L(λ')）。

        Args:
            lambda_mask: 待传播的掩码（S盒层掩码）
            linear_layer: 线性层定义字典
            bit_width: 位宽

        Returns:
            正向传播后的掩码（轮函数输出掩码）
        """
        layer_type = linear_layer.get('type')

        if layer_type == cls.LAYER_TYPE_PERMUTATION:
            perm_table = linear_layer.get('perm_table')
            if perm_table is None:
                raise ValueError("PERMUTATION 层缺少 'perm_table' 参数")
            return cls.apply_permutation_direct(lambda_mask, perm_table, bit_width)

        elif layer_type == cls.LAYER_TYPE_MATRIX:
            matrix = linear_layer.get('matrix')
            if matrix is None:
                raise ValueError("MATRIX 层缺少 'matrix' 参数")
            return cls.propagate_matrix_forward(lambda_mask, matrix)

        elif layer_type == cls.LAYER_TYPE_XOR_ROTATIONS:
            rotations = linear_layer.get('rotations')
            if rotations is None:
                raise ValueError("XOR_ROTATIONS 层缺少 'rotations' 参数")
            matrix = cls.build_matrix_from_rotations(rotations, bit_width)
            return cls.propagate_matrix_forward(lambda_mask, matrix)

        elif layer_type in (cls.LAYER_TYPE_XOR, cls.LAYER_TYPE_ROTATE, 'none'):
            return lambda_mask

        else:
            raise ValueError(f"未知的线性层类型: {layer_type}")

    @classmethod
    def propagate_matrix_forward(
        cls,
        lambda_mask: int,
        matrix: np.ndarray
    ) -> int:
        """处理矩阵线性层的正向传播。

        公式：λ_out = M @ λ（模 2 矩阵乘法）

        Args:
            lambda_mask: 输入的线性掩码
            matrix: 线性变换矩阵（numpy 数组）

        Returns:
            应用正向矩阵乘法后的线性掩码
        """
        matrix = np.asarray(matrix, dtype=int)
        n_rows, n_cols = matrix.shape

        lambda_vector = np.zeros((n_cols, 1), dtype=int)
        for i in range(min(n_cols, 64)):
            if (lambda_mask >> i) & 1:
                lambda_vector[i, 0] = 1

        result_vector = np.mod(np.dot(matrix, lambda_vector), 2)

        result_mask = 0
        for i in range(min(n_rows, 64)):
            if result_vector[i, 0] & 1:
                result_mask |= (1 << i)

        return result_mask

    @classmethod
    def build_matrix_from_rotations(
        cls,
        rotations: List[int],
        bit_width: int
    ) -> np.ndarray:
        """把「旋转+XOR」线性层折叠成 GF(2) 矩阵。

        L(x) = ⊕_{r in rotations} rotate_left(x, r)

        rotate_left(x, r) 的输出位 i = 输入位 (i - r) mod bit_width。

        Args:
            rotations: 旋转量列表（含 0）
            bit_width: 位宽

        Returns:
            bit_width x bit_width 的 numpy 矩阵，matrix[i][j] = 1 当输出位 i 依赖输入位 j
        """
        matrix = np.zeros((bit_width, bit_width), dtype=int)
        for i in range(bit_width):
            for r in rotations:
                j = (i - r) % bit_width
                matrix[i][j] ^= 1  # XOR 累加
        return matrix

    @classmethod
    def propagate_xor_rotations_transpose(
        cls,
        lambda_mask: int,
        rotations: List[int],
        bit_width: int
    ) -> int:
        """处理 XOR_ROTATIONS 线性层的转置传播（λ' = L^T(λ)）。"""
        matrix = cls.build_matrix_from_rotations(rotations, bit_width)
        return cls.propagate_matrix_transpose(lambda_mask, matrix)

    @staticmethod
    def _compute_inverse_permutation(perm_table: List[int]) -> List[int]:
        """计算置换表的逆置换。

        Args:
            perm_table: 原置换表，perm_table[i] = j 表示位置 i 的元素移到位置 j

        Returns:
            逆置换表，inverse_perm[j] = i 满足 perm_table[i] = j

        Example:
            >>> perm_table = [3, 2, 1, 0]  # 逆序
            >>> inverse_perm = _compute_inverse_permutation(perm_table)
            >>> inverse_perm
            [3, 2, 1, 0]  # 还是逆序（自逆）
        """
        # 创建逆置换表
        max_pos = max(perm_table) if perm_table else -1
        inverse_perm = [0] * (max_pos + 1)

        for i, j in enumerate(perm_table):
            if j < len(inverse_perm):
                inverse_perm[j] = i

        return inverse_perm

    @staticmethod
    def apply_permutation_direct(
        lambda_mask: int,
        perm_table: List[int],
        bit_width: int
    ) -> int:
        """直接应用置换（非转置）到掩码。

        这个方法用于验证和理解置换操作。

        Args:
            lambda_mask: 输入的线性掩码
            perm_table: 置换表
            bit_width: 位宽

        Returns:
            应用置换后的掩码
        """
        result_mask = 0
        for i in range(min(len(perm_table), bit_width)):
            if (lambda_mask >> i) & 1:
                # 如果位置 i 的比特为 1，则在位置 perm_table[i] 设置为 1
                new_pos = perm_table[i]
                if new_pos < bit_width:
                    result_mask |= (1 << new_pos)

        return result_mask