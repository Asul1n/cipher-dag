# RFC-03：PostgreSQL + Redis 分布式异步调度与 SSE 协议设计

> **状态**：Draft v2（已响应 Round-1 审核 P0-1、P0-2、P0-5、P1-1 ~ P1-6、P1-10、P1-11、P2-1、P2-2）  
> **对应里程碑**：M3-2（PG Schema/队列）+ M3-3（Go Worker 接入）+ M3-4（Redis Streams SSE/取消/锁/缓存）+ M3-5（Python Solver-Worker）

---

## 1. 技术选型理由（为什么是 PostgreSQL + Redis）

| 方案 | 痛点 | 结论 |
|---|---|---|
| 进程内 `Semaphore(1)` + 内存字典 | 重启丢状态、不能跨进程取消、无法水平扩 Worker | ❌ 淘汰 |
| Celery + RabbitMQ | Python 强绑定，Go `compute-worker` 无法原生无痛消费 Celery 任务协议 | ❌ 不适合 Python+Go 异构 |
| **PostgreSQL (`SKIP LOCKED` + Lease + Fencing) + Redis (`noeviction` Streams/PubSub/Lock)** | 跨语言统一 SQL 协议（Python SQLAlchemy Async + Go `pgx/v5`）；ACID 事务保证“结果落库 + 状态完成”原子性；原生 JSONB + GIN 索引；Redis Streams 原生对齐 SSE `Last-Event-ID` | ✅ **最佳方案** |

---

## 2. 作业状态机与防脑裂设计

### 2.1 严格闭合的状态转换图

```mermaid
stateDiagram-v2
    [*] --> QUEUED : POST /api/v1/jobs (attempt=0, Idempotency-Key 幂等)
    QUEUED --> RUNNING : Worker 原子抢单 (attempt++, lease_until=+30s)
    QUEUED --> CANCELLED : POST /cancel (无运行中 Worker)

    RUNNING --> DONE : 结果落库 + 状态更新 (同事务, 仅允许 status='RUNNING' 且 attempt 匹配)
    RUNNING --> FAILED : 业务/求解器错误 (校验 status='RUNNING' 且 attempt 匹配)
    RUNNING --> CANCELLING : POST /cancel (API 改状态 + Redis PUBLISH)
    RUNNING --> INTERRUPTED : Reaper 租约超时且有检查点 (attempt++, 清 worker_id)
    RUNNING --> FAILED : Reaper 租约超时且无检查点 (attempt++, 清 worker_id)

    CANCELLING --> INTERRUPTED : Worker 优雅落盘检查点后退出 (校验 attempt & status='CANCELLING')
    CANCELLING --> CANCELLED : 无检查点 Worker 优雅退出 (校验 attempt & status='CANCELLING')
    CANCELLING --> INTERRUPTED : Reaper 兜底(取消宽限超时且有检查点, attempt++)
    CANCELLING --> FAILED : Reaper 兜底(取消宽限超时且无检查点, attempt++)

    INTERRUPTED --> QUEUED : POST /resume (校验 status='INTERRUPTED' + 检查点与 params_hash)
    INTERRUPTED --> CANCELLED : POST /cancel (用户放弃续跑，清理检查点)
    INTERRUPTED --> [*] : DELETE /jobs/{id}
    DONE --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

> **核心语义契约（修复 P0-2 / P1-3）**：
> - 完成提交**绝不允许 `CANCELLING → DONE`**（只接受 `status = 'RUNNING'`），一旦用户成功发起取消，计算结果不会反覆盖取消状态；
> - `INTERRUPTED` 表示**有有效检查点、可继续续跑**的暂停态；`CANCELLED` / `FAILED` / `DONE` 为不可再续跑的终态；Worker 与 Reaper 统一按 `checkpoint_path IS NOT NULL` 决定回退到 `INTERRUPTED` 还是 `CANCELLED/FAILED`。

### 2.2 PostgreSQL 完整 Schema（Alembic 迁移管理，修复 P0-1 / P1-11 / P2-1）

```sql
-- 1. 结果历史表（先建以便 jobs.result_id 建立外键）
CREATE TABLE results (
    id              UUID PRIMARY KEY,
    kind            VARCHAR(64) NOT NULL,
    algorithm       VARCHAR(128) NOT NULL,
    rounds          INTEGER CHECK (rounds IS NULL OR rounds >= 1),
    status          VARCHAR(32) NOT NULL,
    execution_time  DOUBLE PRECISION NOT NULL DEFAULT 0.0 CHECK (execution_time >= 0),
    paths_count     INTEGER NOT NULL DEFAULT 0 CHECK (paths_count >= 0),
    summary         TEXT NOT NULL,
    content_hash    VARCHAR(64) NOT NULL,
    payload         JSONB NOT NULL,
    size_bytes      INTEGER NOT NULL CHECK (size_bytes >= 0),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE UNIQUE INDEX uq_results_content_hash ON results (content_hash);
CREATE INDEX idx_results_created ON results (created_at DESC);
CREATE INDEX idx_results_kind_algo ON results (kind, algorithm, created_at DESC);
CREATE INDEX idx_results_payload_gin ON results USING GIN (payload jsonb_path_ops);

-- 2. 作业表（状态机 + 队列 + Lease + Fencing + 幂等 + CHECK 约束）
CREATE TABLE jobs (
    id               UUID PRIMARY KEY,
    queue            VARCHAR(32) NOT NULL CHECK (queue IN ('solver', 'compute')),
    kind             VARCHAR(64) NOT NULL,
    status           VARCHAR(16) NOT NULL CHECK (
                         status IN ('QUEUED', 'RUNNING', 'CANCELLING', 'INTERRUPTED', 'CANCELLED', 'DONE', 'FAILED')
                     ),
    priority         SMALLINT NOT NULL DEFAULT 0,

    -- 提交幂等与续跑校验
    idempotency_key  VARCHAR(128),
    params           JSONB NOT NULL,
    params_hash      VARCHAR(64) NOT NULL,
    params_summary   TEXT NOT NULL,
    checkpoint_path  TEXT,

    -- 分布式租约与 Fencing Token
    attempt          INTEGER NOT NULL DEFAULT 0 CHECK (attempt >= 0),
    worker_id        VARCHAR(128),
    lease_until      TIMESTAMPTZ,

    -- 进度快照与结果外键（多个相同内容作业可共享同一去重结果行，避免 results.job_id 悬空）
    progress         DOUBLE PRECISION NOT NULL DEFAULT 0.0 CHECK (progress >= 0.0 AND progress <= 1.0),
    stage            VARCHAR(32),
    note             TEXT,
    result_id        UUID REFERENCES results(id) ON DELETE SET NULL,
    error_message    TEXT,

    created_at       TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    started_at       TIMESTAMPTZ,
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    finished_at      TIMESTAMPTZ
);

-- 部分索引：仅覆盖待抢占行与待巡检行，高吞吐下恒为极小索引
CREATE INDEX idx_jobs_claimable
    ON jobs (queue, priority DESC, created_at ASC)
    WHERE status = 'QUEUED';

CREATE INDEX idx_jobs_lease_expiry
    ON jobs (lease_until ASC)
    WHERE status IN ('RUNNING', 'CANCELLING');

CREATE UNIQUE INDEX uq_jobs_idempotency_key
    ON jobs (idempotency_key)
    WHERE idempotency_key IS NOT NULL;

-- 3. 在线 Worker 注册与能力心跳表（支撑 /api/v1/health/ready 真实可见性，修复 P1-11）
CREATE TABLE workers (
    worker_id        VARCHAR(128) PRIMARY KEY,
    queue            VARCHAR(32) NOT NULL CHECK (queue IN ('solver', 'compute')),
    hostname         VARCHAR(128) NOT NULL,
    capabilities     JSONB NOT NULL DEFAULT '{}'::jsonb, -- 如 {"stp_available": true, "stp_version": "2.3.3", "cpus": 4}
    last_heartbeat   TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    started_at       TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX idx_workers_queue_hb ON workers (queue, last_heartbeat DESC);

-- 4. 轮函数共享模板库（多容器共享，替代原本地 roundfunc_library.json）
CREATE TABLE round_functions (
    id          UUID PRIMARY KEY,
    name        VARCHAR(128) NOT NULL,
    branch_num  INTEGER NOT NULL CHECK (branch_num >= 1),
    bitwidth    INTEGER NOT NULL CHECK (bitwidth >= 1),
    tags        TEXT[] NOT NULL DEFAULT '{}',
    is_preset   BOOLEAN NOT NULL DEFAULT FALSE,
    source      VARCHAR(32) NOT NULL DEFAULT 'custom',
    graph       JSONB NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX idx_round_functions_tags_gin ON round_functions USING GIN (tags);
```

> **设计细节说明（回应 P2-1 / P2-2）**：
> - 所有时间戳默认与更新均使用 `clock_timestamp()` 而非 `NOW()`，避免长事务内读到事务开启时刻的陈旧时间；
> - 采用 `VARCHAR(64)` 存储 SHA-256 十六进制串，避免 `CHAR(64)` 尾随空格隐患；
> - 取消 `results.job_id` 反向引用，统一由 `jobs.result_id → results(id)` 单向关联：即使两个相同参数的作业命中 `content_hash` 去重复用同一结果行，两条作业记录仍能各自准确追溯到结果，删除任一历史作业也不影响结果行。
> - **幂等键冲突校验**：`POST /api/v1/jobs` 带 `Idempotency-Key` 命中 `uq_jobs_idempotency_key` 时，比对 `existing.params_hash == req_params_hash`：相同则幂等返回原 `job_id`（`200/202`），参数不同则返回 **`409 Conflict`**（防止客户端误复用同一幂等键提交不同参数）。

### 2.3 六条核心并发 SQL（Python 与 Go 严格共享语义）

#### ① 原子抢单（`FOR UPDATE SKIP LOCKED`）
```sql
WITH next_job AS (
    SELECT id
    FROM jobs
    WHERE queue = $1 AND status = 'QUEUED'
    ORDER BY priority DESC, created_at ASC
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE jobs j
SET status      = 'RUNNING',
    attempt     = j.attempt + 1,
    worker_id   = $2,
    lease_until = clock_timestamp() + INTERVAL '30 seconds',
    started_at  = COALESCE(j.started_at, clock_timestamp()),
    updated_at  = clock_timestamp()
FROM next_job
WHERE j.id = next_job.id
RETURNING j.id, j.kind, j.params, j.params_hash, j.checkpoint_path, j.attempt;
```

#### ② 心跳续租（排空期间同时允许 `RUNNING` / `CANCELLING`，修复 P1-4 / P1-9）
```sql
-- 正常计算期：只允许 status = 'RUNNING'（从而 10s 内可兜底感知 API 切为 CANCELLING）
UPDATE jobs
SET lease_until = clock_timestamp() + INTERVAL '30 seconds',
    progress    = $3,
    stage       = $4,
    note        = $5,
    updated_at  = clock_timestamp()
WHERE id = $1 AND attempt = $2 AND status = 'RUNNING'
RETURNING status;

-- 优雅排空期（Worker 已确认收到取消/停机信号正在落盘 ckpt）：续期保护防止被 Reaper 误抢
UPDATE jobs
SET lease_until = clock_timestamp() + INTERVAL '30 seconds',
    updated_at  = clock_timestamp()
WHERE id = $1 AND attempt = $2 AND status IN ('RUNNING', 'CANCELLING')
RETURNING status;
```

#### ③ 原子结果落库与完成提交（修复 P0-1 / P0-2）
```sql
BEGIN;

-- 1. 幂等写入结果：无副作用占位更新保证无论新插还是冲突都可靠 RETURNING id
INSERT INTO results (
    id, kind, algorithm, rounds, status, execution_time,
    paths_count, summary, content_hash, payload, size_bytes
)
VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
ON CONFLICT (content_hash) DO UPDATE
    SET content_hash = results.content_hash
RETURNING id;

-- 2. 严格只允许 status = 'RUNNING' 且 attempt 匹配时迁入 DONE（禁止 CANCELLING → DONE！）
UPDATE jobs
SET status      = 'DONE',
    progress    = 1.0,
    result_id   = $result_id,
    worker_id   = NULL,
    lease_until = NULL,
    finished_at = clock_timestamp(),
    updated_at  = clock_timestamp()
WHERE id = $job_id
  AND attempt = $expected_attempt
  AND status = 'RUNNING';
-- 应用层强断言 RowsAffected == 1，否则 ROLLBACK！

COMMIT;
```

#### ④ Reaper 过期租约巡检（每 15s 执行，递增 `attempt` 永久作废僵尸租约，修复 P0-5）
```sql
UPDATE jobs
SET status        = CASE
                        WHEN checkpoint_path IS NOT NULL THEN 'INTERRUPTED'
                        ELSE 'FAILED'
                    END,
    attempt       = attempt + 1,           -- 关键！递增 Fencing Token，永久封杀僵尸 Worker 迟到写入
    worker_id     = NULL,
    lease_until   = NULL,
    error_message = CASE
                        WHEN checkpoint_path IS NOT NULL THEN 'Worker 租约超时失联，已保留检查点等待续跑'
                        ELSE 'Worker 租约超时失联（任务异常中断）'
                    END,
    finished_at   = CASE WHEN checkpoint_path IS NULL THEN clock_timestamp() ELSE NULL END,
    updated_at    = clock_timestamp()
WHERE status IN ('RUNNING', 'CANCELLING')
  AND lease_until < clock_timestamp()
RETURNING id, status, attempt;
```
> Reaper 回收后，顺手向对应 `stream:job:{id}` 写入 `event=interrupted` 或 `event=error`，让正在观看 SSE 的前端立刻收到状态更新。

#### ⑤ 原子取消接口（按状态全覆盖分支，修复 P1-5）
- `QUEUED`：`UPDATE jobs SET status='CANCELLED', finished_at=clock_timestamp(), updated_at=clock_timestamp() WHERE id=$1 AND status='QUEUED' RETURNING id` → 写 Stream `event=cancelled`，返回 `200`；
- `RUNNING`：`UPDATE jobs SET status='CANCELLING', updated_at=clock_timestamp() WHERE id=$1 AND status='RUNNING' RETURNING id` → `PUBLISH ch:job:cancel:{id}`，返回 `202`；
- `CANCELLING`：幂等返回 `202`（不重复报错）；
- `INTERRUPTED`：校验检查点未被占锁 → 清理检查点 → `UPDATE jobs SET status='CANCELLED', finished_at=clock_timestamp() WHERE id=$1 AND status='INTERRUPTED'` → 写 Stream `event=cancelled`，返回 `200`；
- `DONE` / `FAILED` / `CANCELLED`：返回 `409 Conflict`。

#### ⑥ 原子续跑接口（防并发重复入队，修复 P1-5）
1. 预检检查点文件存在且元数据 `params_hash == job.params_hash`（缺失或不匹配返回 `409`）；
2. 执行原子状态迁移（同一时刻最多 1 个并发请求成功）：
   ```sql
   UPDATE jobs
   SET status        = 'QUEUED',
       error_message = NULL,
       finished_at   = NULL,
       updated_at    = clock_timestamp()
   WHERE id = $1 AND status = 'INTERRUPTED'
   RETURNING id;
   ```
   若 `RowsAffected == 0` 返回 `409 Conflict`；成功后向 `stream:job:{id}` 写入 `event=resumed` 通知订阅方。

---

## 3. Redis 策略、Streams SSE 与 Lua 分布式锁设计

### 3.1 内存淘汰策略铁律（修复 P1-10）

- Redis 实例**必须配置 `--maxmemory-policy noeviction`**（严禁 `allkeys-lru`！）。
- **原因**：`allkeys-lru` 会在内存紧张时静默驱逐 `lock:ckpt:*` 分布式锁或 `stream:job:*` 事件流，直接破坏互斥锁安全性与 SSE 顺序性。
- **防 OOM 机制**：
  1. 每条 Stream 严格 `MAXLEN ~ 1000` 并每次 `XADD` 刷新 `EXPIRE stream:job:{id} 86400`；
  2. 缓存 Key（`cache:*`）全部带短 TTL（300s~3600s）并限制单值大小（≤ 256 KB）；
  3. 配合 `/health/ready` 监控 Redis 内存使用率，超 80% 告警并主动跳过写缓存（Cache 降级但不影响调度）。

### 3.2 统一 Redis Streams 协议与 SSE 完整兜底（修复 P1-1 / P1-2 / P1-3）

#### 唯一事件字段契约（Go Worker / Python Worker / Reaper / API 全部严格遵守）
每条 `XADD` 固定 2 个字段：`event` 和 `payload`（JSON 字符串）：
```text
XADD stream:job:{id} MAXLEN ~ 1000 * event <stage|group|progress|key_done|warning|resumed|interrupted|result|error|cancelled> payload '<JSON>'
EXPIRE stream:job:{id} 86400   # 每次 XADD 顺带刷新 TTL，避免超过 24 小时的长作业流中途消失
```

#### SSE 端点消费逻辑（防建连漏终态 / Stream 过期 / QUEUED 取消）
```python
TERMINAL_EVENTS = {"result", "error", "cancelled"}
PAUSE_EVENTS = {"interrupted"}  # 可续跑暂停态：通知前端显示“已中断，可续跑”并关闭当前流

async def stream_job_events(job_id: UUID, last_event_id: str | None):
    # 1. 建连首查 PG 快照（解决：QUEUED 取消、Reaper 回收、终态先于建连、Stream 过期/被裁剪）
    job = await repo.get_job(job_id)
    if job is None:
        raise HTTPException(404)
    if job.status in ("DONE", "FAILED", "CANCELLED", "INTERRUPTED"):
        yield synthesize_snapshot_frame(job)  # 合成对应 result/error/cancelled/interrupted 帧
        return

    # 2. 发送初始快照事件（便于刷新页面丢失 Last-Event-ID 时前端立刻恢复进度条）
    yield format_sse(event="snapshot", data=job.to_progress_dict())

    stream_key = f"stream:job:{job_id}"
    cursor = last_event_id or "0-0"

    while True:
        entries = await redis.xread({stream_key: cursor}, count=50, block=15000)
        if not entries:
            # 15s 空读：回查 PG 兜底（防漏收终态或 Stream 过期）
            job = await repo.get_job(job_id)
            if job.status in ("DONE", "FAILED", "CANCELLED", "INTERRUPTED"):
                yield synthesize_snapshot_frame(job)
                return
            yield f": heartbeat {utc_now_iso()}\n\n"
            continue

        for stream_id, fields in entries[0][1]:
            cursor = stream_id
            ev = fields["event"]
            yield f"id: {stream_id}\nevent: {ev}\ndata: {fields['payload']}\n\n"
            if ev in TERMINAL_EVENTS or ev in PAUSE_EVENTS:
                return
```

### 3.3 分布式检查点互斥锁：Key 修正 + 续期/解锁双 Lua 脚本（修复 P1-6）

- **Lock Key**：`lock:ckpt:{job_id}`（按 `job_id` 对应实际检查点文件，避免误锁同参数的不同作业）；
- **Lock Value（唯一归属令牌）**：`{worker_id}:{attempt}:{random_hex8}`；
- **加锁**：`SET lock:ckpt:{job_id} {token} NX PX 60000`；
- **Heartbeat 同步续期 Lua（每 10s，仅持有者可续期）**：
  ```lua
  if redis.call("GET", KEYS[1]) == ARGV[1] then
      return redis.call("PEXPIRE", KEYS[1], ARGV[2])
  else
      return 0
  end
  ```
- **解锁 Lua（校验归属后原子删除）**：
  ```lua
  if redis.call("GET", KEYS[1]) == ARGV[1] then
      return redis.call("DEL", KEYS[1])
  else
      return 0
  end
  ```
- **写盘围栏**：`ckpt.Flush()` 前先校验本地 `jobCtx.Err() != ReasonLeaseLost` 且持有锁令牌，并配合 `os.CreateTemp` + `fsync` + `rename`，避免锁过期后的旧 Worker 损坏新文件。

### 3.4 Cache-Aside 缓存键与版本化失效（回应 P2-2）

- **S-Box 性质缓存**：`cache:sbox:{sha256_table}`（不可变计算结果，TTL 3600s，无一致性问题）；
- **结果列表摘要缓存**：引入递增版本号 Key `cache:results:ver`（每次写入/删除/导入结果执行 `INCR cache:results:ver`），缓存 Key 为 `cache:results:v{ver}:{kind}:{limit}:{offset}`（TTL 300s）。相比“先写 DB 再 `DEL`”，**版本号递增方案彻底避免“并发读回填旧数据”竞态，且天然支持带筛选/分页参数的查询缓存**。
