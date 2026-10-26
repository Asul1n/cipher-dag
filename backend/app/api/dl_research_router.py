# backend/app/api/dl_research_router.py
"""DL 区分器研究：引擎作业（correlate/mask-scan/three-cut/delta-dist/lin-corr）+ 文献基线。"""
from __future__ import annotations

import json
import math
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

# 引擎 stage 名 → 日志里的中文阶段名（与前端 STAGE_LABELS 同口径）
_STAGE_LABELS = {
    "sample": "抽样定候选",
    "count": "全量精确计数",
    "scan": "全枚举扫描",
    "p": "差分层计数",
    "q": "线性层相关",
    "b": "中段相关度",
    "c_total": "整段真值",
    "keyed": "密钥批次",
}


def _mask_xy(packed: str) -> str:
    """hex8 打包 (y<<16)|x → x/y 显示。"""
    try:
        v = int(packed, 16)
    except (TypeError, ValueError):
        return str(packed)
    return f"{v & 0xffff:04x}/{v >> 16:04x}"


def _params_summary(subcommand: str, params: Dict[str, Any]) -> str:
    """作业启动时的一行可读配置（替代整段 JSON 与 job id）。"""
    if subcommand == "correlate":
        s = (f"{params.get('mode', 'keyless')} 直算 {params.get('rounds')} 轮 · "
             f"Δ {params.get('dx')}/{params.get('dy')} → λ {params.get('mx')}/{params.get('my')}")
        if params.get("mode") == "keyed":
            s += f" · {params.get('n')} key"
        return s
    if subcommand == "delta-dist":
        rounds = params.get("rounds")
        if params.get("items"):
            srcs = sorted({f"{it.get('dx')}/{it.get('dy')}" for it in params["items"]})
            shown = "、".join(srcs[:4]) + (" …" if len(srcs) > 4 else "")
            return (f"精确计数 {len(params['items'])} 个 δ · {rounds} 轮 · "
                    f"{len(srcs)} 个来源 Δ_in（{shown}）")
        if params.get("deltas"):
            return (f"精确计数 {len(params['deltas'])} 个 δ · {rounds} 轮 · "
                    f"Δ_in {params.get('dx')}/{params.get('dy')}")
        return (f"抽样枚举 · {rounds} 轮 · Δ_in {params.get('dx')}/{params.get('dy')} · "
                f"阈值 2^-{params.get('threshold', 10):g}")
    if subcommand == "lin-corr":
        rounds = params.get("rounds")
        if params.get("items"):
            lams = sorted({_mask_xy(it.get("lam", "")) for it in params["items"]})
            shown = "、".join(lams[:4]) + (" …" if len(lams) > 4 else "")
            return (f"精确补全 {len(params['items'])} 个 μ · {rounds} 轮 · "
                    f"{len(lams)} 个来源 λ_out（{shown}）")
        return (f"精确补全 {len(params.get('mus') or [])} 个 μ · {rounds} 轮 · "
                f"λ_out {_mask_xy(params.get('lam', ''))}")
    if subcommand == "mask-scan":
        return f"掩码扫描 {params.get('rounds')} 轮 · Δ_in {params.get('dx')}/{params.get('dy')}"
    if subcommand == "three-cut":
        split = f"{params.get('r1')}+{params.get('rm')}+{params.get('r2')}"
        mode = params.get("mode", "keyless")
        if params.get("deltaItems") or params.get("muItems"):
            d_items = params.get("deltaItems") or []
            m_items = params.get("muItems") or []
            pairs = sorted({(str(d.get("dx")), str(d.get("dy")), str(m.get("lam")))
                            for d in d_items for m in m_items})
            shown = "、".join(f"{dx}/{dy}→{_mask_xy(lam)}" for dx, dy, lam in pairs[:4])
            n_p = sum(1 for d in d_items if d.get("p") is not None)
            n_q = sum(1 for m in m_items if m.get("q") is not None)
            return (f"三切 {split} · {mode} · δ {len(d_items)} × μ {len(m_items)} · "
                    f"{len(pairs)} 个来源对（{shown}{' …' if len(pairs) > 4 else ''}） · "
                    f"p 已带 {n_p}/{len(d_items)} · q 已带 {n_q}/{len(m_items)}")
        return (f"三切 {split} · {mode} · Δ_in {params.get('dx')}/{params.get('dy')} → "
                f"λ_out {_mask_xy(params.get('lam', ''))} · "
                f"δ {len(params.get('deltas') or [])} × μ {len(params.get('mus') or [])}")
    return json.dumps(params, ensure_ascii=False)[:200]


def _pow2(v: Any) -> str:
    if not v:
        return "0"
    return f"2^{math.log2(abs(v)):.2f}"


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
        if not isinstance(v, str) or not v or len(v) > _HEX8_LEN or not all(c in _HEX_CHARS for c in v):
            raise HTTPException(status_code=400, detail=f"{field} 含非法 hex8：{v!r}")
        out.append(v)
    return out


def _parse_hex8(value: Any, field: str) -> str:
    # 注意空串：all() 对空序列恒真，必须显式排除，否则会漏到引擎才报错。
    if (not isinstance(value, str) or not value
            or len(value) > _HEX8_LEN or not all(c in _HEX_CHARS for c in value)):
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
    if "totals" in result:
        # items 三切：没有单一 c_total_keyless，按来源对给摘要
        totals = result.get("totals") or []
        parts = [f"pairs={len(totals)}", f"rows={len(result.get('rows') or [])}"]
        best = max(totals, key=lambda t: abs(t.get("c") or 0), default=None)
        if best:
            parts.append(f"最优|C|={best.get('power2') or '-'}")
        if (result.get("params") or {}).get("pairs_truncated"):
            parts.append("来源对截断")
        if isinstance(result.get("keyed"), dict):
            parts.append(f"keyed_top={len(result['keyed'].get('top_rows') or [])}")
        return " ".join(parts)
    rows = result.get("rows") or []
    if rows and isinstance(rows[0], dict) and "prob" in rows[0]:
        # delta-dist：δ 候选的精确计数
        best = max(rows, key=lambda r: r.get("count") or 0)
        return (f"δ {len(rows)} 个 · 最大 Pr={_pow2(best.get('prob'))}"
                f"（δ {best.get('delta')} @ Δ_in {best.get('dx')}/{best.get('dy')}）")
    if rows and isinstance(rows[0], dict) and "q" in rows[0] and "mu" in rows[0]:
        # lin-corr：μ 的精确相关度
        best = max(rows, key=lambda r: abs(r.get("q") or 0))
        return (f"μ {len(rows)} 个 · 最大 |q|={_pow2(best.get('q'))}"
                f"（μ {best.get('mu')} @ λ_out {_mask_xy(best.get('lam') or '')}）")
    if "pairs" in result:
        best = (result.get("pairs") or [{}])[0]
        return f"最优掩码={best.get('mask')} |C|={best.get('power2')}"
    if rows:
        return f"rows={len(rows)}"
    return str(result)[:120]


def _start_job(subcommand: str, params: Dict[str, Any],
               post_process=None) -> Dict[str, str]:
    run_id = str(uuid.uuid4())
    log_path = _JOBS_LOG_DIR / f"{run_id}.ndjson"
    # 日志上下文：当前阶段 + 当前来源对/候选组。进度里程碑按阶段重置。
    state = {"last_milestone": -1, "stage": "", "group": ""}

    def _ctx() -> str:
        return " · ".join(p for p in (state["stage"], state["group"]) if p)

    def runner_cb(progress_cb):
        def on_event(evt: Dict[str, Any]) -> None:
            etype = evt.get("type")
            if etype == "progress":
                done, total = evt.get("done", 0), evt.get("total", 1)
                progress_cb(done, total)
                if total:
                    milestone = int(done * 10 // total)
                    if milestone > state["last_milestone"]:
                        state["last_milestone"] = milestone
                        ctx = _ctx()
                        prefix = f"{ctx} · " if ctx else ""
                        logger.info(f"{prefix}进度 {done}/{total}（{done * 100 // total}%）")
            elif etype == "stage":
                name = str(evt.get("name", ""))
                state["stage"] = _STAGE_LABELS.get(name, name or "作业")
                state["group"] = ""
                state["last_milestone"] = -1
                progress_cb.stage(name)
                progress_cb.note("")
                logger.info(f"阶段 → {state['stage']}")
            elif etype == "group":
                # 引擎在每组（Δ_in / λ_out / 来源对）开始前发一条，日志据此说明"在算哪对"
                label = str(evt.get("label") or "")
                detail = str(evt.get("detail") or "")
                idx, tot = evt.get("index"), evt.get("total")
                if isinstance(idx, int) and isinstance(tot, int) and tot:
                    state["group"] = f"{label}（{idx}/{tot}）"
                else:
                    state["group"] = label
                progress_cb.note(state["group"])
                head = f"{state['stage']} · {state['group']}" if state["stage"] else state["group"]
                logger.info(f"{head}" + (f" · {detail}" if detail else ""))
            elif etype == "key_done":
                progress_cb.note(f"密钥 {int(evt.get('i', 0)) + 1}")

        t0 = time.time()
        result = run_engine(subcommand, params, on_event=on_event, log_path=log_path)
        if post_process is not None:
            result = post_process(result)
        logger.info(f"完成 · {subcommand} · 耗时 {time.time() - t0:.1f}s · {_result_summary(result)}")
        return result

    try:
        job_id = jobs.start(runner_cb, {"subcommand": subcommand,
                                        "log_file": str(log_path), **params})
    except jobs.BusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    logger.info(f"DL 研究作业启动 · {subcommand} · {_params_summary(subcommand, params)}")
    logger.debug(f"完整参数：{params} · 事件日志：{log_path}")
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
                    item = {
                        "dx": f"{_parse_hex4(it.get('dx'), f'{field}.dx'):04x}",
                        "dy": f"{_parse_hex4(it.get('dy'), f'{field}.dy'):04x}",
                        "delta": _parse_hex8(it.get("delta"), f"{field}.delta"),
                    }
                    # 可选 p(δ)：STP trail 权重 2^-w 或①②的精确枚举值。
                    # 带 p 时引擎跳过差分层计数；缺省时引擎现场补算。
                    if it.get("p") is not None:
                        p = it["p"]
                        if (isinstance(p, bool) or not isinstance(p, (int, float))
                                or not (0.0 <= float(p) <= 1.0)):
                            raise HTTPException(status_code=400,
                                                detail="deltaItems.p 必须在 0..1")
                        src = it.get("pSource") or "exact"
                        if src not in ("stp", "exact"):
                            raise HTTPException(
                                status_code=400,
                                detail="deltaItems.pSource 必须是 stp 或 exact")
                        item["p"] = float(p)
                        item["pSource"] = src
                    norm.append(item)
                else:
                    item = {
                        "lam": _parse_hex8(it.get("lam"), f"{field}.lam"),
                        "mu": _parse_hex8(it.get("mu"), f"{field}.mu"),
                    }
                    # 可选 q(μ)：STP 权重 2^-w（取幅值）或②的精确相关度。
                    if it.get("q") is not None:
                        q = it["q"]
                        if (isinstance(q, bool) or not isinstance(q, (int, float))
                                or not (-1.0 <= float(q) <= 1.0)):
                            raise HTTPException(status_code=400,
                                                detail="muItems.q 必须在 -1..1")
                        src = it.get("qSource") or "exact"
                        if src not in ("stp", "exact"):
                            raise HTTPException(
                                status_code=400,
                                detail="muItems.qSource 必须是 stp 或 exact")
                        item["q"] = float(q)
                        item["qSource"] = src
                    norm.append(item)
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

    if payload.get("topK") is not None:
        topk = payload["topK"]
        if not isinstance(topk, int) or not (1 <= topk <= MAX_COMBOS):
            raise HTTPException(
                status_code=400,
                detail=f"topK 必须是 1..{MAX_COMBOS} 的整数")
        params["topK"] = topk
    if payload.get("n") is not None:
        n = payload["n"]
        if not isinstance(n, int) or not (1 <= n <= MAX_N_KEYS):
            raise HTTPException(
                status_code=400,
                detail=f"n 必须是 1..{MAX_N_KEYS} 的整数")
        params["n"] = n
    if payload.get("seed"):
        params["seed"] = payload["seed"]
    return _start_job("three-cut", params)
