"""
roundfunc API 测试
"""
import pytest
from fastapi.testclient import TestClient

from cipher_dag.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    """用临时文件存储的 store 替换默认 store，避免污染真实数据。

    注意：应用内部用 `api.*`/`services.*` 顶层命名空间导入（backend/app 下运行），
    因此 monkeypatch 目标必须是 `api.roundfunc_router.store`（sys.modules 里应用实际用的模块）。
    若用 `app.api.roundfunc_router.store` 会触发该模块的二次导入，生成一个幽灵副本，
    patch 到副本上对端点无效，导致测试写入真实数据文件。
    """
    from cipher_dag.services.roundfunc.library import LibraryStore

    tmp_store = LibraryStore(path=str(tmp_path / "test_roundfunc.json"))
    monkeypatch.setattr("cipher_dag.api.roundfunc_router.store", tmp_store)
    return TestClient(app)


def test_list_presets(client):
    resp = client.get("/analyze/roundfunc")
    assert resp.status_code == 200
    data = resp.json()
    names = {e["name"] for e in data["entries"]}
    assert "AES" in names


def test_create_update_delete(client):
    # 创建
    resp = client.post("/analyze/roundfunc", json={
        "name": "测试", "branch_num": 2, "bitwidth": 32, "tags": ["测试"],
        "source": "custom",
        "graph": {"version": 1, "nodes": [{"id": "a", "type": "xor", "name": "x"}], "edges": []},
    })
    assert resp.status_code == 200
    entry = resp.json()
    entry_id = entry["id"]
    assert entry["name"] == "测试"

    # 更新
    resp = client.put(f"/analyze/roundfunc/{entry_id}", json={"name": "测试2"})
    assert resp.status_code == 200
    assert resp.json()["name"] == "测试2"

    # 删除
    resp = client.delete(f"/analyze/roundfunc/{entry_id}")
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True


def test_get_detail(client):
    resp = client.get("/analyze/roundfunc")
    entry_id = resp.json()["entries"][0]["id"]
    resp = client.get(f"/analyze/roundfunc/{entry_id}")
    assert resp.status_code == 200
    assert resp.json()["entry"]["id"] == entry_id


def test_migrate(client):
    resp = client.post("/analyze/roundfunc/migrate", json={
        "entries": [{
            "name": "旧快照", "branch_num": 0, "bitwidth": 0, "tags": ["迁移"],
            "source": "migrated",
            "graph": {"version": 1, "nodes": [{"id": "a", "type": "xor"}], "edges": []},
        }]
    })
    assert resp.status_code == 200
    assert len(resp.json()["migrated_ids"]) == 1


def test_create_invalid_graph_version(client):
    resp = client.post("/analyze/roundfunc", json={
        "name": "坏数据", "branch_num": 2, "bitwidth": 8, "tags": [],
        "source": "custom",
        "graph": {"version": 99, "nodes": [], "edges": []},
    })
    assert resp.status_code == 400
