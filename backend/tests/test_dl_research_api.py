# backend/tests/test_dl_research_api.py
"""/analyze/dl-research/*：参数校验、作业启动/查询、基线端点。引擎被 stub 掉（不依赖 Go）。"""
import json
import time

import pytest
from fastapi.testclient import TestClient

from cipher_dag.main import app
from cipher_dag.services import job_registry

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


def test_three_cut_rejects_combo_over_5000(monkeypatch):
    # 各列表 ≤5000（不触发明细校验），但组合 100×100=10000 > 5000
    res = client.post("/analyze/dl-research/three-cut", json={
        "inputDiff": {"x": "0211", "y": "0a04"},
        "lam": "60207020", "r1": 3, "rm": 6, "r2": 2,
        "mus": [f"{i:08x}" for i in range(100)],
        "deltas": [f"{i:08x}" for i in range(100)]})
    assert res.status_code == 400
    assert "5000" in res.json()["detail"]


def test_three_cut_accepts_4x1000_items(monkeypatch):
    """4 个 δ × 1000 个 μ = 4000 组合：列表与组合数都在新上限 5000 内。"""
    from cipher_dag.api import dl_research_router as router

    captured = {}

    def fake_run(subcommand, params, on_event=None, timeout_s=None, log_path=None):
        captured.update(params)
        return {"type": "result"}

    monkeypatch.setattr(router, "run_engine", fake_run)
    res = client.post("/analyze/dl-research/three-cut", json={
        "r1": 3, "rm": 2, "r2": 2,
        "deltaItems": [
            {"dx": "2800", "dy": "0010", "delta": "840a8000"},
            {"dx": "2800", "dy": "0010", "delta": "80008001"},
            {"dx": "0211", "dy": "0a04", "delta": "80008000"},
            {"dx": "0a04", "dy": "0211", "delta": "81008102"},
        ],
        "muItems": [
            {"lam": "00040004", "mu": f"{i:08x}"} for i in range(1000)
        ],
    })
    assert res.status_code == 200
    _wait_done(res.json()["job_id"])
    assert len(captured["deltaItems"]) == 4
    assert len(captured["muItems"]) == 1000


def test_correlate_job_roundtrip(monkeypatch):
    from cipher_dag.api import dl_research_router as router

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
    from cipher_dag.api import dl_research_router as router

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
    from cipher_dag.api import dl_research_router as router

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
    from cipher_dag.api import dl_research_router as router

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
    from cipher_dag.api import dl_research_router as router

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
    from cipher_dag.api import dl_research_router as router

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


def test_three_cut_rejects_empty_hex8(monkeypatch):
    """空字符串不是合法 hex（此前会通过 API 校验、到引擎才失败）。"""
    from cipher_dag.api import dl_research_router as router

    def fake_run(subcommand, params, on_event=None, timeout_s=None, log_path=None):
        return {"type": "result"}

    monkeypatch.setattr(router, "run_engine", fake_run)

    res = client.post("/analyze/dl-research/three-cut", json={
        "inputDiff": {"x": "0211", "y": "0a04"},
        "lam": "", "r1": 3, "rm": 6, "r2": 2,
        "mus": ["00020000"]})
    assert res.status_code == 400

    res = client.post("/analyze/dl-research/three-cut", json={
        "r1": 3, "rm": 6, "r2": 2,
        "deltaItems": [{"dx": "0211", "dy": "0a04", "delta": ""}],
        "muItems": [{"lam": "00080008", "mu": "00020000"}]})
    assert res.status_code == 400


def test_three_cut_validates_n_and_topk(monkeypatch):
    """三切的 n/topK 与 correlate 一样在 API 层校验，不把非法值透传给引擎。"""
    from cipher_dag.api import dl_research_router as router

    captured = {}

    def fake_run(subcommand, params, on_event=None, timeout_s=None, log_path=None):
        captured.update(params)
        return {"type": "result"}

    monkeypatch.setattr(router, "run_engine", fake_run)
    base = {
        "inputDiff": {"x": "0211", "y": "0a04"},
        "lam": "60207020", "r1": 3, "rm": 6, "r2": 2,
        "mus": ["00020000"], "deltas": ["80008000"]}

    for bad in ({"n": 0}, {"n": 1001}, {"topK": 0}, {"topK": -1}, {"topK": 5001}):
        res = client.post("/analyze/dl-research/three-cut", json={**base, **bad})
        assert res.status_code == 400, bad

    res = client.post("/analyze/dl-research/three-cut", json={
        **base, "n": 100, "topK": 10})
    assert res.status_code == 200
    _wait_done(res.json()["job_id"])
    assert captured["n"] == 100 and captured["topK"] == 10


def test_result_summary_items_three_cut():
    """items 三切没有 c_total_keyless：摘要应给出来源对数/行数/最优 |C|/截断标记。"""
    from cipher_dag.api.dl_research_router import _result_summary

    summary = _result_summary({
        "params": {"items": True, "pairs_truncated": True},
        "totals": [
            {"dx": "2800", "dy": "0010", "lam": "00040004", "c": -4.6453e-5, "power2": "2^-14.4200"},
            {"dx": "0211", "dy": "0a04", "lam": "00040004", "c": 1.5713e-5, "power2": "2^-15.8900"},
        ],
        "rows": [{}, {}, {}],
        "elapsed_sec": 12.3,
    })
    assert "pairs=2" in summary
    assert "rows=3" in summary
    assert "2^-14.4200" in summary   # 按 |C| 取最大（忽略符号）
    assert "截断" in summary


def test_job_logs_meaningful_context_without_job_id(monkeypatch):
    """日志要说清「哪个阶段、哪对 Δ_in/λ_out、进度」，且不刷 job id。"""
    from loguru import logger as loguru_logger
    from cipher_dag.api import dl_research_router as router

    lines: list[str] = []
    # 只看路由自己的日志（httpx 的 INFO 会带 job id，但它不是我们的日志）
    sink_id = loguru_logger.add(
        lambda m: lines.append(m), level="INFO", format="{message}",
        filter=lambda r: r["name"].startswith("cipher_dag.api.dl_research_router"))
    try:
        def fake_run(subcommand, params, on_event=None, timeout_s=None, log_path=None):
            for evt in [
                {"type": "stage", "name": "p"},
                {"type": "group", "stage": "p", "index": 1, "total": 2,
                 "label": "Δ_in 2800/0010", "detail": "4 个 δ（840a8000 81088102 …）"},
                {"type": "progress", "done": 8, "total": 16},
                {"type": "stage", "name": "q"},
                {"type": "group", "stage": "q", "index": 1, "total": 1,
                 "label": "λ_out 0004/0004", "detail": "2 个 μ（00020000 …）"},
                {"type": "progress", "done": 8, "total": 16},
                {"type": "stage", "name": "c_total"},
                {"type": "group", "stage": "c_total", "index": 1, "total": 1,
                 "label": "Δ_in 2800/0010 → λ_out 0004/0004", "detail": "整段 7 轮"},
            ]:
                if on_event:
                    on_event(evt)
            return {"type": "result", "totals": [], "rows": [], "params": {}}

        monkeypatch.setattr(router, "run_engine", fake_run)
        res = client.post("/analyze/dl-research/three-cut", json={
            "r1": 3, "rm": 2, "r2": 2,
            "deltaItems": [{"dx": "2800", "dy": "0010", "delta": "840a8000"}],
            "muItems": [{"lam": "00040004", "mu": "00020000"}]})
        assert res.status_code == 200
        job_id = res.json()["job_id"]
        _wait_done(job_id)
    finally:
        loguru_logger.remove(sink_id)

    text = "\n".join(lines)
    assert "阶段 → 差分层计数" in text
    assert "Δ_in 2800/0010（1/2）" in text
    assert "4 个 δ（840a8000 81088102 …）" in text
    assert "阶段 → 线性层相关" in text
    assert "λ_out 0004/0004（1/1）" in text
    assert "阶段 → 整段真值" in text
    assert "Δ_in 2800/0010 → λ_out 0004/0004（1/1）" in text
    # 每个阶段都要有进度（此前 last_milestone 不重置，第二个阶段起不再打印）
    assert text.count("进度 8/16（50%）") == 2
    # 不要 job id
    assert job_id not in text


def test_polling_requests_are_not_info_logged():
    """前端每 2 秒轮询作业状态：不应刷 INFO 访问日志。"""
    from loguru import logger as loguru_logger

    lines: list[str] = []
    sink_id = loguru_logger.add(lambda m: lines.append(m), level="INFO", format="{message}")
    try:
        res = client.get("/analyze/dl-research/jobs/nope")
        assert res.status_code == 404
    finally:
        loguru_logger.remove(sink_id)
    assert not any("GET /analyze/dl-research/jobs/" in ln for ln in lines)


def test_three_cut_max_total_pairs_passthrough_and_validation(monkeypatch):
    """真值 C 对数：缺省 0（全部来源对）；显式正整数透传；负数/布尔/浮点/字符串拒绝。"""
    from cipher_dag.api import dl_research_router as router

    captured = {}

    def fake_run(subcommand, params, on_event=None, timeout_s=None, log_path=None):
        captured.update(params)
        return {"type": "result"}

    monkeypatch.setattr(router, "run_engine", fake_run)
    base = {
        "r1": 3, "rm": 2, "r2": 2,
        "deltaItems": [{"dx": "2800", "dy": "0010", "delta": "840a8000"}],
        "muItems": [{"lam": "00040004", "mu": "00020000"}],
    }

    res = client.post("/analyze/dl-research/three-cut", json=base)
    assert res.status_code == 200
    _wait_done(res.json()["job_id"])
    assert captured["maxTotalPairs"] == 0

    res = client.post("/analyze/dl-research/three-cut", json={**base, "maxTotalPairs": 12})
    assert res.status_code == 200
    _wait_done(res.json()["job_id"])
    assert captured["maxTotalPairs"] == 12

    for bad in (-1, True, 1.5, "3"):
        res = client.post("/analyze/dl-research/three-cut",
                          json={**base, "maxTotalPairs": bad})
        assert res.status_code == 400, bad


def test_three_cut_passes_layer_values_with_sources(monkeypatch):
    """三切 items 可携带 p/q（STP 权重或①②精确值），后端归一化并透传。"""
    from cipher_dag.api import dl_research_router as router

    captured = {}

    def fake_run(subcommand, params, on_event=None, timeout_s=None, log_path=None):
        captured.update(params)
        return {"type": "result"}

    monkeypatch.setattr(router, "run_engine", fake_run)
    res = client.post("/analyze/dl-research/three-cut", json={
        "r1": 3, "rm": 2, "r2": 2,
        "deltaItems": [
            {"dx": "2800", "dy": "0010", "delta": "840a8000",
             "p": 0.03125, "pSource": "stp"},
        ],
        "muItems": [
            {"lam": "00040004", "mu": "00020000",
             "q": -0.125, "qSource": "exact"},
        ]})
    assert res.status_code == 200
    _wait_done(res.json()["job_id"])
    assert captured["deltaItems"] == [
        {"dx": "2800", "dy": "0010", "delta": "840a8000", "p": 0.03125, "pSource": "stp"}]
    assert captured["muItems"] == [
        {"lam": "00040004", "mu": "00020000", "q": -0.125, "qSource": "exact"}]

    # 非法 p/q 与来源
    for bad_delta in (
        {"p": 1.5, "pSource": "stp"},
        {"p": -0.1, "pSource": "stp"},
        {"p": 0.5, "pSource": "cache"},
    ):
        res = client.post("/analyze/dl-research/three-cut", json={
            "r1": 3, "rm": 2, "r2": 2,
            "deltaItems": [{"dx": "2800", "dy": "0010", "delta": "840a8000", **bad_delta}],
            "muItems": [{"lam": "00040004", "mu": "00020000"}]})
        assert res.status_code == 400, bad_delta

    for bad_mu in (
        {"q": 2.0, "qSource": "exact"},
        {"q": -1.1, "qSource": "exact"},
        {"q": 0.5, "qSource": "cache"},
    ):
        res = client.post("/analyze/dl-research/three-cut", json={
            "r1": 3, "rm": 2, "r2": 2,
            "deltaItems": [{"dx": "2800", "dy": "0010", "delta": "840a8000"}],
            "muItems": [{"lam": "00040004", "mu": "00020000", **bad_mu}]})
        assert res.status_code == 400, bad_mu


def test_runtime_endpoint_shape():
    res = client.get("/analyze/dl-research/runtime")
    assert res.status_code == 200
    body = res.json()
    assert body["cpu_count"] >= 1
    assert body["max_jobs"] == body["cpu_count"]
    assert body["default_jobs"] == min(body["cpu_count"], 12)


def test_jobs_param_default_passthrough_and_validation(monkeypatch):
    """jobs 缺省为 min(CPU,12)，显式值随作业透传；非法值 400。"""
    from cipher_dag.api import dl_research_router as router

    captured = {}

    def fake_run(subcommand, params, on_event=None, timeout_s=None, log_path=None):
        captured.clear()
        captured.update(params)
        return {"type": "result"}

    monkeypatch.setattr(router, "run_engine", fake_run)
    runtime = client.get("/analyze/dl-research/runtime").json()
    cpu = runtime["cpu_count"]
    default = runtime["default_jobs"]

    base = {
        "inputDiff": {"x": "0211", "y": "0a04"},
        "mask": {"x": "0008", "y": "0008"}, "rounds": 4}
    res = client.post("/analyze/dl-research/correlate", json=base)
    assert res.status_code == 200
    _wait_done(res.json()["job_id"])
    assert captured["jobs"] == default

    res = client.post("/analyze/dl-research/correlate", json={**base, "jobs": 1})
    assert res.status_code == 200
    _wait_done(res.json()["job_id"])
    assert captured["jobs"] == 1

    for bad in (0, cpu + 1, "4", True, -1):
        res = client.post("/analyze/dl-research/correlate", json={**base, "jobs": bad})
        assert res.status_code == 400, bad

    # 三切 items 同样透传
    res = client.post("/analyze/dl-research/three-cut", json={
        "r1": 3, "rm": 2, "r2": 2, "jobs": 2,
        "deltaItems": [{"dx": "2800", "dy": "0010", "delta": "840a8000"}],
        "muItems": [{"lam": "00040004", "mu": "00020000"}]})
    assert res.status_code == 200
    _wait_done(res.json()["job_id"])
    assert captured["jobs"] == 2


def _seed_interrupted(tmp_path, job_id="job-int", subcommand="correlate", reset=True, **overrides):
    """在临时状态目录写一份 running 元数据，并 load 成 interrupted。"""
    if reset:
        job_registry.reset()
        job_registry.configure(tmp_path)
    ck = tmp_path / f"{job_id}.ckpt.json"
    ck.write_text(json.dumps({"version": 1, "subcommand": subcommand,
                              "params_hash": "hash-test", "units": {}}), encoding="utf-8")
    params = {
        "subcommand": subcommand,
        "log_file": str(tmp_path / f"{job_id}.ndjson"),
        "checkpoint_file": str(ck),
        "params_hash": "hash-test",
        "jobs": 4,
        "dx": "0211", "dy": "0a04", "mx": "0008", "my": "0008",
        "rounds": 4, "mode": "keyless", "n": 100, "include_theory": False,
    }
    params.update(overrides)
    data = {
        "id": job_id, "status": "running", "progress": 0.25, "stage": "scan",
        "note": None, "error": None, "params": params,
        "created_at": "2026-01-01T00:00:00+00:00",
        "updated_at": "2026-01-01T00:00:00+00:00",
    }
    (tmp_path / f"{job_id}.job.json").write_text(json.dumps(data), encoding="utf-8")
    job_registry.load()
    return params


def test_start_passes_checkpoint_path_and_params_hash(monkeypatch):
    from cipher_dag.api import dl_research_router as router

    captured = {}

    def fake_run(subcommand, params, on_event=None, timeout_s=None, log_path=None):
        captured.update(params)
        return {"type": "result", "corr": 0.5}

    monkeypatch.setattr(router, "run_engine", fake_run)
    res = client.post("/analyze/dl-research/correlate", json={
        "inputDiff": {"x": "0211", "y": "0a04"},
        "mask": {"x": "0008", "y": "0008"}, "rounds": 4})
    assert res.status_code == 200
    _wait_done(res.json()["job_id"])
    assert captured["checkpoint_file"].endswith(".ckpt.json")
    assert len(captured["params_hash"]) == 64
    assert captured["log_file"].endswith(".ndjson")
    assert captured["include_theory"] is False


def test_interrupted_list_and_resume(monkeypatch, tmp_path):
    from cipher_dag.api import dl_research_router as router

    params = _seed_interrupted(tmp_path)
    res = client.get("/analyze/dl-research/jobs", params={"status": "interrupted"})
    assert res.status_code == 200
    jobs = res.json()["jobs"]
    assert len(jobs) == 1
    assert jobs[0]["job_id"] == "job-int"
    assert jobs[0]["subcommand"] == "correlate"
    assert "keyless" in jobs[0]["params_summary"]
    assert jobs[0]["checkpoint_exists"] is True

    captured = {}

    def fake_run(subcommand, p, on_event=None, timeout_s=None, log_path=None):
        captured.update(p)
        return {"type": "result", "corr": 0.25}

    monkeypatch.setattr(router, "run_engine", fake_run)
    res = client.post("/analyze/dl-research/jobs/job-int/resume", json={"jobs": 2})
    assert res.status_code == 200
    assert res.json()["job_id"] == "job-int"
    st = _wait_done("job-int")
    assert st["status"] == "done"
    assert captured["jobs"] == 2
    assert captured["checkpoint_file"] == params["checkpoint_file"]
    assert captured["params_hash"] == "hash-test"
    # 完成后不再是 interrupted
    res = client.get("/analyze/dl-research/jobs", params={"status": "interrupted"})
    assert res.json()["jobs"] == []


def test_resume_rejects_non_interrupted(tmp_path, monkeypatch):
    from cipher_dag.api import dl_research_router as router

    monkeypatch.setattr(router, "run_engine",
                        lambda *a, **k: {"type": "result", "corr": 0.1})
    jid = client.post("/analyze/dl-research/correlate", json={
        "inputDiff": {"x": "0211", "y": "0a04"},
        "mask": {"x": "0008", "y": "0008"}, "rounds": 4}).json()["job_id"]
    _wait_done(jid)
    res = client.post(f"/analyze/dl-research/jobs/{jid}/resume", json={})
    assert res.status_code == 409


def test_interrupted_list_includes_all_subcommands(tmp_path, monkeypatch):
    from cipher_dag.api import dl_research_router as router

    _seed_interrupted(
        tmp_path, job_id="job-tc", subcommand="three-cut",
        r1=1, rm=1, r2=1, mode="keyless", rounds=None,
        deltaItems=[{"dx": "0211", "dy": "0a04", "delta": "80008000"}],
        muItems=[{"lam": "00040004", "mu": "00020000"}],
    )
    _seed_interrupted(tmp_path, job_id="job-dd", subcommand="delta-dist", reset=False)
    res = client.get("/analyze/dl-research/jobs", params={"status": "interrupted"})
    listed = {j["job_id"]: j for j in res.json()["jobs"]}
    assert set(listed) >= {"job-tc", "job-dd"}
    assert listed["job-tc"]["rounds"] == 3  # 三切按 r1+rm+r2 推导

    captured = {}

    def fake_run(subcommand, p, on_event=None, timeout_s=None, log_path=None):
        captured.update(p)
        return {"type": "result", "rows": [], "totals": []}

    monkeypatch.setattr(router, "run_engine", fake_run)
    res = client.post("/analyze/dl-research/jobs/job-tc/resume", json={"jobs": 2})
    assert res.status_code == 200
    st = _wait_done("job-tc")
    assert st["status"] == "done"
    assert captured["r1"] == 1 and captured["jobs"] == 2


def test_delete_interrupted_job_removes_checkpoint(tmp_path):
    params = _seed_interrupted(tmp_path, job_id="job-del")
    ck = params["checkpoint_file"]
    res = client.delete("/analyze/dl-research/jobs/job-del")
    assert res.status_code == 200
    assert not (tmp_path / "job-del.job.json").exists()
    import os
    assert not os.path.exists(ck)


def test_resume_rejects_checkpoint_hash_mismatch(tmp_path):
    params = _seed_interrupted(tmp_path, job_id="job-bad")
    with open(params["checkpoint_file"], "w", encoding="utf-8") as f:
        json.dump({"version": 1, "subcommand": "correlate",
                   "params_hash": "other", "units": {}}, f)
    res = client.post("/analyze/dl-research/jobs/job-bad/resume", json={})
    assert res.status_code == 409
    assert "参数" in res.json()["detail"]


def test_resume_rejects_locked_checkpoint(tmp_path):
    import fcntl
    params = _seed_interrupted(tmp_path, job_id="job-lock")
    with open(params["checkpoint_file"], "w", encoding="utf-8") as f:
        json.dump({"version": 1, "subcommand": "correlate",
                   "params_hash": "hash-test", "units": {}}, f)
    with open(params["checkpoint_file"] + ".lock", "a+") as lf:
        fcntl.flock(lf.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            res = client.post("/analyze/dl-research/jobs/job-lock/resume", json={})
            assert res.status_code == 409
            assert "被占用" in res.json()["detail"]
        finally:
            fcntl.flock(lf.fileno(), fcntl.LOCK_UN)


def test_delete_rejects_locked_checkpoint(tmp_path):
    import fcntl
    params = _seed_interrupted(tmp_path, job_id="job-lock-del")
    with open(params["checkpoint_file"] + ".lock", "a+") as lf:
        fcntl.flock(lf.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            res = client.delete("/analyze/dl-research/jobs/job-lock-del")
            assert res.status_code == 409
        finally:
            fcntl.flock(lf.fileno(), fcntl.LOCK_UN)


def test_delta_dist_validates_threshold_and_topk(monkeypatch):
    """非法 threshold（负数/超 20/bool/超大整数）与 topk（<=0/超限/bool）直接 400；显式 items 模式忽略未使用 threshold。"""
    from cipher_dag.api import dl_research_router as router

    monkeypatch.setattr(router, "run_engine", lambda *a, **kw: {"type": "result", "rows": []})
    base = {"inputDiff": {"x": "0211", "y": "0a04"}, "rounds": 4}

    for bad_th in (-1, -0.1, 20.1, 64, 10**400, True, "10"):
        res = client.post("/analyze/dl-research/delta-dist", json={**base, "threshold": bad_th})
        assert res.status_code == 400, f"threshold={bad_th!r} should be 400"

    for bad_k in (0, -5, router.MAX_ITEMS + 1, True, 1.5, "10"):
        res = client.post("/analyze/dl-research/delta-dist", json={**base, "topk": bad_k})
        assert res.status_code == 400, f"topk={bad_k!r} should be 400"

    # 边界合法值（threshold=0 与 20）应通过
    for ok_th in (0, 20):
        res = client.post("/analyze/dl-research/delta-dist", json={**base, "threshold": ok_th, "topk": 10})
        assert res.status_code == 200
        _wait_done(res.json()["job_id"])

    # 显式 items 模式下携带历史导入的大 threshold（如 25）不应拒绝
    res = client.post(
        "/analyze/dl-research/delta-dist",
        json={"rounds": 4, "threshold": 25, "items": [{"dx": "0211", "dy": "0a04", "delta": "80008000"}]},
    )
    assert res.status_code == 200
    _wait_done(res.json()["job_id"])
