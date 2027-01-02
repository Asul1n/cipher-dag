# backend/app/services/operators/stp/shared/op_common.py
"""stp/linear 算子共享工具：位宽唯一事实源 + 算子别名。"""

from typing import Dict


LINEAR_OP_ALIASES: Dict[str, str] = {
    'add': 'modadd',
    'addition': 'modadd',
    'plus': 'modadd',
}


def canonical_linear_op(node_type: str) -> str:
    """图节点类型 → stp/linear 注册的规范算子名（未知/已规范类型原样返回）。"""
    return LINEAR_OP_ALIASES.get(node_type, node_type)


def resolve_op_width(backend, props, op_type="op", validate=True) -> int:
    """位宽唯一事实源 = 密码字宽 block_size // branch_num。

    validate=True（modadd）：节点 props 的 width/bitwidth 若存在且与字宽不一致 →
    直接报错，拒绝静默按错误位宽生成约束（modadd 今天会被节点 bitwidth 污染）。
    validate=False（rotate/permute）：与现状一致地忽略节点位宽，仅返回字宽
    （前端 rotate 默认 bitwidth:8，严格校验会让目前正常的用户手绘 rotate 变报错）。
    """
    cipher_width = int(backend.config.word_size)
    node_width = props.get('width', props.get('bitwidth'))
    if validate and node_width is not None and int(node_width) != cipher_width:
        raise ValueError(
            f"{op_type} 节点 bitwidth={node_width} 与密码字宽 {cipher_width} "
            f"不一致；模型始终按密码字宽生成，请修正图或去掉节点 bitwidth。")
    return cipher_width
