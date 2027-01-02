"""
STP 语法片段生成器。
只负责拼字符串，不感知密码结构，不接触 backend。
"""

def shift(A: str, num: int, word_size: int) -> str:
    if num == 0:
        return A
    return f"({A} << {num})[{word_size - 1}:0]"

def bvxor(a: str, b: str) -> str:
    return f"BVXOR({a}, {b})"

def zero_bin(width: int) -> str:
    return "0bin" + "0" * width

def sbox_index_key(sbox_in: str, sbox_out: str, sbox_bit: int, total_width: int = 8) -> str:
    """
    生成 S[...] 的索引字符串。
    例如：S[0bin0000@in@0bin0000@out]
    """
    pad = "0" * (total_width - sbox_bit)
    return f"0bin{pad}@{sbox_in}@0bin{pad}@{sbox_out}"