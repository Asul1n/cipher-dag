# backend/tests/test_dl_decomp_jobs.py
"""进程内作业表：启动 / 查询 / 忙时拒绝。"""
import time

import pytest

from cipher_dag.services.dl_decomposition import jobs


@pytest.fixture(autouse=True)
def _clean():
    jobs.reset()
    yield
    jobs.reset()


def _fast_runner(progress_cb):
    """替身 runner：立刻完成，供作业表自身的测试使用。"""
    progress_cb(1, 1)
    return {"corr_sum": 42, "samples": 1, "families": [], "tail": {"cnt": 0, "acc": 42}}


def test_start_then_get_completes():
    jid = jobs.start(_fast_runner, params={"rounds": 4})
    for _ in range(200):
        st = jobs.get(jid)
        if st["status"] == "done":
            break
        time.sleep(0.01)
    st = jobs.get(jid)
    assert st["status"] == "done"
    assert st["progress"] == 1.0
    assert st["result"]["corr_sum"] == 42


def test_get_unknown_job_returns_none():
    assert jobs.get("nope") is None


def test_second_job_rejected_while_busy():
    started = []

    def slow_runner(progress_cb):
        started.append(True)
        time.sleep(0.3)
        return {}

    jid = jobs.start(slow_runner, params={})
    with pytest.raises(jobs.BusyError):
        jobs.start(_fast_runner, params={})
    jobs.get(jid)                      # 确保 jid 有效
    for _ in range(200):
        if jobs.get(jid)["status"] != "running":
            break
        time.sleep(0.01)


def test_error_is_captured():
    def boom(progress_cb):
        raise RuntimeError("炸了")

    jid = jobs.start(boom, params={})
    for _ in range(200):
        if jobs.get(jid)["status"] == "error":
            break
        time.sleep(0.01)
    st = jobs.get(jid)
    assert st["status"] == "error"
    assert "炸了" in st["error"]
