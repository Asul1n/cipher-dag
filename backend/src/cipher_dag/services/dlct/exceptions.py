"""DLCT analysis exceptions.

This module defines custom exception classes for DLCT (Dual Linear Constraint Tree)
analysis functionality. These exceptions provide specific error handling for various
failure scenarios in DLCT computations.
"""


class DLCTError(Exception):
    """Base exception for all DLCT-related errors.

    This is the parent class for all DLCT-specific exceptions.
    It can be caught to handle any DLCT-related error generically.
    """

    def __init__(self, message: str = "DLCT analysis error occurred"):
        self.message = message
        super().__init__(self.message)


class DLCTValidationError(DLCTError):
    """Raised when input parameters fail validation.

    This exception is raised when:
    - Required parameters are missing
    - Parameters are of invalid type or format
    - Parameter values are out of acceptable range
    - Graph structure is invalid or malformed
    """

    def __init__(self, message: str = "DLCT parameter validation failed"):
        super().__init__(message)


class DLCTComputationError(DLCTError):
    """Raised when a computation fails during execution.

    This exception is raised when:
    - Numerical computation encounters an error
    - Solver fails to find a solution
    - Intermediate calculations produce invalid results
    - Algorithm convergence issues occur
    """

    def __init__(self, message: str = "DLCT computation failed"):
        super().__init__(message)


class DLCTTimeoutError(DLCTError):
    """Raised when computation exceeds the allowed time limit.

    This exception is raised when:
    - Computation time exceeds the configured timeout
    - Solver does not converge within time limit
    - Resource-intensive operations take too long
    """

    def __init__(self, message: str = "DLCT computation timeout exceeded"):
        super().__init__(message)


class DLCTUnsupportedStructureError(DLCTError):
    """Raised when the graph structure is not supported for DLCT analysis.

    This exception is raised when:
    - Graph contains unsupported node types
    - Graph structure violates DLCT assumptions
    - Topology is incompatible with DLCT algorithm
    - Required structural properties are missing
    """

    def __init__(self, message: str = "Unsupported graph structure for DLCT analysis"):
        super().__init__(message)


class DLCTResourceError(DLCTError):
    """Raised when system resources are insufficient.

    This exception is raised when:
    - Memory allocation fails
    - Filesystem resources are unavailable
    - External dependencies are missing
    - System limits are exceeded
    """

    def __init__(self, message: str = "Insufficient resources for DLCT computation"):
        super().__init__(message)