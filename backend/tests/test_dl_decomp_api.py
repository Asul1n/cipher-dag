# backend/tests/test_dl_decomp_api.py
"""DL 分解 API：启动 / 查询 / 参数校验 / 忙时 409。"""
import time

import pytest
from fastapi.testclient import TestClient

from cipher_dag.main import app
from cipher_dag.services.dl_decomposition import jobs


@pytest.fixture(autouse=True)
def _clean():
    jobs.reset()
    yield
    jobs.reset()


@pytest.fixture
def client():
    return TestClient(app)


def test_start_rejects_bad_hex(client):
    r = client.post("/analyze/dl-decomposition", json={
        "algorithm": "Speck-32", "inputDiff": {"x": "zzzz", "y": "0000"},
        "rounds": 4, "mask": {"x": "0008", "y": "0008"}})
    assert r.status_code == 400


def test_start_rejects_bad_rounds(client):
    r = client.post("/analyze/dl-decomposition", json={
        "algorithm": "Speck-32", "inputDiff": {"x": "8100", "y": "8102"},
        "rounds": 0, "mask": {"x": "0008", "y": "0008"}})
    assert r.status_code == 400


def test_unknown_job_404(client):
    assert client.get("/analyze/dl-decomposition/nope").status_code == 404


def test_start_and_poll_returns_theory_immediately(client, monkeypatch):
    """作业跑起来后，theory 可以立刻给出（毫秒级），truth 等穷举。"""
    import cipher_dag.api.dl_decomp_router as router_mod

    def fake_sweep(dx, dy, mx, my, rounds, split_round, progress_cb=None, **_):
        if progress_cb:
            progress_cb(1, 1)
        return {"corr_sum": 3392144503, "samples": 1 << 32,
                "families": [], "tail": {"cnt": 0, "acc": 3392144503},
                "elapsed_sec": 0.1, "candidate_source": "test"}

    monkeypatch.setattr(router_mod, "sweep", fake_sweep)

    r = client.post("/analyze/dl-decomposition", json={
        "algorithm": "Speck-32", "inputDiff": {"x": "8100", "y": "8102"},
        "rounds": 4, "mask": {"x": "0008", "y": "0008"}})
    assert r.status_code == 200
    job_id = r.json()["job_id"]

    for _ in range(300):
        st = client.get(f"/analyze/dl-decomposition/{job_id}").json()
        if st["status"] == "done":
            break
        time.sleep(0.01)
    st = client.get(f"/analyze/dl-decomposition/{job_id}").json()
    assert st["status"] == "done"
    res = st["result"]
    assert res["theory"]["correlation"] == pytest.approx(0.4250835451, abs=1e-9)
    assert res["truth"]["correlation"] == pytest.approx(3392144503 / (1 << 32), abs=1e-12)
    assert res["input_diff"] == {"x": "8100", "y": "8102"}
    assert res["mask"] == {"x": "0008", "y": "0008"}
    assert res["rounds"] == 4
