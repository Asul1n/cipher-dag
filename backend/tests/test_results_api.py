# backend/tests/test_results_api.py
"""结果历史 SQLite 存储：CRUD、摘要/完整 payload、迁移去重、参数校验。"""
import copy

import pytest
from fastapi.testclient import TestClient

from cipher_dag.main import app
from cipher_dag.api import results_router as router
from cipher_dag.services.results.store import ResultsStore

client = TestClient(app)


@pytest.fixture
def store(tmp_path, monkeypatch):
    s = ResultsStore(tmp_path / "results.db")
    monkeypatch.setattr(router, "get_store", lambda: s)
    return s


def _item(rid: str = "r1") -> dict:
    return {
        "id": rid,
        "timestamp": "2026-10-26T12:00:00+00:00",
        "algorithm": "Speck-32",
        "rounds": 11,
        "status": "sat",
        "paths_count": 0,
        "execution_time": 12.5,
        "dlResearch": {
            "kind": "three-cut",
            "result": {
                "type": "result",
                "params": {"r1": 4, "rm": 5, "r2": 2, "mode": "keyless"},
                "rows": [{"delta": "81028100", "mu": "00020000", "p": 0.5, "b": 1, "q": 0.5, "c": 0.125}],
                "totals": [{"dx": "0211", "dy": "0a04", "lam": "00040004", "c": 0.125, "power2": "2^-3"}],
                "elapsed_sec": 12.5,
            },
        },
    }


def test_results_crud_and_payload_modes(store):
    res = client.post("/analyze/results", json=_item())
    assert res.status_code == 200
    assert res.json()["ok"] is True

    # 摘要模式：不含完整 payload
    res = client.get("/analyze/results")
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 1
    summary = body["items"][0]
    assert summary["id"] == "r1"
    assert summary["kind"] == "dl-research:three-cut"
    assert summary["algorithm"] == "Speck-32"
    assert summary["rounds"] == 11
    assert "dlResearch" not in summary

    # 完整模式
    res = client.get("/analyze/results", params={"include_payload": True})
    assert res.status_code == 200
    full = res.json()["items"][0]
    assert full["id"] == "r1"
    assert full["dlResearch"]["kind"] == "three-cut"
    assert full["timestamp"] == "2026-10-26T12:00:00+00:00"

    # 单条
    res = client.get("/analyze/results/r1")
    assert res.status_code == 200
    assert res.json()["dlResearch"]["result"]["elapsed_sec"] == 12.5

    res = client.get("/analyze/results/nope")
    assert res.status_code == 404

    res = client.delete("/analyze/results/r1")
    assert res.json() == {"deleted": True}
    assert client.get("/analyze/results").json()["total"] == 0


def test_results_import_dedupes_by_id_and_content(store):
    a = _item("a")
    b = _item("b")
    b["dlResearch"]["result"]["elapsed_sec"] = 99  # 改变结果本体，避免与 a 同内容

    res = client.post("/analyze/results/import", json={"items": [a, b]})
    assert res.status_code == 200
    assert res.json() == {"imported": 2, "skipped": 0}
    assert client.get("/analyze/results").json()["total"] == 2

    # 重复导入：按 id 去重
    res = client.post("/analyze/results/import", json={"items": [a, b]})
    assert res.json() == {"imported": 0, "skipped": 2}

    # 同内容换 id：按 content_hash 去重
    same = copy.deepcopy(a)
    same["id"] = "a-copy"
    res = client.post("/analyze/results/import", json={"items": [same]})
    assert res.json() == {"imported": 0, "skipped": 1}
    assert client.get("/analyze/results").json()["total"] == 2


def test_results_validation(store):
    assert client.post("/analyze/results", json={}).status_code == 400
    assert client.post("/analyze/results/import", json={"items": "x"}).status_code == 400
    assert client.post("/analyze/results/import",
                       json={"items": [{"id": "x"}, "bad"]}).status_code == 400


def test_results_clear(store):
    a = _item("a")
    b = _item("b")
    b["dlResearch"]["result"]["elapsed_sec"] = 99
    client.post("/analyze/results/import", json={"items": [a, b]})
    res = client.delete("/analyze/results")
    assert res.status_code == 200
    assert res.json() == {"deleted": 2}
    assert client.get("/analyze/results").json()["total"] == 0
