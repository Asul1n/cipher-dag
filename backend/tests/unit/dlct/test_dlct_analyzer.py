"""Unit tests for DLCTAnalyzer input normalization and method selection."""

from backend.app.services.dlct.dlct_analyzer import DLCTAnalyzer
from backend.app.services.dlct.input_normalizer import NormalizedDLCTInput

PRESENT_SBOX = [0xC, 0x5, 0x6, 0xB, 0x9, 0x0, 0xA, 0xD,
                0x3, 0xE, 0xF, 0x8, 0x4, 0x7, 0x1, 0x2]


def _payload(structured_config=None):
    return {
        'basicParams': {
            'algorithmName': 'Test',
            'roundNum': 1,
            'blockSize': 4,
            'branchNum': 1,
        },
        'roundFunction': {'nodes': [], 'edges': []},
        'structuredConfig': structured_config,
    }


class TestAnalyzerStructuredInput:
    def test_select_method_sbox_structure(self):
        analyzer = DLCTAnalyzer()
        sc = {
            'structure': 'sbox',
            'sboxes': [{'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX}],
        }
        method = analyzer._select_method_from_structured(sc, {})
        assert method == 'walsh'

    def test_select_method_spn_structure(self):
        analyzer = DLCTAnalyzer()
        sc = {
            'structure': 'spn',
            'sboxes': [{'inputSize': 8, 'outputSize': 8, 'table': list(range(256))}],
            'linearLayer': {'type': 'xor_rotations', 'rotations': [0, 2, 10, 18, 24], 'bitwidth': 32},
        }
        method = analyzer._select_method_from_structured(sc, {})
        assert method == 'structural'

    def test_select_method_arx_structure(self):
        analyzer = DLCTAnalyzer()
        sc = {
            'structure': 'arx',
            'arx': {
                'bitwidth': 32,
                'inputs': ['x', 'y'],
                'outputs': ['x_p', 'y_p'],
                'ops': [{'op': 'modadd', 'inputs': ['x', 'y'], 'output': 'x_p'}],
            },
        }
        method = analyzer._select_method_from_structured(sc, {})
        assert method == 'arx'

    def test_analyze_sbox_structured_returns_success(self):
        analyzer = DLCTAnalyzer()
        result = analyzer.analyze(
            _payload({
                'structure': 'sbox',
                'sboxes': [{'inputSize': 4, 'outputSize': 4, 'table': PRESENT_SBOX}],
            }),
            method='walsh',
            threshold=0.3,
            max_pairs=10,
        )
        assert result.success is True
        assert result.metadata.get('structure') == 'sbox'
        assert result.metadata.get('recommended_method') == 'walsh'

    def test_analyze_arx_structured_returns_success(self):
        analyzer = DLCTAnalyzer()
        result = analyzer.analyze(
            _payload({
                'structure': 'arx',
                'arx': {
                    'bitwidth': 8,
                    'inputs': ['x', 'y'],
                    'outputs': ['x_p', 'y_p'],
                    'ops': [
                        {'op': 'modadd', 'inputs': ['x', 'y'], 'output': 'x_p'},
                        {'op': 'rotate', 'input': 'x_p', 'output': 'y_p', 'shift': 1, 'direction': 'left'},
                    ],
                },
            }),
            method='auto',
            num_candidates=20,
            num_samples=300,
        )
        assert result.success is True
        assert result.metadata.get('recommended_method') == 'arx'


class TestAnalyzerGraphArx:
    """图输入下的 ARX 结构识别与分发。"""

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

    def test_select_method_arx_graph(self):
        analyzer = DLCTAnalyzer()
        g = self._chacha_qr_graph()
        method = analyzer._select_method(g, {'blockSize': 128, 'branchNum': 4})
        assert method == 'arx'

    def test_analyze_arx_graph_returns_success(self):
        analyzer = DLCTAnalyzer()
        payload = {
            'basicParams': {'algorithmName': 'ChaCha QR', 'roundNum': 1,
                            'blockSize': 128, 'branchNum': 4},
            'roundFunction': self._chacha_qr_graph(),
        }
        result = analyzer.analyze(
            payload, method='auto',
            num_candidates=10, num_samples=300,
        )
        assert result.success is True
        assert result.metadata.get('recommended_method') == 'arx'
        assert len(result.trail) > 0
