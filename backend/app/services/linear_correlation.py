"""线性 trail 的**带符号**相关度计算。

为什么需要这个：线性相关度是带符号的，多条 trail 的总相关必须是
`Σ c_trail`（会相消），而 `Σ |c_trail|` 只是上界——后者会显著高估
（实测 Speck-32 4 轮、(0008,0008)→(5820,4020) 枚举 60 条：Σ|c| = 2^-20.61，
真实相关 Σc = +2^-23.80，差 9.1 倍；见
tests/test_fixed_path_input_only.py::test_linear_reports_signed_sum_and_abs_bound_separately）。
差分侧没这个问题：差分概率是正数之和（Pr[ΔX→ΔY] = Σ Pr[trail]）。

一条 trail 的相关度 = 所有模加三元组相关度之积：
    c_trail = Π modadd_corr(a, b, c)

模加掩码三元组以 `coeff_in1/in2/out_<node>_r{r}` 的形式存在于解里（线性组合的
产物），因此本模块**对任意含 modadd 的图都适用**，无需知道具体密码结构。
"""
import re
from typing import Dict, Optional

_COEFF_RE = re.compile(r"^coeff_(in1|in2|out)_(.+)_r(\d+)$")


def modadd_corr(a: int, b: int, c: int, width: int = 16) -> float:
    """模加线性相关 `a·x ⊕ b·y ⊕ c·(x⊞y)` 的精确值（带符号）。

    进位链 DP。已对 8-bit 全部掩码三元组与暴力枚举比对，0 误差。
    """
    dp = {0: 1}
    for i in range(width):
        ai, bi, ci = (a >> i) & 1, (b >> i) & 1, (c >> i) & 1
        ndp = {0: 0, 1: 0}
        for car_in, s in dp.items():
            for xi in (0, 1):
                for yi in (0, 1):
                    zi = xi ^ yi ^ car_in
                    co = (xi & yi) | (xi & car_in) | (yi & car_in)
                    sign = 1 if (ai * xi + bi * yi + ci * zi) % 2 == 0 else -1
                    ndp[co] += s * sign
        dp = ndp
    return (dp[0] + dp[1]) / (2 ** (2 * width))


def collect_triples(solution: Dict[str, str]):
    """从解里收集所有完整的 modadd 掩码三元组 [(a, b, c), ...]。"""
    groups: Dict[tuple, Dict[str, int]] = {}
    for key, val in solution.items():
        m = _COEFF_RE.match(key)
        if not m:
            continue
        role, tag, rnd = m.group(1), m.group(2), m.group(3)
        try:
            v = int(str(val), 16)
        except (ValueError, TypeError):
            continue
        groups.setdefault((tag, rnd), {})[role] = v
    out = []
    for parts in groups.values():
        if all(k in parts for k in ("in1", "in2", "out")):
            out.append((parts["in1"], parts["in2"], parts["out"]))
    return out


def trail_correlation(solution: Dict[str, str], width: int = 16) -> Optional[float]:
    """一条 trail 的带符号相关度（所有模加三元组相关度之积）。

    解里没有任何 modadd 三元组时返回 None（无从计算，而非恒等 1）。
    """
    triples = collect_triples(solution)
    if not triples:
        return None
    corr = 1.0
    for a, b, c in triples:
        corr *= modadd_corr(a, b, c, width)
    return corr


def aggregate_correlation(solutions, width: int = 16):
    """多条 trail 的带符号聚合。

    返回 (signed_sum, abs_sum, per_trail)：
    - signed_sum：真实相关度 Σ c_trail（可能被中间相消抵消）
    - abs_sum  ：Σ |c_trail|（旧的平台口径，仅作上界参考）
    - per_trail：每条 trail 的带符号相关度（None 表示无法计算）
    """
    signed = 0.0
    abs_sum = 0.0
    per_trail = []
    for sol in solutions:
        c = trail_correlation(sol, width)
        per_trail.append(c)
        if c is None:
            continue
        signed += c
        abs_sum += abs(c)
    return signed, abs_sum, per_trail
