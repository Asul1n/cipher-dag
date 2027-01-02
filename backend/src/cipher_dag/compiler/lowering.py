"""Pass 2/3: Lowering 与 BoundaryPass（RFC-01 §1.2 / §1.7）。

- ``lower_to_ir``：调用 GraphValidator 后按轮调度展开多轮不可变 SSA IR。
- ``apply_boundaries`` 及构造器：向 IRProgram 注入边界约束，返回新的不可变程序。
"""

from __future__ import annotations

import re
from dataclasses import replace
from typing import Any, Iterable, Mapping, Sequence, Tuple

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
from .validator import GraphValidator, ValidatedTemplate, extract_field


def _sanitize(node_id: str) -> str:
    return re.sub(r"[^0-9A-Za-z_]", "_", str(node_id))


def _resolve_targets(
    targets: "IRProgram | IRValue | Sequence[IRValue]",
    branches: "Sequence[int] | int | None" = None,
) -> Tuple[IRValue, ...]:
    """将 IRProgram / 单个 IRValue / IRValue 序列归一化为目标元组。

    branches 为可与旧命名 ``input{b}_r{r}`` 对齐的 1-based 分支序号。
    """
    if isinstance(targets, IRProgram):
        pool: Tuple[IRValue, ...] = targets.rounds[0].inputs if targets.rounds else ()
    elif isinstance(targets, IRValue):
        pool = (targets,)
    else:
        pool = tuple(targets)

    if branches is None:
        return pool
    branch_list = (branches,) if isinstance(branches, int) else tuple(branches)
    selected: list[IRValue] = []
    for b in branch_list:
        if not (1 <= b <= len(pool)):
            raise ValueError(f"分支序号 {b} 越界（可用范围 1..{len(pool)}）")
        selected.append(pool[b - 1])
    return tuple(selected)


def _require_strict_int(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} 必须为严格整数，实际为 {value!r}")
    return value


def _require_targets(targets: Tuple[IRValue, ...], name: str) -> None:
    if not targets:
        raise ValueError(f"{name} 的 targets 不能为空")
    for target in targets:
        if not isinstance(target, IRValue):
            raise ValueError(f"{name} 的 targets 必须为 IRValue，实际为 {target!r}")
        if _require_strict_int(target.width, "target.width") <= 0:
            raise ValueError(f"{name} 的目标位宽必须为正整数，实际为 {target.width}")


def _normalize_hex_value(hex_value: Any, width: int | None = None) -> str:
    if not isinstance(hex_value, str):
        raise ValueError(f"hex_value 必须为十六进制字符串，实际为 {hex_value!r}")
    raw = hex_value.strip()
    if not raw:
        raise ValueError("hex_value 不能为空")
    lower = raw.lower()
    if lower.startswith("0hex"):
        digits = raw[4:]
    elif lower.startswith("0x"):
        digits = raw[2:]
    else:
        digits = raw
    if not digits:
        raise ValueError(f"hex_value 缺少十六进制数字: {hex_value!r}")
    if not re.fullmatch(r"[0-9a-fA-F]+", digits):
        raise ValueError(f"hex_value 不是合法十六进制: {hex_value!r}")
    normalized = digits.lower()
    if width is not None:
        if width <= 0:
            raise ValueError(f"目标位宽必须为正整数，实际为 {width}")
        value = int(normalized, 16)
        if value >= (1 << width):
            raise ValueError(
                f"hex_value={hex_value!r} 数值超出目标位宽 width={width}（最大 0x{(1 << width) - 1:x}）"
            )
    return normalized


def _normalize_bit_map(
    bit_map: Any,
    width: int | None = None,
) -> Tuple[Tuple[int, int], ...]:
    if not isinstance(bit_map, (list, tuple)):
        raise ValueError(f"bit_map 必须为 (pos, val) 序列，实际为 {type(bit_map).__name__}")
    normalized: list[Tuple[int, int]] = []
    seen: dict[int, int] = {}
    for entry in bit_map:
        if not isinstance(entry, (list, tuple)) or len(entry) != 2:
            raise ValueError(f"bit_map 项必须为 (pos, val) 二元组，实际为 {entry!r}")
        pos_raw, val_raw = entry
        pos = _require_strict_int(pos_raw, "bit_map pos")
        val = _require_strict_int(val_raw, "bit_map val")
        if pos < 0:
            raise ValueError(f"位序号不能为负: {pos}")
        if val not in (0, 1):
            raise ValueError(f"固定位取值必须为 0 或 1，实际为 {val}")
        if width is not None and pos >= width:
            raise ValueError(f"位序号 {pos} 越界，必须满足 0 <= pos < width={width}")
        if pos in seen and seen[pos] != val:
            raise ValueError(f"bit_map 存在冲突重复位: pos={pos} 同时取 {seen[pos]} 与 {val}")
        seen[pos] = val
        normalized.append((pos, val))
    return tuple(normalized)


def nonzero_input(
    targets: "IRProgram | IRValue | Sequence[IRValue]",
    branches: "Sequence[int] | int | None" = None,
) -> IRConstraint:
    """构造 NONZERO_INPUT 约束（输入差分/掩码非零）。"""
    resolved = _resolve_targets(targets, branches)
    _require_targets(resolved, "nonzero_input")
    return IRConstraint(kind=BoundaryKind.NONZERO_INPUT, targets=resolved)


def fixed_value(
    targets: "IRProgram | IRValue | Sequence[IRValue]",
    hex_value: str | None = None,
    branches: "Sequence[int] | int | None" = None,
) -> IRConstraint:
    """构造 FIXED_VALUE 约束（固定整字十六进制值）。"""
    if hex_value is None:
        raise ValueError("fixed_value 必须提供 hex_value")
    resolved = _resolve_targets(targets, branches)
    _require_targets(resolved, "fixed_value")
    normalized = _normalize_hex_value(hex_value)
    # 依据每个目标的实际位宽校验数值不溢出，并保持归一化结果一致
    for target in resolved:
        _normalize_hex_value(hex_value, target.width)
    return IRConstraint(
        kind=BoundaryKind.FIXED_VALUE,
        targets=resolved,
        hex_value=normalized,
    )


def fixed_bits(
    targets: "IRProgram | IRValue | Sequence[IRValue]",
    bit_map: Iterable[Tuple[int, int]],
    branches: "Sequence[int] | int | None" = None,
) -> IRConstraint:
    """构造 FIXED_BITS 约束（仅固定指定位）。"""
    resolved = _resolve_targets(targets, branches)
    _require_targets(resolved, "fixed_bits")
    normalized = _normalize_bit_map(tuple(bit_map))
    for target in resolved:
        _normalize_bit_map(normalized, target.width)
    return IRConstraint(
        kind=BoundaryKind.FIXED_BITS,
        targets=resolved,
        bit_map=normalized,
    )


def weight_upper(
    targets: "IRProgram | IRValue | Sequence[IRValue]",
    bound: int,
    branches: "Sequence[int] | int | None" = None,
) -> IRConstraint:
    """构造 WEIGHT_UPPER 约束（差分/线性 trail 权重上限）。"""
    bound_val = _require_strict_int(bound, "bound")
    if bound_val < 0:
        raise ValueError(f"权重上限不能为负: {bound}")
    resolved = _resolve_targets(targets, branches)
    _require_targets(resolved, "weight_upper")
    return IRConstraint(
        kind=BoundaryKind.WEIGHT_UPPER,
        targets=resolved,
        bound=bound_val,
    )


def _program_values(program: IRProgram) -> set[IRValue]:
    values: set[IRValue] = set()
    for rnd in program.rounds:
        values.update(rnd.inputs)
        values.update(rnd.outputs)
        for node in rnd.nodes:
            values.update(node.inputs)
            values.update(node.outputs)
    for a, b in program.round_links:
        values.add(a)
        values.add(b)
    return values


def _validate_constraint(
    constraint: IRConstraint,
    program_values: set[IRValue],
) -> IRConstraint:
    if not isinstance(constraint, IRConstraint):
        raise ValueError(f"约束必须为 IRConstraint，实际为 {type(constraint).__name__}")
    try:
        kind = BoundaryKind(constraint.kind)
    except ValueError as exc:
        raise ValueError(f"非法约束类型: {constraint.kind!r}") from exc

    targets = tuple(constraint.targets)
    _require_targets(targets, kind.value)
    for target in targets:
        if target not in program_values:
            raise ValueError(f"{kind.value} 的目标 {target.name!r} 不属于当前 IRProgram")

    if kind == BoundaryKind.FIXED_VALUE:
        if constraint.hex_value is None:
            raise ValueError("FIXED_VALUE 约束必须提供 hex_value")
        normalized = _normalize_hex_value(constraint.hex_value)
        for target in targets:
            _normalize_hex_value(normalized, target.width)
        if constraint.hex_value != normalized:
            return replace(constraint, hex_value=normalized)
    elif kind == BoundaryKind.FIXED_BITS:
        for target in targets:
            _normalize_bit_map(constraint.bit_map, target.width)
    elif kind == BoundaryKind.WEIGHT_UPPER:
        if constraint.bound is None:
            raise ValueError("WEIGHT_UPPER 约束必须提供 bound")
        bound = _require_strict_int(constraint.bound, "bound")
        if bound < 0:
            raise ValueError(f"权重上限不能为负: {bound}")
    return constraint


def apply_boundaries(
    program: IRProgram,
    constraints: Sequence[IRConstraint],
) -> IRProgram:
    """注入边界约束，返回新的不可变 IRProgram（原程序保持不变）。"""
    program_values = _program_values(program)
    new_constraints = tuple(
        _validate_constraint(c, program_values) for c in tuple(constraints)
    )
    existing = tuple(
        _validate_constraint(c, program_values) for c in tuple(program.constraints)
    )
    merged = existing + new_constraints
    return replace(program, constraints=merged)


class BoundaryPass:
    """BoundaryPass 便捷包装（面向管线式调用）。"""

    @staticmethod
    def apply(program: IRProgram, constraints: Sequence[IRConstraint]) -> IRProgram:
        return apply_boundaries(program, constraints)

    run = apply
    nonzero_input = staticmethod(nonzero_input)
    fixed_value = staticmethod(fixed_value)
    fixed_bits = staticmethod(fixed_bits)
    weight_upper = staticmethod(weight_upper)


def _schedule_template_index(
    payload: Mapping[str, Any] | Any,
    round_idx: int,
    round_num: int,
) -> int:
    """按轮调度语义返回本轮模板索引（对齐 round_selector / GraphParser）。"""
    round_functions = extract_field(payload, "roundFunctions", None)
    is_last_diff = bool(extract_field(payload, "isLastRoundDifferent", False))
    last_round = extract_field(payload, "lastRoundFunction", None)

    if round_functions:
        funcs = list(round_functions)
        if is_last_diff and round_idx == round_num and last_round is not None:
            return len(funcs)
        cycle_raw = extract_field(payload, "roundCycle", None) or [0]
        cycle = list(cycle_raw)
        if not cycle:
            cycle = [0]
        try:
            idx = int(cycle[(round_idx - 1) % len(cycle)])
        except (TypeError, ValueError) as exc:
            raise CompileError(
                CompileDiagnostic(
                    severity="error",
                    code="E002_IO_COUNT",
                    message=f"roundCycle 存在非法索引: {exc}",
                )
            ) from exc
        if idx < 0 or idx >= len(funcs):
            raise CompileError(
                CompileDiagnostic(
                    severity="error",
                    code="E002_IO_COUNT",
                    message=f"roundCycle 索引 {idx} 越界（roundFunctions 长度 {len(funcs)}）",
                )
            )
        return idx

    if is_last_diff and round_idx == round_num and last_round is not None:
        return 1
    return 0


def _build_round(
    round_idx: int,
    template: ValidatedTemplate,
    word_width: int,
) -> IRRound:
    input_branch = {nid: i + 1 for i, nid in enumerate(template.input_nodes)}
    output_branch = {nid: i + 1 for i, nid in enumerate(template.output_nodes)}

    values: dict[str, IRValue] = {}
    nodes: list[IRNode] = []

    topo_order = template.topo_order
    if not topo_order or len(topo_order) < len(template.node_ops):
        # 正常情况下校验通过后 topo_order 覆盖全部节点
        topo_order = tuple(template.node_ops.keys())

    for nid in topo_order:
        op = template.node_ops[nid]
        width = template.node_widths.get(nid, word_width)
        source_id = nid

        if op == OpKind.PLAIN_IN:
            idx = input_branch.get(nid, 0)
            value = IRValue(
                name=f"input{idx}_r{round_idx}",
                width=width,
                round_idx=round_idx,
                source_node_id=source_id,
                role="input",
            )
        elif op == OpKind.PLAIN_OUT:
            idx = output_branch.get(nid, 0)
            value = IRValue(
                name=f"output{idx}_r{round_idx}",
                width=width,
                round_idx=round_idx,
                source_node_id=source_id,
                role="output",
            )
        elif op == OpKind.KEY:
            value = IRValue(
                name=f"key_{_sanitize(nid)}_r{round_idx}",
                width=width,
                round_idx=round_idx,
                source_node_id=source_id,
                role="key",
            )
        elif op == OpKind.CONST:
            value = IRValue(
                name=f"const_{_sanitize(nid)}_r{round_idx}",
                width=width,
                round_idx=round_idx,
                source_node_id=source_id,
                role="const",
            )
        else:
            value = IRValue(
                name=f"v_{op.value}_{_sanitize(nid)}_r{round_idx}",
                width=width,
                round_idx=round_idx,
                source_node_id=source_id,
                role="intermediate",
            )

        preds = template.predecessors.get(nid, ())
        inputs = tuple(values[p] for p in preds if p in values)
        attrs = template.node_attrs.get(nid, ())

        ir_node = IRNode(
            id=f"r{round_idx}_{nid}",
            op=op,
            round_idx=round_idx,
            inputs=inputs,
            outputs=(value,),
            attrs=attrs,
            source_node_id=source_id,
        )
        nodes.append(ir_node)
        values[nid] = value

    round_inputs = tuple(
        values[nid] for nid in template.input_nodes if nid in values
    )
    round_outputs = tuple(
        values[nid] for nid in template.output_nodes if nid in values
    )
    return IRRound(
        round_idx=round_idx,
        template_index=template.template_index,
        inputs=round_inputs,
        outputs=round_outputs,
        nodes=tuple(nodes),
    )


def lower_to_ir(
    payload: Mapping[str, Any] | Any,
    constraints: Sequence[IRConstraint] = (),
) -> IRProgram:
    """Pass 1+2：校验并展开为不可变 SSA JSON ``IRProgram``。"""
    result = GraphValidator(payload).validate()
    errors = tuple(d for d in result.diagnostics if d.severity == "error")
    if errors:
        raise CompileError(result.diagnostics)
    if not result.templates:
        raise CompileError(
            (
                CompileDiagnostic(
                    severity="error",
                    code="E002_IO_COUNT",
                    message="缺少可编译的轮函数模板",
                ),
            )
        )

    basic = extract_field(payload, "basicParams", {}) or {}
    algorithm_name = str(extract_field(basic, "algorithmName", "Unknown") or "Unknown")
    block_size = int(extract_field(basic, "blockSize", 0) or 0)
    branch_num = int(extract_field(basic, "branchNum", 0) or 0)
    round_num = int(extract_field(basic, "roundNum", 1) or 1)

    if branch_num > 0 and block_size > 0:
        word_width = block_size // branch_num
    else:
        first_tpl = result.templates[0]
        first_input = first_tpl.input_nodes[0] if first_tpl.input_nodes else ""
        word_width = first_tpl.node_widths.get(first_input, 0)

    rounds: list[IRRound] = []
    for r in range(1, round_num + 1):
        t_idx = _schedule_template_index(payload, r, round_num)
        if t_idx < 0 or t_idx >= len(result.templates):
            raise CompileError(
                CompileDiagnostic(
                    severity="error",
                    code="E002_IO_COUNT",
                    message=f"第 {r} 轮模板索引 {t_idx} 越界（共 {len(result.templates)} 套模板）",
                    round_template=t_idx,
                )
            )
        template = result.templates[t_idx]
        rounds.append(_build_round(r, template, word_width))

    round_links: list[Tuple[IRValue, IRValue]] = []
    for i in range(len(rounds) - 1):
        prev_round = rounds[i]
        next_round = rounds[i + 1]
        for branch_i in range(min(len(prev_round.outputs), len(next_round.inputs))):
            round_links.append((prev_round.outputs[branch_i], next_round.inputs[branch_i]))

    first_round = rounds[0]
    last_round = rounds[-1]
    io_map: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
        ("inputs", tuple(v.source_node_id for v in first_round.inputs)),
        ("outputs", tuple(v.source_node_id for v in last_round.outputs)),
    )

    return IRProgram(
        algorithm_name=algorithm_name,
        block_size=block_size,
        branch_num=branch_num,
        word_width=word_width,
        round_num=round_num,
        rounds=tuple(rounds),
        round_links=tuple(round_links),
        constraints=tuple(constraints),
        io_map=io_map,
    )


__all__ = [
    "BoundaryPass",
    "apply_boundaries",
    "fixed_bits",
    "fixed_value",
    "lower_to_ir",
    "nonzero_input",
    "weight_upper",
]
