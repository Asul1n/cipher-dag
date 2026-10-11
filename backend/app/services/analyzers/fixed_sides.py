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

from loguru import logger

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


class FixedSidesMixin:
    """把 `_fixed_path` 里给了值的那一端（或两端）固定成断言。**唯一实现**。

    宿主类需提供：`default_width`、`block_size`、`round_num`、`schedule`、`graph_ctx`、
    `_input_idx`、`_output_idx`、`ensure_declaration()`、`backend.constraints`。
    子类可覆盖 `_fixed_noun`（'差分' / '掩码'）以决定日志与报错措辞。
    """

    _fixed_noun = '差分'
    _fixed_path: Optional[Dict[str, Any]] = None

    def set_fixed_path(self, input_mode: str, input_value: Any, output_value: Any) -> None:
        """设置固定路径配置。哪一端给了值就固定哪一端（一端或两端均可）。

        两端都留空 → ValueError（原先的"inputDiff 必填"）。
        """
        sides = resolve_fixed_sides(input_value, output_value, kind=self._fixed_noun)
        self._fixed_path = {
            'input_mode': input_mode,
            'input_value': input_value,
            'output_value': output_value,
            'sides': sides,
        }
        logger.info(
            f"设置固定路径: mode={input_mode}, sides={[s.value for s in sides]}, "
            f"input={input_value}, output={output_value}")

    def _apply_fixed_path_constraints(self) -> None:
        """逐分支固定被选中的那一端（或两端）：一句 `ASSERT(var = 0hex<值>)`。"""
        fp = self._fixed_path
        if not fp:
            return

        round1_ctx = self.graph_ctx[self.schedule[0]]
        last_ctx = self.graph_ctx[self.schedule[self.round_num - 1]]

        # 分支映射：优先用第 1/末轮图 ctx 的分支顺序；空图（合成/旧单测直接注入
        # _input_idx/_output_idx 的场景）回退到旧索引映射，保证语义等价。
        branch_map = {
            Side.INPUT: (round1_ctx['input_nodes']
                         or {idx: nid for nid, idx in self._input_idx.items()}),
            Side.OUTPUT: (last_ctx['output_nodes']
                          or {idx: nid for nid, idx in self._output_idx.items()}),
        }
        value_of = {
            Side.INPUT: fp.get('input_value'),
            Side.OUTPUT: fp.get('output_value'),
        }
        widths = self.default_width // 4
        sides = tuple(fp['sides'])
        word = {Side.INPUT: '输入', Side.OUTPUT: '输出'}

        for side in (Side.INPUT, Side.OUTPUT):
            if side not in sides:
                logger.info(f"未固定{word[side]}{self._fixed_noun} → {word[side]}自由，不注入约束")
                continue

            values = normalize_branch_values(value_of[side], widths, self.block_size)
            targets = branch_map[side]
            if len(values) != len(targets):
                raise ValueError(
                    f"{word[side]}{self._fixed_noun}分支数 {len(values)} 与"
                    f"实际{word[side]}节点数 {len(targets)} 不符")

            for b in range(1, len(targets) + 1):
                var = side_var(side, b, self.round_num)
                self.ensure_declaration(var, self.default_width)
                self.backend.constraints.append(f"ASSERT({var} = 0hex{values[b - 1]});")
                logger.info(f"固定{word[side]}{self._fixed_noun}: {var} = 0hex{values[b - 1]}")
