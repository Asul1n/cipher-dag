"""ARX DAG 编译器公共 API。"""

from .ir import (
    BoundaryKind,
    CompileDiagnostic,
    CompileError,
    IRConstraint,
    IRNode,
    IRProgram,
    IRRound,
    IRValue,
    OpKind,
)
from .lowering import (
    BoundaryPass,
    apply_boundaries,
    fixed_bits,
    fixed_value,
    lower_to_ir,
    nonzero_input,
    weight_upper,
)
from .validator import (
    GraphValidator,
    ValidatedTemplate,
    ValidationResult,
    validate_cipher_graph,
)

__all__ = [
    # ir
    "OpKind",
    "CompileDiagnostic",
    "CompileError",
    "IRValue",
    "IRNode",
    "IRRound",
    "BoundaryKind",
    "IRConstraint",
    "IRProgram",
    # validator
    "GraphValidator",
    "ValidationResult",
    "ValidatedTemplate",
    "validate_cipher_graph",
    # lowering / boundary
    "lower_to_ir",
    "apply_boundaries",
    "BoundaryPass",
    "nonzero_input",
    "fixed_value",
    "fixed_bits",
    "weight_upper",
]
