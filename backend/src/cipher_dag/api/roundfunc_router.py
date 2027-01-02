"""
roundfunc API 路由
"""
from fastapi import APIRouter, HTTPException
from loguru import logger

from cipher_dag.schemas.roundfunc_schema import (
    RoundFunctionCreateRequest,
    RoundFunctionDetailResponse,
    RoundFunctionEntry,
    RoundFunctionListResponse,
    RoundFunctionMigrateRequest,
    RoundFunctionMigrateResponse,
    RoundFunctionUpdateRequest,
)
from cipher_dag.services.roundfunc.library import LibraryStore

router = APIRouter(prefix="/roundfunc", tags=["Round Function Library"])

store = LibraryStore()


def _to_entry_model(e):
    return RoundFunctionEntry(**e)


@router.get("", response_model=RoundFunctionListResponse)
async def list_roundfuncs():
    """列出全部条目"""
    return RoundFunctionListResponse(
        entries=[_to_entry_model(e) for e in store.list_all()]
    )


@router.get("/{entry_id}", response_model=RoundFunctionDetailResponse)
async def get_roundfunc(entry_id: str):
    """获取单条详情"""
    entry = store.get(entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="条目不存在")
    return RoundFunctionDetailResponse(entry=_to_entry_model(entry))


@router.post("", response_model=RoundFunctionEntry)
async def create_roundfunc(request: RoundFunctionCreateRequest):
    """新建条目"""
    entry = store.create(request.model_dump())
    logger.info(f"轮函数库新增条目: {entry['name']}")
    return _to_entry_model(entry)


@router.put("/{entry_id}", response_model=RoundFunctionEntry)
async def update_roundfunc(entry_id: str, request: RoundFunctionUpdateRequest):
    """更新条目"""
    entry = store.update(entry_id, request.model_dump(exclude_none=True))
    if entry is None:
        raise HTTPException(status_code=404, detail="条目不存在")
    return _to_entry_model(entry)


@router.delete("/{entry_id}")
async def delete_roundfunc(entry_id: str):
    """删除条目"""
    deleted = store.delete(entry_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="条目不存在")
    return {"deleted": True}


@router.post("/migrate", response_model=RoundFunctionMigrateResponse)
async def migrate_roundfuncs(request: RoundFunctionMigrateRequest):
    """批量迁入旧快照"""
    migrated_ids = store.migrate(request.entries)
    logger.info(f"轮函数库迁入 {len(migrated_ids)} 条旧快照")
    return RoundFunctionMigrateResponse(migrated_ids=migrated_ids, skipped=0)
