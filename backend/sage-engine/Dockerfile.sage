FROM sagemath/sagemath:10.3

USER root

# 安装系统级依赖（针对计算 Worker）
RUN apt-get update && apt-get install -y \
    python3-pip \
    && rm -rf /var/lib/apt/lists/*

# 安装开发必备工具
RUN apt-get update && apt-get install -y \
    git \
    procps \
    && rm -rf /var/lib/apt/lists/*

# 使用 sage 的 pip 安装业务依赖
# 注意：一定要用 'sage -pip' 才能装进 Sage 虚拟环境
RUN sage -pip install --no-cache-dir \
    redis \
    pydantic \
    celery

WORKDIR /app

COPY . /app/compute-engine

# 修复权限，允许 sage 用户运行
RUN chown -R sage:sage /app

USER sage

ENV PYTHONPATH="/app/sage-engine:${PYTHONPATH}"

CMD ["sage", "python3", "/app/sage-engine/worker.py"]