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
