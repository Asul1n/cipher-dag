# backend/app/services/job_registry.py
"""进程内作业表（DL 分解与 DL 研究共用）。

- 同时只允许 1 个重计算作业（引擎/穷举吃满 CPU，并发没有收益）
- 作业元数据持久化到 `CRYPT_JOBS_DIR`（默认 backend/logs/jobs）：
  后端重启后，状态为 running 的作业会被标记为 interrupted，可在前端手动续跑。
- 结果本身不落元数据（前端结果历史已有）；断点细节由引擎的 checkpoint 文件负责。
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional

from loguru import logger

# 应用侧用 `services.job_registry`、测试侧可能用 `app.services.job_registry`——
# 不同模块对象会导致作业表/信号量分裂。强制两个名字指向同一对象。
_this = sys.modules[__name__]
sys.modules.setdefault("services.job_registry", _this)
sys.modules.setdefault("app.services.job_registry", _this)
try:
    import services as _services_pkg
    _services_pkg.job_registry = _this
except ImportError:
    pass
try:
    import app.services as _app_services_pkg
    _app_services_pkg.job_registry = _this
except ImportError:
    pass

_PERSIST_INTERVAL = 2.0


class BusyError(RuntimeError):
    """已有作业在运行。"""


class NotResumableError(RuntimeError):
    """作业当前状态不允许继续。"""


def _default_state_dir() -> Path:
    return Path(os.environ.get(
        "CRYPT_JOBS_DIR",
        Path(__file__).resolve().parents[2] / "logs" / "jobs"))


_JOBS: Dict[str, dict] = {}
_LAST_PERSIST: Dict[str, float] = {}
_LOCK = threading.Lock()
_SEM = threading.Semaphore(1)
_STATE_DIR: Path = _default_state_dir()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _meta_path(job_id: str) -> Path:
    return _STATE_DIR / f"{job_id}.job.json"


def configure(state_dir: str | Path | None = None) -> None:
    """设置持久化目录；缺省回到 CRYPT_JOBS_DIR。"""
    global _STATE_DIR
    _STATE_DIR = Path(state_dir) if state_dir is not None else _default_state_dir()
    try:
        _STATE_DIR.mkdir(parents=True, exist_ok=True)
    except OSError:
        logger.exception(f"无法创建作业状态目录 {_STATE_DIR}")


class _ProgressCB:
    """进度回调：`cb(done, total)` 兼容旧用法；`cb.stage(name)` / `cb.note(text)`
    供新 runner 上报阶段与明细（如「密钥 12/100」）。"""

    def __init__(self, job_id: str):
        self.job_id = job_id

    def __call__(self, done: int, total: int) -> None:
        _set(self.job_id, progress=(done / total) if total else 0.0)

    def stage(self, name: str) -> None:
        _set(self.job_id, stage=name)

    def note(self, text: str) -> None:
        _set(self.job_id, note=text)


def reset() -> None:
    """清空作业表并重置信号量（仅供测试使用）。

    只清作业表是不够的：若上一个测试留下未释放的槽（例如 runner 抛异常但测试提前退出），
    后续测试会误报 BusyError。这里把信号量整个换新，保证测试间互不污染。
    """
    global _SEM
    with _LOCK:
        _JOBS.clear()
        _LAST_PERSIST.clear()
    _SEM = threading.Semaphore(1)
    configure()


def get(job_id: str) -> Optional[dict]:
    with _LOCK:
        job = _JOBS.get(job_id)
        return dict(job) if job else None


def list_jobs(status: Optional[str] = None) -> List[dict]:
    with _LOCK:
        jobs = [dict(j) for j in _JOBS.values()
                if status is None or j.get("status") == status]
    jobs.sort(key=lambda j: j.get("created_at", ""), reverse=True)
    return jobs


def _persist(job_id: str, force: bool = False) -> None:
    """把元数据原子写盘；进度类更新节流到 _PERSIST_INTERVAL。"""
    now = time.monotonic()
    with _LOCK:
        job = _JOBS.get(job_id)
        if job is None:
            return
        last = _LAST_PERSIST.get(job_id, 0.0)
        if not force and now - last < _PERSIST_INTERVAL:
            return
        _LAST_PERSIST[job_id] = now
        # 结果不落元数据（可能很大；前端结果历史另有存储）
        snap = {k: v for k, v in job.items() if k != "result"}
    try:
        _STATE_DIR.mkdir(parents=True, exist_ok=True)
        path = _meta_path(job_id)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(snap, ensure_ascii=False, default=str), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        logger.exception(f"作业元数据写盘失败：{job_id}")


def _set(job_id: str, **fields) -> None:
    force = "status" in fields
    with _LOCK:
        job = _JOBS.get(job_id)
        if job is None:
            return
        job.update(fields)
        job["updated_at"] = _now_iso()
    _persist(job_id, force=force)


def _spawn(job_id: str, runner: Callable[[Callable[[int, int], None]], dict],
           params: dict) -> None:
    progress_cb = _ProgressCB(job_id)

    def worker() -> None:
        t0 = time.time()
        sub = (params or {}).get("subcommand", "作业")
        try:
            result = runner(progress_cb)
            _set(job_id, status="done", progress=1.0, result=result)
            # 成功摘要由各 router 打（含结果要点）；这里只留 DEBUG 兜底，避免重复刷屏
            logger.debug(f"{sub} 作业完成，耗时 {time.time() - t0:.1f}s")
        except Exception as exc:                      # noqa: BLE001 - 作业边界
            logger.exception(f"{sub} 作业失败（耗时 {time.time() - t0:.1f}s）")
            _set(job_id, status="error", error=str(exc))
        finally:
            _SEM.release()

    threading.Thread(target=worker, daemon=True).start()


def start(runner: Callable[[Callable[[int, int], None]], dict],
          params: dict, job_id: Optional[str] = None) -> str:
    """启动一个作业。runner 接收 progress_cb(done, total) 并返回结果字典。

    job_id 传 None 时自动生成；resume 场景传回原 id。无空闲槽时抛 BusyError。
    """
    if not _SEM.acquire(blocking=False):
        raise BusyError("已有计算作业在运行")

    job_id = job_id or str(uuid.uuid4())
    now = _now_iso()
    with _LOCK:
        _JOBS[job_id] = {
            "id": job_id, "status": "running", "progress": 0.0,
            "stage": None, "note": None, "result": None, "error": None,
            "params": params, "created_at": now, "updated_at": now,
        }
    _persist(job_id, force=True)
    _spawn(job_id, runner, params)
    return job_id


def resume(job_id: str,
           runner: Callable[[Callable[[int, int], None]], dict],
           params: dict) -> str:
    """续跑一个 interrupted 作业（复用原 job id 与 checkpoint）。"""
    # 先判状态再抢槽：状态不对时给出明确的 409 语义，而不是笼统的 Busy
    with _LOCK:
        job = _JOBS.get(job_id)
        if job is None:
            raise NotResumableError("作业不存在或未加载")
        if job.get("status") != "interrupted":
            raise NotResumableError(f"作业状态为 {job.get('status')}，不能继续")
    if not _SEM.acquire(blocking=False):
        raise BusyError("已有计算作业在运行")
    with _LOCK:
        job = _JOBS.get(job_id)
        if job is None or job.get("status") != "interrupted":
            _SEM.release()
            raise NotResumableError("作业状态已变化，不能继续")
        job.update({"status": "running", "params": params, "error": None,
                    "result": None, "updated_at": _now_iso()})
    _persist(job_id, force=True)
    _spawn(job_id, runner, params)
    return job_id


def remove(job_id: str) -> bool:
    """从内存与磁盘移除作业元数据（checkpoint 由调用方清理）。"""
    with _LOCK:
        existed = _JOBS.pop(job_id, None) is not None
        _LAST_PERSIST.pop(job_id, None)
    try:
        _meta_path(job_id).unlink(missing_ok=True)
    except OSError:
        logger.exception(f"删除作业元数据失败：{job_id}")
    return existed


def load(state_dir: str | Path | None = None) -> int:
    """加载上次进程遗留的 running 作业，标记为 interrupted；返回加载数量。"""
    if state_dir is not None:
        configure(state_dir)
    _STATE_DIR.mkdir(parents=True, exist_ok=True)
    loaded = 0
    for path in sorted(_STATE_DIR.glob("*.job.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            logger.warning(f"跳过损坏的作业元数据：{path.name}")
            continue
        if data.get("status") != "running":
            continue
        job_id = str(data.get("id") or path.name[: -len(".job.json")])
        data["id"] = job_id
        data["status"] = "interrupted"
        data["updated_at"] = _now_iso()
        with _LOCK:
            if job_id in _JOBS:
                continue
            _JOBS[job_id] = data
        _persist(job_id, force=True)
        loaded += 1
    if loaded:
        logger.info(f"已加载 {loaded} 个中断作业（可手动继续）")
    return loaded
