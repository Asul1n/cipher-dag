# CipherDAG 开发协作与学习工作流规范

> **版本**：v2（已响应 Round-1 审核 P2-7）  
> 本文档定义 CipherDAG 整个寒假重构与演进期间的**工程协作机制、PR 生命周期、跨模型独立审核（Cross-Model Review）与知识沉淀规范**。

---

## 1. 协作角色与分工

| 角色 | 担当 | 职责边界 |
|---|---|---|
| **Owner / 终审者** | 林净凯（Asul1n） | 架构决策拍板、理解每一处改动背后的原理、GitHub PR 最终审查与 Squash Merge、Obsidian 知识内化 |
| **主架构 / 主开发 Agent** | Antigravity (`gemini-4-neon`) | 顶层 RFC 撰写、原理对比讲解、分支开发与测试编写、响应 Reviewer 意见、同步更新文档与 Obsidian 笔记 |
| **独立审核 Agent (Reviewer)** | `claudeAgent/deepseek-v4.1-flash-1214` | 以完全独立上下文审查 **RFC 架构文档** 与 **每个 PR 的 `git diff`**；专抓并发竞态、SQL/状态机边界漏洞、安全隐患、测试缺口与过度设计 |

---

## 2. 寒假「边学边做」四步节奏

每个模块严格按 4 步推进，**未完全吃透当前模块前不跳入下一关**：

1. **原理与对比先行**：动代码前，用「朴素写法 vs 工业级设计」对比讲清痛点、真实故障场景与选型权衡；
2. **分支编码 + 逐段走读**：在特性分支实现最小完整闭环，逐段拆解核心代码与原理的对应关系；
3. **实验与自动化验证**：用真实手段亲眼验证（`go test -race`、断点跳过断言、`pprof` 火焰图、杀进程验证 Lease 回收、集成测试）；
4. **独立审核 → 提 PR 合并 → 知识沉淀**：过 Reviewer 审核、提 GitHub PR 并 Squash Merge，最后沉淀进 Obsidian。

---

## 3. 标准 Git & GitHub PR 闭环（6 步）

- **主分支保护原则**：`main` 永远保持可构建、CI 全绿，**禁止直接向 `main` 提交代码或文档**。
- **GitHub 仓库必配项**（`Settings → Branches / General`）：
  1. 开启 `main` 分支保护规则（Require a pull request before merging + Require status checks to pass）；
  2. 启用 **Allow squash merging**（推荐默认）与 **Automatically delete head branches**；
  3. 严禁 `.env`、数据库密码、私钥、本地 `*.db` / `*.prof` 提交入库（由 `.gitignore` + `.dockerignore` 双重兜底）。

### 3.1 分支命名与提交规范

- 分支命名：`<type>/<short-kebab-topic>`（`docs/`、`fix/`、`chore/`、`refactor/`、`feat/`）
- 提交格式（Conventional Commits）：`<type>(<scope>): <动词开头的简明描述>`
  - 例：`fix(engine): 恢复断点时仅校验已完成 chunk，避免清空进度`
  - 合法 `type`：`feat`、`fix`、`refactor`、`perf`、`test`、`docs`、`chore`、`ci`

### 3.2 单个 PR 的完整 6 步操作清单

```bash
# Step 1: 同步主干并切新分支
git checkout main && git pull --ff-only origin main
git checkout -b <type>/<topic>

# Step 2: 边讲边做 + 小步提交 + 本地自检
#   Go:       cd backend/engine && go vet ./... && go test -race -short ./...
#   Python:   cd backend && pytest tests/unit -m "not slow"（集成测试需先 docker compose -f docker/docker-compose.dev.yml up -d 后跑 pytest tests/integration）
#   Frontend: cd frontend && npm run type-check && npm run test:run

# Step 3: 推送分支并创建 Pull Request（使用 .github/pull_request_template.md）
git push -u origin <type>/<topic>

# Step 4: 委派独立 Reviewer (claudeAgent/deepseek-v4.1-flash-1214) 审阅最新 HEAD SHA 的 diff / RFC
#   → 逐条回应并修复所有 P0 与采纳的 P1；
#   → ⚠️ 铁律：审核后只要有新的代码推送，必须以新 HEAD SHA 重新触发独立审核，并在 PR 中记录最终审核通过的 SHA！

# Step 5: 等待 GitHub Actions CI 全绿 + Reviewer 给出 APPROVE → Owner 终审执行 Squash and merge

# Step 6: 本地同步 main、清理已合并分支，并在 Obsidian 登记 PR #N 与复盘笔记
git checkout main && git pull --ff-only origin main
# 注意：Squash Merge 会生成新的合并 commit，本地旧分支不是 main 的直接祖先，
# 因此先确认 PR 已合并后使用 -D 清理本地分支（git branch -d 会提示 not fully merged）
git branch -D <type>/<topic>
```

---

## 4. 独立审核（`deepseek-v4.1-flash-1214`）分级与闭环规则

1. **两个强制卡点**：① 顶层 RFC 定稿前；② 每个 PR 合并前（基于最终推送的 HEAD SHA）。
2. **分级标准**：
   - **P0（Blocker，必须修复）**：正确性/算法错误、数据竞态、资源泄漏、安全漏洞、SQL/容器连通性错误 → 必须修复并重新审核通过才可合并；
   - **P1（Suggestion，重要改进）**：边界条件缺失、测试缺口、一致性细节 → 讨论后当次修复，或开 GitHub Issue（标注 `priority:p1` + 对应 Milestone）显式追踪；
   - **P2（Nit，细节打磨）**：命名、注释、小幅健壮性增强 → 酌情采纳，不阻塞合并。
3. **数据库迁移与破坏性变更门禁**：任何涉及 Alembic Schema 变更的 PR 必须在 PR 描述中写明 `upgrade` 影响与 `downgrade` 回滚方案，并同步更新 `CHANGELOG.md`。

---

## 5. 仓库文档 vs Obsidian 知识库双向链接规范

| 载体 | 路径 | 面向读者 | 存放内容 |
|---|---|---|---|
| **GitHub 仓库开发文档** | `/home/asuka/CryptoPlatform/docs/` | 开发者、面试官、审阅者 | 架构 RFC（`00`–`04`）、本工作流规范、压测报告（`docs/benchmarks/`）、`CHANGELOG.md` |
| **Obsidian 个人知识库** | `/home/asuka/Asuka's Original Vault/Obisidian-Vault/CipherDAG/` | 你自己（深度学习 + 面试复习） | `00-总览与寒假路线.md`、`机制/`、`问题报告/`、`复盘/`、`面试/` |

- 每篇 Obsidian 笔记通过 YAML Frontmatter 关联 `rfc`、`pr`（如 `"#1"`）与 `repo_files`，并在 `00-总览与寒假路线.md` 维护完整的 PR 进度台账。
