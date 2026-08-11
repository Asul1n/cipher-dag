"""
轮函数库存储（LibraryStore）

本地 JSON 文件持久化，原子写入。首次运行（文件不存在）时写入内置预设种子；
文件已存在则不重写——用户删除的预设保持删除，只有后端数据重置才会回来。
"""
import json
import os
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.services.roundfunc.presets import get_preset_entries

# backend/app/data/roundfunc_library.json
DATA_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data",
)
DEFAULT_STORE_PATH = os.path.join(DATA_DIR, "roundfunc_library.json")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class LibraryStore:
    """轮函数库存储"""

    def __init__(self, path: Optional[str] = None):
        self.path = path or DEFAULT_STORE_PATH
        self._lock = threading.Lock()
        self._entries: Dict[str, Dict[str, Any]] = {}
        self._load()

    # ---------- 读写 ----------

    def _load(self) -> None:
        if os.path.exists(self.path):
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._entries = {e["id"]: e for e in data.get("entries", [])}
        else:
            self._entries = {}
            for template in get_preset_entries():
                self._create_locked(template, is_preset=True)
            self._save_locked()

    def _save_locked(self) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(self.path), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"entries": list(self._entries.values())}, f,
                          ensure_ascii=False, indent=2)
            os.replace(tmp_path, self.path)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    # ---------- 查询 ----------

    def list_all(self) -> List[Dict[str, Any]]:
        return list(self._entries.values())

    def get(self, entry_id: str) -> Optional[Dict[str, Any]]:
        return self._entries.get(entry_id)

    # ---------- 写 ----------

    def _create_locked(self, payload: Dict[str, Any], is_preset: bool = False) -> Dict[str, Any]:
        now = _now()
        entry = {
            "id": str(uuid.uuid4()),
            "name": payload.get("name", "未命名"),
            "branch_num": payload.get("branch_num", 0),
            "bitwidth": payload.get("bitwidth", 0),
            "tags": payload.get("tags", []),
            "is_preset": is_preset,
            "source": payload.get("source", "custom"),
            "graph": payload.get("graph", {"version": 1, "nodes": [], "edges": []}),
            "created_at": now,
            "updated_at": now,
        }
        self._entries[entry["id"]] = entry
        return entry

    def create(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            entry = self._create_locked(payload)
            self._save_locked()
        return entry

    def update(self, entry_id: str, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        with self._lock:
            entry = self._entries.get(entry_id)
            if entry is None:
                return None
            for key in ("name", "branch_num", "bitwidth", "tags", "graph"):
                if key in payload:
                    entry[key] = payload[key]
            entry["updated_at"] = _now()
            self._save_locked()
            return entry

    def delete(self, entry_id: str) -> bool:
        with self._lock:
            if entry_id not in self._entries:
                return False
            del self._entries[entry_id]
            self._save_locked()
            return True

    def migrate(self, entries: List[Dict[str, Any]]) -> List[str]:
        """批量迁入，返回创建的 id 列表"""
        with self._lock:
            created = [self._create_locked(e) for e in entries]
            self._save_locked()
        return [e["id"] for e in created]
