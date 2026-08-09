"""DLCT Analyzer - Automatic method selection dispatcher for DLCT computation.

This module provides a high-level dispatcher that automatically selects the most
appropriate DLCT computation method based on the cipher structure and parameters.

Method Selection Strategy:
    1. Walsh Transform: Optimal for small-scale components (blockSize ≤ 16)
    2. Structural Decomposition: Best for SPN structures with S-boxes
    3. MILP: Suitable for large-scale or multi-round analysis
"""

from typing import Dict, Any, Optional
from loguru import logger

from .base_dlct_computer import DLCTResult
from .walsh_dlct_computer import WalshDLCTComputer
from .structural_dlct_computer import StructuralDLCTComputer
from .milp_dlct_computer import MILPDLCTComputer


class DLCTAnalyzer:
    """Automatic method selection dispatcher for DLCT computation.

    This class provides a unified interface for DLCT analysis, automatically
    selecting the most appropriate computation method based on cipher
    characteristics.

    Attributes:
        config: Configuration dictionary for computation
        computer_classes: Dictionary mapping method names to computer classes

    Example:
        >>> analyzer = DLCTAnalyzer()
        >>> payload = {
        ...     'basicParams': {
        ...         'algorithmName': 'TestCipher',
        ...         'roundNum': 1,
        ...         'blockSize': 16,
        ...         'branchNum': 4
        ...     },
        ...     'roundFunction': {'nodes': [...], 'edges': [...]}
        ... }
        >>> result = analyzer.analyze(payload, method='auto')
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize the DLCT analyzer.

        Args:
            config: Optional configuration dictionary for computation
        """
        self.config = config or {}

        # Store computer class references (not instances)
        self.computer_classes = {
            'walsh': WalshDLCTComputer,
            'structural': StructuralDLCTComputer,
            'milp': MILPDLCTComputer
        }

        logger.info("Initialized DLCTAnalyzer with auto-selection enabled")

    def analyze(
        self,
        payload: Dict[str, Any],
        method: str = 'auto',
        **kwargs
    ) -> DLCTResult:
        """Execute DLCT analysis with automatic or manual method selection.

        This is the main entry point for DLCT computation. It selects and
        instantiates the appropriate computer based on the method parameter
        and cipher characteristics.

        Args:
            payload: Input payload containing:
                - basicParams: Algorithm parameters (algorithmName, roundNum, blockSize, branchNum)
                - roundFunction: Graph structure (nodes, edges)
            method: Computation method:
                - 'auto': Automatic selection (default)
                - 'walsh': Walsh transform-based computation
                - 'structural': Structural decomposition method
                - 'milp': MILP-based automatic search
            **kwargs: Additional parameters passed to the computer:
                - round_function: Override round function data
                - algorithm_info: Override algorithm information
                - threshold: Minimum correlation threshold
                - timeout: Maximum computation time

        Returns:
            DLCTResult object containing the computation results

        Raises:
            ValueError: If an invalid method is specified
            DLCTError: If computation fails

        Example:
            >>> analyzer = DLCTAnalyzer()
            >>> # Auto selection
            >>> result = analyzer.analyze(payload, method='auto')
            >>> # Manual method selection
            >>> result = analyzer.analyze(payload, method='walsh', threshold=0.25)
        """
        # Validate method
        if method not in self.computer_classes and method != 'auto':
            valid_methods = list(self.computer_classes.keys()) + ['auto']
            raise ValueError(
                f"Invalid method '{method}'. Valid methods: {valid_methods}"
            )

        # Extract round function and algorithm info
        round_function = kwargs.get('round_function') or payload.get('roundFunction', {})
        algorithm_info = kwargs.get('algorithm_info') or payload.get('basicParams', {})

        # Determine method if auto
        selected_method = method
        if method == 'auto':
            selected_method = self._select_method(round_function, algorithm_info)
            logger.info(f"Auto-selected method: {selected_method}")

        # Instantiate the appropriate computer
        computer_class = self.computer_classes[selected_method]
        computer = computer_class(payload, self.config)

        logger.info(f"Starting DLCT analysis with {selected_method} method")

        # Execute computation
        try:
            result = computer.compute(
                round_function=round_function,
                algorithm_info=algorithm_info,
                **kwargs
            )
            logger.info(
                f"DLCT analysis completed: success={result.success}, "
                f"weight={result.weight}"
            )
            return result

        except Exception as e:
            logger.error(f"DLCT analysis failed with {selected_method} method: {e}")
            # Return error result
            return DLCTResult(
                success=False,
                error_message=f"{selected_method} computation failed: {str(e)}",
                metadata={'method': selected_method}
            )

    def _select_method(
        self,
        round_function: Dict[str, Any],
        algorithm_info: Dict[str, Any]
    ) -> str:
        """Automatically select the most appropriate computation method.

        Selection Strategy:
            1. Small-scale (blockSize ≤ 16): Use Walsh transform
               - Efficient for small search spaces
               - Exact computation possible
            2. SPN structure (S-boxes detected): Use structural decomposition
               - Leverages S-box DLCT table caching
               - Efficient for standard cipher structures
            3. Large-scale or complex: Use MILP
               - Handles multi-round propagation
               - Automatic search for optimal trails

        Args:
            round_function: Round function graph structure
            algorithm_info: Algorithm parameters including blockSize

        Returns:
            Selected method name ('walsh', 'structural', or 'milp')
        """
        block_size = algorithm_info.get('blockSize', 32)

        # Strategy 1: Small-scale → Walsh transform
        if block_size <= 16:
            logger.info(
                f"Selected 'walsh' method: small block size ({block_size} ≤ 16)"
            )
            return 'walsh'

        # Strategy 2: SPN structure → Structural decomposition
        if self._is_spn_structure(round_function):
            logger.info("Selected 'structural' method: SPN structure detected")
            return 'structural'

        # Strategy 3: Large-scale or multi-round → MILP
        logger.info(
            f"Selected 'milp' method: large block size ({block_size}) "
            "or non-SPN structure"
        )
        return 'milp'

    def _is_spn_structure(self, round_function: Dict[str, Any]) -> bool:
        """Check if the round function contains SPN (Substitution-Permutation Network) structure.

        SPN structures are characterized by:
            - Presence of S-box nodes (nonlinear substitution layers)
            - Linear permutation layers

        Args:
            round_function: Round function graph structure containing nodes

        Returns:
            True if S-box nodes are detected, False otherwise
        """
        nodes = round_function.get('nodes', [])

        # Count S-box nodes
        sbox_count = sum(
            1 for node in nodes
            if node.get('type') == 'sbox' or 'sbox' in node.get('type', '').lower()
        )

        if sbox_count > 0:
            logger.info(f"Detected {sbox_count} S-box node(s) in round function")
            return True

        return False

    def get_supported_methods(self) -> list:
        """Get list of supported computation methods.

        Returns:
            List of method names
        """
        return list(self.computer_classes.keys()) + ['auto']

    def get_method_description(self, method: str) -> str:
        """Get description of a computation method.

        Args:
            method: Method name

        Returns:
            Human-readable description of the method

        Raises:
            ValueError: If method is not supported
        """
        descriptions = {
            'auto': 'Automatically select the most appropriate method based on cipher structure',
            'walsh': 'Walsh-Hadamard Transform based computation, optimal for small-scale components (blockSize ≤ 16)',
            'structural': 'Structural decomposition method, best for SPN structures with S-boxes',
            'milp': 'MILP-based automatic search, suitable for large-scale or multi-round analysis'
        }

        if method not in descriptions:
            raise ValueError(
                f"Unknown method '{method}'. Supported: {list(descriptions.keys())}"
            )

        return descriptions[method]