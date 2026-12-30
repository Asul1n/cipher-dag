# RFC-02：Go 常驻高并发计算服务与性能工程设计

> **状态**：Draft v2（已响应 Round-1 审核 P0-4、P0-5、P1-3、P1-4、P1-7、P1-8、P1-9、P2-6）  
> **对应里程碑**：M1-1（修 P0 断点/除零/`-short`）+ M3-1（引擎模块化/Pool/位图/`pprof`）+ M3-3（Go 常驻 `compute-worker`）

---

## 1. 架构定位：一核双入口 + 单进程单作业并发模型

```mermaid
flowchart TB
    subgraph ENTRY["双入口 (cmd/)"]
        CLI["cmd/engine (CLI 模式)<br/>stdin JSON → stdout NDJSON<br/>本地直调 / Benchmark / 验收"]
        WKR["cmd/worker (常驻服务模式 · 单进程单作业)<br/>PG SKIP LOCKED 抢单 + Heartbeat 续租 + workers 心跳注册<br/>Redis Streams 推流 + Pub/Sub 取消 + Lua 检查点锁<br/>探活 127.0.0.1:8081/healthz · 可选 :6060/debug/pprof"]
    end

    subgraph CORE["共享核心层 (internal/)"]
        TASKS["internal/tasks<br/>correlate · deltadist · lincorr · maskscan · threecut"]
        POOL["internal/pool<br/>64-Chunk 有界动态 Worker Pool · errgroup + Context"]
        KERNELS["internal/speck & internal/dl<br/>无锁局部累加 · 缓存行对齐 · 64KB [8192]uint64 位图过滤"]
        CKPT["internal/ckpt<br/>Version 2 (含 chunks 布局) · CreateTemp + fsync + rename"]
        PROTO["internal/protocol<br/>统一 EventSink 接口 (NDJSONSink / RedisStreamSink)"]
    end

    CLI --> TASKS
    WKR --> TASKS
    TASKS --> POOL --> KERNELS
    TASKS --> CKPT
    TASKS --> PROTO
```

> **明确单进程作业并发模型（回应 P1-9）**：每个 `compute-worker` 进程**同一时刻只认领 1 个重计算作业**，并把该进程分配到的全部 CPU 配额（由容器 `GOMAXPROCS` / `automaxprocs` 决定）交给 `internal/pool` 吃满。需要并发跑多个作业时，水平启动多个 `compute-worker` 容器副本（由 Docker CPU limits 隔离算力），彻底杜绝单进程内多作业同时开 Pool 导致的 CPU 超卖与上下文切换抖动。

---

## 2. M1 必须先修复的现有 5 个基础缺陷

1. **3 处断点恢复判空 Bug**（[delta.go:69](/home/asuka/CryptoPlatform/backend/engine/internal/dl/delta.go:69)、[lincorr.go:29](/home/asuka/CryptoPlatform/backend/engine/internal/dl/lincorr.go:29)、[maskscan.go:31](/home/asuka/CryptoPlatform/backend/engine/internal/dl/maskscan.go:31)）：
   - 改为 `if st.Done[c] && len(st.Counts[c]) != len(candidates)`（仅检验已完成分片）；
   - 新增单测通过原子计数断言 **“续跑时已完成 chunk 的执行次数严格为 0”**。
2. **`SampleCandidates` 除零 panic**：显式校验 `threshold ∈ [0, 20]`，后端 API 与 Go 引擎双端校验。
3. **`ckpt.Flush` 脏标记与刷盘安全性（P2-6）**：
   - 仅在 `os.Rename` 成功之后再清除 `s.dirty = false`（防止 `Marshal`/写盘失败丢脏状态）；
   - 临时文件改用 `os.CreateTemp(filepath.Dir(s.path), ".ckpt-*.tmp")` 避免固定 `.tmp` 路径并发碰撞；
   - 写入后执行 `f.Sync()` → `f.Close()` → `os.Rename(tmp, s.path)` → 对父目录执行 `dir.Sync()`，实现真正崩溃一致的原子持久化。
4. **`ckpt` 锁文件重复 Close（P2-6）**：`unlock(f)` 只做解锁（Unix `Flock(LOCK_UN)` / Windows no-op），由 `Store.Close()` / `Remove()` 唯一调用 `f.Close()`。
5. **现有 $2^{32}$ 全枚举 Go 测试适配 `-short`（P1-8）**：为 `dl_test.go` 中的全空间枚举测试加上 `if testing.Short() { t.Skip("full 2^32 scan skipped in -short mode") }`，同时补充小状态空间（可注入 `xMax` / 抽样等价）快速回归测试，保证 CI `go test -race -short ./...` 在秒级完成。

---

## 3. 有界动态分片 Worker Pool 与取消语义（M3-1）

### 3.1 检查点布局升级（16 → 64 Chunks，兼容策略）

- 将 $2^{32}$ 状态空间划分为 **`NumChunks = 64`**（每片 $2^{26}$ 状态，细粒度提升 4×，兼顾 24/32 核负载均衡与秒级取消响应）；
- **显式升级 `ckpt.Version = 2`** 并在检查点头写入 `chunks: 64`：打开旧版 `Version = 1`（16 片）检查点文件时，`ckpt.Open` 返回明确的不兼容错误或按运维策略告警并重算，绝不静默丢进度；
- 在 M3-1 实测不同轮数（$r=1..10$）下单片 $2^{26}$ 真实耗时并记录到 `docs/benchmarks/`，作为生产容器 `stop_grace_period` 的实测依据。

### 3.2 结构化并发与取消哨兵（`internal/pool/chunkpool.go`）

修复首轮审核指出的“`g.Wait()` 返回 `context.Canceled` 容易被调用方误判为任务失败”问题：定义显式结果结构 `RunOutcome`，区分**全部完成 / 正常取消（保留检查点）/ 真实错误**：

```go
var ErrCancelled = errors.New("compute cancelled by context")

// RunChunks 使用固定数量 Worker 动态领取待计算分片。
// 当 ctx 取消时：停止派发新片、等待在飞分片结束、返回 ErrCancelled（由调用方决定落盘 INTERRUPTED 或 CANCELLED）。
func RunChunks(ctx context.Context, workers int, pending []int, fn func(context.Context, int) error) error {
    if len(pending) == 0 {
        return nil
    }
    if workers < 1 {
        workers = 1
    }
    if workers > len(pending) {
        workers = len(pending)
    }

    g, gctx := errgroup.WithContext(ctx)
    ch := make(chan int)

    // 生产者：ctx 取消时安静关闭通道，不返回错误污染真实错误源
    g.Go(func() error {
        defer close(ch)
        for _, id := range pending {
            select {
            case <-gctx.Done():
                return nil
            case ch <- id:
            }
        }
        return nil
    })

    // 固定数量 Worker 动态领取分片
    for w := 0; w < workers; w++ {
        g.Go(func() error {
            for id := range ch {
                if gctx.Err() != nil {
                    return nil
                }
                if err := fn(gctx, id); err != nil {
                    return err
                }
            }
            return nil
        })
    }

    if err := g.Wait(); err != nil {
        return err
    }
    if ctx.Err() != nil {
        return ErrCancelled
    }
    return nil
}
```

---

## 4. 无锁热循环与 64KB `[8192]uint64` 位图预过滤（修正 P0-4）

### 4.1 为什么旧伪代码有致命 Bug，以及正确实现

首轮审核精准指出了旧伪代码 `filter[d&0xffff] & (1 << ((d>>16)&63))` 的位宽错误（对 `byte` 位移 `>= 8` 恒为 0，导致**假阴性静默漏算**）。

**严格无假阴性的 64KB L1/L2 位图过滤器实现**：
- 数组定义：`var filter [8192]uint64`（精确 `8192 × 8 bytes = 65,536 bytes = 64 KB`，可常驻 CPU L2 Cache，不触发主存访问）；
- 统一 19 位映射函数（构建与查询调用同一内联函数，涵盖 $2^{19} = 524,288$ 个独立 bit）：
  ```go
  // hash19 将 32 位 packed 差分均匀映射到 [0, 524288)，保证构建与查询完全一致。
  // 即使发生哈希碰撞也只产生假阳性（多查一次精确 map），绝无假阴性。
  func hash19(d uint32) uint32 {
      // Fibonacci multiplicative hashing (2^32 / phi) 取高 19 位
      return (d * 0x9e3779b1) >> 13
  }

  // 构建期（仅一次）
  var filter [8192]uint64
  for _, cand := range candidates {
      h := hash19(cand)
      filter[h>>6] |= uint64(1) << (h & 63)
  }

  // 热循环查询（仅 3 条寄存器指令 + L1/L2 命中）
  d := Pack(a1^a2, b1^b2)
  h := hash19(d)
  if (filter[h>>6] & (uint64(1) << (h & 63))) != 0 {
      if idx, ok := candIdx[d]; ok {
          local[idx]++
      }
  }
  ```
- **防回归正确性单测（强制）**：构造包含高 16 位全覆盖的随机候选集（含 `0x00080000`、`0xffff0000`、边界值 `0`、`0xffffffff`），断言**开启位图过滤与关闭过滤的精确计数逐位相等**，零误差容忍。

### 4.2 无锁局部累加与缓存行隔离

每个分片内部只在本地栈/切片累加，提交时受外层轻量互斥锁保护（每 1/64 分片仅锁一次，锁开销 < 0.001%）；若使用共享计数槽位数组则按 64B Cache Line Padding 隔离避免伪共享。

---

## 5. 常驻 `compute-worker` 4 组协程协作与优雅停机（修正 P0-5 / P1-4 / P1-9）

```mermaid
flowchart LR
    MAIN["Main Goroutine<br/>signal.NotifyContext(SIGINT, SIGTERM)<br/>启动 Worker 心跳注册 + /healthz"]
    LOOP["Claim Loop (单作业串行)<br/>PG SKIP LOCKED 抢占 queue='compute'"]
    HB["Job Lease Heartbeat Goroutine<br/>每 10s 续租 (保持到终态落盘结束!)<br/>网络错重试 · RowsAffected==0 查状态判失租/取消"]
    SUB["Cancel Listener Goroutine<br/>Redis SUBSCRIBE ch:job:cancel:{id}<br/>defer pubsub.Close() · 收到即触发 cancelJob(ReasonUserCancel)"]
    CALC["Compute Pool (errgroup)<br/>RunChunks + 节流 RedisStreamSink"]

    MAIN -->|"rootCtx"| LOOP
    LOOP -->|"为当前作业派生 jobCtx + cancelCause"| HB & SUB & CALC
    SUB -.->|"cancelCause(ReasonUserCancel)"| CALC
    HB -.->|"失租/状态变更 → cancelCause(ReasonLeaseLost/UserCancel)"| CALC
```

### 5.1 心跳与取消的精确区分（回应 P1-4 / P1-9）

使用 Go 1.20+ 标准库 **`context.WithCancelCause(rootCtx)`** 精确传递取消原因（`ReasonShutdown` / `ReasonUserCancel` / `ReasonLeaseLost`）：

1. **Heartbeat 协程不因单次 DB 抖动误杀计算**：
   - 执行续租 SQL（`WHERE id=$1 AND attempt=$2 AND status='RUNNING'`）遇到临时网络/连接错时，记录 warning 并在 30s 租约窗口内按 3s 退避重试，**不立即取消计算**；
   - 只有 SQL 成功执行且 `RowsAffected == 0` 时，立刻 `SELECT status, attempt FROM jobs WHERE id=$1`：
     - 若 `status == 'CANCELLING'` 或 `CANCELLED` → `cancelJob(ReasonUserCancel)`；
     - 若 `attempt != myAttempt` 或其他状态 → `cancelJob(ReasonLeaseLost)`（**绝不再写盘或写 DB，直接退出释放资源**）。
2. **排空期间保持心跳（解决 `stop_grace_period: 35s` 与 30s 租约矛盾）**：
   - 当收到 `SIGTERM`（`ReasonShutdown`）或用户取消（`ReasonUserCancel`）时，`CALC` 停止派发新片并排空在飞分片，**Heartbeat 协程继续对 `status IN ('RUNNING', 'CANCELLING')` 续租，直到最终状态写回 PG 完成后才通过 `stopHB()` 关闭**！
3. **检查点路径登记与优雅退出写回（严格带 `attempt` + `status` 双谓词，修复 P0-5 / P1-1 / P1-3）**：
   - **首次检查点落盘登记**：任务刚入队时 `jobs.checkpoint_path` 为 `NULL`；当 `compute-worker` 完成**第一次成功的 `ckptStore.Flush()`**（确认磁盘已有可恢复分片）后，立刻执行登记 SQL：
     ```sql
     UPDATE jobs
     SET checkpoint_path = $3, updated_at = clock_timestamp()
     WHERE id = $1 AND attempt = $2 AND status IN ('RUNNING', 'CANCELLING');
     ```
     这样若 Worker 在写出任何分片前就崩溃，Reaper 看到 `checkpoint_path IS NULL` 不会误标为可续跑的 `INTERRUPTED`。
   - **退出原因分支处理**：
     - 若退出原因是 `ReasonLeaseLost`：**不更新 DB、不落盘检查点**，直接丢弃本次计算；
     - 若退出原因是 `ReasonShutdown` 或 `ReasonUserCancel`：
       - 有检查点（已落盘过或本次 `Flush()` 成功）：校验检查点锁归属 → `ckptStore.Flush()` → 执行：
         ```sql
         UPDATE jobs
         SET status = 'INTERRUPTED', checkpoint_path = $3,
             lease_until = NULL, worker_id = NULL, updated_at = clock_timestamp()
         WHERE id = $1 AND attempt = $2 AND status IN ('RUNNING', 'CANCELLING');
         ```
         并向 Redis Stream 写 `attempt=$attempt event=interrupted`；
       - 无检查点（尚未写出任何分片或不支持检查点的任务）：执行完整终态 SQL：
         ```sql
         UPDATE jobs
         SET status = 'CANCELLED', checkpoint_path = NULL,
             lease_until = NULL, worker_id = NULL,
             finished_at = clock_timestamp(), updated_at = clock_timestamp()
         WHERE id = $1 AND attempt = $2 AND status IN ('RUNNING', 'CANCELLING');
         ```
         并向 Redis Stream 写 `attempt=$attempt event=cancelled`。
   - Redis 订阅协程在作业结束时必定执行 `defer pubsub.Close()`，并由 `sync.WaitGroup` 等待 Heartbeat 与 Cancel Listener 全部退出后才认领下一个任务，保证零 Goroutine 与连接泄漏。
   - **内置探活端口约定**：`compute-worker` 默认通过环境变量 `HEALTH_LISTEN_ADDR=127.0.0.1:8081` 暴露 `/healthz`（返回 PG/Redis 连通与进程存活状态），供 RFC-04 Docker `HEALTHCHECK` 使用。

---

## 6. 并发测试与性能工程门禁

| 验证项 | 命令 / 场景 | 验收标准 |
|---|---|---|
| CI 快速回归 + 竞态检测 | `go vet ./... && go test -race -short ./...` | 0 warning、0 data race、耗时 < 10s |
| 断点跳过断言测试 | `TestResumeSkipsCompletedChunks` | 已完成 chunk 回调计数 == 0，结果逐位一致 |
| 位图零假阴性测试 | `TestDeltaBitsetFilterEquivalence` | 开/关 64KB 位图过滤结果逐位一致 |
| 优雅取消与排空测试 | `TestCancelFlushesCheckpoint` | 取消后检查点原子落盘，续跑无损完成 |
| 性能剖析基线 | `go test -bench=. -benchmem -cpuprofile=cpu.prof ./internal/dl ./internal/speck` | 压测数据与火焰图分析写入 `docs/benchmarks/` |
| 生产诊断控制 | 环境变量 `PPROF_ENABLED=true` 时仅监听 `127.0.0.1:6060`（默认关闭） | 防止非预期暴露诊断端口 |
