# backend/app/services/results/store.py
"""结果历史 SQLite 存储。

设计目标：
- 前端 localStorage 只做缓存（容量 5–10 MB，清站点数据/换端口就没了）；
  结果本体落 SQLite，单文件、零运维，适合单机研究工具。
- 列表接口默认只返回摘要；需要完整 payload 时显式加 include_payload=true，
  避免一次把几十条大结果（单条可达数百 KB）全塞进 JSON 响应。
- import 用于迁移：按 id 幂等；同一份结果（content_hash 相同）换了个 id 也跳过。
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from cipher_dag.config.config import DATA_DIR as _DATA_DIR
DEFAULT_DB_PATH = Path(os.environ.get("CRYPT_RESULTS_DB", _DATA_DIR / "results.db"))

_SCHEMA = """
CREATE TABLE IF NOT EXISTS results (
    id            TEXT PRIMARY KEY,
    kind          TEXT NOT NULL,
    created_at    TEXT NOT NULL,
    algorithm     TEXT,
    rounds        INTEGER,
    status        TEXT,
    execution_time REAL,
    paths_count   INTEGER,
    summary       TEXT,
    content_hash  TEXT NOT NULL,
    payload_json  TEXT NOT NULL,
    size_bytes    INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_results_created ON results(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_results_kind    ON results(kind, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_results_hash    ON results(content_hash);
"""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _as_iso(value: Any) -> str:
    """容忍 Date/ISO/毫秒时间戳；无法识别时用当前时间。"""
    if isinstance(value, str) and value:
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        ts = value / 1000.0 if value > 1e12 else float(value)
        try:
            return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
        except (OverflowError, OSError, ValueError):
            return _now_iso()
    return _now_iso()


def _content_hash(item: Dict[str, Any]) -> str:
    """对“结果本体”做哈希，忽略 id/timestamp 等外壳，用于跨来源去重。"""
    if isinstance(item.get("dlResearch"), dict):
        core = item["dlResearch"]
    elif item.get("dl") is not None:
        core = item["dl"]
    elif item.get("data") is not None:
        core = item["data"]
    else:
        core = item
    raw = json.dumps(core, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _infer_kind(item: Dict[str, Any]) -> str:
    dlr = item.get("dlResearch")
    if isinstance(dlr, dict):
        sub = dlr.get("kind") or "unknown"
        return f"dl-research:{sub}"
    if item.get("dl") is not None:
        return "dl-decomp"
    data = item.get("data")
    if isinstance(data, dict):
        task = data.get("task_type") or "analysis"
        return f"stp:{task}"
    return "other"


def _extract_meta(item: Dict[str, Any]) -> Dict[str, Any]:
    dlr = item.get("dlResearch") if isinstance(item.get("dlResearch"), dict) else {}
    result = dlr.get("result") if isinstance(dlr.get("result"), dict) else {}
    data = item.get("data") if isinstance(item.get("data"), dict) else {}
    dl = item.get("dl") if isinstance(item.get("dl"), dict) else {}
    params = result.get("params") if isinstance(result.get("params"), dict) else {}

    algorithm = (item.get("algorithm") or data.get("algorithm")
                 or dl.get("algorithm") or "Unknown")
    rounds = item.get("rounds")
    if rounds is None:
        rounds = data.get("rounds") or dl.get("rounds")
    if rounds is None and params:
        rounds = (params.get("rounds")
                  or (params.get("r1") or 0) + (params.get("rm") or 0) + (params.get("r2") or 0)
                  or None)
    status = item.get("status") or data.get("solve_status") or "unknown"
    execution_time = item.get("execution_time")
    if execution_time is None:
        execution_time = (data.get("execution_time") or dl.get("elapsed_sec")
                          or result.get("elapsed_sec") or 0)
    paths_count = item.get("paths_count")
    if paths_count is None:
        solutions = data.get("solutions")
        families = dl.get("families") if isinstance(dl.get("families"), dict) else {}
        rows = families.get("rows") if isinstance(families.get("rows"), list) else []
        paths_count = (len(solutions) if isinstance(solutions, list)
                       else len(rows) if rows else 0)
    kind = _infer_kind(item)
    summary = f"{algorithm} · {rounds if rounds is not None else '-'} 轮 · {kind}"
    return {
        "kind": kind,
        "algorithm": str(algorithm),
        "rounds": int(rounds) if isinstance(rounds, (int, float)) else None,
        "status": str(status),
        "execution_time": float(execution_time or 0),
        "paths_count": int(paths_count or 0),
        "summary": summary,
    }


class ResultsStore:
    def __init__(self, path: Optional[str | Path] = None):
        self.path = str(path or DEFAULT_DB_PATH)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with self._conn() as conn:
            conn.executescript(_SCHEMA)

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.path, timeout=30, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            yield conn
            conn.commit()
        finally:
            conn.close()

    # ---------- 写 ----------

    def upsert(self, item: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(item, dict) or not item:
            raise ValueError("结果必须是非空对象")
        rid = str(item.get("id") or uuid.uuid4())
        created_at = _as_iso(item.get("timestamp") or item.get("created_at"))
        meta = _extract_meta(item)
        normalized = {**item, "id": rid, "timestamp": created_at}
        payload = json.dumps(normalized, ensure_ascii=False, default=str)
        chash = _content_hash(normalized)
        with self._lock, self._conn() as conn:
            conn.execute(
                """
                INSERT INTO results
                  (id, kind, created_at, algorithm, rounds, status,
                   execution_time, paths_count, summary, content_hash,
                   payload_json, size_bytes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                  kind=excluded.kind, created_at=excluded.created_at,
                  algorithm=excluded.algorithm, rounds=excluded.rounds,
                  status=excluded.status, execution_time=excluded.execution_time,
                  paths_count=excluded.paths_count, summary=excluded.summary,
                  content_hash=excluded.content_hash, payload_json=excluded.payload_json,
                  size_bytes=excluded.size_bytes
                """,
                (rid, meta["kind"], created_at, meta["algorithm"], meta["rounds"],
                 meta["status"], meta["execution_time"], meta["paths_count"],
                 meta["summary"], chash, payload, len(payload.encode("utf-8"))),
            )
        return {"id": rid, "timestamp": created_at, **meta}

    def import_many(self, items: Iterable[Dict[str, Any]]) -> Dict[str, int]:
        """批量迁移：按 id 与 content_hash 去重；返回 imported / skipped。"""
        imported = skipped = 0
        with self._lock, self._conn() as conn:
            for item in items:
                if not isinstance(item, dict) or not item:
                    skipped += 1
                    continue
                rid = str(item.get("id") or uuid.uuid4())
                chash = _content_hash(item)
                row = conn.execute(
                    "SELECT 1 FROM results WHERE id = ? OR content_hash = ? LIMIT 1",
                    (rid, chash),
                ).fetchone()
                if row is not None:
                    skipped += 1
                    continue
                created_at = _as_iso(item.get("timestamp") or item.get("created_at"))
                meta = _extract_meta(item)
                normalized = {**item, "id": rid, "timestamp": created_at}
                payload = json.dumps(normalized, ensure_ascii=False, default=str)
                conn.execute(
                    """
                    INSERT INTO results
                      (id, kind, created_at, algorithm, rounds, status,
                       execution_time, paths_count, summary, content_hash,
                       payload_json, size_bytes)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (rid, meta["kind"], created_at, meta["algorithm"], meta["rounds"],
                     meta["status"], meta["execution_time"], meta["paths_count"],
                     meta["summary"], chash, payload, len(payload.encode("utf-8"))),
                )
                imported += 1
        return {"imported": imported, "skipped": skipped}

    def delete(self, rid: str) -> bool:
        with self._lock, self._conn() as conn:
            cur = conn.execute("DELETE FROM results WHERE id = ?", (rid,))
            return cur.rowcount > 0

    def clear(self) -> int:
        with self._lock, self._conn() as conn:
            cur = conn.execute("DELETE FROM results")
            return cur.rowcount

    # ---------- 读 ----------

    @staticmethod
    def _row_summary(row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": row["id"], "kind": row["kind"], "created_at": row["created_at"],
            "algorithm": row["algorithm"], "rounds": row["rounds"],
            "status": row["status"], "execution_time": row["execution_time"],
            "paths_count": row["paths_count"], "summary": row["summary"],
            "size_bytes": row["size_bytes"],
        }

    def list(self, limit: int = 100, offset: int = 0,
             kind: Optional[str] = None, include_payload: bool = False) -> Dict[str, Any]:
        where, args = "", []
        if kind:
            where, args = "WHERE kind = ?", [kind]
        with self._lock, self._conn() as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM results {where}", args).fetchone()[0]
            rows = conn.execute(
                f"SELECT * FROM results {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
                [*args, limit, offset],
            ).fetchall()
        items: List[Dict[str, Any]] = []
        for row in rows:
            if include_payload:
                payload = json.loads(row["payload_json"])
                payload.setdefault("id", row["id"])
                payload.setdefault("timestamp", row["created_at"])
                items.append(payload)
            else:
                items.append(self._row_summary(row))
        return {"items": items, "total": total, "limit": limit, "offset": offset}

    def get(self, rid: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._conn() as conn:
            row = conn.execute("SELECT * FROM results WHERE id = ?", (rid,)).fetchone()
        if row is None:
            return None
        return json.loads(row["payload_json"])


# ---------- 进程级单例 ----------

_store: Optional[ResultsStore] = None
_store_lock = threading.Lock()


def get_store() -> ResultsStore:
    global _store
    with _store_lock:
        if _store is None:
            _store = ResultsStore()
        return _store


def set_store(store: Optional[ResultsStore]) -> None:
    """测试用：替换单例（传 None 恢复懒加载）。"""
    global _store
    with _store_lock:
        _store = store
