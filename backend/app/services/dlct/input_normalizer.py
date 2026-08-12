"""DLCT 双输入通道归一化。

把「图形输入（roundFunction）」与「结构化参数输入（structuredConfig）」统一为
NormalizedDLCTInput，供各 DLCT 计算机使用。
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional
from loguru import logger

from .exceptions import DLCTValidationError
from .utils.linear_layer import LinearLayerProcessor


@dataclass
class NormalizedDLCTInput:
    """统一后的 DLCT 输入表示。

    Attributes:
        structure: 'sbox' | 'spn' | 'arx' | 'feistel'
        sbox_layer: S盒层（sbox/spn 结构），Dict[node_id -> {input_size, output_size, table, position}]
        linear_layer: 线性层（spn 结构），LinearLayerProcessor 可识别的 dict
        arx: ARX 结构定义（arx 结构）
    """
    structure: str
    sbox_layer: Optional[Dict[str, Dict]] = None
    linear_layer: Optional[Dict] = None
    arx: Optional[Dict] = None


def normalize_structured_config(
    config: Dict,
    basic_params: Dict
) -> NormalizedDLCTInput:
    """把结构化参数输入归一化为 NormalizedDLCTInput。

    Args:
        config: structuredConfig 字典
        basic_params: basicParams 字典（用于位宽信息）

    Returns:
        NormalizedDLCTInput

    Raises:
        DLCTValidationError: 校验失败
    """
    structure = config.get('structure', 'spn')
    valid_structures = ('sbox', 'spn', 'arx', 'feistel')
    if structure not in valid_structures:
        raise DLCTValidationError(
            f"不支持的结构类型: {structure}，支持 {list(valid_structures)}"
        )
    if structure == 'feistel':
        raise DLCTValidationError(
            "Feistel 结构为 P1 功能，暂不支持。可用结构：sbox / spn / arx"
        )

    logger.info(f"Normalizing structured config: structure={structure}")

    if structure in ('sbox', 'spn'):
        sbox_layer = _normalize_sbox_layer(config.get('sboxes'))
        linear_layer = _normalize_linear_layer(config.get('linearLayer'))
        return NormalizedDLCTInput(
            structure=structure,
            sbox_layer=sbox_layer,
            linear_layer=linear_layer,
        )

    if structure == 'arx':
        arx = config.get('arx')
        if arx is None:
            raise DLCTValidationError("arx 结构缺少 'arx' 配置块")
        expanded_arx = _expand_arx_macros(arx)
        _validate_arx_config(expanded_arx)
        return NormalizedDLCTInput(structure='arx', arx=expanded_arx)

    # 理论不可达，防御性分支
    raise DLCTValidationError(f"结构归一化失败: {structure}")


def _normalize_sbox_layer(sboxes: Optional[List[Dict]]) -> Dict[str, Dict]:
    """把 SBoxDef 列表转为 sbox_layer dict。"""
    if not sboxes:
        raise DLCTValidationError("该结构需要至少一个 S盒定义（'sboxes' 字段）")

    sbox_layer = {}
    for idx, sb in enumerate(sboxes):
        input_size = sb.get('inputSize', 4)
        output_size = sb.get('outputSize', 4)
        table = sb.get('table', [])

        expected = 1 << input_size
        if len(table) != expected:
            raise DLCTValidationError(
                f"S-box table length {len(table)} does not match "
                f"2^{input_size}={expected} (index {idx})"
            )
        max_out = (1 << output_size) - 1
        for i, v in enumerate(table):
            if v < 0 or v > max_out:
                raise DLCTValidationError(
                    f"S-box value at index {i} is {v}, exceeds [0, {max_out}]"
                )

        node_id = f"sbox_{idx}"
        sbox_layer[node_id] = {
            'node_id': node_id,
            'input_size': input_size,
            'output_size': output_size,
            'table': table,
            'position': idx,
        }

    return sbox_layer


def _normalize_linear_layer(linear_layer: Optional[Dict]) -> Dict:
    """把 LinearLayerConfig 转为 LinearLayerProcessor 可识别的 dict。"""
    if linear_layer is None:
        return {'type': 'none'}

    layer_type = linear_layer.get('type', 'none')
    if layer_type == 'none':
        return {'type': 'none'}
    if layer_type == 'matrix':
        matrix = linear_layer.get('matrix')
        if matrix is None:
            raise DLCTValidationError("matrix 线性层缺少 'matrix' 字段")
        return {
            'type': LinearLayerProcessor.LAYER_TYPE_MATRIX,
            'matrix': matrix,
            'bitwidth': linear_layer.get('bitwidth', 32),
        }
    if layer_type == 'permutation':
        perm = linear_layer.get('permTable')
        if perm is None:
            raise DLCTValidationError("permutation 线性层缺少 'permTable' 字段")
        return {
            'type': LinearLayerProcessor.LAYER_TYPE_PERMUTATION,
            'perm_table': perm,
            'bitwidth': linear_layer.get('bitwidth', 32),
        }
    if layer_type == 'xor_rotations':
        rotations = linear_layer.get('rotations')
        bitwidth = linear_layer.get('bitwidth', 32)
        if rotations is None or not rotations:
            raise DLCTValidationError("xor_rotations 线性层缺少 'rotations' 字段")
        return {
            'type': LinearLayerProcessor.LAYER_TYPE_XOR_ROTATIONS,
            'rotations': rotations,
            'bitwidth': bitwidth,
        }

    raise DLCTValidationError(f"不支持的线性层类型: {layer_type}")


def graph_to_arx_ops(round_function: Dict, block_size: int = 32) -> Optional[Dict]:
    """把 ARX 图（plain-var 输入/输出 + modadd/rotate/xor 节点）转为 arx 配置。

    供「图形输入」通道使用：用户在编辑器里搭出 ChaCha/SPECK 等 ARX 轮函数图后，
    后端解析成 ARXDLCTComputer 需要的扁平操作序列。

    Args:
        round_function: 轮函数图（nodes + edges）
        block_size: 分组长度（用于推导位宽）

    Returns:
        arx dict（含 bitwidth/inputs/outputs/ops），或 None（图不含 ARX 操作）

    Raises:
        DLCTValidationError: 图结构无法解析为有效的 ARX 操作序列
    """
    nodes = round_function.get('nodes', [])
    edges = round_function.get('edges', [])
    if not nodes:
        return None

    def attrs(n: Dict) -> Dict:
        return n.get('data') or n.get('properties') or {}

    def name_of(n: Dict) -> str:
        return attrs(n).get('name') or str(n.get('id'))

    nodes_by_id = {str(n.get('id')): n for n in nodes}

    input_names = []
    input_bitwidths = []
    output_sources = []   # 喂给输出 plain-var 的源节点 id
    comp_nodes = {}       # 计算节点 id -> node

    for n in nodes:
        ntype = str(n.get('type', '')).lower()
        nid = str(n.get('id'))
        a = attrs(n)
        if ntype == 'plain-var':
            if a.get('mode', 'input') == 'input':
                input_names.append(name_of(n))
                input_bitwidths.append(a.get('bitwidth'))
            else:
                for e in edges:
                    if str(e.get('target')) == nid:
                        output_sources.append(str(e.get('source')))
        elif ntype in ('modadd', 'xor', 'rotate'):
            comp_nodes[nid] = n

    if not comp_nodes:
        return None

    # 位宽：优先取输入节点位宽，否则 block_size // 输入数
    bitwidth = next((int(bw) for bw in input_bitwidths if bw), None)
    if not bitwidth:
        bitwidth = block_size // len(input_names) if input_names else block_size

    # 输出名 = 喂给输出 plain-var 的计算节点名
    output_names = []
    for src_id in output_sources:
        src = nodes_by_id.get(src_id)
        if src is not None:
            output_names.append(name_of(src))

    # 拓扑排序生成 ops
    emitted = set(input_names)
    ordered = []
    remaining = set(comp_nodes.keys())

    while remaining:
        progress = False
        for nid in list(remaining):
            n = comp_nodes[nid]
            ntype = str(n.get('type', '')).lower()
            a = attrs(n)

            # 收集源变量名，检查依赖是否都已就绪
            src_names = []
            ok = True
            for e in edges:
                if str(e.get('target')) == nid:
                    sid = str(e.get('source'))
                    s = nodes_by_id.get(sid)
                    if s is None:
                        continue
                    sn = name_of(s)
                    if sn not in emitted:
                        ok = False
                    src_names.append(sn)
            if not ok:
                continue

            # 生成 op
            out_name = name_of(n)
            if ntype == 'rotate':
                if not src_names:
                    continue
                ordered.append({
                    'op': 'rotate',
                    'input': src_names[0],
                    'output': out_name,
                    'shift': a.get('offset', a.get('shift', 0)),
                    'direction': a.get('direction', 'left'),
                })
            elif ntype == 'modadd':
                if len(src_names) < 2:
                    continue
                ordered.append({
                    'op': 'modadd',
                    'inputs': src_names[:2],
                    'output': out_name,
                })
            elif ntype == 'xor':
                if not src_names:
                    continue
                ordered.append({
                    'op': 'xor',
                    'inputs': src_names,
                    'output': out_name,
                })

            emitted.add(out_name)
            remaining.discard(nid)
            progress = True

        if not progress:
            break  # 依赖无法满足（有环或孤立）

    if not ordered:
        return None

    return {
        'bitwidth': bitwidth,
        'inputs': input_names,
        'outputs': output_names,
        'ops': ordered,
    }


def _expand_arx_macros(arx: Dict) -> Dict:
    """把宏应用展开为扁平操作序列。

    每个应用把宏参数绑定到具体变量、内部临时变量加应用序号防冲突，
    并把宏的 results 通过 copy 操作回写绑定变量（就地更新语义）。

    Args:
        arx: ARX 配置（可能含 macros/applications）

    Returns:
        新的 arx dict（扁平 ops，去掉 macros/applications）

    Raises:
        DLCTValidationError: 宏定义/应用不一致
    """
    macros = arx.get('macros')
    applications = arx.get('applications')

    if not macros and not applications:
        return arx  # 无宏，原样返回

    if macros and not applications:
        raise DLCTValidationError("定义了 macros 但缺少 applications")
    if applications and not macros:
        raise DLCTValidationError("applications 引用了宏，但缺少 macros 定义")

    expanded_ops = list(arx.get('ops', []))  # 直接操作保留在前

    for app_idx, app in enumerate(applications):
        macro_name = app.get('macro')
        if macro_name not in macros:
            raise DLCTValidationError(f"未定义的宏: {macro_name}")

        macro = macros[macro_name]
        params = macro.get('params', [])
        bind = app.get('bind', {})

        missing = [p for p in params if p not in bind]
        if missing:
            raise DLCTValidationError(
                f"宏 {macro_name} 应用缺少参数绑定: {missing}"
            )

        results = macro.get('results', {})

        def map_var(v: str) -> str:
            # 参数替换为绑定变量；内部临时变量加应用序号防冲突
            if v in params:
                return bind[v]
            return f"{v}_{app_idx}"

        # 展开宏操作
        for op in macro.get('ops', []):
            new_op = dict(op)
            if op.get('op') == 'rotate':
                new_op['input'] = map_var(op['input'])
                new_op['output'] = map_var(op['output'])
            else:
                new_op['inputs'] = [map_var(v) for v in op.get('inputs', [])]
                new_op['output'] = map_var(op['output'])
            expanded_ops.append(new_op)

        # 结果回写：copy 最终临时值到绑定变量（就地更新）
        for param, temp in results.items():
            if param not in params:
                raise DLCTValidationError(
                    f"宏 {macro_name} 的 results 含非参数: {param}"
                )
            expanded_ops.append({
                'op': 'copy',
                'input': map_var(temp),
                'output': bind[param],
            })

    new_arx = dict(arx)
    new_arx['ops'] = expanded_ops
    new_arx.pop('macros', None)
    new_arx.pop('applications', None)
    return new_arx


def _validate_arx_config(arx: Dict) -> None:
    """校验 ARX 配置：变量引用一致性、操作合法性（须为已展开的扁平 ops）。"""
    ops = arx.get('ops', [])
    inputs = arx.get('inputs', [])
    outputs = arx.get('outputs', [])

    if not ops:
        raise DLCTValidationError("arx 配置缺少 'ops' 操作序列")
    if not inputs or not outputs:
        raise DLCTValidationError("arx 配置需要 'inputs' 和 'outputs' 变量列表")

    # 依赖顺序检查：每个 op 引用的变量必须已定义（输入或先前 op 的输出）。
    # 允许就地更新（copy 回写输入变量），因此不禁止输入被覆盖。
    known = set(inputs)
    for op in ops:
        op_name = op.get('op')
        if op_name not in ('modadd', 'rotate', 'xor', 'copy'):
            raise DLCTValidationError(f"不支持的 ARX 操作: {op_name}")

        out_var = op.get('output')
        if not out_var:
            raise DLCTValidationError("ARX 操作缺少 'output' 变量名")

        if op_name == 'rotate':
            if not op.get('input'):
                raise DLCTValidationError("rotate 操作缺少 'input' 变量名")
            if op['input'] not in known:
                raise DLCTValidationError(
                    f"rotate 引用了未定义变量: {op['input']}"
                )
        elif op_name == 'copy':
            if not op.get('input'):
                raise DLCTValidationError("copy 操作缺少 'input' 变量名")
            if op['input'] not in known:
                raise DLCTValidationError(
                    f"copy 引用了未定义变量: {op['input']}"
                )
        else:
            if not op.get('inputs'):
                raise DLCTValidationError(f"{op_name} 操作缺少 'inputs' 变量列表")
            for v in op['inputs']:
                if v not in known:
                    raise DLCTValidationError(
                        f"{op_name} 引用了未定义变量: {v}"
                    )

        known.add(out_var)

    for out_var in outputs:
        if out_var not in known:
            raise DLCTValidationError(
                f"输出变量 {out_var} 未由任何操作产生"
            )
