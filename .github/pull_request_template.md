## 改动背景与目标

<!-- 简述本 PR 解决什么问题或实现什么功能 -->

- 关联 RFC / 文档：`docs/architecture/...`
- 关联 Issue：`#`（如有）
- 所属里程碑：PR # / M1 / M2 / M3 / M4

## 核心变更清单

- [ ] ...
- [ ] ...

## 原理与关键设计权衡

<!-- 记录本 PR 涉及的核心技术原理或取舍（便于日后复盘与面试回顾） -->

## 破坏性变更与迁移 / 回滚评估

- [ ] 无破坏性变更（或已提供兼容 shim）
- [ ] 涉及数据库迁移（Alembic）：已验证 `upgrade head` 与 `downgrade -1` 回滚方案
- [ ] 已同步更新相关 RFC / `CHANGELOG.md`

## 验证与测试证据

- [ ] Go：`cd backend/engine && go vet ./... && go test -race -short ./...`
- [ ] Python 单元测试：`cd backend && pytest tests/unit -m "not slow"`（涉及 PG/Redis 改动补跑 `pytest tests/integration`）
- [ ] Frontend：`cd frontend && npm run type-check && npm run test:run`
- [ ] 其他验证（集成测试 / `pprof` / 故障注入 / Docker 冒烟）：

## 独立审核记录（`claudeAgent/deepseek-v4.1-flash-1214`）

- 最终审阅 Commit SHA：
- 审核结论：`APPROVE` / `REQUEST_CHANGES`
- 发现的 P0 / P1 及修复说明：
- 转为后续 Issue 跟踪的项（含 Issue 编号）：

## 知识沉淀（Obsidian）

- 关联学习笔记 / 问题报告 / 复盘：`CipherDAG/...`
