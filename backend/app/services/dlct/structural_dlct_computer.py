"""Structural decomposition-based DLCT computer implementation.

This module implements DLCT (Differential-Linear Connection Table) computation
using structural decomposition method, which analyzes round functions by
decomposing them into S-box layers and linear layers.

The core theory:
    For t parallel S-boxes in a nonlinear layer:
        DLCT_S(Δ, λ) = ∏_{i=1}^{t} DLCT_{S_i}(Δ_i, λ'_i)

    Linear layer transpose propagation:
        λ' = L^T(λ)

    Product combination using log-sum to avoid numerical issues:
        log(DLCT_total) = Σ_i log(DLCT_i)
"""

import math
from typing import Dict, List, Any, Optional, Tuple
from loguru import logger
import numpy as np

from .base_dlct_computer import BaseDLCTComputer, DLCTResult
from .exceptions import DLCTValidationError, DLCTComputationError, DLCTUnsupportedStructureError
from .utils.sbox_dlct_table import SBoxDLCTTableCache
from .utils.linear_layer import LinearLayerProcessor


class StructuralDLCTComputer(BaseDLCTComputer):
    """DLCT computer using structural decomposition method.

    This class implements DLCT computation by decomposing the round function
    structure into S-box layers and linear layers, then computing the DLCT
    values through structural analysis.

    The algorithm:
        1. Parse round function structure (identify S-box and linear layers)
        2. Compute/query DLCT tables for each S-box (with caching)
        3. Transpose propagate output masks through linear layers
        4. Decompose Δ and λ to each S-box
        5. Product combine DLCT values (using log-sum)

    Attributes:
        sbox_cache: Cache for S-box DLCT tables
        structure_info: Parsed structure information
    """

    def __init__(self, payload: Dict[str, Any], config: Optional[Dict] = None):
        """Initialize the structural DLCT computer.

        Args:
            payload: Input payload containing basicParams and roundFunction
            config: Optional configuration dictionary
        """
        super().__init__(payload, config)

        # Initialize S-box DLCT cache
        self.sbox_cache = SBoxDLCTTableCache()

        # Structure information
        self.structure_info: Dict[str, Any] = {}

        # S-box DLCT tables (computed or cached)
        self.sbox_dlct_tables: Dict[str, np.ndarray] = {}

        logger.info("Initialized StructuralDLCTComputer")

    def compute(
        self,
        round_function: Optional[Dict] = None,
        algorithm_info: Optional[Dict] = None,
        **kwargs
    ) -> DLCTResult:
        """Execute DLCT computation using structural decomposition.

        Args:
            round_function: Optional round function data (overrides payload)
            algorithm_info: Optional algorithm information
            **kwargs: Additional parameters
                - delta: Specific input difference Δ (optional)
                - lambda_mask: Specific output mask λ (optional)
                - threshold: Threshold for high bias extraction (default: 0.25)
                - max_pairs: Maximum number of high bias pairs to return (default: 100)

        Returns:
            DLCTResult object containing the computation results

        Raises:
            DLCTValidationError: If input parameters are invalid
            DLCTComputationError: If computation fails
            DLCTUnsupportedStructureError: If structure has no S-box
        """
        try:
            logger.info("Starting structural DLCT computation")

            # Use provided round_function or fallback to payload
            if round_function is None:
                round_function = self.payload.get('roundFunction', {})

            # Extract parameters
            delta = kwargs.get('delta')
            lambda_mask = kwargs.get('lambda_mask')
            threshold = kwargs.get('threshold', 0.25)
            max_pairs = kwargs.get('max_pairs', 100)

            # Step 1: Parse structure (from normalized kwargs if provided)
            sbox_layer = kwargs.get('sbox_layer')
            linear_layer = kwargs.get('linear_layer')

            if sbox_layer is None:
                logger.info("Step 1: Parsing round function structure from graph")
                sbox_layer, linear_layer = self._parse_structure(round_function)

                if not sbox_layer:
                    raise DLCTUnsupportedStructureError(
                        "No S-box layer found in the round function structure. "
                        "Structural DLCT computation requires at least one S-box."
                    )
            else:
                logger.info("Step 1: Using pre-normalized sbox_layer from structured input")
                if linear_layer is None:
                    linear_layer = {'type': 'none'}

            self.structure_info = {
                'sbox_layer': sbox_layer,
                'linear_layer': linear_layer
            }

            logger.info(
                f"Parsed structure: {len(sbox_layer)} S-box(es), "
                f"linear_layer_type={linear_layer.get('type', 'none')}"
            )

            # Step 2: Compute S-box DLCT tables
            logger.info("Step 2: Computing S-box DLCT tables")
            for sbox_id, sbox_props in sbox_layer.items():
                dlct_table = self._compute_sbox_dlct(sbox_props)
                self.sbox_dlct_tables[sbox_id] = dlct_table
                logger.debug(
                    f"S-box {sbox_id}: DLCT table shape={dlct_table.shape}, "
                    f"max_abs={np.max(np.abs(dlct_table)):.4f}"
                )

            # Step 3: Compute DLCT for specific (Δ, λ) or enumerate high bias pairs
            if delta is not None and lambda_mask is not None:
                # Compute for specific pair
                logger.info(f"Step 3: Computing DLCT for specific pair (Δ={delta:#x}, λ={lambda_mask:#x})")
                dlct_value = self._compute_single_pair(
                    delta, lambda_mask, sbox_layer, linear_layer
                )

                result = DLCTResult(
                    success=True,
                    probability=dlct_value,
                    weight=self._dlct_to_weight(dlct_value),
                    metadata={
                        'delta': delta,
                        'lambda_mask': lambda_mask,
                        'dlct_value': dlct_value,
                        'num_sboxes': len(sbox_layer),
                        'linear_layer_type': linear_layer.get('type', 'none')
                    },
                    trail=[{
                        'delta': delta,
                        'lambda': lambda_mask,
                        'dlct_value': dlct_value
                    }]
                )
            else:
                # Enumerate high bias pairs
                logger.info("Step 3: Enumerating high bias pairs")
                high_bias_pairs = self._enumerate_high_bias_pairs(
                    sbox_layer, linear_layer, threshold, max_pairs
                )

                logger.info(f"Found {len(high_bias_pairs)} high bias pairs")

                result = DLCTResult(
                    success=True,
                    metadata={
                        'threshold': threshold,
                        'high_bias_count': len(high_bias_pairs),
                        'num_sboxes': len(sbox_layer),
                        'linear_layer_type': linear_layer.get('type', 'none'),
                        'max_pairs': max_pairs
                    },
                    trail=high_bias_pairs,
                    constraints=[
                        f"DLCT computed using structural decomposition",
                        f"Number of S-boxes: {len(sbox_layer)}",
                        f"High bias pairs found: {len(high_bias_pairs)}"
                    ]
                )

            logger.info("Structural DLCT computation completed successfully")
            return result

        except DLCTUnsupportedStructureError as e:
            logger.error(f"Unsupported structure: {e.message}")
            return DLCTResult(
                success=False,
                error_message=e.message
            )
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
            List of supported analysis scopes: ['round', 'multi_round']
        """
        return ['round', 'multi_round']

    def _parse_structure(
        self,
        round_function: Dict
    ) -> Tuple[Dict[str, Dict], Dict]:
        """Parse round function structure to identify S-box and linear layers.

        This method extracts S-box nodes and linear layer information from
        the round function graph.

        Args:
            round_function: Round function dictionary containing nodes and edges

        Returns:
            Tuple of (sbox_layer, linear_layer) where:
                - sbox_layer: Dict mapping S-box IDs to their properties
                - linear_layer: Dict containing linear layer information

        Example:
            >>> sbox_layer, linear_layer = computer._parse_structure(rf)
            >>> sbox_layer
            {
                'sbox_0': {
                    'input_size': 4,
                    'output_size': 4,
                    'table': [6, 4, 12, 5, ...],
                    'position': 0
                }
            }
        """
        nodes = round_function.get('nodes', [])
        edges = round_function.get('edges', [])

        sbox_layer = {}
        linear_layer = {'type': 'none', 'properties': {}}

        # Extract S-box nodes
        for node in nodes:
            node_type = node.get('type', '').lower()
            node_id = str(node.get('id', ''))

            # Check if this is an S-box node
            if 'sbox' in node_type or 's_box' in node_type:
                props = node.get('properties', {})

                # Extract S-box properties
                sbox_props = {
                    'node_id': node_id,
                    'input_size': props.get('inputSize', 4),
                    'output_size': props.get('outputSize', 4),
                    'table': props.get('table', []),
                    'position': self._get_position(node, nodes, edges)
                }

                sbox_layer[node_id] = sbox_props
                logger.debug(
                    f"Found S-box {node_id}: input_size={sbox_props['input_size']}, "
                    f"output_size={sbox_props['output_size']}, position={sbox_props['position']}"
                )

        # Extract linear layer information
        for node in nodes:
            node_type = node.get('type', '').lower()

            # Check for various linear layer types
            if any(x in node_type for x in ['permutation', 'perm']):
                props = node.get('properties', {})
                linear_layer = {
                    'type': LinearLayerProcessor.LAYER_TYPE_PERMUTATION,
                    'perm_table': props.get('permTable', []),
                    'properties': props
                }
                logger.debug(f"Found PERMUTATION layer: {node.get('id')}")
                break

            elif 'matrix' in node_type:
                props = node.get('properties', {})
                matrix = props.get('matrix', [])
                linear_layer = {
                    'type': LinearLayerProcessor.LAYER_TYPE_MATRIX,
                    'matrix': np.array(matrix, dtype=int) if matrix else None,
                    'properties': props
                }
                logger.debug(f"Found MATRIX layer: {node.get('id')}")
                break

            elif 'xor' in node_type:
                linear_layer = {
                    'type': LinearLayerProcessor.LAYER_TYPE_XOR,
                    'properties': node.get('properties', {})
                }
                logger.debug(f"Found XOR layer: {node.get('id')}")
                break

            elif 'rotate' in node_type or 'shift' in node_type:
                props = node.get('properties', {})
                linear_layer = {
                    'type': LinearLayerProcessor.LAYER_TYPE_ROTATE,
                    'shift': props.get('shift', 0),
                    'direction': props.get('direction', 'left'),
                    'properties': props
                }
                logger.debug(f"Found ROTATE layer: {node.get('id')}")
                break

        return sbox_layer, linear_layer

    def _compute_sbox_dlct(self, sbox_props: Dict) -> np.ndarray:
        """Compute or retrieve cached DLCT table for an S-box.

        This method uses the SBoxDLCTTableCache to avoid redundant computations.

        Args:
            sbox_props: S-box properties dictionary containing:
                - input_size: Number of input bits
                - output_size: Number of output bits
                - table: S-box lookup table

        Returns:
            2D numpy array containing the DLCT table

        Raises:
            DLCTValidationError: If S-box table is missing or invalid
        """
        input_size = sbox_props.get('input_size', 4)
        output_size = sbox_props.get('output_size', 4)
        sbox_table = sbox_props.get('table', [])

        if not sbox_table:
            raise DLCTValidationError(
                f"S-box table is empty or missing. "
                f"Cannot compute DLCT without S-box definition."
            )

        # Use cache to compute DLCT table
        dlct_table = self.sbox_cache.compute_dlct_table(
            sbox_table, input_size, output_size
        )

        return dlct_table

    def _compute_single_pair(
        self,
        delta: int,
        lambda_mask: int,
        sbox_layer: Dict[str, Dict],
        linear_layer: Dict
    ) -> float:
        """Compute DLCT value for a single (Δ, λ) pair.

        This method implements the core structural decomposition formula:
            DLCT_S(Δ, λ) = ∏_{i=1}^{t} DLCT_{S_i}(Δ_i, λ'_i)

        Using log-sum to avoid numerical underflow:
            log(DLCT_total) = Σ_i log(DLCT_i)

        Args:
            delta: Input difference Δ
            lambda_mask: Output mask λ
            sbox_layer: S-box layer dictionary
            linear_layer: Linear layer dictionary

        Returns:
            DLCT value for the given (Δ, λ) pair
        """
        # Step 1: Transpose propagate λ through linear layer
        lambda_at_sbox = lambda_mask
        if linear_layer.get('type') != 'none':
            bit_width = linear_layer.get('bitwidth', self.block_size)
            lambda_at_sbox = LinearLayerProcessor.propagate_transpose(
                lambda_mask, linear_layer, bit_width
            )
            logger.debug(
                f"Linear layer transpose propagation: λ={lambda_mask:#x} -> λ'={lambda_at_sbox:#x}"
            )

        # Step 2: Decompose Δ and λ' to each S-box
        # Assume S-boxes are arranged sequentially in bit positions
        total_dlct_log = 0.0
        sbox_count = len(sbox_layer)

        # Sort S-boxes by position for correct bit extraction
        sorted_sboxes = sorted(
            sbox_layer.items(),
            key=lambda x: x[1].get('position', 0)
        )

        for idx, (sbox_id, sbox_props) in enumerate(sorted_sboxes):
            input_size = sbox_props['input_size']
            output_size = sbox_props['output_size']

            # Extract bits for this S-box
            bit_offset = idx * input_size

            delta_part = (delta >> bit_offset) & ((1 << input_size) - 1)
            lambda_part = (lambda_at_sbox >> bit_offset) & ((1 << output_size) - 1)

            # Get DLCT value for this S-box
            dlct_table = self.sbox_dlct_tables[sbox_id]
            dlct_value = dlct_table[delta_part, lambda_part]

            logger.debug(
                f"S-box {sbox_id}: Δ_{idx}={delta_part:#x}, λ'_{idx}={lambda_part:#x}, "
                f"DLCT={dlct_value:.6f}"
            )

            # Use log to accumulate (avoid underflow)
            if dlct_value != 0:
                total_dlct_log += math.log(abs(dlct_value))

        # Convert back from log space
        if total_dlct_log == 0:
            return 0.0

        # Determine sign: product of signs of individual DLCT values
        sign = 1
        for idx, (sbox_id, sbox_props) in enumerate(sorted_sboxes):
            input_size = sbox_props['input_size']
            output_size = sbox_props['output_size']
            bit_offset = idx * input_size

            delta_part = (delta >> bit_offset) & ((1 << input_size) - 1)
            lambda_part = (lambda_at_sbox >> bit_offset) & ((1 << output_size) - 1)

            dlct_table = self.sbox_dlct_tables[sbox_id]
            if dlct_table[delta_part, lambda_part] < 0:
                sign *= -1

        total_dlct = sign * math.exp(total_dlct_log)

        logger.debug(f"Total DLCT({delta:#x}, {lambda_mask:#x}) = {total_dlct:.6f}")

        return total_dlct

    def _enumerate_high_bias_pairs(
        self,
        sbox_layer: Dict[str, Dict],
        linear_layer: Dict,
        threshold: float,
        max_pairs: int
    ) -> List[Dict[str, Any]]:
        """Enumerate high bias (Δ, λ) pairs via per-S-box decomposition.

        For each S-box, find local (Δ_i, λ_i) with |DLCT| > threshold, then
        project to the full state (other S-boxes inactive). Each returned pair
        carries a decomposition noting which S-box is active.

        For the full combined state, DLCT_S(Δ, λ) = ∏ DLCT_{S_i}(Δ_i, λ'_i),
        so a single-active-S-box pair with high local bias is the building
        block of high-bias combined pairs.

        Args:
            sbox_layer: S-box layer dictionary
            linear_layer: Linear layer dictionary
            threshold: Threshold for high bias detection
            max_pairs: Maximum number of pairs to return

        Returns:
            List of high bias pairs with DLCT values and decomposition info
        """
        high_bias_pairs = []
        fallback_pairs = []  # 每个 S盒 的最强局部对（无超阈值对时回退用）

        # Sort S-boxes by position for consistent bit placement
        sorted_sboxes = sorted(
            sbox_layer.items(),
            key=lambda x: x[1].get('position', 0)
        )

        for idx, (sbox_id, sbox_props) in enumerate(sorted_sboxes):
            input_size = sbox_props['input_size']
            output_size = sbox_props['output_size']
            dlct_table = self.sbox_dlct_tables[sbox_id]
            bit_offset = idx * input_size

            # 找该 S盒 中超过阈值的局部高偏差对，同时记录最强对作回退
            strongest = None
            local_pairs = []
            for d in range(1, 1 << input_size):
                for l in range(1, 1 << output_size):
                    dlct_val = dlct_table[d, l]
                    abs_val = abs(dlct_val)
                    if abs_val > threshold:
                        local_pairs.append({
                            'delta_local': d,
                            'lambda_local': l,
                            'dlct_value': dlct_val,
                        })
                    if strongest is None or abs_val > strongest[0]:
                        strongest = (abs_val, d, l, dlct_val)

            # 回退：每个 S盒 保留最强对
            if strongest is not None:
                fallback_pairs.append({
                    'delta_local': strongest[1],
                    'lambda_local': strongest[2],
                    'dlct_value': strongest[3],
                })

            local_pairs.sort(key=lambda x: abs(x['dlct_value']), reverse=True)

            # Project to full state；lambda 显示为轮函数级输出掩码（正向传播）
            bit_width = linear_layer.get('bitwidth', self.block_size)
            for lp in local_pairs:
                delta_combined = lp['delta_local'] << bit_offset
                lambda_local_combined = lp['lambda_local'] << bit_offset
                lambda_round = LinearLayerProcessor.propagate_forward(
                    lambda_local_combined, linear_layer, bit_width
                )
                high_bias_pairs.append({
                    'delta': delta_combined,
                    'lambda': lambda_round,
                    'dlct_value': lp['dlct_value'],
                    'abs_dlct': abs(lp['dlct_value']),
                    'sbox_id': sbox_id,
                    'decomposition': {
                        'active_sbox': sbox_id,
                        'position': idx,
                        'delta_local_hex': f"0x{lp['delta_local']:x}",
                        'lambda_local_hex': f"0x{lp['lambda_local']:x}",
                        'lambda_round_hex': f"0x{lambda_round:x}",
                        'note': '单活跃 S盒 局部高偏差对；lambda 为轮函数级输出掩码（经线性层正向传播）',
                    },
                })

        # 无任何对超过阈值时，回退到各 S盒 的最强局部对（保证演示有结果）
        if not high_bias_pairs:
            logger.info(
                f"No pairs above threshold={threshold}, falling back to per-S-box strongest pairs"
            )
            bit_width = linear_layer.get('bitwidth', self.block_size)
            for idx, (sbox_id, sbox_props) in enumerate(sorted_sboxes):
                input_size = sbox_props['input_size']
                if idx < len(fallback_pairs):
                    fp = fallback_pairs[idx]
                    bit_offset = idx * input_size
                    delta_combined = fp['delta_local'] << bit_offset
                    lambda_local_combined = fp['lambda_local'] << bit_offset
                    lambda_round = LinearLayerProcessor.propagate_forward(
                        lambda_local_combined, linear_layer, bit_width
                    )
                    high_bias_pairs.append({
                        'delta': delta_combined,
                        'lambda': lambda_round,
                        'dlct_value': fp['dlct_value'],
                        'abs_dlct': abs(fp['dlct_value']),
                        'sbox_id': sbox_id,
                        'decomposition': {
                            'active_sbox': sbox_id,
                            'position': idx,
                            'delta_local_hex': f"0x{fp['delta_local']:x}",
                            'lambda_local_hex': f"0x{fp['lambda_local']:x}",
                            'lambda_round_hex': f"0x{lambda_round:x}",
                            'note': '回退：该 S盒 最强局部对（未超过阈值）；lambda 为轮函数级输出掩码',
                        },
                    })

        # Sort by absolute DLCT value and limit
        high_bias_pairs.sort(key=lambda x: x['abs_dlct'], reverse=True)
        return high_bias_pairs[:max_pairs]

    def _get_position(
        self,
        node: Dict,
        nodes: List[Dict],
        edges: List[Dict]
    ) -> int:
        """Get the topological position of a node in the graph.

        This method determines the position of a node by counting how many
        nodes precede it in the data flow.

        Args:
            node: The node dictionary
            nodes: List of all nodes
            edges: List of all edges

        Returns:
            Integer position (0-indexed) in the data flow
        """
        node_id = str(node.get('id', ''))

        # Count incoming edges to determine position
        position = 0

        # BFS to find position
        visited = set()
        queue = [node_id]
        visited.add(node_id)

        while queue:
            current = queue.pop(0)

            # Find predecessors
            for edge in edges:
                target = str(edge.get('target', ''))
                if target == current:
                    source = str(edge.get('source', ''))
                    if source not in visited:
                        visited.add(source)
                        queue.append(source)
                        position += 1

        return position

    def _dlct_to_weight(self, dlct_value: float) -> int:
        """Convert DLCT value to weight (integer representation).

        The weight is computed as: -log2(|DLCT|)

        Args:
            dlct_value: DLCT value

        Returns:
            Integer weight value
        """
        if dlct_value == 0:
            return 999  # Large weight for zero DLCT

        abs_dlct = abs(dlct_value)
        weight = -math.log2(abs_dlct)

        return int(round(weight))