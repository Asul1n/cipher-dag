# CipherDAG 架构设计文档索引

原单文件草稿已拆分为一套完整的专题 RFC 架构设计文档，请按顺序阅读与评审：

1. **[RFC-00：顶层系统架构总览](./00-system-overview.md)** — 六容器异构多 Worker 拓扑、全链路数据流、目标目录结构与 PR 演进地图
2. **[RFC-01：ARX DAG 编译器与前端 UI/UX 架构](./01-compiler-ir-and-frontend.md)** — 三段式编译器（Validator → SSA `ARX-IR` → STP/MILP Backends）、统一 `DeadlineContext` 与前端 7 项设计漏洞重构
3. **[RFC-02：Go 常驻高并发计算服务与性能工程](./02-go-compute-worker.md)** — CLI/Worker 双入口、动态分片 Worker Pool、无锁/防伪共享与位图优化、心跳续租与优雅停机、`-race`/`pprof`/Benchmark
4. **[RFC-03：PostgreSQL + Redis 分布式异步调度与 SSE 协议](./03-async-scheduler-pg-redis.md)** — `FOR UPDATE SKIP LOCKED` 抢单、Lease + Fencing Token 防脑裂、Reaper 故障回收、双重幂等、Redis Streams SSE 与 Lua 分布式锁
5. **[RFC-04：Docker 多阶段容器化与生产级容器治理](./04-docker-and-container-ops.md)** — 4 份多阶段 Dockerfile、双网络隔离、SSE Nginx 防坑、`automaxprocs`/cgroup 配额、`init: true` 防僵尸进程与 GitHub Actions CI
