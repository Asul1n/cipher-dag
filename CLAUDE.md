# CryptoPlatform —— agent 操作手册

SPECK32 差分/线性/DL 分析平台：FastAPI 后端（`backend/app`）+ Go 引擎（`backend/engine`）+ Vue 前端（`frontend`）。
本文件是给自动化 agent（Claude Code 等）的操作约定；人用的说明见 `CHANGELOG.md` 与 `/docs` Swagger。

## 启动与关闭

```bash
# 引擎（二进制已存在于 backend/engine/bin/engine；改过 Go 代码才需要重建）
cd /home/asuka/CryptoPlatform/backend/engine && ./build.sh

# 后端（⚠️ 必须从 backend/app 目录起 —— app 内 import 是顶层风格 `from config...`，
# 从 backend/ 起会 ModuleNotFoundError: No module named 'config'）
cd /home/asuka/CryptoPlatform/backend/app && python3 -m uvicorn main:app --host 127.0.0.1 --port 8399 --log-level warning &
```

- **agent 一律用独立端口**（如 8399），避免撞上用户正在用的实例；用完关闭。
- **关闭陷阱**：`pkill -f "uvicorn main:app"` 会匹配到含该字符串的 agent 自己的 shell。
  用不自匹配的写法：`pkill -f "uvicorn main:ap[p]"`，或记 PID 后 `kill <pid>`。

## 分析回路（DL 研究）

```
POST /analyze/dl-research/{correlate,delta-dist,lin-corr,mask-scan,three-cut}
  → {"job_id": ...}                          # 409 = 已有作业在跑：不要杀，报告并等待重试（单槽）
GET  /analyze/dl-research/jobs/{id}           # 轮询：status: running→done|failed|interrupted
GET  /analyze/dl-research/runtime             # cpu_count / default_jobs / max_jobs
GET  /analyze/dl-research/baselines           # 文献与我方基线表
```

参数校验（超限直接 400，别试）：`rounds` 1..12；`n`（keyed 密钥数）1..1000；
组合数 ≤ 5000；hex 一律 4 位（dx/dy/mx/my）或 8 位（packed）。
`correlate` 支持 `seed`（keyed 默认 100 key、seed=20261008，与 crypt 仓库 `keycal` 同批密钥，可直接对拍）。
`three-cut` 支持 `maxTotalPairs`（整段真值逐对计算上限，0=全部来源对）。

作业有 chunk 级断点（`backend/logs/jobs/`），中断后同一参数可续跑；引擎改动后需重新 `build.sh`。

## 结果落库

```
POST   /analyze/results            # upsert，前端常规路径
POST   /analyze/results/import     # 批量迁移，按 id / content_hash 去重，可重复调
GET    /analyze/results?include_payload=true
DELETE /analyze/results/{id}
```

- SQLite 在 `backend/app/data/results.db`（`CRYPT_RESULTS_DB` 可覆盖）；前端 localStorage 只是缓存。
- agent 跑出的结果建议 `id` 加前缀（如 `agent-`）并在 payload 注明来源，便于与人工结果区分。

## 引擎 CLI 直调（绕过后端，适合长任务）

```
cd /home/asuka/CryptoPlatform/backend/engine
echo '<params json>' | ./bin/engine three-cut    # stdin JSON / stdout NDJSON（stage/progress/result 事件）
```

不经过作业表与 results 库；结果要落库需自行 POST `/analyze/results`。

## 口径备忘

- keyless = 轮密钥全 0（非物理变体，仅参照）；keyed = 随机 master key 全枚举精确均值。
- 相关度展示：数值与 2^指数两个都要给（如 `2.158e-5 = 2^-15.5`）。
- 本平台数值与 crypt 仓库（`~/experiment/crypt`）的真相源 `docs/superpowers/data/*.yaml` 对拍时，
  以 yaml 为准转录；平台 results.db 不是论文数据库的真相源。
