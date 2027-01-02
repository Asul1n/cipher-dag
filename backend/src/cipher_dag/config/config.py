import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Literal

# 定义 Log Level 的类型，限制配置值的范围
LogLevel = Literal["TRACE", "DEBUG", "INFO", "SUCCESS", "WARNING", "ERROR", "CRITICAL"]


def _resolve_backend_root() -> Path:
    # 可编辑/源码运行下锚定到 backend/（包含 pyproject.toml）；
    # 打包安装到 site-packages 时回退到当前工作目录，配合下方环境变量显式覆盖。
    candidate = Path(__file__).resolve().parents[3]
    if (candidate / "pyproject.toml").exists():
        return candidate
    return Path.cwd()


BACKEND_ROOT = _resolve_backend_root()
DATA_DIR = Path(os.environ.get("CRYPT_DATA_DIR") or (BACKEND_ROOT / "app" / "data"))
GENERATED_CVC_DIR = Path(
    os.environ.get("CRYPT_GENERATED_CVC_DIR") or (BACKEND_ROOT / "app" / "generated_cvc")
)
LOGS_DIR = Path(os.environ.get("CRYPT_LOGS_DIR") or (BACKEND_ROOT / "logs"))
ENGINE_BIN_PATH = Path(
    os.environ.get("CRYPT_ENGINE_BIN") or (BACKEND_ROOT / "engine" / "bin" / "engine")
)

class Settings(BaseSettings):
    BACKEND_CORS_ORIGINS: list[str] = ["http://127.0.0.1:5173", "http://localhost:5173"]    # 配置 CORS（跨域资源共享）的允许来源列表

    # --- 日志配置 ---
    LOG_LEVEL: LogLevel = "INFO" # 控制台和 Uvicorn/App 的默认级别
    LOG_FILE_ENABLED: bool = True # 是否启用文件日志
    LOG_FILE_PATH: str = str(LOGS_DIR / "app.log") # 日志文件路径（绝对，恒为 backend/logs/app.log）
    LOG_RETENTION_DAYS: str = "10 days" # 日志保留时间
    
    # Pydantic Settings 配置
    model_config = SettingsConfigDict(
        env_file=".env",            # 允许从 .env 文件加载配置
        extra="ignore"              # 忽略 .env 中未在类中定义的额外字段
    )

settings = Settings()