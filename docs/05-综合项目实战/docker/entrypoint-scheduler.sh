#!/bin/bash
# Scheduler服务启动脚本
# 智能文档问答系统 - 任务调度器容器启动配置

set -e

# ============================================================================
# 环境变量配置
# ============================================================================

# 设置默认环境变量
export PYTHONPATH="${PYTHONPATH:-/app}"
export LOG_LEVEL="${LOG_LEVEL:-info}"
export SCHEDULER_PRECISION="${SCHEDULER_PRECISION:-1.0}"
export MAX_INTERVAL="${MAX_INTERVAL:-300}"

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

# Celery配置
export CELERY_BROKER_URL="redis://${REDIS_HOST}:${REDIS_PORT}/${REDIS_DB}"
export CELERY_RESULT_BACKEND="redis://${REDIS_HOST}:${REDIS_PORT}/${REDIS_DB}"

# ============================================================================
# 工具函数
# ============================================================================

# 日志函数
log() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] [SCHEDULER] $1"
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
    # 调度器可以在没有worker的情况下启动
    print('警告: 没有活跃的worker，但调度器仍可启动')
" || log "WARNING: Celery配置检查失败，但调度器仍可启动"
}

# 初始化定时任务
init_periodic_tasks() {
    log "初始化定时任务..."
    
    python -c "
from src.core.celery_app import celery_app
from src.tasks.periodic_tasks import setup_periodic_tasks

try:
    setup_periodic_tasks()
    print('定时任务初始化完成')
except Exception as e:
    print(f'定时任务初始化失败: {e}')
" || log "WARNING: 定时任务初始化失败"
}

# 健康检查
health_check() {
    log "执行健康检查..."
    
    python -c "
from src.core.celery_app import celery_app
import sys

try:
    # 检查调度器状态
    inspect = celery_app.control.inspect()
    scheduled = inspect.scheduled()
    print(f'调度器健康检查通过，当前调度任务数: {len(scheduled) if scheduled else 0}')
except Exception as e:
    print(f'调度器健康检查失败: {e}')
    sys.exit(1)
" || return 1
}

# ============================================================================
# 主启动流程
# ============================================================================

main() {
    log "开始启动 Scheduler 服务..."
    
    # 等待依赖服务
    wait_for_service "$REDIS_HOST" "$REDIS_PORT" "Redis" 30
    
    # 检查服务连接
    check_redis
    check_celery
    
    # 初始化定时任务
    init_periodic_tasks
    
    # 创建必要目录
    mkdir -p logs celery
    
    log "Scheduler启动配置:"
    log "  - 日志级别: $LOG_LEVEL"
    log "  - 调度精度: $SCHEDULER_PRECISION 秒"
    log "  - 最大间隔: $MAX_INTERVAL 秒"
    
    # 构建Celery Beat命令参数
    CELERY_BEAT_ARGS=(
        "-A" "src.core.celery_app"
        "beat"
        "--loglevel=$LOG_LEVEL"
        "--schedule=/app/celery/celerybeat-schedule"
        "--pidfile=/app/celery/celerybeat.pid"
        "--max-interval=$MAX_INTERVAL"
    )
    
    # 添加调度精度参数
    if [ "$SCHEDULER_PRECISION" != "1.0" ]; then
        CELERY_BEAT_ARGS+=("--schedule-filename=/app/celery/celerybeat-schedule")
    fi
    
    log "执行命令: poetry run celery ${CELERY_BEAT_ARGS[*]}"
    
    # 启动Celery Beat
    exec poetry run celery "${CELERY_BEAT_ARGS[@]}"
}

# ============================================================================
# 信号处理
# ============================================================================

# 优雅关闭处理
shutdown() {
    log "接收到关闭信号，正在优雅关闭Scheduler..."
    
    # 如果有子进程，发送TERM信号
    if [ ! -z "$child_pid" ]; then
        log "发送TERM信号给Scheduler进程..."
        kill -TERM "$child_pid" 2>/dev/null || true
        
        # 等待一段时间让Scheduler优雅关闭
        sleep 5
        
        # 如果还没关闭，强制杀死
        if kill -0 "$child_pid" 2>/dev/null; then
            log "强制关闭Scheduler进程..."
            kill -KILL "$child_pid" 2>/dev/null || true
        fi
        
        wait "$child_pid" 2>/dev/null || true
    fi
    
    # 清理PID文件
    rm -f /app/celery/celerybeat.pid
    
    log "Scheduler 服务已关闭"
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

# 清理旧的PID文件
rm -f /app/celery/celerybeat.pid

# 执行主函数
main "$@" &
child_pid=$!
wait "$child_pid"