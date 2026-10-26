# backend/app/api/dl_decomp_router.py
"""差分线性分解：启动作业 / 查询作业。"""
from __future__ import annotations

import math
import os
import re
import sys
import time
from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, HTTPException
from loguru import logger

from services import job_registry as jobs
from services.dl_decomposition.sweep import sweep
from services.dl_decomposition.theory import dl_correlation

# 平台里同一个文件会被两个模块名各导入一次：pytest 的 pythonpath（=app/ 目录）让
# 应用侧走顶层 `api.dl_decomp_router`，而测试侧按仓库包路径写 `app.api.dl_decomp_router`。
# 两者是**不同的模块对象**，各自持有自己的模块级 `sweep` —— 测试 monkeypatch 一个不会
# 影响另一个（表现为补丁不生效、真穷举 2.7 分钟跑起来）。这里把两个名字别名到同一个
# 模块对象，保证补丁、作业表与运行中的路由是同一份。
_this = sys.modules[__name__]
sys.modules.setdefault("api.dl_decomp_router", _this)
try:
    import app.api as _app_api
except ImportError:      # 只以 app/ 为根运行时（无仓库根包路径）忽略别名
    pass
else:
    # 只有确认是同一个目录下的 api 包才别名，避免误伤同名的第三方 app 包
    if os.path.dirname(os.path.abspath(__file__)) in list(getattr(_app_api, "__path__", [])):
        _app_api.dl_decomp_router = _this   # 补父链：`import app.api.dl_decomp_router as m`
        sys.modules.setdefault("app.api.dl_decomp_router", _this)

router = APIRouter(tags=["dl-decomposition"])

_HEX4 = re.compile(r"^[0-9a-fA-F]{1,4}$")


def _parse_hex4(value: Any, field: str) -> int:
    if not isinstance(value, str) or not _HEX4.match(value):
        raise HTTPException(status_code=400, detail=f"{field} 必须是 1-4 位十六进制字符串")
    return int(value, 16)


def _power2(c: float) -> Optional[str]:
    """把相关度写成 2^· 形式；C 为 0 或非有限时返回 None。"""
    if c == 0 or not math.isfinite(c):
        return None
    return f"2^{math.log2(abs(c)):.4f}"


def _run(params: Dict[str, Any]) -> Dict[str, Any]:
    dx, dy = params["dx"], params["dy"]
    mx, my = params["mx"], params["my"]
    rounds, split_round = params["rounds"], params["split_round"]

    # 理论侧毫秒级：先算完，失败则整个作业立刻 error，不让用户白等穷举
    theory_c = dl_correlation(dx, dy, mx, my, rounds)

    res = sweep(dx, dy, mx, my, rounds, split_round,
                progress_cb=params.get("progress_cb"))
    truth_c = res["corr_sum"] / res["samples"]

    gap = None
    if theory_c != 0 and truth_c != 0:
        gap = math.log2(abs(truth_c)) - math.log2(abs(theory_c))

    def hex4(v: int) -> str:
        return f"{v:04x}"

    families = []
    for row in res["families"]:
        d = row["delta"]
        dxr, dyr = hex4(d & 0xFFFF), hex4((d >> 16) & 0xFFFF)
        cnt, acc = row["cnt"], row["acc"]
        families.append({
            "delta": {"x": dxr, "y": dyr},
            "pr": cnt / res["samples"],
            "c_delta": (acc / cnt) if cnt else None,
            "contribution": acc / res["samples"],
        })
    tail = res["tail"]

    return {
        "algorithm": "Speck-32",
        "input_diff": {"x": hex4(dx), "y": hex4(dy)},
        "mask": {"x": hex4(mx), "y": hex4(my)},
        "rounds": rounds,
        "split_round": split_round,
        "theory": {"correlation": theory_c, "power2": _power2(theory_c)},
        "truth": {"correlation": truth_c, "power2": _power2(truth_c),
                  "samples": res["samples"]},
        "gap_power2": gap,
        "families": {
            "rows": families,
            "tail": {"cnt": tail["cnt"], "contribution": tail["acc"] / res["samples"]},
            "candidate_source": res["candidate_source"],
        },
        "elapsed_sec": res["elapsed_sec"],
    }


@router.post("/dl-decomposition")
async def start_dl_decomposition(payload: dict = Body(...)):
    if payload.get("algorithm", "Speck-32") != "Speck-32":
        raise HTTPException(status_code=400, detail="目前只支持 Speck-32")

    diff = payload.get("inputDiff") or {}
    mask = payload.get("mask") or {}
    dx = _parse_hex4(diff.get("x"), "inputDiff.x")
    dy = _parse_hex4(diff.get("y"), "inputDiff.y")
    mx = _parse_hex4(mask.get("x"), "mask.x")
    my = _parse_hex4(mask.get("y"), "mask.y")

    rounds = payload.get("rounds")
    if not isinstance(rounds, int) or not (1 <= rounds <= 12):
        raise HTTPException(status_code=400, detail="rounds 必须是 1..12 的整数")

    split_round = payload.get("splitRound")
    if split_round is None:
        # 默认 k=1（早切）：实测切点越大 δ 空间越爆炸，k=2 时 top-200 候选只覆盖
        # 相关度的 ~7.6%、长尾占 57%，族表看不出结构；k=1 时整个 δ 空间仅约 126 个，
        # 族是完整的。这也与复现报告"集中度要早切"的结论一致。
        split_round = 1
    if not isinstance(split_round, int):
        raise HTTPException(status_code=400, detail="splitRound 必须是整数")
    split_round = max(1, min(rounds, split_round))

    params = {"dx": dx, "dy": dy, "mx": mx, "my": my,
              "rounds": rounds, "split_round": split_round}

    def runner(progress_cb):
        t0 = time.time()
        result = _run({**params, "progress_cb": progress_cb})
        logger.info(f"DL 分解完成 · 耗时 {time.time() - t0:.1f}s")
        return result

    try:
        job_id = jobs.start(runner, {"subcommand": "dl-decomp", **params})
    except jobs.BusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    logger.info(f"DL 分解作业启动 · {params}")
    return {"job_id": job_id}


@router.get("/dl-decomposition/{job_id}")
async def get_dl_decomposition(job_id: str):
    st = jobs.get(job_id)
    if st is None:
        raise HTTPException(status_code=404, detail="作业不存在或已随进程重启丢失")
    return {"status": st["status"], "progress": st["progress"],
            "result": st["result"], "error": st["error"]}
