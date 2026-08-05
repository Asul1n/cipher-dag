from fastapi import APIRouter
from . import algebric, diff_router, linear_router

api_router = APIRouter()
api_router.include_router(algebric.router)
api_router.include_router(diff_router.router)
api_router.include_router(linear_router.router)