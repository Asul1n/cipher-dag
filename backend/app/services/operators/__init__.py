from .operator_registry import OperatorRegistry
from . import cvc_ops  # 触发注册
from .stp.stp_diff import linear
from .stp.stp_diff import nonlinear
from .stp.stp_linear import linear  # 触发线性算子注册