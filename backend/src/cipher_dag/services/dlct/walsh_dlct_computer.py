"""Walsh transform-based DLCT computer implementation.

This module implements the first complete DLCT (Differential-Linear Connection Table)
computer using Walsh-Hadamard Transform (FWT) for efficient computation.
"""

from typing import Dict, List, Any, Optional, Tuple
import numpy as np
from loguru import logger

from .base_dlct_computer import BaseDLCTComputer, DLCTResult
from .exceptions import DLCTValidationError, DLCTComputationError
from .utils import FastWalshHadamardTransform


class WalshDLCTComputer(BaseDLCTComputer):
    """DLCT computer using Walsh-Hadamard Transform.

    This class implements DLCT computation using the Walsh transform approach,
    which is more efficient for small-scale components (n ≤ 20).

    The DLCT table captures the connection between differential and linear properties:
        DLCT(Δ, λ) = |{x : λ·(S(x) ⊕ S(x⊕Δ)) = 0}| / 2^n - 0.5

    This is computed using:
        1. Generate truth table for the round function/S-box
        2. Compute Walsh spectrum W(u, λ)
        3. Compute autocorrelation function ACF(Δ, λ)
        4. Normalize to get DLCT table (divide by 2)

    Attributes:
        MAX_INPUT_SIZE: Maximum supported input size (20 bits)
    """

    MAX_INPUT_SIZE = 20

    def __init__(self, payload: Dict[str, Any], config: Optional[Dict] = None):
        """Initialize the Walsh DLCT computer.

        Args:
            payload: Input payload containing roundFunction and basicParams
            config: Optional configuration dictionary
        """
        super().__init__(payload, config)

        # Initialize computation data
        self.truth_table: Optional[np.ndarray] = None
        self.walsh_spectrum: Optional[np.ndarray] = None
        self.autocorrelation: Optional[np.ndarray] = None
        self.dlct_table: Optional[np.ndarray] = None

        # S-box specific data
        self.sbox_table: Optional[List[int]] = None
        self.input_size: Optional[int] = None
        self.output_size: Optional[int] = None

    def compute(self, round_function: Optional[Dict] = None,
                algorithm_info: Optional[Dict] = None,
                **kwargs) -> DLCTResult:
        """Execute DLCT computation using Walsh transform.

        Args:
            round_function: Optional round function data (overrides payload)
            algorithm_info: Optional algorithm information
            **kwargs: Additional parameters
                - input_size: Input size in bits (for S-box)
                - output_size: Output size in bits (for S-box)
                - sbox_table: S-box lookup table
                - threshold: Threshold for high bias extraction (default: 0.25)

        Returns:
            DLCTResult object containing the computation results

        Raises:
            DLCTValidationError: If input parameters are invalid
            DLCTComputationError: If computation fails
        """
        try:
            logger.info("Starting Walsh DLCT computation")

            # Extract parameters
            input_size = kwargs.get('input_size', self._extract_input_size())
            output_size = kwargs.get('output_size', self._extract_output_size())
            threshold = kwargs.get('threshold', 0.25)

            # Get S-box table
            sbox_table = kwargs.get('sbox_table', self._extract_sbox_table())

            if sbox_table is None:
                return DLCTResult(
                    success=False,
                    error_message="No S-box table provided or found in payload"
                )

            # Validate input size
            if input_size > self.MAX_INPUT_SIZE:
                raise DLCTValidationError(
                    f"Input size {input_size} exceeds maximum supported size {self.MAX_INPUT_SIZE}"
                )

            self.input_size = input_size
            self.output_size = output_size
            self.sbox_table = sbox_table

            logger.info(f"Computing DLCT for {input_size}x{output_size} S-box")

            # Step 1: Generate truth table
            self.truth_table = self._generate_truth_table(sbox_table, input_size, output_size)
            logger.debug(f"Generated truth table: shape={self.truth_table.shape}")

            # Step 2: Compute Walsh spectrum
            self.walsh_spectrum = self._compute_walsh_spectrum(
                self.truth_table, input_size, output_size
            )
            logger.debug(f"Computed Walsh spectrum: shape={self.walsh_spectrum.shape}")

            # Step 3: Compute autocorrelation function
            self.autocorrelation = self._compute_autocorrelation(
                self.walsh_spectrum, input_size, output_size
            )
            logger.debug(f"Computed autocorrelation: shape={self.autocorrelation.shape}")

            # Step 4: Compute DLCT table (normalize to [-0.5, 0.5])
            # DLCT = ACF / 2，且 ACF = 2·count - 2^n => DLCT = count - 2^(n-1)。
            # 归一化：DLCT_bar = DLCT / 2^n = count/2^n - 0.5 ∈ [-0.5, 0.5]
            self.dlct_table = self.autocorrelation / 2.0 / (1 << input_size)

            # Ensure zero delta and zero lambda entries are 0
            num_output_masks = 1 << output_size
            self.dlct_table[0, :] = 0.0  # Zero delta row
            self.dlct_table[:, 0] = 0.0  # Zero lambda column

            logger.debug(f"Computed DLCT table: shape={self.dlct_table.shape}")

            # Step 5: Extract high bias pairs
            high_bias_pairs = self._extract_high_bias_pairs(
                self.dlct_table, threshold, input_size, output_size
            )
            logger.info(f"Found {len(high_bias_pairs)} high bias pairs")

            # Prepare result
            # 仅当表规模可控时把完整 DLCT 表放入 metadata（供前端热力图展示）
            total_cells = (1 << input_size) * (1 << output_size)
            dlct_table_list = (
                self.dlct_table.tolist()
                if total_cells <= 65536
                else None
            )
            result = DLCTResult(
                success=True,
                metadata={
                    'input_size': input_size,
                    'output_size': output_size,
                    'threshold': threshold,
                    'high_bias_count': len(high_bias_pairs),
                    'dlct_table_shape': self.dlct_table.shape,
                    'max_dlct_value': float(np.max(np.abs(self.dlct_table))),
                    'sbox_type': 'custom' if sbox_table else 'extracted',
                    'dlct_table': dlct_table_list,
                },
                trail=high_bias_pairs[:100] if high_bias_pairs else [],  # Limit to top 100
                constraints=[
                    f"DLCT table computed for {input_size}x{output_size} S-box",
                    f"Maximum |DLCT|: {np.max(np.abs(self.dlct_table)):.4f}"
                ]
            )

            logger.info("Walsh DLCT computation completed successfully")
            return result

        except DLCTValidationError as e:
            logger.error(f"Validation error: {e.message}")
            return DLCTResult(
                success=False,
                error_message=e.message
            )
        except Exception as e:
            logger.error(f"Computation error: {str(e)}")
            return DLCTResult(
                success=False,
                error_message=f"DLCT computation failed: {str(e)}"
            )

    def get_supported_scope(self) -> List[str]:
        """Get the supported scope for this DLCT computer.

        Returns:
            List of supported analysis scopes: ['sbox', 'round']
        """
        return ['sbox', 'round']

    def _extract_input_size(self) -> int:
        """Extract input size from payload.

        Returns:
            Input size in bits, defaults to 4 if not found
        """
        # Try to get from basicParams
        basic_params = self.payload.get('basicParams', {})
        if 'sboxInputSize' in basic_params:
            return int(basic_params['sboxInputSize'])

        # Try to get from roundFunction nodes
        for node in self.nodes.values():
            node_type = node.get('type', '').lower()
            if 'sbox' in node_type:
                props = node.get('properties', {})
                if 'inputSize' in props:
                    return int(props['inputSize'])

        # Default to 4 bits for typical S-boxes
        return 4

    def _extract_output_size(self) -> int:
        """Extract output size from payload.

        Returns:
            Output size in bits, defaults to 4 if not found
        """
        # Try to get from basicParams
        basic_params = self.payload.get('basicParams', {})
        if 'sboxOutputSize' in basic_params:
            return int(basic_params['sboxOutputSize'])

        # Try to get from roundFunction nodes
        for node in self.nodes.values():
            node_type = node.get('type', '').lower()
            if 'sbox' in node_type:
                props = node.get('properties', {})
                if 'outputSize' in props:
                    return int(props['outputSize'])

        # Default to 4 bits for typical S-boxes
        return 4

    def _extract_sbox_table(self) -> Optional[List[int]]:
        """Extract S-box table from payload.

        Returns:
            S-box lookup table as list of integers, or None if not found
        """
        # Try to get from basicParams
        basic_params = self.payload.get('basicParams', {})
        if 'sboxTable' in basic_params:
            return basic_params['sboxTable']

        # Try to get from roundFunction nodes
        for node in self.nodes.values():
            node_type = node.get('type', '').lower()
            if 'sbox' in node_type:
                props = node.get('properties', {})
                if 'table' in props:
                    return props['table']

        return None

    def _generate_truth_table(self, sbox_table: List[int],
                              input_size: int, output_size: int) -> np.ndarray:
        """Generate truth table for the S-box.

        For an S-box, the truth table is simply the mapping from input to output.
        This is essentially the S-box table itself.

        Args:
            sbox_table: S-box lookup table
            input_size: Number of input bits
            output_size: Number of output bits

        Returns:
            Truth table as numpy array of shape (2^input_size,)
        """
        num_inputs = 1 << input_size

        if len(sbox_table) != num_inputs:
            raise DLCTValidationError(
                f"S-box table length {len(sbox_table)} doesn't match expected {num_inputs} "
                f"for input_size={input_size}"
            )

        return np.array(sbox_table, dtype=np.int32)

    def _compute_walsh_spectrum(self, truth_table: np.ndarray,
                                input_size: int, output_size: int) -> np.ndarray:
        """Compute Walsh spectrum using FWT.

        For each output mask λ, compute:
            W(u, λ) = Σ_x (-1)^(λ·F(x) + u·x)

        This is done efficiently using the Fast Walsh-Hadamard Transform.

        Args:
            truth_table: S-box truth table
            input_size: Number of input bits
            output_size: Number of output bits

        Returns:
            Walsh spectrum of shape (2^input_size, 2^output_size)
        """
        num_inputs = 1 << input_size
        num_output_masks = 1 << output_size

        walsh_spectrum = np.zeros((num_inputs, num_output_masks), dtype=np.float64)

        for lambda_mask in range(num_output_masks):
            # Compute f(x) = (-1)^(λ·F(x))
            f = np.zeros(num_inputs, dtype=np.float64)
            for x in range(num_inputs):
                output = truth_table[x]
                parity = self._dot_product(lambda_mask, output, output_size)
                f[x] = 1.0 if parity == 0 else -1.0

            # Apply FWT to get W(·, λ)
            walsh_spectrum[:, lambda_mask] = FastWalshHadamardTransform.transform(f)

        return walsh_spectrum

    def _compute_autocorrelation(self, walsh_spectrum: np.ndarray,
                                 input_size: int, output_size: int) -> np.ndarray:
        """Compute autocorrelation function from Walsh spectrum.

        The autocorrelation is computed as:
            ACF(Δ, λ) = FWT(W²(·, λ)) / 2^n

        This captures the relationship between input differences and output masks.

        Args:
            walsh_spectrum: Computed Walsh spectrum
            input_size: Number of input bits
            output_size: Number of output bits

        Returns:
            Autocorrelation function of shape (2^input_size, 2^output_size)
        """
        num_inputs = 1 << input_size
        num_output_masks = 1 << output_size

        autocorrelation = np.zeros((num_inputs, num_output_masks), dtype=np.float64)

        for lambda_mask in range(num_output_masks):
            # Compute squared Walsh spectrum
            squared = walsh_spectrum[:, lambda_mask] ** 2

            # Apply inverse FWT (which is same as FWT with normalization)
            acf = FastWalshHadamardTransform.inverse_transform(squared)

            # Normalize by number of inputs
            autocorrelation[:, lambda_mask] = acf

        return autocorrelation

    def _extract_high_bias_pairs(self, dlct_table: np.ndarray, threshold: float,
                                 input_size: int, output_size: int) -> List[Dict[str, Any]]:
        """Extract high bias (Δ, λ) pairs from DLCT table.

        High bias pairs are those where |DLCT(Δ, λ)| > threshold.

        Args:
            dlct_table: Computed DLCT table
            threshold: Threshold for high bias detection
            input_size: Number of input bits
            output_size: Number of output bits

        Returns:
            List of high bias pairs with their DLCT values
        """
        high_bias_pairs = []

        for delta in range(1 << input_size):
            for lambda_mask in range(1 << output_size):
                # Skip zero delta and zero lambda (they are always 0)
                if delta == 0 or lambda_mask == 0:
                    continue

                dlct_value = dlct_table[delta, lambda_mask]

                if abs(dlct_value) > threshold:
                    high_bias_pairs.append({
                        'delta': delta,
                        'lambda': lambda_mask,
                        'dlct_value': float(dlct_value),
                        'abs_dlct': float(abs(dlct_value)),
                        'delta_bits': self._int_to_bits(delta, input_size),
                        'lambda_bits': self._int_to_bits(lambda_mask, output_size)
                    })

        # Sort by absolute DLCT value (descending)
        high_bias_pairs.sort(key=lambda x: x['abs_dlct'], reverse=True)

        return high_bias_pairs

    def _int_to_bits(self, value: int, size: int) -> str:
        """Convert integer to binary string representation.

        Args:
            value: Integer value to convert
            size: Number of bits

        Returns:
            Binary string representation (MSB first)
        """
        return format(value, f'0{size}b')

    def _bits_to_int(self, bits: str) -> int:
        """Convert binary string to integer.

        Args:
            bits: Binary string representation

        Returns:
            Integer value
        """
        return int(bits, 2)

    def _dot_product(self, mask: int, value: int, size: int) -> int:
        """Compute dot product (parity) of mask and value.

        The dot product λ·v is the parity (XOR sum) of bits where both
        mask and value have 1s.

        Args:
            mask: The mask value
            value: The value to compute parity with
            size: Number of bits to consider

        Returns:
            0 for even parity, 1 for odd parity
        """
        and_result = mask & value

        # Use built-in bit_count for efficiency (Python 3.8+)
        parity = and_result.bit_count() % 2

        return parity

    def get_dlct_table(self) -> Optional[np.ndarray]:
        """Get the computed DLCT table.

        Returns:
            DLCT table as numpy array, or None if not computed
        """
        return self.dlct_table

    def get_statistics(self) -> Dict[str, Any]:
        """Get statistical information about the DLCT table.

        Returns:
            Dictionary containing statistical metrics
        """
        if self.dlct_table is None:
            return {}

        return {
            'shape': self.dlct_table.shape,
            'max_value': float(np.max(self.dlct_table)),
            'min_value': float(np.min(self.dlct_table)),
            'max_abs_value': float(np.max(np.abs(self.dlct_table))),
            'mean_value': float(np.mean(self.dlct_table)),
            'std_value': float(np.std(self.dlct_table)),
            'nonzero_count': int(np.count_nonzero(self.dlct_table)),
            'total_elements': int(self.dlct_table.size)
        }