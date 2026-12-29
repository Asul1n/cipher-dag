# CipherDAG 架构重构设计文档（Milestone 1–3）

> **定位**：面向 ARX 对称密码的**可视化零代码密码分析与异步计算平台**（支持差分 / 线性 / 不可能差分 / 零相关 / 固定路径 / 差分-线性研究）。  
> **目标**：把当前原型重构为**分层清晰、强类型、可测试、可观测、可一键部署**的工程级全栈系统，同时覆盖「DAG 编译器 + Go 高并发引擎 + 可恢复异步任务运行时」三大核心技术深水区。

---

## 1. 总体架构与核心设计原则

### 1.1 现存架构痛点（重构动因）

1. **后端图编译器分裂**：`BaseAnalyzer` 与 `BaseGraphParser` 两套基类并存；5 个分析器各自拼接约束字符串，缺少中间表示（IR）；`StpImpossibleAnalyzer` 与 `StpZeroCorrelationAnalyzer` 约束未写入最终 CVC。
2. **包结构与工程底座混乱**：`backend/app/` 使用顶层导入，测试分别使用 `app.*` 和 `backend.app.*`，依赖 `sys.modules` 别名 hack；`requirements.txt` 残缺、`Dockerfile` 不可构建；前端 `vue-tsc` 存在 93 个错误、残留未卸载的 `@vue-flow/*`。
3. **Go 引擎单文件膨胀与断点隐患**：`cmd/engine/main.go` 单文件近 1,600 行；`delta.go` / `lincorr.go` / `maskscan.go` 恢复断点未判 `st.Done[c]`，导致中断续跑清空进度；缺少 `context` 取消与 `SIGTERM` 优雅落盘。
4. **异步调度能力受限**：`job_registry` 停留在进程内存字典 + 单槽 `Semaphore(1)`，不支持取消、不支持排队、前端靠每 2s HTTP 轮询刷进度；固定路径 STP 求解绕过总超时 `_deadline`。

### 1.2 重构后的目标系统架构

```mermaid
flowchart TB
    subgraph FE["Frontend (Vue 3 + TypeScript + AntV X6 + ECharts)"]
        DAG["DAG 可视化编辑器 (AntV X6)<br/>组件拖拽 · 端口校验 · 路径高亮覆盖层"]
        PANELS["分析工作台<br/>路径搜索 · 固定路径 · 不可能/零相关 · DL研究"]
        MON["任务中心 & 结果历史<br/>EventSource (SSE) 实时进度 · 取消/续跑 · 历史对比"]
    end

    subgraph API["Backend Control Plane (FastAPI · 标准 Python 包 cipher_dag)"]
        REST["REST API + SSE Stream<br/>/api/v1/analyze/* · /api/v1/jobs/* · /api/v1/results/*"]
        COMP["ARX DAG 编译器 (M2)<br/>Graph Validator → ARX-IR (SSA) → STP/MILP Backends"]
        SCHED["异步作业运行时 (M3)<br/>SQLite WAL 状态机 · Worker 调度 · 取消/续跑 · SSE Broker"]
        STORE["结果与轮函数仓储<br/>SQLite WAL (results / jobs / job_events)"]
    end

    subgraph COMPUTE["Compute Backends"]
        STP["STP / SMT Solver<br/>Unified Deadline + Search Strategies"]
        MILP["MILP Solver (PuLP / CBC)"]
        GO["Go 并行计算引擎 (M3)<br/>模块化包 · Context 优雅停机 · Chunk 断点 · pprof 优化"]
    end

    FE <-->|"HTTP JSON + SSE (EventSource)"| REST
    REST --> COMP
    REST --> SCHED
    REST --> STORE
    COMP --> STP
    COMP --> MILP
    SCHED -->|"stdin JSON / stdout NDJSON + SIGTERM"| GO
    SCHED <--> STORE
```

---

## 2. 目标目录结构（Target Directory Layout）

重构完成后，仓库采用清晰的多语言 Monorepo 结构，消灭三套 Python 导入前缀和散落的临时目录：

```text
cipher-dag/
├── .github/
│   └── workflows/
│       └── ci.yml                       # [M1] Go test + pytest + vitest + vue-tsc + Docker lint
├── docker/
│   ├── backend.Dockerfile               # [M4] 多阶段构建：Go builder + Python/STP runtime
│   ├── frontend.Dockerfile              # [M4] Node build + Nginx 静态托管与反向代理
│   └── docker-compose.yml               # [M4] 一键拉起全栈服务
├── docs/
│   ├── architecture/
│   │   └── refactor-m1-m3-design.md     # 本文档
│   └── benchmarks/                      # [M3] Go 引擎 benchmark 与 pprof 优化报告
├── backend/
│   ├── pyproject.toml                   # [M1] 唯一依赖与构建/pytest/ruff 配置（替代残缺 requirements.txt）
│   ├── src/
│   │   └── cipher_dag/                  # [M1] 统一根包名，彻底消除 sys.modules hack
│   │       ├── __init__.py
│   │       ├── main.py                  # FastAPI lifespan（初始化 DB/恢复中断作业/优雅停机）
│   │       ├── config.py                # Pydantic Settings（CORS / DB / Engine Path / Log）
│   │       ├── logging.py               # Loguru + Uvicorn 拦截配置
│   │       ├── api/                     # 薄路由层（只做参数校验、调用 Service、映射 HTTP）
│   │       │   ├── v1/
│   │       │   │   ├── router.py
│   │       │   │   ├── analysis.py      # /differential, /linear, /impossible, /zero-correlation
│   │       │   │   ├── dl_research.py   # /dl-research/*
│   │       │   │   ├── jobs.py          # [M3] GET/POST/DELETE /jobs, GET /jobs/{id}/events (SSE)
│   │       │   │   ├── results.py       # /results/*
│   │       │   │   ├── roundfunc.py     # /roundfunc/*
│   │       │   │   └── sbox.py          # /sbox/*
│   │       │   └── compat.py            # 旧路径 /analyze/* 兼容转发（避免前端过渡期断链）
│   │       ├── compiler/                # [M2] ARX DAG 编译器核心（替代原分裂的 5 个 Analyzer）
│   │       │   ├── ir.py                # 不可变 SSA 中间表示：IRType, IRValue, IRNode, IRProgram
│   │       │   ├── validator.py         # 拓扑排序(Kahn)、环检测、端口校验、位宽推导
│   │       │   ├── lowering.py          # CipherGraph + RoundSchedule → ARX-IRProgram 展开
│   │       │   ├── constraints.py       # 用户位约束、固定端约束、不可能/零相关边界注入
│   │       │   └── backends/
│   │       │       ├── base.py          # ConstraintBackend 抽象协议
│   │       │       ├── stp_diff.py      # ARX-IR → STP CVC (Differential / Impossible)
│   │       │       ├── stp_linear.py    # ARX-IR → STP CVC (Linear / Zero-Correlation)
│   │       │       └── milp_diff.py     # ARX-IR → PuLP MILP Model
│   │       ├── solvers/                 # [M2] 求解器与策略层（统一 Deadline 控制）
│   │       │   ├── base.py              # DeadlineContext, SolveResult, SolverError
│   │       │   ├── stp.py               # STPSolver（Single / Binary-Optimal / TwoPass-AllSAT / Fixed）
│   │       │   ├── milp.py              # MilpSolver
│   │       │   └── registry.py          # SearchRegistry
│   │       ├── runtime/                 # [M3] 异步作业运行时
│   │       │   ├── models.py            # JobStatus 枚举、JobRecord、JobEvent
│   │       │   ├── store.py             # SQLite WAL 持久化（jobs / job_events / results）
│   │       │   ├── scheduler.py         # 作业队列、状态机转换、取消与崩溃恢复
│   │       │   ├── broker.py            # 进程内 Pub/Sub（驱动 SSE 实时推流）
│   │       │   └── engine_runner.py     # Go 引擎子进程封装（NDJSON 解析 + SIGTERM 优雅中断）
│   │       ├── domain/                  # 领域服务（S-Box / 轮函数预设 / 线性相关符号聚合 / DL 分解）
│   │       │   ├── presets/             # 内置 ARX 预设：Speck32/64, LEA-128, XTEA 等
│   │       │   ├── sbox.py
│   │       │   ├── linear_corr.py
│   │       │   └── dl_decomp.py
│   │       └── schemas/                 # 纯 Pydantic v2 DTO（全量使用 ConfigDict）
│   ├── engine/                          # [M3] Go 计算引擎（拆分原 1598 行 main.go）
│   │   ├── go.mod
│   │   ├── build.sh
│   │   ├── cmd/engine/main.go           # 仅保留 ~80 行：子命令分发 + signal.NotifyContext
│   │   └── internal/
│   │       ├── protocol/                # NDJSON EventWriter、ProgressGroup、参数校验
│   │       ├── ckpt/                    # Chunk 检查点（修复双 Close、flock 跨平台锁）
│   │       ├── speck/                   # Speck32 原语、chunked 相关度、benchmark
│   │       ├── dl/                      # delta-dist / lin-corr / mask-scan（修复 st.Done[c] 判空与除零）
│   │       ├── keygen/                  # 确定性密钥生成器
│   │       └── tasks/                   # 按子命令拆文件：correlate.go, deltadist.go, lincorr.go, maskscan.go, threecut.go
│   └── tests/                           # 统一使用 `from cipher_dag...` 导入
│       ├── unit/
│       ├── integration/
│       └── acceptance/                  # @pytest.mark.slow
├── frontend/
│   ├── package.json                     # [M1] 移除废弃 @vue-flow/*
│   └── src/
│       ├── api/
│       │   ├── client.ts                # [M1] 唯一 Axios 实例（读 VITE_API_BASE_URL + 统一错误处理）
│       │   ├── jobs.ts                  # [M3] SSE EventSource 客户端（断线重连 + 轮询降级）
│       │   └── ...                      # 清理死代码 anf.ts
│       ├── components/                  # 修复 DlResearchResult.vue 等类型与边界问题
│       ├── composables/                 # 修复 useRadialMenu.ts、useExportGraph.ts
│       ├── stores/                      # 对齐 AnalysisResult / ResultsHistory 完整类型定义
│       └── views/
├── CLAUDE.md
├── CHANGELOG.md
└── README.md
```

> **迁移策略（避免大爆炸断链）**：
> - **M1** 先在原地修复所有 P0/P1 Bug、收口 `pyproject.toml` 和前端类型/测试，保证 CI 全绿；
> - **M2** 引入 `compiler/` 新管线并用 Golden Tests 与旧 `StpDiffAnalyzer`/`StpLinearAnalyzer` 输出逐一对照，验收通过后再删除旧分析器；
> - **M3** 拆分 Go 引擎并上线 `runtime/` 状态机与 SSE，旧轮询接口保留兼容直到前端切换完成。

---

## 3. Milestone 2 核心设计：ARX DAG 编译器与 IR 数据结构

### 3.1 编译管线全景

```mermaid
flowchart LR
    A["CipherRequest<br/>(前端 X6 JSON + RoundSchedule)"] --> B["Stage 1: Validator<br/>环检测 · 端口校验 · 位宽推导"]
    B --> C["Stage 2: Lowering<br/>多轮展开 · 轮间状态绑定<br/>生成 SSA 不可变 ARX-IR"]
    C --> D["Stage 3: Boundary Pass<br/>注入用户位约束 / 固定端<br/>/ 不可能差分 / 零相关边界"]
    D --> E1["StpDiffBackend<br/>→ CVC (Diff / Impossible)"]
    D --> E2["StpLinearBackend<br/>→ CVC (Linear / ZeroCorr)"]
    D --> E3["MilpDiffBackend<br/>→ PuLP Model"]
    E1 & E2 --> F1["STPSolver<br/>(统一 Deadline 预算)"]
    E3 --> F2["MilpSolver"]
```

### 3.2 核心 IR 数据结构（`compiler/ir.py`）

使用不可变 `dataclass(frozen=True)` 描述**单静态赋值（SSA）**形式的多轮计算图。每个中间值全局唯一、带明确位宽，彻底消除各分析器里手拼字符串变量名导致的错位：

```python
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Literal, Mapping, Tuple


class OpKind(str, Enum):
    """标准 ARX/SPN 密码原语算子集合。"""
    PLAIN_IN = "plain_in"      # 轮输入端口（第 1 轮为全局明文差分/掩码）
    PLAIN_OUT = "plain_out"    # 轮输出端口（第 R 轮为全局密文差分/掩码）
    KEY = "key"                # 轮密钥（差分/线性下按规则吸收或忽略）
    CONST = "const"            # 常量（差分下传播为 0）
    XOR = "xor"                # 按位异或（差分：确定性；线性：分叉约束）
    MODADD = "modadd"          # 模 2^n 加法（非线性，产生权重变量）
    ROTATE = "rotate"          # 循环移位（props: direction, offset）
    SHIFT = "shift"            # 逻辑移位（props: direction, offset）
    SBOX = "sbox"              # S-Box（props: table / preset）
    PERMUTE = "permute"        # 比特置换（props: table）
    SPLIT = "split"            # 高低位拆分（预留 Feistel/大分组扩展）
    CONCAT = "concat"          # 拼接


@dataclass(frozen=True)
class IRValue:
    """SSA 值句柄：在整份 IRProgram 内唯一标识一个位向量变量。"""
    name: str                  # 规范名，如 "input1_r1", "v_modadd_n3_r2", "output2_r4"
    width: int                 # 比特宽度（如 16 / 32 / 64），由 Validator 推导并强校验
    round_idx: int             # 所属轮次（1-based）
    source_node_id: str        # 溯源回前端 X6 节点 ID（用于路径高亮回显）
    role: Literal["input", "output", "intermediate", "key", "const"]


@dataclass(frozen=True)
class IRNode:
    """单条 SSA 指令：outputs = op(inputs, attrs)。"""
    id: str                    # 全局唯一指令 ID，如 "r2:n3"
    op: OpKind
    round_idx: int
    inputs: Tuple[IRValue, ...]
    outputs: Tuple[IRValue, ...]
    attrs: Mapping[str, Any] = field(default_factory=dict)
    source_node_id: str = ""   # 对应画布节点 ID，便于错误定位与前端映射


@dataclass(frozen=True)
class IRRound:
    """单轮拓扑有序指令块。"""
    round_idx: int
    template_index: int        # 对应 roundFunctions[] 中的轮函数模板下标
    inputs: Tuple[IRValue, ...]   # 按分支号 1..branch_num 严格排序
    outputs: Tuple[IRValue, ...]  # 按分支号 1..branch_num 严格排序
    nodes: Tuple[IRNode, ...]     # 已按 Kahn 拓扑排序，保证先定义后使用


class BoundaryKind(str, Enum):
    """边界与用户约束语义类型。"""
    NONZERO_INPUT = "nonzero_input"      # 至少一个输入分支非零（自动搜索）
    FIXED_VALUE = "fixed_value"          # 整字固定值（固定路径 / 不可能差分 / 零相关）
    FIXED_BITS = "fixed_bits"            # 逐比特固定/自由掩码（高级约束系统）
    WEIGHT_UPPER = "weight_upper"        # total_weight <= N（概率/相关度阈值剪枝）


@dataclass(frozen=True)
class IRConstraint:
    """后端无关的声明式边界约束。"""
    kind: BoundaryKind
    targets: Tuple[IRValue, ...]         # 涉及的 SSA 变量
    hex_value: str | None = None         # FIXED_VALUE 时使用
    bit_map: Mapping[int, int] = field(default_factory=dict)  # FIXED_BITS: {pos: 0|1}
    bound: int | None = None             # WEIGHT_UPPER 时使用


@dataclass(frozen=True)
class IRProgram:
    """完整的多轮密码分析中间表示，直接作为各求解后端的唯一输入。"""
    algorithm_name: str
    block_size: int
    branch_num: int
    word_width: int
    round_num: int
    rounds: Tuple[IRRound, ...]
    # 显式轮间连接：(prev_round_output, next_round_input)
    round_links: Tuple[Tuple[IRValue, IRValue], ...]
    constraints: Tuple[IRConstraint, ...]
    # 前端路径可视化所需的端口映射（直接从 IR 推导，不再由各 handler 各自拼接）
    io_map: Mapping[str, Tuple[str, ...]]
```

### 3.3 为什么这套 IR 能一次性根治旧架构顽疾？

1. **彻底修复不可能差分 & 零相关分析**：
   - 不再维护残缺的 `StpImpossibleAnalyzer` 和 `StpZeroCorrelationAnalyzer`；
   - `impossible` = `IRProgram` 附加首轮 `FIXED_VALUE(input_diff)` + 末轮 `FIXED_VALUE(output_diff)` → 走 **`StpDiffBackend`** → `STPSolver(SINGLE)` → **`is_impossible = (solve_status == UNSAT)`**；
   - `zero_correlation` = `IRProgram` 附加首轮 `FIXED_VALUE(input_mask)` + 末轮 `FIXED_VALUE(output_mask)` → 走 **`StpLinearBackend`** → `STPSolver(SINGLE)` → **`is_zero_correlation = (solve_status == UNSAT)`**（同时修正原先 `SAT`/`UNSAT` 反转的 Bug）。
2. **统一的前端校验与可读报错**：
   - `validator.py` 在编译前执行 Kahn 拓扑排序并检查 `len(order) < len(nodes)`（明确报出环路节点名）、检查 `MODADD`/`XOR` 入度 ≥ 2、检查 `ROTATE` 偏移量合法性、自动推导并验证分支位宽一致性，给出结构化 `CompileDiagnostic(node_id, code, message)`，前端可直接高亮出错节点。
3. **求解器总超时预算强制生效**：
   - `STPSolver` 所有公开方法（`solve_single`、`solve_optimal`、`solve_all_sat`、`solve_fixed_path`）统一接收 `DeadlineContext(timeout_s)`，不再允许绕过 `solve()` 导致 `_deadline is None`。

---

## 4. Milestone 3 核心设计：Go 引擎模块化与优雅停机

### 4.1 拆分原 `main.go`（1,598 行 → 职责清晰的内聚包）

| 包路径 | 职责 | 关键改进 |
|---|---|---|
| `cmd/engine/main.go` | CLI 入口（~80 行） | 使用 `signal.NotifyContext(ctx, os.Interrupt, syscall.SIGTERM)` 注入全局 `ctx` |
| `internal/protocol` | NDJSON `EventWriter`、`ProgressGroup`、统一十六进制/范围参数校验 | 增加 `threshold` / `topk` / `rounds` 边界校验，彻底杜绝 `SampleCandidates` 除零 panic |
| `internal/ckpt` | 原子检查点（`tmp + rename`）、500ms 节流、跨平台文件锁 | 修复 `unlock` 与 `Close` 重复关闭 fd；支持优雅取消前强制 `Flush()` |
| `internal/dl` | `DeltaCountState`、`LinCorrState`、`MaskScanState` | **修复 P0 断点 bug**：只校验 `st.Done[c] == true` 的 chunk；支持 `ctx.Err()` 检查停止派发新 chunk；所有 $2^{32}$ 测试加 `testing.Short()` 保护 |
| `internal/tasks` | 5 个子命令各独立一文件 | 消除 `main.go` 巨石结构，每文件 < 250 行 |

### 4.2 优雅取消与断点续跑时序

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant API as FastAPI Runtime
    participant GO as Go Engine (subprocess)
    participant CK as Checkpoint (.ckpt.json)

    FE->>API: POST /api/v1/jobs/{id}/cancel
    API->>API: 状态迁移 RUNNING → CANCELLING (SQLite)
    API->>GO: send SIGTERM
    GO->>GO: ctx cancel → 停止派发新 chunk<br/>等待当前 in-flight chunk 完成
    GO->>CK: store.Flush() 原子落盘 (tmp → rename)
    GO-->>API: stdout: {"type":"cancelled","completed_chunks":11,"total_chunks":16}
    GO->>GO: exit(0) (释放 flock)
    API->>API: 状态迁移 CANCELLING → INTERRUPTED<br/>保留 checkpoint 供后续 resume
    API-->>FE: SSE event: cancelled
```

### 4.3 Go 性能分析与压测基线（直接对应简历技能）

在 `internal/dl` 和 `internal/speck` 补齐基准测试，输出可复现的压测报告至 `docs/benchmarks/`：
- `go test -bench=. -benchmem -cpuprofile=cpu.prof -memprofile=mem.prof ./internal/dl ./internal/speck`
- 重点优化目标：`delta.go` 热循环内 `candIdx[Pack(...)]` 的 Go map 查询（当候选数小或固定时可用排序切片/开放寻址哈希表或位图过滤降分支开销），记录优化前后的 `ns/op`、`B/op`、`allocs/op` 与 1/2/4/8 核扩展曲线。

---

## 5. Milestone 3 核心设计：SQLite WAL 作业状态机 & SSE 协议

### 5.1 作业生命周期状态机

```mermaid
stateDiagram-v2
    [*] --> QUEUED : POST /api/v1/jobs (入队落库)
    QUEUED --> RUNNING : Scheduler 分配并发槽位
    QUEUED --> CANCELLED : 用户取消未开始作业

    RUNNING --> DONE : 引擎输出 result 且退出码 0
    RUNNING --> FAILED : 引擎输出 error / 非零退出 / 超时
    RUNNING --> CANCELLING : POST /jobs/{id}/cancel (发 SIGTERM)
    RUNNING --> INTERRUPTED : 后端进程异常重启 (启动自检迁移)

    CANCELLING --> INTERRUPTED : 优雅落盘 checkpoint 退出 (可续跑)
    CANCELLING --> CANCELLED : 无断点或用户强制终止 (不续跑)
    CANCELLING --> FAILED : SIGTERM 超时(10s) 后 SIGKILL 强杀

    INTERRUPTED --> QUEUED : POST /jobs/{id}/resume (复用原 job_id 与 ckpt)
    INTERRUPTED --> [*] : DELETE /jobs/{id} (清理元数据与 ckpt)
    DONE --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

### 5.2 SQLite WAL 持久化 Schema（`runtime/store.py`）

单库 `PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA foreign_keys=ON;` 统一管理三张核心表：

```sql
-- 1. 作业表：记录完整生命周期与可恢复参数
CREATE TABLE IF NOT EXISTS jobs (
    id              TEXT PRIMARY KEY,
    kind            TEXT NOT NULL,          -- 'dl:correlate' | 'dl:three-cut' | 'stp:fixed' | ...
    status          TEXT NOT NULL,          -- QUEUED|RUNNING|CANCELLING|INTERRUPTED|CANCELLED|DONE|FAILED
    params_json     TEXT NOT NULL,          -- 规范化计算参数
    params_hash     TEXT NOT NULL,          -- SHA-256 指纹（续跑一致性校验）
    params_summary  TEXT NOT NULL,          -- 一行可读摘要
    checkpoint_path TEXT,                   -- Go 引擎 .ckpt.json 路径
    progress        REAL NOT NULL DEFAULT 0.0,
    stage           TEXT,
    note            TEXT,
    result_id       TEXT,                   -- 完成后关联 results.id
    error_message   TEXT,
    worker_pid      INTEGER,                -- 运行中子进程 PID（用于取消/防孤儿）
    created_at      TEXT NOT NULL,
    started_at      TEXT,
    updated_at      TEXT NOT NULL,
    finished_at     TEXT
);
CREATE INDEX IF NOT EXISTS idx_jobs_status_created ON jobs(status, created_at DESC);

-- 2. 作业事件流表：支持 SSE Last-Event-ID 断线补发与事后回放
CREATE TABLE IF NOT EXISTS job_events (
    seq             INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id          TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    event_type      TEXT NOT NULL,          -- stage|group|progress|key_done|warning|result|error|cancelled
    payload_json    TEXT NOT NULL,
    created_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_job_events_job_seq ON job_events(job_id, seq);

-- 3. 结果历史表（沿用并增强现有 results.db，按 id / content_hash 幂等去重）
CREATE TABLE IF NOT EXISTS results (
    id              TEXT PRIMARY KEY,
    job_id          TEXT,                   -- 可选关联来源作业
    kind            TEXT NOT NULL,
    created_at      TEXT NOT NULL,
    algorithm       TEXT,
    rounds          INTEGER,
    status          TEXT,
    execution_time  REAL,
    paths_count     INTEGER,
    summary         TEXT,
    content_hash    TEXT NOT NULL,
    payload_json    TEXT NOT NULL,
    size_bytes      INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_results_created ON results(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_results_kind    ON results(kind, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_results_hash    ON results(content_hash);
```

### 5.3 REST + SSE 实时事件流协议

#### REST 端点一览
| 方法与路径 | 说明 | 状态码 |
|---|---|---|
| `POST /api/v1/dl-research/{subcommand}` | 创建并入队作业（支持队列，不再动辄 409 拒绝；超队列上限返 `429`） | `202 Accepted` → `{"job_id", "status": "QUEUED"}` |
| `GET /api/v1/jobs` | 分页列出作业（按 `status` / `kind` 筛选） | `200 OK` |
| `GET /api/v1/jobs/{id}` | 获取作业当前快照（进度、阶段、结果引用） | `200 OK` / `404` |
| `GET /api/v1/jobs/{id}/events` | **SSE 实时事件流**（支持 `Last-Event-ID` 断点续传） | `200 OK` (`text/event-stream`) |
| `POST /api/v1/jobs/{id}/cancel` | 请求优雅取消（`QUEUED` 直接取消；`RUNNING` 切 `CANCELLING` 发 `SIGTERM`） | `202 Accepted` / `409` |
| `POST /api/v1/jobs/{id}/resume` | 续跑 `INTERRUPTED` 作业（预检参数哈希与检查点锁） | `202 Accepted` / `409` |
| `DELETE /api/v1/jobs/{id}` | 删除非运行中作业及其检查点 | `200 OK` / `409` |

#### SSE 帧格式规范（`Content-Type: text/event-stream; charset=utf-8`）

1. **连接建立与历史补发**：
   - 客户端连接 `GET /api/v1/jobs/{id}/events`，若带请求头 `Last-Event-ID: <seq>`（或查询参数 `?after=<seq>`），服务端先按 `seq > after` 顺序回放 `job_events` 中未收到的事件，再订阅内存 `JobEventBroker` 接收实时推送；
   - 若作业已进入终态（`DONE` / `FAILED` / `INTERRUPTED` / `CANCELLED`），回放完最后一条终态事件后主动关闭连接，避免前端无限重连。
2. **标准事件帧示例**：
   ```text
   id: 101
   event: stage
   data: {"job_id":"...","stage":"b","label":"中段相关度","ts":"2026-12-29T15:30:01Z"}

   id: 102
   event: group
   data: {"job_id":"...","stage":"b","index":1,"total":12,"label":"δ 8102/8100 → μ 0002/0000","detail":"组合 1/12 · 4 轮"}

   id: 103
   event: progress
   data: {"job_id":"...","done":6,"total":16,"ratio":0.375,"eta_sec":4.2}

   : heartbeat 2026-12-29T15:30:16Z

   id: 118
   event: result
   data: {"job_id":"...","status":"DONE","result_id":"res_...","summary":"C=+2^-4.8276"}
   ```
3. **心跳与节流**：
   - 每 15 秒发送一条注释帧 `: heartbeat` 防止反向代理（Nginx）空闲断连；
   - 高频 `progress` 事件在 Broker 层做最小 200ms 合并节流，终态/阶段切换事件立即透传。

---

## 6. 标准 Git 开发工作流与 PR 拆分路线

为了让整个重构过程**完全遵循一线工程团队的标准开发规范**，本项目采用 **GitHub Flow + Conventional Commits + PR Gate CI**：

### 6.1 分支与提交规范

1. **分支模型**：
   - `main`：受保护主干分支，**永远保持可构建、CI 全绿**；禁止直接 `git push origin main`（除初始化建库外）。
   - 短期工作分支：所有改动从最新 `main` 切出，命名规范：
     - `chore/<topic>`：工程底座、CI、依赖、目录整理
     - `fix/<topic>`：缺陷修复
     - `refactor/<topic>`：架构重构（保持外部行为等价）
     - `feat/<topic>`：新特性开发
2. **Conventional Commits 提交格式**：
   - `<type>(<scope>): <简短动词开头的中文/英文说明>`
   - 例：`fix(engine): 恢复断点时仅校验已完成 chunk，避免清空进度`
   - 常见 `type`：`feat` / `fix` / `refactor` / `test` / `docs` / `perf` / `chore` / `ci`。
3. **每个 PR 的标准闭环（你会反复实操熟悉）**：
   ```bash
   # 1. 同步主干并切新分支
   git checkout main && git pull --ff-only origin main
   git checkout -b fix/engine-ckpt-resume

   # 2. 小步开发 + 本地自测
   #    Go:       cd backend/engine && go test -short ./...
   #    Python:   cd backend && pytest -m "not slow"
   #    Frontend: cd frontend && npm run type-check && npm run test:run

   # 3. 规范提交并推送
   git add <files>
   git commit -m "fix(engine): 仅对已完成 chunk 校验断点切片长度"
   git push -u origin fix/engine-ckpt-resume

   # 4. 在 GitHub 上创建 Pull Request → 等待 GitHub Actions CI 全绿 → Squash & Merge
   # 5. 切回 main 同步并清理已合并分支
   git checkout main && git pull --ff-only origin main
   git branch -d fix/engine-ckpt-resume
   ```

### 6.2 Milestone 1–3 推荐 PR 拆分清单

控制每个 PR 聚焦单一目标、易于 Review 与回滚：

| 阶段 | PR 分支名 | 核心交付与验收门禁 |
|---|---|---|
| **M1-1** | `fix/p0-engine-and-ui-bugs` | 修 Go 3 处断点判空 + 除零保护 + 补跳过 chunk 断言测试；修 `sweep.py` 候选聚合；修 `DlResearchResult.vue` 空直方图与 `useRadialMenu.ts`；修固定路径 `_deadline`；收紧 CORS。 |
| **M1-2** | `fix/frontend-typecheck-and-tests` | 清零 93 个 `vue-tsc` 错误；修复 `useRoundFunctionGraph.test.ts` X6 异步异常；抽取统一 `api/client.ts`；删除 `@vue-flow/*`、`anf.ts`、`counter.ts`。 |
| **M1-3** | `chore/python-packaging-and-ci` | 引入 `backend/pyproject.toml` 统一 `cipher_dag` 包路径，删 `sys.modules` hack，修绿 2 个失败 `pytest`，新增 `.github/workflows/ci.yml`。 |
| **M2-1** | `feat/arx-ir-and-validator` | 落地 `compiler/ir.py`、`validator.py`（环检测 + 位宽推导）、`lowering.py` 与单元测试。 |
| **M2-2** | `refactor/stp-milp-backends-on-ir` | 实现 `StpDiffBackend`、`StpLinearBackend`、`MilpDiffBackend`，用 Golden Tests 与旧分析器逐位对拍；在统一 IR 上修复 `impossible` 与 `zero_correlation` 并删除旧 5 套分析器。 |
| **M2-3** | `feat/arx-cipher-presets` | 内置 Speck32/64、LEA-128、XTEA 轮函数预设，前端画布一键加载并验证。 |
| **M3-1** | `refactor/go-engine-modular-and-cancel` | 拆分 `main.go` 为多包；接入 `context.Context` + `SIGTERM` 优雅落盘；新增 `benchmark` 与 `pprof` 优化报告。 |
| **M3-2** | `feat/sqlite-job-runtime-and-sse` | 落地 `runtime/` SQLite WAL 状态机（队列 + 取消 + 崩溃恢复）与 `GET /api/v1/jobs/{id}/events` SSE 推流，前端切换 `EventSource`。 |
