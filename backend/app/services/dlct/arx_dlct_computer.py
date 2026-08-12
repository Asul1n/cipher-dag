"""ARX 结构的 DLCT 计算机。

针对由模加（modadd）、循环移位（rotate）、异或（xor）组成的 ARX 轮函数，
计算其 DLCT。输入为 arx 结构化配置（见 input_normalizer.NormalizedDLCTInput.arx）。

计算策略：
    - 具体 (Δ, λ) 查询：
        总输入位宽 ≤ 16 时精确枚举；否则蒙特卡洛实验估计。
    - 无具体查询时：随机搜索 (Δ, λ) 候选，返回最高偏差对（适合演示，
      避免超大位宽下要求用户输入 64-bit 值）。
"""

import math
from typing import Dict, List, Any, Optional
from loguru import logger
import numpy as np

from .base_dlct_computer import BaseDLCTComputer, DLCTResult
from .exceptions import DLCTValidationError
from .utils.modadd_dlct import apply_arx_ops, _parity
from .input_normalizer import graph_to_arx_ops

# 精确枚举的总输入位宽上限（2^(2*EXACT_BITWIDTH) 状态）
EXACT_MAX_INPUT_BITS = 16


class ARXDLCTComputer(BaseDLCTComputer):
    """ARX 轮函数的 DLCT 计算机。"""

    def __init__(self, payload: Dict[str, Any], config: Optional[Dict] = None):
        super().__init__(payload, config)

    def get_supported_scope(self) -> List[str]:
        return ['round', 'arx']

    def compute(
        self,
        round_function: Optional[Dict] = None,
        algorithm_info: Optional[Dict] = None,
        **kwargs
    ) -> DLCTResult:
        """计算 ARX 轮函数的 DLCT。

        Args:
            arx: arx 结构化配置（含 bitwidth/inputs/outputs/ops）
            delta: 具体输入差分（十进制整数）
            lambda_mask: 具体输出掩码
            num_samples: 实验估计采样数
            num_candidates: 随机搜索的候选 (Δ, λ) 对数
            threshold: 高偏差筛选阈值
            max_pairs: 返回的候选对上限
            rng: 随机数生成器（测试注入用）
        """
        try:
            arx = kwargs.get('arx')
            if arx is None:
                # 尝试从图解析（modadd/rotate/xor 图）
                arx = graph_to_arx_ops(round_function or {}, self.block_size)
                if arx is None or not arx.get('ops'):
                    return DLCTResult(
                        success=False,
                        error_message="ARX 分析需要结构化 arx 配置，或包含 modadd/rotate/xor 节点的 ARX 图",
                    )

            bitwidth = arx.get('bitwidth', 32)
            inputs = arx.get('inputs', [])
            outputs = arx.get('outputs', [])
            ops = arx.get('ops', [])

            if not inputs or not outputs or not ops:
                raise DLCTValidationError("arx 配置缺少 inputs/outputs/ops")

            total_input_bits = bitwidth * len(inputs)
            delta = kwargs.get('delta')
            lambda_mask = kwargs.get('lambda_mask')
            rng = kwargs.get('rng')

            # 状态自适应：大状态显著降低随机搜索/采样规模，保证演示可用
            if total_input_bits > 128:
                default_candidates = 15
                default_samples = 800
            else:
                default_candidates = 100
                default_samples = 2000

            if delta is not None and lambda_mask is not None:
                dlct_value = self._evaluate_pair(
                    ops, inputs, outputs, bitwidth,
                    delta, lambda_mask,
                    num_samples=kwargs.get('num_samples', default_samples),
                    rng=rng,
                )
                result = DLCTResult(
                    success=True,
                    probability=dlct_value,
                    weight=self._dlct_to_weight(dlct_value),
                    metadata={
                        'delta': delta,
                        'lambda_mask': lambda_mask,
                        'dlct_value': dlct_value,
                        'total_input_bits': total_input_bits,
                        'method': 'exact' if total_input_bits <= EXACT_MAX_INPUT_BITS else 'monte_carlo',
                    },
                    trail=[{
                        'delta': delta,
                        'lambda': lambda_mask,
                        'dlct_value': dlct_value,
                    }],
                )
            else:
                high_bias_pairs = self._random_search(
                    ops, inputs, outputs, bitwidth,
                    num_candidates=kwargs.get('num_candidates', default_candidates),
                    num_samples=kwargs.get('num_samples', default_samples),
                    threshold=kwargs.get('threshold', 0.25),
                    max_pairs=kwargs.get('max_pairs', 100),
                    rng=rng,
                )
                result = DLCTResult(
                    success=True,
                    metadata={
                        'num_samples': kwargs.get('num_samples', default_samples),
                        'num_candidates': kwargs.get('num_candidates', default_candidates),
                        'high_bias_count': len(high_bias_pairs),
                        'total_input_bits': total_input_bits,
                        'method': 'random_search',
                    },
                    trail=high_bias_pairs,
                )

            logger.info(f"ARX DLCT completed: success={result.success}, pairs={len(result.trail)}")
            return result

        except DLCTValidationError as e:
            return DLCTResult(success=False, error_message=e.message)
        except Exception as e:
            logger.error(f"ARX DLCT computation error: {e}")
            return DLCTResult(success=False, error_message=f"ARX DLCT failed: {str(e)}")

    @staticmethod
    def _random_value(rng: np.random.Generator, bits: int) -> int:
        """生成 [0, 2^bits) 的随机整数，按 32 位分块避免 int64 溢出。"""
        value = 0
        remaining = bits
        while remaining > 0:
            take = min(32, remaining)
            chunk = int(rng.integers(0, 1 << take))
            value = (value << take) | chunk
            remaining -= take
        return value

    def _split_state(self, value: int, names: List[str], bitwidth: int) -> Dict[str, int]:
        """把整体状态整数拆成各输入变量。names[0] 取最低 bitwidth 位。"""
        mask = (1 << bitwidth) - 1
        state = {}
        for i, name in enumerate(names):
            state[name] = (value >> (i * bitwidth)) & mask
        return state

    def _join_outputs(self, state: Dict[str, int], outputs: List[str], bitwidth: int) -> int:
        """把各输出变量合并为整体输出整数。outputs[0] 占最低 bitwidth 位。"""
        result = 0
        for i, name in enumerate(outputs):
            result |= (state[name] & ((1 << bitwidth) - 1)) << (i * bitwidth)
        return result

    def _evaluate_round(
        self, ops: List[Dict], inputs: List[str], outputs: List[str],
        bitwidth: int, input_value: int
    ) -> int:
        """给定整体输入值，计算整体输出值。"""
        state = self._split_state(input_value, inputs, bitwidth)
        final_state = apply_arx_ops(ops, state, bitwidth)
        return self._join_outputs(final_state, outputs, bitwidth)

    def _evaluate_pair(
        self, ops: List[Dict], inputs: List[str], outputs: List[str],
        bitwidth: int, delta: int, lambda_mask: int,
        num_samples: int = 20000, rng: np.random.Generator = None
    ) -> float:
        """计算特定 (Δ, λ) 的 DLCT 值。"""
        total_input_bits = bitwidth * len(inputs)
        if delta == 0:
            return 0.0
        if lambda_mask == 0:
            return 0.0

        def dot_with_output(out_value: int) -> int:
            return _parity(lambda_mask & out_value)

        if total_input_bits <= EXACT_MAX_INPUT_BITS:
            count = 0
            total = 1 << total_input_bits
            for p in range(total):
                p2 = p ^ delta
                out1 = self._evaluate_round(ops, inputs, outputs, bitwidth, p)
                out2 = self._evaluate_round(ops, inputs, outputs, bitwidth, p2)
                if dot_with_output(out1 ^ out2) == 0:
                    count += 1
            return count / total - 0.5

        # 蒙特卡洛
        if rng is None:
            rng = np.random.default_rng()
        agree = 0
        for _ in range(num_samples):
            p = self._random_value(rng, total_input_bits)
            p2 = p ^ delta
            out1 = self._evaluate_round(ops, inputs, outputs, bitwidth, p)
            out2 = self._evaluate_round(ops, inputs, outputs, bitwidth, p2)
            if dot_with_output(out1 ^ out2) == 0:
                agree += 1
        return agree / num_samples - 0.5

    def _random_search(
        self, ops: List[Dict], inputs: List[str], outputs: List[str],
        bitwidth: int, num_candidates: int, num_samples: int,
        threshold: float, max_pairs: int, rng: np.random.Generator = None
    ) -> List[Dict[str, Any]]:
        """随机搜索高偏差 (Δ, λ) 对。"""
        if rng is None:
            rng = np.random.default_rng()

        total_input_bits = bitwidth * len(inputs)
        total_output_bits = bitwidth * len(outputs)

        best = []
        for _ in range(num_candidates):
            delta = self._random_value(rng, total_input_bits)
            if delta == 0:
                delta = 1
            lambda_mask = self._random_value(rng, total_output_bits)
            if lambda_mask == 0:
                lambda_mask = 1
            dlct_value = self._evaluate_pair(
                ops, inputs, outputs, bitwidth, delta, lambda_mask,
                num_samples=num_samples, rng=rng,
            )
            best.append({
                'delta': delta,
                'lambda': lambda_mask,
                'dlct_value': dlct_value,
                'abs_dlct': abs(dlct_value),
            })

        best.sort(key=lambda x: x['abs_dlct'], reverse=True)
        return best[:max_pairs]

    def _dlct_to_weight(self, dlct_value: float) -> int:
        """DLCT 值转权重：-log2(|DLCT|)。"""
        if abs(dlct_value) < 1e-12:
            return 999
        return int(round(-math.log2(abs(dlct_value))))
