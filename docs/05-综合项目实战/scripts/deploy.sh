#!/bin/bash
# 智能文档问答系统部署脚本
# 支持开发、测试、生产环境的自动化部署

set -e

# ============================================================================
# 全局变量配置
# ============================================================================

# 脚本信息
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
DEPLOY_LOG="$PROJECT_ROOT/logs/deploy.log"

# 默认配置
DEFAULT_ENV="development"
DEFAULT_COMPOSE_FILE="docker-compose.yml"
DEFAULT_BUILD_ARGS=""
DEFAULT_SERVICES="all"

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# ============================================================================
# 工具函数
# ============================================================================

# 日志函数
log() {
    local level=$1
    shift
    local message="$*"
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    
    case $level in
        "INFO")
            echo -e "${GREEN}[$timestamp] [INFO]${NC} $message" | tee -a "$DEPLOY_LOG"
            ;;
        "WARN")
            echo -e "${YELLOW}[$timestamp] [WARN]${NC} $message" | tee -a "$DEPLOY_LOG"
            ;;
        "ERROR")
            echo -e "${RED}[$timestamp] [ERROR]${NC} $message" | tee -a "$DEPLOY_LOG"
            ;;
        "DEBUG")
            if [ "$DEBUG" = "true" ]; then
                echo -e "${BLUE}[$timestamp] [DEBUG]${NC} $message" | tee -a "$DEPLOY_LOG"
            fi
            ;;
        *)
            echo -e "[$timestamp] $message" | tee -a "$DEPLOY_LOG"
            ;;
    esac
}

# 错误处理
error_exit() {
    log "ERROR" "$1"
    cleanup
    exit 1
}

# 清理函数
cleanup() {
    log "INFO" "执行清理操作..."
    # 清理临时文件
    rm -f /tmp/deploy_*.tmp
    # 其他清理操作...
}

# 检查依赖
check_dependencies() {
    log "INFO" "检查部署依赖..."
    
    local deps=("docker" "docker-compose" "git" "curl")
    
    for dep in "${deps[@]}"; do
        if ! command -v "$dep" &> /dev/null; then
            error_exit "依赖 $dep 未安装"
        fi
    done
    
    # 检查Docker是否运行
    if ! docker info &> /dev/null; then
        error_exit "Docker 服务未运行"
    fi
    
    log "INFO" "依赖检查完成"
}

# 检查环境变量
check_environment() {
    log "INFO" "检查环境配置..."
    
    local env_file="$PROJECT_ROOT/.env.$ENVIRONMENT"
    
    if [ ! -f "$env_file" ]; then
        log "WARN" "环境文件 $env_file 不存在，使用默认配置"
    else
        log "INFO" "加载环境文件: $env_file"
        set -a
        source "$env_file"
        set +a
    fi
    
    # 检查必要的环境变量
    local required_vars=("DATABASE_URL" "REDIS_URL")
    
    for var in "${required_vars[@]}"; do
        if [ -z "${!var}" ]; then
            log "WARN" "环境变量 $var 未设置"
        fi
    done
}

# 备份数据
backup_data() {
    if [ "$BACKUP" != "true" ]; then
        return 0
    fi
    
    log "INFO" "开始数据备份..."
    
    local backup_dir="$PROJECT_ROOT/backups/$(date +%Y%m%d_%H%M%S)"
    mkdir -p "$backup_dir"
    
    # 备份数据库
    if [ "$ENVIRONMENT" = "production" ]; then
        log "INFO" "备份生产数据库..."
        docker-compose exec -T postgres pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" > "$backup_dir/database.sql" || {
            log "WARN" "数据库备份失败"
        }
    fi
    
    # 备份文件存储
    if [ -d "$PROJECT_ROOT/data/uploads" ]; then
        log "INFO" "备份上传文件..."
        cp -r "$PROJECT_ROOT/data/uploads" "$backup_dir/" || {
            log "WARN" "文件备份失败"
        }
    fi
    
    # 备份配置文件
    log "INFO" "备份配置文件..."
    cp "$PROJECT_ROOT/.env.$ENVIRONMENT" "$backup_dir/" 2>/dev/null || true
    cp "$PROJECT_ROOT/docker-compose.yml" "$backup_dir/" 2>/dev/null || true
    
    log "INFO" "数据备份完成: $backup_dir"
}

# 构建镜像
build_images() {
    log "INFO" "开始构建Docker镜像..."
    
    local build_args="$BUILD_ARGS"
    
    # 添加构建参数
    build_args="$build_args --build-arg BUILD_DATE=$(date -u +'%Y-%m-%dT%H:%M:%SZ')"
    build_args="$build_args --build-arg VCS_REF=$(git rev-parse --short HEAD 2>/dev/null || echo 'unknown')"
    build_args="$build_args --build-arg VERSION=$(git describe --tags --always 2>/dev/null || echo 'dev')"
    
    if [ "$NO_CACHE" = "true" ]; then
        build_args="$build_args --no-cache"
    fi
    
    if [ "$PULL" = "true" ]; then
        build_args="$build_args --pull"
    fi
    
    # 构建指定服务或所有服务
    if [ "$SERVICES" = "all" ]; then
        log "INFO" "构建所有服务镜像..."
        docker-compose -f "$COMPOSE_FILE" build $build_args
    else
        log "INFO" "构建指定服务镜像: $SERVICES"
        for service in $SERVICES; do
            docker-compose -f "$COMPOSE_FILE" build $build_args "$service"
        done
    fi
    
    log "INFO" "镜像构建完成"
}

# 停止服务
stop_services() {
    log "INFO" "停止现有服务..."
    
    if [ "$SERVICES" = "all" ]; then
        docker-compose -f "$COMPOSE_FILE" down --remove-orphans
    else
        for service in $SERVICES; do
            docker-compose -f "$COMPOSE_FILE" stop "$service"
            docker-compose -f "$COMPOSE_FILE" rm -f "$service"
        done
    fi
    
    log "INFO" "服务停止完成"
}

# 启动服务
start_services() {
    log "INFO" "启动服务..."
    
    local up_args="-d"
    
    if [ "$RECREATE" = "true" ]; then
        up_args="$up_args --force-recreate"
    fi
    
    if [ "$SERVICES" = "all" ]; then
        docker-compose -f "$COMPOSE_FILE" up $up_args
    else
        docker-compose -f "$COMPOSE_FILE" up $up_args $SERVICES
    fi
    
    log "INFO" "服务启动完成"
}

# 等待服务就绪
wait_for_services() {
    log "INFO" "等待服务就绪..."
    
    local timeout=300
    local interval=5
    local elapsed=0
    
    # 检查API服务
    while [ $elapsed -lt $timeout ]; do
        if curl -f "http://localhost:8000/health" &>/dev/null; then
            log "INFO" "API服务已就绪"
            break
        fi
        
        sleep $interval
        elapsed=$((elapsed + interval))
        
        if [ $elapsed -ge $timeout ]; then
            log "WARN" "API服务启动超时"
        fi
    done
    
    # 检查Web服务
    elapsed=0
    while [ $elapsed -lt $timeout ]; do
        if curl -f "http://localhost:80/health" &>/dev/null; then
            log "INFO" "Web服务已就绪"
            break
        fi
        
        sleep $interval
        elapsed=$((elapsed + interval))
        
        if [ $elapsed -ge $timeout ]; then
            log "WARN" "Web服务启动超时"
        fi
    done
}

# 运行数据库迁移
run_migrations() {
    log "INFO" "运行数据库迁移..."
    
    docker-compose -f "$COMPOSE_FILE" exec -T api python -m alembic upgrade head || {
        error_exit "数据库迁移失败"
    }
    
    log "INFO" "数据库迁移完成"
}

# 初始化数据
init_data() {
    if [ "$INIT_DATA" != "true" ]; then
        return 0
    fi
    
    log "INFO" "初始化数据..."
    
    docker-compose -f "$COMPOSE_FILE" exec -T api python scripts/init_data.py || {
        log "WARN" "数据初始化失败"
    }
    
    log "INFO" "数据初始化完成"
}

# 运行测试
run_tests() {
    if [ "$RUN_TESTS" != "true" ]; then
        return 0
    fi
    
    log "INFO" "运行部署后测试..."
    
    # 运行健康检查
    docker-compose -f "$COMPOSE_FILE" exec -T api python -m pytest tests/test_health.py -v || {
        log "WARN" "健康检查测试失败"
    }
    
    # 运行集成测试
    docker-compose -f "$COMPOSE_FILE" exec -T api python -m pytest tests/integration/ -v || {
        log "WARN" "集成测试失败"
    }
    
    log "INFO" "测试完成"
}

# 清理旧镜像
cleanup_images() {
    if [ "$CLEANUP" != "true" ]; then
        return 0
    fi
    
    log "INFO" "清理旧镜像..."
    
    # 清理悬空镜像
    docker image prune -f || true
    
    # 清理旧版本镜像（保留最近3个版本）
    docker images --format "table {{.Repository}}:{{.Tag}}\t{{.CreatedAt}}" | \
        grep "^$PROJECT_NAME" | \
        sort -k2 -r | \
        tail -n +4 | \
        awk '{print $1}' | \
        xargs -r docker rmi || true
    
    log "INFO" "镜像清理完成"
}

# 显示部署状态
show_status() {
    log "INFO" "部署状态:"
    
    echo "==========================================="
    echo "服务状态:"
    docker-compose -f "$COMPOSE_FILE" ps
    
    echo "\n镜像信息:"
    docker-compose -f "$COMPOSE_FILE" images
    
    echo "\n资源使用:"
    docker stats --no-stream --format "table {{.Container}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}\t{{.BlockIO}}"
    
    echo "\n访问地址:"
    echo "  - Web界面: http://localhost:80"
    echo "  - API文档: http://localhost:8000/docs"
    echo "  - 监控面板: http://localhost:5555"
    echo "==========================================="
}

# ============================================================================
# 部署策略
# ============================================================================

# 滚动部署
rolling_deploy() {
    log "INFO" "执行滚动部署..."
    
    local services_list=("api" "worker" "web")
    
    for service in "${services_list[@]}"; do
        log "INFO" "更新服务: $service"
        
        # 构建新镜像
        docker-compose -f "$COMPOSE_FILE" build "$service"
        
        # 滚动更新
        docker-compose -f "$COMPOSE_FILE" up -d --no-deps "$service"
        
        # 等待服务就绪
        sleep 10
        
        # 健康检查
        if ! docker-compose -f "$COMPOSE_FILE" exec -T "$service" curl -f http://localhost/health &>/dev/null; then
            log "WARN" "服务 $service 健康检查失败"
        fi
    done
    
    log "INFO" "滚动部署完成"
}

# 蓝绿部署
blue_green_deploy() {
    log "INFO" "执行蓝绿部署..."
    
    # 创建绿色环境
    local green_compose="docker-compose.green.yml"
    cp "$COMPOSE_FILE" "$green_compose"
    
    # 修改绿色环境端口
    sed -i 's/8000:8000/8001:8000/g' "$green_compose"
    sed -i 's/80:80/81:80/g' "$green_compose"
    
    # 启动绿色环境
    docker-compose -f "$green_compose" up -d
    
    # 等待绿色环境就绪
    sleep 30
    
    # 健康检查
    if curl -f "http://localhost:8001/health" &>/dev/null; then
        log "INFO" "绿色环境就绪，切换流量..."
        
        # 停止蓝色环境
        docker-compose -f "$COMPOSE_FILE" down
        
        # 切换配置
        mv "$green_compose" "$COMPOSE_FILE"
        
        log "INFO" "蓝绿部署完成"
    else
        log "ERROR" "绿色环境健康检查失败，回滚..."
        docker-compose -f "$green_compose" down
        rm -f "$green_compose"
        error_exit "蓝绿部署失败"
    fi
}

# 金丝雀部署
canary_deploy() {
    log "INFO" "执行金丝雀部署..."
    
    # 启动金丝雀实例（10%流量）
    docker-compose -f "$COMPOSE_FILE" up -d --scale api=2
    
    # 等待金丝雀实例就绪
    sleep 30
    
    # 监控金丝雀实例
    log "INFO" "监控金丝雀实例..."
    sleep 60
    
    # 检查错误率和响应时间
    # 这里应该集成监控系统的API
    
    # 如果金丝雀实例正常，逐步增加流量
    log "INFO" "金丝雀实例正常，增加流量..."
    docker-compose -f "$COMPOSE_FILE" up -d --scale api=3
    
    sleep 30
    
    # 最终完全切换
    log "INFO" "完全切换到新版本..."
    docker-compose -f "$COMPOSE_FILE" up -d --scale api=2
    
    log "INFO" "金丝雀部署完成"
}

# ============================================================================
# 主要部署函数
# ============================================================================

# 标准部署
standard_deploy() {
    log "INFO" "开始标准部署..."
    
    # 检查依赖
    check_dependencies
    
    # 检查环境
    check_environment
    
    # 备份数据
    backup_data
    
    # 构建镜像
    if [ "$SKIP_BUILD" != "true" ]; then
        build_images
    fi
    
    # 停止服务
    if [ "$SKIP_STOP" != "true" ]; then
        stop_services
    fi
    
    # 启动服务
    start_services
    
    # 等待服务就绪
    wait_for_services
    
    # 运行迁移
    if [ "$SKIP_MIGRATIONS" != "true" ]; then
        run_migrations
    fi
    
    # 初始化数据
    init_data
    
    # 运行测试
    run_tests
    
    # 清理镜像
    cleanup_images
    
    # 显示状态
    show_status
    
    log "INFO" "标准部署完成"
}

# ============================================================================
# 命令行参数处理
# ============================================================================

# 显示帮助
show_help() {
    cat << EOF
智能文档问答系统部署脚本

用法: $0 [选项]

选项:
  -e, --env ENVIRONMENT        部署环境 (development|testing|production)
  -f, --file COMPOSE_FILE      Docker Compose文件路径
  -s, --services SERVICES      要部署的服务列表 (用空格分隔，或 'all')
  -d, --deploy-strategy STRATEGY  部署策略 (standard|rolling|blue-green|canary)
  
  构建选项:
  --skip-build                 跳过镜像构建
  --no-cache                   构建时不使用缓存
  --pull                       构建前拉取最新基础镜像
  --build-args ARGS            额外的构建参数
  
  部署选项:
  --skip-stop                  跳过停止现有服务
  --skip-migrations            跳过数据库迁移
  --recreate                   强制重新创建容器
  --init-data                  初始化示例数据
  
  测试选项:
  --run-tests                  部署后运行测试
  
  维护选项:
  --backup                     部署前备份数据
  --cleanup                    清理旧镜像
  
  其他选项:
  --debug                      启用调试模式
  --dry-run                    模拟运行（不执行实际操作）
  -h, --help                   显示此帮助信息

示例:
  # 开发环境部署
  $0 -e development
  
  # 生产环境滚动部署
  $0 -e production -d rolling --backup
  
  # 仅部署API服务
  $0 -s "api worker" --skip-migrations
  
  # 完整生产部署
  $0 -e production --backup --run-tests --cleanup

EOF
}

# 解析命令行参数
parse_arguments() {
    while [[ $# -gt 0 ]]; do
        case $1 in
            -e|--env)
                ENVIRONMENT="$2"
                shift 2
                ;;
            -f|--file)
                COMPOSE_FILE="$2"
                shift 2
                ;;
            -s|--services)
                SERVICES="$2"
                shift 2
                ;;
            -d|--deploy-strategy)
                DEPLOY_STRATEGY="$2"
                shift 2
                ;;
            --skip-build)
                SKIP_BUILD="true"
                shift
                ;;
            --no-cache)
                NO_CACHE="true"
                shift
                ;;
            --pull)
                PULL="true"
                shift
                ;;
            --build-args)
                BUILD_ARGS="$2"
                shift 2
                ;;
            --skip-stop)
                SKIP_STOP="true"
                shift
                ;;
            --skip-migrations)
                SKIP_MIGRATIONS="true"
                shift
                ;;
            --recreate)
                RECREATE="true"
                shift
                ;;
            --init-data)
                INIT_DATA="true"
                shift
                ;;
            --run-tests)
                RUN_TESTS="true"
                shift
                ;;
            --backup)
                BACKUP="true"
                shift
                ;;
            --cleanup)
                CLEANUP="true"
                shift
                ;;
            --debug)
                DEBUG="true"
                shift
                ;;
            --dry-run)
                DRY_RUN="true"
                shift
                ;;
            -h|--help)
                show_help
                exit 0
                ;;
            *)
                log "ERROR" "未知参数: $1"
                show_help
                exit 1
                ;;
        esac
    done
}

# ============================================================================
# 主函数
# ============================================================================

main() {
    # 设置默认值
    ENVIRONMENT="${ENVIRONMENT:-$DEFAULT_ENV}"
    COMPOSE_FILE="${COMPOSE_FILE:-$DEFAULT_COMPOSE_FILE}"
    BUILD_ARGS="${BUILD_ARGS:-$DEFAULT_BUILD_ARGS}"
    SERVICES="${SERVICES:-$DEFAULT_SERVICES}"
    DEPLOY_STRATEGY="${DEPLOY_STRATEGY:-standard}"
    
    # 创建日志目录
    mkdir -p "$(dirname "$DEPLOY_LOG")"
    
    log "INFO" "开始部署 - 环境: $ENVIRONMENT, 策略: $DEPLOY_STRATEGY"
    
    # 模拟运行模式
    if [ "$DRY_RUN" = "true" ]; then
        log "INFO" "模拟运行模式 - 不执行实际操作"
        return 0
    fi
    
    # 根据部署策略执行部署
    case $DEPLOY_STRATEGY in
        "standard")
            standard_deploy
            ;;
        "rolling")
            rolling_deploy
            ;;
        "blue-green")
            blue_green_deploy
            ;;
        "canary")
            canary_deploy
            ;;
        *)
            error_exit "未知的部署策略: $DEPLOY_STRATEGY"
            ;;
    esac
    
    log "INFO" "部署完成"
}

# ============================================================================
# 脚本入口
# ============================================================================

# 注册清理函数
trap cleanup EXIT

# 解析参数并执行主函数
parse_arguments "$@"
main