# backend/app/api/dl_research_router.py
"""DL 区分器研究：引擎作业（correlate/mask-scan/three-cut/delta-dist/lin-corr）+ 文献基线。"""
from __future__ import annotations

import json
import os
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, Body, HTTPException
from loguru import logger

from services import job_registry as jobs
from services.dl_decomposition.theory import dl_correlation
from services.dl_engine.runner import run_engine
from .dl_decomp_router import _parse_hex4

# 与 dl_decomp_router 同款的双模块名别名：pytest 的 pythonpath（=app/）让应用侧走
# 顶层 `api.dl_research_router`、测试侧按 `app.api.dl_research_router` 导入，两者是
# 不同的模块对象——不别名的话测试 monkeypatch run_engine 会打到另一个实例上
# （表现为补丁不生效、真实引擎被拉起）。
_this = sys.modules[__name__]
sys.modules.setdefault("api.dl_research_router", _this)
try:
    import app.api as _app_api
except ImportError:      # 只以 app/ 为根运行时（无仓库根包路径）忽略别名
    pass
else:
    if os.path.dirname(os.path.abspath(__file__)) in list(getattr(_app_api, "__path__", [])):
        _app_api.dl_research_router = _this
        sys.modules.setdefault("app.api.dl_research_router", _this)

router = APIRouter(tags=["dl-research"])

_BASELINES_PATH = Path(__file__).resolve().parent / "dl_baselines.json"
# 每个作业一份 NDJSON 事件日志（进度/阶段/逐 key/结果），出问题可整段回放。
_JOBS_LOG_DIR = Path(__file__).resolve().parents[2] / "logs" / "jobs"
MAX_COMBOS = 500
MAX_N_KEYS = 1000
_HEX8_LEN = 8
_HEX_CHARS = set("0123456789abcdefABCDEF")


def _parse_hex8_list(values: Any, field: str, required: bool) -> list:
    if values is None:
        if required:
            raise HTTPException(status_code=400, detail=f"{field} 必填")
        return []
    if not isinstance(values, list) or not values:
        raise HTTPException(status_code=400, detail=f"{field} 必须是非空列表")
    if len(values) > 256:
        raise HTTPException(status_code=400, detail=f"{field} 最多 256 个")
    out = []
    for v in values:
        if not isinstance(v, str) or len(v) > _HEX8_LEN or not all(c in _HEX_CHARS for c in v):
            raise HTTPException(status_code=400, detail=f"{field} 含非法 hex8：{v!r}")
        out.append(v)
    return out


def _parse_hex8(value: Any, field: str) -> str:
    if not isinstance(value, str) or len(value) > _HEX8_LEN or not all(c in _HEX_CHARS for c in value):
        raise HTTPException(status_code=400, detail=f"{field} 必须是 1-8 位十六进制字符串")
    return value


def _parse_rounds(value: Any, lo: int = 1, hi: int = 12) -> int:
    if not isinstance(value, int) or not (lo <= value <= hi):
        raise HTTPException(status_code=400, detail=f"rounds 必须是 {lo}..{hi} 的整数")
    return value


def _result_summary(result: Dict[str, Any]) -> str:
    """done 时的结果摘要（一行能看懂的）。"""
    if not isinstance(result, dict):
        return str(result)[:120]
    if "corr" in result or "mean" in result:
        corr = result.get("mean", result.get("corr"))
        parts = [f"C={corr:+.6g}", f"|C|={result.get('power2') or '-'}"]
        if "theory" in result:
            parts.append(f"理论={result['theory'].get('correlation', '-'):+.6g}")
        if "std" in result:
            parts.append(f"σ={result['std']:.4g} n={result.get('n')}")
        return " ".join(parts)
    if "c_total_keyless" in result:
        parts = [f"C_keyless={result['c_total_keyless']:+.6g}",
                 f"rows={len(result.get('rows') or [])}"]
        if isinstance(result.get("keyed"), dict):
            parts.append(f"C_keyed均值={result['keyed'].get('c_total_mean', '-'):+.6g}")
        return " ".join(parts)
    if "pairs" in result:
        best = (result.get("pairs") or [{}])[0]
        return f"最优掩码={best.get('mask')} |C|={best.get('power2')}"
    if "rows" in result:
        return f"rows={len(result['rows'])}"
    return str(result)[:120]


def _start_job(subcommand: str, params: Dict[str, Any],
               post_process=None) -> Dict[str, str]:
    run_id = str(uuid.uuid4())
    log_path = _JOBS_LOG_DIR / f"{run_id}.ndjson"
    state = {"last_milestone": -1}  # 每 10% 打一条里程碑，避免逐块刷屏

    def runner_cb(progress_cb):
        job_id = progress_cb.job_id

        def on_event(evt: Dict[str, Any]) -> None:
            etype = evt.get("type")
            if etype == "progress":
                done, total = evt.get("done", 0), evt.get("total", 1)
                progress_cb(done, total)
                if total:
                    milestone = int(done * 10 // total)
                    if milestone > state["last_milestone"]:
                        state["last_milestone"] = milestone
                        logger.info(f"[{job_id[:8]}] 进度 {done}/{total}（{done * 100 // total}%）")
            elif etype == "stage":
                progress_cb.stage(str(evt.get("name", "")))
                logger.info(f"[{job_id[:8]}] 阶段 → {evt.get('name')}")
            elif etype == "key_done":
                progress_cb.note(f"密钥 {int(evt.get('i', 0)) + 1}")

        t0 = time.time()
        result = run_engine(subcommand, params, on_event=on_event, log_path=log_path)
        if post_process is not None:
            result = post_process(result)
        logger.info(f"[{job_id[:8]}] 完成，耗时 {time.time() - t0:.1f}s：{_result_summary(result)}")
        return result

    try:
        job_id = jobs.start(runner_cb, {"subcommand": subcommand,
                                        "log_file": str(log_path), **params})
    except jobs.BusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    logger.info(f"DL 研究作业已启动: {job_id} {subcommand} {params} log={log_path}")
    return {"job_id": job_id}


@router.get("/dl-research/baselines")
async def get_baselines():
    with open(_BASELINES_PATH, encoding="utf-8") as f:
        return json.load(f)


@router.get("/dl-research/jobs/{job_id}")
async def get_job(job_id: str):
    st = jobs.get(job_id)
    if st is None:
        raise HTTPException(status_code=404, detail="作业不存在或已随进程重启丢失")
    return {"status": st["status"], "progress": st["progress"],
            "stage": st.get("stage"), "note": st.get("note"),
            "log_file": (st.get("params") or {}).get("log_file"),
            "result": st["result"], "error": st["error"]}


@router.post("/dl-research/correlate")
async def start_correlate(payload: dict = Body(...)):
    diff = payload.get("inputDiff") or {}
    mask = payload.get("mask") or {}
    dx = _parse_hex4(diff.get("x"), "inputDiff.x")
    dy = _parse_hex4(diff.get("y"), "inputDiff.y")
    mx = _parse_hex4(mask.get("x"), "mask.x")
    my = _parse_hex4(mask.get("y"), "mask.y")
    rounds = _parse_rounds(payload.get("rounds"))
    mode = payload.get("mode", "keyless")
    if mode not in ("keyless", "keyed"):
        raise HTTPException(status_code=400, detail="mode 必须是 keyless 或 keyed")
    n = payload.get("n", 100)
    if not isinstance(n, int) or not (1 <= n <= MAX_N_KEYS):
        raise HTTPException(status_code=400, detail=f"n 必须是 1..{MAX_N_KEYS} 的整数")
    params = {"dx": f"{dx:04x}", "dy": f"{dy:04x}", "mx": f"{mx:04x}", "my": f"{my:04x}",
              "rounds": rounds, "mode": mode, "n": n}
    if payload.get("seed"):
        params["seed"] = payload["seed"]

    # 理论侧（论文矩阵法）毫秒级：includeTheory 时随结果附带，便于直算模式并排对比
    include_theory = bool(payload.get("includeTheory"))

    def add_theory(result: Dict[str, Any]) -> Dict[str, Any]:
        if include_theory:
            result["theory"] = {"correlation": dl_correlation(dx, dy, mx, my, rounds)}
        return result

    return _start_job("correlate", params, post_process=add_theory)


@router.post("/dl-research/delta-dist")
async def start_delta_dist(payload: dict = Body(...)):
    rounds = _parse_rounds(payload.get("rounds"))
    params: Dict[str, Any] = {"rounds": rounds}
    if payload.get("topk"):
        params["topk"] = payload["topk"]
    if payload.get("threshold"):
        params["threshold"] = payload["threshold"]
    # 显式候选两种形态：
    # - deltas: 统一在 inputDiff 下计数
    # - items:  逐候选携带来源 Δ_in（导入候选各按其 trail 的 Δ_in 计数）
    if payload.get("deltas"):
        params["deltas"] = _parse_hex8_list(payload["deltas"], "deltas", required=False)
    if payload.get("items"):
        items = payload["items"]
        if not isinstance(items, list) or len(items) > 256:
            raise HTTPException(status_code=400, detail="items 必须是 ≤256 的列表")
        norm = []
        for it in items:
            if not isinstance(it, dict):
                raise HTTPException(status_code=400, detail="items 元素必须是 {dx,dy,delta}")
            norm.append({
                "dx": f"{_parse_hex4(it.get('dx'), 'items.dx'):04x}",
                "dy": f"{_parse_hex4(it.get('dy'), 'items.dy'):04x}",
                "delta": _parse_hex8(it.get("delta"), "items.delta"),
            })
        params["items"] = norm
    if not params.get("items"):
        # 仅 items 模式（逐候选自带来源）不需要顶层 inputDiff；deltas/抽样都要
        diff = payload.get("inputDiff") or {}
        params["dx"] = f"{_parse_hex4(diff.get('x'), 'inputDiff.x'):04x}"
        params["dy"] = f"{_parse_hex4(diff.get('y'), 'inputDiff.y'):04x}"
    return _start_job("delta-dist", params)


@router.post("/dl-research/lin-corr")
async def start_lin_corr(payload: dict = Body(...)):
    rounds = _parse_rounds(payload.get("rounds"))
    # items 模式：逐候选携带来源 λ_out（导入 μ 各按其 trail 的 λ_out 计算）
    if payload.get("items"):
        items = payload["items"]
        if not isinstance(items, list) or len(items) > 256:
            raise HTTPException(status_code=400, detail="items 必须是 ≤256 的列表")
        norm = []
        for it in items:
            if not isinstance(it, dict):
                raise HTTPException(status_code=400, detail="items 元素必须是 {lam,mu}")
            norm.append({
                "lam": _parse_hex8(it.get("lam"), "items.lam"),
                "mu": _parse_hex8(it.get("mu"), "items.mu"),
            })
        return _start_job("lin-corr", {"items": norm, "rounds": rounds})
    mus = _parse_hex8_list(payload.get("mus"), "mus", required=True)
    lam = _parse_hex8(payload.get("lam"), "lam")
    return _start_job("lin-corr", {"mus": mus, "lam": lam, "rounds": rounds})


@router.post("/dl-research/mask-scan")
async def start_mask_scan(payload: dict = Body(...)):
    diff = payload.get("inputDiff") or {}
    dx = _parse_hex4(diff.get("x"), "inputDiff.x")
    dy = _parse_hex4(diff.get("y"), "inputDiff.y")
    rounds = _parse_rounds(payload.get("rounds"))
    extra = _parse_hex8_list(payload.get("extra"), "extra", required=False)
    return _start_job("mask-scan", {"dx": f"{dx:04x}", "dy": f"{dy:04x}",
                                     "rounds": rounds, "extra": extra})


@router.post("/dl-research/three-cut")
async def start_three_cut(payload: dict = Body(...)):
    r1, rm, r2 = payload.get("r1"), payload.get("rm"), payload.get("r2")
    for name, v in (("r1", r1), ("rm", rm), ("r2", r2)):
        if not isinstance(v, int) or v < 1:
            raise HTTPException(status_code=400, detail=f"{name} 必须是 ≥1 的整数")
    if r1 + rm + r2 > 12:
        raise HTTPException(status_code=400, detail="r1+rm+r2 不能超过 12")
    mode = payload.get("mode", "keyless")
    if mode not in ("keyless", "keyed"):
        raise HTTPException(status_code=400, detail="mode 必须是 keyless 或 keyed")
    params: Dict[str, Any] = {"r1": r1, "rm": rm, "r2": r2, "mode": mode}

    # items 模式：逐候选携带来源端（导入候选各按其来源 Δ_in/λ_out 计 p/q）
    if payload.get("deltaItems") or payload.get("muItems"):
        for field, keys in (("deltaItems", ("dx", "dy", "delta")), ("muItems", ("lam", "mu"))):
            items = payload.get(field) or []
            if not isinstance(items, list) or len(items) > 256:
                raise HTTPException(status_code=400, detail=f"{field} 必须是 ≤256 的列表")
            norm = []
            for it in items:
                if not isinstance(it, dict):
                    raise HTTPException(status_code=400, detail=f"{field} 元素必须是 {keys}")
                if field == "deltaItems":
                    norm.append({
                        "dx": f"{_parse_hex4(it.get('dx'), f'{field}.dx'):04x}",
                        "dy": f"{_parse_hex4(it.get('dy'), f'{field}.dy'):04x}",
                        "delta": _parse_hex8(it.get("delta"), f"{field}.delta"),
                    })
                else:
                    norm.append({
                        "lam": _parse_hex8(it.get("lam"), f"{field}.lam"),
                        "mu": _parse_hex8(it.get("mu"), f"{field}.mu"),
                    })
            params[field] = norm
        n_d = len(params.get("deltaItems") or [])
        n_m = len(params.get("muItems") or [])
        if n_d * n_m > MAX_COMBOS:
            raise HTTPException(
                status_code=400,
                detail=f"(δ×μ) 组合数 {n_d}×{n_m} 超过上限 {MAX_COMBOS}")
    else:
        diff = payload.get("inputDiff") or {}
        dx = _parse_hex4(diff.get("x"), "inputDiff.x")
        dy = _parse_hex4(diff.get("y"), "inputDiff.y")
        lam = _parse_hex8(payload.get("lam"), "lam")
        deltas = _parse_hex8_list(payload.get("deltas"), "deltas", required=False)
        mus = _parse_hex8_list(payload.get("mus"), "mus", required=True)
        if len(deltas) * len(mus) > MAX_COMBOS:
            raise HTTPException(
                status_code=400,
                detail=f"(δ×μ) 组合数 {len(deltas)}×{len(mus)} 超过上限 {MAX_COMBOS}")
        params.update({"dx": f"{dx:04x}", "dy": f"{dy:04x}", "lam": lam,
                       "deltas": deltas, "mus": mus})

    if payload.get("topK"):
        params["topK"] = payload["topK"]
    if payload.get("n"):
        params["n"] = payload["n"]
    if payload.get("seed"):
        params["seed"] = payload["seed"]
    return _start_job("three-cut", params)
