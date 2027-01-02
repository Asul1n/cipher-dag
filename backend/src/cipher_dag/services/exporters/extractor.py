# -*- coding: utf-8 -*-
import re
from pathlib import Path
from typing import Dict, List, Optional, Union
from loguru import logger


def parse_stp_counterexample(
    source: Union[str, Path],
    branch_num: int = 4
) -> Dict[int, Dict[str, Dict[int, str]]]:
    """
    从 STP counterexample 输出中提取每轮各分支的输入/输出差分。

    Parameters
    ----------
    source : str | Path
        STP 输出内容（字符串）或文件路径。
    branch_num : int
        分支数，默认 4。

    Returns
    -------
    dict
        {
            1: {
                'input':  {1: '0x20800000', 2: '0x4ADFE0FF', ...},
                'output': {1: '0x804007F4', 2: '0xFF80008C', ...}
            },
            2: {...},
            ...
        }
    """
    # 读取内容
    if isinstance(source, Path) or (isinstance(source, str) and '\n' not in source and len(source) < 500):
        text = Path(source).read_text(encoding='utf-8')
    else:
        text = source

    # 匹配 ASSERT( var = value ); 或 ASSERT( var := value );
    # 兼容 0x, 0bin, 0hex 前缀
    pattern = re.compile(r'ASSERT\(\s*(\w+)\s*[:=]=\s*(0(?:x|bin|hex)?[0-9A-Fa-f]+)\s*\);')
    matches = pattern.findall(text)

    rounds: Dict[int, Dict[str, Dict[int, str]]] = {}

    # 正则提取 input{branch}_r{round} 和 output{branch}_r{round}
    io_pattern = re.compile(r'^(input|output)(\d+)_r(\d+)$')

    for var_name, value in matches:
        m = io_pattern.match(var_name)
        if not m:
            continue

        io_type = m.group(1)      # 'input' 或 'output'
        branch_idx = int(m.group(2))
        round_idx = int(m.group(3))

        if branch_idx > branch_num:
            continue

        rounds.setdefault(round_idx, {}).setdefault(io_type, {})[branch_idx] = value

    return rounds


def extract_total_weight(stp_output: Union[str, Path]) -> Optional[str]:
    """提取总权重 total_weight"""
    if isinstance(stp_output, Path) or (isinstance(stp_output, str) and '\n' not in stp_output and len(stp_output) < 500):
        text = Path(stp_output).read_text(encoding='utf-8')
    else:
        text = stp_output

    # 兼容 = 和 := 两种格式，以及 0x/0bin/0hex 前缀
    m = re.search(r'ASSERT\(\s*total_weight\s*[:=]=\s*(0(?:x|bin|hex)?[0-9A-Fa-f]+)\s*\);', text)
    return m.group(1) if m else None


def parse_weight_value(weight_str: str) -> int:
    """
    解析权重值字符串，支持 0x, 0hex, 0bin 前缀。

    Parameters
    ----------
    weight_str : str
        权重字符串，如 '0x80', '0hex0080', '0bin10000000'

    Returns
    -------
    int
        权重的整数值
    """
    if weight_str.startswith('0hex'):
        # 0hex 格式：去掉前缀后解析为 16 进制
        return int(weight_str[4:], 16)
    elif weight_str.startswith('0bin'):
        # 0bin 格式：去掉前缀后解析为 2 进制
        return int(weight_str[4:], 2)
    elif weight_str.startswith('0x'):
        # 0x 格式：标准 Python 16 进制
        return int(weight_str, 16)
    else:
        # 无前缀，默认为 16 进制
        return int(weight_str, 16)


def log_differential_trail(
    source: Union[str, Path],
    algorithm_name: str = "Unknown",
    branch_num: int = 4,
    round_num: Optional[int] = None
) -> None:
    """
    解析并打印差分路径到日志。

    Usage
    -----
    >>> log_differential_trail("stp_output.txt", algorithm_name="Ballet", branch_num=4, round_num=5)
    """
    diffs = parse_stp_counterexample(source, branch_num)
    total_weight = extract_total_weight(source)

    logger.info(f"========== {algorithm_name} 差分路径分析 ==========")
    if total_weight:
        try:
            weight_int = parse_weight_value(total_weight)
            logger.info(f"总权重: {total_weight} ({weight_int} 比特)")
        except (ValueError, AttributeError) as e:
            logger.warning(f"无法解析权重值 '{total_weight}': {e}")

    max_round = round_num or max(diffs.keys()) if diffs else 0

    for r in range(1, max_round + 1):
        if r not in diffs:
            logger.warning(f"Round {r}: 无数据")
            continue

        logger.info(f"--- Round {r} ---")
        inp = diffs[r].get('input', {})
        out = diffs[r].get('output', {})

        for b in range(1, branch_num + 1):
            in_val = inp.get(b, 'N/A')
            out_val = out.get(b, 'N/A')
            logger.info(f"  Branch {b}: input={in_val:<12} -> output={out_val}")

    logger.info(f"========== 分析结束 ==========")


def log_linear_trail(
    source: Union[str, Path],
    algorithm_name: str = "Unknown",
    branch_num: int = 4,
    round_num: Optional[int] = None
) -> None:
    """
    解析并打印线性特征到日志。

    Usage
    -----
    >>> log_linear_trail("stp_output.txt", algorithm_name="LEA", branch_num=4, round_num=3)
    """
    masks = parse_stp_counterexample(source, branch_num)
    total_weight = extract_total_weight(source)

    logger.info(f"========== {algorithm_name} 线性特征分析 ==========")
    if total_weight:
        try:
            weight_int = parse_weight_value(total_weight)
            # 线性分析中，权重表示偏差的相关优势（correlation advantage）
            logger.info(f"总权重: {total_weight} (相关优势 2^{weight_int})")
        except (ValueError, AttributeError) as e:
            logger.warning(f"无法解析权重值 '{total_weight}': {e}")

    max_round = round_num or max(masks.keys()) if masks else 0

    for r in range(1, max_round + 1):
        if r not in masks:
            logger.warning(f"Round {r}: 无数据")
            continue

        logger.info(f"--- Round {r} ---")
        inp = masks[r].get('input', {})
        out = masks[r].get('output', {})

        for b in range(1, branch_num + 1):
            in_val = inp.get(b, 'N/A')
            out_val = out.get(b, 'N/A')
            logger.info(f"  Branch {b}: 线性掩码={in_val:<12} -> 输出掩码={out_val}")

    logger.info(f"========== 分析结束 ==========")


# ==================== 使用示例 ====================

if __name__ == "__main__":
    # 示例 1：直接传入文件路径
    log_differential_trail("/home/asuka/CryptoPlatform/backend/app/generated_cvc/Ballet_r5_0804_155807.cvc", algorithm_name="Ballet", branch_num=4, round_num=5)

    # # 示例 2：直接传入 STP 输出的字符串
    # stp_text = """
    # ASSERT( input1_r1 = 0x20800000 );
    # ASSERT( input2_r1 = 0x4ADFE0FF );
    # ASSERT( output1_r1 = 0x804007F4 );
    # ASSERT( output2_r1 = 0xFF80008C );
    # ASSERT( input1_r2 = 0x804007F4 );
    # ASSERT( total_weight = 0x0080 );
    # Invalid.
    # """
    # log_differential_trail(stp_text, algorithm_name="Ballet", branch_num=4, round_num=2)