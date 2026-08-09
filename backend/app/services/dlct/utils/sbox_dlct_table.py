"""S-box DLCT (Differential-Linear Correlation Table) computation with caching.

This module implements DLCT table computation for S-boxes, providing
efficient caching to avoid redundant calculations for the same S-box.
"""

import hashlib
from typing import List, Tuple
import numpy as np
from loguru import logger


class SBoxDLCTTableCache:
    """S-box DLCT table computation and caching system.

    This class computes the DLCT (Differential-Linear Correlation Table) for
    S-boxes and caches the results to avoid redundant computations.

    The DLCT table entries are defined as:
        DLCT(Δ, λ) = |{x : λ·(S(x) ⊕ S(x⊕Δ)) = 0}| / 2^n - 0.5

    where:
        - Δ is the input difference
        - λ is the output linear mask
        - · denotes the dot product (parity)
        - n is the input size of the S-box

    Attributes:
        _cache: Dictionary mapping cache keys to computed DLCT tables
    """

    def __init__(self):
        """Initialize the DLCT table cache."""
        self._cache: dict = {}
        logger.debug("Initialized SBoxDLCTTableCache")

    def compute_dlct_table(
        self,
        sbox_table: List[int],
        input_size: int,
        output_size: int
    ) -> np.ndarray:
        """Compute the complete DLCT table for an S-box.

        This method computes the DLCT table and caches the result. If the same
        S-box is requested again, the cached result is returned.

        Args:
            sbox_table: The S-box lookup table as a list of integers
            input_size: Number of input bits (n)
            output_size: Number of output bits (m)

        Returns:
            2D numpy array of shape (2^input_size, 2^output_size) containing
            DLCT values in the range [-0.5, 0.5]

        Raises:
            ValueError: If S-box table length doesn't match input_size
            ValueError: If S-box values exceed output range
        """
        # Generate cache key
        cache_key = self._make_cache_key(sbox_table, input_size, output_size)

        # Check cache first
        if cache_key in self._cache:
            logger.debug(f"Retrieved DLCT table from cache (key: {cache_key[:16]}...)")
            return self._cache[cache_key]

        # Validate inputs
        self._validate_sbox(sbox_table, input_size, output_size)

        # Compute DLCT table
        logger.info(
            f"Computing DLCT table for S-box: "
            f"input_size={input_size}, output_size={output_size}"
        )

        num_input_values = 1 << input_size  # 2^n
        num_output_masks = 1 << output_size  # 2^m

        dlct_table = np.zeros((num_input_values, num_output_masks), dtype=np.float64)

        # Compute each entry
        for delta in range(num_input_values):
            for lambda_mask in range(num_output_masks):
                dlct_table[delta, lambda_mask] = self._compute_dlct_entry(
                    sbox_table, delta, lambda_mask, input_size, output_size
                )

        # Store in cache
        self._cache[cache_key] = dlct_table
        logger.debug(f"Cached DLCT table (key: {cache_key[:16]}..., size: {len(self._cache)})")

        return dlct_table

    def _compute_dlct_entry(
        self,
        sbox_table: List[int],
        delta: int,
        lambda_mask: int,
        input_size: int,
        output_size: int
    ) -> float:
        """Compute a single DLCT table entry.

        Calculates: DLCT(Δ, λ) = |{x : λ·(S(x) ⊕ S(x⊕Δ)) = 0}| / 2^n - 0.5

        Args:
            sbox_table: The S-box lookup table
            delta: Input difference (Δ)
            lambda_mask: Output linear mask (λ)
            input_size: Number of input bits
            output_size: Number of output bits

        Returns:
            DLCT value in the range [-0.5, 0.5]
        """
        # Special cases: zero delta or zero lambda
        # DLCT(0, λ) = 0 for all λ
        # DLCT(Δ, 0) = 0 for all Δ
        if delta == 0 or lambda_mask == 0:
            return 0.0

        num_inputs = 1 << input_size
        count = 0

        for x in range(num_inputs):
            # Compute S(x) and S(x ⊕ Δ)
            y1 = sbox_table[x]
            y2 = sbox_table[x ^ delta]

            # Compute XOR of outputs
            xor_output = y1 ^ y2

            # Compute parity (dot product) of λ with XOR result
            parity = self._dot_product(lambda_mask, xor_output, output_size)

            # Count if parity is 0 (even number of 1s)
            if parity == 0:
                count += 1

        # Compute DLCT value
        dlct_value = count / num_inputs - 0.5

        return dlct_value

    def _dot_product(self, mask: int, value: int, size: int) -> int:
        """Compute the dot product (parity) of mask and value.

        The dot product λ·v is computed as the parity (XOR sum) of the bits
        where both mask and value have 1s.

        Args:
            mask: The mask value (λ)
            value: The value to compute parity with (v)
            size: Number of bits to consider

        Returns:
            0 or 1 representing the parity (0 for even, 1 for odd)
        """
        # Compute bitwise AND and count set bits
        and_result = mask & value

        # Compute parity (XOR of all bits)
        # This is equivalent to counting 1s and checking if odd
        parity = 0
        temp = and_result
        while temp:
            parity ^= 1  # Toggle parity for each bit
            temp &= temp - 1  # Clear lowest set bit

        return parity

    def _make_cache_key(
        self,
        sbox_table: List[int],
        input_size: int,
        output_size: int
    ) -> str:
        """Generate a unique cache key for an S-box configuration.

        Args:
            sbox_table: The S-box lookup table
            input_size: Number of input bits
            output_size: Number of output bits

        Returns:
            Unique string key for caching
        """
        # Convert S-box table to string representation
        sbox_str = ','.join(map(str, sbox_table))

        # Create a hash of the S-box table combined with sizes
        hash_input = f"{sbox_str}_{input_size}_{output_size}"

        # Use SHA256 for collision resistance
        hash_key = hashlib.sha256(hash_input.encode('utf-8')).hexdigest()

        return f"dlct_{hash_key}"

    def _validate_sbox(
        self,
        sbox_table: List[int],
        input_size: int,
        output_size: int
    ) -> None:
        """Validate the S-box table.

        Args:
            sbox_table: The S-box lookup table
            input_size: Number of input bits
            output_size: Number of output bits

        Raises:
            ValueError: If validation fails
        """
        expected_length = 1 << input_size

        if len(sbox_table) != expected_length:
            raise ValueError(
                f"S-box table length {len(sbox_table)} does not match "
                f"expected length {expected_length} for input_size={input_size}"
            )

        max_output_value = (1 << output_size) - 1

        for i, value in enumerate(sbox_table):
            if value < 0 or value > max_output_value:
                raise ValueError(
                    f"S-box value at index {i} is {value}, which exceeds "
                    f"valid range [0, {max_output_value}] for output_size={output_size}"
                )

    def clear_cache(self) -> None:
        """Clear all cached DLCT tables."""
        cache_size = len(self._cache)
        self._cache.clear()
        logger.info(f"Cleared DLCT table cache ({cache_size} entries)")

    def get_cache_size(self) -> int:
        """Get the number of cached DLCT tables.

        Returns:
            Number of entries in the cache
        """
        return len(self._cache)