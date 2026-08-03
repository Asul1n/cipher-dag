from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI
from .config import settings

origins = [
    "*",  # 允许所有来源，仅用于开发测试
    "http://localhost",
    "http://localhost:8080",
    "http://localhost:5173", # 你的 Vite/Vue 开发服务器地址
    "http://127.0.0.1:5173",
    "http://127.0.0.1:8000", # 有时需要包含 API 自己的地址
    # 如果部署到生产环境，需要添加生产环境的域名
]


def register_cors(app: FastAPI):
    app.add_middleware(
        CORSMiddleware,
        # allow_origins=settings.BACKEND_CORS_ORIGINS,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],    # 允许所有 HTTP 方法
        allow_headers=["*"],    # 允许所有 HTTP 头
    )