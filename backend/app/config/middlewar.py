from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI
from .config import settings


def register_cors(app: FastAPI):
    # 使用显式白名单（settings.BACKEND_CORS_ORIGINS），禁止 "*" 与 allow_credentials=True 混用
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.BACKEND_CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )