# backend/app/services/dl_decomposition/jobs.py
"""进程内作业表（平台第一个异步作业，刻意做成最小）。

- 同时只允许 1 个穷举作业（穷举吃满 CPU，并发没有收益）
- 结果留在内存，进程重启即丢（设计文档 §7 列为已知限制）
"""
from __future__ import annotations

import threading
import uuid
from typing import Callable, Dict, Optional

from loguru import logger


class BusyError(RuntimeError):
    """已有作业在运行。"""


_JOBS: Dict[str, dict] = {}
_LOCK = threading.Lock()
_SEM = threading.Semaphore(1)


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
                         "result": None, "error": None, "params": params}

    def progress_cb(done: int, total: int) -> None:
        _set(job_id, progress=(done / total) if total else 0.0)

    def worker() -> None:
        try:
            result = runner(progress_cb)
            _set(job_id, status="done", progress=1.0, result=result)
        except Exception as exc:                      # noqa: BLE001 - 作业边界
            logger.exception(f"DL 分解作业 {job_id} 失败")
            _set(job_id, status="error", error=str(exc))
        finally:
            _SEM.release()

    threading.Thread(target=worker, daemon=True).start()
    return job_id
