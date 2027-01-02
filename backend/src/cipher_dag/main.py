from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from loguru import logger
from cipher_dag.config.middlewar import register_cors
from cipher_dag.config.logging_setup import configure_logging
from cipher_dag.api.main_router import api_router

# 日志先于一切初始化：控制台 + logs/app.log（每日轮转，保留 10 天），并拦截
# uvicorn/fastapi 的标准库日志到统一格式。此前该函数从未被调用，文件日志一直没生效。
configure_logging()

# 作业持久化：加载上次进程遗留的 running 作业并标记为 interrupted（可手动继续）
from cipher_dag.services import job_registry as _job_registry  # noqa: E402
_job_registry.configure()
_job_registry.load()

app = FastAPI(title="CryptoPlatform Analysis API")

# 1. 注册跨域中间件，解决前端 Axios 报错
register_cors(app)

# 2. 挂载路由
# 挂载子路由
app.include_router(
    api_router,
    prefix="/analyze",  # 访问路径变为 /api/v1/crypto/analyze
    tags=["Cryptography"]     # 在 Swagger UI 中会自动分组显示
)

# 如果你以后有很多路由，建议使用 FastAPI 的 APIRouter
@app.get("/")
async def root():
    return {"message": "Crypto Analysis Backend is running"}

@app.get("/health")
def health_check():
    """健康检查 + STP 可用性验证"""
    import shutil
    stp_exists = shutil.which("stp") is not None
    return {
        "status": "ok",
        "stp_available": stp_exists,
        "stp_path": shutil.which("stp")
    }

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc):
    # 这会打印出具体的错误字段，比如 "body -> nodes -> 0 -> inputNames"
    print(f"参数校验失败: {exc.errors()}")
    return JSONResponse(
        status_code=400,
        content={"detail": jsonable_encoder(exc.errors()), "body": exc.body},
    )

@app.middleware("http")
async def log_requests(request: Request, call_next):
    # 请求级访问日志：方法 路径 → 状态码 + 耗时；/health 之类的探活不打，避免刷屏
    import time
    path = request.url.path
    if path in ("/health", "/") or path.startswith("/docs"):
        return await call_next(request)
    # 前端每 2s 轮询作业状态 + CORS 预检：都是噪声，降到 DEBUG
    quiet = request.method == "OPTIONS" or path.startswith("/analyze/dl-research/jobs/")
    t0 = time.perf_counter()
    response = await call_next(request)
    dur_ms = (time.perf_counter() - t0) * 1000
    log = logger.debug if quiet else logger.info
    log(f"{request.method} {path} -> {response.status_code} ({dur_ms:.0f}ms)")
    # 注意：不要在 call_next 之后读 request.body()——下游可能已消费请求流，
    # 再读会阻塞等 http.disconnect 或抛 Stream consumed（原 /analyze/algebric 分支已移除）。
    return response

if __name__ == "__main__":
    import uvicorn
    # 启动服务器：监听 8000 端口
    uvicorn.run("cipher_dag.main:app", host="127.0.0.1", port=8000, reload=True)