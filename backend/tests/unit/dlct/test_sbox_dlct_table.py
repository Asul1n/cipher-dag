"""Unit tests for S-box DLCT table computation."""

import numpy as np
import pytest

from backend.app.services.dlct.utils.sbox_dlct_table import SBoxDLCTTableCache


class TestSBoxDLCTTableCache:
    """Test suite for SBoxDLCTTableCache."""

    def test_small_4x4_sbox(self):
        """Test DLCT computation for a 4x4 S-box.

        A 4x4 S-box has 4 input bits and 4 output bits.
        The DLCT table should have shape (16, 16).
        """
        # Example 4x4 S-box (random permutation)
        sbox_4x4 = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                    0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        cache = SBoxDLCTTableCache()
        dlct_table = cache.compute_dlct_table(sbox_4x4, input_size=4, output_size=4)

        # Check shape
        assert dlct_table.shape == (16, 16), (
            f"Expected shape (16, 16), got {dlct_table.shape}"
        )

        # Check dtype
        assert dlct_table.dtype == np.float64, (
            f"Expected dtype float64, got {dlct_table.dtype}"
        )

    def test_dlct_value_range(self):
        """Test that DLCT values are in valid range [-0.5, 0.5]."""
        # Create a 4x4 S-box
        sbox = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        cache = SBoxDLCTTableCache()
        dlct_table = cache.compute_dlct_table(sbox, input_size=4, output_size=4)

        # Check all values are in valid range
        assert np.all(dlct_table >= -0.5), "DLCT values should be >= -0.5"
        assert np.all(dlct_table <= 0.5), "DLCT values should be <= 0.5"

    def test_zero_delta_property(self):
        """Test that DLCT(0, λ) = 0 for all λ.

        When the input difference is zero, the outputs are identical,
        so their XOR is zero, and the parity is zero for all masks.
        Therefore: count = 2^n, and DLCT = 1 - 0.5 = 0.5

        However, this is a special case: we define DLCT(0, λ) = 0
        to match the standard convention.
        """
        sbox = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        cache = SBoxDLCTTableCache()
        dlct_table = cache.compute_dlct_table(sbox, input_size=4, output_size=4)

        # All values in first row (delta=0) should be 0
        for lambda_mask in range(16):
            assert dlct_table[0, lambda_mask] == 0.0, (
                f"DLCT(0, {lambda_mask}) should be 0, got {dlct_table[0, lambda_mask]}"
            )

    def test_zero_lambda_property(self):
        """Test that DLCT(Δ, 0) = 0 for all Δ.

        When the output mask is zero, the dot product is always zero
        (since 0 XOR anything = 0), so all inputs would be counted.
        However, this is a special case: we define DLCT(Δ, 0) = 0
        to match the standard convention.
        """
        sbox = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        cache = SBoxDLCTTableCache()
        dlct_table = cache.compute_dlct_table(sbox, input_size=4, output_size=4)

        # All values in first column (lambda=0) should be 0
        for delta in range(16):
            assert dlct_table[delta, 0] == 0.0, (
                f"DLCT({delta}, 0) should be 0, got {dlct_table[delta, 0]}"
            )

    def test_caching_returns_same_object(self):
        """Test that computing the same S-box twice returns the same object."""
        sbox = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        cache = SBoxDLCTTableCache()

        # First computation
        dlct_table1 = cache.compute_dlct_table(sbox, input_size=4, output_size=4)

        # Second computation (should be cached)
        dlct_table2 = cache.compute_dlct_table(sbox, input_size=4, output_size=4)

        # Should be the exact same object (not just equal values)
        assert dlct_table1 is dlct_table2, (
            "Cached result should return the same object"
        )

    def test_cache_size_tracking(self):
        """Test that cache size is tracked correctly."""
        sbox1 = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                 0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]
        sbox2 = [0x0, 0x1, 0x2, 0x3, 0x4, 0x5, 0x6, 0x7,
                 0x8, 0x9, 0xa, 0xb, 0xc, 0xd, 0xe, 0xf]

        cache = SBoxDLCTTableCache()

        # Initial cache size should be 0
        assert cache.get_cache_size() == 0

        # After first computation
        cache.compute_dlct_table(sbox1, input_size=4, output_size=4)
        assert cache.get_cache_size() == 1

        # After computing same S-box again
        cache.compute_dlct_table(sbox1, input_size=4, output_size=4)
        assert cache.get_cache_size() == 1

        # After computing different S-box
        cache.compute_dlct_table(sbox2, input_size=4, output_size=4)
        assert cache.get_cache_size() == 2

    def test_clear_cache(self):
        """Test that cache can be cleared."""
        sbox = [0x6, 0x4, 0xc, 0x5, 0x0, 0x7, 0x2, 0xe,
                0x1, 0xf, 0x3, 0xd, 0x8, 0xa, 0x9, 0xb]

        cache = SBoxDLCTTableCache()

        # Compute and cache
        dlct_table1 = cache.compute_dlct_table(sbox, input_size=4, output_size=4)
        assert cache.get_cache_size() == 1

        # Clear cache
        cache.clear_cache()
        assert cache.get_cache_size() == 0

        # Compute again (should be a new object)
        dlct_table2 = cache.compute_dlct_table(sbox, input_size=4, output_size=4)
        assert cache.get_cache_size() == 1

        # Should be equal but not the same object
        np.testing.assert_array_equal(dlct_table1, dlct_table2)
        assert dlct_table1 is not dlct_table2

    def test_identity_sbox(self):
        """Test DLCT computation for identity S-box S(x) = x.

        For the identity S-box:
        - S(x) ⊕ S(x ⊕ Δ) = x ⊕ (x ⊕ Δ) = Δ
        - Therefore, λ·(S(x) ⊕ S(x⊕Δ)) = λ·Δ (constant for all x)
        - If λ·Δ = 0: count = 2^n, DLCT = 0.5
        - If λ·Δ = 1: count = 0, DLCT = -0.5

        However, DLCT(0, λ) and DLCT(Δ, 0) are defined as 0.
        """
        # Identity S-box: S(x) = x
        identity_sbox = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]

        cache = SBoxDLCTTableCache()
        dlct_table = cache.compute_dlct_table(identity_sbox, input_size=4, output_size=4)

        # Check zero row and column
        for lambda_mask in range(16):
            assert dlct_table[0, lambda_mask] == 0.0
        for delta in range(16):
            assert dlct_table[delta, 0] == 0.0

        # For non-zero delta and lambda, check the identity property
        for delta in range(1, 16):
            for lambda_mask in range(1, 16):
                # Compute parity of (lambda_mask AND delta)
                parity = bin(lambda_mask & delta).count('1') % 2

                if parity == 0:
                    # λ·Δ = 0, so λ·(S(x) ⊕ S(x⊕Δ)) = 0 for all x
                    expected_value = 0.5
                else:
                    # λ·Δ = 1, so λ·(S(x) ⊕ S(x⊕Δ)) = 1 for all x
                    expected_value = -0.5

                assert dlct_table[delta, lambda_mask] == expected_value, (
                    f"DLCT({delta}, {lambda_mask}) = {dlct_table[delta, lambda_mask]}, "
                    f"expected {expected_value} for identity S-box"
                )

    def test_invalid_sbox_length(self):
        """Test that invalid S-box length raises ValueError."""
        # S-box with wrong length (not a power of 2)
        invalid_sbox = [0, 1, 2, 3, 4]  # Length 5

        cache = SBoxDLCTTableCache()

        with pytest.raises(ValueError, match="S-box table length"):
            cache.compute_dlct_table(invalid_sbox, input_size=4, output_size=4)

    def test_invalid_sbox_values(self):
        """Test that S-box values exceeding output range raise ValueError."""
        # S-box with value exceeding output_size=3 (max should be 7)
        invalid_sbox = [0, 1, 2, 3, 4, 5, 6, 15]

        cache = SBoxDLCTTableCache()

        with pytest.raises(ValueError, match="exceeds valid range"):
            cache.compute_dlct_table(invalid_sbox, input_size=3, output_size=3)

    def test_3x3_sbox(self):
        """Test DLCT computation for a 3x3 S-box.

        Tests non-power-of-2 input/output sizes that are still 2^n.
        """
        # Example 3x3 S-box
        sbox_3x3 = [0, 5, 3, 2, 6, 1, 4, 7]

        cache = SBoxDLCTTableCache()
        dlct_table = cache.compute_dlct_table(sbox_3x3, input_size=3, output_size=3)

        # Check shape
        assert dlct_table.shape == (8, 8)

        # Check range
        assert np.all(dlct_table >= -0.5)
        assert np.all(dlct_table <= 0.5)

        # Check zero row and column
        for i in range(8):
            assert dlct_table[0, i] == 0.0
            assert dlct_table[i, 0] == 0.0

    def test_different_input_output_sizes(self):
        """Test S-box with different input and output sizes."""
        # 4-bit input, 2-bit output S-box
        sbox_4x2 = [0, 1, 2, 3, 0, 1, 2, 3, 2, 3, 0, 1, 0, 2, 1, 3]

        cache = SBoxDLCTTableCache()
        dlct_table = cache.compute_dlct_table(sbox_4x2, input_size=4, output_size=2)

        # Check shape
        assert dlct_table.shape == (16, 4)

        # Check range
        assert np.all(dlct_table >= -0.5)
        assert np.all(dlct_table <= 0.5)

    def test_dot_product_method(self):
        """Test the internal dot product computation."""
        cache = SBoxDLCTTableCache()

        # Test case 1: No overlapping bits (parity = 0)
        assert cache._dot_product(0b1010, 0b0101, 4) == 0

        # Test case 2: Two overlapping bits (parity = 0)
        assert cache._dot_product(0b1010, 0b1010, 4) == 0

        # Test case 3: One overlapping bit (parity = 1)
        assert cache._dot_product(0b1000, 0b1000, 4) == 1

        # Test case 4: Three overlapping bits (parity = 1)
        assert cache._dot_product(0b1110, 0b1110, 4) == 1

        # Test case 5: All overlapping bits (parity depends on count)
        assert cache._dot_product(0b1111, 0b1111, 4) == 0  # 4 bits -> even parity
        assert cache._dot_product(0b111, 0b111, 3) == 1    # 3 bits -> odd parity