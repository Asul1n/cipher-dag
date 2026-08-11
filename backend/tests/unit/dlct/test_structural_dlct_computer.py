"""Unit tests for StructuralDLCTComputer implementation."""

import numpy as np
import pytest

from backend.app.services.dlct.structural_dlct_computer import StructuralDLCTComputer
from backend.app.services.dlct.exceptions import DLCTUnsupportedStructureError


class TestStructuralDLCTComputer:
    """Test suite for StructuralDLCTComputer."""

    def test_parse_structure_with_sbox(self):
        """Test parsing structure with S-box nodes.

        Verifies that the parser correctly identifies S-box nodes
        and extracts their properties.
        """
        # Create a round function with a single S-box
        round_function = {
            'nodes': [
                {
                    'id': 'sbox_0',
                    'type': 'SBOX',
                    'properties': {
                        'inputSize': 4,
                        'outputSize': 4,
                        'table': [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                                  0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]
                    }
                }
            ],
            'edges': []
        }

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            },
            'roundFunction': round_function
        }

        computer = StructuralDLCTComputer(payload)
        sbox_layer, linear_layer = computer._parse_structure(round_function)

        # Verify S-box layer
        assert len(sbox_layer) == 1
        assert 'sbox_0' in sbox_layer
        assert sbox_layer['sbox_0']['input_size'] == 4
        assert sbox_layer['sbox_0']['output_size'] == 4
        assert len(sbox_layer['sbox_0']['table']) == 16

        # Verify linear layer (should be 'none' type)
        assert linear_layer['type'] == 'none'

    def test_parse_structure_with_multiple_sboxes(self):
        """Test parsing structure with multiple parallel S-boxes.

        Verifies that the parser correctly identifies multiple S-box nodes.
        """
        sbox_table = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                      0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        round_function = {
            'nodes': [
                {
                    'id': 'sbox_0',
                    'type': 'SBOX',
                    'properties': {
                        'inputSize': 4,
                        'outputSize': 4,
                        'table': sbox_table
                    }
                },
                {
                    'id': 'sbox_1',
                    'type': 'SBOX',
                    'properties': {
                        'inputSize': 4,
                        'outputSize': 4,
                        'table': sbox_table
                    }
                }
            ],
            'edges': []
        }

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 32,
                'branchNum': 2
            },
            'roundFunction': round_function
        }

        computer = StructuralDLCTComputer(payload)
        sbox_layer, linear_layer = computer._parse_structure(round_function)

        # Verify both S-boxes are found
        assert len(sbox_layer) == 2
        assert 'sbox_0' in sbox_layer
        assert 'sbox_1' in sbox_layer

    def test_parse_structure_with_permutation_layer(self):
        """Test parsing structure with permutation linear layer.

        Verifies that the parser correctly identifies permutation layers.
        """
        sbox_table = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                      0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        round_function = {
            'nodes': [
                {
                    'id': 'sbox_0',
                    'type': 'SBOX',
                    'properties': {
                        'inputSize': 4,
                        'outputSize': 4,
                        'table': sbox_table
                    }
                },
                {
                    'id': 'perm_0',
                    'type': 'PERMUTATION',
                    'properties': {
                        'permTable': [3, 2, 1, 0]
                    }
                }
            ],
            'edges': []
        }

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            },
            'roundFunction': round_function
        }

        computer = StructuralDLCTComputer(payload)
        sbox_layer, linear_layer = computer._parse_structure(round_function)

        # Verify linear layer type
        assert linear_layer['type'] == 'PERMUTATION'
        assert 'perm_table' in linear_layer
        assert linear_layer['perm_table'] == [3, 2, 1, 0]

    def test_get_supported_scope(self):
        """Test the supported scope method.

        Verifies that the computer returns correct supported scope.
        """
        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            }
        }

        computer = StructuralDLCTComputer(payload)
        scope = computer.get_supported_scope()

        assert isinstance(scope, list)
        assert 'round' in scope
        assert 'multi_round' in scope

    def test_compute_without_sbox_raises_error(self):
        """Test that computation without S-box raises error.

        Verifies that DLCTUnsupportedStructureError is raised when
        no S-box is present in the structure.
        """
        round_function = {
            'nodes': [
                {
                    'id': 'xor_0',
                    'type': 'XOR',
                    'properties': {}
                }
            ],
            'edges': []
        }

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            },
            'roundFunction': round_function
        }

        computer = StructuralDLCTComputer(payload)
        result = computer.compute()

        # Should return unsuccessful result
        assert result.success is False
        assert 'No S-box layer found' in result.error_message

    def test_compute_sbox_dlct_table(self):
        """Test computing DLCT table for an S-box.

        Verifies that the S-box DLCT table is correctly computed
        and has expected properties.
        """
        sbox_table = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                      0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        sbox_props = {
            'input_size': 4,
            'output_size': 4,
            'table': sbox_table
        }

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            }
        }

        computer = StructuralDLCTComputer(payload)
        dlct_table = computer._compute_sbox_dlct(sbox_props)

        # Verify table shape
        assert dlct_table.shape == (16, 16)

        # Verify mathematical properties
        # DLCT(0, λ) should be 0 for all λ
        for lambda_mask in range(16):
            assert dlct_table[0, lambda_mask] == 0.0, \
                f"DLCT(0, {lambda_mask}) should be 0"

        # DLCT(Δ, 0) should be 0 for all Δ
        for delta in range(16):
            assert dlct_table[delta, 0] == 0.0, \
                f"DLCT({delta}, 0) should be 0"

        # DLCT values should be in [-0.5, 0.5]
        assert np.all(dlct_table >= -0.5)
        assert np.all(dlct_table <= 0.5)

    def test_compute_single_sbox_dlct(self):
        """Test computing DLCT for a single S-box structure.

        This tests the complete computation pipeline for a simple
        round function with one S-box.
        """
        sbox_table = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                      0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        round_function = {
            'nodes': [
                {
                    'id': 'sbox_0',
                    'type': 'SBOX',
                    'properties': {
                        'inputSize': 4,
                        'outputSize': 4,
                        'table': sbox_table
                    }
                }
            ],
            'edges': []
        }

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            },
            'roundFunction': round_function
        }

        computer = StructuralDLCTComputer(payload)
        result = computer.compute()

        # Verify result structure
        assert result.success is True
        assert result.error_message is None
        assert 'num_sboxes' in result.metadata
        assert result.metadata['num_sboxes'] == 1

    def test_compute_with_specific_pair(self):
        """Test computing DLCT for a specific (Δ, λ) pair.

        Verifies that the computer can compute DLCT for specific
        input difference and output mask.
        """
        sbox_table = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                      0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        round_function = {
            'nodes': [
                {
                    'id': 'sbox_0',
                    'type': 'SBOX',
                    'properties': {
                        'inputSize': 4,
                        'outputSize': 4,
                        'table': sbox_table
                    }
                }
            ],
            'edges': []
        }

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            },
            'roundFunction': round_function
        }

        computer = StructuralDLCTComputer(payload)

        # Compute for specific pair
        result = computer.compute(delta=0x5, lambda_mask=0x3)

        assert result.success is True
        assert 'dlct_value' in result.metadata
        assert isinstance(result.metadata['dlct_value'], float)

    def test_compute_high_bias_pairs(self):
        """Test enumerating high bias pairs.

        Verifies that the computer can enumerate high bias (Δ, λ) pairs.
        """
        sbox_table = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                      0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        round_function = {
            'nodes': [
                {
                    'id': 'sbox_0',
                    'type': 'SBOX',
                    'properties': {
                        'inputSize': 4,
                        'outputSize': 4,
                        'table': sbox_table
                    }
                }
            ],
            'edges': []
        }

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            },
            'roundFunction': round_function
        }

        computer = StructuralDLCTComputer(payload)
        result = computer.compute(threshold=0.1, max_pairs=20)

        assert result.success is True
        assert 'high_bias_count' in result.metadata
        assert result.metadata['high_bias_count'] > 0
        assert len(result.trail) > 0

        # Verify each pair has expected fields
        for pair in result.trail:
            assert 'delta' in pair
            assert 'lambda' in pair
            assert 'dlct_value' in pair or 'abs_dlct' in pair

    def test_dlct_to_weight_conversion(self):
        """Test DLCT to weight conversion.

        Verifies that weight is correctly computed from DLCT value.
        """
        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            }
        }

        computer = StructuralDLCTComputer(payload)

        # Test known values
        weight = computer._dlct_to_weight(0.25)  # 2^(-2) = 0.25
        assert weight == 2

        weight = computer._dlct_to_weight(0.125)  # 2^(-3) = 0.125
        assert weight == 3

        weight = computer._dlct_to_weight(0.0)
        assert weight == 999  # Large weight for zero

    def test_parse_structure_with_matrix_layer(self):
        """Test parsing structure with matrix linear layer.

        Verifies that the parser correctly identifies matrix layers.
        """
        sbox_table = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                      0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        # Example 4x4 matrix
        matrix = [
            [1, 0, 0, 0],
            [0, 1, 0, 0],
            [0, 0, 1, 0],
            [0, 0, 0, 1]
        ]

        round_function = {
            'nodes': [
                {
                    'id': 'sbox_0',
                    'type': 'SBOX',
                    'properties': {
                        'inputSize': 4,
                        'outputSize': 4,
                        'table': sbox_table
                    }
                },
                {
                    'id': 'matrix_0',
                    'type': 'MATRIX',
                    'properties': {
                        'matrix': matrix
                    }
                }
            ],
            'edges': []
        }

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            },
            'roundFunction': round_function
        }

        computer = StructuralDLCTComputer(payload)
        sbox_layer, linear_layer = computer._parse_structure(round_function)

        # Verify linear layer type
        assert linear_layer['type'] == 'MATRIX'
        assert 'matrix' in linear_layer

    def test_sbox_dlct_caching(self):
        """Test that S-box DLCT tables are cached properly.

        Verifies that the cache is used and avoids redundant computations.
        """
        sbox_table = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                      0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            }
        }

        computer = StructuralDLCTComputer(payload)

        # First computation
        sbox_props = {
            'input_size': 4,
            'output_size': 4,
            'table': sbox_table
        }

        dlct_table1 = computer._compute_sbox_dlct(sbox_props)
        cache_size1 = computer.sbox_cache.get_cache_size()

        # Second computation (should use cache)
        dlct_table2 = computer._compute_sbox_dlct(sbox_props)
        cache_size2 = computer.sbox_cache.get_cache_size()

        # Cache size should not increase
        assert cache_size2 == cache_size1

        # Results should be identical
        assert np.array_equal(dlct_table1, dlct_table2)

class TestStructuralStructuredInput:
    """测试结构计算机接受归一化输入（sbox_layer / linear_layer kwargs）。"""

    def _sbox_layer(self, n=1):
        sbox = [0xC, 0x5, 0x6, 0xB, 0x9, 0x0, 0xA, 0xD,
                0x3, 0xE, 0xF, 0x8, 0x4, 0x7, 0x1, 0x2]
        layer = {}
        for i in range(n):
            layer[f"sbox_{i}"] = {
                'node_id': f"sbox_{i}",
                'input_size': 4,
                'output_size': 4,
                'table': sbox,
                'position': i,
            }
        return layer

    def test_compute_with_normalized_input(self):
        payload = {
            'basicParams': {
                'algorithmName': 'MiniSPN',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 4,
            },
            'roundFunction': {'nodes': [], 'edges': []},
        }
        computer = StructuralDLCTComputer(payload)
        result = computer.compute(
            sbox_layer=self._sbox_layer(n=4),
            linear_layer={'type': 'XOR_ROTATIONS', 'rotations': [0, 2, 10, 18, 24], 'bitwidth': 16},
            threshold=0.25,
            max_pairs=20,
        )
        assert result.success is True
        assert 'num_sboxes' in result.metadata
        assert result.metadata['num_sboxes'] == 4

    def test_compute_specific_pair_with_rotations_linear(self):
        """用 4-bit 状态 + 4-bit rotate-xor 线性层验证特定对计算。
        L(B) = B ^ B<<<2（4-bit），λ=0b0001 经转置传播得 0b0101。
        """
        payload = {
            'basicParams': {
                'algorithmName': 'MiniSPN',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 4,
            },
            'roundFunction': {'nodes': [], 'edges': []},
        }
        computer = StructuralDLCTComputer(payload)
        result = computer.compute(
            sbox_layer=self._sbox_layer(n=1),
            linear_layer={'type': 'XOR_ROTATIONS', 'rotations': [0, 2], 'bitwidth': 4},
            delta=0x5,
            lambda_mask=0x1,
        )
        assert result.success is True
        assert 'dlct_value' in result.metadata
        assert isinstance(result.metadata['dlct_value'], float)


class TestStructuralFallback:
    """测试无超阈值对时回退到最强局部对。"""

    def test_fallback_when_high_threshold(self):
        """阈值设得极高时，应回退返回各 S盒 的最强局部对。"""
        sbox = [0xC, 0x5, 0x6, 0xB, 0x9, 0x0, 0xA, 0xD,
                0x3, 0xE, 0xF, 0x8, 0x4, 0x7, 0x1, 0x2]
        sbox_layer = {
            'sbox_0': {'node_id': 'sbox_0', 'input_size': 4, 'output_size': 4, 'table': sbox, 'position': 0},
        }
        payload = {
            'basicParams': {
                'algorithmName': 'Test',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 4,
            },
            'roundFunction': {'nodes': [], 'edges': []},
        }
        computer = StructuralDLCTComputer(payload)
        result = computer.compute(
            sbox_layer=sbox_layer,
            linear_layer={'type': 'none'},
            threshold=1.0,  # 极高阈值，无任何对超过
            max_pairs=10,
        )
        assert result.success is True
        assert len(result.trail) > 0
        # 回退对应带 decomposition 标记
        assert result.trail[0].get('decomposition') is not None
