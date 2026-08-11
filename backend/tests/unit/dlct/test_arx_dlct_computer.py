"""Unit tests for ARXDLCTComputer."""

import numpy as np

from backend.app.services.dlct.arx_dlct_computer import ARXDLCTComputer

SPECK32_ARX = {
    'bitwidth': 8,  # 用 8-bit 便于测试
    'inputs': ['x', 'y'],
    'outputs': ['x_p', 'y_p'],
    'ops': [
        {'op': 'rotate', 'input': 'x', 'output': 'x_r', 'shift': 3, 'direction': 'right'},
        {'op': 'modadd', 'inputs': ['x_r', 'y'], 'output': 'x_p'},
        {'op': 'rotate', 'input': 'y', 'output': 'y_l', 'shift': 1, 'direction': 'left'},
        {'op': 'xor', 'inputs': ['x_p', 'y_l'], 'output': 'y_p'},
    ],
}

PAYLOAD = {
    'basicParams': {
        'algorithmName': 'MiniSPECK',
        'roundNum': 1,
        'blockSize': 16,
        'branchNum': 2,
    },
    'roundFunction': {'nodes': [], 'edges': []},
}


class TestARXDLCTComputer:
    def test_supported_scope(self):
        computer = ARXDLCTComputer(PAYLOAD)
        assert 'arx' in computer.get_supported_scope()

    def test_specific_pair_exact_small_state(self):
        """小状态（16 bit 输入）用精确枚举计算特定对。"""
        computer = ARXDLCTComputer(PAYLOAD)
        result = computer.compute(
            arx=SPECK32_ARX,
            delta=0x0101,      # Δx=1, Δy=1 (各 8-bit)
            lambda_mask=0x0001,  # 掩码只作用于 y_p 的 bit0
        )
        assert result.success is True
        assert 'dlct_value' in result.metadata
        assert -0.5 - 1e-9 <= result.metadata['dlct_value'] <= 0.5 + 1e-9

    def test_specific_pair_zero_delta(self):
        computer = ARXDLCTComputer(PAYLOAD)
        result = computer.compute(arx=SPECK32_ARX, delta=0, lambda_mask=0x1)
        assert result.success is True
        assert result.metadata['dlct_value'] == 0.0

    def test_random_search_returns_pairs(self):
        """随机搜索应返回若干高偏差对（默认无具体查询）。"""
        computer = ARXDLCTComputer(PAYLOAD)
        result = computer.compute(
            arx=SPECK32_ARX,
            num_candidates=30,
            num_samples=500,
            rng=np.random.default_rng(42),
        )
        assert result.success is True
        assert len(result.trail) > 0
        for pair in result.trail:
            assert 'delta' in pair
            assert 'lambda' in pair
            assert 'dlct_value' in pair

    def test_missing_arx_returns_error(self):
        computer = ARXDLCTComputer(PAYLOAD)
        result = computer.compute()
        assert result.success is False
        assert 'arx' in result.error_message.lower()
