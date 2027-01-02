from dataclasses import dataclass, field
from typing import List

@dataclass
class CipherConfig:
    block_size: int
    rounds: int
    branch_number: int
    sbox_bit: int
    sbox_content: List[int]
    matrix: List[List[int]]
    nonlinear_type: str

    # 派生属性自动计算
    half_block_size: int = field(init=False)
    quarter_block_size: int = field(init=False)
    word_size: int = field(init=False)  # Blocksize / Branch_number

    def __post_init__(self):
        self.half_block_size = self.block_size // 2
        self.quarter_block_size = self.block_size // 4
        self.word_size = self.block_size // self.branch_number

    def matrix_mul(self, vec: List[str]) -> List[str]:
        """
        GF(2) 矩阵乘法（差分传播用原始矩阵 M）。
        元素为 1 的位置用 BVXOR 累加。
        """
        n = len(self.matrix)
        result = []
        for i in range(n):
            terms = [vec[j] for j in range(n) if self.matrix[i][j] == 1]
            if not terms:
                result.append("0bin0")
            elif len(terms) == 1:
                result.append(terms[0])
            else:
                expr = terms[0]
                for t in terms[1:]:
                    expr = f"BVXOR({expr}, {t})"
                result.append(expr)
        return result

    def matrix_transpose_mul(self, vec: List[str]) -> List[str]:
        """
        转置矩阵乘法（线性传播用 M^T）。
        """
        n = len(self.matrix)
        result = []
        for i in range(n):
            terms = [vec[j] for j in range(n) if self.matrix[j][i] == 1]
            if not terms:
                result.append("0bin0")
            elif len(terms) == 1:
                result.append(terms[0])
            else:
                expr = terms[0]
                for t in terms[1:]:
                    expr = f"BVXOR({expr}, {t})"
                result.append(expr)
        return result