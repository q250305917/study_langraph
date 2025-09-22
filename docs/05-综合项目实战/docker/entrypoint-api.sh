#!/bin/bash
# API服务启动脚本
# 智能文档问答系统 - API服务容器启动配置

set -e

# ============================================================================
# 环境变量配置
# ============================================================================

# 设置默认环境变量
export PYTHONPATH="${PYTHONPATH:-/app}"
export LOG_LEVEL="${LOG_LEVEL:-info}"
export WORKERS="${WORKERS:-4}"
export MAX_WORKERS="${MAX_WORKERS:-8}"
export WORKER_CLASS="${WORKER_CLASS:-uvicorn.workers.UvicornWorker}"
export TIMEOUT="${TIMEOUT:-120}"
export KEEPALIVE="${KEEPALIVE:-5}"
export MAX_REQUESTS="${MAX_REQUESTS:-1000}"
export MAX_REQUESTS_JITTER="${MAX_REQUESTS_JITTER:-100}"
export PRELOAD="${PRELOAD:-true}"

# 数据库配置
export DB_HOST="${DB_HOST:-postgres}"
export DB_PORT="${DB_PORT:-5432}"
export DB_NAME="${DB_NAME:-intelligent_qa}"
export DB_USER="${DB_USER:-postgres}"
export DB_PASSWORD="${DB_PASSWORD:-postgres123}"

# Redis配置
export REDIS_HOST="${REDIS_HOST:-redis}"
export REDIS_PORT="${REDIS_PORT:-6379}"
export REDIS_DB="${REDIS_DB:-0}"

# 向量数据库配置
export QDRANT_HOST="${QDRANT_HOST:-qdrant}"
export QDRANT_PORT="${QDRANT_PORT:-6333}"

# ============================================================================
# 工具函数
# ============================================================================

# 日志函数
log() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] [API] $1"
}

# 错误处理函数
error_exit() {
    log "ERROR: $1"
    exit 1
}

# 等待服务函数
wait_for_service() {
    local host=$1
    local port=$2
    local service_name=$3
    local timeout=${4:-60}
    
    log "等待 $service_name 服务启动 ($host:$port)..."
    
    for i in $(seq 1 $timeout); do
        if nc -z "$host" "$port" 2>/dev/null; then
            log "$service_name 服务已就绪"
            return 0
        fi
        sleep 1
    done
    
    error_exit "$service_name 服务启动超时"
}

# 检查数据库连接
check_database() {
    log "检查数据库连接..."
    
    python -c "
import asyncio
import asyncpg
import sys

async def check_db():
    try:
        conn = await asyncpg.connect(
            host='$DB_HOST',
            port=$DB_PORT,
            database='$DB_NAME',
            user='$DB_USER',
            password='$DB_PASSWORD'
        )
        await conn.close()
        print('数据库连接成功')
        return True
    except Exception as e:
        print(f'数据库连接失败: {e}')
        return False

if not asyncio.run(check_db()):
    sys.exit(1)
" || error_exit "数据库连接检查失败"
}

# 运行数据库迁移
run_migrations() {
    log "运行数据库迁移..."
    
    # 检查是否需要初始化Alembic
    if [ ! -d "alembic/versions" ] || [ -z "$(ls -A alembic/versions)" ]; then
        log "初始化数据库迁移..."
        poetry run alembic revision --autogenerate -m "Initial migration"
    fi
    
    # 运行迁移
    poetry run alembic upgrade head || error_exit "数据库迁移失败"
    log "数据库迁移完成"
}

# 初始化数据
init_data() {
    log "初始化系统数据..."
    
    python -c "
import asyncio
from src.core.database import get_database
from src.services.init_service import InitService

async def init():
    async with get_database() as db:
        init_service = InitService(db)
        await init_service.init_system_data()
        print('系统数据初始化完成')

asyncio.run(init())
" || log "WARNING: 系统数据初始化失败，可能已经初始化过"
}

# 健康检查
health_check() {
    log "执行健康检查..."
    
    # 检查应用是否启动
    for i in $(seq 1 30); do
        if curl -f http://localhost:8000/health >/dev/null 2>&1; then
            log "应用健康检查通过"
            return 0
        fi
        sleep 2
    done
    
    log "WARNING: 应用健康检查超时"
    return 1
}

# ============================================================================
# 主启动流程
# ============================================================================

main() {
    log "开始启动 API 服务..."
    
    # 等待依赖服务
    wait_for_service "$DB_HOST" "$DB_PORT" "PostgreSQL" 60
    wait_for_service "$REDIS_HOST" "$REDIS_PORT" "Redis" 30
    wait_for_service "$QDRANT_HOST" "$QDRANT_PORT" "Qdrant" 30
    
    # 检查数据库连接
    check_database
    
    # 运行数据库迁移
    run_migrations
    
    # 初始化系统数据
    init_data
    
    # 创建必要目录
    mkdir -p logs data/uploads data/exports reports
    
    log "启动配置:"
    log "  - Workers: $WORKERS"
    log "  - Worker Class: $WORKER_CLASS"
    log "  - Timeout: $TIMEOUT"
    log "  - Log Level: $LOG_LEVEL"
    log "  - Max Requests: $MAX_REQUESTS"
    
    # 根据环境选择启动方式
    if [ "$NODE_ENV" = "development" ] || [ "$ENVIRONMENT" = "development" ]; then
        log "以开发模式启动..."
        exec poetry run uvicorn src.main:app \
            --host 0.0.0.0 \
            --port 8000 \
            --reload \
            --log-level "$LOG_LEVEL"
    else
        log "以生产模式启动..."
        exec poetry run gunicorn src.main:app \
            --bind 0.0.0.0:8000 \
            --workers "$WORKERS" \
            --worker-class "$WORKER_CLASS" \
            --timeout "$TIMEOUT" \
            --keepalive "$KEEPALIVE" \
            --max-requests "$MAX_REQUESTS" \
            --max-requests-jitter "$MAX_REQUESTS_JITTER" \
            --preload="$PRELOAD" \
            --log-level "$LOG_LEVEL" \
            --access-logfile - \
            --error-logfile - \
            --capture-output
    fi
}

# ============================================================================
# 信号处理
# ============================================================================

# 优雅关闭处理
shutdown() {
    log "接收到关闭信号，正在优雅关闭..."
    
    # 如果有子进程，发送TERM信号
    if [ ! -z "$child_pid" ]; then
        kill -TERM "$child_pid" 2>/dev/null || true
        wait "$child_pid"
    fi
    
    log "API 服务已关闭"
    exit 0
}

# 注册信号处理器
trap shutdown SIGTERM SIGINT

# ============================================================================
# 脚本执行
# ============================================================================

# 检查必要工具
command -v nc >/dev/null 2>&1 || error_exit "netcat 未安装"
command -v curl >/dev/null 2>&1 || error_exit "curl 未安装"
command -v poetry >/dev/null 2>&1 || error_exit "poetry 未安装"

# 执行主函数
main "$@" &
child_pid=$!
wait "$child_pid"