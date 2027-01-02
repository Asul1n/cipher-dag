import logging
import sys

from loguru import logger
from cipher_dag.config.config import settings  # 实例在 config.config（config 包 __init__ 不导出）


class InterceptHandler(logging.Handler):
    """把标准库 logging（uvicorn/fastapi/starlette）转发到 loguru，统一格式与落盘。"""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            level = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno
        # 找到日志调用点的帧，保留 name:function:line 的正确归因
        frame, depth = logging.currentframe(), 0
        while frame and (depth == 0 or frame.f_code.co_filename == logging.__file__):
            frame = frame.f_back
            depth += 1
        logger.opt(depth=depth, exception=record.exc_info).log(level, record.getMessage())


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

    # 3. 拦截标准库 logging：uvicorn/fastapi 的启动、访问、错误日志
    #    全部并入 loguru（同格式、同文件），不再出现两套格式混杂。
    logging.basicConfig(handlers=[InterceptHandler()], level=logging.INFO, force=True)
    for name in ("uvicorn", "uvicorn.access", "uvicorn.error", "fastapi"):
        logging.getLogger(name).handlers = [InterceptHandler()]
        logging.getLogger(name).propagate = False

    logger.patch(lambda record: record.update(name="APP")).info(
        f"Loguru configured. Console Level: {settings.LOG_LEVEL}. File Logging: {settings.LOG_FILE_ENABLED}"
    )