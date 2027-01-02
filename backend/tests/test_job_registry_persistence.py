"""job_registry：元数据落盘、重启后 interrupted、resume、remove。"""
import json
import time
from datetime import datetime, timezone

import pytest

from cipher_dag.services import job_registry as jobs


@pytest.fixture(autouse=True)
def _isolated(tmp_path):
    jobs.reset()
    jobs.configure(tmp_path)
    yield
    jobs.reset()


def _wait(job_id, timeout=3.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        st = jobs.get(job_id)
        if st and st["status"] in ("done", "error", "interrupted"):
            return st
        time.sleep(0.02)
    raise AssertionError("作业超时未完成")


def _wait_meta(job_id, status, timeout=2.0):
    path = jobs._STATE_DIR / f"{job_id}.job.json"
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            meta = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            meta = {}
        if meta.get("status") == status:
            return meta
        time.sleep(0.02)
    raise AssertionError(f"元数据未变为 {status}")


def _write_running(state_dir, job_id="j1", params=None):
    now = datetime.now(timezone.utc).isoformat()
    data = {
        "id": job_id, "status": "running", "progress": 0.0,
        "stage": None, "note": None, "error": None,
        "params": params or {
            "subcommand": "correlate",
            "checkpoint_file": str(state_dir / "c.ckpt.json"),
            "params_hash": "h",
        },
        "created_at": now, "updated_at": now,
    }
    (state_dir / f"{job_id}.job.json").write_text(
        json.dumps(data), encoding="utf-8")
    return data


def test_start_persists_metadata_and_done_status():
    jid = jobs.start(lambda cb: {"type": "result", "ok": True},
                     {"subcommand": "correlate", "jobs": 4})
    st = _wait(jid)
    assert st["status"] == "done"
    meta = _wait_meta(jid, "done")
    assert meta["params"]["jobs"] == 4
    assert meta["id"] == jid


def test_load_marks_running_as_interrupted():
    _write_running(jobs._STATE_DIR, "j1")
    assert jobs.load() == 1
    st = jobs.get("j1")
    assert st is not None and st["status"] == "interrupted"
    meta = json.loads((jobs._STATE_DIR / "j1.job.json").read_text(encoding="utf-8"))
    assert meta["status"] == "interrupted"


def test_resume_reuses_job_id_and_updates_params():
    _write_running(jobs._STATE_DIR, "j1")
    jobs.load()
    jid = jobs.resume(
        "j1",
        lambda cb: {"type": "result", "resumed": True},
        {"subcommand": "correlate", "jobs": 2},
    )
    assert jid == "j1"
    st = _wait("j1")
    assert st["status"] == "done"
    assert st["result"]["resumed"] is True
    assert st["params"]["jobs"] == 2


def test_remove_deletes_metadata():
    _write_running(jobs._STATE_DIR, "j1")
    jobs.load()
    assert jobs.remove("j1") is True
    assert jobs.get("j1") is None
    assert not (jobs._STATE_DIR / "j1.job.json").exists()


def test_resume_rejects_non_interrupted():
    jid = jobs.start(lambda cb: {"type": "result"}, {"subcommand": "correlate"})
    _wait(jid)
    with pytest.raises(jobs.NotResumableError):
        jobs.resume(jid, lambda cb: {}, {"subcommand": "correlate"})
