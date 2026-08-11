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
