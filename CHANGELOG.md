# Changelog

本仓库所有值得记录的变更。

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
