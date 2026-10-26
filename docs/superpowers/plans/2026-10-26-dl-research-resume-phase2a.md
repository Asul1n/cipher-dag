# DL 研究断点续跑 Phase 2A（correlate 垂直切片）实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 后端重启后，未完成的 `correlate` 作业以「已中断」出现；手动「继续」从 chunk 级断点续跑，结果与不中断运行逐位一致。

**Architecture:** 引擎用新的 `internal/ckpt` 包把每个扫描单元的 16 个 chunk 部分量原子落盘；`speck` 增加可恢复的 chunked 相关度函数。后端 `job_registry` 持久化作业元数据并在启动时把 `running` 标记为 `interrupted`；router 生成稳定 job id、checkpoint 路径与参数哈希，新增 list/resume/delete 端点。前端在 DL 研究页展示未完成作业卡片，手动续跑。

**Tech Stack:** Go（引擎）、Python/FastAPI（后端）、Vue 3 + Element Plus + vitest（前端）。

**范围:** 本计划只覆盖 `correlate`（keyless/keyed）。delta-dist / lin-corr / mask-scan / three-cut 在后续计划复用同一套 ckpt + 调度模式。

---

## 文件结构

- Create `backend/engine/internal/ckpt/ckpt.go` — 检查点文件、flock、原子写、节流 flush。
- Create `backend/engine/internal/ckpt/ckpt_test.go` — 保存/加载、哈希不匹配、锁冲突、损坏恢复。
- Modify `backend/engine/internal/speck/speck.go` — 增加 `CorrChunkState` 与
  `DlCorrelationChunkedState`；`DlCorrelationKeylessChunked` 改为其包装。
- Modify `backend/engine/internal/speck/speck_test.go` — 断点续跑逐位一致。
- Modify `backend/engine/cmd/engine/main.go` — `runCorrelate` 打开 checkpoint，
  keyless 单单元、keyed 每 key 一个单元，完成后删除检查点；新增 `warning` 事件。
- Modify `backend/app/services/job_registry.py` — 元数据持久化、`load()`、
  `start(job_id=...)`、`resume()`、`list_jobs()`、`remove()`。
- Modify `backend/app/api/dl_research_router.py` — 预生成 job id、checkpoint 路径、
  参数哈希；`GET /dl-research/jobs?status=interrupted`、`POST .../resume`、
  `DELETE .../jobs/{id}`；启动日志标注「断点续跑」。
- Modify `backend/app/services/dl_engine/runner.py` — 注入
  `CRYPT_ENGINE_CHECKPOINT` / `CRYPT_ENGINE_PARAMS_HASH`。
- Modify `backend/tests/test_dl_engine_runner.py` — 环境变量断言。
- Modify `backend/tests/test_dl_research_api.py` — 持久化/中断/resume/delete。
- Create `backend/tests/test_engine_resume_acceptance.py`（slow）— 真实引擎中途 kill 后续跑逐位一致。
- Modify `frontend/src/api/analyze/dlResearch.ts` — 中断作业类型/list/resume/delete。
- Modify `frontend/src/api/analyze/dlResearch.test.ts` — API 客户端测试。
- Modify `frontend/src/views/analysis-modes/DlResearchPanel.vue` — 未完成作业卡片、续跑/丢弃。
- Modify `frontend/src/views/analysis-modes/DlResearchPanel.test.ts` — 卡片与续跑测试。

---

### Task 1: 检查点存储包

**Files:** Create `backend/engine/internal/ckpt/ckpt.go`, `ckpt_test.go`

- [ ] **Step 1: 写失败测试** `ckpt_test.go`

```go
package ckpt

import (
    "os"
    "path/filepath"
    "testing"
)

type state struct {
    Done [16]bool   `json:"done"`
    Eq   [16]uint64 `json:"eq"`
}

func TestSaveLoadRoundTrip(t *testing.T) {
    path := filepath.Join(t.TempDir(), "job.ckpt.json")
    s, err := Open(path, "correlate", "hash-1")
    if err != nil { t.Fatal(err) }
    if s.Corrupt { t.Fatal("fresh store should not be corrupt") }
    var st state
    st.Done[0], st.Eq[0] = true, 42
    s.Save("scan", &st)

    s2, err := Open(path, "correlate", "hash-1")
    if err != nil { t.Fatal(err) }
    var got state
    if !s2.Load("scan", &got) { t.Fatal("expected saved unit") }
    if !got.Done[0] || got.Eq[0] != 42 { t.Fatalf("got %+v", got) }
    s2.Close(); s.Close()
}

func TestHashMismatchRejected(t *testing.T) {
    path := filepath.Join(t.TempDir(), "job.ckpt.json")
    s, _ := Open(path, "correlate", "hash-1")
    s.Save("scan", &state{})
    s.Close()
    if _, err := Open(path, "correlate", "hash-2"); err == nil {
        t.Fatal("hash mismatch should fail")
    }
    if _, err := Open(path, "three-cut", "hash-1"); err == nil {
        t.Fatal("subcommand mismatch should fail")
    }
}

func TestLockPreventsSecondWriter(t *testing.T) {
    path := filepath.Join(t.TempDir(), "job.ckpt.json")
    s, _ := Open(path, "correlate", "h")
    if _, err := Open(path, "correlate", "h"); err == nil {
        t.Fatal("second open should be locked")
    }
    s.Close()
}

func TestCorruptFileStartsFresh(t *testing.T) {
    path := filepath.Join(t.TempDir(), "job.ckpt.json")
    os.WriteFile(path, []byte("{not json"), 0o644)
    s, err := Open(path, "correlate", "h")
    if err != nil { t.Fatal(err) }
    if !s.Corrupt { t.Fatal("corrupt flag expected") }
    s.Close()
}

func TestRemoveDeletesCheckpoint(t *testing.T) {
    path := filepath.Join(t.TempDir(), "job.ckpt.json")
    s, _ := Open(path, "correlate", "h")
    s.Save("scan", &state{})
    s.Remove()
    if _, err := os.Stat(path); !os.IsNotExist(err) { t.Fatal("checkpoint should be gone") }
    s.Close()
    if _, err := os.Stat(path); !os.IsNotExist(err) { t.Fatal("Close must not recreate") }
}
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd backend/engine && go test ./internal/ckpt`
Expected: build failed / undefined.

- [ ] **Step 3: 实现 `ckpt.go`**

```go
// Package ckpt 提供引擎的 chunk 级断点文件：flock 防并发、原子写、节流 flush。
package ckpt

import (
    "encoding/json"
    "fmt"
    "os"
    "path/filepath"
    "sync"
    "syscall"
    "time"
)

const Version = 1
const flushInterval = 500 * time.Millisecond

type fileData struct {
    Version    int                        `json:"version"`
    Subcommand string                     `json:"subcommand"`
    ParamsHash string                     `json:"params_hash"`
    Units      map[string]json.RawMessage `json:"units"`
}

type Store struct {
    path    string
    lock    *os.File
    data    fileData
    mu      sync.Mutex
    dirty   bool
    last    time.Time
    removed bool
    Corrupt bool
}

func Open(path, subcommand, paramsHash string) (*Store, error) {
    if path == "" {
        return &Store{}, nil
    }
    st := &Store{path: path, data: fileData{Version: Version, Subcommand: subcommand,
        ParamsHash: paramsHash, Units: map[string]json.RawMessage{}}}
    if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
        return nil, err
    }
    lf, err := os.OpenFile(path+".lock", os.O_CREATE|os.O_RDWR, 0o644)
    if err != nil {
        return nil, err
    }
    if err := syscall.Flock(int(lf.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); err != nil {
        lf.Close()
        return nil, fmt.Errorf("检查点被占用：%w", err)
    }
    st.lock = lf
    if raw, err := os.ReadFile(path); err == nil {
        var d fileData
        if err := json.Unmarshal(raw, &d); err != nil {
            st.Corrupt = true
        } else if d.Version != Version || d.Subcommand != subcommand {
            st.Close()
            return nil, fmt.Errorf("检查点与当前作业不匹配（%s/%s）", d.Subcommand, subcommand)
        } else if d.ParamsHash != paramsHash {
            st.Close()
            return nil, fmt.Errorf("检查点参数哈希不匹配")
        } else {
            st.data = d
            if st.data.Units == nil {
                st.data.Units = map[string]json.RawMessage{}
            }
        }
    }
    st.last = time.Now()
    return st, nil
}

func (s *Store) Enabled() bool { return s != nil && s.path != "" }

func (s *Store) Load(key string, v any) bool {
    if !s.Enabled() {
        return false
    }
    s.mu.Lock()
    raw, ok := s.data.Units[key]
    s.mu.Unlock()
    return ok && json.Unmarshal(raw, v) == nil
}

func (s *Store) Save(key string, v any) {
    if !s.Enabled() {
        return
    }
    raw, err := json.Marshal(v)
    if err != nil {
        return
    }
    s.mu.Lock()
    if s.removed {
        s.mu.Unlock()
        return
    }
    s.data.Units[key] = raw
    s.dirty = true
    due := time.Since(s.last) >= flushInterval
    s.mu.Unlock()
    if due {
        _ = s.Flush()
    }
}

func (s *Store) Flush() error {
    if !s.Enabled() {
        return nil
    }
    s.mu.Lock()
    if s.removed || !s.dirty {
        s.mu.Unlock()
        return nil
    }
    raw, err := json.Marshal(s.data)
    s.dirty = false
    s.last = time.Now()
    s.mu.Unlock()
    if err != nil {
        return err
    }
    tmp := s.path + ".tmp"
    if err := os.WriteFile(tmp, raw, 0o644); err != nil {
        return err
    }
    return os.Rename(tmp, s.path)
}

func (s *Store) Close() {
    if !s.Enabled() {
        return
    }
    _ = s.Flush()
    if s.lock != nil {
        _ = syscall.Flock(int(s.lock.Fd()), syscall.LOCK_UN)
        _ = s.lock.Close()
        s.lock = nil
    }
}

func (s *Store) Remove() {
    if !s.Enabled() {
        return
    }
    s.mu.Lock()
    s.removed = true
    s.mu.Unlock()
    _ = os.Remove(s.path)
    if s.lock != nil {
        _ = syscall.Flock(int(s.lock.Fd()), syscall.LOCK_UN)
        _ = s.lock.Close()
        s.lock = nil
    }
    _ = os.Remove(s.path + ".lock")
    _ = os.Remove(s.path + ".tmp")
}
```

- [ ] **Step 4: 跑测试确认通过**

Run: `cd backend/engine && go test ./internal/ckpt`
Expected: PASS（5 tests）。

---

### Task 2: 可恢复的 chunked 相关度

**Files:** Modify `backend/engine/internal/speck/speck.go`, `speck_test.go`

- [ ] **Step 1: 追加失败测试**

```go
func TestCorrChunkStateResumeMatchesFull(t *testing.T) {
    const da, db, ma, mb, r = uint16(0x0211), uint16(0x0a04), uint16(0x0008), uint16(0x0008), 3
    full := DlCorrelationKeyless(da, db, ma, mb, r)

    var st CorrChunkState
    got1 := DlCorrelationChunkedState(make([]uint16, 22), da, db, ma, mb, r, &st, nil, nil)
    if got1 != full { t.Fatalf("新跑 %v != full %v", got1, full) }

    // 丢掉后 8 块，保留前 8 块的 done/eq，模拟中断后续跑
    for c := 8; c < 16; c++ { st.Done[c] = false; st.Eq[c] = 0 }
    got2 := DlCorrelationChunkedState(make([]uint16, 22), da, db, ma, mb, r, &st, nil, nil)
    if got2 != full { t.Fatalf("续跑 %v != full %v", got2, full) }
}
```

- [ ] **Step 2: 跑测试确认失败** `go test ./internal/speck -run TestCorrChunkStateResumeMatchesFull`

- [ ] **Step 3: 实现**

在 `speck.go` 增加：

```go
// CorrChunkState 是 keyless/keyed 相关度扫描的 chunk 级断点状态。
type CorrChunkState struct {
    Done [16]bool   `json:"done"`
    Eq   [16]uint64 `json:"eq"`
}

// DlCorrelationChunkedState 与 DlCorrelationKeylessChunked 同口径，但支持断点：
// 已完成的 chunk 跳过，部分 eq 从 st 读取；每完成一块调用 save。
func DlCorrelationChunkedState(kk []uint16, da, db, ma, mb uint16, r int,
    st *CorrChunkState, save func(), prog func(done, total int)) float64 {
    const chunks = 16
    if st == nil {
        st = &CorrChunkState{}
    }
    var mu sync.Mutex
    var wg sync.WaitGroup
    done := 0
    for c := 0; c < chunks; c++ {
        if st.Done[c] {
            done++
            continue
        }
        wg.Add(1)
        go func(c int) {
            defer wg.Done()
            var eq uint64
            lo := c << 12
            for xa := lo; xa < lo+4096; xa++ {
                ua := uint16(xa)
                for xb := 0; xb < 0x10000; xb++ {
                    ub := uint16(xb)
                    a1, b1 := Encrypt(ua, ub, kk, r)
                    a2, b2 := Encrypt(ua^da, ub^db, kk, r)
                    if maskParity(a1^a2, ma)^maskParity(b1^b2, mb) == 0 {
                        eq++
                    }
                }
            }
            mu.Lock()
            st.Eq[c] = eq
            st.Done[c] = true
            done++
            if save != nil {
                save()
            }
            if prog != nil {
                prog(done, chunks)
            }
            mu.Unlock()
        }(c)
    }
    wg.Wait()
    var eq uint64
    for c := 0; c < chunks; c++ {
        eq += st.Eq[c]
    }
    return 2*float64(eq)/4294967296.0 - 1
}
```

并把 `DlCorrelationKeylessChunked` 改为：

```go
func DlCorrelationKeylessChunked(da, db, ma, mb uint16, r int, prog func(done, total int)) float64 {
    return DlCorrelationChunkedState(make([]uint16, 22), da, db, ma, mb, r,
        &CorrChunkState{}, nil, prog)
}
```

- [ ] **Step 4: 跑测试** `go test ./internal/speck`（全部通过，含原有逐位对拍）。

---

### Task 3: 引擎 correlate 接入断点

**Files:** Modify `backend/engine/cmd/engine/main.go`

- [ ] **Step 1: 增加 warning 事件与 store 打开辅助**

```go
func (w *eventWriter) warning(msg string) {
    w.emit(map[string]any{"type": "warning", "message": msg})
}

func openCheckpoint(subcommand, paramsHash string) *ckpt.Store {
    path := os.Getenv("CRYPT_ENGINE_CHECKPOINT")
    st, err := ckpt.Open(path, subcommand, paramsHash)
    if err != nil {
        fatalf(&eventWriter{enc: json.NewEncoder(os.Stdout)}, "断点无法恢复：%v", err)
    }
    return st
}
```

`import "cryptengine/internal/ckpt"`。

- [ ] **Step 2: keyless 路径**

在 `runCorrelate` 的 keyless 分支：

```go
store := openCheckpoint("correlate", os.Getenv("CRYPT_ENGINE_PARAMS_HASH"))
defer store.Close()
if store.Corrupt {
    w.warning("检查点损坏，已从头开始")
}
var st speck.CorrChunkState
store.Load("scan", &st)
c := speck.DlCorrelationChunkedState(make([]uint16, 22), dx, dy, mx, my, p.Rounds,
    &st, func() { store.Save("scan", &st) }, w.progress())
store.Remove()
w.emit(result...)
return
```

- [ ] **Step 3: keyed 路径**

把 key 并行的循环替换为按 key 顺序的 chunked 扫描：

```go
store := openCheckpoint("correlate", os.Getenv("CRYPT_ENGINE_PARAMS_HASH"))
defer store.Close()
if store.Corrupt { w.warning("检查点损坏，已从头开始") }
keys := keygen.Keys22(p.N, p.Seed)
corrs := make([]float64, p.N)
totalChunks := p.N * 16
for i, key := range keys {
    var st speck.CorrChunkState
    unit := fmt.Sprintf("key:%d", i)
    store.Load(unit, &st)
    corrs[i] = speck.DlCorrelationChunkedState(key, dx, dy, mx, my, p.Rounds, &st,
        func() { store.Save(unit, &st) },
        func(done, _ int) {
            w.emit(map[string]any{"type": "progress", "done": i*16 + done, "total": totalChunks})
        })
    w.emit(map[string]any{"type": "key_done", "i": i, "corr": corrs[i]})
}
store.Remove()
```

保留原有 mean/std/min/max/result 组装。

- [ ] **Step 4: 手工验证**

```bash
cd backend/engine && ./build.sh
printf '%s' '{"dx":"0211","dy":"0a04","mx":"0008","my":"0008","rounds":2,"mode":"keyless"}' \
  | CRYPT_ENGINE_CHECKPOINT=/tmp/c.ckpt.json CRYPT_ENGINE_PARAMS_HASH=h \
    bin/engine correlate | tail -1
```
Expected: result 事件；`/tmp/c.ckpt.json` 已删除（成功完成）。

---

### Task 4: 后端作业持久化与中断标记

**Files:** Modify `backend/app/services/job_registry.py`

- [ ] **Step 1: 实现要点**

- `_STATE_DIR = Path(os.environ.get("CRYPT_JOBS_DIR", Path(__file__).resolve().parents[2] / "logs" / "jobs"))`
- `_LAST_PERSIST: dict[str,float]`；`_persist(job_id, force=False)` 原子写
  `<id>.job.json`（写入 id/status/progress/stage/note/error/params/created_at/updated_at）。
- `_set` 中状态变化强制持久化，其余节流 2s。
- `start(runner, params, job_id=None)`：可复用传入的 job_id。
- `load()`：扫描 `*.job.json`，`status == "running"` → `"interrupted"` 并写入 `_JOBS`。
- `resume(job_id, runner, params)`：仅允许 `interrupted`；更新 params/status running/error None，
  获取信号量并起线程。
- `list_jobs(status=None)`、`remove(job_id)`（删元数据）。
- `reset()` 同时清 `_LAST_PERSIST`。

- [ ] **Step 2: 测试**（新文件 `backend/tests/test_job_registry_persistence.py`）

用 `tmp_path` 设置 `jobs._STATE_DIR`，假 runner 返回结果；断言：
- start 后 `<id>.job.json` 存在；
- `_JOBS.clear()` + `load()` 后状态为 `interrupted`；
- `resume` 后同 id 状态 running 并最终 done；
- `remove` 后元数据文件消失。

Run: `pytest tests/test_job_registry_persistence.py -q`

---

### Task 5: Router 断点路径、哈希、list/resume/delete

**Files:** Modify `backend/app/api/dl_research_router.py`, `backend/app/services/dl_engine/runner.py`, tests.

- [ ] **Step 1: 生成稳定 job id 与哈希**

`_params_hash(subcommand, params)`：去掉 `jobs/checkpoint_file/params_hash/log_file/subcommand`，
`json.dumps(..., sort_keys=True, separators=(",",":"))` → sha256。

`_start_job` 改为：

```python
job_id = str(uuid.uuid4())
log_path = _JOBS_LOG_DIR / f"{job_id}.ndjson"
ckpt_path = _JOBS_LOG_DIR / f"{job_id}.ckpt.json"
params_hash = _params_hash(subcommand, params)
job_params = {"subcommand": subcommand, "log_file": str(log_path),
              "checkpoint_file": str(ckpt_path), "params_hash": params_hash, **params}
...
job_id = jobs.start(runner_cb, job_params, job_id=job_id)
resume_note = " · 断点续跑" if ckpt_path.exists() else ""
logger.info(f"DL 研究作业启动 · {subcommand} · ...{suffix}{resume_note}")
```

`runner_cb` 用 `job_params` 调 `run_engine`。correlate 的 `include_theory` 放进 `params`。

- [ ] **Step 2: runner 环境**

`run_engine` 在现有 `jobs` env 基础上增加：

```python
ckpt = params.get("checkpoint_file")
if ckpt:
    env = env or os.environ.copy()
    env["CRYPT_ENGINE_CHECKPOINT"] = str(ckpt)
ph = params.get("params_hash")
if ph:
    env = env or os.environ.copy()
    env["CRYPT_ENGINE_PARAMS_HASH"] = str(ph)
```

- [ ] **Step 3: 端点**

- `GET /dl-research/jobs`（query `status`，默认 interrupted）：只列 `correlate`（Phase 2A），
  返回 `job_id/subcommand/status/progress/stage/note/created_at/updated_at/params_summary/jobs/checkpoint_exists`。
- `POST /dl-research/jobs/{job_id}/resume`：body 可带 `jobs`；仅 `interrupted` 且
  `subcommand == "correlate"`；用持久化 params 重建 runner（保留 `include_theory` 后处理），
  `jobs.resume(...)`，返回 `{job_id}`。
- `DELETE /dl-research/jobs/{job_id}`：拒绝 running；删除元数据 + checkpoint/.lock/.tmp，保留日志。
- 路由里的 `warning` 事件：`logger.warning(msg)`（前端可忽略）。

- [ ] **Step 4: 测试**

扩展 `test_dl_research_api.py`：
- fake runner 捕获 `checkpoint_file/params_hash`；
- 模拟中断（清内存 + `jobs.load()`）→ list 返回该 correlate 作业；
- resume 后同 job id、状态 running、jobs 覆盖生效；
- delete 后 list 为空、checkpoint 文件消失。

Run: `pytest tests/test_dl_research_api.py tests/test_dl_engine_runner.py -q`

---

### Task 6: 前端未完成作业卡片

**Files:** Modify `frontend/src/api/analyze/dlResearch.ts`, `dlResearch.test.ts`,
`DlResearchPanel.vue`, `DlResearchPanel.test.ts`

- [ ] **Step 1: API**

```ts
export interface InterruptedJob {
  job_id: string; subcommand: string; status: string; progress: number
  stage?: string | null; note?: string | null
  created_at?: string; updated_at?: string
  params_summary: string; jobs?: number; checkpoint_exists: boolean
}
export async function listInterruptedJobs() {
  const { data } = await apiClient.get<{ jobs: InterruptedJob[] }>(
    '/analyze/dl-research/jobs', { params: { status: 'interrupted' } })
  return data.jobs
}
export async function resumeJob(jobId: string, jobs: number) {
  const { data } = await apiClient.post<{ job_id: string }>(
    `/analyze/dl-research/jobs/${jobId}/resume`, { jobs })
  return data.job_id
}
export async function discardJob(jobId: string) {
  await apiClient.delete(`/analyze/dl-research/jobs/${jobId}`)
}
```

- [ ] **Step 2: 面板**

- `onMounted` 同时 `listInterruptedJobs()`；新增 `interruptedJobs` ref。
- 步骤条上方（或下方）加 `ConfigCard title="未完成作业"`，仅在有中断作业时显示：
  表格列：时间/参数摘要/阶段与进度/断点/操作「继续」「丢弃」。
- `resumeInterrupted(job)`：`resumeJob(job.job_id, runtimeJobs.value)` → 关闭/刷新列表 →
  `resultKind='correlate'; running=true; progress=job.progress; startPolling(job.job_id,'correlate')`。
- `discardInterrupted(job)`：`discardJob` → 刷新列表。
- 续跑失败（哈希不匹配/锁）显示 `jobError`。

- [ ] **Step 3: 测试**

- API mock 增加 `listInterruptedJobs/resumeJob/discardJob`。
- 面板测试：有中断作业时渲染卡片；点「继续」调用 resume 并开始轮询；点「丢弃」调用 delete 并移除行。

Run: `cd frontend && npx vitest run src/views/analysis-modes/DlResearchPanel.test.ts src/api/analyze/dlResearch.test.ts`

---

### Task 7: 真实引擎中途中止逐位一致（slow 验收）

**Files:** Create `backend/tests/test_engine_resume_acceptance.py`

- [ ] **Step 1: 测试**

用 `subprocess.Popen` 跑 `backend/engine/bin/engine correlate`（2 轮 keyless，临时 checkpoint 路径、
固定 params hash），读到第一条 progress 后 `kill()`；然后用同一 checkpoint/参数再跑一次，
对比最后一次完整运行的结果 `corr`（`pytest.approx(..., abs=0)` 或完全相等）。
标记 `@pytest.mark.slow`。

- [ ] **Step 2: 跑**

```bash
cd backend && /home/asuka/miniconda3/bin/python -m pytest tests/test_engine_resume_acceptance.py -q -m slow
```
Expected: PASS；第二次运行日志/进度显示从断点继续。

---

## 后续计划（Phase 2B+）

复用 Task 1-3 的 `ckpt` 与 chunked 状态模式，依次接：
- delta-dist（每来源组一个单元，逐候选 counts）
- lin-corr（每 λ 组一个单元，逐 μ sums）
- mask-scan（每作业一个单元，s/g/ex 部分量）
- three-cut（p/q 组、b 组合、totals 来源对、keyed 每 key）
每接入一个子命令，扩展后端 `_RESUMABLE` 与前端续跑分发，并补一条 slow 验收。

## 验证清单

- [ ] `cd backend/engine && go test ./...`（除既有 slow）
- [ ] `cd backend && pytest tests/test_job_registry_persistence.py tests/test_dl_research_api.py tests/test_dl_engine_runner.py -q`
- [ ] `cd backend && pytest -q -m slow tests/test_engine_resume_acceptance.py`
- [ ] `cd frontend && npx vitest run && npx vue-tsc --noEmit`
- [ ] 手工：启动 correlate（keyless）→ 中途杀后端 → 重启 → 未完成作业出现 → 继续 → 结果与完整跑一致
