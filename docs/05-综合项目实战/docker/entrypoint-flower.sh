#!/bin/bash
# Flower监控服务启动脚本
# 智能文档问答系统 - Celery监控界面容器启动配置

set -e

# ============================================================================
# 环境变量配置
# ============================================================================

# 设置默认环境变量
export PYTHONPATH="${PYTHONPATH:-/app}"
export LOG_LEVEL="${LOG_LEVEL:-info}"
export FLOWER_PORT="${FLOWER_PORT:-5555}"
export FLOWER_ADDRESS="${FLOWER_ADDRESS:-0.0.0.0}"
export FLOWER_URL_PREFIX="${FLOWER_URL_PREFIX:-}"
export FLOWER_BASIC_AUTH="${FLOWER_BASIC_AUTH:-}"
export FLOWER_MAX_WORKERS="${FLOWER_MAX_WORKERS:-5000}"
export FLOWER_MAX_TASKS="${FLOWER_MAX_TASKS:-10000}"
export FLOWER_TASK_COLUMNS="${FLOWER_TASK_COLUMNS:-name,uuid,state,args,kwargs,result,received,started,runtime,worker}"

# Redis配置
export REDIS_HOST="${REDIS_HOST:-redis}"
export REDIS_PORT="${REDIS_PORT:-6379}"
export REDIS_DB="${REDIS_DB:-0}"

# Celery配置
export CELERY_BROKER_URL="redis://${REDIS_HOST}:${REDIS_PORT}/${REDIS_DB}"
export CELERY_RESULT_BACKEND="redis://${REDIS_HOST}:${REDIS_PORT}/${REDIS_DB}"

# 持久化配置
export FLOWER_PERSISTENT="${FLOWER_PERSISTENT:-true}"
export FLOWER_DB="${FLOWER_DB:-/app/data/flower.db}"
export FLOWER_STATE_SAVE_INTERVAL="${FLOWER_STATE_SAVE_INTERVAL:-10000}"

# ============================================================================
# 工具函数
# ============================================================================

# 日志函数
log() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] [FLOWER] $1"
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
    # Flower可以在没有worker的情况下启动
    print('警告: 没有活跃的worker，但Flower仍可启动')
" || log "WARNING: Celery配置检查失败，但Flower仍可启动"
}

# 初始化Flower数据库
init_flower_db() {
    if [ "$FLOWER_PERSISTENT" = "true" ]; then
        log "初始化Flower数据库..."
        
        # 创建数据库目录
        mkdir -p "$(dirname "$FLOWER_DB")"
        
        # 如果数据库文件不存在，创建它
        if [ ! -f "$FLOWER_DB" ]; then
            touch "$FLOWER_DB"
            log "创建Flower数据库文件: $FLOWER_DB"
        else
            log "使用现有Flower数据库文件: $FLOWER_DB"
        fi
    fi
}

# 健康检查
health_check() {
    log "执行健康检查..."
    
    for i in $(seq 1 30); do
        if curl -f "http://localhost:$FLOWER_PORT/api/workers" >/dev/null 2>&1; then
            log "Flower健康检查通过"
            return 0
        fi
        sleep 2
    done
    
    log "WARNING: Flower健康检查超时"
    return 1
}

# ============================================================================
# 主启动流程
# ============================================================================

main() {
    log "开始启动 Flower 监控服务..."
    
    # 等待依赖服务
    wait_for_service "$REDIS_HOST" "$REDIS_PORT" "Redis" 30
    
    # 检查服务连接
    check_redis
    check_celery
    
    # 初始化Flower数据库
    init_flower_db
    
    # 创建必要目录
    mkdir -p logs data
    
    log "Flower启动配置:"
    log "  - 端口: $FLOWER_PORT"
    log "  - 地址: $FLOWER_ADDRESS"
    log "  - 日志级别: $LOG_LEVEL"
    log "  - 最大Worker数: $FLOWER_MAX_WORKERS"
    log "  - 最大任务数: $FLOWER_MAX_TASKS"
    log "  - 持久化: $FLOWER_PERSISTENT"
    
    if [ "$FLOWER_PERSISTENT" = "true" ]; then
        log "  - 数据库文件: $FLOWER_DB"
        log "  - 状态保存间隔: $FLOWER_STATE_SAVE_INTERVAL"
    fi
    
    if [ ! -z "$FLOWER_URL_PREFIX" ]; then
        log "  - URL前缀: $FLOWER_URL_PREFIX"
    fi
    
    if [ ! -z "$FLOWER_BASIC_AUTH" ]; then
        log "  - 基础认证: 已启用"
    fi
    
    # 构建Flower命令参数
    FLOWER_ARGS=(
        "-A" "src.core.celery_app"
        "flower"
        "--address=$FLOWER_ADDRESS"
        "--port=$FLOWER_PORT"
        "--logging=$LOG_LEVEL"
        "--max_workers=$FLOWER_MAX_WORKERS"
        "--max_tasks=$FLOWER_MAX_TASKS"
        "--task_columns=$FLOWER_TASK_COLUMNS"
    )
    
    # 添加可选参数
    if [ "$FLOWER_PERSISTENT" = "true" ]; then
        FLOWER_ARGS+=("--persistent=True")
        FLOWER_ARGS+=("--db=$FLOWER_DB")
        FLOWER_ARGS+=("--state_save_interval=$FLOWER_STATE_SAVE_INTERVAL")
    fi
    
    if [ ! -z "$FLOWER_URL_PREFIX" ]; then
        FLOWER_ARGS+=("--url_prefix=$FLOWER_URL_PREFIX")
    fi
    
    if [ ! -z "$FLOWER_BASIC_AUTH" ]; then
        FLOWER_ARGS+=("--basic_auth=$FLOWER_BASIC_AUTH")
    fi
    
    # 添加开发模式特定配置
    if [ "$NODE_ENV" = "development" ] || [ "$ENVIRONMENT" = "development" ]; then
        log "以开发模式启动Flower..."
        FLOWER_ARGS+=("--debug=True")
    else
        log "以生产模式启动Flower..."
    fi
    
    log "执行命令: poetry run celery ${FLOWER_ARGS[*]}"
    
    # 启动Flower
    exec poetry run celery "${FLOWER_ARGS[@]}"
}

# ============================================================================
# 信号处理
# ============================================================================

# 优雅关闭处理
shutdown() {
    log "接收到关闭信号，正在优雅关闭Flower..."
    
    # 如果有子进程，发送TERM信号
    if [ ! -z "$child_pid" ]; then
        log "发送TERM信号给Flower进程..."
        kill -TERM "$child_pid" 2>/dev/null || true
        
        # 等待一段时间让Flower优雅关闭
        sleep 5
        
        # 如果还没关闭，强制杀死
        if kill -0 "$child_pid" 2>/dev/null; then
            log "强制关闭Flower进程..."
            kill -KILL "$child_pid" 2>/dev/null || true
        fi
        
        wait "$child_pid" 2>/dev/null || true
    fi
    
    log "Flower 服务已关闭"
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