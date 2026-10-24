# SPECK32 区分器研究整合 + 分析模式 UI 重构 设计

日期：2026-10-24
状态：已与用户逐项确认（范围、引擎、导航、三合一深度均定稿）
分支：feature/milp-auto-search 基础上开新分支

## 0. 背景与目标

`/home/asuka/experiment/crypt` 已完成一套 SPECK32 差分-线性区分器研究（03-区分器推进线），
核心成果与工具**尚未进入平台**：

1. **100-key 校准评测**（`keycal/`，Go）：固定 (Δ_in, λ, 轮数) 对 N 个随机 master key
   各做一次全 2^32 精确枚举，输出均值/σ/CI；keyless 口径被证明「既不保数值也不保排序」
   （三次实验 keyless 均排第 1 名），与文献比较必须用 keyed 口径。
2. **掩码搜索/全景**：一趟 2^32 Gram 技巧同时算全部 528 个 weight≤2 掩码；随机采样发现
   掩码空间「双峰孤立」，单比特贪心跨不过峰。
3. **三切拼接**（r₁+r_m+r₂）：p(δ)·b·q(μ)² 组装 10/11 轮相关度，多配置对比表
   （F–I 3+6+2 是第一个 keyed 下量级与符号都对上的配置）。
4. **文献基线推荐总表**：8 轮赢 LJC 1.51×、9 轮落后 Bellini 0.80×、10 轮直比 1.02×。

平台侧 2026-09-20 已整合第一代 DL 分解（keyless 穷举 + M/H 矩阵理论 + δ 族），
`dl_decomposition/` 服务与 `DlDecompositionPanel.vue`。

**用户的最终愿景**（本次确认的原话归纳）：一个通用差分-线性分析流水线——
固定输入差分 + 阈值找差分路径 → 固定输出掩码 + 阈值找线性路径 →
对候选 (输出差分 δ, 输入掩码 μ) 组合计算指定轮数的 DL 相关度 →
也可手动指定 (Δ_in, λ_out) 直接算相关度。**本轮先做 Speck32 适配，接口留通用化扩展点。**

同时用户要求**审阅并优化分析模式的前端布局与 UI**（审阅已完成，结论见 §6）。

## 1. 设计决策（已与用户逐项确认）

| 决策点 | 结论 |
|---|---|
| 整合范围 | ①100-key 校准 ②掩码搜索 ③三切拼接 ④文献基线总表，**全部** |
| 计算引擎 | **Go CLI 子进程**（61.7 s/key 单核 9 轮；Python numpy 同任务要 30+ 分钟，不可行） |
| 新功能形态 | **流水线式**（差分候选→线性候选→组合计算→评测对比），非平铺 tab |
| 导航 | **删 DLCT 前端入口**；auto/fixed/constraint 三页**前端合一**（后端不动） |
| DL 分解页 | 并入新研究模式，作为「理论对比」能力（keyless 穷举 + M/H 矩阵保留复用） |
| 通用化 | 本轮只实现 Speck32；引擎与 API 的 cipher 字段留扩展点，不抽象过度 |
| DLCT 后端 | **保留不删**（API 不破坏、可回滚），仅删前端入口/页面/store |

## 2. 总体架构

```
前端（Vue3 + X6）
├─ 导航：基本参数 | 流程编辑器 | 路径搜索 | DL 区分器研究 | 结果历史
├─ 路径搜索页 PathSearchPanel：场景切换（自动发现/固定路径/约束导向）
│    └─ 三个现有 panel 内容组件化为子区块，后端 API 不动
└─ DL 区分器研究页 DlResearchPanel：四步流水线（§3）

后端（FastAPI）
├─ 现有 diff/linear auto-search API 不动（流水线①②的数据源）
├─ 现有 dl_decomposition 服务不动（theory.py 被流水线③复用）
├─ 新 services/dl_engine/runner.py：Go 子进程封装
├─ 新 api/dl_research_router.py：/dl-research/* 端点
├─ services/job_registry.py：由 dl_decomposition/jobs.py 泛化的作业表
└─ app/data/dl_baselines.json：内置文献基线

计算引擎（Go，新 backend/engine/）
├─ cmd/engine/main.go：CLI，stdin 参数 JSON / stdout NDJSON / 退出码
├─ internal/speck/：Speck32 原语 + 密钥调度（移植 00-前史/speck）
├─ internal/keygen/：可复现 key 生成（移植 keycal/internal/keygen，种子 20261008）
└─ internal/dl/：全枚举相关度 / δ 分布 / Gram 掩码扫描 / p·b·q² 组装
```

### 2.1 引擎子命令

| 子命令 | 输入 | 输出 |
|---|---|---|
| `correlate` | dx,dy,mx,my,rounds, mode=keyless\|keyed, n,seed | keyless：一个 C；keyed：逐 key C + 均值/σ/CI |
| `maskscan` | dx,dy,rounds, mode, weight≤2 全集 + 可选随机采样数 | 全部掩码相关度排序表 |
| `diffprob` | dx,dy,rounds, topk | 第 rounds 轮边界 δ 分布 top-K（p(δ) 精确计数）——候选表精确概率列的数据源 |
| `lincorr` | mx,my,rounds, topk | μ→λ 相关度 top-K（q(μ)）——线性候选表精确相关度列的数据源 |
| `threecut` | dx,dy,mx,my, r1,rm,r2, δ[],μ[], mode,n,seed | 每 (δ,μ) 的 p·b·q² 与 Σ 组装表 |

**协议**：参数从 stdin 读 JSON；stdout 按行输出 NDJSON 事件
`{"type":"progress","done":i,"total":n}` / `{"type":"key_done","i":k,"corr":...}` /
最终 `{"type":"result",...}` 或 `{"type":"error","message":...}`；退出码 0/1。
Python 侧逐行解析驱动作业进度。

**性能基准**（研究侧同机实测）：keyed 61.7 s/key（单核全 2^32，9 轮）；
默认 `--jobs=min(12, NumCPU)`；100-key ≈ 9 分钟。
掩码 Gram 一趟 2^32 同时出全部 528 掩码（研究侧每差分 1616 s 的 numpy 版由 Go 取代）。

### 2.2 作业表

`dl_decomposition/jobs.py` 泛化为 `services/job_registry.py`：
保留「同时 1 个重计算作业」（引擎内部已并行吃满 CPU），
dl_decomposition 的启动/查询端点改走注册表，对外行为不变。
进程内存储、重启即丢的既有限制保留（与现状一致）。

## 3. 流水线四步（前端主线）

**① 差分候选** — 固定 Δ_in + 轮数 + 概率阈值。来源二选一：
调现有差分自动搜索（SAT 枚举，结果即 `result_Speck-32_*.json` 形态）；或手动粘贴 δ 列表
（研究侧 938 对场景）。产出候选 δ 表（概率/权重/勾选）；表内概率可用 `delta-dist`
作业按切点轮精确补全（SAT 给的是单条 trail 估计）。

**② 线性候选** — 固定 λ_out + 轮数 + 相关度阈值。来源同上（现有线性搜索 / 手动 μ 列表）；
相关度列可用 `lin-corr` 作业精确补全。

**③ 组合计算**（核心，两种模式）：
- **三切**：勾选的 (δ,μ) 笛卡尔积 × (r₁,r_m,r₂) → `threecut`；表格含 p、b（keyed 时逐 key
  明细可选展开）、q²、c=p·b·q²、Σ 与捕获率。
- **直算**：手动 (Δ_in, λ_out, 总轮数) → `correlate`，keyless 或 keyed(n,seed)。
- 「理论对比」开关：并排 M/H 矩阵理论值（复用 `dl_decomposition/theory.py`）与 gap_power2。

**④ 评测对比** — 推荐总表视图：内置文献基线 + 用户实测并排（比值/胜负判定/口径备注）；
掩码扫描出全景条形图（双峰可视化）。结果全部落 useResultsStore + ResultsHistory。

步骤可跳过（直算模式 = 跳过①②），步骤条状态在页面内保持。

## 4. API 设计（新 dl_research_router）

| 端点 | 说明 |
|---|---|
| POST `/dl-research/correlate` | 启动直算作业（参数校验同现有 dl-decomposition 风格） |
| POST `/dl-research/mask-scan` | 启动掩码扫描作业 |
| POST `/dl-research/three-cut` | 启动三切作业；(δ×μ) ≤ 500 上限校验 |
| POST `/dl-research/delta-dist` | 启动 `diffprob` 作业（候选 δ 表精确概率列） |
| POST `/dl-research/lin-corr` | 启动 `lincorr` 作业（候选 μ 表精确相关度列） |
| GET `/dl-research/jobs/{id}` | 查询作业（进度/结果/错误），复用注册表 |
| GET `/dl-research/baselines` | 返回内置文献基线 JSON |

参数校验：hex4 字段、轮数范围、组合数上限；非法 400。作业冲突 409（BusyError 语义照旧）。
现有 `/dl-decomposition` 端点保留不动。

## 5. 数据与基线

`app/data/dl_baselines.json` 内置（出处：`区分器改进成果-SPECK32.md` §1–§2 与文献综述）：

| 轮数 | 文献最强 | 数值 | 来源 |
|---|---|---|---|
| 8 | LJC `0040/0000`+`(7020,6020)` | 2^-5.4865 | Lv–Jin–Cui |
| 9 | Bellini | 2^-7.30 | Bellini et al. |
| 10 | Lv–Jin–Cui `0211/0a04`+`(5820,4020)` | 2^-11.58 | Lv–Jin–Cui（我方用 `(7020,6020)` 达 2^-11.5504） |
| 11 | Gong 沙漏重分解 | 2^-15.83 | Gong ASIACRYPT 2025 |

另含校准参照配置（Niu 8 轮 `0211/0a04`+`0008/0008` 等）与我方已发表配置，
字段带 `source`/`note`。100-key 种子固定 20261008，与研究侧同种子可直接对拍。

## 6. UI 重构与美化（含审阅结论）

**审阅发现的问题清单**（全部处理）：
1. 死组件 `components/analysis/AnalysisLayout.vue`（129 行）、`AnalysisTabs.vue`（49 行）→ 删除
2. `ConfigPageLayout.vue` 头部 102 行注释旧模板 → 删除
3. 模式注册表双份（layout/AnalysisLayout.vue modes 数组含未用 desc + router）→
   合并为 `src/config/analysisModes.ts` 单一注册表，router 由此生成
4. `ConfigCard` 展开态 `max-height:1200px`+`overflow:hidden` 裁切隐患 →
   改 `grid-template-rows: 0fr/1fr` 过渡方案
5. DLCT 前端删除（页面/路由/store/api 客户端）；后端 router 保留
6. 三合一：`PathSearchPanel.vue` 顶部 OptionCards 场景切换，三 panel 内容组件化并入

**视觉精修**（不换设计语言，在现有学术风上做）：
- 顶栏 active 指示与分组间距精修；SYS_READY 状态位样式统一
- 卡片间距/圆角/阴影 token 分级，数值列统一等宽字体，正负相关着色
- 结果区与空态（作业未启动时）样式统一；DL 分解页稀疏问题随流水线页自然消化
- 流水线步骤条 + 候选表 + 组装表的表格规范

## 7. 错误处理

- 引擎进程崩溃/超时 → 作业 error + stderr 尾部（截断保留最后 2 KB），前端可重试
- 引擎二进制缺失 → 后端启动探测 + API 明确报错引导（文档写 `make engine` / `go build`）
- (δ×μ) 组合 > 500 → 400 + 前端预警
- keyed n 上限（默认 100，≤ 1000）与 rounds 范围（1..12，同现有）校验
- 作业表 BusyError 409 语义不变

## 8. 测试与验收

**Go 引擎对拍研究基准（硬验收，逐位/逐键一致）**：
- keyless：8 轮 `2800/0010`+`(0008,0008)` 复现 2^-4.828；9 轮 `2800/0010`+`(5820,4020)`
  复现 2^-6.8295；10 轮 `0211/0a04`+`(7020,6020)` 复现 2^-10.787；
  前史 keyindep C1 配置 r=3 全枚举 0.968994141（配置参数从 `00-前史/keyindep` 提取）
- keyed：同种子 100-key 复现 keycal CSV——8 轮 `2800/0010`+`5820/4020` 均值 2^-4.8916、
  σ 7.21%；Niu 8 轮校准 1.017×
- threecut：F–I（`0211/0a04`+`7020/6020`，3+6+2）100-key C11 = -2^-19.2939、
  top10 Σ = -2^-20.193
- maskscan：`0211/0a04` 8 轮 weight≤2 全表与 `mask_gram_0211_0a04.txt` 一致

**Python**：runner NDJSON 解析/超时/取消/错误传播；router 参数校验与 409；
注册表并发约束；现有 dl_decomposition 测试全绿（行为不变）。

**前端**：路径搜索场景切换渲染；流水线步骤流转与跳过；候选勾选 → 组合生成；
作业轮询与错误显示；结果落 ResultsHistory；既有测试全绿。

## 9. 明确不做（本轮）

- ChaCha 等其他密码（cipher 字段扩展点保留）
- 分支数预筛实验（`分支数能否当聚合预筛`）
- 路径搜索后端三合一
- DLCT 后端删除
- 研究侧 keycal 的 wht/screen 等研究专用子命令（只移植 5 个引擎子命令所需内核）

## 10. 实施分期（供 writing-plans 排序参考）

1. **Phase 1 — UI 重构与清理**：analysisModes 注册表、删死代码/DLCT 前端、路径搜索三合一、
   ConfigCard 折叠修复、视觉精修。独立可交付，先行。
2. **Phase 2 — Go 引擎 + 后端**：engine 模块（speck/keygen/dl 内核 + 5 子命令）、runner、
   job_registry、dl_research_router、基线 JSON、对拍测试。
3. **Phase 3 — 流水线前端**：DL 区分器研究页四步、结果组件、ResultsHistory 接入、E2E。

Phase 2/3 可部分并行（API 契约先定）；Phase 1 与 2 完全独立。
