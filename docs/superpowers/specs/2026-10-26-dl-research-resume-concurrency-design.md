# DL 研究：可调并发与 chunk 级断点续跑设计

日期：2026-10-26
状态：已确认设计；Phase 1（并发）先实施，Phase 2（续跑）随后。

## 背景与现状

- 作业表 `backend/app/services/job_registry.py` 纯内存，后端重启即丢失；前端轮询得到 404。
- 引擎 `backend/engine/cmd/engine/main.go` 每个子命令一个子进程；内核按 16 个 chunk
  （`chunksX=16`，每块 2^28 状态）并行穷举，只上报进度，没有断点。
- 并发上限写死在 `clampJobs()`：`min(NumCPU, 12)` 个 goroutine；keyed / b 阶段用信号量，
  chunked 扫描固定起 16 个 goroutine。
- 用户诉求：
  1. 任务进程中断（跨后端/电脑重启）后能从断点继续；
  2. 每次作业可自由设置并发 worker 数，夜间降低 CPU 占用与风扇噪声。

## 目标 / 非目标

目标：
- Phase 1：所有 DL 研究作业（correlate / delta-dist / lin-corr / mask-scan / three-cut）
  可按作业设置并发 worker 数，立即生效，参数随作业落盘。
- Phase 2：后端重启后，未完成作业以「已中断」出现；手动点「继续」从 chunk 级断点续跑，
  结果与不中断运行逐位一致。

非目标：
- 不做跨作业的结果缓存复用（不同 job / 不同参数不共享断点）。
- 不自动恢复作业（避免夜间重启后突然满载）。
- 不改 DL 分解（Python sweep）作业的恢复语义（可后续复用同一作业表能力）。

## Phase 1：可调并发

### 后端

- 新端点 `GET /analyze/dl-research/runtime`：
  `{ "cpu_count": N, "default_jobs": min(N,12), "max_jobs": N }`。
- 所有作业启动端点接受可选 `jobs`（整数，1..cpu_count）；缺省 `min(cpu_count,12)`；
  非法值 400。`params["jobs"]` 随作业保存并出现在启动日志摘要（`· 并发 N`）。
- `services/dl_engine/runner.py`：`run_engine` 从 `params["jobs"]` 读取，子进程环境注入
  `GOMAXPROCS=<n>` 与 `CRYPT_ENGINE_JOBS=<n>`。`jobs` 不参与结果，只影响调度。

### 引擎

- `clampJobs()`：未显式传值时优先读 `CRYPT_ENGINE_JOBS`，否则沿用 `min(NumCPU,12)`；
  显式值上限为 `NumCPU`。chunked 扫描仍起 16 个 goroutine，但由 `GOMAXPROCS` 限制实际
  并行核数；keyed / b 阶段的信号量直接用该值。
- `main()` 启动时若 `CRYPT_ENGINE_JOBS` 合法，调用 `runtime.GOMAXPROCS(n)`，保证直接跑
  CLI 时同样受限。

### 前端

- `dlResearch.ts` 增加 `getRuntime()` 与 `jobs?: number` 参数（correlate / delta-dist /
  lin-corr / three-cut / mask-scan）。
- DL 研究面板步骤条下加常驻「运行设置」：
  `并发 worker [n]`（1..max_jobs），提示「越大越快，CPU 占用/风扇噪声越大」。
  初始值取 `default_jobs`，用户修改后写 localStorage；①②③ 作业与 Phase 2 的 resume
  都使用该值。
- 启动摘要/结果页不新增并发展示（日志里有）。

### Phase 1 验收

- 后端：`jobs` 缺省/边界/非法值；`/runtime` 形状；runner 注入环境变量。
- Go：`clampJobs` 读环境变量、上限 NumCPU、缺省值。
- 前端：运行设置随请求下发；改值后 payload 变化；localStorage 记忆。
- 实测：同一作业 `jobs=1/4/8` 的 CPU 占用与耗时对比，确认核数受控、结果一致。

## Phase 2：chunk 级断点续跑

### 引擎检查点

- 位置：`CRYPT_ENGINE_CHECKPOINT` 环境变量指定（后端按 job id 传入）。
- 内容：`version / subcommand / params_hash / 已完成 chunk 集合 / 各阶段部分计数与求和`。
  写盘原子（`.tmp` + rename），约 500ms 合并写一次；状态变更与退出前强制 flush。
- 统一 chunk 调度器：把长扫描拆成 `(stage, unit, chunk)` 任务，用 `jobs` 个 worker 执行；
  每个任务完成后合并部分结果并标记完成。覆盖：
  - correlate keyless / c_total：每 chunk eq；
  - correlate keyed：每 (key, chunk)；
  - delta-dist：每 (来源组, chunk) 逐候选计数；
  - lin-corr：每 (λ 组, chunk) 逐 μ 和；
  - mask-scan：每 chunk 的 `s[32] / g[32][32] / exSums`；
  - three-cut：p/q 按 (来源组, chunk)，b 按 (组合, chunk)，totals 按 (来源对, chunk)，
    keyed 按 (key, chunk)。
- 启动时若 checkpoint 存在且 `params_hash` 匹配：跳过已完成 chunk，合并部分量继续；
  哈希不匹配报错，不静默重跑；损坏则忽略并从头跑。
- `.lock`（flock + PID）防止两个引擎写同一检查点；旧进程仍持锁时拒绝 resume。

### 后端作业持久化

- `job_registry` 写 `backend/logs/jobs/<id>.job.json`：参数、状态、进度、阶段、note、
  checkpoint 路径、时间戳。进度写盘节流 ~2s；状态变化立即写。
- 启动时 `load()`：`running` → `interrupted`；结果大对象不随元数据加载。
- `GET /analyze/dl-research/jobs?status=interrupted` 列出可恢复作业。
- `POST /analyze/dl-research/jobs/{id}/resume`（可带 `{jobs}`）：复用同一 job id 与
  checkpoint，按持久化参数重建 runner（保留 correlate 的 `includeTheory` 后处理）。
- `DELETE /analyze/dl-research/jobs/{id}`：丢弃元数据 + checkpoint（日志保留）。
- 手动恢复：前端「未完成作业」卡片（无中断作业时不显示），展示时间、参数摘要、阶段/进度、
  断点时间、「继续 / 丢弃」；继续使用当前并发 worker 值。

### Phase 2 验收

- Go 单测：chunk 跳过/合并、原子写、哈希不匹配、锁冲突。
- slow 验收：每个子命令中途 kill，resume 后结果与完整运行逐位一致。
- 后端：持久化/reload 标记 interrupted、resume 端点重建 runner、并发覆盖。
- 前端：中断列表、继续/丢弃、恢复后轮询进入 running/done。

## 实施顺序

1. Phase 1 并发控制（本阶段）：后端 runtime 端点与校验 → runner 环境注入 → 引擎
   `clampJobs`/GOMAXPROCS → 前端运行设置 → 测试与实测。
2. Phase 2 断点续跑：统一 chunk 调度器 + correlate/three-cut 主路径 → 其余子命令 →
   作业持久化与 resume 端点/UI → 中途中止逐位一致性验收。

## 风险

- Phase 2 改动面大：所有内核都要暴露 chunk 状态；用统一调度器和逐位一致性验收控制风险。
- 跨重启的孤儿进程：依赖 pipe 关闭后自然退出 + flock；resume 遇到锁冲突给出明确提示。
- 并发参数只影响调度，不参与 `params_hash`。
