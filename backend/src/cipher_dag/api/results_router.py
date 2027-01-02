# backend/app/api/results_router.py
"""结果历史持久化（SQLite）。

前端 localStorage 只做缓存；这里提供可查询、可备份的正式存储。
"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Body, HTTPException, Query

from cipher_dag.services.results.store import get_store

router = APIRouter(tags=["results"])

MAX_IMPORT_ITEMS = 5000


@router.get("/results")
async def list_results(
    limit: int = Query(100, ge=1, le=5000),
    offset: int = Query(0, ge=0),
    kind: str | None = Query(None),
    include_payload: bool = Query(False),
):
    """结果列表。默认只返回摘要；include_payload=true 才带完整结果（可能较大）。"""
    return get_store().list(limit=limit, offset=offset, kind=kind,
                            include_payload=include_payload)


@router.get("/results/{result_id}")
async def get_result(result_id: str):
    item = get_store().get(result_id)
    if item is None:
        raise HTTPException(status_code=404, detail="结果不存在")
    return item


@router.post("/results")
async def create_result(payload: Dict[str, Any] = Body(...)):
    if not isinstance(payload, dict) or not payload:
        raise HTTPException(status_code=400, detail="结果必须是非空对象")
    try:
        saved = get_store().upsert(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "item": saved}


@router.post("/results/import")
async def import_results(payload: Dict[str, Any] = Body(...)):
    """批量迁移：按 id / content_hash 去重，可重复调用。"""
    items = payload.get("items")
    if not isinstance(items, list):
        raise HTTPException(status_code=400, detail="items 必须是列表")
    if len(items) > MAX_IMPORT_ITEMS:
        raise HTTPException(
            status_code=400,
            detail=f"items 最多 {MAX_IMPORT_ITEMS} 条")
    if any(not isinstance(it, dict) for it in items):
        raise HTTPException(status_code=400, detail="items 的元素必须都是对象")
    return get_store().import_many(items)


@router.delete("/results/{result_id}")
async def delete_result(result_id: str):
    return {"deleted": get_store().delete(result_id)}


@router.delete("/results")
async def clear_results():
    return {"deleted": get_store().clear()}
