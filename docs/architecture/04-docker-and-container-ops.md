# RFC-04：Docker 多阶段容器化与生产级容器治理规范

> **状态**：Draft v2（已响应 Round-1 审核 P0-3、P1-10 ~ P1-13、P1-17、P2-4、P2-5）  
> **对应里程碑**：M1-3（基础 CI）+ M3-2（`docker-compose.dev.yml`）+ M4-1（全栈生产容器编排）

---

## 1. 容器拓扑与双网络隔离（修正 P0-3 连通性）

> **关键设计**：`api` 同时接入 `frontend-net` 与 `backend-net`（双网卡网关模式）。Nginx 只需通过 `frontend-net` 转发到 `http://api:8000`，**完全无法触达** `backend-net (internal: true)` 中的 PostgreSQL、Redis 与 Worker。

```mermaid
flowchart LR
    EXT["宿主机 / 外部流量<br/>仅暴露 :80 (HTTP)"]

    subgraph FNET["frontend-net (Bridge · 接入网)"]
        NGX["frontend (Nginx)<br/>SPA + Reverse Proxy"]
        API["api (FastAPI · 双网卡)<br/>frontend-net + backend-net"]
    end

    subgraph BNET["backend-net (internal: true · 无外网直连)"]
        MIG["migrate (一次性)<br/>alembic upgrade head<br/>restart: no"]
        PYW["solver-worker<br/>(Python + STP + CBC · init: true)"]
        GOW["compute-worker<br/>(Go 静态镜像 · /healthz)"]
        PG[("postgres:16-alpine<br/>:5432")]
        RD[("redis:7-alpine<br/>noeviction · :6379")]
    end

    EXT --> NGX
    NGX <-->|"frontend-net"| API
    MIG -.->|"backend-net"| PG
    API <-->|"backend-net"| PG & RD
    PYW <-->|"backend-net"| PG & RD
    GOW <-->|"backend-net"| PG & RD
```

---

## 2. 构建上下文、`.dockerignore` 与四份多阶段 Dockerfile

### 2.1 统一构建上下文与 `.dockerignore`（回应 P2-5）

所有 Dockerfile 位于 `docker/` 目录，Compose 统一以**仓库根目录**作为 Build Context：
```yaml
build:
  context: ..
  dockerfile: docker/compute-worker.Dockerfile
```
仓库根目录必须维护 **`.dockerignore`**，排除 `.git/`、`frontend/node_modules/`、`frontend/dist/`、`backend/logs/`、`backend/generated_cvc/`、`backend/engine/bin/`、`*.db`、`*.prof`、`.env*`，避免无关文件污染镜像缓存和泄露本地密钥。

### 2.2 `docker/compute-worker.Dockerfile`（Go 静态编译 < 25 MB，修复 P1-17 / P2-5）

```dockerfile
# Stage 1: 编译阶段
FROM golang:1.24-alpine AS builder
WORKDIR /src
# M3 引入 pgx/go-redis 后 go.sum 必然存在，显式拷贝确保构建可复现
COPY backend/engine/go.mod backend/engine/go.sum ./
RUN go mod download
COPY backend/engine/ .
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -ldflags="-s -w" -o /out/compute-worker ./cmd/worker

# Stage 2: 极简非 root 运行阶段
FROM alpine:3.21 AS runtime
RUN apk add --no-cache ca-certificates tzdata \
 && addgroup -S app && adduser -S app -G app \
 && mkdir -p /app /var/lib/cipher-dag/checkpoints \
 && chown -R app:app /app /var/lib/cipher-dag
WORKDIR /app
USER app
COPY --from=builder --chown=app:app /out/compute-worker /usr/local/bin/compute-worker
STOPSIGNAL SIGTERM
HEALTHCHECK --interval=15s --timeout=3s --start-period=5s --retries=3 \
  CMD wget -qO- http://127.0.0.1:8081/healthz || exit 1
ENTRYPOINT ["/usr/local/bin/compute-worker"]
```

### 2.3 `docker/api.Dockerfile` 与 `docker/solver-worker.Dockerfile`（钉死 STP 构建，修复 P1-12）

- **`api.Dockerfile`**：基于 `python:3.12-slim` 多阶段构建（builder 阶段编译 wheel，runtime 阶段仅装 `pyproject.toml` 控制面依赖，非 root 用户 `app` 运行 `uvicorn cipher_dag.main:app`，**不装 STP**）。
- **`solver-worker.Dockerfile`**：基于 `python:3.12-slim`（Debian Bookworm），通过独立 **`stp-builder` Stage** 从固定版本构建 STP 静态/动态二进制，确保构建 100% 可复现且缓存命中高：
  - 固定版本：`STP_VERSION=2.3.3`（搭配固定版本的 `minisat` / `cryptominisat` commit，并校验源码 tarball SHA-256）；
  - 构建期执行 `stp --version` 自检，仅拷贝 `/usr/local/bin/stp` 与必需共享库到 runtime stage；
  - 容器运行开启 **`init: true`**（注入 `tini` 作为 PID 1 回收 STP 子进程，杜绝僵尸进程耗尽 `pids_limit`）；
  - 启动时上报 `{"stp_available": true, "stp_version": "..."}` 到 PostgreSQL `workers` 表，供 `api` 的 `/api/v1/health/ready` 真实展示。

### 2.4 `docker/frontend.Dockerfile` + `docker/nginx.conf`（SPA 回退 + SSE 防坑，修复 P2-4）

- Builder Stage 固定 **`node:22-alpine`**，执行 `npm ci && npm run build`（含本地打包的 `@fontsource/jetbrains-mono` 字体，无外网依赖）；
- Runtime Stage 使用 `nginx:1.27-alpine`，`docker/nginx.conf` 核心配置：

```nginx
server {
    listen 80;
    root /usr/share/nginx/html;
    index index.html;

    # SPA History 路由回退（防止刷新 /results 或 /analysis/* 返回 404）
    location / {
        try_files $uri $uri/ /index.html;
    }

    # SSE 专用代理块（禁用缓冲与 gzip 压缩，确保帧级即时到达浏览器）
    location ~ ^/api/v1/jobs/[^/]+/events$ {
        proxy_pass http://api:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header Connection "";
        proxy_buffering off;
        proxy_cache off;
        gzip off;
        proxy_read_timeout 3600s;
        add_header X-Accel-Buffering no;
    }

    # 常规 REST API 代理
    location /api/ {
        proxy_pass http://api:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

---

## 3. 容器编排与生产级治理规范

### 3.1 开发态与生产态 Compose 分离
- **`docker/docker-compose.dev.yml`**：仅拉起 `postgres` + `redis`（绑定 `127.0.0.1:5432` / `127.0.0.1:6379`），供本地开发与集成测试；
- **`docker/docker-compose.yml`**：完整 6 常驻服务 + 1 一次性 `migrate` 服务（共 7 个编排单元）。

### 3.2 七大容器治理细节（修复 P1-10 / P1-11 / P1-13 / P2-5）

1. **启动顺序编排（Healthcheck Gate + 独立 `migrate`）**：
   - `postgres` (`pg_isready`)、`redis` (`redis-cli ping`) 均配置 `healthcheck`；
   - `migrate` 声明 `restart: "no"`、挂载 `backend-net`，等待 `postgres: service_healthy` 后执行 `alembic upgrade head`；
   - `api` / `solver-worker` / `compute-worker` 全部等待 `migrate: service_completed_successfully` + `redis: service_healthy` 后启动。
2. **Redis 内存策略（`noeviction`）**：
   - 命令：`redis-server --appendonly yes --maxmemory 256mb --maxmemory-policy noeviction`（严禁 `allkeys-lru` 驱逐锁与 Stream，详见 [RFC-03 §3.1](./03-async-scheduler-pg-redis.md)）。
3. **资源配额与 Go cgroup CPU 感知**：
   - `compute-worker`：`cpus: "4.0"`, `mem_limit: "2g"`, `pids_limit: 256`，引入 `go.uber.org/automaxprocs`（或 Go 1.25+ 原生 cgroup 感知），避免 `runtime.NumCPU()` 误读宿主机核数导致过量上下文切换；
   - `solver-worker`：`cpus: "2.0"`, `mem_limit: "4g"`, `pids_limit: 128`, `init: true`；
   - `pprof` 控制：生产默认 `PPROF_ENABLED=false`，排查性能问题时按需打开且仅绑定 `127.0.0.1:6060`（通过 `docker exec` 采集，不暴露到网络）。
4. **优雅停机与心跳对齐**：
   - `compute-worker` 与 `solver-worker` 配置 `stop_grace_period: 35s`；
   - 排空期间 Heartbeat 持续续租直到最终状态写回 PG（见 [RFC-02 §5.1](./02-go-compute-worker.md)），确保 35s 停机窗口内不会先被 Reaper 抢单。
5. **检查点共享卷的多副本边界说明（回应 P1-13）**：
   - 单机 Docker Compose 场景下，`ckpt_data` 为本地命名卷，支持单机多副本 `compute-worker` 共享检查点目录，配合 **Redis 分布式锁 `lock:ckpt:{job_id}` + `os.CreateTemp` 唯一临时文件 + `fsync` + `rename`** 保证并发安全；
   - **架构边界显式声明**：本地命名卷 + POSIX `flock` **仅适用于单节点部署**；若未来扩展至多主机 Kubernetes 集群，需将检查点存储接口 `ckpt.Backend` 切换为 S3/MinIO 对象存储（按 `{job_id}/attempt-{n}.ckpt.json` 不可变写入），本架构通过 `ckpt.Store` 接口已预留该扩展点。
6. **真实双探针（`/health/live` vs `/health/ready`）**：
   - `GET /api/v1/health/live`：纯进程存活探针（永不碰外部依赖）；
   - `GET /api/v1/health/ready`：并行检查 PostgreSQL (`SELECT 1`)、Redis (`PING` + 内存使用率)，并查询 `workers` 表中 `last_heartbeat > clock_timestamp() - INTERVAL '45 seconds'` 的在线 `solver-worker`（含 `stp_version`）与 `compute-worker` 数量，返回结构化状态给前端状态灯。
7. **结构化日志与轮转**：全服务输出 JSON 日志到 `stdout`，Compose 统一配置 `json-file` 驱动（`max-size: "20m"`, `max-file: "5"`）。

---

## 4. GitHub Actions CI 流水线（`.github/workflows/ci.yml`，修复 P1-17）

固定运行时版本：**Go 1.24 · Python 3.12 · Node 22**，每次 Push/PR 并行运行 6 个 Job：

| CI Job | 依赖服务 | 执行命令 | 门禁作用 |
|---|---|---|---|
| `go-unit` | 无 | `go vet ./... && go test -race -short ./...` | 拦截数据竞态、语法问题与断点/位图逻辑回归 |
| `go-integration` *(M3 起启用)* | `postgres:16` + `redis:7` | Alembic 迁移 + `go test -race -tags=integration ./internal/scheduler/...` | 验证真 PG `SKIP LOCKED`、心跳、Fencing 防脑裂、Reaper 与 `SIGTERM` 优雅落盘 |
| `backend-unit` | 无 | `ruff check . && pytest tests/unit -m "not slow"` | 拦截代码规范、ARX-IR 编译器与求解器策略回归 |
| `backend-integration` *(M3 起启用)* | `postgres:16` + `redis:7` | Alembic 迁移 + `pytest tests/integration` | 验证 PG/Redis 状态机、SSE 断线补发、取消竞态与幂等键 |
| `frontend-vue` | 无 | `npm ci && npm run type-check && npm run test:run && npm run build-only` | 拦截任何 TS 错误、Vitest 未捕获异常与构建失败 |
| `docker-smoke` *(M4 起启用)* | BuildKit cache | `docker compose -f docker/docker-compose.yml config && docker compose ... build && up -d && curl -sf http://127.0.0.1/api/v1/health/live` | 验证镜像可复现构建、双网络连通与冷启动冒烟 |
