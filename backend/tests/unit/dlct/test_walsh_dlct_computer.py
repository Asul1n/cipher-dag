"""Unit tests for WalshDLCTComputer implementation."""

import numpy as np
import pytest

from backend.app.services.dlct.walsh_dlct_computer import WalshDLCTComputer
from backend.app.services.dlct.exceptions import DLCTValidationError


class TestWalshDLCTComputer:
    """Test suite for WalshDLCTComputer."""

    def test_compute_sbox_dlct(self):
        """Test computing DLCT table for an S-box.

        Tests the complete computation pipeline for a 4x4 S-box.
        """
        # Example 4x4 S-box (AES-like)
        sbox_4x4 = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                    0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        # Create minimal payload
        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            }
        }

        computer = WalshDLCTComputer(payload)

        # Compute DLCT
        result = computer.compute(
            sbox_table=sbox_4x4,
            input_size=4,
            output_size=4
        )

        # Verify result structure
        assert result.success is True
        assert result.error_message is None
        assert 'dlct_table_shape' in result.metadata
        assert result.metadata['dlct_table_shape'] == (16, 16)

    def test_dlct_mathematical_properties_zero_delta(self):
        """Test that DLCT(0, λ) = 0 for all λ.

        This is a fundamental property: zero input difference means
        identical outputs, but we define DLCT(0, λ) = 0.
        """
        sbox = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            }
        }

        computer = WalshDLCTComputer(payload)
        result = computer.compute(sbox_table=sbox, input_size=4, output_size=4)

        assert result.success is True

        dlct_table = computer.get_dlct_table()
        assert dlct_table is not None

        # All values in first row (delta=0) should be 0
        for lambda_mask in range(16):
            assert dlct_table[0, lambda_mask] == 0.0, (
                f"DLCT(0, {lambda_mask}) should be 0, got {dlct_table[0, lambda_mask]}"
            )

    def test_dlct_mathematical_properties_zero_lambda(self):
        """Test that DLCT(Δ, 0) = 0 for all Δ.

        This is a fundamental property: zero output mask has no
        discriminating power, so we define DLCT(Δ, 0) = 0.
        """
        sbox = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            }
        }

        computer = WalshDLCTComputer(payload)
        result = computer.compute(sbox_table=sbox, input_size=4, output_size=4)

        assert result.success is True

        dlct_table = computer.get_dlct_table()
        assert dlct_table is not None

        # All values in first column (lambda=0) should be 0
        for delta in range(16):
            assert dlct_table[delta, 0] == 0.0, (
                f"DLCT({delta}, 0) should be 0, got {dlct_table[delta, 0]}"
            )

    def test_supported_scope(self):
        """Test that get_supported_scope returns correct values."""
        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            }
        }

        computer = WalshDLCTComputer(payload)
        scope = computer.get_supported_scope()

        assert isinstance(scope, list)
        assert 'sbox' in scope
        assert 'round' in scope
        assert len(scope) == 2

    def test_input_size_limit_exceeded(self):
        """Test that input size > 20 raises validation error.

        WalshDLCTComputer only supports n ≤ 20 due to exponential memory requirements.
        """
        sbox = [0] * (1 << 21)  # 2^21 entries (exceeds limit)

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 32,
                'branchNum': 1
            }
        }

        computer = WalshDLCTComputer(payload)

        # Should raise DLCTValidationError for input_size > 20
        result = computer.compute(sbox_table=sbox, input_size=21, output_size=4)

        assert result.success is False
        assert 'exceeds maximum' in result.error_message.lower()

    def test_input_size_at_limit(self):
        """Test that input size = 20 works (at the boundary).

        Note: This test uses a smaller size to avoid memory issues.
        The actual boundary test would require too much memory.
        """
        # Use smaller size for practical testing
        # The MAX_INPUT_SIZE limit is enforced but we test with manageable size
        input_size = 10  # Reduced from 20 to avoid memory issues
        sbox = list(range(1 << input_size))  # Identity permutation

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 32,
                'branchNum': 1
            }
        }

        computer = WalshDLCTComputer(payload)

        # Should work without error
        result = computer.compute(sbox_table=sbox, input_size=input_size, output_size=4)

        assert result.success is True
        assert result.metadata['input_size'] == input_size

    def test_high_bias_pairs_extraction(self):
        """Test extraction of high bias pairs.

        Tests that the algorithm correctly identifies pairs where
        |DLCT(Δ, λ)| > threshold.
        """
        # Use identity S-box where some pairs should have high bias
        identity_sbox = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            }
        }

        computer = WalshDLCTComputer(payload)

        # Use low threshold to capture more pairs
        result = computer.compute(
            sbox_table=identity_sbox,
            input_size=4,
            output_size=4,
            threshold=0.25
        )

        assert result.success is True

        # For identity S-box, there should be high bias pairs
        high_bias_pairs = result.trail
        assert isinstance(high_bias_pairs, list)

        # Check structure of each pair
        if len(high_bias_pairs) > 0:
            pair = high_bias_pairs[0]
            assert 'delta' in pair
            assert 'lambda' in pair
            assert 'dlct_value' in pair
            assert 'abs_dlct' in pair
            assert abs(pair['dlct_value']) > 0.25

    def test_high_bias_pairs_sorted(self):
        """Test that high bias pairs are sorted by absolute DLCT value.

        The highest bias pairs should appear first.
        """
        sbox = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            }
        }

        computer = WalshDLCTComputer(payload)

        # Use very low threshold to get many pairs
        result = computer.compute(
            sbox_table=sbox,
            input_size=4,
            output_size=4,
            threshold=0.0
        )

        assert result.success is True

        high_bias_pairs = result.trail

        # Check sorting (descending by abs_dlct)
        if len(high_bias_pairs) > 1:
            for i in range(len(high_bias_pairs) - 1):
                assert high_bias_pairs[i]['abs_dlct'] >= high_bias_pairs[i + 1]['abs_dlct'], (
                    "High bias pairs should be sorted by absolute DLCT value (descending)"
                )

    def test_threshold_parameter(self):
        """Test that threshold parameter affects high bias extraction.

        Higher threshold should result in fewer pairs.
        """
        sbox = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            }
        }

        computer1 = WalshDLCTComputer(payload)
        computer2 = WalshDLCTComputer(payload)

        # Low threshold
        result_low = computer1.compute(
            sbox_table=sbox,
            input_size=4,
            output_size=4,
            threshold=0.1
        )

        # High threshold
        result_high = computer2.compute(
            sbox_table=sbox,
            input_size=4,
            output_size=4,
            threshold=0.4
        )

        assert result_low.success is True
        assert result_high.success is True

        # Low threshold should give more pairs (or equal)
        assert result_low.metadata['high_bias_count'] >= result_high.metadata['high_bias_count']

    def test_dlct_table_computation(self):
        """Test that DLCT table is computed consistently.

        Note: The Walsh transform approach computes a transformed version
        of the DLCT values. The exact range depends on the normalization
        method used in the algorithm.
        """
        sbox = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            }
        }

        computer = WalshDLCTComputer(payload)
        result = computer.compute(sbox_table=sbox, input_size=4, output_size=4)

        assert result.success is True

        dlct_table = computer.get_dlct_table()
        assert dlct_table is not None

        # Check that the table is finite (no NaN or inf values)
        assert np.all(np.isfinite(dlct_table)), "DLCT values should be finite"

        # Check that zero row and column are properly set
        for lambda_mask in range(16):
            assert dlct_table[0, lambda_mask] == 0.0
        for delta in range(16):
            assert dlct_table[delta, 0] == 0.0

    def test_different_input_output_sizes(self):
        """Test DLCT computation for different input/output sizes.

        Tests S-boxes with non-square dimensions.
        """
        # 4-bit input, 2-bit output S-box
        sbox_4x2 = [0, 1, 2, 3, 0, 1, 2, 3, 2, 3, 0, 1, 0, 2, 1, 3]

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            }
        }

        computer = WalshDLCTComputer(payload)
        result = computer.compute(sbox_table=sbox_4x2, input_size=4, output_size=2)

        assert result.success is True
        assert result.metadata['dlct_table_shape'] == (16, 4)

        dlct_table = computer.get_dlct_table()
        assert dlct_table is not None

        # Check zero properties
        for lambda_mask in range(4):
            assert dlct_table[0, lambda_mask] == 0.0
        for delta in range(16):
            assert dlct_table[delta, 0] == 0.0

    def test_identity_sbox_special_case(self):
        """Test DLCT computation for identity S-box S(x) = x.

        For identity S-box:
        - S(x) ⊕ S(x⊕Δ) = x ⊕ (x⊕Δ) = Δ
        - Therefore, λ·(S(x) ⊕ S(x⊕Δ)) = λ·Δ (constant for all x)
        - This should produce strong correlation values
        """
        identity_sbox = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            }
        }

        computer = WalshDLCTComputer(payload)
        result = computer.compute(
            sbox_table=identity_sbox,
            input_size=4,
            output_size=4,
            threshold=0.0
        )

        assert result.success is True

        dlct_table = computer.get_dlct_table()
        assert dlct_table is not None

        # For identity S-box, we should have strong correlation for non-zero entries
        # Zero row and column should be 0
        for lambda_mask in range(16):
            assert dlct_table[0, lambda_mask] == 0.0
        for delta in range(16):
            assert dlct_table[delta, 0] == 0.0

        # The identity S-box should have many non-zero correlation values
        # (due to the special structure)
        non_zero_count = np.count_nonzero(dlct_table[1:, 1:])
        assert non_zero_count > 0, "Identity S-box should have non-zero correlations"

    def test_statistics_method(self):
        """Test the get_statistics method returns valid data."""
        sbox = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            }
        }

        computer = WalshDLCTComputer(payload)
        result = computer.compute(sbox_table=sbox, input_size=4, output_size=4)

        assert result.success is True

        stats = computer.get_statistics()

        assert isinstance(stats, dict)
        assert 'shape' in stats
        assert 'max_value' in stats
        assert 'min_value' in stats
        assert 'max_abs_value' in stats
        assert stats['shape'] == (16, 16)

    def test_no_sbox_table_error(self):
        """Test that missing S-box table returns error result."""
        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            }
        }

        computer = WalshDLCTComputer(payload)
        result = computer.compute(input_size=4, output_size=4)

        assert result.success is False
        assert 'No S-box table' in result.error_message

    def test_helper_methods(self):
        """Test helper methods for bit manipulation."""
        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            }
        }

        computer = WalshDLCTComputer(payload)

        # Test _int_to_bits
        assert computer._int_to_bits(5, 4) == '0101'
        assert computer._int_to_bits(15, 4) == '1111'
        assert computer._int_to_bits(0, 4) == '0000'

        # Test _bits_to_int
        assert computer._bits_to_int('0101') == 5
        assert computer._bits_to_int('1111') == 15
        assert computer._bits_to_int('0000') == 0

        # Test _dot_product
        assert computer._dot_product(0b1010, 0b1010, 4) == 0  # Even parity
        assert computer._dot_product(0b1000, 0b1000, 4) == 1  # Odd parity
        assert computer._dot_product(0b1111, 0b1111, 4) == 0  # Even parity (4 bits)

    def test_3x3_sbox(self):
        """Test DLCT computation for a 3x3 S-box."""
        sbox_3x3 = [0, 5, 3, 2, 6, 1, 4, 7]

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            }
        }

        computer = WalshDLCTComputer(payload)
        result = computer.compute(sbox_table=sbox_3x3, input_size=3, output_size=3)

        assert result.success is True
        assert result.metadata['dlct_table_shape'] == (8, 8)

        dlct_table = computer.get_dlct_table()
        assert dlct_table is not None

        # Check zero properties
        for i in range(8):
            assert dlct_table[0, i] == 0.0
            assert dlct_table[i, 0] == 0.0

    def test_invalid_sbox_length(self):
        """Test that mismatched S-box length raises error."""
        # S-box with wrong length for input_size=4 (should be 16)
        invalid_sbox = [0, 1, 2, 3, 4, 5, 6, 7]  # Only 8 entries

        payload = {
            'basicParams': {
                'algorithmName': 'TestCipher',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1
            }
        }

        computer = WalshDLCTComputer(payload)
        result = computer.compute(sbox_table=invalid_sbox, input_size=4, output_size=4)

        assert result.success is False
        assert "doesn't match" in result.error_message.lower()

class TestWalshNormalization:
    """测试 Walsh DLCT 的归一化（值域 [-0.5, 0.5]）。"""

    def test_dlct_values_normalized_range(self):
        """PRESENT S盒的 DLCT 值应在 [-0.5, 0.5]。"""
        present_sbox = [0xC, 0x5, 0x6, 0xB, 0x9, 0x0, 0xA, 0xD,
                        0x3, 0xE, 0xF, 0x8, 0x4, 0x7, 0x1, 0x2]
        payload = {
            'basicParams': {
                'algorithmName': 'PRESENT',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1,
            }
        }
        computer = WalshDLCTComputer(payload)
        result = computer.compute(sbox_table=present_sbox, input_size=4, output_size=4, threshold=0.0)
        assert result.success is True
        table = computer.get_dlct_table()
        assert table is not None
        assert np.min(table) >= -0.5 - 1e-9
        assert np.max(table) <= 0.5 + 1e-9

    def test_dlct_matches_brute_force_cache(self):
        """Walsh 结果应与暴力枚举（sbox_dlct_table）一致。"""
        from backend.app.services.dlct.utils.sbox_dlct_table import SBoxDLCTTableCache
        present_sbox = [0xC, 0x5, 0x6, 0xB, 0x9, 0x0, 0xA, 0xD,
                        0x3, 0xE, 0xF, 0x8, 0x4, 0x7, 0x1, 0x2]
        payload = {
            'basicParams': {
                'algorithmName': 'PRESENT',
                'roundNum': 1,
                'blockSize': 16,
                'branchNum': 1,
            }
        }
        computer = WalshDLCTComputer(payload)
        computer.compute(sbox_table=present_sbox, input_size=4, output_size=4)
        walsh_table = computer.get_dlct_table()

        cache = SBoxDLCTTableCache()
        brute_table = cache.compute_dlct_table(present_sbox, 4, 4)

        np.testing.assert_allclose(walsh_table, brute_table, atol=1e-9)
