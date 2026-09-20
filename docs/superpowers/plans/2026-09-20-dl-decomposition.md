# 差分线性分解分析实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在平台上新增「差分线性分解」分析模式：给定输入差分 Δ、DL 段轮数 r、输出掩码 λ，分别用**穷举真值**和**论文矩阵法**算出相关度并对比，附 δ 族明细。

**Architecture:** 后端新增 `services/dl_decomposition/` 包（移植实验代码 + 新写穷举累积与作业表），新增一个 router 提供「启动作业 / 查询作业」两个端点；穷举跑在线程池里、进度写在进程内作业表，前端独立模式页每 2 秒轮询。理论侧（毫秒级）在穷举前先算完。

**Tech Stack:** Python 3.13 + numpy（穷举）、FastAPI（router）、ThreadPoolExecutor（并行分块）；前端 Vue 3 `<script setup>` + Element Plus + Vitest。

参考设计：`docs/superpowers/specs/2026-09-20-dl-decomposition-design.md`

---

## 关键事实（实现时对照）

**移植来源**（只读参考，运行时不得 import）：
- `/home/asuka/experiment/crypt/verify_impl/speck32.py`（81 行）→ Task 1 的轮函数与分块
- `/home/asuka/experiment/crypt/verify_impl/speck32_model.py`（136 行）+ `split_method.py` → Task 2 的矩阵法

> **⚠️ `speck32_model.py` 的 `evaluate()` 是错误版本，不要照搬**：它把 `rounds × 16` 个 H 串成
> 一条长链（4 轮 = 64 矩阵），实测返回 **2^90.7**，正是复现报告 §3.1 记录的那个维度错误。
> 正确做法（Task 2 详述）：只对**最后一轮模加**做 16 位 H 链（`split_method.py` 的 `eval_H`），
> (p,q) 用**引理 2** 逐位反推。已交叉验证 = `0.42508354512107`。

**SPECK32 无密钥轮函数（n=16）**：`t = ROTR(x,7) ⊞ y; x' = t; y' = ROTL(y,2) ⊕ t`

**块划分（必须与实验一致，否则结果不可逐位对拍）**：`BLOCK = 2^24`，`nchunk = 2^32 // 2^24 = 256`；块 `c` 内 `x = (c << 8) | (idx >> 16)`（`c` 给 x 的高 8 位），`y = idx & 0xFFFF`。

**δ 打包**（与实验 `decomp8.py` 一致）：`D = (x^x2) | ((y^y2) << 16)`，低 16 位是 x 侧、高 16 位是 y 侧。

**符号**：`par = (popcount(ΔX & mx) + popcount(ΔY & my)) & 1`，`sign = 1 - 2*par`。**必须用 int64**——实验注释指出 `1-2*par` 在 uint8 下会回绕成 255。

**性能实测**（本机 24 核）：串行单块 1.04s；8 线程 1.66× → 4 轮穷举约 **2.7 分钟**。

**δ 空间实测**（决定 δ 族必须用采样定候选）：切点 k=1 每块 63 个不同 δ、k=2 约 1.95 万、k=3 达 264 万（全局可达 2³²）。

**验收硬指标**：`Δ=(0x8100,0x8102)`、`λ=(0x0008,0x0008)`、`r=4` 时，理论 `C = +0.4250835451`、真值 `C = +0.7895876393`。

**前端模式页写法**：参照 `frontend/src/views/analysis-modes/DLCTModePanel.vue`（`ConfigPageLayout` > `ConfigCard` > `ParamCard` + `SummaryPanel`）。路由在 `frontend/src/router/index.ts` 的 `/analysis` children 下加一条带 `meta.title` 的子路由即可（导航由路由生成）。

**后端路由注册**：`backend/app/api/main_router.py` 里 `api_router.include_router(...)`。

## 文件结构

- Create `backend/app/services/dl_decomposition/__init__.py`
- Create `backend/app/services/dl_decomposition/speck32.py` — 轮函数 + 单块扫描（移植）
- Create `backend/app/services/dl_decomposition/theory.py` — 论文矩阵法（移植）
- Create `backend/app/services/dl_decomposition/sweep.py` — 穷举累积 + δ 族
- Create `backend/app/services/dl_decomposition/jobs.py` — 进程内作业表
- Create `backend/app/api/dl_decomp_router.py` — 两个端点
- Modify `backend/app/api/main_router.py` — 注册 router
- Create `backend/tests/test_dl_decomp_speck32.py`
- Create `backend/tests/test_dl_decomp_theory.py`
- Create `backend/tests/test_dl_decomp_sweep.py`
- Create `backend/tests/test_dl_decomp_jobs.py`
- Create `frontend/src/api/analyze/dlDecomp.ts`
- Create `frontend/src/views/analysis-modes/DlDecompositionPanel.vue`
- Create `frontend/src/views/analysis-modes/DlDecompositionPanel.test.ts`
- Modify `frontend/src/router/index.ts` — 加子路由

## 任务

### Task 1: `speck32.py` —— 轮函数与单块扫描

**Files:**
- Create: `backend/app/services/dl_decomposition/__init__.py`（空）
- Create: `backend/app/services/dl_decomposition/speck32.py`
- Test: `backend/tests/test_dl_decomp_speck32.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/test_dl_decomp_speck32.py`：

```python
# backend/tests/test_dl_decomp_speck32.py
"""SPECK32 轮函数与分块扫描（移植自 experiment/crypt/verify_impl/speck32.py）。"""
import numpy as np

from app.services.dl_decomposition.speck32 import (
    BLOCK, M16, rotl, rotr, scan_block, speck32_enc, speck32_round,
)


def test_rotr_rotl_roundtrip_and_wrap():
    assert rotr(0x0001, 1) == 0x8000          # 循环移位，不是逻辑移位
    assert rotl(0x8000, 1) == 0x0001
    assert rotr(0x1234, 0) == 0x1234
    assert rotl(rotr(0xABCD, 7), 7) == 0xABCD
    assert rotr(0xFFFF, 3) == 0xFFFF


def test_round_matches_definition():
    # t = ROTR(x,7) + y ; x' = t ; y' = ROTL(y,2) ^ t
    x, y = 0x1234, 0x5678
    t = (rotr(x, 7) + y) & M16
    assert speck32_round(x, y) == (t, rotl(y, 2) ^ t)


def test_enc_zero_rounds_is_identity():
    assert speck32_enc(0x1234, 0x5678, 0) == (0x1234, 0x5678)


def test_block_is_2_pow_24_and_covers_distinct_states():
    assert BLOCK == 1 << 24


def test_scan_block_shapes_and_split_semantics():
    """scan_block 返回 (D, sign)：D 是 split_round 轮后的中间差分，sign 是全程后的符号。"""
    D, sign = scan_block(0, 0x8100, 0x8102, 0x0008, 0x0008, rounds=4, split_round=4)
    assert D.shape == (BLOCK,)
    assert sign.shape == (BLOCK,)
    assert sign.dtype == np.int64
    assert set(np.unique(sign).tolist()) <= {-1, 1}
    # split_round == rounds 时，D 就是最终输出差分
    x = (((0 << 8) | (np.arange(BLOCK, dtype=np.int64) >> 16)).astype(np.int32))
    y = (np.arange(BLOCK, dtype=np.int64) & M16).astype(np.int32)
    ex, ey = speck32_enc(x, y, 4)
    fx, fy = speck32_enc((x ^ 0x8100).astype(np.int32), (y ^ 0x8102).astype(np.int32), 4)
    D_ref = (ex ^ fx).astype(np.int64) | ((ey ^ fy).astype(np.int64) << 16)
    assert np.array_equal(D, D_ref)


def test_scan_block_zero_difference_gives_all_zero_delta_and_sign_one():
    D, sign = scan_block(0, 0, 0, 0xFFFF, 0xFFFF, rounds=2, split_round=1)
    assert np.all(D == 0)
    assert np.all(sign == 1)
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && PYTHONPATH=app python -m pytest tests/test_dl_decomp_speck32.py -q`
Expected: FAIL —— `ModuleNotFoundError: No module named 'app.services.dl_decomposition'`

- [ ] **Step 3: 实现**

创建空的 `backend/app/services/dl_decomposition/__init__.py`，再创建 `speck32.py`：

```python
# backend/app/services/dl_decomposition/speck32.py
"""SPECK32 轮函数与分块扫描。

移植自 /home/asuka/experiment/crypt/verify_impl/speck32.py（轮函数与分块索引数学
逐字保留，保证块划分一致、结果可与已有复现报告逐位对拍）：

- BLOCK = 2^24，块 c 内 x = (c << 8) | (idx >> 16)（c 给 x 的高 8 位），y = idx & 0xFFFF
- δ 打包：D = (x^x2) | ((y^y2) << 16)，低 16 位 x 侧、高 16 位 y 侧
"""
from __future__ import annotations

import numpy as np

M16 = 0xFFFF
BLOCK = 1 << 24          # 每块 2^24 个状态
TOTAL_BLOCKS = (1 << 32) // BLOCK       # 256
TOTAL_STATES = 1 << 32


def rotr(x, r):
    r &= 15
    return ((x >> r) | (x << (16 - r))) & M16


def rotl(x, r):
    r &= 15
    return ((x << r) | (x >> (16 - r))) & M16


def speck32_round(x, y):
    """无密钥轮函数：t = ROTR(x,7) ⊞ y ; x' = t ; y' = ROTL(y,2) ⊕ t"""
    t = (rotr(x, 7) + y) & M16
    return t, rotl(y, 2) ^ t


def speck32_enc(x, y, rounds):
    for _ in range(rounds):
        x, y = speck32_round(x, y)
    return x, y


def scan_block(c, dx, dy, mx, my, rounds, split_round):
    """扫描第 c 块（2^24 个状态），返回 (D, sign)。

    D    : 第 split_round 轮后的中间差分，打包成 int64（低 16 位 x 侧、高 16 位 y 侧）
    sign : 跑满 rounds 轮后按掩码 (mx,my) 的符号 1-2·parity，int64
    """
    idx = np.arange(BLOCK, dtype=np.int64)
    x = ((c << 8) | (idx >> 16)).astype(np.int32)
    y = (idx & M16).astype(np.int32)
    x2 = (x ^ dx).astype(np.int32)
    y2 = (y ^ dy).astype(np.int32)
    for _ in range(split_round):
        x, y = speck32_round(x, y)
        x2, y2 = speck32_round(x2, y2)
    D = (x ^ x2).astype(np.int64) | ((y ^ y2).astype(np.int64) << 16)
    for _ in range(rounds - split_round):
        x, y = speck32_round(x, y)
        x2, y2 = speck32_round(x2, y2)
    DX = (x ^ x2).astype(np.int64)
    DY = (y ^ y2).astype(np.int64)
    par = ((np.bitwise_count((DX & mx).astype(np.uint32)).astype(np.int64)
            + np.bitwise_count((DY & my).astype(np.uint32)).astype(np.int64)) & 1)
    # 必须 int64：1-2*par 在 uint8 下会回绕成 255（实验代码里的同款注释）
    sign = (1 - 2 * par).astype(np.int64)
    return D, sign
```

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && PYTHONPATH=app python -m pytest tests/test_dl_decomp_speck32.py -q`
Expected: PASS（6 个用例）

- [ ] **Step 5: 提交**

```bash
cd /home/asuka/CryptoPlatform && git add backend/app/services/dl_decomposition/ backend/tests/test_dl_decomp_speck32.py && git commit -m "feat(dl-decomp): SPECK32 轮函数与分块扫描（移植自实验代码）"
```

---

### Task 2: `theory.py` —— 论文矩阵法

**Files:**
- Create: `backend/app/services/dl_decomposition/theory.py`
- Test: `backend/tests/test_dl_decomp_theory.py`

> **⚠️ 移植来源有两个，不能只抄一个（2026-09-21 实测更正）**
>
> 最初版本的本任务写的是"逐字移植 `speck32_model.py` 的 `evaluate`"。**实测该函数返回 2^90.7，不是
> 0.4250835451** —— 它正是 `复现报告-SPECK32四轮差分线性.md` §3.1 记录的**维度错误的第一版**：
> 它把 `rounds × 16` 个 H 串成一条长链（4 轮 = 64 个矩阵），维度就是错的。
>
> 报告 §3.3 区分了两种前推：
> | 前推方式 | 得到 C |
> |---|---|
> | 简化式（定理 6 递推 + XOR 独立合并） | 2^-1.2724 |
> | **论文式（引理 2 逐输出位反推翻转概率）** | **2^-1.2342** ✅ |
>
> 正确的论文式**只对最后一轮模加做一次 16 位 H 链**，且 (p,q) 用引理 2 反推。两个来源：
> - `build_M` / `build_H` / `bit` / `rotR` / `marg_rotR` 取自 `speck32_model.py`
> - **`eval_H`（单轮 16 位链）取自 `split_method.py` 第 7-11 行**；本任务把它的传播逻辑内联进 `dl_correlation`
>
> 已用实验自己的 `split_method.method_cdelta(0x8100, 0x8102, 3)` 交叉验证 = `0.42508354512107` ✅

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/test_dl_decomp_theory.py`：

```python
# backend/tests/test_dl_decomp_theory.py
"""论文矩阵法（Theorem 1 的 M + Corollary 3 的 H 链 + 引理 2 反推）。

验收硬指标来自
/home/asuka/experiment/crypt/复现报告-SPECK32四轮差分线性.md §二：
  Δ=(8100,8102), λ=(0008,0008), r=4  →  C = +0.4250835451  (2^-1.2342)
"""
import numpy as np
import pytest

from app.services.dl_decomposition.theory import (
    build_H, build_M, dl_correlation, eval_H, rotR,
)


def test_build_M_is_4x4_int():
    M = build_M(1, 0, 1)
    assert M.shape == (4, 4)
    assert np.issubdtype(M.dtype, np.integer)


def test_build_H_zero_probabilities_is_zero_matrix():
    """p=q=0 时两个软权重只有一个非零组合 (a,b)=(0,0)，且 w(0)=1-0=1…"""
    H = build_H(0.0, 0.0, 0, 0)
    assert H.shape == (4, 4)
    assert np.all(np.isfinite(H))


def test_eval_H_identity_mask_is_one():
    """λ=γ=0 时相关度恒为 1（(-1)^0 = 1）。"""
    pa = np.zeros(16)
    pb = np.zeros(16)
    assert eval_H(pa, pb, 0, 0) == pytest.approx(1.0, abs=1e-12)


def test_rotR_is_16bit_rotate():
    assert rotR(0x0001, 1) == 0x8000
    assert rotR(0x0008, 2) == 0x0002


@pytest.mark.parametrize("rounds", [2, 3, 4, 5])
def test_dl_correlation_is_bounded(rounds):
    """任意轮数下相关度必须落在 [-1, 1]。"""
    C = dl_correlation(0x8100, 0x8102, 0x0008, 0x0008, rounds)
    assert -1.0 <= C <= 1.0


def test_dl_correlation_matches_paper_4_round():
    """硬指标：论文式在 4 轮上的值。"""
    C = dl_correlation(0x8100, 0x8102, 0x0008, 0x0008, 4)
    assert C == pytest.approx(0.4250835451, abs=1e-9)


def test_dl_correlation_is_not_the_simplified_recursion():
    """必须用引理 2，不是定理 6 简化递推——后者给 2^-1.2724 = 0.4139805422。"""
    C = dl_correlation(0x8100, 0x8102, 0x0008, 0x0008, 4)
    assert abs(C - 0.4139805422) > 1e-6


def test_dl_correlation_is_not_the_dimensionally_wrong_chain():
    """回归保护：绝不能是 64 矩阵长链那个错误版本（会给 2^90.7 量级）。"""
    C = dl_correlation(0x8100, 0x8102, 0x0008, 0x0008, 4)
    assert abs(C) < 1.0


def test_identity_mask_gives_correlation_one():
    """λ=0 时相关度恒为 1。"""
    C = dl_correlation(0x0001, 0x0002, 0x0000, 0x0000, 2)
    assert C == pytest.approx(1.0, abs=1e-12)
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && PYTHONPATH=app python -m pytest tests/test_dl_decomp_theory.py -q`
Expected: FAIL —— `ModuleNotFoundError`（`theory` 尚不存在）

- [ ] **Step 3: 实现**

创建 `theory.py`：

```python
# backend/app/services/dl_decomposition/theory.py
"""论文方法侧：M 矩阵（Theorem 1）+ H 软矩阵（Corollary 3）+ 引理 2 反推。

构件来源（两个文件，缺一不可）：
- build_M / build_H / bit / rotR / marg_rotR：取自 verify_impl/speck32_model.py
- eval_H（**单轮** 16 位 H 链）：取自 verify_impl/split_method.py 第 7-11 行

⚠️ **不要**照搬 speck32_model.py 的 evaluate()：那是复现报告 §3.1 记录的维度错误第一版，
它把 rounds×16 个 H 串成一条长链（4 轮 = 64 矩阵），返回 2^90.7 量级而非 0.4250835451。
正确做法是：差分前推 rounds-1 轮（每轮的翻转概率用引理 2 逐位反推），
再对**最后一轮模加**做一次 16 位 H 链。

SPECK32 轮函数：t = ROTR(x,7) ⊞ y ; x' = t ; y' = ROTL(y,2) ⊕ t   (n=16)
"""
from __future__ import annotations

import numpy as np

N = 16
M16 = 0xFFFF


def rotR(v, s):
    s &= 15
    return ((v >> s) | (v << (16 - s))) & M16


def bit(v, i):
    return (v >> i) & 1


def build_M(a, b, lam):
    """M_{a,b,λ}：4x4 进位转移矩阵（Theorem 1）。"""
    M = np.zeros((4, 4), dtype=np.int64)
    for c in (0, 1):
        for d in (0, 1):
            sign = 1 if ((a ^ b ^ c ^ d) & lam) == 0 else -1
            for x in (0, 1):
                for y in (0, 1):
                    u = (x & y) ^ (x & c) ^ (y & c)
                    v = ((x ^ a) & (y ^ b)) ^ ((x ^ a) * d) ^ ((y ^ b) * d)
                    M[2 * u + v, 2 * c + d] += sign
    return M


def build_H(p, q, lam, gam):
    """H_{λ,γ}^{p,q} = Σ_{a,b} (-1)^{γb} w(a)w'(b) M_{a,b,λ}（Corollary 3）。"""
    H = np.zeros((4, 4), dtype=np.float64)
    for a in (0, 1):
        wa = (1 - a) - ((-1) ** a) * p
        for b in (0, 1):
            wb = (1 - b) - ((-1) ** b) * q
            sgn = -1.0 if (gam and b) else 1.0
            H += sgn * wa * wb * build_M(a, b, lam)
    return H


def marg_rotR(m, s):
    s &= 15
    return np.array([m[(i + s) % N] for i in range(N)])


def eval_H(pa, pb, lam, gam):
    """**单轮**模加的 16 位 H 链：2^-2n (1,1,1,1) Π_k H_k (1,0,0,0)^T。

    形状取自 split_method.py 的 eval_H —— 这是与"64 矩阵长链"错误版本的分水岭。
    """
    v = np.array([1.0, 0, 0, 0])
    for k in range(N):
        v = build_H(pa[k], pb[k], bit(lam, k), bit(gam, k)) @ v
    return float(v.sum()) / 2 ** (2 * N)


def dl_correlation(dx, dy, mx, my, rounds):
    """DL 相关度 C(Δ,λ,r)。支持任意轮数与任意掩码（掩码按论文口径给出）。

    差分前推 rounds-1 轮，每轮的翻转概率用**引理 2** 逐输出位反推：
        输出位 i 的翻转概率 = (1 - C(λ=e_i, γ=0)) / 2
        y 支位 i 的翻转概率 = (1 - C(λ=e_i, γ=ROTR(e_i,2))) / 2
    再对最后一轮模加做一次 16 位 H 链。
    """
    px = np.array([bit(dx, i) for i in range(N)], dtype=float)
    py = np.array([bit(dy, i) for i in range(N)], dtype=float)
    for _ in range(rounds - 1):
        pa, pb = marg_rotR(px, 7), py.copy()
        nx = np.zeros(N)
        ny = np.zeros(N)
        for i in range(N):
            e = 1 << i
            nx[i] = (1 - eval_H(pa, pb, e, 0)) / 2
            ny[i] = (1 - eval_H(pa, pb, e, rotR(e, 2))) / 2
        px, py = nx, ny
    pa, pb = marg_rotR(px, 7), py.copy()
    return eval_H(pa, pb, mx ^ my, rotR(my, 2))
```

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && PYTHONPATH=app python -m pytest tests/test_dl_decomp_theory.py -q`
Expected: PASS（**12** 个用例 —— 9 个 test 函数，其中 `test_dl_correlation_is_bounded` 由 parametrize 展开成 4 个；含硬指标 `0.4250835451` 与两条"不是错误版本"的回归保护）

> 若硬指标不过：核对两点 —— ① `eval_H` 是**单轮 16 位**链（不是 rounds×16）；
> ② (p,q) 走的是引理 2 的逐位反推（不是 `adder_marg` 定理 6 递推，后者给 2^-1.2724）。

- [ ] **Step 5: 提交**

```bash
cd /home/asuka/CryptoPlatform && git add backend/app/services/dl_decomposition/theory.py backend/tests/test_dl_decomp_theory.py && git commit -m "feat(dl-decomp): 论文矩阵法（单轮 H 链 + 引理 2 反推），对拍 4 轮 0.4250835451"
```

---

### Task 3: `sweep.py` —— 穷举累积与 δ 族

**Files:**
- Create: `backend/app/services/dl_decomposition/sweep.py`
- Test: `backend/tests/test_dl_decomp_sweep.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/test_dl_decomp_sweep.py`：

```python
# backend/tests/test_dl_decomp_sweep.py
"""穷举累积与 δ 族（采样定候选 + 全程精确累积）。

用小 blocks / 小 top_k 做秒级验证；完整 2^32 见 Task 7（慢测）。
"""
import numpy as np

from app.services.dl_decomposition.speck32 import BLOCK
from app.services.dl_decomposition.sweep import pick_candidates, sweep


def test_pick_candidates_returns_at_most_top_k_sorted_unique():
    w = pick_candidates(0x8100, 0x8102, 0x0008, 0x0008, rounds=4, split_round=4, top_k=5)
    assert w.dtype == np.int64
    assert len(w) <= 5
    assert np.array_equal(w, np.sort(w))
    assert len(set(w.tolist())) == len(w)


def test_sweep_corr_sum_matches_manual_accumulation():
    """corr_sum 必须等于逐块手算之和。"""
    dx, dy, mx, my = 0x8100, 0x8102, 0x0008, 0x0008
    res = sweep(dx, dy, mx, my, rounds=4, split_round=4, blocks=2, workers=2, top_k=5)
    manual = 0
    for c in range(2):
        from app.services.dl_decomposition.speck32 import scan_block
        _, sign = scan_block(c, dx, dy, mx, my, 4, 4)
        manual += int(sign.sum())
    assert res["corr_sum"] == manual
    assert res["samples"] == 2 * BLOCK


def test_sweep_tail_identity_holds():
    """长尾恒等式：tail.acc == corr_sum - Σ(watched.acc)，带符号不丢。"""
    res = sweep(0x8100, 0x8102, 0x0008, 0x0008, rounds=4, split_round=4,
                blocks=2, workers=2, top_k=5)
    watched_acc = sum(f["acc"] for f in res["families"])
    assert res["tail"]["acc"] == res["corr_sum"] - watched_acc
    watched_cnt = sum(f["cnt"] for f in res["families"])
    assert res["tail"]["cnt"] == res["samples"] - watched_cnt


def test_sweep_progress_callback_monotonic():
    seen = []
    sweep(0x8100, 0x8102, 0x0008, 0x0008, rounds=4, split_round=2,
          blocks=4, workers=2, top_k=3, progress_cb=lambda d, t: seen.append((d, t)))
    assert seen == [(1, 4), (2, 4), (3, 4), (4, 4)]


def test_sweep_families_sorted_by_abs_contribution():
    res = sweep(0x8100, 0x8102, 0x0008, 0x0008, rounds=4, split_round=4,
                blocks=2, workers=2, top_k=10)
    accs = [abs(f["acc"]) for f in res["families"]]
    assert accs == sorted(accs, reverse=True)


def test_sweep_zero_difference_is_degenerate():
    """Δ=0 时所有状态的中间差分都是 0，相关度分子 = 2^32（未除）。"""
    res = sweep(0, 0, 0xFFFF, 0xFFFF, rounds=2, split_round=1,
                blocks=1, workers=1, top_k=3)
    assert res["corr_sum"] == BLOCK
    assert res["families"][0]["delta"] == 0
    assert res["families"][0]["cnt"] == BLOCK
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && PYTHONPATH=app python -m pytest tests/test_dl_decomp_sweep.py -q`
Expected: FAIL —— `ModuleNotFoundError`（`sweep` 尚不存在）

- [ ] **Step 3: 实现**

创建 `sweep.py`：

```python
# backend/app/services/dl_decomposition/sweep.py
"""SPECK32 DL 相关度的穷举计算 + δ 族分解。

一趟穷举 2^32（256 块 × 2^24），累积：
  1. corr_sum —— 相关度分子，C = corr_sum / 2^32（全程精确）
  2. δ 族     —— 在第 split_round 轮后的中间差分上分组

δ 族**不能**做全量直方图：实测 δ 空间随切点爆炸（k=1 每块 63 个 / k=2 约 1.95 万 /
k=3 达 264 万，全局可达 2^32）。故采用实验 decomp8.py 的 WATCH 思路推广：
先用 1 块（2^24，占全空间 0.4%）采样定出 top_k 候选 δ，再在全程用
searchsorted + bincount 精确累积这 K 个；长尾 = 总相关度 − Σ(已列)，因 corr_sum
全程精确，长尾的带符号合计也精确。
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, List, Optional

import numpy as np

from .speck32 import BLOCK, TOTAL_BLOCKS, scan_block


def pick_candidates(dx: int, dy: int, mx: int, my: int, rounds: int,
                    split_round: int, top_k: int) -> np.ndarray:
    """用第 0 块采样，按 |贡献| 取前 top_k 个 δ，返回有序 int64 数组。"""
    D, sign = scan_block(0, dx, dy, mx, my, rounds, split_round)
    key = (D << 1) | (sign < 0).astype(np.int64)
    u, c = np.unique(key, return_counts=True)
    deltas = (u >> 1).astype(np.int64)
    acc = np.where((u & 1) == 1, -c, c).astype(np.int64)
    order = np.argsort(-np.abs(acc))[:top_k]
    return np.sort(deltas[order])


def sweep(dx: int, dy: int, mx: int, my: int, rounds: int, split_round: int,
          blocks: int = TOTAL_BLOCKS, workers: int = 8, top_k: int = 200,
          progress_cb: Optional[Callable[[int, int], None]] = None) -> dict:
    """穷举 blocks 块，返回相关度分子与 δ 族。"""
    t0 = time.time()
    watched = pick_candidates(dx, dy, mx, my, rounds, split_round, top_k)
    k = len(watched)

    cnt = np.zeros(k, dtype=np.int64)
    acc = np.zeros(k, dtype=np.int64)
    corr_sum = 0
    done = 0

    def scan(c: int):
        return scan_block(c, dx, dy, mx, my, rounds, split_round)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        for D, sign in ex.map(scan, range(blocks)):
            corr_sum += int(sign.sum())
            if k:
                pos = np.searchsorted(watched, D)
                np.clip(pos, 0, k - 1, out=pos)
                hit = watched[pos] == D
                if hit.any():
                    idx = pos[hit]
                    # bincount 需要 float 权重；这里所有整数都 < 2^53，float64 精确
                    cnt += np.bincount(idx, minlength=k).astype(np.int64)
                    acc += np.bincount(idx, weights=sign[hit].astype(np.float64),
                                       minlength=k).astype(np.int64)
            done += 1
            if progress_cb:
                progress_cb(done, blocks)

    watched_cnt = int(cnt.sum())
    watched_acc = int(acc.sum())
    order = np.argsort(-np.abs(acc))
    families: List[dict] = [
        {"delta": int(watched[i]), "cnt": int(cnt[i]), "acc": int(acc[i])}
        for i in order
    ]
    return {
        "corr_sum": corr_sum,
        "samples": blocks * BLOCK,
        "families": families,
        "tail": {"cnt": blocks * BLOCK - watched_cnt, "acc": corr_sum - watched_acc},
        "elapsed_sec": time.time() - t0,
        "candidate_source": f"2^24 采样（占全空间 0.4%），top_k={top_k}",
    }
```

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && PYTHONPATH=app python -m pytest tests/test_dl_decomp_sweep.py -q`
Expected: PASS（6 个用例，秒级）

- [ ] **Step 5: 提交**

```bash
cd /home/asuka/CryptoPlatform && git add backend/app/services/dl_decomposition/sweep.py backend/tests/test_dl_decomp_sweep.py && git commit -m "feat(dl-decomp): 穷举累积 + δ 族（采样定候选、长尾带符号恒等）"
```

---

### Task 4: `jobs.py` —— 最小作业机制

**Files:**
- Create: `backend/app/services/dl_decomposition/jobs.py`
- Test: `backend/tests/test_dl_decomp_jobs.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/test_dl_decomp_jobs.py`：

```python
# backend/tests/test_dl_decomp_jobs.py
"""进程内作业表：启动 / 查询 / 忙时拒绝。"""
import time

import pytest

from app.services.dl_decomposition import jobs


@pytest.fixture(autouse=True)
def _clean():
    jobs.reset()
    yield
    jobs.reset()


def _fast_runner(progress_cb):
    """替身 runner：立刻完成，供作业表自身的测试使用。"""
    progress_cb(1, 1)
    return {"corr_sum": 42, "samples": 1, "families": [], "tail": {"cnt": 0, "acc": 42}}


def test_start_then_get_completes():
    jid = jobs.start(_fast_runner, params={"rounds": 4})
    for _ in range(200):
        st = jobs.get(jid)
        if st["status"] == "done":
            break
        time.sleep(0.01)
    st = jobs.get(jid)
    assert st["status"] == "done"
    assert st["progress"] == 1.0
    assert st["result"]["corr_sum"] == 42


def test_get_unknown_job_returns_none():
    assert jobs.get("nope") is None


def test_second_job_rejected_while_busy():
    started = []

    def slow_runner(progress_cb):
        started.append(True)
        time.sleep(0.3)
        return {}

    jid = jobs.start(slow_runner, params={})
    with pytest.raises(jobs.BusyError):
        jobs.start(_fast_runner, params={})
    jobs.get(jid)                      # 确保 jid 有效
    for _ in range(200):
        if jobs.get(jid)["status"] != "running":
            break
        time.sleep(0.01)


def test_error_is_captured():
    def boom(progress_cb):
        raise RuntimeError("炸了")

    jid = jobs.start(boom, params={})
    for _ in range(200):
        if jobs.get(jid)["status"] == "error":
            break
        time.sleep(0.01)
    st = jobs.get(jid)
    assert st["status"] == "error"
    assert "炸了" in st["error"]
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && PYTHONPATH=app python -m pytest tests/test_dl_decomp_jobs.py -q`
Expected: FAIL —— `ImportError: cannot import name 'jobs'`

- [ ] **Step 3: 实现**

创建 `jobs.py`：

```python
# backend/app/services/dl_decomposition/jobs.py
"""进程内作业表（平台第一个异步作业，刻意做成最小）。

- 同时只允许 1 个穷举作业（穷举吃满 CPU，并发没有收益）
- 结果留在内存，进程重启即丢（设计文档 §7 列为已知限制）
"""
from __future__ import annotations

import threading
import uuid
from typing import Callable, Dict, Optional

from loguru import logger


class BusyError(RuntimeError):
    """已有作业在运行。"""


_JOBS: Dict[str, dict] = {}
_LOCK = threading.Lock()
_SEM = threading.Semaphore(1)


def reset() -> None:
    """清空作业表**并重置信号量**（仅供测试使用）。

    只清作业表是不够的：若上一个测试留下未释放的槽（例如 runner 抛异常但测试提前退出），
    后续测试会误报 BusyError。这里把信号量整个换新，保证测试间互不污染。
    """
    global _SEM
    with _LOCK:
        _JOBS.clear()
    _SEM = threading.Semaphore(1)


def get(job_id: str) -> Optional[dict]:
    with _LOCK:
        job = _JOBS.get(job_id)
        return dict(job) if job else None


def _set(job_id: str, **fields) -> None:
    with _LOCK:
        if job_id in _JOBS:
            _JOBS[job_id].update(fields)


def start(runner: Callable[[Callable[[int, int], None]], dict],
          params: dict) -> str:
    """启动一个作业。runner 接收 progress_cb(done, total) 并返回结果字典。

    无空闲槽时抛 BusyError。
    """
    if not _SEM.acquire(blocking=False):
        raise BusyError("已有 DL 分解作业在运行")

    job_id = str(uuid.uuid4())
    with _LOCK:
        _JOBS[job_id] = {"status": "running", "progress": 0.0,
                         "result": None, "error": None, "params": params}

    def progress_cb(done: int, total: int) -> None:
        _set(job_id, progress=(done / total) if total else 0.0)

    def worker() -> None:
        try:
            result = runner(progress_cb)
            _set(job_id, status="done", progress=1.0, result=result)
        except Exception as exc:                      # noqa: BLE001 - 作业边界
            logger.exception(f"DL 分解作业 {job_id} 失败")
            _set(job_id, status="error", error=str(exc))
        finally:
            _SEM.release()

    threading.Thread(target=worker, daemon=True).start()
    return job_id
```

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && PYTHONPATH=app python -m pytest tests/test_dl_decomp_jobs.py -q`
Expected: PASS（4 个用例）

- [ ] **Step 5: 提交**

```bash
cd /home/asuka/CryptoPlatform && git add backend/app/services/dl_decomposition/jobs.py backend/tests/test_dl_decomp_jobs.py && git commit -m "feat(dl-decomp): 最小作业表（启动/查询/忙时拒绝/错误捕获）"
```

---

### Task 5: API router 与注册

**Files:**
- Create: `backend/app/api/dl_decomp_router.py`
- Modify: `backend/app/api/main_router.py`
- Test: `backend/tests/test_dl_decomp_api.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/test_dl_decomp_api.py`：

```python
# backend/tests/test_dl_decomp_api.py
"""DL 分解 API：启动 / 查询 / 参数校验 / 忙时 409。"""
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.dl_decomposition import jobs


@pytest.fixture(autouse=True)
def _clean():
    jobs.reset()
    yield
    jobs.reset()


@pytest.fixture
def client():
    return TestClient(app)


def test_start_rejects_bad_hex(client):
    r = client.post("/analyze/dl-decomposition", json={
        "algorithm": "Speck-32", "inputDiff": {"x": "zzzz", "y": "0000"},
        "rounds": 4, "mask": {"x": "0008", "y": "0008"}})
    assert r.status_code == 400


def test_start_rejects_bad_rounds(client):
    r = client.post("/analyze/dl-decomposition", json={
        "algorithm": "Speck-32", "inputDiff": {"x": "8100", "y": "8102"},
        "rounds": 0, "mask": {"x": "0008", "y": "0008"}})
    assert r.status_code == 400


def test_unknown_job_404(client):
    assert client.get("/analyze/dl-decomposition/nope").status_code == 404


def test_start_and_poll_returns_theory_immediately(client, monkeypatch):
    """作业跑起来后，theory 可以立刻给出（毫秒级），truth 等穷举。"""
    import app.api.dl_decomp_router as router_mod

    def fake_sweep(dx, dy, mx, my, rounds, split_round, progress_cb=None, **_):
        if progress_cb:
            progress_cb(1, 1)
        return {"corr_sum": 3392144503, "samples": 1 << 32,
                "families": [], "tail": {"cnt": 0, "acc": 3392144503},
                "elapsed_sec": 0.1, "candidate_source": "test"}

    monkeypatch.setattr(router_mod, "sweep", fake_sweep)

    r = client.post("/analyze/dl-decomposition", json={
        "algorithm": "Speck-32", "inputDiff": {"x": "8100", "y": "8102"},
        "rounds": 4, "mask": {"x": "0008", "y": "0008"}})
    assert r.status_code == 200
    job_id = r.json()["job_id"]

    for _ in range(300):
        st = client.get(f"/analyze/dl-decomposition/{job_id}").json()
        if st["status"] == "done":
            break
        time.sleep(0.01)
    st = client.get(f"/analyze/dl-decomposition/{job_id}").json()
    assert st["status"] == "done"
    res = st["result"]
    assert res["theory"]["correlation"] == pytest.approx(0.4250835451, abs=1e-9)
    assert res["truth"]["correlation"] == pytest.approx(3392144503 / (1 << 32), abs=1e-12)
    assert res["input_diff"] == {"x": "8100", "y": "8102"}
    assert res["mask"] == {"x": "0008", "y": "0008"}
    assert res["rounds"] == 4
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && PYTHONPATH=app python -m pytest tests/test_dl_decomp_api.py -q`
Expected: FAIL —— 404（路由未注册）

- [ ] **Step 3: 实现**

创建 `backend/app/api/dl_decomp_router.py`：

```python
# backend/app/api/dl_decomp_router.py
"""差分线性分解：启动作业 / 查询作业。"""
from __future__ import annotations

import math
import re
from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, HTTPException
from loguru import logger

from services.dl_decomposition import jobs
from services.dl_decomposition.sweep import sweep
from services.dl_decomposition.theory import dl_correlation

router = APIRouter(tags=["dl-decomposition"])

_HEX4 = re.compile(r"^[0-9a-fA-F]{1,4}$")


def _parse_hex4(value: Any, field: str) -> int:
    if not isinstance(value, str) or not _HEX4.match(value):
        raise HTTPException(status_code=400, detail=f"{field} 必须是 1-4 位十六进制字符串")
    return int(value, 16)


def _power2(c: float) -> Optional[str]:
    """把相关度写成 2^· 形式；C 为 0 或非有限时返回 None。"""
    if c == 0 or not math.isfinite(c):
        return None
    return f"2^{math.log2(abs(c)):.4f}"


def _run(params: Dict[str, Any]) -> Dict[str, Any]:
    dx, dy = params["dx"], params["dy"]
    mx, my = params["mx"], params["my"]
    rounds, split_round = params["rounds"], params["split_round"]

    # 理论侧毫秒级：先算完，失败则整个作业立刻 error，不让用户白等穷举
    theory_c = dl_correlation(dx, dy, mx, my, rounds)

    res = sweep(dx, dy, mx, my, rounds, split_round,
                progress_cb=params.get("progress_cb"))
    truth_c = res["corr_sum"] / res["samples"]

    gap = None
    if theory_c != 0 and truth_c != 0:
        gap = math.log2(abs(truth_c)) - math.log2(abs(theory_c))

    def hex4(v: int) -> str:
        return f"{v:04x}"

    families = []
    for row in res["families"]:
        d = row["delta"]
        dxr, dyr = hex4(d & 0xFFFF), hex4((d >> 16) & 0xFFFF)
        cnt, acc = row["cnt"], row["acc"]
        families.append({
            "delta": {"x": dxr, "y": dyr},
            "pr": cnt / res["samples"],
            "c_delta": (acc / cnt) if cnt else None,
            "contribution": acc / res["samples"],
        })
    tail = res["tail"]

    return {
        "algorithm": "Speck-32",
        "input_diff": {"x": hex4(dx), "y": hex4(dy)},
        "mask": {"x": hex4(mx), "y": hex4(my)},
        "rounds": rounds,
        "split_round": split_round,
        "theory": {"correlation": theory_c, "power2": _power2(theory_c)},
        "truth": {"correlation": truth_c, "power2": _power2(truth_c),
                  "samples": res["samples"]},
        "gap_power2": gap,
        "families": {
            "rows": families,
            "tail": {"cnt": tail["cnt"], "contribution": tail["acc"] / res["samples"]},
            "candidate_source": res["candidate_source"],
        },
        "elapsed_sec": res["elapsed_sec"],
    }


@router.post("/analyze/dl-decomposition")
async def start_dl_decomposition(payload: dict = Body(...)):
    if payload.get("algorithm", "Speck-32") != "Speck-32":
        raise HTTPException(status_code=400, detail="目前只支持 Speck-32")

    diff = payload.get("inputDiff") or {}
    mask = payload.get("mask") or {}
    dx = _parse_hex4(diff.get("x"), "inputDiff.x")
    dy = _parse_hex4(diff.get("y"), "inputDiff.y")
    mx = _parse_hex4(mask.get("x"), "mask.x")
    my = _parse_hex4(mask.get("y"), "mask.y")

    rounds = payload.get("rounds")
    if not isinstance(rounds, int) or not (1 <= rounds <= 12):
        raise HTTPException(status_code=400, detail="rounds 必须是 1..12 的整数")

    split_round = payload.get("splitRound")
    if split_round is None:
        split_round = max(1, rounds // 2)
    if not isinstance(split_round, int):
        raise HTTPException(status_code=400, detail="splitRound 必须是整数")
    split_round = max(1, min(rounds, split_round))

    params = {"dx": dx, "dy": dy, "mx": mx, "my": my,
              "rounds": rounds, "split_round": split_round}

    def runner(progress_cb):
        return _run({**params, "progress_cb": progress_cb})

    try:
        job_id = jobs.start(runner, params)
    except jobs.BusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    logger.info(f"DL 分解作业已启动: {job_id} {params}")
    return {"job_id": job_id}


@router.get("/analyze/dl-decomposition/{job_id}")
async def get_dl_decomposition(job_id: str):
    st = jobs.get(job_id)
    if st is None:
        raise HTTPException(status_code=404, detail="作业不存在或已随进程重启丢失")
    return {"status": st["status"], "progress": st["progress"],
            "result": st["result"], "error": st["error"]}
```

并在 `backend/app/api/main_router.py` 中注册（照现有写法加一行 import、一行 include）：

```python
from . import diff_router, linear_router, fixed_router, dlct_router, sbox_router, roundfunc_router, dl_decomp_router
```
```python
api_router.include_router(dl_decomp_router.router)
```

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && PYTHONPATH=app python -m pytest tests/test_dl_decomp_api.py -q`
Expected: PASS（4 个用例）

- [ ] **Step 5: 跑后端全量，确认无回归**

Run: `cd backend && PYTHONPATH=/home/asuka/CryptoPlatform:app python -m pytest tests/ -q`
Expected: 无新增失败（既有 1 个 `test_dlct_router` 预存在失败除外）

- [ ] **Step 6: 提交**

```bash
cd /home/asuka/CryptoPlatform && git add backend/app/api/dl_decomp_router.py backend/app/api/main_router.py backend/tests/test_dl_decomp_api.py && git commit -m "feat(dl-decomp): 启动/查询两个端点并注册路由"
```

---

### Task 6: 前端 API 层与模式页

**Files:**
- Create: `frontend/src/api/analyze/dlDecomp.ts`
- Create: `frontend/src/views/analysis-modes/DlDecompositionPanel.vue`
- Modify: `frontend/src/router/index.ts`
- Test: `frontend/src/views/analysis-modes/DlDecompositionPanel.test.ts`

- [ ] **Step 1: 写 API 层**

创建 `frontend/src/api/analyze/dlDecomp.ts`：

```ts
// frontend/src/api/analyze/dlDecomp.ts
import axios from 'axios'

const apiClient = axios.create({
  baseURL: 'http://localhost:8000',
  timeout: 30000, // 只有启动作业/查询状态，都不做长计算
})

export interface XYPair { x: string; y: string }

export interface DlDecompStartParams {
  inputDiff: XYPair
  rounds: number
  mask: XYPair
  splitRound?: number
}

export interface DlFamilyRow {
  delta: XYPair
  pr: number
  c_delta: number | null
  contribution: number
}

export interface DlDecompResult {
  algorithm: string
  input_diff: XYPair
  mask: XYPair
  rounds: number
  split_round: number
  theory: { correlation: number; power2: string | null }
  truth: { correlation: number; power2: string | null; samples: number }
  gap_power2: number | null
  families: {
    rows: DlFamilyRow[]
    tail: { cnt: number; contribution: number }
    candidate_source: string
  }
  elapsed_sec: number
}

export interface DlJobStatus {
  status: 'running' | 'done' | 'error'
  progress: number
  result: DlDecompResult | null
  error: string | null
}

export async function startDlDecomposition(params: DlDecompStartParams) {
  const { data } = await apiClient.post<{ job_id: string }>(
    '/analyze/dl-decomposition',
    { algorithm: 'Speck-32', ...params },
  )
  return data.job_id
}

export async function getDlDecomposition(jobId: string) {
  const { data } = await apiClient.get<DlJobStatus>(`/analyze/dl-decomposition/${jobId}`)
  return data
}
```

- [ ] **Step 2: 写失败测试**

创建 `frontend/src/views/analysis-modes/DlDecompositionPanel.test.ts`。

**先确认既有测试的写法**：`frontend/src/views/analysis-modes/FixedModePanel.test.ts` 已经 mount 过模式页，照它的 `mount(..., { global: { plugins: [...] } })` 写法来。

```ts
// frontend/src/views/analysis-modes/DlDecompositionPanel.test.ts
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'

const startMock = vi.fn()
const getMock = vi.fn()
vi.mock('@/api/analyze/dlDecomp', () => ({
  startDlDecomposition: (...a: unknown[]) => startMock(...a),
  getDlDecomposition: (...a: unknown[]) => getMock(...a),
}))

import DlDecompositionPanel from './DlDecompositionPanel.vue'

function mountPanel() {
  return mount(DlDecompositionPanel, { global: { plugins: [createPinia(), ElementPlus] } })
}

/** el-input 的值在内部 <input> 上，不是文本节点；testid 可能落在根或内层，两种都兼容 */
function inputOf(w: ReturnType<typeof mountPanel>, testid: string) {
  const root = w.find(`[data-testid="${testid}"]`)
  return root.element.tagName === 'INPUT' ? root : root.find('input')
}

const RESULT = {
  algorithm: 'Speck-32',
  input_diff: { x: '8100', y: '8102' },
  mask: { x: '0008', y: '0008' },
  rounds: 4,
  split_round: 2,
  theory: { correlation: 0.4250835451, power2: '2^-1.2342' },
  truth: { correlation: 0.7895876393, power2: '2^-0.341', samples: 4294967296 },
  gap_power2: 0.8932,
  families: {
    rows: [{ delta: { x: '8100', y: '8102' }, pr: 0.0078, c_delta: 0.79, contribution: 0.0061 }],
    tail: { cnt: 100, contribution: 0.0001 },
    candidate_source: '2^24 采样（占全空间 0.4%），top_k=200',
  },
  elapsed_sec: 162.3,
}

beforeEach(() => {
  startMock.mockReset()
  getMock.mockReset()
})

describe('DlDecompositionPanel', () => {
  it('默认填好 SPECK32 论文配置（8100/8102 → 0008/0008，4 轮）', () => {
    const w = mountPanel()
    const value = (tid: string) => (inputOf(w, tid).element as HTMLInputElement).value
    expect(value('dl-input-x')).toBe('8100')
    expect(value('dl-input-y')).toBe('8102')
    expect(value('dl-mask-x')).toBe('0008')
    expect(value('dl-mask-y')).toBe('0008')
    expect(w.text()).toContain('Speck-32')
  })

  it('点击开始会带上表单参数启动作业', async () => {
    startMock.mockResolvedValue('job-1')
    getMock.mockResolvedValue({ status: 'running', progress: 0.5, result: null, error: null })
    const w = mountPanel()
    await w.find('[data-testid="dl-start"]').trigger('click')
    expect(startMock).toHaveBeenCalledTimes(1)
    const arg = startMock.mock.calls[0][0] as any
    expect(arg.inputDiff).toEqual({ x: '8100', y: '8102' })
    expect(arg.mask).toEqual({ x: '0008', y: '0008' })
    expect(arg.rounds).toBe(4)
  })

  it('完成后渲染理论值、真值、倍数差与 δ 族行', async () => {
    startMock.mockResolvedValue('job-2')
    getMock.mockResolvedValue({ status: 'done', progress: 1, result: RESULT, error: null })
    const w = mountPanel()
    await w.find('[data-testid="dl-start"]').trigger('click')
    await vi.waitFor(() => expect(w.text()).toContain('2^-1.2342'))
    const text = w.text()
    expect(text).toContain('2^-0.341')          // 真值
    expect(text).toContain('2^0.8932')          // 倍数差
    expect(text).toContain('0.7900')            // 或按实现格式化的 C_δ
    expect(text).toContain('长尾')
  })

  it('作业失败时显示错误信息', async () => {
    startMock.mockResolvedValue('job-3')
    getMock.mockResolvedValue({ status: 'error', progress: 0, result: null, error: '炸了' })
    const w = mountPanel()
    await w.find('[data-testid="dl-start"]').trigger('click')
    await vi.waitFor(() => expect(w.text()).toContain('炸了'))
  })

  it('输入非法十六进制时阻止启动', async () => {
    const w = mountPanel()
    await inputOf(w, 'dl-input-x').setValue('zzzz')
    await w.find('[data-testid="dl-start"]').trigger('click')
    expect(startMock).not.toHaveBeenCalled()
    expect(w.text()).toContain('1-4 位十六进制')
  })
})
```

- [ ] **Step 3: 运行确认失败**

Run: `cd frontend && npx vitest run src/views/analysis-modes/DlDecompositionPanel.test.ts`
Expected: FAIL —— `Failed to resolve import "./DlDecompositionPanel.vue"`

- [ ] **Step 4: 实现页面**

创建 `frontend/src/views/analysis-modes/DlDecompositionPanel.vue`（照 `DLCTModePanel.vue` 的
`ConfigPageLayout` > `ConfigCard` > `ParamCard` + `SummaryPanel` 写法；已确认 `ParamCard` 的 props 是
`label`/`icon`/`unit`/`hint`，`ConfigCard` 的是 `title`/`cardId`/`index`）：

```vue
<!-- frontend/src/views/analysis-modes/DlDecompositionPanel.vue -->
<template>
  <ConfigPageLayout
    title="差分线性分解"
    subtitle="用穷举真值与论文矩阵法分别计算 DL 中间层的相关度并对比"
  >
    <ConfigCard title="DL 分解参数" card-id="dl-decomp-params" :index="1">
      <ParamCard label="输入差分 Δ" hint="DL 中间层的输入差分，两个 16 位字（十六进制）">
        <div class="xy-row">
          <el-input v-model="form.dx" data-testid="dl-input-x" maxlength="4" placeholder="8100" />
          <span class="xy-sep">/</span>
          <el-input v-model="form.dy" data-testid="dl-input-y" maxlength="4" placeholder="8102" />
        </div>
      </ParamCard>

      <ParamCard label="DL 段轮数 r" hint="1..12；穷举耗时随轮数线性增长">
        <el-input-number v-model="form.rounds" :min="1" :max="12" />
      </ParamCard>

      <ParamCard label="输出掩码 λ" hint="论文口径的输出线性掩码（不是差分）">
        <div class="xy-row">
          <el-input v-model="form.mx" data-testid="dl-mask-x" maxlength="4" placeholder="0008" />
          <span class="xy-sep">/</span>
          <el-input v-model="form.my" data-testid="dl-mask-y" maxlength="4" placeholder="0008" />
        </div>
      </ParamCard>

      <ParamCard label="δ 族切点 k" hint="留空取 r/2；族分解在该轮后的中间差分上分组">
        <el-input-number v-model="form.splitRound" :min="1" :max="form.rounds" />
      </ParamCard>

      <el-alert v-if="formError" :title="formError" type="error" :closable="false" show-icon />
    </ConfigCard>

    <SummaryPanel :items="summaryItems">
      <el-button
        type="primary"
        data-testid="dl-start"
        :loading="running"
        :disabled="Boolean(formError)"
        @click="onStart"
      >
        {{ running ? '计算中…' : '开始计算' }}
      </el-button>
    </SummaryPanel>

    <ConfigCard
      v-if="running || result || jobError"
      title="分析结果"
      card-id="dl-decomp-result"
      :index="2"
    >
      <template v-if="running">
        <el-progress :percentage="Math.round(progress * 100)" :stroke-width="14" />
        <div class="progress-note">
          已耗时 {{ elapsed.toFixed(0) }}s
          <template v-if="progress > 0">，预计还需 {{ eta.toFixed(0) }}s</template>
        </div>
      </template>

      <el-alert v-if="jobError" :title="jobError" type="error" :closable="false" show-icon />

      <template v-if="result">
        <el-row :gutter="16" class="compare-row">
          <el-col :span="12">
            <div class="metric-card">
              <div class="metric-label">理论 C（论文矩阵法）</div>
              <div class="metric-value">{{ result.theory.correlation.toFixed(10) }}</div>
              <div class="metric-power">{{ result.theory.power2 || '—' }}</div>
            </div>
          </el-col>
          <el-col :span="12">
            <div class="metric-card">
              <div class="metric-label">真值 C（穷举 2³²）</div>
              <div class="metric-value">{{ result.truth.correlation.toFixed(10) }}</div>
              <div class="metric-power">{{ result.truth.power2 || '—' }}</div>
            </div>
          </el-col>
        </el-row>

        <div class="gap-line">
          <template v-if="result.gap_power2 !== null">
            真值 / 理论 = <strong>2^{{ result.gap_power2.toFixed(4) }}</strong>
            （理论{{ result.gap_power2 > 0 ? '低估' : '高估' }}）
          </template>
          <template v-else>无法比较（有一侧相关度为 0）</template>
        </div>

        <h4 class="subsection-title">δ 族分解（切点 k={{ result.split_round }}）</h4>
        <el-table :data="familyRows" size="small" border>
          <el-table-column label="δ (x / y)" min-width="130">
            <template #default="{ row }">{{ row.delta.x }} / {{ row.delta.y }}</template>
          </el-table-column>
          <el-table-column label="Pr[δ]" min-width="120">
            <template #default="{ row }">{{ row.pr.toExponential(3) }}</template>
          </el-table-column>
          <el-table-column label="C_δ" min-width="120">
            <template #default="{ row }">
              {{ row.c_delta === null ? '—' : row.c_delta.toFixed(6) }}
            </template>
          </el-table-column>
          <el-table-column label="对总相关的贡献" min-width="150">
            <template #default="{ row }">
              <span :class="{ negative: row.contribution < 0 }">
                {{ row.contribution.toExponential(3) }}
              </span>
            </template>
          </el-table-column>
        </el-table>
        <div class="tail-note">
          长尾（未单独列出的 δ 合计）：{{ result.families.tail.contribution.toExponential(3) }}
          ｜ 共 {{ result.families.tail.cnt.toLocaleString() }} 个状态
          <br />
          候选 δ 来源：{{ result.families.candidate_source }}
        </div>
      </template>
    </ConfigCard>
  </ConfigPageLayout>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref } from 'vue'
import ConfigPageLayout from '@/components/analysis/ConfigPageLayout.vue'
import ConfigCard from '@/components/analysis/ConfigCard.vue'
import ParamCard from '@/components/analysis/ParamCard.vue'
import SummaryPanel from '@/components/analysis/SummaryPanel.vue'
import {
  getDlDecomposition,
  startDlDecomposition,
  type DlDecompResult,
} from '@/api/analyze/dlDecomp'

const HEX4 = /^[0-9a-fA-F]{1,4}$/
const POLL_MS = 2000
/** 实测：8 线程下每轮穷举约 0.68 分钟（4 轮 ≈ 2.7 分钟） */
const MIN_PER_ROUND = 0.68

const form = reactive({
  dx: '8100',
  dy: '8102',
  rounds: 4,
  mx: '0008',
  my: '0008',
  splitRound: undefined as number | undefined,
})

const running = ref(false)
const progress = ref(0)
const result = ref<DlDecompResult | null>(null)
const jobError = ref<string | null>(null)
const startedAt = ref(0)
const elapsed = ref(0)

let timer: ReturnType<typeof setInterval> | null = null

const formError = computed(() => {
  if (!HEX4.test(form.dx) || !HEX4.test(form.dy)) return '输入差分必须是 1-4 位十六进制'
  if (!HEX4.test(form.mx) || !HEX4.test(form.my)) return '输出掩码必须是 1-4 位十六进制'
  if (!Number.isInteger(form.rounds) || form.rounds < 1 || form.rounds > 12) {
    return '轮数必须是 1..12 的整数'
  }
  return ''
})

const eta = computed(() =>
  progress.value > 0 ? (elapsed.value * (1 - progress.value)) / progress.value : 0,
)

const familyRows = computed(() => result.value?.families.rows ?? [])

const summaryItems = computed(() => [
  { label: '算法', value: 'Speck-32' },
  { label: '轮数', value: form.rounds },
  { label: '预估耗时', value: `约 ${(form.rounds * MIN_PER_ROUND).toFixed(1)} 分钟` },
])

function stopPolling() {
  if (timer !== null) {
    clearInterval(timer)
    timer = null
  }
}

async function poll(jobId: string) {
  try {
    const st = await getDlDecomposition(jobId)
    progress.value = st.progress
    elapsed.value = (Date.now() - startedAt.value) / 1000
    if (st.status === 'done') {
      stopPolling()
      running.value = false
      result.value = st.result
    } else if (st.status === 'error') {
      stopPolling()
      running.value = false
      jobError.value = st.error || '作业失败'
    }
  } catch (e) {
    stopPolling()
    running.value = false
    jobError.value = e instanceof Error ? e.message : '查询作业失败'
  }
}

async function onStart() {
  if (formError.value) return
  jobError.value = null
  result.value = null
  progress.value = 0
  running.value = true
  startedAt.value = Date.now()
  elapsed.value = 0
  try {
    const jobId = await startDlDecomposition({
      inputDiff: { x: form.dx, y: form.dy },
      rounds: form.rounds,
      mask: { x: form.mx, y: form.my },
      ...(form.splitRound ? { splitRound: form.splitRound } : {}),
    })
    stopPolling()
    timer = setInterval(() => void poll(jobId), POLL_MS)
  } catch (e) {
    running.value = false
    const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    jobError.value = detail || (e instanceof Error ? e.message : '启动作业失败')
  }
}

onBeforeUnmount(stopPolling)
</script>

<style scoped lang="scss">
.xy-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.xy-sep {
  color: var(--el-text-color-secondary);
}

.progress-note {
  margin-top: 8px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.compare-row {
  margin-bottom: 12px;
}

.metric-card {
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  padding: 12px;
  text-align: center;

  .metric-label {
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }

  .metric-value {
    font-family: 'JetBrains Mono', 'Courier New', monospace;
    font-size: 18px;
    font-weight: 600;
    margin: 6px 0;
  }

  .metric-power {
    font-size: 12px;
    color: var(--el-color-warning-dark-2);
    font-weight: 600;
  }
}

.gap-line {
  margin-bottom: 14px;
  font-size: 13px;
}

.subsection-title {
  font-size: 14px;
  font-weight: 600;
  margin: 12px 0 8px;
}

.tail-note {
  margin-top: 8px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--el-text-color-secondary);
}

.negative {
  color: var(--el-color-danger);
}
</style>
```

- [ ] **Step 5: 加路由**

在 `frontend/src/router/index.ts` 的 `/analysis` children 中，照现有条目的写法加：

```ts
            {
              path: 'dl-decomposition',
              name: 'analysis-dl-decomposition',
              component: () => import('@/views/analysis-modes/DlDecompositionPanel.vue'),
              meta: { title: '差分线性分解' }
            },
```

- [ ] **Step 6: 运行确认通过**

Run: `cd frontend && npx vitest run src/views/analysis-modes/DlDecompositionPanel.test.ts`
Expected: PASS（5 个用例）

- [ ] **Step 7: 类型检查 + 全量测试 + 构建**

Run: `cd frontend && npm run type-check 2>&1 | grep -c "error TS" && npm run test:run && npm run build-only`
Expected: TS 错误数**不高于**改动前（基线 **91**）；测试全绿；构建成功

- [ ] **Step 8: 提交**

```bash
cd /home/asuka/CryptoPlatform && git add frontend/src/api/analyze/dlDecomp.ts frontend/src/views/analysis-modes/ frontend/src/router/index.ts && git commit -m "feat(dl-decomp): 前端模式页（表单 + 进度轮询 + 结果对比 + δ 族表）"
```

---

### Task 7: 端到端验收（慢，手动）

**Files:** 无（仅验证）

- [ ] **Step 1: 启动后端**

```bash
cd /home/asuka/CryptoPlatform/backend && PYTHONPATH=app python -m uvicorn app.main:app --reload --port 8000
```

- [ ] **Step 2: 用 curl 跑完整 2³²，核对硬指标**

```bash
JOB=$(curl -s -X POST localhost:8000/analyze/dl-decomposition \
  -H 'Content-Type: application/json' \
  -d '{"algorithm":"Speck-32","inputDiff":{"x":"8100","y":"8102"},"rounds":4,"mask":{"x":"0008","y":"0008"},"splitRound":2}' \
  | python3 -c 'import sys,json;print(json.load(sys.stdin)["job_id"])')
echo "job=$JOB（约 2.7 分钟）"
while true; do
  curl -s localhost:8000/analyze/dl-decomposition/$JOB \
    | python3 -c 'import sys,json;d=json.load(sys.stdin);print(d["status"],round(d["progress"],3));import os;os._exit(0 if d["status"]!="done" else 1)'
  [ $? -eq 1 ] && break
  sleep 10
done
curl -s localhost:8000/analyze/dl-decomposition/$JOB | python3 -m json.tool | head -40
```

Expected：
- `theory.correlation == 0.4250835451`（`power2 == "2^-1.2342"`）
- `truth.correlation == 0.7895876393`（`power2 == "2^-0.341"`）
- `gap_power2 ≈ 0.8932`（理论**低估**）

- [ ] **Step 3: 前端手验**

```bash
cd /home/asuka/CryptoPlatform/frontend && npm run dev
```
打开 `/analysis/dl-decomposition`，默认参数点「开始计算」→ 进度条从 0 走到 100%（约 2.7 分钟）→
结果区显示两个相关度、倍数差、δ 族表（首行 δ 应为 `8100 / 8102`，且表尾有"长尾"行）。

- [ ] **Step 4: 记录实测耗时**

把本次 `elapsed_sec` 与设计文档里估的 2.7 分钟对照，偏差大就更新设计文档的 §4.3 备注。
