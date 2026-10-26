# backend/app/services/job_registry.py
"""进程内作业表（DL 分解与 DL 研究共用，刻意保持最小）。

- 同时只允许 1 个重计算作业（引擎/穷举吃满 CPU，并发没有收益）
- 结果留在内存，进程重启即丢（设计文档 §7 列为已知限制）
"""
from __future__ import annotations

import threading
import time
import uuid
from typing import Callable, Dict, Optional

from loguru import logger


class BusyError(RuntimeError):
    """已有作业在运行。"""


_JOBS: Dict[str, dict] = {}
_LOCK = threading.Lock()
_SEM = threading.Semaphore(1)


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
    """清空作业表**并重置信号量**（仅供测试使用）。

    只清作业表是不够的：若上一个测试留下未释放的槽（例如 runner 抛异常但测试提前退出），
    后续测试会误报 BusyError。这里把信号量整个换新，保证测试间互不污染。
    """
    global _SEM
    with _LOCK:
        _JOBS.clear()
    _SEM = threading.Semaphore(1)


def get(job_id: str) -> Optional[dict]:
    with _LOCK:
        job = _JOBS.get(job_id)
        return dict(job) if job else None


def _set(job_id: str, **fields) -> None:
    with _LOCK:
        if job_id in _JOBS:
            _JOBS[job_id].update(fields)


def start(runner: Callable[[Callable[[int, int], None]], dict],
          params: dict) -> str:
    """启动一个作业。runner 接收 progress_cb(done, total) 并返回结果字典。

    无空闲槽时抛 BusyError。
    """
    if not _SEM.acquire(blocking=False):
        raise BusyError("已有 DL 分解作业在运行")

    job_id = str(uuid.uuid4())
    with _LOCK:
        _JOBS[job_id] = {"status": "running", "progress": 0.0,
                         "stage": None, "note": None,
                         "result": None, "error": None, "params": params}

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
    return job_id
