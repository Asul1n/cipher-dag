# Changelog

本仓库所有值得记录的变更。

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
