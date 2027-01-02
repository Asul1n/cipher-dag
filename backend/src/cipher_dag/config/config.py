from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Literal

# 定义 Log Level 的类型，限制配置值的范围
LogLevel = Literal["TRACE", "DEBUG", "INFO", "SUCCESS", "WARNING", "ERROR", "CRITICAL"]

# 锚定到 backend/ 根目录，与启动 cwd 无关。
BACKEND_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = BACKEND_ROOT / "app" / "data"
GENERATED_CVC_DIR = BACKEND_ROOT / "app" / "generated_cvc"
LOGS_DIR = BACKEND_ROOT / "logs"
ENGINE_BIN_PATH = BACKEND_ROOT / "engine" / "bin" / "engine"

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