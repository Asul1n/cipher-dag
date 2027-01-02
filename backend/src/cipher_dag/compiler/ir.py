"""不可变、可哈希的 ARX SSA IR 数据结构（RFC-01 §1.6）。

本模块定义编译管线 Pass 1~3 共享的不可变 IR 类型。所有集合字段均使用
``tuple``；嵌套的可变容器（如 S-Box 置换表）在构造时会递归归一化为
``tuple``，从而保证整个 ``IRProgram`` 可被 ``hash()``。
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Literal, Tuple


class OpKind(str, Enum):
    """v1 规范原语清单（与前端节点类型、后端算子集合严格对齐）。"""

    PLAIN_IN = "plain_in"
    PLAIN_OUT = "plain_out"
    KEY = "key"
    CONST = "const"
    XOR = "xor"
    MODADD = "modadd"
    ROTATE = "rotate"
    SBOX = "sbox"
    PERMUTE = "permute"


def _freeze(value: Any) -> Any:
    """递归将可变的 list/dict/set 归一化为可哈希的 tuple。"""
    if isinstance(value, list):
        return tuple(_freeze(v) for v in value)
    if isinstance(value, tuple):
        return tuple(_freeze(v) for v in value)
    if isinstance(value, (set, frozenset)):
        return tuple(sorted((_freeze(v) for v in value), key=repr))
    if isinstance(value, dict):
        return tuple((k, _freeze(v)) for k, v in value.items())
    if isinstance(value, bytearray):
        return bytes(value)
    return value


@dataclass(frozen=True)
class CompileDiagnostic:
    severity: Literal["error", "warning"]
    code: str
    message: str
    node_id: str | None = None
    round_template: int = 0


class CompileError(ValueError):
    """编译失败异常，携带全部结构化诊断信息。"""

    def __init__(self, diagnostics: "CompileDiagnostic | Tuple[CompileDiagnostic, ...] | list[CompileDiagnostic]"):
        if isinstance(diagnostics, CompileDiagnostic):
            diag_tuple: Tuple[CompileDiagnostic, ...] = (diagnostics,)
        else:
            diag_tuple = tuple(diagnostics)
        self.diagnostics: Tuple[CompileDiagnostic, ...] = diag_tuple
        if diag_tuple:
            summary = "; ".join(
                f"[{d.code}]" + (f"({d.node_id})" if d.node_id else "") + f" {d.message}" for d in diag_tuple
            )
        else:
            summary = "编译失败"
        super().__init__(summary)


@dataclass(frozen=True)
class IRValue:
    name: str
    width: int
    round_idx: int
    source_node_id: str
    role: Literal["input", "output", "intermediate", "key", "const"]


@dataclass(frozen=True)
class IRNode:
    id: str
    op: OpKind
    round_idx: int
    inputs: Tuple[IRValue, ...]
    outputs: Tuple[IRValue, ...]
    attrs: Tuple[Tuple[str, Any], ...] = ()
    source_node_id: str = ""

    def __post_init__(self) -> None:
        # 保持 attrs 可哈希：列表 -> tuple，字典 -> 键值元组。
        if not isinstance(self.attrs, tuple):
            object.__setattr__(self, "attrs", tuple(self.attrs))
        normalized = tuple((k, _freeze(v)) for k, v in self.attrs)
        object.__setattr__(self, "attrs", normalized)
        if not isinstance(self.inputs, tuple):
            object.__setattr__(self, "inputs", tuple(self.inputs))
        if not isinstance(self.outputs, tuple):
            object.__setattr__(self, "outputs", tuple(self.outputs))

    def attr(self, key: str, default: Any = None) -> Any:
        for k, v in self.attrs:
            if k == key:
                return v
        return default


@dataclass(frozen=True)
class IRRound:
    round_idx: int
    template_index: int
    inputs: Tuple[IRValue, ...]
    outputs: Tuple[IRValue, ...]
    nodes: Tuple[IRNode, ...]

    def __post_init__(self) -> None:
        for field_name in ("inputs", "outputs", "nodes"):
            value = getattr(self, field_name)
            if not isinstance(value, tuple):
                object.__setattr__(self, field_name, tuple(value))


class BoundaryKind(str, Enum):
    NONZERO_INPUT = "nonzero_input"
    FIXED_VALUE = "fixed_value"
    FIXED_BITS = "fixed_bits"
    WEIGHT_UPPER = "weight_upper"


@dataclass(frozen=True)
class IRConstraint:
    kind: BoundaryKind
    targets: Tuple[IRValue, ...]
    hex_value: str | None = None
    # 不可变 (bit_pos, 0|1) 有序元组
    bit_map: Tuple[Tuple[int, int], ...] = ()
    bound: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.targets, tuple):
            object.__setattr__(self, "targets", tuple(self.targets))
        raw_bit_map = self.bit_map
        if raw_bit_map is None:
            raw_bit_map = ()
        if not isinstance(raw_bit_map, (list, tuple)):
            raise ValueError(f"bit_map 必须为 (pos, val) 序列，实际为 {type(raw_bit_map).__name__}")
        normalized: list[Tuple[int, int]] = []
        seen: dict[int, int] = {}
        for entry in raw_bit_map:
            if not isinstance(entry, (list, tuple)) or len(entry) != 2:
                raise ValueError(f"bit_map 项必须为 (pos, val) 二元组，实际为 {entry!r}")
            pos, val = entry
            if isinstance(pos, bool) or not isinstance(pos, int):
                raise ValueError(f"bit_map 位序号必须为整数，实际为 {pos!r}")
            if isinstance(val, bool) or not isinstance(val, int):
                raise ValueError(f"bit_map 固定位取值必须为整数，实际为 {val!r}")
            if pos < 0:
                raise ValueError(f"bit_map 位序号不能为负: {pos}")
            if val not in (0, 1):
                raise ValueError(f"bit_map 固定位取值必须为 0 或 1，实际为 {val}")
            if pos in seen and seen[pos] != val:
                raise ValueError(f"bit_map 存在冲突重复位: pos={pos} 同时取 {seen[pos]} 与 {val}")
            seen[pos] = val
            normalized.append((pos, val))
        object.__setattr__(self, "bit_map", tuple(normalized))


@dataclass(frozen=True)
class IRProgram:
    algorithm_name: str
    block_size: int
    branch_num: int
    word_width: int
    round_num: int
    rounds: Tuple[IRRound, ...]
    round_links: Tuple[Tuple[IRValue, IRValue], ...]
    constraints: Tuple[IRConstraint, ...]
    # 不可变嵌套元组：(("inputs", ("n1", "n2")), ("outputs", ("n5", "n6")))
    io_map: Tuple[Tuple[str, Tuple[str, ...]], ...]

    def __post_init__(self) -> None:
        for field_name in ("rounds", "round_links", "constraints"):
            value = getattr(self, field_name)
            if not isinstance(value, tuple):
                object.__setattr__(self, field_name, tuple(value))
        if not isinstance(self.io_map, tuple):
            object.__setattr__(self, "io_map", tuple(self.io_map))
        normalized_io = tuple((k, tuple(v)) for k, v in self.io_map)
        object.__setattr__(self, "io_map", normalized_io)
        object.__setattr__(
            self,
            "round_links",
            tuple((a, b) for a, b in self.round_links),
        )

    def io_branches(self, side: str) -> Tuple[str, ...]:
        for key, values in self.io_map:
            if key == side:
                return values
        return ()
