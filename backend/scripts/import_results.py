#!/usr/bin/env python3
"""把历史作业日志里的 DL 研究结果迁移进 SQLite 结果库。

用法（在 backend/ 下）：
    python scripts/import_results.py --dry-run
    python scripts/import_results.py
    python scripts/import_results.py --db /path/to/results.db

数据来源：backend/logs/jobs/*.ndjson 的最后一个 {"type":"result"} 事件。
同名 .job.json（如果存在）提供 subcommand / params / created_at。
delta-dist 等不属于结果历史的结构会被跳过。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cipher_dag.services.results.store import ResultsStore  # noqa: E402

DEFAULT_LOGS = ROOT / "logs" / "jobs"


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _final_result(path: Path) -> Optional[Dict[str, Any]]:
    result = None
    try:
        with path.open(encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    evt = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if evt.get("type") == "result":
                    result = evt
    except OSError:
        return None
    return result


def _classify(result: Dict[str, Any]) -> Optional[str]:
    if "totals" in result or "c_total_keyless" in result:
        return "three-cut"
    if "singles" in result and "pairs" in result:
        return "mask-scan"
    if "mean" in result or "corr" in result:
        return "correlate"
    return None


def _normalize(kind: str, result: Dict[str, Any]) -> Dict[str, Any]:
    r = dict(result)
    if kind == "correlate" and "mean" not in r and "corr" in r:
        # 旧 correlate 引擎只回 corr；补成当前前端类型
        mean = r["corr"]
        r["mean"] = mean
        r.setdefault("std", 0)
        r.setdefault("se", 0)
        r.setdefault("min", mean)
        r.setdefault("max", mean)
        r.setdefault("n", 0)
    return r


def _item_from_log(log_path: Path) -> Optional[Dict[str, Any]]:
    result = _final_result(log_path)
    if result is None:
        return None
    kind = _classify(result)
    if kind is None:
        return None

    job_id = log_path.stem
    meta = _read_json(log_path.with_name(f"{job_id}.job.json")) or {}
    params: Dict[str, Any] = meta.get("params") or result.get("params") or {}
    # job 元数据里的 params 还套了一层，取真实计算参数
    if isinstance(params.get("params"), dict):
        params = params["params"]

    rounds = params.get("rounds")
    if rounds is None:
        rounds = ((params.get("r1") or 0) + (params.get("rm") or 0)
                  + (params.get("r2") or 0)) or 0

    created_at = meta.get("created_at")
    if not created_at:
        created_at = datetime.fromtimestamp(
            log_path.stat().st_mtime, tz=timezone.utc).isoformat()

    result = _normalize(kind, result)
    return {
        "id": f"log:{job_id}",
        "timestamp": created_at,
        "algorithm": params.get("algorithm") or "Speck-32",
        "rounds": rounds,
        "status": "sat",
        "paths_count": 0,
        "execution_time": result.get("elapsed_sec") or 0,
        "dlResearch": {"kind": kind, "result": result},
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--logs-dir", default=str(DEFAULT_LOGS))
    ap.add_argument("--db", default=None, help="默认 backend/app/data/results.db")
    ap.add_argument("--dry-run", action="store_true", help="只统计，不写库")
    args = ap.parse_args()

    logs_dir = Path(args.logs_dir)
    files = sorted(logs_dir.glob("*.ndjson"))
    items = []
    skipped = 0
    by_kind: Dict[str, int] = {}
    for path in files:
        item = _item_from_log(path)
        if item is None:
            skipped += 1
            continue
        items.append(item)
        by_kind[item["dlResearch"]["kind"]] = by_kind.get(item["dlResearch"]["kind"], 0) + 1

    print(f"扫描日志 {len(files)} 个；可迁移 {len(items)} 条，跳过 {skipped} 条")
    for kind, n in sorted(by_kind.items()):
        print(f"  {kind}: {n}")
    if args.dry_run:
        return 0
    if not items:
        print("没有可迁移的结果")
        return 0

    store = ResultsStore(args.db)
    stat = store.import_many(items)
    print(f"写入 {store.path}：导入 {stat['imported']} 条，去重跳过 {stat['skipped']} 条")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
