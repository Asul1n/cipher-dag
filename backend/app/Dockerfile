# 使用轻量的 Python 镜像
FROM python:3.10-slim

# 设置工作目录
WORKDIR /backend

# 安装依赖（利用缓存机制）
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 将代码复制到镜像中
# 注意：在 docker-compose 中，由于 context 是根目录，
# 这里的源路径会根据你 compose 的配置而定
COPY ./app /backend/app

# 设置环境变量，确保能找到 app 模块
ENV PYTHONPATH=/backend

# 暴露 FastAPI 默认端口
EXPOSE 8000

# 启动命令
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]