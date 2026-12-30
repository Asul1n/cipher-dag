# RFC-00：CipherDAG 顶层系统架构总览

> **状态**：Draft v2（已响应 Round-1 独立架构审核全部 P0/P1/P2 意见，待二审定稿）  
> **定位**：面向 ARX 对称密码的可视化零代码密码分析与异构分布式异步计算平台  
> **文档导航**：
> - [RFC-00：系统总览与目录蓝图](./00-system-overview.md)（本文）
> - [RFC-01：ARX DAG 编译器与前端 UI/UX 架构](./01-compiler-ir-and-frontend.md)
> - [RFC-02：Go 常驻高并发计算服务与性能工程](./02-go-compute-worker.md)
> - [RFC-03：PostgreSQL + Redis 分布式异步调度与 SSE 协议](./03-async-scheduler-pg-redis.md)
> - [RFC-04：Docker 多阶段容器化与生产级容器治理](./04-docker-and-container-ops.md)
> - [开发协作与 PR 工作流规范](../WORKFLOW.md)

---

## 1. 为什么采用「异构多 Worker + 控制/执行面分离」架构？

传统原型把前端、Web API、STP 求解、暴力枚举全塞在一个进程里，存在 4 个根本缺陷：
1. **CPU/内存相互拖垮**：STP 求解器或 $2^{32}$ 枚举吃满 CPU/内存时，Web API 探活、前端列表查询与健康检查全部卡死；
2. **语言特长错配**：Python 擅长 DAG 拓扑编译、Pydantic 协议校验与 PuLP/SMT 建模，但在 $2^{32}$ 位级密集循环上比 Go 慢 2 个数量级；Go 擅长多核结构化并发与低延迟服务，但不适合写符号约束构建器；
3. **单机单槽无法扩展**：原 `threading.Semaphore(1)` 绑死在单个 Python 进程内存里，重启即丢状态、无法横向扩 Worker、无法跨进程取消作业；
4. **存储与事件流混杂**：SQLite 单写者不适合多容器并发写，前端靠每 2 秒 HTTP 轮询刷进度既浪费连接又丢事件细节。

因此，CipherDAG 顶层架构确立 **四项不可妥协的设计原则**：
- **原则 1（控制面与执行面分离）**：`api` 服务绝不执行重计算，只负责参数校验、DAG 编译、入队配额控制与 SSE 推流；所有重任务由独立 Worker 消费。（注：v1 定位为单用户/私有科研部署，不内置多租户用户体系；通过同源代理、受控 CORS 与 `POST /jobs` 队列上限/速率限制保护服务端资源，后续可平滑挂载反向代理鉴权或 Cookie/短期 Token 鉴权。）
- **原则 2（异构语言各司其职）**：Python `solver-worker` 专职符号求解（STP / MILP），Go `compute-worker` 专职多核位级并行计算，两者通过统一的 PostgreSQL 任务表与 Redis 事件协议解耦。
- **原则 3（可崩溃、可恢复、防脑裂）**：任何 Worker 随时被 `SIGKILL` 杀掉，都不会丢结果、不会产生重复数据、不会永久卡死在 `RUNNING`，且支持从 chunk 检查点无损续跑。
- **原则 4（容器原生 12-Factor）**：所有配置走环境变量、日志打 stdout JSON、进程响应 `SIGTERM` 优雅停机、无本地隐式路径依赖。

---

## 2. 六常驻服务 + 一次性迁移容器生产拓扑

> **网络拓扑关键修正（双网卡 API 网关模式）**：`api` 同时挂载 `frontend-net` 与 `backend-net`；`frontend` (Nginx) 仅在 `frontend-net`，只能访问 `api:8000`，**永远无法直连** `backend-net (internal: true)` 中的 PostgreSQL、Redis 与 Worker。

```mermaid
flowchart TB
    USER["浏览器 / API Client"]

    subgraph FNET["frontend-net (Bridge · 接入网)"]
        NGX["1. frontend (Nginx + Vue 3 SPA)<br/>仅暴露 :80 · 静态托管 · /api 代理 · SSE 无缓冲"]
        API["2. api (Python FastAPI · 双网卡控制面)<br/>同时挂载 frontend-net 与 backend-net<br/>REST API · DAG 编译器 (ARX-IR) · SSE 网关 · Health"]
    end

    subgraph BNET["backend-net (internal: true · 纯内网，无外网直连)"]
        MIG["(一次性) migrate 容器<br/>alembic upgrade head (restart: no)"]
        PYW["3. solver-worker (Python · 符号求解面)<br/>抢占 queue='solver' (STP / MILP)<br/>Deadline 预算 · 进程组隔离 · 心跳注册与续租"]
        GOW["4. compute-worker (Go · 高并发计算面)<br/>抢占 queue='compute' (SPECK DL/扫描/三切)<br/>动态分片 Pool · 位图预过滤 · Chunk 断点 · 心跳注册"]
        PG[("5. postgres (PostgreSQL 16)<br/>jobs 状态机 (SKIP LOCKED + Lease + Fencing)<br/>results (JSONB + GIN + content_hash 幂等)<br/>workers 心跳表 · round_functions 共享模板库")]
        RD[("6. redis (Redis 7 · noeviction)<br/>Streams: stream:job:{id} (SSE 实时流/续传)<br/>Pub/Sub: ch:job:cancel:{id} (跨进程取消)<br/>Lock & Cache: Lua 锁 / Cache-Aside")]
    end

    USER <-->|"HTTP / SSE (:80)"| NGX
    NGX <-->|"frontend-net: http://api:8000"| API

    API <-->|"backend-net: SQLAlchemy Async (asyncpg)"| PG
    API <-->|"backend-net: XREAD / PUBLISH / GET"| RD
    MIG -.->|"启动前一次性迁移"| PG

    PYW <-->|"backend-net: SKIP LOCKED + Lease 心跳"| PG
    PYW <-->|"backend-net: XADD / SUB cancel"| RD

    GOW <-->|"backend-net: pgxpool SKIP LOCKED + Lease 心跳"| PG
    GOW <-->|"backend-net: go-redis XADD / SUB cancel / Lock"| RD
```

### 各组件职责边界与数据访问层统一约定

- **Python 数据访问层统一标准**：全 Python 侧（`api`、`solver-worker`、`migrate`）统一采用 **SQLAlchemy 2.0 Async + `asyncpg` 驱动**；核心队列抢单/续租/Reaper 使用 `sqlalchemy.text()` 执行经严格审计的原生 SQL（确保与 Go `pgx/v5` 的 SQL 语义逐字一致），Schema 变更唯一由 `migrate` 容器通过 **Alembic** 执行（`api` 与 `solver-worker` 永不自行执行迁移）。

| 编排单元 | 技术栈 | 网络归属 | 消费队列 | 核心职责 |
|---|---|---|---|---|
| `frontend` | Vue 3 + TS + AntV X6 + Nginx | `frontend-net` | — | SPA 托管、`/api` 与 SSE 反向代理 |
| `api` | Python 3.12 + FastAPI + SQLAlchemy Async | `frontend-net`, `backend-net` | — | 校验、ARX-IR 编译、入队、SSE 网关、健康汇总 |
| `migrate` | 同 `api` 镜像（一次性） | `backend-net` | — | 启动前执行 `alembic upgrade head`（`restart: "no"`） |
| `solver-worker` | Python 3.12 + STP + PuLP/CBC | `backend-net` | `solver` | 抢占并求解 STP/MILP 任务，上报 STP 版本至 `workers` 表 |
| `compute-worker` | Go 1.24 + `pgx/v5` + `go-redis/v9` | `backend-net` | `compute` | 单进程单作业 + 64-chunk 动态 Pool + 断点落盘 + 心跳注册 |
| `postgres` | PostgreSQL 16 | `backend-net` | — | 持久化主库（`jobs`/`results`/`workers`/`round_functions`） |
| `redis` | Redis 7 (`noeviction`) | `backend-net` | — | Streams SSE、Pub/Sub 取消、Lua 互斥锁、热点缓存 |

---

## 3. 全链路数据流（异步分析任务生命周期）

```mermaid
sequenceDiagram
    autonumber
    participant FE as Frontend (Vue 3)
    participant API as FastAPI (api)
    participant PG as PostgreSQL
    participant RD as Redis (noeviction)
    participant GO as Go Compute-Worker

    FE->>API: POST /api/v1/jobs (Idempotency-Key + params)
    API->>API: Pydantic 校验 + 计算 params_hash
    API->>PG: INSERT INTO jobs (status='QUEUED', queue='compute', attempt=0)
    API-->>FE: 202 Accepted {job_id, status: "QUEUED"}

    FE->>API: GET /api/v1/jobs/{id}/events (Accept: text/event-stream)
    API->>PG: 建连首查快照：若已终态直接合成终态帧关闭
    API->>RD: XREAD BLOCK 15000 STREAMS stream:job:{id} <Last-Event-ID|0-0>

    GO->>PG: SKIP LOCKED 抢单 → status='RUNNING', attempt=attempt+1, lease_until=clock_timestamp()+30s
    Note over GO: 独立 Heartbeat 协程每 10s 续租 (保持到终态落盘后)<br/>独立 Cancel Listener 订阅 ch:job:cancel:{id}

    loop 64-Chunk 有界动态分片 Pool
        GO->>RD: XADD stream:job:{id} MAXLEN ~1000 * attempt <attempt> event progress payload '{...}' + EXPIRE 86400
        RD-->>API: XREAD 返回 (stream_id, event, payload)
        API-->>FE: SSE frame (id: <stream_id>, event: progress, data: ...)
        GO->>GO: 每 500ms 原子 Flush (CreateTemp + fsync + rename)
    end

    GO->>PG: BEGIN; INSERT INTO results ON CONFLICT(content_hash) DO UPDATE SET content_hash=results.content_hash RETURNING id;<br/>UPDATE jobs SET status='DONE', result_id=... WHERE id=$1 AND attempt=$2 AND status='RUNNING'; COMMIT;
    GO->>RD: XADD stream:job:{id} * attempt <attempt> event result payload '{"result_id":...}' + EXPIRE 86400
    RD-->>API: 推送终态帧
    API-->>FE: SSE frame (event: result) 并关闭流
```

---

## 4. 目录结构蓝图（现状 → 目标态）

> **说明**：当前仓库处于迁移前基线（`backend/app/`、无 `docker/` 与 `.github/workflows/`）；下方为完成 M1–M4 后的**目标态目录结构**。过渡期间通过 `api/compat.py` 保留旧 `/analyze/*` 前缀兼容，详见 [RFC-01 §1.7](./01-compiler-ir-and-frontend.md)。

```text
cipher-dag/
├── .dockerignore                        # [M4] 排除 .git/node_modules/logs/generated_cvc/bin
├── .github/
│   ├── pull_request_template.md         # [已有] 标准 PR 模板
│   └── workflows/
│       └── ci.yml                       # [M1/M3/M4] Go/Py/FE 单测 + PG/Redis 集成测试 + Docker 冒烟
├── docker/
│   ├── api.Dockerfile                   # [M4] Python 控制面多阶段非 root 镜像
│   ├── solver-worker.Dockerfile         # [M4] Debian python:3.12-slim + 固定版本 STP + PuLP
│   ├── compute-worker.Dockerfile        # [M4] Go 静态编译超轻镜像 (<25MB)
│   ├── frontend.Dockerfile              # [M4] Node 22 构建 + Nginx 静态托管与 SSE 代理
│   ├── nginx.conf                       # [M4] SPA try_files + /api 反向代理 + SSE 无缓冲/关 gzip
│   ├── docker-compose.dev.yml           # [M3] 本地开发：一键起 postgres + redis
│   └── docker-compose.yml               # [M4] 生产全栈：6 常驻 + 1 migrate + 双网络 + 配额
├── docs/
│   ├── WORKFLOW.md                      # [已有] 协作与审核规范
│   ├── architecture/                    # [已有] RFC-00 ~ RFC-04
│   └── benchmarks/                      # [M3] Go benchmark 与 pprof 剖析报告
├── backend/
│   ├── pyproject.toml                   # [M1] 唯一 Python 依赖、ruff、pytest 配置
│   ├── alembic.ini                      # [M3] Alembic 迁移配置
│   ├── migrations/                      # [M3] PG 迁移脚本
│   ├── scripts/                         # SQLite/JSON → PostgreSQL 一次性数据迁移工具
│   ├── src/
│   │   └── cipher_dag/                  # [M1] 唯一 Python 根包（消灭 sys.modules hack）
│   │       ├── main.py                  # FastAPI 控制面入口
│   │       ├── worker_main.py           # Python solver-worker 独立入口
│   │       ├── config.py                # Pydantic Settings
│   │       ├── logging.py               # 结构化 Loguru
│   │       ├── api/
│   │       │   ├── v1/                  # /api/v1/{analysis,dl-research,jobs,results,roundfunc,sbox,health}
│   │       │   └── compat.py            # 旧 /analyze/* 兼容适配层（过渡期保留）
│   │       ├── compiler/                # [M2] ir / validator / lowering / constraints / backends
│   │       ├── solvers/                 # [M2] DeadlineContext / STPSolver / MilpSolver / SearchRegistry
│   │       ├── runtime/                 # [M3] SQLAlchemy Async / Queue SQL / Reaper / Redis Broker
│   │       ├── domain/                  # presets / sbox / linear_corr / dl_decomp
│   │       └── schemas/                 # 纯 Pydantic v2 DTO (ConfigDict)
│   ├── engine/                          # Go 1.24 计算引擎与常驻 Worker
│   │   ├── go.mod
│   │   ├── cmd/
│   │   │   ├── worker/main.go           # [M3] 常驻 compute-worker
│   │   │   └── engine/main.go           # CLI 模式（保留本地直调与压测）
│   │   └── internal/
│   │       ├── config/                  # 环境变量配置
│   │       ├── protocol/                # EventSink 接口 (NDJSONSink / RedisStreamSink)
│   │       ├── scheduler/               # PG SKIP LOCKED 抢单 + Heartbeat + Cancel 监听 + Worker 注册
│   │       ├── pool/                    # 64-chunk 有界动态分片 Pool + Context 取消
│   │       ├── ckpt/                    # Version 2 原子检查点 (CreateTemp + fsync + rename)
│   │       ├── speck/ & dl/ & keygen/   # 原语、位图预过滤内核、-short 单测与 Benchmark
│   │       └── tasks/                   # 5 个子命令独立文件
│   └── tests/                           # 统一 `from cipher_dag...`（unit / integration / acceptance）
└── frontend/
    └── src/
```

---

## 5. 小粒度 PR 演进地图（每个 PR 独立可审、可测、可回滚）

根据首轮审核意见（P1-16），将大里程碑拆细为 **13 个高内聚小 PR**：

| PR 序号 | 里程碑 | 分支名 | 单一职责与核心验收门禁 |
|---|---|---|---|
| **PR #1** | 顶层设计 | `docs/architecture-rfc-suite` | 定稿 RFC-00 ~ RFC-04、`WORKFLOW.md`、PR 模板（DeepSeek 二审 `APPROVE`） |
| **PR #2** | M1-1 | `fix/p0-engine-and-backend-bugs` | 修 Go 3 处断点判空 + 补跳过 chunk 断言测试 + 除零保护 + `ckpt` `dirty`/双 Close/`fsync` + Go `-short` 适配；修 `sweep.py`、固定路径 `_deadline`、收紧 CORS |
| **PR #3** | M1-2 | `fix/frontend-bugs-and-typecheck` | 修 `DlResearchResult.vue` 空直方图、`useRadialMenu.ts`、`ResultsDrawer.vue` 吞 `UNSAT/TIMEOUT`；清零 93 个 `vue-tsc` 错误与 Vitest X6 异常；清理 `@vue-flow` 与死代码 |
| **PR #4** | M1-3 | `chore/python-packaging-and-ci` | 引入 `pyproject.toml` 统一 `cipher_dag` 包，删 `sys.modules` hack，修绿 2 个 `pytest`，落地 `.github/workflows/ci.yml` 基础门禁 |
| **PR #5** | M2-1 | `feat/arx-ir-and-validator` | 落地不可变 `compiler/{ir,validator,lowering}.py` 与 5 条诊断规则 + 单元测试 |
| **PR #6** | M2-2 | `refactor/unified-stp-milp-backends` | 统一 STP(Diff/Linear/Impossible/ZeroCorr) 与 MILP 后端，建立 Golden Tests 对拍，保留 `/analyze/*` compat shim，删除旧 5 套分析器 |
| **PR #7** | M3-1 | `refactor/go-engine-pool-and-pprof` | 拆分 `main.go` 为多包，升级 64-chunk (`ckpt.Version=2`) + 有界动态 Pool + 64KB `[8192]uint64` 位图预过滤 + `-race` 与 `pprof` 压测报告 |
| **PR #8** | M3-2 | `feat/pg-schema-and-queue-repo` | 落地 `docker-compose.dev.yml`、Alembic Schema（`jobs`/`results`/`workers`/`round_functions`）、`SKIP LOCKED` / Lease / Fencing / Reaper 仓储 + SQLite/JSON 迁移脚本 + 真 PG 集成测试 |
| **PR #9** | M3-3 | `feat/go-persistent-compute-worker` | 落地 Go `cmd/worker`（`pgxpool` + 心跳 + `SIGTERM` 排空 + `workers` 注册）+ 杀进程/脑裂/取消竞态集成测试 |
| **PR #10** | M3-4 | `feat/redis-streams-sse-and-cancel` | 落地 Redis Streams (`noeviction`) SSE 网关（含 PG 首查快照与断线续传）、Pub/Sub 取消、Lua 续期/解锁分布式锁、Cache-Aside + CI 服务容器集成测试 |
| **PR #11** | M3-5 | `feat/python-solver-worker` | 落地 Python `solver-worker`（独立心跳线程 + 进程组超时终止 + STP 版本上报）与真实 `/api/v1/health/ready` |
| **PR #12** | M3-6 | `feat/ui-workbench-and-sse` | 前端抽取统一 `api/client.ts` + SSE `useJobsStore` 全局任务条 + 真实健康状态 + 画布工具栏 + 统一暖石白/深青设计系统 |
| **PR #13** | M4-1 | `feat/docker-production-stack` | `.dockerignore` + 4 份多阶段 Dockerfile + 固定版本 STP + 生产 `docker-compose.yml`（双网络 + `migrate` + 配额）+ CI 冒烟验证 + 重写 `README.md` |
