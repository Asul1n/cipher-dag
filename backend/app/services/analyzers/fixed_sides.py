# backend/app/services/analyzers/fixed_sides.py
"""固定路径的「固定哪端」：解析、注入、校验、枚举去重键。

差分与线性在这里**共用同一份实现**——"固定"就是给某一端每个分支写一句
`ASSERT(var = 0hex<值>)`；两个域的变量命名（`input{b}_r1` / `output{b}_r{round_num}`）、
取图上下文的方式都完全一致（原先两份实现经 difflib 比对逐字符相同，只差日志措辞）。

**为什么放在 analyzers/ 而不是 services/fixed_path/**：后者的 `__init__` 在模块级
导入两个 handler，而 handler 又导入分析器；分析器若从 `fixed_path/` 导入本模块即成
循环导入（实测 `import services.fixed_path` 会连带拉起两个分析器模块）。
"""
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

__all__ = [
    'Side',
    'resolve_fixed_sides',
    'dedupe_side',
    'side_var',
    'normalize_branch_values',
    'FixedSidesMixin',
]


class Side(str, Enum):
    """固定路径的两端。"""

    INPUT = 'input'
    OUTPUT = 'output'


def _present(value: Any) -> bool:
    """该端是否给了值。None / 空列表 / 空串都算没给（`['0x0','0x0']` 仍算给了）。"""
    if value is None:
        return False
    if isinstance(value, (list, tuple)):
        return len(value) > 0
    return str(value).strip() != ''


def resolve_fixed_sides(input_value: Any, output_value: Any, *,
                        kind: str = '差分') -> Tuple[Side, ...]:
    """按"哪端给了值"推出固定端；一端或两端均可，两端都没给 → ValueError。"""
    sides: List[Side] = []
    if _present(input_value):
        sides.append(Side.INPUT)
    if _present(output_value):
        sides.append(Side.OUTPUT)
    if not sides:
        raise ValueError(
            f"固定路径{kind}分析至少需要固定一端：输入或输出（两端都留空无从分析）")
    return tuple(sides)


def dedupe_side(fixed: Tuple[Side, ...]) -> str:
    """枚举去重键 = **自由**的那一端（返回 'input' / 'output'）。

    - 仅固定输入 → 'output'（自由端是输出）
    - 仅固定输出 / 两端全自由（自动搜索）→ 'input'
    两端都固定时不该调用（该情形走 `run_fixed_path` 阻断中间变量）。
    """
    return 'output' if fixed == (Side.INPUT,) else 'input'


def side_var(side: Side, branch: int, round_num: int) -> str:
    """该端第 branch 个分支的 STP 变量名：输入取第 1 轮，输出取最后一轮。"""
    if side is Side.INPUT:
        return f"input{branch}_r1"
    return f"output{branch}_r{round_num}"


def normalize_branch_values(value: Any, width_hex: int, block_size: int) -> List[str]:
    """把某一端的值规范成逐分支十六进制串（不含前缀，长度 = width_hex）。

    - 列表（branch 模式）→ 逐项规范化
    - 字符串（state 模式）→ 去掉 0x/0hex 前缀、补齐到整块宽度后按分支位宽切分
    """
    if isinstance(value, list):
        values = value
    else:
        hex_str = str(value).lower()
        for prefix in ('0x', '0hex'):
            if hex_str.startswith(prefix):
                hex_str = hex_str[len(prefix):]
        total_hex = block_size // 4
        hex_str = hex_str.zfill(total_hex)
        values = [hex_str[i:i + width_hex] for i in range(0, total_hex, width_hex)]

    result: List[str] = []
    for v in values:
        hs = str(v).lower()
        for prefix in ('0x', '0hex'):
            if hs.startswith(prefix):
                hs = hs[len(prefix):]
        result.append(hs.zfill(width_hex))
    return result
