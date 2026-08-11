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
        _validate_arx_config(arx)
        return NormalizedDLCTInput(structure='arx', arx=arx)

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


def _validate_arx_config(arx: Dict) -> None:
    """校验 ARX 配置：变量引用一致性、操作合法性。"""
    ops = arx.get('ops', [])
    inputs = arx.get('inputs', [])
    outputs = arx.get('outputs', [])

    if not ops:
        raise DLCTValidationError("arx 配置缺少 'ops' 操作序列")
    if not inputs or not outputs:
        raise DLCTValidationError("arx 配置需要 'inputs' 和 'outputs' 变量列表")

    produced = set()
    for op in ops:
        op_name = op.get('op')
        if op_name not in ('modadd', 'rotate', 'xor'):
            raise DLCTValidationError(f"不支持的 ARX 操作: {op_name}")

        out_var = op.get('output')
        if not out_var:
            raise DLCTValidationError("ARX 操作缺少 'output' 变量名")

        if op_name == 'rotate':
            if not op.get('input'):
                raise DLCTValidationError("rotate 操作缺少 'input' 变量名")
        else:
            if not op.get('inputs'):
                raise DLCTValidationError(f"{op_name} 操作缺少 'inputs' 变量列表")

        produced.add(out_var)

    for in_var in inputs:
        if in_var in produced:
            raise DLCTValidationError(
                f"输入变量 {in_var} 不应由内部操作产生（ARX 操作需按依赖顺序排列）"
            )
    for out_var in outputs:
        if out_var not in produced:
            raise DLCTValidationError(
                f"输出变量 {out_var} 未由任何操作产生"
            )
