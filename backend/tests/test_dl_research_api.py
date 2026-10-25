# backend/tests/test_dl_research_api.py
"""/analyze/dl-research/*：参数校验、作业启动/查询、基线端点。引擎被 stub 掉（不依赖 Go）。"""
import json
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import job_registry

client = TestClient(app)


@pytest.fixture(autouse=True)
def _clean_jobs():
    job_registry.reset()
    yield
    job_registry.reset()


def _wait_done(job_id, timeout=10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        st = client.get(f"/analyze/dl-research/jobs/{job_id}").json()
        if st["status"] in ("done", "error"):
            return st
        time.sleep(0.05)
    raise AssertionError("作业超时未完成")


def test_baselines_endpoint_shape():
    res = client.get("/analyze/dl-research/baselines")
    assert res.status_code == 200
    body = res.json()
    assert body["cipher"] == "Speck-32"
    kinds = {e["kind"] for e in body["entries"]}
    assert {"literature", "ours", "calibration"} <= kinds
    for e in body["entries"]:
        assert set(e) >= {"rounds", "kind", "source", "value_power2"}
        assert e["rounds"] in (8, 9, 10, 11)


def test_correlate_rejects_bad_hex():
    res = client.post("/analyze/dl-research/correlate", json={
        "inputDiff": {"x": "zz", "y": "0a04"},
        "mask": {"x": "0008", "y": "0008"}, "rounds": 8})
    assert res.status_code == 400


def test_correlate_rejects_bad_rounds():
    res = client.post("/analyze/dl-research/correlate", json={
        "inputDiff": {"x": "0211", "y": "0a04"},
        "mask": {"x": "0008", "y": "0008"}, "rounds": 13})
    assert res.status_code == 400


def test_correlate_rejects_bad_mode():
    res = client.post("/analyze/dl-research/correlate", json={
        "inputDiff": {"x": "0211", "y": "0a04"},
        "mask": {"x": "0008", "y": "0008"}, "rounds": 8, "mode": "fast"})
    assert res.status_code == 400


def test_three_cut_rejects_combo_over_500(monkeypatch):
    # 各列表 ≤256（不触发明细校验），但组合 100×100=10000 > 500
    res = client.post("/analyze/dl-research/three-cut", json={
        "inputDiff": {"x": "0211", "y": "0a04"},
        "lam": "60207020", "r1": 3, "rm": 6, "r2": 2,
        "mus": [f"{i:08x}" for i in range(100)],
        "deltas": [f"{i:08x}" for i in range(100)]})
    assert res.status_code == 400
    assert "500" in res.json()["detail"]


def test_correlate_job_roundtrip(monkeypatch):
    from app.api import dl_research_router as router

    def fake_run(subcommand, params, on_event=None, timeout_s=None, log_path=None):
        if on_event:
            on_event({"type": "progress", "done": 1, "total": 2})
        return {"type": "result", "corr": 0.25, "power2": "2^-2.0"}

    monkeypatch.setattr(router, "run_engine", fake_run)
    res = client.post("/analyze/dl-research/correlate", json={
        "inputDiff": {"x": "2800", "y": "0010"},
        "mask": {"x": "5820", "y": "4020"},
        "rounds": 8, "mode": "keyed", "n": 100})
    assert res.status_code == 200
    st = _wait_done(res.json()["job_id"])
    assert st["status"] == "done"
    assert st["result"]["corr"] == 0.25


def test_job_not_found():
    assert client.get("/analyze/dl-research/jobs/nope").status_code == 404


def test_delta_dist_passes_explicit_deltas(monkeypatch):
    """显式候选（导入/勾选的 δ）透传引擎：跳过抽样直接精确计数这些 δ。"""
    from app.api import dl_research_router as router

    captured = {}

    def fake_run(subcommand, params, on_event=None, timeout_s=None, log_path=None):
        captured.update(params)
        return {"type": "result", "rows": []}

    monkeypatch.setattr(router, "run_engine", fake_run)
    res = client.post("/analyze/dl-research/delta-dist", json={
        "inputDiff": {"x": "0211", "y": "0a04"}, "rounds": 4,
        "deltas": ["81028100", "80008000"]})
    assert res.status_code == 200
    _wait_done(res.json()["job_id"])
    assert captured["deltas"] == ["81028100", "80008000"]
    assert captured["dx"] == "0211"

    # 非法 hex8 拒绝
    res = client.post("/analyze/dl-research/delta-dist", json={
        "inputDiff": {"x": "0211", "y": "0a04"}, "rounds": 4,
        "deltas": ["xyz"]})
    assert res.status_code == 400

    # 不传 deltas → 抽样枚举模式（params 不含该键）
    captured.clear()
    res = client.post("/analyze/dl-research/delta-dist", json={
        "inputDiff": {"x": "0211", "y": "0a04"}, "rounds": 4})
    assert res.status_code == 200
    _wait_done(res.json()["job_id"])
    assert "deltas" not in captured


def test_delta_dist_passes_items_with_own_sources(monkeypatch):
    """items 模式：逐候选携带来源 Δ_in（导入候选各按其 trail 的 Δ_in 计数），
    不要求顶层 inputDiff；非法项 400。"""
    from app.api import dl_research_router as router

    captured = {}

    def fake_run(subcommand, params, on_event=None, timeout_s=None, log_path=None):
        captured.update(params)
        return {"type": "result", "rows": []}

    monkeypatch.setattr(router, "run_engine", fake_run)
    res = client.post("/analyze/dl-research/delta-dist", json={
        "rounds": 1,
        "items": [
            {"dx": "2800", "dy": "0010", "delta": "00000040"},
            {"dx": "0A04", "dy": "0804", "delta": "20000010"},
        ]})
    assert res.status_code == 200
    _wait_done(res.json()["job_id"])
    # hex4 归一化为 4 位小写
    assert captured["items"] == [
        {"dx": "2800", "dy": "0010", "delta": "00000040"},
        {"dx": "0a04", "dy": "0804", "delta": "20000010"},
    ]
    assert "dx" not in captured and "dy" not in captured

    res = client.post("/analyze/dl-research/delta-dist", json={
        "rounds": 1, "items": [{"dx": "zz", "dy": "0010", "delta": "00000040"}]})
    assert res.status_code == 400


def test_lin_corr_passes_items_with_own_lams(monkeypatch):
    """items 模式：逐候选携带来源 λ_out（导入 μ 各按其 trail 的 λ_out 计算）。"""
    from app.api import dl_research_router as router

    captured = {}

    def fake_run(subcommand, params, on_event=None, timeout_s=None, log_path=None):
        captured.update(params)
        return {"type": "result", "rows": []}

    monkeypatch.setattr(router, "run_engine", fake_run)
    res = client.post("/analyze/dl-research/lin-corr", json={
        "rounds": 2,
        "items": [
            {"lam": "00080008", "mu": "00020000"},
            {"lam": "60207020", "mu": "00020000"},
        ]})
    assert res.status_code == 200
    _wait_done(res.json()["job_id"])
    assert captured["items"] == [
        {"lam": "00080008", "mu": "00020000"},
        {"lam": "60207020", "mu": "00020000"},
    ]
    assert "mus" not in captured

    # 非法 lam 拒绝
    res = client.post("/analyze/dl-research/lin-corr", json={
        "rounds": 2, "items": [{"lam": "zz", "mu": "00020000"}]})
    assert res.status_code == 400


def test_correlate_theory_attached(monkeypatch):
    from app.api import dl_research_router as router

    captured = {}

    def fake_run(subcommand, params, on_event=None, timeout_s=None, log_path=None):
        captured.update(params)
        return {"type": "result", "corr": 0.25}

    monkeypatch.setattr(router, "run_engine", fake_run)
    res = client.post("/analyze/dl-research/correlate", json={
        "inputDiff": {"x": "8100", "y": "8102"},
        "mask": {"x": "0008", "y": "0008"}, "rounds": 4,
        "includeTheory": True})
    assert res.status_code == 200
    st = _wait_done(res.json()["job_id"])
    assert st["status"] == "done"
    # 理论值来自 dl_decomposition.theory.dl_correlation（论文矩阵法，毫秒级）
    assert "theory" in st["result"]
    assert st["result"]["theory"]["correlation"] == pytest.approx(
        0.4250835451, abs=1e-6)  # Niu 4 轮 DL 中间层复现基准（Δ=8100/8102, λ=0008/0008）
    assert captured["dx"] == "8100"


def test_job_exposes_stage_note_and_log_file(monkeypatch, tmp_path):
    from app.api import dl_research_router as router

    monkeypatch.setattr(router, "_JOBS_LOG_DIR", tmp_path)
    events = [
        {"type": "stage", "name": "b"},
        {"type": "progress", "done": 3, "total": 24},
        {"type": "key_done", "i": 11, "corr": 0.1},
        {"type": "result", "corr": 0.5},
    ]

    def fake_run(subcommand, params, on_event=None, timeout_s=None, log_path=None):
        # 日志文件必须被创建并逐事件落盘（router 负责传 log_path）
        assert log_path is not None and str(log_path).startswith(str(tmp_path))
        with open(log_path, "w", encoding="utf-8") as f:
            for e in events:
                f.write(json.dumps(e) + "\n")
                if on_event:
                    on_event(e)
        return events[-1]

    monkeypatch.setattr(router, "run_engine", fake_run)
    res = client.post("/analyze/dl-research/correlate", json={
        "inputDiff": {"x": "0211", "y": "0a04"},
        "mask": {"x": "0008", "y": "0008"}, "rounds": 4})
    assert res.status_code == 200
    st = _wait_done(res.json()["job_id"])
    assert st["status"] == "done"
    assert st["stage"] == "b"           # stage 事件透传到作业记录
    assert st["note"] == "密钥 12"       # key_done → note
    assert st["log_file"] and st["log_file"].endswith(".ndjson")
