import sys
from loguru import logger
from config.config import settings  # 实例在 config.config（config 包 __init__ 不导出）

def configure_logging():
    logger.remove()     # 移除默认配置

    # 1. 控制台 Handler (使用 LOG_LEVEL)
    logger.add(
        sys.stderr, 
        level=settings.LOG_LEVEL,
        format="<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        colorize=True,
        enqueue=True 
    )

    # 2. 文件 Handler (使用 LOG_FILE_ENABLED, LOG_FILE_PATH, LOG_RETENTION_DAYS)
    if settings.LOG_FILE_ENABLED:
        logger.add(
            settings.LOG_FILE_PATH, 
            level="DEBUG", # 文件通常设置为 DEBUG 级别，捕获所有信息
            rotation="00:00", 
            retention=settings.LOG_RETENTION_DAYS, 
            compression="zip",
            enqueue=True 
        )
        
    # 3. 拦截标准库 logging (确保 Uvicorn/Starlette 的日志也被 loguru 捕获)
    logger.patch(lambda record: record.update(name="APP")).info(
        f"Loguru configured. Console Level: {settings.LOG_LEVEL}. File Logging: {settings.LOG_FILE_ENABLED}"
    )