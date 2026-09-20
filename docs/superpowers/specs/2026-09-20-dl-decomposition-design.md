# 差分线性分解分析（DL Decomposition）设计

日期：2026-09-20
状态：待评审
范围：后端新增 DL 分解服务 + 作业机制；前端新增独立分析模式页。**不触碰**现有差分/线性/DLCT 分析链路。

## 1. 背景与目标

在 `/home/asuka/experiment/crypt` 里已完成一套 SPECK32 差分-线性复现研究，核心是一个**三层模型**：

```
输入差分 (0211,0a04)
  │  反向差分迹，概率 2^-7                  ← 差分层
  ▼
(8100,8102) ──【DL 中间层：4 轮，矩阵法】──▶ (0008,0008)
  │  正向线性迹
  ▼
输出掩码 (5820,4020)
```

研究发现：**论文的矩阵法（理论）与穷举真值之间存在系统性差距**（SPECK32 低估 2^0.89 / 2^1.58，ChaCha 高估 2^0.96），且差距可归因到具体环节。

**目标**：把"给定输入差分 Δ、DL 段轮数 r、输出掩码 λ，分别用**穷举真值**和**论文矩阵法**计算相关度并对比"这件事做成平台上的一个分析模式，使这类实验不必再靠散落的脚本。

## 2. 术语与口径（本设计的唯一口径）

| 符号 | 含义 |
|---|---|
| Δ = (Δx, Δy) | DL 中间层的**输入差分**，两个 16 位字 |
| r | DL 中间层的**轮数** |
| λ = (λx, λy) | DL 中间层的**输出掩码**（论文 Table 7 的 Output Mask 口径，不是差分） |
| C(Δ, λ, r) | 相关度 `E_x[(-1)^{λ·ΔF_r(x)}]`，其中 `ΔF_r(x) = E_r(x) ⊕ E_r(x ⊕ Δ)` |
| 真值 | 无密钥置换上**穷举全部 2³² 个状态**测得的相关度 |
| 理论 | 论文矩阵法（Theorem 1 的 M 矩阵 + Corollary 3 的 H 软矩阵链）算出的相关度 |
| δ 族 | 在 DL 段内部切点 k 上按中间差分分组：`C = Σ_δ Pr[δ]·C_δ` |

**轮函数（无密钥，n=16）**：`t = ROTR(x,7) ⊞ y; x' = t; y' = ROTL(y,2) ⊕ t`

**必须与已有复现报告逐位对得上**——参见第 8 节验收基准。

## 3. 设计决策（已与用户逐项确认）

| 决策点 | 结论 |
|---|---|
| 密码范围 | **先只做 SPECK32**；ChaCha 留作后续 |
| 输出参数 | **输出掩码 λ**（论文口径） |
| 真值算法 | **只做穷举**（不提供采样） |
| 入口 | **独立分析模式页**（不做"从差分结果一键带入"） |
| 结果粒度 | **单次为主 + 附带 δ 族明细** |
| δ 族口径 | 输入差分固定，故 δ 族取自 **DL 段内部切点 k** 的分组（见 §2） |
| 架构 | **最小作业机制**（进程内作业表 + 启动/查询两个端点 + 前端轮询进度） |

## 4. 后端设计

### 4.1 文件结构

```
backend/app/services/dl_decomposition/
  __init__.py
  speck32.py     轮函数 + 分块穷举（移植实验的 numpy 版；加线程池）
  sweep.py       一趟穷举的累积逻辑：corr_sum + δ 族 + 进度回调
  theory.py      论文矩阵法：差分传播(p,q) + 掩码反推 + M/H 链
  jobs.py        进程内作业表与执行器
backend/app/api/dl_decomp_router.py
backend/tests/test_dl_decomp_theory.py
backend/tests/test_dl_decomp_sweep.py
backend/tests/test_dl_decomp_jobs.py
```

移植来源（只读参考，运行时**不依赖**该目录）：
`/home/asuka/experiment/crypt/verify_impl/speck32.py`、`speck32_model.py`、`decomp8.py`。

### 4.2 `speck32.py`

```python
M16 = 0xFFFF
BLOCK = 1 << 24          # 每块 2^24 个状态；256 块覆盖 2^32

def rotr(x, r) -> int: ...
def rotl(x, r) -> int: ...
def speck32_round(x, y): ...
def speck32_enc(x, y, rounds): ...
```

穷举按块进行：每块固定 `x` 的高 8 位（`x = (c << 8) | (idx >> 16)`），块内 `y` 取全部 16 位 —— 与实验实现一致，保证块划分相同、结果可逐位对拍。

### 4.3 `sweep.py`

```python
def sweep(dx, dy, mx, my, rounds, split_round,
          blocks=256, workers=8, top_k=200, progress_cb=None) -> dict
```

一趟跑完，同时累积：

1. **相关度**：`corr_sum += Σ sign`，其中 `sign = 1 - 2·parity(popcount(Δx_r & mx) + popcount(Δy_r & my))`，`Δ_r = E_r(x) ⊕ E_r(x⊕Δ)`
2. **δ 族**（在第 `split_round` 轮后的中间差分处）：见下

返回：

```python
{
  "corr_sum": int, "samples": 1 << 32,
  "families": [ {"delta": int, "cnt": int, "acc": int}, ... ],   # 按 |acc| 降序
  "tail":  {"cnt": int, "acc": int},                             # 未单独列出的 δ 合计
  "elapsed_sec": float,
}
```

- 分块用 `ThreadPoolExecutor(max_workers=workers)` 并行（实测 8 线程约 1.66× 加速，4 轮由 4.4 分钟降到 **2.7 分钟**）
- 每块完成调用 `progress_cb(done_blocks, total_blocks)`

#### δ 族：先采样定候选，再全程精确累积

**不能**做全量 δ 直方图——实测 δ 空间随切点爆炸：

| 切点 k | 每块不同 δ 数 | 全量直方图 |
|---|---|---|
| 1 | 63 | 廉价 |
| 2 | 19,500 | 可行（`np.unique` 约 +0.16s/块） |
| 3 | **2,637,480** | **不可行**（全局 δ 空间可达 2³²，dict 爆内存） |

因此采用**实验 `decomp8.py` 的 WATCH 思路推广**：

1. **采样定候选**：先跑 **1 块**（2²⁴ 状态，约 1.2s），对该块的 δ 按 `|acc|`（贡献绝对值）降序取前 `top_k`（默认 200）个 → `watched` 数组
2. **全程精确累积**：完整 256 块穷举中，每块用 `np.isin(D, watched)` + `np.bincount` 精确累加这些 δ 的 `cnt`/`acc`（每块开销约几十毫秒，可忽略）
3. **长尾不丢**：`tail.acc = corr_sum − Σ(watched.acc)`，`tail.cnt = 2³² − Σ(watched.cnt)`。因为 `corr_sum` 是全程精确的，所以长尾的**带符号合计**也是精确的——满足报告"必须带符号相加"的要求

> 唯一的近似：候选集取自 2²⁴ 采样（占全空间 0.4%）。一个在采样里微不足道、却在整个空间占主导的 δ 会被漏进长尾。对"主导 δ 必然高频"的情形这不会发生；结果里会标注 `候选集来自 2²⁴ 采样`，不掩饰这一点。

### 4.4 `theory.py`

```python
def dl_correlation(dx, dy, mx, my, rounds) -> float
```

三步（移植 `speck32_model.py`）：

1. **差分传播**：由 Δ 逐轮传播 r-1 轮，得到最后一轮模加两个操作数的逐位翻转概率 `(p_i, q_i)`
2. **掩码反推**：`(λ_last, γ_last) = (mx ⊕ my, ROTR(my, 2))`，再逐轮回推 `λ_r = λ_{r+1} ⊕ γ_{r+1}`，`γ_r = ROTR(γ_{r+1}, 2)`
3. **H 链**：`C = 2^{-32} (1,1,1,1) Π_{i=0}^{15} H^{p_i,q_i}_{λ_i,γ_i} (1,0,0,0)^T`，其中
   `H^{p,q}_{λ,γ} = Σ_{a,b∈{0,1}} (-1)^{γ·b} w(a)w'(b) M_{a,b,λ}`，`w(a) = (1-a) - (-1)^a p`

   ⚠️ **注意两点**（实现时踩过的坑）：
   - 这是**单轮模加**的 16 位链（归一化 `2^{-32}`），**不是** `rounds × 16` 的长链。后者是
     复现报告 §3.1 记录的维度错误版本，实测给 2^90.7。
   - 第 1 步的 `(p_i,q_i)` **必须用引理 2 逐位反推**（`(1 - C(λ=e_i,γ=0))/2`），**不是**定理 6 的
     `adder_marg`/`xor_marg` 简化递推——两者分别给 2^-1.2342 与 2^-1.2724。
   - 移植时**不要**用 `/home/asuka/experiment/crypt/verify_impl/speck32_model.py` 的 `evaluate()`
     （坏版本）；单轮链的形状在 `split_method.py` 的 `eval_H`。

### 4.5 `jobs.py`（最小作业机制）

```python
_JOBS: dict[str, dict] = {}          # job_id -> {status, progress, result, error, started_at}
_LOCK = threading.Lock()
_SEM = threading.Semaphore(1)        # 同一时刻只允许 1 个穷举作业（穷举会吃满 CPU）

def start_sweep_job(params: dict) -> str      # 返回 job_id；无空闲槽则抛 BusyError
def get_job(job_id: str) -> dict | None
```

- 作业状态：`running` → `done` / `error`
- `progress`：0.0 ~ 1.0（由 `progress_cb` 写入）
- 完事后结果保留在内存（**不落盘、不进结果历史**，见 §9）
- 进程内存储：重启即丢，属已知限制

### 4.6 API

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/analyze/dl-decomposition` | 体：`{algorithm:"Speck-32", inputDiff:{x,y}, rounds, mask:{x,y}, splitRound?}` → `{job_id}`；忙时 409 |
| GET | `/analyze/dl-decomposition/{job_id}` | → `{status, progress, result?, error?}`；未知 id → 404 |

`inputDiff`/`mask` 用 4 位十六进制字符串（如 `"8100"`）。`splitRound` 省略时默认 `rounds // 2`（至少 1，至多 `rounds - 1`）。

## 5. 前端设计

### 5.1 文件

```
frontend/src/views/analysis-modes/DlDecompositionPanel.vue
frontend/src/api/analyze/dlDecomp.ts
```

模式注册与路由沿用现有分析模式页的写法（参考 `AutoModePanel.vue` / `FixedModePanel.vue` 的挂载方式）。

### 5.2 交互

1. 表单：输入差分 `Δx / Δy`、轮数 `r`、输出掩码 `λx / λy`、切点 `k`（可留空取默认）
2. 「开始计算」→ POST 启动作业 → 每 **2 秒**轮询 GET
3. 进度条显示穷举完成比例（`progress`）；同时显示预计剩余时间（由已耗时线性外推）
4. 完成 → 渲染结果：
   - **两个相关度并排**：理论 C（矩阵法）/ 真值 C（穷举）+ 各自 `2^·` 表示
   - **倍数差**：`真值 C / 理论 C = 2^{gap}`，明确标注"理论低估/高估"
   - **δ 族明细表**：切点 k、δ（x/y 十六进制）、Pr[δ]、C_δ、对总相关的贡献（带符号）、累计捕获率；表头注明"长尾合计"
5. 失败/超时给出可读错误

## 6. 数据流

```
前端表单 → POST /analyze/dl-decomposition
              │  起线程跑 sweep（progress_cb 写进度）
              ▼
         作业表 {status: running, progress}
              ▲ 每 2s GET 轮询
              │
         完成后 → {theory(毫秒级，与穷举并行算好), truth, families}
              ▼
         前端渲染对比 + δ 族表
```

理论侧（`theory.py`）是毫秒级的，**在穷举启动前先算完**（不是并发跑），失败则整个作业立即置 `error`，避免白等 2.7 分钟；它不参与进度。

## 7. 误差与边界

| 情形 | 处理 |
|---|---|
| 作业槽被占 | POST 返回 409 + 可读提示"已有 DL 分解作业在运行" |
| 轮数过大（穷举线性变慢） | 前端提示预计耗时；不设硬上限，但进度条让用户可自行中断（关闭页面即可，作业继续到完成） |
| `splitRound` 越界 | 后端 clamp 到 `[1, rounds-1]` |
| 真值 C 接近 0 | 倍数差可能极大，前端以 `2^·` 展示并标注"真值接近 0，比值不稳定" |
| 进程重启 | 作业丢失，GET 返回 404（已知限制，文档注明） |

## 8. 验收基准（硬指标，来自已有复现报告）

输入 `Δ = (8100, 8102)`、`λ = (0008, 0008)`、`r = 4`：

| 量 | 期望值 | 出处 |
|---|---|---|
| 理论 C（矩阵法） | `+0.4250835451` = 2^-1.2342 | 复现报告-SPECK32四轮差分线性 §二 |
| 真值 C（穷举） | `+0.7895876393` = 2^-0.341 | 同上 |
| 倍数差 | 2^0.89（理论**低估**） | 同上 |
| 4 轮差分 trail `(0211,0a04)→(8100,8102)` | 2^-7（33552896/2³²） | 同上 |

**这三条必须逐位对上**，否则说明移植有误。

## 9. 不包含

- ChaCha（后续单独做；其方法侧在 `chacha_method.py`，真值侧需要采样）
- 采样模式（本次只做穷举）
- 结果写入平台的结果历史（`useResultsStore`）——本次结果只在当前页面展示，刷新即丢
- 从差分结果面板"一键带入输入差分"（用户选择了独立模式页）
- 通用化到任意图/任意密码（矩阵法只做 SPECK32）
- 作业持久化与并发多作业

## 10. 测试策略

| 层次 | 内容 |
|---|---|
| 快单测 | `theory.py` 对拍 `C(8100,8102 → 0008,0008, r=4) == 0.4250835451`（容差 1e-9）；轮函数/掩码反推的中间量 |
| 快单测 | `sweep.py` 的累积逻辑：注入 `blocks=2, top_k=5`（只跑 2×2²⁴，秒级）验证 —— ① `corr_sum`/`cnt` 与逐状态手算一致；② `tail.acc == corr_sum − Σ(watched.acc)` 恒等式成立（长尾带符号不丢）；③ 进度回调被调用且单调；④ 候选采样返回的 δ 个数 ≤ `top_k` |
| 快单测 | `jobs.py`：start → 状态 running → 完成 → done；并发第二个作业返回 busy |
| 慢测/手动 | 完整 2³² 穷举（约 2.7 分钟）对拍 `+0.7895876393` —— 标记为 slow，默认不跑 |
| 前端 | `DlDecompositionPanel` 表单校验 + 轮询状态机（用 mock 的 fetch）+ 结果渲染（两个相关度、倍数差、δ 表） |

## 11. 与现有平台的关系

- **不改**现有差分/线性/DLCT 分析器与渲染组件
- 作业机制是平台第一个异步作业，刻意做成最小（约 100 行）：进程内字典 + 信号量 + 两个端点
- 若日后需要"从差分结果带入输入差分"，可在结果面板加一个按钮直接跳到本模式页并预填——本设计已把参数做成纯表单，届时无需改后端
