"""DLCT (Dual Linear Constraint Tree) Analysis Module.

This module provides infrastructure for DLCT analysis in cryptanalysis.
DLCT combines differential and linear cryptanalysis techniques for
analyzing cipher structures with dual linear constraints.

Main Components:
    - Exceptions: Custom exception classes for DLCT error handling
    - BaseDLCTComputer: Abstract base class for DLCT computation
    - DLCTResult: Data class for computation results

Example Usage:
    >>> from backend.app.services.dlct import DLCTError, BaseDLCTComputer
    >>> try:
    ...     computer = MyDLCTComputer(payload, config)
    ...     result = computer.compute()
    ... except DLCTError as e:
    ...     print(f"DLCT analysis failed: {e.message}")
"""

# Import all exception classes
from .exceptions import (
    DLCTError,
    DLCTValidationError,
    DLCTComputationError,
    DLCTTimeoutError,
    DLCTUnsupportedStructureError,
    DLCTResourceError,
)

# Import base classes
from .base_dlct_computer import BaseDLCTComputer, DLCTResult

# Import implementations
from .walsh_dlct_computer import WalshDLCTComputer
from .structural_dlct_computer import StructuralDLCTComputer
from .milp_dlct_computer import MILPDLCTComputer

# Import analyzer
from .dlct_analyzer import DLCTAnalyzer

# Define public API
__all__ = [
    # Exceptions
    'DLCTError',
    'DLCTValidationError',
    'DLCTComputationError',
    'DLCTTimeoutError',
    'DLCTUnsupportedStructureError',
    'DLCTResourceError',
    # Base classes
    'BaseDLCTComputer',
    'DLCTResult',
    # Implementations
    'WalshDLCTComputer',
    'StructuralDLCTComputer',
    'MILPDLCTComputer',
    # Analyzer
    'DLCTAnalyzer',
]

# Version info
__version__ = '0.1.0'
__author__ = 'CryptoPlatform Team'