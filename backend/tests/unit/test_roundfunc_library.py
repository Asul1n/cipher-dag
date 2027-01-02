"""
roundfunc LibraryStore 测试
"""
import json
import os

import pytest

from cipher_dag.services.roundfunc.library import LibraryStore


@pytest.fixture
def store(tmp_path):
    """用临时路径构造一个全新 store"""
    return LibraryStore(path=str(tmp_path / "roundfunc_library.json"))


def test_seed_presets_on_first_run(store):
    entries = store.list_all()
    names = {e["name"] for e in entries}
    assert {"AES", "PRESENT", "SPECK", "SIMON", "CHAM"} <= names
    assert all(e["is_preset"] for e in entries)


def test_no_reseed_when_file_exists(store, tmp_path):
    path = tmp_path / "roundfunc_library.json"
    # 首次运行已写入 5 个预设；删除一个再重建 store，不应恢复
    deleted = next(e for e in store.list_all() if e["name"] == "AES")
    store.delete(deleted["id"])

    store2 = LibraryStore(path=str(path))
    names = {e["name"] for e in store2.list_all()}
    assert "AES" not in names


def test_create_and_get(store):
    entry = store.create({
        "name": "我的SPECK", "branch_num": 2, "bitwidth": 32,
        "tags": ["ARX"], "source": "custom",
        "graph": {"version": 1, "nodes": [{"id": "a", "type": "xor", "name": "x"}], "edges": []},
    })
    assert entry["id"]
    assert entry["source"] == "custom"
    fetched = store.get(entry["id"])
    assert fetched["name"] == "我的SPECK"


def test_update(store):
    entry = store.create({
        "name": "t", "branch_num": 2, "bitwidth": 32, "tags": [], "source": "custom",
        "graph": {"version": 1, "nodes": [], "edges": []},
    })
    updated = store.update(entry["id"], {"name": "t2", "tags": ["改"]})
    assert updated["name"] == "t2"
    assert updated["tags"] == ["改"]


def test_delete(store):
    entry = store.create({
        "name": "t", "branch_num": 2, "bitwidth": 32, "tags": [], "source": "custom",
        "graph": {"version": 1, "nodes": [], "edges": []},
    })
    assert store.delete(entry["id"]) is True
    assert store.delete(entry["id"]) is False
    assert store.get(entry["id"]) is None


def test_migrate(store):
    migrated_ids = store.migrate([
        {"name": "旧快照1", "branch_num": 0, "bitwidth": 0, "tags": ["迁移"],
         "source": "migrated",
         "graph": {"version": 1, "nodes": [{"id": "a", "type": "xor"}], "edges": []}},
    ])
    assert len(migrated_ids) == 1
    entry = store.get(migrated_ids[0])
    assert entry["source"] == "migrated"


def test_atomic_write(tmp_path):
    path = tmp_path / "roundfunc_library.json"
    LibraryStore(path=str(path))
    # 写入后不存在残留的 .tmp 文件
    assert not list(tmp_path.glob("*.tmp"))
    # 文件是合法 JSON
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert "entries" in data
