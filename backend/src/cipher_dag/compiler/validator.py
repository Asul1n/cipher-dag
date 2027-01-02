"""Pass 1: 静态拓扑校验器（RFC-01 §1.5）。

实现 5 条统一诊断规则：
- E001_CYCLE           环检测（Kahn 拓扑排序 + 环上节点定位）
- E002_IO_COUNT        PLAIN_IN / PLAIN_OUT 数量严格等于 branch_num 且跨模板一致
- E003_ARITY           算子有效数据入度、未知算子、悬空边检查
- E004_WIDTH_MISMATCH  沿拓扑序推导节点/边位宽，多元算子输入位宽严格相等
- E005_ATTR_RANGE      ROTATE / SBOX / PERMUTE 属性合法性
"""

from __future__ import annotations

import re
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from .ir import CompileDiagnostic, OpKind

# 前端节点类型 -> IR 原语（plain-var 依 mode / 拓扑推断单独处理）
_TYPE_TO_OP: Dict[str, OpKind] = {
    "key-var": OpKind.KEY,
    "constant": OpKind.CONST,
    "xor": OpKind.XOR,
    "modadd": OpKind.MODADD,
    "rotate": OpKind.ROTATE,
    "sbox": OpKind.SBOX,
    "permute": OpKind.PERMUTE,
}

_SOURCE_OPS = (OpKind.PLAIN_IN, OpKind.KEY, OpKind.CONST)
_AUX_OPS = (OpKind.KEY, OpKind.CONST)
_UNARY_OPS = (OpKind.PLAIN_OUT, OpKind.ROTATE, OpKind.SBOX, OpKind.PERMUTE)


def extract_field(obj: Any, field_name: str, default: Any = None) -> Any:
    """兼容 Pydantic v1/v2、dict 与普通对象。"""
    if obj is None:
        return default
    if hasattr(obj, "model_dump"):
        try:
            dumped = obj.model_dump()
        except Exception:  # pragma: no cover - 防御性兜底
            dumped = None
        if isinstance(dumped, dict) and field_name in dumped:
            return dumped.get(field_name, default)
    if hasattr(obj, "dict"):
        try:
            dumped = obj.dict()
        except Exception:  # pragma: no cover
            dumped = None
        if isinstance(dumped, dict) and field_name in dumped:
            return dumped.get(field_name, default)
    if isinstance(obj, dict):
        return obj.get(field_name, default)
    if hasattr(obj, field_name):
        return getattr(obj, field_name)
    return default


def _normalize_props(obj: Any) -> Dict[str, Any]:
    if obj is None:
        return {}
    if isinstance(obj, dict):
        return dict(obj)
    if hasattr(obj, "model_dump"):
        try:
            dumped = obj.model_dump()
            if isinstance(dumped, dict):
                return dumped
        except Exception:  # pragma: no cover
            pass
    if hasattr(obj, "dict"):
        try:
            dumped = obj.dict()
            if isinstance(dumped, dict):
                return dumped
        except Exception:  # pragma: no cover
            pass
    return {}


def _flatten_table(table: Any) -> List[Any]:
    flat: List[Any] = []
    if isinstance(table, (list, tuple)):
        for item in table:
            if isinstance(item, (list, tuple)):
                flat.extend(item)
            else:
                flat.append(item)
    return flat


def _lookup_prop(props: Mapping[str, Any], keys: Sequence[str]) -> Any:
    for key in keys:
        if key in props and props[key] is not None:
            return props[key]
    return None


def _lookup_scoped(props: Mapping[str, Any], cfg: Mapping[str, Any], keys: Sequence[str]) -> Any:
    """先在顶层 props 查找非 None 值，缺失或为 None 时回退到嵌套配置。"""
    value = _lookup_prop(props, keys)
    if value is not None:
        return value
    return _lookup_prop(cfg, keys)


def _nested_sbox_config(props: Mapping[str, Any]) -> Dict[str, Any]:
    cfg = props.get("sboxConfig")
    if cfg is None:
        cfg = props.get("sbox_config")
    return dict(cfg) if isinstance(cfg, dict) else {}


def _coerce_table_int(value: Any) -> Optional[int]:
    """严格解析表项整数：拒绝 bool/float。"""
    if isinstance(value, bool) or isinstance(value, float):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return int(text, 0)
        except ValueError:
            try:
                return int(text, 10)
            except ValueError:
                return None
    return None


def _parse_table_values(table: Any, kind: str) -> Tuple[Optional[List[int]], Optional[str]]:
    if not isinstance(table, (list, tuple)):
        return None, f"{kind} 必须为数组"
    flat = _flatten_table(table)
    values: List[int] = []
    for item in flat:
        parsed = _coerce_table_int(item)
        if parsed is None:
            return None, f"{kind}包含非法元素 {item!r}（必须为整数，拒绝 bool/float）"
        values.append(parsed)
    return values, None


def _resolve_preset_sbox(preset_name: Any) -> Tuple[Optional[List[int]], Optional[str]]:
    try:
        from cipher_dag.services.sbox.presets import SBoxPresets

        resolved = SBoxPresets.get(str(preset_name))
    except Exception:
        try:
            from cipher_dag.services.sbox.presets import SBoxPresets

            resolved = SBoxPresets.get(str(preset_name).lower())
        except Exception as exc:
            return None, f"未知 S-Box 预设 '{preset_name}': {exc}"
    flat = _flatten_table(resolved)
    values: List[int] = []
    for item in flat:
        parsed = _coerce_table_int(item)
        if parsed is None:
            return None, f"S-Box 预设 '{preset_name}' 包含非整数元素"
        values.append(parsed)
    return values, None


_SBOX_TABLE_KEYS = (
    "sbox_table",
    "sboxTable",
    "sbox_content",
    "sboxContent",
    "table",
    "customTable",
    "custom_table",
    "lut",
    "values",
)


def resolve_sbox_table(props: Mapping[str, Any]) -> Tuple[Optional[List[int]], Optional[str]]:
    """解析 S-Box 置换表。返回 (table, error_message)。

    兼容前端 camelCase、库文件 snake_case、`sboxConfig` 嵌套格式与
    ``useExportGraph`` 导出的 ``sbox_content`` 字段。空表视为未提供。
    """
    cfg = _nested_sbox_config(props)
    sbox_type = _lookup_scoped(props, cfg, ("sboxType", "sbox_type"))
    preset_name = _lookup_scoped(props, cfg, ("presetName", "preset_name"))

    table = _lookup_prop(props, _SBOX_TABLE_KEYS)
    if table is not None and not _flatten_table(table):
        table = None
    if table is None:
        table = _lookup_prop(cfg, _SBOX_TABLE_KEYS)
        if table is not None and not _flatten_table(table):
            table = None

    # preset 类型且 presetName 非空：优先解析 preset，不受残留 customTable 影响
    if sbox_type == "preset" and preset_name:
        return _resolve_preset_sbox(preset_name)

    if table is None:
        if preset_name and sbox_type in (None, "", "preset"):
            return _resolve_preset_sbox(preset_name)
        if sbox_type == "preset" and not preset_name:
            return None, "S-Box 节点声明为 preset 但缺少 presetName"

    if table is None:
        return None, "S-Box 节点缺少置换表（table/customTable/presetName/sbox_content）"

    return _parse_table_values(table, "S-Box 置换表")


def resolve_perm_table(props: Mapping[str, Any]) -> Tuple[Optional[List[int]], Optional[str]]:
    """解析比特置换表（表长 = width，且为 0..width-1 双射）。"""
    cfg = props.get("permConfig")
    if cfg is None:
        cfg = props.get("perm_config")
    table = _lookup_prop(props, ("perm_table", "permTable", "table", "permutation", "perm", "map"))
    if table is None and isinstance(cfg, dict):
        table = _lookup_prop(cfg, ("perm_table", "permTable", "table", "permutation", "perm", "map"))
    if table is None:
        return None, "PERMUTE 节点缺少置换表（permTable/perm_table/table）"
    return _parse_table_values(table, "PERMUTE 置换表")


def _raw_nodes(rf: Any) -> List[Any]:
    nodes = extract_field(rf, "nodes", []) or []
    return list(nodes)


def _raw_edges(rf: Any) -> List[Any]:
    edges = extract_field(rf, "edges", []) or []
    return list(edges)


def _node_sort_key(node_id: str, names: Mapping[str, str]) -> Tuple[int, int, str]:
    """与旧 GraphParser 对齐的分支排序：名称中的首个数字优先，否则按 id。"""
    name = names.get(node_id, node_id)
    m = re.search(r"(\d+)", str(name))
    if m:
        return (0, int(m.group(1)), node_id)
    return (1, 0, node_id)


@dataclass(frozen=True)
class ValidatedTemplate:
    template_index: int
    topo_order: Tuple[str, ...]
    node_widths: Dict[str, int]
    edge_widths: Dict[Tuple[str, str], int]
    input_nodes: Tuple[str, ...]
    output_nodes: Tuple[str, ...]
    node_ops: Dict[str, OpKind]
    node_attrs: Dict[str, Tuple[Tuple[str, Any], ...]] = field(default_factory=dict)
    predecessors: Dict[str, Tuple[str, ...]] = field(default_factory=dict)


@dataclass(frozen=True)
class ValidationResult:
    ok: bool
    diagnostics: Tuple[CompileDiagnostic, ...]
    templates: Tuple[ValidatedTemplate, ...]

    @property
    def errors(self) -> Tuple[CompileDiagnostic, ...]:
        return tuple(d for d in self.diagnostics if d.severity == "error")

    @property
    def warnings(self) -> Tuple[CompileDiagnostic, ...]:
        return tuple(d for d in self.diagnostics if d.severity == "warning")

    @property
    def topo_orders(self) -> Tuple[Tuple[str, ...], ...]:
        return tuple(t.topo_order for t in self.templates)

    @property
    def node_widths(self) -> Tuple[Dict[str, int], ...]:
        return tuple(t.node_widths for t in self.templates)

    @property
    def edge_widths(self) -> Tuple[Dict[Tuple[str, str], int], ...]:
        return tuple(t.edge_widths for t in self.templates)

    # 单模板便捷访问
    @property
    def topo_order(self) -> Tuple[str, ...]:
        return self.templates[0].topo_order if self.templates else ()

    @property
    def input_nodes(self) -> Tuple[str, ...]:
        return self.templates[0].input_nodes if self.templates else ()

    @property
    def output_nodes(self) -> Tuple[str, ...]:
        return self.templates[0].output_nodes if self.templates else ()


class GraphValidator:
    """对 CipherRequest / 画布 payload 执行全部编译期静态检查。"""

    def __init__(self, payload: Any):
        self.payload = payload
        self.basic_params = extract_field(payload, "basicParams", {}) or {}
        self.algorithm_name = extract_field(self.basic_params, "algorithmName", "Unknown") or "Unknown"
        self._param_diagnostics: List[CompileDiagnostic] = []
        self.block_size = self._parse_basic_param("blockSize")
        self.branch_num = self._parse_basic_param("branchNum")
        self.round_num = self._parse_basic_param("roundNum")
        self.default_width = (
            self.block_size // self.branch_num if self.branch_num > 0 and self.block_size > 0 else 0
        )
        if self.block_size > 0 and self.branch_num > 0 and self.block_size % self.branch_num != 0:
            self._param_diagnostics.append(
                CompileDiagnostic(
                    severity="error",
                    code="E004_WIDTH_MISMATCH",
                    message=(
                        f"basicParams.blockSize={self.block_size} 不能被 "
                        f"branchNum={self.branch_num} 整除"
                    ),
                )
            )

    def _parse_basic_param(self, name: str) -> int:
        raw = extract_field(self.basic_params, name, None)
        value: Optional[int]
        if raw is None or isinstance(raw, (bool, float)):
            value = None
        elif isinstance(raw, int):
            value = raw
        elif isinstance(raw, str):
            try:
                value = int(raw.strip(), 10)
            except ValueError:
                value = None
        else:
            value = None
        if value is None or value < 1:
            self._param_diagnostics.append(
                CompileDiagnostic(
                    severity="error",
                    code="E002_IO_COUNT",
                    message=f"basicParams.{name} 必须为 >= 1 的整数，实际为 {raw!r}",
                )
            )
            return 0
        return value

    def _validate_schedule(self, diagnostics: List[CompileDiagnostic]) -> None:
        round_functions = extract_field(self.payload, "roundFunctions", None)
        is_last_diff = bool(extract_field(self.payload, "isLastRoundDifferent", False))
        last_round = extract_field(self.payload, "lastRoundFunction", None)

        if round_functions is not None:
            if not isinstance(round_functions, (list, tuple)):
                diagnostics.append(
                    CompileDiagnostic(
                        severity="error",
                        code="E002_IO_COUNT",
                        message="roundFunctions 必须为非空数组",
                    )
                )
            elif len(round_functions) == 0:
                diagnostics.append(
                    CompileDiagnostic(
                        severity="error",
                        code="E002_IO_COUNT",
                        message="roundFunctions 不能为空数组（应提供至少 1 套轮函数模板）",
                    )
                )
            else:
                cycle = extract_field(self.payload, "roundCycle", None)
                if cycle is not None:
                    if not isinstance(cycle, (list, tuple)) or len(cycle) == 0:
                        diagnostics.append(
                            CompileDiagnostic(
                                severity="error",
                                code="E002_IO_COUNT",
                                message="roundCycle 必须为非空整数数组",
                            )
                        )
                    else:
                        for pos, item in enumerate(cycle):
                            if isinstance(item, bool) or not isinstance(item, int):
                                diagnostics.append(
                                    CompileDiagnostic(
                                        severity="error",
                                        code="E002_IO_COUNT",
                                        message=f"roundCycle[{pos}] 必须为整数，实际为 {item!r}",
                                    )
                                )
                                continue
                            if item < 0 or item >= len(round_functions):
                                diagnostics.append(
                                    CompileDiagnostic(
                                        severity="error",
                                        code="E002_IO_COUNT",
                                        message=(
                                            f"roundCycle[{pos}]={item} 越界"
                                            f"（roundFunctions 长度 {len(round_functions)}）"
                                        ),
                                    )
                                )

        if is_last_diff and last_round is None:
            diagnostics.append(
                CompileDiagnostic(
                    severity="error",
                    code="E002_IO_COUNT",
                    message="isLastRoundDifferent=True 时必须提供 lastRoundFunction",
                )
            )

    # ------------------------------------------------------------------ #
    #  模板收集
    # ------------------------------------------------------------------ #
    def _collect_templates(self) -> List[Any]:
        round_functions = extract_field(self.payload, "roundFunctions", None)
        is_last_diff = bool(extract_field(self.payload, "isLastRoundDifferent", False))
        last_round = extract_field(self.payload, "lastRoundFunction", None)
        templates: List[Any] = []
        if isinstance(round_functions, (list, tuple)) and round_functions:
            templates.extend(list(round_functions))
        else:
            rf = extract_field(self.payload, "roundFunction", None)
            if rf is not None:
                templates.append(rf)
        if is_last_diff and last_round is not None:
            templates.append(last_round)
        return templates

    # ------------------------------------------------------------------ #
    #  主入口
    # ------------------------------------------------------------------ #
    def validate(self) -> ValidationResult:
        diagnostics: List[CompileDiagnostic] = []
        diagnostics.extend(self._param_diagnostics)
        self._validate_schedule(diagnostics)
        templates_raw = self._collect_templates()
        if not templates_raw:
            diagnostics.append(
                CompileDiagnostic(
                    severity="error",
                    code="E002_IO_COUNT",
                    message="缺少轮函数图（roundFunction / roundFunctions 均为空）",
                    round_template=0,
                )
            )
            return ValidationResult(ok=False, diagnostics=tuple(diagnostics), templates=())

        validated: List[ValidatedTemplate] = []
        template_widths: List[Tuple[int, ...]] = []

        for t_idx, rf in enumerate(templates_raw):
            tpl, tpl_widths = self._validate_template(t_idx, rf, diagnostics)
            validated.append(tpl)
            template_widths.append(tpl_widths)

        # 跨模板分支位宽一致性
        valid_widths = [w for w in template_widths if w]
        if len(valid_widths) > 1:
            ref = valid_widths[0]
            for idx, widths in enumerate(template_widths):
                if widths and widths != ref:
                    diagnostics.append(
                        CompileDiagnostic(
                            severity="error",
                            code="E004_WIDTH_MISMATCH",
                            message=f"模板 {idx} 输入分支位宽 {list(widths)} 与模板 0 {list(ref)} 不一致",
                            round_template=idx,
                        )
                    )

        # 图内输入位宽必须与 basicParams 推导的字宽一致
        if self.default_width > 0:
            for idx, widths in enumerate(template_widths):
                if widths and any(w != self.default_width for w in widths):
                    diagnostics.append(
                        CompileDiagnostic(
                            severity="error",
                            code="E004_WIDTH_MISMATCH",
                            message=(
                                f"模板 {idx} 输入分支位宽 {list(widths)} 与 "
                                f"blockSize/branchNum={self.default_width} 不一致"
                            ),
                            round_template=idx,
                        )
                    )

        ok = not any(d.severity == "error" for d in diagnostics)
        return ValidationResult(ok=ok, diagnostics=tuple(diagnostics), templates=tuple(validated))

    # ------------------------------------------------------------------ #
    #  单模板校验
    # ------------------------------------------------------------------ #
    def _validate_template(
        self,
        t_idx: int,
        rf: Any,
        diagnostics: List[CompileDiagnostic],
    ) -> Tuple[ValidatedTemplate, Tuple[int, ...]]:
        raw_nodes = _raw_nodes(rf)
        raw_edges = _raw_edges(rf)

        node_order: List[str] = []
        node_names: Dict[str, str] = {}
        node_props: Dict[str, Dict[str, Any]] = {}
        node_types: Dict[str, str] = {}
        name_to_id: Dict[str, str] = {}

        for raw_node in raw_nodes:
            raw_id = extract_field(raw_node, "id", None)
            if raw_id is None:
                continue
            nid = str(raw_id)
            if nid in node_props:
                diagnostics.append(
                    CompileDiagnostic(
                        severity="error",
                        code="E003_ARITY",
                        message=f"模板 {t_idx} 存在重复节点 ID '{nid}'",
                        node_id=nid,
                        round_template=t_idx,
                    )
                )
                continue
            node_order.append(nid)
            name = extract_field(raw_node, "name", nid)
            node_names[nid] = str(name) if name is not None else nid
            node_types[nid] = str(extract_field(raw_node, "type", "") or "")
            node_props[nid] = _normalize_props(extract_field(raw_node, "props", {}) or {})
            name_to_id[node_names[nid]] = nid

        node_set = set(node_order)
        adj: Dict[str, List[str]] = defaultdict(list)
        preds: Dict[str, List[str]] = defaultdict(list)
        in_degree: Dict[str, int] = {nid: 0 for nid in node_order}
        valid_edges: List[Tuple[str, str]] = []
        seen_edge_exact: set[Tuple[str, str, str, str]] = set()
        seen_pair_target_ports: Dict[Tuple[str, str], List[str]] = {}

        for raw_edge in raw_edges:
            src_raw = str(extract_field(raw_edge, "source", "") or "")
            tgt_raw = str(extract_field(raw_edge, "target", "") or "")
            src = src_raw if src_raw in node_set else name_to_id.get(src_raw)
            tgt = tgt_raw if tgt_raw in node_set else name_to_id.get(tgt_raw)
            if src is None or tgt is None:
                diagnostics.append(
                    CompileDiagnostic(
                        severity="error",
                        code="E003_ARITY",
                        message=f"悬空边: '{src_raw}' -> '{tgt_raw}' 引用了不存在的节点",
                        node_id=tgt if tgt in node_set else (src if src in node_set else tgt_raw or None),
                        round_template=t_idx,
                    )
                )
                continue
            if src not in node_set or tgt not in node_set:
                diagnostics.append(
                    CompileDiagnostic(
                        severity="error",
                        code="E003_ARITY",
                        message=f"悬空边: '{src_raw}' -> '{tgt_raw}' 引用了不存在的节点",
                        node_id=tgt_raw or src_raw or None,
                        round_template=t_idx,
                    )
                )
                continue
            sp_raw = extract_field(raw_edge, "sourcePort", None)
            if sp_raw is None:
                sp_raw = extract_field(raw_edge, "source_port", None)
            tp_raw = extract_field(raw_edge, "targetPort", None)
            if tp_raw is None:
                tp_raw = extract_field(raw_edge, "target_port", None)
            sp = "" if sp_raw is None else str(sp_raw)
            tp = "" if tp_raw is None else str(tp_raw)
            exact_key = (src, sp, tgt, tp)
            pair_key = (src, tgt)
            prior_ports = seen_pair_target_ports.get(pair_key, [])
            duplicate = exact_key in seen_edge_exact
            if not duplicate and prior_ports:
                # 仅当每条重复 (src, tgt) 边都显式携带互不相同的 targetPort 时才允许
                duplicate = not (
                    tp != "" and all(p != "" for p in prior_ports) and tp not in prior_ports
                )
            if duplicate:
                diagnostics.append(
                    CompileDiagnostic(
                        severity="error",
                        code="E003_ARITY",
                        message=(
                            f"重复边: '{src_raw}' -> '{tgt_raw}'"
                            f"（sourcePort={sp or '-'}, targetPort={tp or '-'}）"
                        ),
                        node_id=tgt,
                        round_template=t_idx,
                    )
                )
                continue
            seen_edge_exact.add(exact_key)
            seen_pair_target_ports.setdefault(pair_key, []).append(tp)
            adj[src].append(tgt)
            preds[tgt].append(src)
            in_degree[tgt] += 1
            valid_edges.append((src, tgt))

        # ---- 算子类型映射（plain-var 依 mode 或拓扑推断） ---- #
        ops: Dict[str, OpKind] = {}
        for nid in node_order:
            raw_type = node_types[nid]
            if raw_type.startswith("cipher-"):
                raw_type = raw_type[len("cipher-") :]
            node_types[nid] = raw_type
            if raw_type == "plain-var":
                mode = node_props[nid].get("mode")
                if mode == "input":
                    ops[nid] = OpKind.PLAIN_IN
                elif mode == "output":
                    ops[nid] = OpKind.PLAIN_OUT
                elif in_degree.get(nid, 0) == 0:
                    ops[nid] = OpKind.PLAIN_IN
                elif len(adj.get(nid, [])) == 0:
                    ops[nid] = OpKind.PLAIN_OUT
                else:
                    # 中间 plain-var 既非输入也非输出，按 v1 语义视为非法
                    ops[nid] = OpKind.PLAIN_OUT
                    diagnostics.append(
                        CompileDiagnostic(
                            severity="error",
                            code="E003_ARITY",
                            message=f"plain-var 节点 '{nid}' 缺少 mode 且位于图中间（既非源也非汇）",
                            node_id=nid,
                            round_template=t_idx,
                        )
                    )
            elif raw_type in _TYPE_TO_OP:
                ops[nid] = _TYPE_TO_OP[raw_type]
            else:
                diagnostics.append(
                    CompileDiagnostic(
                        severity="error",
                        code="E003_ARITY",
                        message=f"未知算子类型 '{raw_type}'（节点 '{nid}'，v1 仅支持 9 种原语）",
                        node_id=nid,
                        round_template=t_idx,
                    )
                )

        # ---- E001_CYCLE：Kahn 拓扑排序 + Tarjan SCC 定位环上节点 ---- #
        topo_order, cycle_nodes = self._kahn_and_cycle(node_order, adj, in_degree)
        for cid in cycle_nodes:
            diagnostics.append(
                CompileDiagnostic(
                    severity="error",
                    code="E001_CYCLE",
                    message=f"图中存在环，节点 '{cid}' 位于环上",
                    node_id=cid,
                    round_template=t_idx,
                )
            )

        has_cycle = len(topo_order) < len(node_order)

        # ---- E002_IO_COUNT ---- #
        input_nodes_all = [nid for nid in node_order if ops.get(nid) == OpKind.PLAIN_IN]
        output_nodes_all = [nid for nid in node_order if ops.get(nid) == OpKind.PLAIN_OUT]
        if len(input_nodes_all) != self.branch_num:
            diagnostics.append(
                CompileDiagnostic(
                    severity="error",
                    code="E002_IO_COUNT",
                    message=(
                        f"模板 {t_idx} 的 PLAIN_IN 数量为 {len(input_nodes_all)}，"
                        f"必须等于 branchNum={self.branch_num}"
                    ),
                    round_template=t_idx,
                )
            )
        if len(output_nodes_all) != self.branch_num:
            diagnostics.append(
                CompileDiagnostic(
                    severity="error",
                    code="E002_IO_COUNT",
                    message=(
                        f"模板 {t_idx} 的 PLAIN_OUT 数量为 {len(output_nodes_all)}，"
                        f"必须等于 branchNum={self.branch_num}"
                    ),
                    round_template=t_idx,
                )
            )

        input_nodes = tuple(sorted(input_nodes_all, key=lambda nid: _node_sort_key(nid, node_names)))
        output_nodes = tuple(sorted(output_nodes_all, key=lambda nid: _node_sort_key(nid, node_names)))

        # ---- E003_ARITY ---- #
        for nid in node_order:
            op = ops.get(nid)
            if op is None:
                continue  # 未知算子已在上方给出诊断
            node_preds = preds.get(nid, [])
            data_preds = [p for p in node_preds if ops.get(p) not in _AUX_OPS]
            aux_preds = [p for p in node_preds if ops.get(p) in _AUX_OPS]

            if op in _SOURCE_OPS:
                if node_preds:
                    diagnostics.append(
                        CompileDiagnostic(
                            severity="error",
                            code="E003_ARITY",
                            message=f"{op.value} 节点 '{nid}' 不应有输入边（实际 {len(node_preds)} 条）",
                            node_id=nid,
                            round_template=t_idx,
                        )
                    )
            elif op in _UNARY_OPS:
                if len(data_preds) != 1:
                    diagnostics.append(
                        CompileDiagnostic(
                            severity="error",
                            code="E003_ARITY",
                            message=(
                                f"{op.value} 节点 '{nid}' 需要恰好 1 个数据输入，"
                                f"实际 {len(data_preds)} 个"
                            ),
                            node_id=nid,
                            round_template=t_idx,
                        )
                    )
            elif op == OpKind.MODADD:
                if len(data_preds) != 2:
                    diagnostics.append(
                        CompileDiagnostic(
                            severity="error",
                            code="E003_ARITY",
                            message=(
                                f"modadd 节点 '{nid}' 需要恰好 2 个数据输入，"
                                f"实际 {len(data_preds)} 个"
                            ),
                            node_id=nid,
                            round_template=t_idx,
                        )
                    )
            elif op == OpKind.XOR:
                if len(data_preds) >= 2:
                    pass
                elif len(data_preds) == 1 and len(aux_preds) >= 1:
                    pass  # 1 数据输入 + KEY/CONST 辅助输入：合法直通
                else:
                    diagnostics.append(
                        CompileDiagnostic(
                            severity="error",
                            code="E003_ARITY",
                            message=(
                                f"xor 节点 '{nid}' 需要 >=2 个数据输入，或 1 个数据输入 + "
                                f"至少 1 个 KEY/CONST 辅助输入；实际数据输入 {len(data_preds)}、"
                                f"辅助输入 {len(aux_preds)}"
                            ),
                            node_id=nid,
                            round_template=t_idx,
                        )
                    )

        # ---- 显式 bitwidth 严格类型检查 ---- #
        explicit_widths: Dict[str, Optional[int]] = {}
        for nid in node_order:
            props = node_props.get(nid, {})
            bw, invalid = self._parse_explicit_bitwidth(props)
            if invalid:
                diagnostics.append(
                    CompileDiagnostic(
                        severity="error",
                        code="E004_WIDTH_MISMATCH",
                        message=(
                            f"节点 '{nid}' 显式 bitwidth={props.get('bitwidth')!r} 非法，"
                            f"必须为正整数（拒绝 bool/float/<=0）"
                        ),
                        node_id=nid,
                        round_template=t_idx,
                    )
                )
            explicit_widths[nid] = bw

        # ---- E004_WIDTH_MISMATCH（无环时沿拓扑序推导） ---- #
        node_widths: Dict[str, int] = {}
        edge_widths: Dict[Tuple[str, str], int] = {}

        if not has_cycle:
            for nid in topo_order:
                op = ops.get(nid)
                props = node_props.get(nid, {})
                explicit_bw = explicit_widths.get(nid)
                node_preds = preds.get(nid, [])
                data_preds = [p for p in node_preds if ops.get(p) not in _AUX_OPS]

                if op in _SOURCE_OPS:
                    width = explicit_bw if explicit_bw is not None else self.default_width
                    if width <= 0:
                        diagnostics.append(
                            CompileDiagnostic(
                                severity="error",
                                code="E004_WIDTH_MISMATCH",
                                message=f"节点 '{nid}' 无法推导有效位宽（blockSize/branchNum/bitwidth 均无效）",
                                node_id=nid,
                                round_template=t_idx,
                            )
                        )
                        width = 1
                    node_widths[nid] = width
                    continue

                all_pred_widths = [node_widths[p] for p in node_preds if p in node_widths]
                data_pred_widths = [node_widths[p] for p in data_preds if p in node_widths]

                if op in (OpKind.XOR, OpKind.MODADD):
                    width_pool = all_pred_widths
                    if width_pool and len(set(width_pool)) > 1:
                        diagnostics.append(
                            CompileDiagnostic(
                                severity="error",
                                code="E004_WIDTH_MISMATCH",
                                message=(
                                    f"{op.value} 节点 '{nid}' 多输入位宽不一致: "
                                    f"{sorted(set(width_pool))}"
                                ),
                                node_id=nid,
                                round_template=t_idx,
                            )
                        )
                    width = (
                        data_pred_widths[0]
                        if data_pred_widths
                        else (
                            width_pool[0]
                            if width_pool
                            else (explicit_bw if explicit_bw is not None else self.default_width)
                        )
                    )
                else:
                    width = (
                        data_pred_widths[0]
                        if data_pred_widths
                        else (
                            all_pred_widths[0]
                            if all_pred_widths
                            else (explicit_bw if explicit_bw is not None else self.default_width)
                        )
                    )

                if width <= 0:
                    width = explicit_bw if explicit_bw and explicit_bw > 0 else max(self.default_width, 1)

                if explicit_bw is not None and explicit_bw > 0 and op in _UNARY_OPS + (OpKind.XOR, OpKind.MODADD):
                    if explicit_bw != width:
                        diagnostics.append(
                            CompileDiagnostic(
                                severity="error",
                                code="E004_WIDTH_MISMATCH",
                                message=(
                                    f"节点 '{nid}' 显式位宽 {explicit_bw} 与输入推导位宽 {width} 不一致"
                                ),
                                node_id=nid,
                                round_template=t_idx,
                            )
                        )
                node_widths[nid] = width

            for src, tgt in valid_edges:
                if src in node_widths:
                    edge_widths[(src, tgt)] = node_widths[src]
                elif tgt in node_widths:
                    edge_widths[(src, tgt)] = node_widths[tgt]

        # ---- E005_ATTR_RANGE ---- #
        node_attrs: Dict[str, Tuple[Tuple[str, Any], ...]] = {}
        for nid in node_order:
            op = ops.get(nid)
            props = node_props.get(nid, {})
            width = node_widths.get(
                nid,
                explicit_widths.get(nid) or self.default_width,
            )
            if op == OpKind.ROTATE:
                attrs = self._validate_rotate(t_idx, nid, props, width, diagnostics)
                if attrs:
                    node_attrs[nid] = attrs
            elif op == OpKind.SBOX:
                attrs = self._validate_sbox(t_idx, nid, props, width, diagnostics)
                if attrs:
                    node_attrs[nid] = attrs
            elif op == OpKind.PERMUTE:
                attrs = self._validate_permute(t_idx, nid, props, width, diagnostics)
                if attrs:
                    node_attrs[nid] = attrs
            elif op == OpKind.CONST:
                value = props.get("value")
                if value is not None:
                    node_attrs[nid] = (("value", str(value)),)

        # 分支位宽（供跨模板一致性检查）
        branch_widths: Tuple[int, ...] = ()
        if not has_cycle and input_nodes:
            widths = tuple(node_widths.get(nid, 0) for nid in input_nodes)
            if all(w > 0 for w in widths):
                branch_widths = widths

        tpl = ValidatedTemplate(
            template_index=t_idx,
            topo_order=tuple(topo_order),
            node_widths=node_widths,
            edge_widths=edge_widths,
            input_nodes=input_nodes,
            output_nodes=output_nodes,
            node_ops=ops,
            node_attrs=node_attrs,
            predecessors={nid: tuple(preds.get(nid, [])) for nid in node_order},
        )
        return tpl, branch_widths

    # ------------------------------------------------------------------ #
    #  辅助方法
    # ------------------------------------------------------------------ #
    @staticmethod
    def _parse_explicit_bitwidth(props: Mapping[str, Any]) -> Tuple[Optional[int], bool]:
        """返回 (bitwidth, invalid)。非法显式 bitwidth 统一按 E004 处理。"""
        if "bitwidth" not in props or props["bitwidth"] is None:
            return None, False
        raw = props["bitwidth"]
        if isinstance(raw, bool) or not isinstance(raw, int):
            return None, True
        if raw <= 0:
            return None, True
        return raw, False

    @staticmethod
    def _kahn_and_cycle(
        node_order: Sequence[str],
        adj: Mapping[str, Sequence[str]],
        in_degree: Mapping[str, int],
    ) -> Tuple[List[str], List[str]]:
        """Kahn 拓扑排序并返回（拓扑序，环上节点列表）。"""
        local_deg = {nid: int(in_degree.get(nid, 0)) for nid in node_order}
        queue = deque([nid for nid in node_order if local_deg[nid] == 0])
        order: List[str] = []
        while queue:
            u = queue.popleft()
            order.append(u)
            for v in adj.get(u, []):
                local_deg[v] -= 1
                if local_deg[v] == 0:
                    queue.append(v)

        if len(order) == len(node_order):
            return order, []

        remaining = [nid for nid in node_order if nid not in set(order)]
        remaining_set = set(remaining)
        cycle_nodes = GraphValidator._find_cycle_nodes(remaining, remaining_set, adj)
        if not cycle_nodes:
            # 兜底：理论上不会发生；将所有未排序节点视为异常
            cycle_nodes = list(remaining)
        cycle_set = set(cycle_nodes)
        ordered_cycles = [nid for nid in node_order if nid in cycle_set]
        return order, ordered_cycles

    @staticmethod
    def _find_cycle_nodes(
        remaining: Sequence[str],
        remaining_set: set,
        adj: Mapping[str, Sequence[str]],
    ) -> List[str]:
        """Tarjan SCC：返回真正位于环上的节点（SCC 大小 > 1 或自环）。"""
        index_counter = [0]
        indices: Dict[str, int] = {}
        lowlink: Dict[str, int] = {}
        stack: List[str] = []
        on_stack: set = set()
        result: List[str] = []

        def strongconnect(v: str) -> None:
            indices[v] = index_counter[0]
            lowlink[v] = index_counter[0]
            index_counter[0] += 1
            stack.append(v)
            on_stack.add(v)

            for w in adj.get(v, []):
                if w not in remaining_set:
                    continue
                if w not in indices:
                    strongconnect(w)
                    lowlink[v] = min(lowlink[v], lowlink[w])
                elif w in on_stack:
                    lowlink[v] = min(lowlink[v], indices[w])

            if lowlink[v] == indices[v]:
                scc: List[str] = []
                while True:
                    w = stack.pop()
                    on_stack.remove(w)
                    scc.append(w)
                    if w == v:
                        break
                if len(scc) > 1:
                    result.extend(scc)
                elif len(scc) == 1:
                    only = scc[0]
                    if only in adj.get(only, []):
                        result.append(only)

        for nid in remaining:
            if nid not in indices:
                strongconnect(nid)
        return result

    def _validate_rotate(
        self,
        t_idx: int,
        nid: str,
        props: Mapping[str, Any],
        width: int,
        diagnostics: List[CompileDiagnostic],
    ) -> Tuple[Tuple[str, Any], ...]:
        offset_raw = props.get("offset")
        direction = props.get("direction") or "left"
        offset: Optional[int]
        if isinstance(offset_raw, bool) or not isinstance(offset_raw, int):
            offset = None
        else:
            offset = offset_raw

        if offset is None:
            diagnostics.append(
                CompileDiagnostic(
                    severity="error",
                    code="E005_ATTR_RANGE",
                    message=f"rotate 节点 '{nid}' 缺少合法整数 offset",
                    node_id=nid,
                    round_template=t_idx,
                )
            )
        elif width <= 0 or not (0 <= offset < width):
            diagnostics.append(
                CompileDiagnostic(
                    severity="error",
                    code="E005_ATTR_RANGE",
                    message=(
                        f"rotate 节点 '{nid}' 的 offset={offset} 越界，"
                        f"必须满足 0 <= offset < width={width}"
                    ),
                    node_id=nid,
                    round_template=t_idx,
                )
            )
        return (("offset", int(offset) if offset is not None else 0), ("direction", str(direction)))

    def _validate_sbox(
        self,
        t_idx: int,
        nid: str,
        props: Mapping[str, Any],
        width: int,
        diagnostics: List[CompileDiagnostic],
    ) -> Tuple[Tuple[str, Any], ...]:
        if not (2 <= width <= 12):
            diagnostics.append(
                CompileDiagnostic(
                    severity="error",
                    code="E005_ATTR_RANGE",
                    message=(
                        f"sbox 节点 '{nid}' 位宽 width={width} 越界，"
                        f"必须满足 2 <= width <= 12（防超大 S-Box OOM）"
                    ),
                    node_id=nid,
                    round_template=t_idx,
                )
            )
            return ()

        table, err = resolve_sbox_table(props)
        if err is not None or table is None:
            diagnostics.append(
                CompileDiagnostic(
                    severity="error",
                    code="E005_ATTR_RANGE",
                    message=f"sbox 节点 '{nid}': {err}",
                    node_id=nid,
                    round_template=t_idx,
                )
            )
            return ()

        expected = 1 << width
        if len(table) != expected:
            diagnostics.append(
                CompileDiagnostic(
                    severity="error",
                    code="E005_ATTR_RANGE",
                    message=(
                        f"sbox 节点 '{nid}' 表长 {len(table)} 与 width={width} 不符，"
                        f"应为 2^width={expected}"
                    ),
                    node_id=nid,
                    round_template=t_idx,
                )
            )
            return ()

        for idx, val in enumerate(table):
            if not (0 <= val < expected):
                diagnostics.append(
                    CompileDiagnostic(
                        severity="error",
                        code="E005_ATTR_RANGE",
                        message=(
                            f"sbox 节点 '{nid}' 表项 [{idx}]={val} 越界，"
                            f"必须在 0..{expected - 1} 范围内"
                        ),
                        node_id=nid,
                        round_template=t_idx,
                    )
                )
                return ()

        return (("sbox_table", tuple(table)),)

    def _validate_permute(
        self,
        t_idx: int,
        nid: str,
        props: Mapping[str, Any],
        width: int,
        diagnostics: List[CompileDiagnostic],
    ) -> Tuple[Tuple[str, Any], ...]:
        table, err = resolve_perm_table(props)
        if err is not None or table is None:
            diagnostics.append(
                CompileDiagnostic(
                    severity="error",
                    code="E005_ATTR_RANGE",
                    message=f"permute 节点 '{nid}': {err}",
                    node_id=nid,
                    round_template=t_idx,
                )
            )
            return ()

        if len(table) != width:
            diagnostics.append(
                CompileDiagnostic(
                    severity="error",
                    code="E005_ATTR_RANGE",
                    message=(
                        f"permute 节点 '{nid}' 表长 {len(table)} 必须等于 width={width}"
                    ),
                    node_id=nid,
                    round_template=t_idx,
                )
            )
            return ()

        if sorted(table) != list(range(width)):
            diagnostics.append(
                CompileDiagnostic(
                    severity="error",
                    code="E005_ATTR_RANGE",
                    message=(
                        f"permute 节点 '{nid}' 置换表不是 0..{width - 1} 的双射"
                        f"（存在重复、越界或缺失）"
                    ),
                    node_id=nid,
                    round_template=t_idx,
                )
            )
            return ()

        return (("perm_table", tuple(table)),)


def validate_cipher_graph(payload: Any) -> ValidationResult:
    """便捷入口：校验 CipherRequest / 画布 payload。"""
    return GraphValidator(payload).validate()


__all__ = [
    "GraphValidator",
    "ValidatedTemplate",
    "ValidationResult",
    "validate_cipher_graph",
    "extract_field",
    "resolve_sbox_table",
    "resolve_perm_table",
]
