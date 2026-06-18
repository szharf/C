# ===== Stage 1: Builder 安装依赖 =====
FROM python:3.10-slim AS builder

# 设置工作目录
WORKDIR /build

# 切换 apt 源为清华 TUNA 镜像（国内加速）
RUN sed -i 's|deb.debian.org|mirrors.tuna.tsinghua.edu.cn|g' /etc/apt/sources.list.d/debian.sources 2>/dev/null || \
    sed -i 's|deb.debian.org|mirrors.tuna.tsinghua.edu.cn|g' /etc/apt/sources.list

# 安装系统编译依赖（asyncpg、bcrypt、cryptography 等需要）
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    g++ \
    libpq-dev \
    libffi-dev \
    libssl-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 升级 pip
RUN python -m pip install --no-cache-dir --upgrade pip wheel setuptools -i https://pypi.tuna.tsinghua.edu.cn/simple

# 先复制 requirements.txt 单独装依赖（利用 Docker 缓存）
COPY requirements.txt .

# 安装 Python 依赖到指定目录（使用清华 PyPI 镜像加速）
RUN pip wheel --no-cache-dir --wheel-dir=/wheels -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple


# ===== Stage 2: Runtime 运行时镜像 =====
FROM python:3.10-slim AS runtime

# 容器元数据
LABEL maintainer="BankAgent Engine Team" \
      version="1.0.0" \
      description="C01 智能审单专家智能体 - Docker 镜像"

# 设置环境变量
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    TZ=Asia/Shanghai \
    PORT=8000 \
    HOST=0.0.0.0

# 切换 apt 源为清华 TUNA 镜像（国内加速）
RUN sed -i 's|deb.debian.org|mirrors.tuna.tsinghua.edu.cn|g' /etc/apt/sources.list.d/debian.sources 2>/dev/null || \
    sed -i 's|deb.debian.org|mirrors.tuna.tsinghua.edu.cn|g' /etc/apt/sources.list

# 安装运行时需要的系统依赖
# 注意：libgl1-mesa-glx 在 Debian Trixie 中已被移除，libgl1 已包含其功能
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    libgomp1 \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxrender1 \
    libxext6 \
    fonts-noto-cjk \
    tini \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# 创建非 root 用户
RUN groupadd -r appuser && useradd -r -g appuser -u 1000 appuser

# 设置工作目录
WORKDIR /app

# 从 builder 阶段拷贝已编译的 wheel
COPY --from=builder /wheels /wheels
COPY requirements.txt .

# 安装 Python 依赖（仅从本地 wheels 安装，加快速度且避免网络问题）
RUN pip install --no-cache-dir --no-index --find-links=/wheels -r requirements.txt \
    && rm -rf /wheels

# 复制应用代码
COPY app/ /app/app/
COPY test_data/ /app/test_data/
COPY test_c01_workflow.py test_operators.py test_ocr.py test_multimodal_ocr.py test_zhipu_ocr.py test_json_parse.py test_regex_debug.py verify_fix.py check_graph.py create_test_image.py ./
COPY pyproject.toml ./

# 创建运行时所需目录
# v1.1.0：PaddleX 不再需要（移除 ~/.paddlex/temp）
RUN mkdir -p /app/logs /app/ocr_results /app/reports /app/uploads \
    && mkdir -p /home/appuser/.cache \
    && chown -R appuser:appuser /app /home/appuser

# 复制并设置入口脚本
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

# 切换到非 root 用户
USER appuser

# 暴露端口
EXPOSE 8000

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -fsS http://localhost:8000/health || exit 1

# 使用 tini 作为 PID 1，正确处理信号和僵尸进程
ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/docker-entrypoint.sh"]

# 启动命令
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
