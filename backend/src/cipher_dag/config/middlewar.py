from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI
from .config import settings


def register_cors(app: FastAPI):
    # 使用显式白名单（settings.BACKEND_CORS_ORIGINS），禁止 "*" 与 allow_credentials=True 混用
    origins = list(settings.BACKEND_CORS_ORIGINS)
    if "*" in origins:
        raise ValueError("BACKEND_CORS_ORIGINS 不能包含 '*'（与 allow_credentials=True 冲突）")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )