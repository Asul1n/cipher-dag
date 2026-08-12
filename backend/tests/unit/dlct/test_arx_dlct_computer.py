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

from backend.app.services.dlct.input_normalizer import normalize_structured_config

CHA_CHA_QR = {
    'bitwidth': 32,
    'inputs': [f'x{i}' for i in range(16)],
    'outputs': [f'x{i}' for i in range(16)],
    'macros': {
        'qr': {
            'params': ['a', 'b', 'c', 'd'],
            'ops': [
                {'op': 'modadd', 'inputs': ['a', 'b'], 'output': '_a1'},
                {'op': 'xor', 'inputs': ['d', '_a1'], 'output': '_d1'},
                {'op': 'rotate', 'input': '_d1', 'output': '_d2', 'shift': 16, 'direction': 'left'},
                {'op': 'modadd', 'inputs': ['c', '_d2'], 'output': '_c1'},
                {'op': 'xor', 'inputs': ['b', '_c1'], 'output': '_b1'},
                {'op': 'rotate', 'input': '_b1', 'output': '_b2', 'shift': 12, 'direction': 'left'},
                {'op': 'modadd', 'inputs': ['_a1', '_b2'], 'output': '_a2'},
                {'op': 'xor', 'inputs': ['_d2', '_a2'], 'output': '_d3'},
                {'op': 'rotate', 'input': '_d3', 'output': '_d4', 'shift': 8, 'direction': 'left'},
                {'op': 'modadd', 'inputs': ['_c1', '_d4'], 'output': '_c2'},
                {'op': 'xor', 'inputs': ['_b2', '_c2'], 'output': '_b3'},
                {'op': 'rotate', 'input': '_b3', 'output': '_b4', 'shift': 7, 'direction': 'left'},
            ],
            'results': {'a': '_a2', 'b': '_b4', 'c': '_c2', 'd': '_d4'},
        },
    },
    'applications': [
        {'macro': 'qr', 'bind': {'a': 'x0', 'b': 'x4', 'c': 'x8', 'd': 'x12'}},
        {'macro': 'qr', 'bind': {'a': 'x1', 'b': 'x5', 'c': 'x9', 'd': 'x13'}},
        {'macro': 'qr', 'bind': {'a': 'x2', 'b': 'x6', 'c': 'x10', 'd': 'x14'}},
        {'macro': 'qr', 'bind': {'a': 'x3', 'b': 'x7', 'c': 'x11', 'd': 'x15'}},
        {'macro': 'qr', 'bind': {'a': 'x0', 'b': 'x5', 'c': 'x10', 'd': 'x15'}},
        {'macro': 'qr', 'bind': {'a': 'x1', 'b': 'x6', 'c': 'x11', 'd': 'x12'}},
        {'macro': 'qr', 'bind': {'a': 'x2', 'b': 'x7', 'c': 'x8', 'd': 'x13'}},
        {'macro': 'qr', 'bind': {'a': 'x3', 'b': 'x4', 'c': 'x9', 'd': 'x14'}},
    ],
}

CHACHA_PAYLOAD = {
    'basicParams': {
        'algorithmName': 'ChaCha round',
        'roundNum': 1,
        'blockSize': 512,
        'branchNum': 16,
    },
    'roundFunction': {'nodes': [], 'edges': []},
}


class TestARXMacroCompute:
    """宏展开后的完整 ChaCha 一轮通过 ARX 计算机分析。"""

    def test_macro_expanded_chacha_round_specific_pair(self):
        normalized = normalize_structured_config(
            {'structure': 'arx', 'arx': CHA_CHA_QR},
            {'blockSize': 512, 'branchNum': 16},
        )
        assert normalized.arx is not None
        assert len(normalized.arx['ops']) == 128

        computer = ARXDLCTComputer(CHACHA_PAYLOAD)
        # 具体 (Δ, λ) 查询走蒙特卡洛（512-bit 状态），小样本保持测试快
        result = computer.compute(
            arx=normalized.arx,
            delta=0x1,
            lambda_mask=0x1,
            num_samples=2000,
        )
        assert result.success is True
        assert 'dlct_value' in result.metadata
        assert -0.5 - 1e-9 <= result.metadata['dlct_value'] <= 0.5 + 1e-9
        assert result.metadata['method'] == 'monte_carlo'


class TestARXGraphInput:
    """图输入（roundFunction）下的 ARX DLCT。"""

    def _chacha_qr_graph(self):
        nodes = []
        edges = []
        name_to_id = {}
        qr_ops = [
            {'op': 'modadd', 'inputs': ['a', 'b'], 'output': '_a1'},
            {'op': 'xor', 'inputs': ['d', '_a1'], 'output': '_d1'},
            {'op': 'rotate', 'input': '_d1', 'output': '_d2', 'shift': 16, 'direction': 'left'},
            {'op': 'modadd', 'inputs': ['c', '_d2'], 'output': '_c1'},
            {'op': 'xor', 'inputs': ['b', '_c1'], 'output': '_b1'},
            {'op': 'rotate', 'input': '_b1', 'output': '_b2', 'shift': 12, 'direction': 'left'},
            {'op': 'modadd', 'inputs': ['_a1', '_b2'], 'output': '_a2'},
            {'op': 'xor', 'inputs': ['_d2', '_a2'], 'output': '_d3'},
            {'op': 'rotate', 'input': '_d3', 'output': '_d4', 'shift': 8, 'direction': 'left'},
            {'op': 'modadd', 'inputs': ['_c1', '_d4'], 'output': '_c2'},
            {'op': 'xor', 'inputs': ['_b2', '_c2'], 'output': '_b3'},
            {'op': 'rotate', 'input': '_b3', 'output': '_b4', 'shift': 7, 'direction': 'left'},
        ]
        for name in ['a', 'b', 'c', 'd']:
            nid = f"in_{name}"
            name_to_id[name] = nid
            nodes.append({"id": nid, "type": "plain-var",
                          "data": {"name": name, "mode": "input", "bitwidth": 32}})
        for i, op in enumerate(qr_ops):
            nid = f"op_{i}"
            data = {"name": op["output"]}
            if op["op"] == "rotate":
                data["offset"] = op["shift"]
                data["direction"] = op["direction"]
            nodes.append({"id": nid, "type": op["op"], "data": data})
            name_to_id[op["output"]] = nid
            for src in (op.get("inputs") or [op.get("input")]):
                edges.append({"source": name_to_id[src], "target": nid})
        for name in ['_a2', '_b4', '_c2', '_d4']:
            nid = f"out_{name}"
            nodes.append({"id": nid, "type": "plain-var",
                          "data": {"name": f"{name}_out", "mode": "output"}})
            edges.append({"source": name_to_id[name], "target": nid})
        return {"nodes": nodes, "edges": edges}

    def test_compute_from_graph(self):
        """ARX 计算机直接接受 ARX 图（roundFunction）。"""
        payload = {
            'basicParams': {'algorithmName': 'ChaCha QR', 'roundNum': 1,
                            'blockSize': 128, 'branchNum': 4},
            'roundFunction': self._chacha_qr_graph(),
        }
        computer = ARXDLCTComputer(payload)
        result = computer.compute(
            round_function=payload['roundFunction'],
            delta=0x1,
            lambda_mask=0x1,
            num_samples=1000,
        )
        assert result.success is True
        assert 'dlct_value' in result.metadata
        assert -0.5 - 1e-9 <= result.metadata['dlct_value'] <= 0.5 + 1e-9
