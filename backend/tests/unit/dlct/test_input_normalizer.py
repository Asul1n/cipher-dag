"""Unit tests for DLCT input normalizer."""

import pytest

from backend.app.services.dlct.input_normalizer import (
    normalize_structured_config,
    NormalizedDLCTInput,
)
from backend.app.services.dlct.exceptions import DLCTValidationError


PRESENT_SBOX = [0xC, 0x5, 0x6, 0xB, 0x9, 0x0, 0xA, 0xD,
                0x3, 0xE, 0xF, 0x8, 0x4, 0x7, 0x1, 0x2]


class TestNormalizeSbox:
    def test_sbox_structure(self):
        config = {
            'structure': 'sbox',
            'sboxes': [{'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX}],
        }
        result = normalize_structured_config(config, {'blockSize': 4, 'branchNum': 1})
        assert isinstance(result, NormalizedDLCTInput)
        assert result.structure == 'sbox'
        assert result.sbox_layer is not None
        assert len(result.sbox_layer) == 1
        assert result.sbox_layer['sbox_0']['input_size'] == 4
        assert result.sbox_layer['sbox_0']['table'] == PRESENT_SBOX


class TestNormalizeSpn:
    def test_spn_structure_with_xor_rotations(self):
        config = {
            'structure': 'spn',
            'sboxes': [
                {'inputSize': 8, 'outputSize': 8, 'table': list(range(256))},
            ],
            'linearLayer': {'type': 'xor_rotations', 'rotations': [0, 2, 10, 18, 24], 'bitwidth': 32},
        }
        result = normalize_structured_config(config, {'blockSize': 32, 'branchNum': 4})
        assert result.structure == 'spn'
        assert result.linear_layer is not None
        assert result.linear_layer['type'] == 'XOR_ROTATIONS'
        assert result.linear_layer['rotations'] == [0, 2, 10, 18, 24]

    def test_spn_linear_layer_none(self):
        config = {
            'structure': 'spn',
            'sboxes': [{'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX}],
            'linearLayer': {'type': 'none'},
        }
        result = normalize_structured_config(config, {'blockSize': 4, 'branchNum': 1})
        assert result.linear_layer['type'] == 'none'


class TestNormalizeArx:
    def test_arx_structure(self):
        config = {
            'structure': 'arx',
            'arx': {
                'bitwidth': 32,
                'inputs': ['x', 'y'],
                'outputs': ['x_p', 'y_p'],
                'ops': [
                    {'op': 'rotate', 'input': 'x', 'output': 'x_r', 'shift': 7, 'direction': 'right'},
                    {'op': 'modadd', 'inputs': ['x_r', 'y'], 'output': 'x_p'},
                    {'op': 'rotate', 'input': 'y', 'output': 'y_l', 'shift': 2, 'direction': 'left'},
                    {'op': 'xor', 'inputs': ['x_p', 'y_l'], 'output': 'y_p'},
                ],
            },
        }
        result = normalize_structured_config(config, {'blockSize': 64, 'branchNum': 2})
        assert result.structure == 'arx'
        assert result.arx is not None
        assert result.arx['inputs'] == ['x', 'y']
        assert len(result.arx['ops']) == 4


class TestNormalizeErrors:
    def test_unknown_structure(self):
        with pytest.raises(DLCTValidationError):
            normalize_structured_config({'structure': 'unknown'}, {})

    def test_feistel_not_supported(self):
        with pytest.raises(DLCTValidationError, match='Feistel'):
            normalize_structured_config({'structure': 'feistel'}, {})

    def test_sbox_bad_table_length(self):
        with pytest.raises(DLCTValidationError, match='S-box table length'):
            normalize_structured_config(
                {'structure': 'sbox', 'sboxes': [{'inputSize': 4, 'outputSize': 4, 'table': list(range(8))}]},
                {'blockSize': 4, 'branchNum': 1},
            )

    def test_spn_missing_sboxes(self):
        with pytest.raises(DLCTValidationError, match='S盒'):
            normalize_structured_config(
                {'structure': 'spn', 'linearLayer': {'type': 'none'}},
                {'blockSize': 4, 'branchNum': 1},
            )

    def test_arx_missing_ops(self):
        with pytest.raises(DLCTValidationError, match='ops'):
            normalize_structured_config(
                {'structure': 'arx', 'arx': {'bitwidth': 32, 'inputs': ['x'], 'outputs': ['y'], 'ops': []}},
                {'blockSize': 32, 'branchNum': 1},
            )


# ChaCha quarter round 宏（标准参数，32-bit）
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
        # 列轮
        {'macro': 'qr', 'bind': {'a': 'x0', 'b': 'x4', 'c': 'x8', 'd': 'x12'}},
        {'macro': 'qr', 'bind': {'a': 'x1', 'b': 'x5', 'c': 'x9', 'd': 'x13'}},
        {'macro': 'qr', 'bind': {'a': 'x2', 'b': 'x6', 'c': 'x10', 'd': 'x14'}},
        {'macro': 'qr', 'bind': {'a': 'x3', 'b': 'x7', 'c': 'x11', 'd': 'x15'}},
        # 对角轮
        {'macro': 'qr', 'bind': {'a': 'x0', 'b': 'x5', 'c': 'x10', 'd': 'x15'}},
        {'macro': 'qr', 'bind': {'a': 'x1', 'b': 'x6', 'c': 'x11', 'd': 'x12'}},
        {'macro': 'qr', 'bind': {'a': 'x2', 'b': 'x7', 'c': 'x8', 'd': 'x13'}},
        {'macro': 'qr', 'bind': {'a': 'x3', 'b': 'x4', 'c': 'x9', 'd': 'x14'}},
    ],
}


class TestNormalizeArxMacros:
    """测试 ARX 宏展开。"""

    def test_no_macros_returns_unchanged(self):
        arx = {'bitwidth': 8, 'inputs': ['x'], 'outputs': ['y'],
               'ops': [{'op': 'xor', 'inputs': ['x'], 'output': 'y'}]}
        result = normalize_structured_config(
            {'structure': 'arx', 'arx': arx}, {'blockSize': 8, 'branchNum': 1}
        )
        assert len(result.arx['ops']) == 1
        assert 'macros' not in result.arx

    def test_simple_macro_one_application(self):
        arx = {
            'bitwidth': 8,
            'inputs': ['a', 'b'],
            'outputs': ['a', 'b'],
            'macros': {
                'swap': {
                    'params': ['p', 'q'],
                    'ops': [
                        {'op': 'xor', 'inputs': ['p', 'q'], 'output': '_t1'},
                        {'op': 'xor', 'inputs': ['_t1', 'q'], 'output': '_t2'},
                        {'op': 'xor', 'inputs': ['_t1', '_t2'], 'output': '_t3'},
                    ],
                    'results': {'p': '_t3', 'q': '_t2'},
                },
            },
            'applications': [
                {'macro': 'swap', 'bind': {'p': 'a', 'q': 'b'}},
            ],
        }
        result = normalize_structured_config(
            {'structure': 'arx', 'arx': arx}, {'blockSize': 16, 'branchNum': 2}
        )
        ops = result.arx['ops']
        # 3 宏操作 + 2 copy 回写
        assert len(ops) == 5
        # 参数替换 + 临时变量加 _0 后缀
        assert ops[0] == {'op': 'xor', 'inputs': ['a', 'b'], 'output': '_t1_0'}
        assert ops[1] == {'op': 'xor', 'inputs': ['_t1_0', 'b'], 'output': '_t2_0'}
        # copy 回写绑定变量
        assert ops[3] == {'op': 'copy', 'input': '_t3_0', 'output': 'a'}
        assert ops[4] == {'op': 'copy', 'input': '_t2_0', 'output': 'b'}
        assert 'macros' not in result.arx
        assert 'applications' not in result.arx

    def test_chacha_full_round_expansion_count(self):
        """ChaCha 一轮（4 列 + 4 对角 QR）展开为 8×(12+4) = 128 ops。"""
        result = normalize_structured_config(
            {'structure': 'arx', 'arx': CHA_CHA_QR}, {'blockSize': 512, 'branchNum': 16}
        )
        ops = result.arx['ops']
        assert len(ops) == 128
        # 第 0 个应用（绑定 x0,x4,x8,x12）的第一个操作
        assert ops[0] == {'op': 'modadd', 'inputs': ['x0', 'x4'], 'output': '_a1_0'}
        # 第 0 个应用的最后是 copy 回写 x12
        assert ops[15] == {'op': 'copy', 'input': '_d4_0', 'output': 'x12'}
        # 第 1 个应用的临时变量带 _1 后缀（防冲突）
        assert ops[16] == {'op': 'modadd', 'inputs': ['x1', 'x5'], 'output': '_a1_1'}

    def test_undefined_macro_raises(self):
        arx = {
            'bitwidth': 8,
            'inputs': ['x'],
            'outputs': ['y'],
            'macros': {'m': {'params': ['p'], 'ops': [], 'results': {'p': 'x'}}},
            'applications': [{'macro': 'nope', 'bind': {'p': 'x'}}],
        }
        with pytest.raises(DLCTValidationError, match='未定义的宏'):
            normalize_structured_config({'structure': 'arx', 'arx': arx}, {})

    def test_missing_bind_raises(self):
        arx = {
            'bitwidth': 8,
            'inputs': ['x'],
            'outputs': ['y'],
            'macros': {'m': {'params': ['p', 'q'], 'ops': [], 'results': {}}},
            'applications': [{'macro': 'm', 'bind': {'p': 'x'}}],
        }
        with pytest.raises(DLCTValidationError, match='缺少参数绑定'):
            normalize_structured_config({'structure': 'arx', 'arx': arx}, {})

    def test_applications_without_macros_raises(self):
        arx = {
            'bitwidth': 8,
            'inputs': ['x'],
            'outputs': ['y'],
            'applications': [{'macro': 'm', 'bind': {'p': 'x'}}],
        }
        with pytest.raises(DLCTValidationError, match='缺少 macros'):
            normalize_structured_config({'structure': 'arx', 'arx': arx}, {})

    def test_macros_without_applications_raises(self):
        arx = {
            'bitwidth': 8,
            'inputs': ['x'],
            'outputs': ['y'],
            'macros': {'m': {'params': ['p'], 'ops': [], 'results': {}}},
        }
        with pytest.raises(DLCTValidationError, match='缺少 applications'):
            normalize_structured_config({'structure': 'arx', 'arx': arx}, {})


class TestChaChaQRReference:
    """验证展开后的 ChaCha QR 计算与手算一致。"""

    def test_single_qr_matches_reference(self):
        from backend.app.services.dlct.utils.modadd_dlct import apply_arx_ops

        arx = {
            'bitwidth': 8,  # 8-bit 便于手算
            'inputs': ['a', 'b', 'c', 'd'],
            'outputs': ['a', 'b', 'c', 'd'],
            'macros': {
                'qr': {
                    'params': ['a', 'b', 'c', 'd'],
                    'ops': [
                        {'op': 'modadd', 'inputs': ['a', 'b'], 'output': '_a1'},
                        {'op': 'xor', 'inputs': ['d', '_a1'], 'output': '_d1'},
                        {'op': 'rotate', 'input': '_d1', 'output': '_d2', 'shift': 1, 'direction': 'left'},
                        {'op': 'modadd', 'inputs': ['c', '_d2'], 'output': '_c1'},
                        {'op': 'xor', 'inputs': ['b', '_c1'], 'output': '_b1'},
                        {'op': 'rotate', 'input': '_b1', 'output': '_b2', 'shift': 1, 'direction': 'left'},
                        {'op': 'modadd', 'inputs': ['_a1', '_b2'], 'output': '_a2'},
                        {'op': 'xor', 'inputs': ['_d2', '_a2'], 'output': '_d3'},
                        {'op': 'rotate', 'input': '_d3', 'output': '_d4', 'shift': 1, 'direction': 'left'},
                        {'op': 'modadd', 'inputs': ['_c1', '_d4'], 'output': '_c2'},
                        {'op': 'xor', 'inputs': ['_b2', '_c2'], 'output': '_b3'},
                        {'op': 'rotate', 'input': '_b3', 'output': '_b4', 'shift': 1, 'direction': 'left'},
                    ],
                    'results': {'a': '_a2', 'b': '_b4', 'c': '_c2', 'd': '_d4'},
                },
            },
            'applications': [
                {'macro': 'qr', 'bind': {'a': 'a', 'b': 'b', 'c': 'c', 'd': 'd'}},
            ],
        }
        result = normalize_structured_config(
            {'structure': 'arx', 'arx': arx}, {'blockSize': 32, 'branchNum': 4}
        )
        ops = result.arx['ops']

        state = {'a': 0x5A, 'b': 0x3C, 'c': 0x1F, 'd': 0xE4}
        out = apply_arx_ops(ops, state, 8)

        # 手算（移位量=1，模 2^8）
        a, b, c, d = 0x5A, 0x3C, 0x1F, 0xE4
        a1 = (a + b) & 0xFF
        d1 = d ^ a1
        d2 = ((d1 << 1) | (d1 >> 7)) & 0xFF
        c1 = (c + d2) & 0xFF
        b1 = b ^ c1
        b2 = ((b1 << 1) | (b1 >> 7)) & 0xFF
        a2 = (a1 + b2) & 0xFF
        d3 = d2 ^ a2
        d4 = ((d3 << 1) | (d3 >> 7)) & 0xFF
        c2 = (c1 + d4) & 0xFF
        b3 = b2 ^ c2
        b4 = ((b3 << 1) | (b3 >> 7)) & 0xFF

        assert out['a'] == a2
        assert out['b'] == b4
        assert out['c'] == c2
        assert out['d'] == d4

from backend.app.services.dlct.input_normalizer import graph_to_arx_ops


def ops_to_graph(inputs, ops, outputs):
    """从 inputs + ops + 输出名构建一个 ARX 图。"""
    nodes = []
    edges = []
    name_to_id = {}
    for name in inputs:
        nid = f"in_{name}"
        name_to_id[name] = nid
        nodes.append({"id": nid, "type": "plain-var",
                      "data": {"name": name, "mode": "input", "bitwidth": 32}})
    for i, op in enumerate(ops):
        nid = f"op_{i}"
        data = {"name": op["output"]}
        if op["op"] == "rotate":
            data["offset"] = op.get("shift", 0)
            data["direction"] = op.get("direction", "left")
        nodes.append({"id": nid, "type": op["op"], "data": data})
        name_to_id[op["output"]] = nid
        for src in (op.get("inputs") or [op.get("input")]):
            edges.append({"source": name_to_id[src], "target": nid})
    for name in outputs:
        nid = f"out_{name}"
        nodes.append({"id": nid, "type": "plain-var",
                      "data": {"name": f"{name}_out", "mode": "output"}})
        edges.append({"source": name_to_id[name], "target": nid})
    return {"nodes": nodes, "edges": edges}


class TestGraphToArx:
    """测试 ARX 图 → arx 配置解析。"""

    def test_simple_xor_graph(self):
        g = ops_to_graph(
            ['x', 'y'],
            [{'op': 'xor', 'inputs': ['x', 'y'], 'output': 'z'}],
            ['z'],
        )
        arx = graph_to_arx_ops(g, block_size=16)
        assert arx is not None
        assert arx['inputs'] == ['x', 'y']
        assert arx['outputs'] == ['z']
        assert arx['bitwidth'] == 32
        assert arx['ops'][0]['op'] == 'xor'
        assert set(arx['ops'][0]['inputs']) == {'x', 'y'}

    def test_rotate_offset_mapping(self):
        g = ops_to_graph(
            ['x'],
            [{'op': 'rotate', 'input': 'x', 'output': 'y', 'shift': 7, 'direction': 'right'}],
            ['y'],
        )
        arx = graph_to_arx_ops(g, block_size=32)
        assert arx is not None
        assert arx['ops'][0] == {
            'op': 'rotate', 'input': 'x', 'output': 'y',
            'shift': 7, 'direction': 'right',
        }

    def test_chacha_qr_graph_matches_reference(self):
        """图构造的 ChaCha QR 经解析 + apply 与手算一致。"""
        from backend.app.services.dlct.utils.modadd_dlct import apply_arx_ops

        qr_ops = [
            {'op': 'modadd', 'inputs': ['a', 'b'], 'output': '_a1'},
            {'op': 'xor', 'inputs': ['d', '_a1'], 'output': '_d1'},
            {'op': 'rotate', 'input': '_d1', 'output': '_d2', 'shift': 1, 'direction': 'left'},
            {'op': 'modadd', 'inputs': ['c', '_d2'], 'output': '_c1'},
            {'op': 'xor', 'inputs': ['b', '_c1'], 'output': '_b1'},
            {'op': 'rotate', 'input': '_b1', 'output': '_b2', 'shift': 1, 'direction': 'left'},
            {'op': 'modadd', 'inputs': ['_a1', '_b2'], 'output': '_a2'},
            {'op': 'xor', 'inputs': ['_d2', '_a2'], 'output': '_d3'},
            {'op': 'rotate', 'input': '_d3', 'output': '_d4', 'shift': 1, 'direction': 'left'},
            {'op': 'modadd', 'inputs': ['_c1', '_d4'], 'output': '_c2'},
            {'op': 'xor', 'inputs': ['_b2', '_c2'], 'output': '_b3'},
            {'op': 'rotate', 'input': '_b3', 'output': '_b4', 'shift': 1, 'direction': 'left'},
        ]
        g = ops_to_graph(['a', 'b', 'c', 'd'], qr_ops, ['_a2', '_b4', '_c2', '_d4'])
        arx = graph_to_arx_ops(g, block_size=128)
        assert arx is not None
        assert len(arx['ops']) == 12
        assert arx['outputs'] == ['_a2', '_b4', '_c2', '_d4']

        # 手算对照（与 TestChaChaQRReference 相同的已知输入）
        out = apply_arx_ops(arx['ops'], {'a': 0x5A, 'b': 0x3C, 'c': 0x1F, 'd': 0xE4}, 8)
        a, b, c, d = 0x5A, 0x3C, 0x1F, 0xE4
        a1 = (a + b) & 0xFF
        d1 = d ^ a1
        d2 = ((d1 << 1) | (d1 >> 7)) & 0xFF
        c1 = (c + d2) & 0xFF
        b1 = b ^ c1
        b2 = ((b1 << 1) | (b1 >> 7)) & 0xFF
        a2 = (a1 + b2) & 0xFF
        d3 = d2 ^ a2
        d4 = ((d3 << 1) | (d3 >> 7)) & 0xFF
        c2 = (c1 + d4) & 0xFF
        b3 = b2 ^ c2
        b4 = ((b3 << 1) | (b3 >> 7)) & 0xFF
        assert out['_a2'] == a2
        assert out['_b4'] == b4
        assert out['_c2'] == c2
        assert out['_d4'] == d4

    def test_graph_without_arx_returns_none(self):
        g = {'nodes': [{'id': 'n1', 'type': 'plain-var', 'data': {'mode': 'input'}}], 'edges': []}
        assert graph_to_arx_ops(g, block_size=32) is None
