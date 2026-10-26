# Changelog

本仓库所有值得记录的变更。

## 2026-10-26

### 变更：DL 研究单作业上限 500 → 5000

- 三切 `deltaItems` / `muItems` 单边上限 256 → 5000，组合数 `MAX_COMBOS` 500 → 5000；
  `delta-dist` / `lin-corr` 的 items 列表与 `deltas` / `extra` 同步放宽。
- 引擎 `cmd/engine` 用统一的 `maxItems = 5000` 校验各列表（需重新执行 `build.sh`）。
- 允许 4 δ × 1000 μ（4000 组合）这类规模一次提交；实际耗时仍按每个 (δ,μ)
  一趟 2³² 中段扫描累计，约 4 小时（r_m=4、24 线程、keyless）。

### 变更：固定路径搜索的概率阈值与轮数联动

- 概率阈值 `2^-N` 真正生效：后端在 CVC 中注入 `total_weight ≤ N`，枚举只搜/只返回
  阈值内轨迹；optimal 模式超过阈值返回无解。删除重复且无效的「权重阈值」控件。
- 删除从未被后端读取的「最大活跃 S-box 数」。
- 搜索深度改为直接绑定密码设置轮数；修改时弹窗确认，确认后同步更新密码轮数。
- 结果页在设置阈值时提示「聚合值只是阈值内轨迹之和」。

### 变更：DL 研究 items 模式（逐候选来源端）

- ① δ / ② μ 候选逐条携带来源 Δ_in / λ_out：精确计数与三切 p/q 各按其来源计算，
  不再要求整批共享一个基准；导入候选按来源追加，可并排比较多个结果。
- ③ 三切只填中段 `r_m`：`r₁/r₂` 取①②来源轮数（只读芯片），组合/结果表按
  `(Δ_in, λ_out)` 来源对两级聚合。
- 引擎 `three-cut` items 路径：p 按 δ 来源 Δ_in 分组、q 按 μ 来源 λ_out 分组，
  b 只依赖 (δ, μ, r_m)；整段 keyless 真值按来源对逐对给出（上限 8 对）。
- 页面状态跨路由缓存（AnalysisLayout 纳入顶层 keep-alive）+ 日志体系完善
  （uvicorn/fastapi 并入 loguru、请求访问日志、作业全生命周期）。

### 变更：三切 p/q 取自 STP 权重或精确枚举

- 三切 items 逐条携带 p(δ)/q(μ)：取值优先级为①②精确枚举值 > 来源 trail 的 STP 权重
  `2^-w`；两者都没有才在引擎内现场补算。q 从 STP 权重取幅值（`c = p·b·q²` 不计符号）。
- 引擎 p/q 阶段按来源组判断：全组带值时完全跳过该阶段的全枚举计数；部分缺失时只对
  缺失项计数，日志标注「N 个用已有值，M 个现场枚举」。
- 结果行新增 `p_source` / `q_source`（`stp` / `exact` / `engine`）；三切结果表与
  ③组合预览表用标签标明每个 p/q 的来源，并在图例中解释。
- 「整段真值」仍为引擎全枚举真值，界面注明它不取自 STP 权重、仅作对照。

### 新增：DL 研究并发 worker 可调（Phase 1）

- ①②③ 的 DL 研究作业都可传 `jobs`（1..CPU 核数），缺省 `min(CPU,12)`；
  启动日志显示 `· 并发 N`。
- runner 为引擎子进程注入 `GOMAXPROCS` / `CRYPT_ENGINE_JOBS`；引擎 `clampJobs`
  读取该值，`GOMAXPROCS` 限制实际并行核数（chunked 扫描仍起 16 个 goroutine）。
- 新端点 `GET /analyze/dl-research/runtime` 返回 `cpu_count/default_jobs/max_jobs`；
  面板步骤条下常驻「并发 worker」输入，值记忆在 localStorage，①②③ 共用。
- 实测同一 delta-dist 作业：1 worker ≈ 100% CPU / 17.1s；4 workers ≈ 399% CPU / 4.3s。

### 新增：DL 研究断点续跑（全部子命令）

- 引擎新增 `internal/ckpt`：chunk 级检查点（flock 独占、原子写、500ms 节流）；
  `correlate` / `delta-dist` / `lin-corr` / `mask-scan` / `three-cut` 全部接入，
  已完成的 chunk 跳过，部分计数/求和从断点恢复。
- 三切逐单元落盘：p/q 来源组、b 组合、totals 来源对、keyed 每 key；
  keyless 与 keyed 路径都可续跑。
- 后端作业元数据持久化到 `CRYPT_JOBS_DIR`（默认 `backend/logs/jobs`）；进程启动时
  把遗留的 `running` 标记为 `interrupted`；新增作业列表 / 续跑 / 丢弃端点。
- 前端「未完成作业」卡片：「继续」沿用当前并发 worker；③ 结果进主面板与历史，
  ①② 候选作业完成后回填 δ/μ 候选表。
- resume 预检参数哈希与检查点锁：参数不符或旧进程仍占用时返回 409，作业保持可重试。
- 真实验收：correlate 与 three-cut 中途 kill 后续跑，结果与完整运行逐位一致。

### 修复（DL 研究审查）

- 混合来源轮数的切点失配告警不再被吞：只要任一来源轮数与 `r₁/r₂` 不一致就提示
  （此前「有一个相等」即静默，部分来源 p/q 恒 0 无提示）。
- items 模式进度归一：delta-dist / three-cut / lin-corr 的分组进度按 chunk 偏移
  累加，不再倒退或超过 100%（此前把候选数当 chunk 偏移），ETA 随之可用。
- 三切提交前校验 δ 非空（此前仅校验 μ，空 δ 会把误导性的引擎错误抛给用户）。
- 「整段真值」来源对超过 8 个时显示截断提示（`pairs_truncated`）；表头恢复
  「keyless」限定；keyed top 表补 Δ_in/λ_out 来源列。
- 组合预览按提示只渲染前 50 条（此前文案说前 50、实际全量渲染）。
- 后端 hex8 校验拒绝空串；three-cut 的 `n`/`topK` 与 correlate 同口径校验；
  items 三切的作业摘要补 pairs/rows/最优 |C|/截断标记。
- 移除 `log_requests` 中 `call_next` 之后读取 `request.body()` 的死分支
  （下游消费请求流后会阻塞）。
- 移除 DL 研究右上「当前配置」摘要栏（不承载操作、白占 264px）；
  `ConfigPageLayout` 在没有 `#summary` 槽时自动切为单栏，结果表获得整行宽度。
- 三切结果表加常驻配色图例与悬停说明：红字=负相关、黑字=正相关、
  黄标=0（p/q 为 0 多为来源轮数与切分不一致）。
- DL 研究①②自定义输入重排：输入框改为白底实边 + 聚焦环，短参数三列紧凑排列，
  手填列表加宽；次级动作按钮统一软青色描边，避免控件与背景融在一起。
- 三切结果明细表新增组级聚合列（浅黄）：p/q/c 后各一列，单元格按 (Δ_in, λ_out) 组合行
  合并（rowspan），显示去重 δ 的 Σp、去重 μ 的 Σq/Σ|q|、Σc 与整段真值 C；
  DL 结果详情对话框加宽到 92%。
- 结果历史导入改为按（来源端, 边界值）聚类：差分 p=Σ2^-w；线性 q=Σc（从 STP 解的
  coeff 模加三元组计算带符号相关度，无 coeff 时用 2^-w 幅值回退并标记无符号）。
  三切默认不再现场精确枚举 p/q（运行设置可显式允许小轮数枚举）。

### 日志可读性（DL 研究）

- 作业日志去掉 job id；启动行改为一行可读配置摘要（轮数/口径/δ×μ/来源对，
  items 三切直接列出 `Δ_in→λ_out` 对）。
- 引擎新增 `group` 事件：每组（Δ_in / λ_out / 来源对）开始前上报当前上下文；
  日志形如 `差分层计数 · Δ_in 2800/0010（1/6） · 3 个 δ（840a8000 …） · 4 轮`。
- 进度里程碑按阶段重置，并带上当前来源对（修复：此前从第二个阶段起不再打印进度）。
- 完成摘要补充实质结果：delta-dist 最大 Pr、lin-corr 最大 |q|、items 三切
  pairs/rows/最优 |C|/截断标记。
- 前端每 2s 的作业轮询 GET 与 CORS 的 OPTIONS 访问日志降到 DEBUG；
  作业完成/失败的重复日志降到 DEBUG，避免刷屏。
- DL 分解作业的启动/完成日志同步去掉 job id。

## 2026-10-24

### 新增：DL 区分器研究流水线（Phase 3）

- 新分析模式「DL 区分器研究」：①差分候选（delta-dist 精确枚举/手填）→ ②线性候选
  （lin-corr 精确 q）→ ③组合计算（直算 correlate 附理论值 / 三切 p·b·q²）→ ④评测对比
  （内置文献基线表：LJC/Bellini/Niu/Gong 与我方配置）。
- correlate 支持 `includeTheory`（复用 dl_decomposition 的论文矩阵法，毫秒级并排对比）。
- 结果组件三形态渲染（等宽数值列、负相关着色、keyed 统计卡）；结果落「分析结果历史」
  （「DL 研究」标签 + 详情分发）。
- 浏览器验收：Δ=0 直算恒等式（C=1，8 轮全枚举 55.6 s）、三切 1+1+1 链路、基线表、历史落库。

### 新增：DL 区分器研究引擎与 API（Phase 2）

SPECK32 差分-线性研究计算整合进平台：Go 引擎（`backend/engine/`）+ `/analyze/dl-research/*` API。

- **Go 引擎**（`./build.sh` 构建 `bin/engine`）：`correlate`（keyless/keyed 全枚举精确相关度）、
  `delta-dist`（δ 分布精确计数，两阶段：2^20 抽样定候选 + 全量精确统计）、`lin-corr`（μ→λ 线性
  相关，一趟 2^32 多 μ）、`mask-scan`（Gram 技巧一趟算全部 weight≤2 掩码）、`three-cut`
  （p·b·q² 三切组装，keyed 按 keyless |c| 预选 top-K 对补 100-key）。stdin JSON / stdout NDJSON。
- **口径**：keyed 默认 100 key、seed=20261008，与实验库 keycal 同批密钥可直接对拍；
  打包约定 packed=(y<<16)|x；keyless=轮密钥全 0（非物理变体，仅参照）。
- **后端**：`services/dl_engine/runner.py` 子进程封装（错误事件/非零退出/stderr 尾部/缺二进制引导）；
  作业表泛化 `job_registry`（DL 分解走兼容 re-export，单槽约束不变）；
  `/analyze/dl-research/{correlate,delta-dist,lin-corr,mask-scan,three-cut,jobs/{id},baselines}`，
  含 409 忙拒、(δ×μ)≤500 组合上限、n≤1000、rounds 1..12 校验。
- **验收**（`pytest -m slow`，9 项全过，与研究数据逐位一致）：keyless 8/9/10 轮
  2^-4.8276 / 2^-6.8295 / 2^-10.7868；keyed 100-key 均值 2^-4.8916；keyindep C1 r=3
  0.968994141（任一 key）；δ=8100/8102 精确计数 33552896（=branches_threshold.json；
  论文 2^-7 为 trail 估计）；q(0000/0002→7020/6020, r=2)=0.5 精确（lin_fixout 的
  0.503906 是 2^12 抽样值）；C11 keyless 2^-16.7948；8 轮最优掩码 (0008,0008) 2^-6.649。
- **基线**：`app/api/dl_baselines.json` 内置文献（LJC/Bellini/Niu/Gong）与我方已发表配置。

## 2026-08-15

### 新增：固定路径差分验证（Fixed-Path Differential Validation）

固定输入差分 ΔX 与输出差分 ΔY，后端枚举所有中间轨迹、计算总概率 `Pr[ΔX→ΔY] = Σ 2^-w`，前端展示路径与概率摘要。

- **后端**
  - `services/fixed_path/`：按 `(domain, engine)` 分派的处理器注册表 + `FixedDifferentialStpHandler`
  - `StpDiffAnalyzer.set_fixed_path()`：逐分支注入输入/输出差分约束（branch 数组 / state 切分），校验分支数，修复「只固定第一个分支」bug
  - `STPSolver.run_fixed_path()`：按中间状态变量阻断枚举轨迹，超时保留部分结果
  - 响应补充 `io_map`（输入/输出节点顺序）与 `round_num`，供前端图可视化
  - `diff_router` 在 `mode='fixed'` 时分派到处理器

- **前端**
  - `FixedModePanel` 重构：只保留差分分析（其余类型灰显预留）、分支数随 `basicParams.branchNum` 动态、高级约束内联进面板、删方法论卡片
  - `diff.ts` 支持 `mode='fixed'` + 固定路径参数
  - `ResultsPanel` 概率摘要区（总概率、轨迹数、不可能差分 banner）

### 新增：差分路径图可视化（Differential Path Graph Visualization）

将固定路径差分轨迹直接标记在 X6 图编辑器上，直观看到差分传播。

- 结果面板「🧭 在图上标记」触发 → 跳转编辑器
- 画布底部浮动条 `PathMarkToolbar`：轮次选择/步进/播放、轨迹切换、活跃并集开关
- 标注：
  - 输入/输出节点边界值徽标
  - 内部传播线中点差分值徽标（`EdgeView.getPointAtRatio(0.5)` + `localToClient`）
  - 活跃节点橙色高亮环（X6 `boundary` tool）
- 实现要点：HTML 覆盖层渲染徽标（规避 X6 自定义 tool 的 Vite 双包问题），平移/缩放时重算位置

### 修复（过程中）

- X6 `ToolsView.ToolItem.define({onRender, update})` 不挂原型方法 → 自定义 tool 改用类 + 原型方法
- Vite 双包问题：深路径导入的 `NodeTool` 注册表与主包预打包实例不一致 → 弃用自定义 tool，改 HTML 覆盖层
- 标注位置：节点身体 → 输入/输出节点 + 传播线（避免与 I/O 视觉错位），边界边去重
