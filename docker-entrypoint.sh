#!/bin/sh
# Docker 容器入口脚本
# 等待依赖服务就绪，然后启动应用

set -e

echo "=========================================="
echo "  C01 智能审单专家智能体 - 启动中..."
echo "=========================================="

# 打印环境信息
echo "[INFO] 当前环境: ${ENVIRONMENT:-production}"
echo "[INFO] 调试模式: ${DEBUG:-false}"
echo "[INFO] 监听端口: ${PORT:-8000}"
echo "[INFO] Python 版本: $(python --version 2>&1)"
echo "[INFO] 工作目录: $(pwd)"
echo "[INFO] 当前用户: $(whoami)"

# ===== 1. 等待 PostgreSQL 就绪 =====
if [ -n "$DATABASE_URL" ]; then
    echo "[INFO] 等待 PostgreSQL 数据库就绪..."

    # 解析 host 和 port
    DB_HOST=$(echo "$DATABASE_URL" | sed -n 's|.*://[^@]*@\([^:]*\):.*|\1|p')
    DB_PORT=$(echo "$DATABASE_URL" | sed -n 's|.*:\([0-9]*\)/.*|\1|p')

    # 兼容默认值
    DB_HOST=${DB_HOST:-postgres}
    DB_PORT=${DB_PORT:-5432}

    echo "[INFO] 数据库地址: ${DB_HOST}:${DB_PORT}"

    # 最多等待 60 秒
    for i in $(seq 1 30); do
        if python -c "
import socket
import sys
try:
    s = socket.create_connection(('${DB_HOST}', ${DB_PORT}), timeout=2)
    s.close()
    sys.exit(0)
except Exception as e:
    sys.exit(1)
" 2>/dev/null; then
            echo "[OK] PostgreSQL 已就绪"
            break
        fi
        echo "[WAIT] 等待数据库... ($i/30)"
        sleep 2
    done
fi

# ===== 2. 等待 Redis 就绪 =====
if [ -n "$REDIS_URL" ]; then
    echo "[INFO] 等待 Redis 缓存就绪..."

    # 解析 host 和 port
    REDIS_HOST=$(echo "$REDIS_URL" | sed -n 's|redis://\([^:]*\):.*|\1|p')
    REDIS_PORT=$(echo "$REDIS_URL" | sed -n 's|redis://[^:]*:\([0-9]*\)/.*|\1|p')

    REDIS_HOST=${REDIS_HOST:-redis}
    REDIS_PORT=${REDIS_PORT:-6379}

    echo "[INFO] Redis 地址: ${REDIS_HOST}:${REDIS_PORT}"

    for i in $(seq 1 15); do
        if python -c "
import socket
import sys
try:
    s = socket.create_connection(('${REDIS_HOST}', ${REDIS_PORT}), timeout=2)
    s.close()
    sys.exit(0)
except Exception:
    sys.exit(1)
" 2>/dev/null; then
            echo "[OK] Redis 已就绪"
            break
        fi
        echo "[WAIT] 等待 Redis... ($i/15)"
        sleep 2
    done
fi

# ===== 3. 创建运行目录 =====
mkdir -p /app/logs /app/ocr_results /app/reports /app/uploads
echo "[OK] 运行目录已就绪"

# ===== 4. 启动应用 =====
echo "=========================================="
echo "  启动应用服务..."
echo "=========================================="

# 将 CMD 透传给 exec
exec "$@"
