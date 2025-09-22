#!/bin/bash
# 智能文档问答系统监控脚本
# 提供系统健康检查、性能监控、日志分析等功能

set -e

# ============================================================================
# 全局变量配置
# ============================================================================

# 脚本信息
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
MONITOR_LOG="$PROJECT_ROOT/logs/monitor.log"
ALERT_LOG="$PROJECT_ROOT/logs/alerts.log"

# 监控配置
CHECK_INTERVAL=30
ALERT_THRESHOLD_CPU=80
ALERT_THRESHOLD_MEMORY=85
ALERT_THRESHOLD_DISK=90
ALERT_THRESHOLD_RESPONSE_TIME=5000
HEALTH_CHECK_TIMEOUT=10
LOG_RETENTION_DAYS=7

# 服务配置
SERVICES=("api" "worker" "web" "postgres" "redis" "elasticsearch")
API_ENDPOINTS=(
    "http://localhost:8000/health"
    "http://localhost:8000/api/v1/health"
    "http://localhost:8000/metrics"
)
WEB_ENDPOINTS=(
    "http://localhost:80/health"
    "http://localhost:80"
)

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
CYAN='\033[0;36m'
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
            echo -e "${GREEN}[$timestamp] [INFO]${NC} $message" | tee -a "$MONITOR_LOG"
            ;;
        "WARN")
            echo -e "${YELLOW}[$timestamp] [WARN]${NC} $message" | tee -a "$MONITOR_LOG"
            ;;
        "ERROR")
            echo -e "${RED}[$timestamp] [ERROR]${NC} $message" | tee -a "$MONITOR_LOG" "$ALERT_LOG"
            ;;
        "CRITICAL")
            echo -e "${RED}[$timestamp] [CRITICAL]${NC} $message" | tee -a "$MONITOR_LOG" "$ALERT_LOG"
            send_alert "CRITICAL" "$message"
            ;;
        "DEBUG")
            if [ "$DEBUG" = "true" ]; then
                echo -e "${BLUE}[$timestamp] [DEBUG]${NC} $message" | tee -a "$MONITOR_LOG"
            fi
            ;;
        *)
            echo -e "[$timestamp] $message" | tee -a "$MONITOR_LOG"
            ;;
    esac
}

# 发送告警
send_alert() {
    local level=$1
    local message=$2
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    
    # 记录告警
    echo "[$timestamp] [$level] $message" >> "$ALERT_LOG"
    
    # 发送邮件告警（如果配置了）
    if [ -n "$ALERT_EMAIL" ]; then
        echo "$message" | mail -s "[$level] 智能文档问答系统告警" "$ALERT_EMAIL" 2>/dev/null || true
    fi
    
    # 发送Webhook告警（如果配置了）
    if [ -n "$ALERT_WEBHOOK" ]; then
        curl -X POST "$ALERT_WEBHOOK" \
            -H "Content-Type: application/json" \
            -d "{\"level\":\"$level\",\"message\":\"$message\",\"timestamp\":\"$timestamp\"}" \
            2>/dev/null || true
    fi
    
    # 发送Slack告警（如果配置了）
    if [ -n "$SLACK_WEBHOOK" ]; then
        local color="danger"
        [ "$level" = "WARN" ] && color="warning"
        [ "$level" = "INFO" ] && color="good"
        
        curl -X POST "$SLACK_WEBHOOK" \
            -H "Content-Type: application/json" \
            -d "{\"attachments\":[{\"color\":\"$color\",\"title\":\"[$level] 系统告警\",\"text\":\"$message\",\"ts\":\"$(date +%s)\"}]}" \
            2>/dev/null || true
    fi
}

# 获取容器状态
get_container_status() {
    local service=$1
    docker-compose ps -q "$service" 2>/dev/null | xargs docker inspect --format='{{.State.Status}}' 2>/dev/null || echo "not_found"
}

# 获取容器资源使用情况
get_container_stats() {
    local service=$1
    local container_id=$(docker-compose ps -q "$service" 2>/dev/null)
    
    if [ -n "$container_id" ]; then
        docker stats --no-stream --format "{{.CPUPerc}},{{.MemUsage}},{{.NetIO}},{{.BlockIO}}" "$container_id" 2>/dev/null
    else
        echo "N/A,N/A,N/A,N/A"
    fi
}

# 检查HTTP端点
check_http_endpoint() {
    local url=$1
    local timeout=${2:-$HEALTH_CHECK_TIMEOUT}
    
    local start_time=$(date +%s%3N)
    local response=$(curl -s -w "%{http_code},%{time_total}" -m "$timeout" "$url" 2>/dev/null || echo "000,999")
    local end_time=$(date +%s%3N)
    
    local http_code=$(echo "$response" | cut -d',' -f1)
    local response_time=$(echo "$response" | cut -d',' -f2)
    local actual_time=$((end_time - start_time))
    
    echo "$http_code,$response_time,$actual_time"
}

# 检查数据库连接
check_database() {
    local result=$(docker-compose exec -T postgres pg_isready -U "${POSTGRES_USER:-postgres}" 2>/dev/null)
    if echo "$result" | grep -q "accepting connections"; then
        echo "healthy"
    else
        echo "unhealthy"
    fi
}

# 检查Redis连接
check_redis() {
    local result=$(docker-compose exec -T redis redis-cli ping 2>/dev/null || echo "FAIL")
    if [ "$result" = "PONG" ]; then
        echo "healthy"
    else
        echo "unhealthy"
    fi
}

# 检查Elasticsearch连接
check_elasticsearch() {
    local result=$(curl -s "http://localhost:9200/_cluster/health" 2>/dev/null | jq -r '.status' 2>/dev/null || echo "unknown")
    echo "$result"
}

# ============================================================================
# 监控功能
# ============================================================================

# 服务健康检查
check_services_health() {
    log "INFO" "开始服务健康检查..."
    
    local all_healthy=true
    
    for service in "${SERVICES[@]}"; do
        local status=$(get_container_status "$service")
        
        case $status in
            "running")
                log "INFO" "服务 $service: 运行中"
                ;;
            "exited")
                log "ERROR" "服务 $service: 已退出"
                all_healthy=false
                ;;
            "restarting")
                log "WARN" "服务 $service: 重启中"
                ;;
            "not_found")
                log "WARN" "服务 $service: 未找到"
                ;;
            *)
                log "WARN" "服务 $service: 状态未知 ($status)"
                ;;
        esac
    done
    
    # 检查数据库
    local db_status=$(check_database)
    if [ "$db_status" = "healthy" ]; then
        log "INFO" "数据库: 健康"
    else
        log "ERROR" "数据库: 不健康"
        all_healthy=false
    fi
    
    # 检查Redis
    local redis_status=$(check_redis)
    if [ "$redis_status" = "healthy" ]; then
        log "INFO" "Redis: 健康"
    else
        log "ERROR" "Redis: 不健康"
        all_healthy=false
    fi
    
    # 检查Elasticsearch
    local es_status=$(check_elasticsearch)
    case $es_status in
        "green")
            log "INFO" "Elasticsearch: 健康 (绿色)"
            ;;
        "yellow")
            log "WARN" "Elasticsearch: 警告 (黄色)"
            ;;
        "red")
            log "ERROR" "Elasticsearch: 错误 (红色)"
            all_healthy=false
            ;;
        *)
            log "WARN" "Elasticsearch: 状态未知 ($es_status)"
            ;;
    esac
    
    if [ "$all_healthy" = "true" ]; then
        log "INFO" "所有服务健康检查通过"
    else
        log "ERROR" "部分服务健康检查失败"
    fi
    
    return $([ "$all_healthy" = "true" ] && echo 0 || echo 1)
}

# HTTP端点检查
check_http_endpoints() {
    log "INFO" "开始HTTP端点检查..."
    
    local all_healthy=true
    
    # 检查API端点
    for endpoint in "${API_ENDPOINTS[@]}"; do
        local result=$(check_http_endpoint "$endpoint")
        local http_code=$(echo "$result" | cut -d',' -f1)
        local response_time=$(echo "$result" | cut -d',' -f3)
        
        if [ "$http_code" = "200" ]; then
            if [ "$response_time" -lt "$ALERT_THRESHOLD_RESPONSE_TIME" ]; then
                log "INFO" "API端点 $endpoint: 健康 (${response_time}ms)"
            else
                log "WARN" "API端点 $endpoint: 响应慢 (${response_time}ms)"
            fi
        else
            log "ERROR" "API端点 $endpoint: 不可用 (HTTP $http_code)"
            all_healthy=false
        fi
    done
    
    # 检查Web端点
    for endpoint in "${WEB_ENDPOINTS[@]}"; do
        local result=$(check_http_endpoint "$endpoint")
        local http_code=$(echo "$result" | cut -d',' -f1)
        local response_time=$(echo "$result" | cut -d',' -f3)
        
        if [ "$http_code" = "200" ]; then
            if [ "$response_time" -lt "$ALERT_THRESHOLD_RESPONSE_TIME" ]; then
                log "INFO" "Web端点 $endpoint: 健康 (${response_time}ms)"
            else
                log "WARN" "Web端点 $endpoint: 响应慢 (${response_time}ms)"
            fi
        else
            log "ERROR" "Web端点 $endpoint: 不可用 (HTTP $http_code)"
            all_healthy=false
        fi
    done
    
    return $([ "$all_healthy" = "true" ] && echo 0 || echo 1)
}

# 资源使用监控
monitor_resources() {
    log "INFO" "开始资源使用监控..."
    
    # 系统资源
    local cpu_usage=$(top -l 1 | grep "CPU usage" | awk '{print $3}' | sed 's/%//' 2>/dev/null || echo "0")
    local memory_usage=$(vm_stat | awk '/Pages active/ {active=$3} /Pages free/ {free=$3} /Pages wired/ {wired=$3} END {total=active+free+wired; used=active+wired; print int(used/total*100)}' 2>/dev/null || echo "0")
    local disk_usage=$(df / | awk 'NR==2 {print $5}' | sed 's/%//' 2>/dev/null || echo "0")
    
    log "INFO" "系统资源: CPU ${cpu_usage}%, 内存 ${memory_usage}%, 磁盘 ${disk_usage}%"
    
    # 检查阈值
    if [ "$cpu_usage" -gt "$ALERT_THRESHOLD_CPU" ]; then
        log "WARN" "CPU使用率过高: ${cpu_usage}%"
    fi
    
    if [ "$memory_usage" -gt "$ALERT_THRESHOLD_MEMORY" ]; then
        log "WARN" "内存使用率过高: ${memory_usage}%"
    fi
    
    if [ "$disk_usage" -gt "$ALERT_THRESHOLD_DISK" ]; then
        log "CRITICAL" "磁盘使用率过高: ${disk_usage}%"
    fi
    
    # 容器资源
    for service in "${SERVICES[@]}"; do
        local stats=$(get_container_stats "$service")
        local cpu_perc=$(echo "$stats" | cut -d',' -f1 | sed 's/%//')
        local mem_usage=$(echo "$stats" | cut -d',' -f2)
        
        if [ "$cpu_perc" != "N/A" ]; then
            log "DEBUG" "容器 $service: CPU ${cpu_perc}%, 内存 $mem_usage"
            
            # 检查容器CPU使用率
            if [ "${cpu_perc%.*}" -gt "$ALERT_THRESHOLD_CPU" ] 2>/dev/null; then
                log "WARN" "容器 $service CPU使用率过高: ${cpu_perc}%"
            fi
        fi
    done
}

# 日志分析
analyze_logs() {
    log "INFO" "开始日志分析..."
    
    local log_dir="$PROJECT_ROOT/logs"
    local error_count=0
    local warning_count=0
    
    # 分析应用日志
    if [ -f "$log_dir/app.log" ]; then
        error_count=$(grep -c "ERROR" "$log_dir/app.log" 2>/dev/null || echo 0)
        warning_count=$(grep -c "WARNING" "$log_dir/app.log" 2>/dev/null || echo 0)
        
        log "INFO" "应用日志: $error_count 个错误, $warning_count 个警告"
        
        if [ "$error_count" -gt 10 ]; then
            log "WARN" "应用错误日志过多: $error_count"
        fi
    fi
    
    # 分析Nginx日志
    local nginx_container=$(docker-compose ps -q web 2>/dev/null)
    if [ -n "$nginx_container" ]; then
        local nginx_errors=$(docker logs "$nginx_container" --since="1h" 2>&1 | grep -c "error" || echo 0)
        local nginx_5xx=$(docker logs "$nginx_container" --since="1h" 2>&1 | grep -c " 5[0-9][0-9] " || echo 0)
        
        log "INFO" "Nginx日志: $nginx_errors 个错误, $nginx_5xx 个5xx响应"
        
        if [ "$nginx_5xx" -gt 5 ]; then
            log "WARN" "Nginx 5xx错误过多: $nginx_5xx"
        fi
    fi
    
    # 分析数据库日志
    local postgres_container=$(docker-compose ps -q postgres 2>/dev/null)
    if [ -n "$postgres_container" ]; then
        local db_errors=$(docker logs "$postgres_container" --since="1h" 2>&1 | grep -c "ERROR" || echo 0)
        
        log "INFO" "数据库日志: $db_errors 个错误"
        
        if [ "$db_errors" -gt 5 ]; then
            log "WARN" "数据库错误过多: $db_errors"
        fi
    fi
}

# 性能指标收集
collect_metrics() {
    log "INFO" "收集性能指标..."
    
    local metrics_file="$PROJECT_ROOT/logs/metrics_$(date +%Y%m%d_%H%M%S).json"
    
    # 收集系统指标
    local system_metrics=$(cat << EOF
{
  "timestamp": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "system": {
    "cpu_usage": $(top -l 1 | grep "CPU usage" | awk '{print $3}' | sed 's/%//' || echo 0),
    "memory_usage": $(vm_stat | awk '/Pages active/ {active=$3} /Pages free/ {free=$3} /Pages wired/ {wired=$3} END {total=active+free+wired; used=active+wired; print int(used/total*100)}' || echo 0),
    "disk_usage": $(df / | awk 'NR==2 {print $5}' | sed 's/%//' || echo 0),
    "load_average": "$(uptime | awk -F'load averages:' '{print $2}' | xargs || echo '0 0 0')"
  },
  "services": {
EOF
    )
    
    # 收集服务指标
    local first=true
    for service in "${SERVICES[@]}"; do
        if [ "$first" = "false" ]; then
            system_metrics="$system_metrics,"
        fi
        first=false
        
        local status=$(get_container_status "$service")
        local stats=$(get_container_stats "$service")
        
        system_metrics="$system_metrics
    \"$service\": {
      \"status\": \"$status\",
      \"stats\": \"$stats\"
    }"
    done
    
    system_metrics="$system_metrics
  }
}"
    
    echo "$system_metrics" > "$metrics_file"
    log "INFO" "性能指标已保存到: $metrics_file"
}

# ============================================================================
# 报告生成
# ============================================================================

# 生成健康报告
generate_health_report() {
    log "INFO" "生成健康报告..."
    
    local report_file="$PROJECT_ROOT/logs/health_report_$(date +%Y%m%d_%H%M%S).html"
    
    cat > "$report_file" << EOF
<!DOCTYPE html>
<html>
<head>
    <title>智能文档问答系统健康报告</title>
    <meta charset="UTF-8">
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; }
        .header { background: #f4f4f4; padding: 20px; border-radius: 5px; }
        .section { margin: 20px 0; }
        .healthy { color: green; }
        .warning { color: orange; }
        .error { color: red; }
        table { border-collapse: collapse; width: 100%; }
        th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
        th { background-color: #f2f2f2; }
    </style>
</head>
<body>
    <div class="header">
        <h1>智能文档问答系统健康报告</h1>
        <p>生成时间: $(date)</p>
    </div>
    
    <div class="section">
        <h2>服务状态</h2>
        <table>
            <tr><th>服务</th><th>状态</th><th>CPU</th><th>内存</th></tr>
EOF
    
    # 添加服务状态
    for service in "${SERVICES[@]}"; do
        local status=$(get_container_status "$service")
        local stats=$(get_container_stats "$service")
        local cpu=$(echo "$stats" | cut -d',' -f1)
        local mem=$(echo "$stats" | cut -d',' -f2)
        
        local status_class="healthy"
        [ "$status" != "running" ] && status_class="error"
        
        cat >> "$report_file" << EOF
            <tr>
                <td>$service</td>
                <td class="$status_class">$status</td>
                <td>$cpu</td>
                <td>$mem</td>
            </tr>
EOF
    done
    
    cat >> "$report_file" << EOF
        </table>
    </div>
    
    <div class="section">
        <h2>HTTP端点检查</h2>
        <table>
            <tr><th>端点</th><th>状态码</th><th>响应时间</th></tr>
EOF
    
    # 添加端点检查结果
    for endpoint in "${API_ENDPOINTS[@]}" "${WEB_ENDPOINTS[@]}"; do
        local result=$(check_http_endpoint "$endpoint")
        local http_code=$(echo "$result" | cut -d',' -f1)
        local response_time=$(echo "$result" | cut -d',' -f3)
        
        local status_class="healthy"
        [ "$http_code" != "200" ] && status_class="error"
        [ "$response_time" -gt "$ALERT_THRESHOLD_RESPONSE_TIME" ] && status_class="warning"
        
        cat >> "$report_file" << EOF
            <tr>
                <td>$endpoint</td>
                <td class="$status_class">$http_code</td>
                <td class="$status_class">${response_time}ms</td>
            </tr>
EOF
    done
    
    cat >> "$report_file" << EOF
        </table>
    </div>
    
    <div class="section">
        <h2>系统资源</h2>
        <p>CPU使用率: $(top -l 1 | grep "CPU usage" | awk '{print $3}' || echo "N/A")</p>
        <p>内存使用率: $(vm_stat | awk '/Pages active/ {active=$3} /Pages free/ {free=$3} /Pages wired/ {wired=$3} END {total=active+free+wired; used=active+wired; print int(used/total*100)"%"}' || echo "N/A")</p>
        <p>磁盘使用率: $(df / | awk 'NR==2 {print $5}' || echo "N/A")</p>
        <p>负载平均: $(uptime | awk -F'load averages:' '{print $2}' | xargs || echo "N/A")</p>
    </div>
    
    <div class="section">
        <h2>最近告警</h2>
        <pre>
EOF
    
    # 添加最近的告警
    if [ -f "$ALERT_LOG" ]; then
        tail -20 "$ALERT_LOG" >> "$report_file" 2>/dev/null || echo "无告警记录" >> "$report_file"
    else
        echo "无告警记录" >> "$report_file"
    fi
    
    cat >> "$report_file" << EOF
        </pre>
    </div>
</body>
</html>
EOF
    
    log "INFO" "健康报告已生成: $report_file"
}

# ============================================================================
# 维护功能
# ============================================================================

# 清理旧日志
cleanup_logs() {
    log "INFO" "清理旧日志文件..."
    
    local log_dir="$PROJECT_ROOT/logs"
    
    # 清理超过保留期的日志
    find "$log_dir" -name "*.log" -mtime +"$LOG_RETENTION_DAYS" -delete 2>/dev/null || true
    find "$log_dir" -name "*.json" -mtime +"$LOG_RETENTION_DAYS" -delete 2>/dev/null || true
    find "$log_dir" -name "*.html" -mtime +"$LOG_RETENTION_DAYS" -delete 2>/dev/null || true
    
    # 压缩大日志文件
    find "$log_dir" -name "*.log" -size +100M -exec gzip {} \; 2>/dev/null || true
    
    log "INFO" "日志清理完成"
}

# 重启不健康的服务
restart_unhealthy_services() {
    log "INFO" "检查并重启不健康的服务..."
    
    for service in "${SERVICES[@]}"; do
        local status=$(get_container_status "$service")
        
        if [ "$status" = "exited" ] || [ "$status" = "dead" ]; then
            log "WARN" "重启服务: $service (状态: $status)"
            docker-compose restart "$service" || {
                log "ERROR" "重启服务 $service 失败"
            }
        fi
    done
}

# ============================================================================
# 主要监控函数
# ============================================================================

# 完整健康检查
full_health_check() {
    log "INFO" "开始完整健康检查..."
    
    local overall_health=true
    
    # 服务健康检查
    if ! check_services_health; then
        overall_health=false
    fi
    
    # HTTP端点检查
    if ! check_http_endpoints; then
        overall_health=false
    fi
    
    # 资源监控
    monitor_resources
    
    # 日志分析
    analyze_logs
    
    # 收集指标
    collect_metrics
    
    if [ "$overall_health" = "true" ]; then
        log "INFO" "系统整体健康状况良好"
    else
        log "ERROR" "系统存在健康问题"
    fi
    
    return $([ "$overall_health" = "true" ] && echo 0 || echo 1)
}

# 持续监控
continuous_monitor() {
    log "INFO" "开始持续监控 (间隔: ${CHECK_INTERVAL}秒)..."
    
    while true; do
        full_health_check
        
        # 自动修复
        if [ "$AUTO_RESTART" = "true" ]; then
            restart_unhealthy_services
        fi
        
        sleep "$CHECK_INTERVAL"
    done
}

# ============================================================================
# 命令行参数处理
# ============================================================================

# 显示帮助
show_help() {
    cat << EOF
智能文档问答系统监控脚本

用法: $0 [命令] [选项]

命令:
  health              执行完整健康检查
  services            检查服务状态
  endpoints           检查HTTP端点
  resources           监控资源使用
  logs                分析日志
  metrics             收集性能指标
  report              生成健康报告
  monitor             持续监控
  cleanup             清理旧日志
  restart             重启不健康的服务

选项:
  --interval SECONDS  监控间隔 (默认: 30)
  --auto-restart      自动重启不健康的服务
  --debug             启用调试模式
  --alert-email EMAIL 告警邮箱
  --alert-webhook URL 告警Webhook
  --slack-webhook URL Slack Webhook
  -h, --help          显示此帮助信息

示例:
  # 执行健康检查
  $0 health
  
  # 持续监控
  $0 monitor --interval 60 --auto-restart
  
  # 生成报告
  $0 report
  
  # 清理日志
  $0 cleanup

EOF
}

# 解析命令行参数
parse_arguments() {
    COMMAND="${1:-health}"
    shift || true
    
    while [[ $# -gt 0 ]]; do
        case $1 in
            --interval)
                CHECK_INTERVAL="$2"
                shift 2
                ;;
            --auto-restart)
                AUTO_RESTART="true"
                shift
                ;;
            --debug)
                DEBUG="true"
                shift
                ;;
            --alert-email)
                ALERT_EMAIL="$2"
                shift 2
                ;;
            --alert-webhook)
                ALERT_WEBHOOK="$2"
                shift 2
                ;;
            --slack-webhook)
                SLACK_WEBHOOK="$2"
                shift 2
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
    # 创建日志目录
    mkdir -p "$(dirname "$MONITOR_LOG")"
    mkdir -p "$(dirname "$ALERT_LOG")"
    
    log "INFO" "开始执行监控命令: $COMMAND"
    
    case $COMMAND in
        "health")
            full_health_check
            ;;
        "services")
            check_services_health
            ;;
        "endpoints")
            check_http_endpoints
            ;;
        "resources")
            monitor_resources
            ;;
        "logs")
            analyze_logs
            ;;
        "metrics")
            collect_metrics
            ;;
        "report")
            generate_health_report
            ;;
        "monitor")
            continuous_monitor
            ;;
        "cleanup")
            cleanup_logs
            ;;
        "restart")
            restart_unhealthy_services
            ;;
        *)
            log "ERROR" "未知命令: $COMMAND"
            show_help
            exit 1
            ;;
    esac
    
    log "INFO" "监控命令执行完成"
}

# ============================================================================
# 脚本入口
# ============================================================================

# 解析参数并执行主函数
parse_arguments "$@"
main