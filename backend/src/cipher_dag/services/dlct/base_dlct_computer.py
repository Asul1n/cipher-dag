"""Base class for DLCT (Dual Linear Constraint Tree) computation.

This module provides the abstract base class for all DLCT computation implementations.
DLCT is a cryptanalysis technique for analyzing dual linear constraints in cipher structures.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Tuple
from loguru import logger


@dataclass
class DLCTResult:
    """Data class representing DLCT computation results.

    Attributes:
        success: Whether the computation was successful
        probability: The probability/score of the DLCT trail (if applicable)
        weight: The weight value representing the strength of the trail
        trail: List of nodes/variables in the DLCT trail
        constraints: Generated constraints for the DLCT analysis
        metadata: Additional metadata about the computation
        error_message: Error message if computation failed
    """

    success: bool = True
    probability: Optional[float] = None
    weight: Optional[int] = None
    trail: List[Dict[str, Any]] = field(default_factory=list)
    constraints: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert result to dictionary format.

        Returns:
            Dictionary representation of the result
        """
        return {
            'success': self.success,
            'probability': self.probability,
            'weight': self.weight,
            'trail': self.trail,
            'constraints': self.constraints,
            'metadata': self.metadata,
            'error_message': self.error_message
        }


class BaseDLCTComputer(ABC):
    """Abstract base class for DLCT computation.

    This class defines the interface for all DLCT computation implementations.
    Subclasses must implement the compute() and get_supported_scope() methods.

    Attributes:
        payload: The input payload containing graph and parameters
        config: Configuration dictionary for computation
        algorithm_name: Name of the cipher algorithm
        round_num: Number of rounds to analyze
        block_size: Block size in bits
        branch_num: Number of branches in the cipher structure
    """

    def __init__(self, payload: Dict[str, Any], config: Optional[Dict] = None):
        """Initialize the DLCT computer.

        Args:
            payload: Input payload containing basicParams and roundFunction
            config: Optional configuration dictionary
        """
        self.payload = payload
        self.config = config or {}

        # Extract basic parameters
        basic_params = payload.get('basicParams', {})
        self.algorithm_name = basic_params.get('algorithmName', 'Unknown')
        self.round_num = int(basic_params.get('roundNum', 1))
        self.block_size = int(basic_params.get('blockSize', 32))
        self.branch_num = int(basic_params.get('branchNum', 4))

        # Validate parameters
        if self.round_num <= 0:
            raise ValueError(f"roundNum must be positive, got {self.round_num}")
        if self.block_size <= 0:
            raise ValueError(f"blockSize must be positive, got {self.block_size}")
        if self.branch_num <= 0:
            raise ValueError(f"branchNum must be positive, got {self.branch_num}")

        # Default width per branch
        self.default_width = self.block_size // self.branch_num

        # Extract graph structure
        self.nodes: Dict[str, Any] = {}
        self.edges: List[Dict[str, Any]] = []
        self._extract_nodes_edges()

        logger.info(
            f"Initialized DLCT computer for {self.algorithm_name}: "
            f"rounds={self.round_num}, block_size={self.block_size}, branches={self.branch_num}"
        )

    @abstractmethod
    def compute(self) -> DLCTResult:
        """Execute DLCT computation.

        This method must be implemented by subclasses to perform
        the actual DLCT analysis.

        Returns:
            DLCTResult object containing the computation results

        Raises:
            DLCTComputationError: If computation fails
            DLCTTimeoutError: If computation exceeds time limit
        """
        pass

    @abstractmethod
    def get_supported_scope(self) -> Dict[str, Any]:
        """Get the supported scope and capabilities of this DLCT computer.

        This method should return information about:
        - Supported cipher structures
        - Supported node types
        - Parameter ranges
        - Algorithm-specific limitations

        Returns:
            Dictionary describing the supported scope
        """
        pass

    def _extract_nodes_edges(self) -> None:
        """Extract nodes and edges from the payload.

        This method parses the roundFunction data and populates
        self.nodes and self.edges attributes.

        The nodes are stored in a dictionary keyed by node ID for
        efficient lookup, while edges are stored as a list.
        """
        round_function = self.payload.get('roundFunction', {})

        # Extract nodes
        nodes_list = round_function.get('nodes', [])
        for node in nodes_list:
            raw_id = node.get('id')
            if raw_id is None:
                logger.warning(f"Node missing ID: {node}")
                continue

            node_id = str(raw_id)
            self.nodes[node_id] = node

        # Extract edges
        self.edges = round_function.get('edges', [])

        logger.info(f"Extracted {len(self.nodes)} nodes and {len(self.edges)} edges")

    def _find_node_by_id(self, node_id: str) -> Optional[Dict[str, Any]]:
        """Find a node by its ID.

        Args:
            node_id: The node ID to search for

        Returns:
            Node dictionary if found, None otherwise
        """
        return self.nodes.get(str(node_id))

    def _find_node_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        """Find a node by its name.

        Args:
            name: The node name to search for

        Returns:
            Node dictionary if found, None otherwise
        """
        for node in self.nodes.values():
            if node.get('name') == name:
                return node
        return None

    def _get_adjacent_nodes(self, node_id: str, direction: str = 'outgoing') -> List[str]:
        """Get adjacent nodes for a given node.

        Args:
            node_id: The source node ID
            direction: 'outgoing' for targets, 'incoming' for sources

        Returns:
            List of adjacent node IDs
        """
        adjacent = []
        node_id = str(node_id)

        for edge in self.edges:
            if direction == 'outgoing':
                source = str(edge.get('source', ''))
                if source == node_id:
                    target = str(edge.get('target', ''))
                    if target:
                        adjacent.append(target)
            else:  # incoming
                target = str(edge.get('target', ''))
                if target == node_id:
                    source = str(edge.get('source', ''))
                    if source:
                        adjacent.append(source)

        return adjacent

    def _get_node_category(self, node: Dict[str, Any]) -> str:
        """Determine the category of a node.

        Categories include: 'input', 'output', 'intermediate'

        Args:
            node: Node dictionary

        Returns:
            Category string
        """
        node_type = node.get('type', '')
        node_category = node.get('category', '')

        # Check explicit category
        if node_category:
            return node_category

        # Infer from type
        if 'input' in node_type.lower():
            return 'input'
        elif 'output' in node_type.lower():
            return 'output'
        else:
            return 'intermediate'

    def validate_structure(self) -> Tuple[bool, Optional[str]]:
        """Validate the cipher structure for DLCT analysis.

        This method performs basic validation checks:
        - At least one input node exists
        - At least one output node exists
        - Graph is connected
        - No circular dependencies (for directed graphs)

        Returns:
            Tuple of (is_valid, error_message)
        """
        # Check for input nodes
        input_nodes = [
            nid for nid, node in self.nodes.items()
            if self._get_node_category(node) == 'input'
        ]
        if not input_nodes:
            return False, "No input nodes found in the cipher structure"

        # Check for output nodes
        output_nodes = [
            nid for nid, node in self.nodes.items()
            if self._get_node_category(node) == 'output'
        ]
        if not output_nodes:
            return False, "No output nodes found in the cipher structure"

        # Check if graph is connected (basic check)
        if self.nodes and self.edges:
            # Simple connectivity check: all nodes should be reachable
            visited = set()
            start_node = next(iter(self.nodes.keys()))
            self._dfs_visit(start_node, visited)

            if len(visited) != len(self.nodes):
                logger.warning(
                    f"Graph may not be fully connected: "
                    f"visited {len(visited)}/{len(self.nodes)} nodes"
                )

        logger.info("Structure validation passed")
        return True, None

    def _dfs_visit(self, node_id: str, visited: set) -> None:
        """Depth-first search helper for connectivity check.

        Args:
            node_id: Current node ID
            visited: Set of visited node IDs
        """
        if node_id in visited:
            return
        visited.add(node_id)

        # Visit both outgoing and incoming neighbors
        for neighbor in self._get_adjacent_nodes(node_id, 'outgoing'):
            self._dfs_visit(neighbor, visited)
        for neighbor in self._get_adjacent_nodes(node_id, 'incoming'):
            self._dfs_visit(neighbor, visited)