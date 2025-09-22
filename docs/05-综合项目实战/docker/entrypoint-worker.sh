#!/bin/bash
# Worker服务启动脚本
# 智能文档问答系统 - 后台任务工作器容器启动配置

set -e

# ============================================================================
# 环境变量配置
# ============================================================================

# 设置默认环境变量
export PYTHONPATH="${PYTHONPATH:-/app}"
export LOG_LEVEL="${LOG_LEVEL:-info}"
export CONCURRENCY="${CONCURRENCY:-4}"
export MAX_TASKS_PER_CHILD="${MAX_TASKS_PER_CHILD:-1000}"
export WORKER_PREFETCH_MULTIPLIER="${WORKER_PREFETCH_MULTIPLIER:-4}"
export TASK_SOFT_TIME_LIMIT="${TASK_SOFT_TIME_LIMIT:-300}"
export TASK_TIME_LIMIT="${TASK_TIME_LIMIT:-600}"
export WORKER_DISABLE_RATE_LIMITS="${WORKER_DISABLE_RATE_LIMITS:-false}"
export WORKER_POOL="${WORKER_POOL:-prefork}"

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

# Celery配置
export CELERY_BROKER_URL="redis://${REDIS_HOST}:${REDIS_PORT}/${REDIS_DB}"
export CELERY_RESULT_BACKEND="redis://${REDIS_HOST}:${REDIS_PORT}/${REDIS_DB}"

# 队列配置
export QUEUES="${QUEUES:-default,document_processing,ai_tasks,notifications,cleanup}"

# ============================================================================
# 工具函数
# ============================================================================

# 日志函数
log() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] [WORKER] $1"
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

# 检查Redis连接
check_redis() {
    log "检查Redis连接..."
    
    python -c "
import redis
import sys

try:
    r = redis.Redis(host='$REDIS_HOST', port=$REDIS_PORT, db=$REDIS_DB)
    r.ping()
    print('Redis连接成功')
except Exception as e:
    print(f'Redis连接失败: {e}')
    sys.exit(1)
" || error_exit "Redis连接检查失败"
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

# 检查Celery配置
check_celery() {
    log "检查Celery配置..."
    
    python -c "
from src.core.celery_app import celery_app
import sys

try:
    # 检查broker连接
    celery_app.control.inspect().ping()
    print('Celery配置检查成功')
except Exception as e:
    print(f'Celery配置检查失败: {e}')
    sys.exit(1)
" || error_exit "Celery配置检查失败"
}

# 清理过期任务
cleanup_tasks() {
    log "清理过期任务..."
    
    python -c "
from src.core.celery_app import celery_app
from celery import current_app

try:
    # 清理过期的任务结果
    current_app.backend.cleanup()
    print('任务清理完成')
except Exception as e:
    print(f'任务清理失败: {e}')
" || log "WARNING: 任务清理失败"
}

# 健康检查
health_check() {
    log "执行健康检查..."
    
    python -c "
from src.core.celery_app import celery_app
import sys

try:
    # 检查worker状态
    inspect = celery_app.control.inspect()
    stats = inspect.stats()
    if stats:
        print('Worker健康检查通过')
    else:
        print('Worker健康检查失败: 无活跃worker')
        sys.exit(1)
except Exception as e:
    print(f'Worker健康检查失败: {e}')
    sys.exit(1)
" || return 1
}

# ============================================================================
# 主启动流程
# ============================================================================

main() {
    log "开始启动 Worker 服务..."
    
    # 等待依赖服务
    wait_for_service "$DB_HOST" "$DB_PORT" "PostgreSQL" 60
    wait_for_service "$REDIS_HOST" "$REDIS_PORT" "Redis" 30
    wait_for_service "$QDRANT_HOST" "$QDRANT_PORT" "Qdrant" 30
    
    # 检查服务连接
    check_database
    check_redis
    check_celery
    
    # 清理过期任务
    cleanup_tasks
    
    # 创建必要目录
    mkdir -p logs data/temp data/processing celery
    
    log "Worker启动配置:"
    log "  - 并发数: $CONCURRENCY"
    log "  - 工作池: $WORKER_POOL"
    log "  - 队列: $QUEUES"
    log "  - 日志级别: $LOG_LEVEL"
    log "  - 每个子进程最大任务数: $MAX_TASKS_PER_CHILD"
    log "  - 预取倍数: $WORKER_PREFETCH_MULTIPLIER"
    log "  - 任务软时间限制: $TASK_SOFT_TIME_LIMIT 秒"
    log "  - 任务硬时间限制: $TASK_TIME_LIMIT 秒"
    
    # 构建Celery命令参数
    CELERY_ARGS=(
        "-A" "src.core.celery_app"
        "worker"
        "--loglevel=$LOG_LEVEL"
        "--concurrency=$CONCURRENCY"
        "--pool=$WORKER_POOL"
        "--queues=$QUEUES"
        "--max-tasks-per-child=$MAX_TASKS_PER_CHILD"
        "--prefetch-multiplier=$WORKER_PREFETCH_MULTIPLIER"
        "--task-soft-time-limit=$TASK_SOFT_TIME_LIMIT"
        "--task-time-limit=$TASK_TIME_LIMIT"
        "--without-gossip"
        "--without-mingle"
        "--without-heartbeat"
    )
    
    # 添加可选参数
    if [ "$WORKER_DISABLE_RATE_LIMITS" = "true" ]; then
        CELERY_ARGS+=("--disable-rate-limits")
    fi
    
    # 根据环境选择启动方式
    if [ "$NODE_ENV" = "development" ] || [ "$ENVIRONMENT" = "development" ]; then
        log "以开发模式启动Worker..."
        CELERY_ARGS+=("--autoscale=8,2")
    else
        log "以生产模式启动Worker..."
    fi
    
    log "执行命令: poetry run celery ${CELERY_ARGS[*]}"
    
    # 启动Celery Worker
    exec poetry run celery "${CELERY_ARGS[@]}"
}

# ============================================================================
# 信号处理
# ============================================================================

# 优雅关闭处理
shutdown() {
    log "接收到关闭信号，正在优雅关闭Worker..."
    
    # 如果有子进程，发送TERM信号
    if [ ! -z "$child_pid" ]; then
        log "发送TERM信号给Worker进程..."
        kill -TERM "$child_pid" 2>/dev/null || true
        
        # 等待一段时间让Worker优雅关闭
        sleep 10
        
        # 如果还没关闭，强制杀死
        if kill -0 "$child_pid" 2>/dev/null; then
            log "强制关闭Worker进程..."
            kill -KILL "$child_pid" 2>/dev/null || true
        fi
        
        wait "$child_pid" 2>/dev/null || true
    fi
    
    log "Worker 服务已关闭"
    exit 0
}

# 注册信号处理器
trap shutdown SIGTERM SIGINT

# ============================================================================
# 脚本执行
# ============================================================================

# 检查必要工具
command -v nc >/dev/null 2>&1 || error_exit "netcat 未安装"
command -v poetry >/dev/null 2>&1 || error_exit "poetry 未安装"

# 执行主函数
main "$@" &
child_pid=$!
wait "$child_pid"