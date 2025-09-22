#!/bin/bash
# 智能文档问答系统备份和恢复脚本
# 提供数据库、文件、配置的备份和恢复功能

set -e

# ============================================================================
# 全局变量配置
# ============================================================================

# 脚本信息
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
BACKUP_DIR="${BACKUP_DIR:-$PROJECT_ROOT/backups}"
LOG_FILE="$PROJECT_ROOT/logs/backup.log"

# 备份配置
BACKUP_RETENTION_DAYS=30
BACKUP_COMPRESSION=true
BACKUP_ENCRYPTION=false
ENCRYPTION_KEY=""
REMOTE_BACKUP=false
REMOTE_HOST=""
REMOTE_USER=""
REMOTE_PATH=""
S3_BUCKET=""
S3_REGION="us-east-1"

# 数据库配置
POSTGRES_HOST="localhost"
POSTGRES_PORT="5432"
POSTGRES_DB="${POSTGRES_DB:-intelligent_qa}"
POSTGRES_USER="${POSTGRES_USER:-postgres}"
POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-}"

# Redis配置
REDIS_HOST="localhost"
REDIS_PORT="6379"
REDIS_PASSWORD="${REDIS_PASSWORD:-}"

# Elasticsearch配置
ES_HOST="localhost"
ES_PORT="9200"
ES_INDEX_PREFIX="intelligent_qa"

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
            echo -e "${GREEN}[$timestamp] [INFO]${NC} $message" | tee -a "$LOG_FILE"
            ;;
        "WARN")
            echo -e "${YELLOW}[$timestamp] [WARN]${NC} $message" | tee -a "$LOG_FILE"
            ;;
        "ERROR")
            echo -e "${RED}[$timestamp] [ERROR]${NC} $message" | tee -a "$LOG_FILE"
            ;;
        "DEBUG")
            if [ "$DEBUG" = "true" ]; then
                echo -e "${BLUE}[$timestamp] [DEBUG]${NC} $message" | tee -a "$LOG_FILE"
            fi
            ;;
        *)
            echo -e "[$timestamp] $message" | tee -a "$LOG_FILE"
            ;;
    esac
}

# 错误处理
handle_error() {
    local exit_code=$?
    local line_number=$1
    log "ERROR" "脚本在第 $line_number 行出错，退出码: $exit_code"
    cleanup_temp_files
    exit $exit_code
}

# 设置错误陷阱
trap 'handle_error $LINENO' ERR

# 清理临时文件
cleanup_temp_files() {
    if [ -n "$TEMP_DIR" ] && [ -d "$TEMP_DIR" ]; then
        rm -rf "$TEMP_DIR"
        log "DEBUG" "清理临时目录: $TEMP_DIR"
    fi
}

# 创建临时目录
create_temp_dir() {
    TEMP_DIR=$(mktemp -d)
    log "DEBUG" "创建临时目录: $TEMP_DIR"
}

# 检查命令是否存在
check_command() {
    local cmd=$1
    if ! command -v "$cmd" >/dev/null 2>&1; then
        log "ERROR" "命令 '$cmd' 未找到，请安装相应软件"
        return 1
    fi
}

# 检查服务是否运行
check_service() {
    local service=$1
    local container_id=$(docker-compose ps -q "$service" 2>/dev/null)
    
    if [ -z "$container_id" ]; then
        log "ERROR" "服务 $service 未运行"
        return 1
    fi
    
    local status=$(docker inspect --format='{{.State.Status}}' "$container_id" 2>/dev/null)
    if [ "$status" != "running" ]; then
        log "ERROR" "服务 $service 状态异常: $status"
        return 1
    fi
    
    return 0
}

# 压缩文件
compress_file() {
    local source_file=$1
    local compressed_file="${source_file}.gz"
    
    if [ "$BACKUP_COMPRESSION" = "true" ]; then
        log "INFO" "压缩文件: $source_file"
        gzip "$source_file"
        echo "$compressed_file"
    else
        echo "$source_file"
    fi
}

# 解压文件
decompress_file() {
    local compressed_file=$1
    local decompressed_file="${compressed_file%.gz}"
    
    if [[ "$compressed_file" == *.gz ]]; then
        log "INFO" "解压文件: $compressed_file"
        gunzip "$compressed_file"
        echo "$decompressed_file"
    else
        echo "$compressed_file"
    fi
}

# 加密文件
encrypt_file() {
    local source_file=$1
    local encrypted_file="${source_file}.enc"
    
    if [ "$BACKUP_ENCRYPTION" = "true" ] && [ -n "$ENCRYPTION_KEY" ]; then
        log "INFO" "加密文件: $source_file"
        openssl enc -aes-256-cbc -salt -in "$source_file" -out "$encrypted_file" -k "$ENCRYPTION_KEY"
        rm "$source_file"
        echo "$encrypted_file"
    else
        echo "$source_file"
    fi
}

# 解密文件
decrypt_file() {
    local encrypted_file=$1
    local decrypted_file="${encrypted_file%.enc}"
    
    if [[ "$encrypted_file" == *.enc ]] && [ -n "$ENCRYPTION_KEY" ]; then
        log "INFO" "解密文件: $encrypted_file"
        openssl enc -aes-256-cbc -d -in "$encrypted_file" -out "$decrypted_file" -k "$ENCRYPTION_KEY"
        echo "$decrypted_file"
    else
        echo "$encrypted_file"
    fi
}

# 生成备份文件名
generate_backup_filename() {
    local backup_type=$1
    local timestamp=$(date '+%Y%m%d_%H%M%S')
    echo "${backup_type}_${timestamp}"
}

# ============================================================================
# 数据库备份功能
# ============================================================================

# 备份PostgreSQL数据库
backup_postgres() {
    log "INFO" "开始备份PostgreSQL数据库..."
    
    check_service "postgres" || return 1
    
    local backup_name=$(generate_backup_filename "postgres")
    local backup_file="$BACKUP_DIR/database/${backup_name}.sql"
    
    mkdir -p "$(dirname "$backup_file")"
    
    # 使用docker-compose exec执行pg_dump
    log "INFO" "导出数据库: $POSTGRES_DB"
    docker-compose exec -T postgres pg_dump \
        -h "$POSTGRES_HOST" \
        -p "$POSTGRES_PORT" \
        -U "$POSTGRES_USER" \
        -d "$POSTGRES_DB" \
        --verbose \
        --clean \
        --if-exists \
        --create \
        --format=plain > "$backup_file"
    
    if [ $? -eq 0 ]; then
        log "INFO" "数据库备份成功: $backup_file"
        
        # 压缩和加密
        backup_file=$(compress_file "$backup_file")
        backup_file=$(encrypt_file "$backup_file")
        
        # 记录备份信息
        echo "$(date '+%Y-%m-%d %H:%M:%S'),postgres,$backup_file,$(stat -f%z "$backup_file" 2>/dev/null || stat -c%s "$backup_file")" >> "$BACKUP_DIR/backup_log.csv"
        
        echo "$backup_file"
    else
        log "ERROR" "数据库备份失败"
        rm -f "$backup_file"
        return 1
    fi
}

# 恢复PostgreSQL数据库
restore_postgres() {
    local backup_file=$1
    
    if [ ! -f "$backup_file" ]; then
        log "ERROR" "备份文件不存在: $backup_file"
        return 1
    fi
    
    log "INFO" "开始恢复PostgreSQL数据库..."
    log "WARN" "此操作将覆盖现有数据库，请确认!"
    
    check_service "postgres" || return 1
    
    # 解密和解压
    local restore_file=$(decrypt_file "$backup_file")
    restore_file=$(decompress_file "$restore_file")
    
    # 停止应用服务以避免连接冲突
    log "INFO" "停止应用服务..."
    docker-compose stop api worker || true
    
    # 恢复数据库
    log "INFO" "恢复数据库: $POSTGRES_DB"
    docker-compose exec -T postgres psql \
        -h "$POSTGRES_HOST" \
        -p "$POSTGRES_PORT" \
        -U "$POSTGRES_USER" \
        -d postgres < "$restore_file"
    
    if [ $? -eq 0 ]; then
        log "INFO" "数据库恢复成功"
        
        # 重启应用服务
        log "INFO" "重启应用服务..."
        docker-compose start api worker
        
        # 清理临时文件
        [ "$restore_file" != "$backup_file" ] && rm -f "$restore_file"
        
        return 0
    else
        log "ERROR" "数据库恢复失败"
        
        # 重启应用服务
        docker-compose start api worker || true
        
        # 清理临时文件
        [ "$restore_file" != "$backup_file" ] && rm -f "$restore_file"
        
        return 1
    fi
}

# 备份Redis数据
backup_redis() {
    log "INFO" "开始备份Redis数据..."
    
    check_service "redis" || return 1
    
    local backup_name=$(generate_backup_filename "redis")
    local backup_file="$BACKUP_DIR/redis/${backup_name}.rdb"
    
    mkdir -p "$(dirname "$backup_file")"
    
    # 触发Redis保存
    log "INFO" "触发Redis数据保存..."
    docker-compose exec -T redis redis-cli BGSAVE
    
    # 等待保存完成
    while [ "$(docker-compose exec -T redis redis-cli LASTSAVE)" = "$(docker-compose exec -T redis redis-cli LASTSAVE)" ]; do
        sleep 1
    done
    
    # 复制RDB文件
    log "INFO" "复制Redis数据文件..."
    docker-compose exec -T redis cat /data/dump.rdb > "$backup_file"
    
    if [ $? -eq 0 ] && [ -s "$backup_file" ]; then
        log "INFO" "Redis备份成功: $backup_file"
        
        # 压缩和加密
        backup_file=$(compress_file "$backup_file")
        backup_file=$(encrypt_file "$backup_file")
        
        # 记录备份信息
        echo "$(date '+%Y-%m-%d %H:%M:%S'),redis,$backup_file,$(stat -f%z "$backup_file" 2>/dev/null || stat -c%s "$backup_file")" >> "$BACKUP_DIR/backup_log.csv"
        
        echo "$backup_file"
    else
        log "ERROR" "Redis备份失败"
        rm -f "$backup_file"
        return 1
    fi
}

# 恢复Redis数据
restore_redis() {
    local backup_file=$1
    
    if [ ! -f "$backup_file" ]; then
        log "ERROR" "备份文件不存在: $backup_file"
        return 1
    fi
    
    log "INFO" "开始恢复Redis数据..."
    
    check_service "redis" || return 1
    
    # 解密和解压
    local restore_file=$(decrypt_file "$backup_file")
    restore_file=$(decompress_file "$restore_file")
    
    # 停止Redis服务
    log "INFO" "停止Redis服务..."
    docker-compose stop redis
    
    # 复制RDB文件
    log "INFO" "恢复Redis数据文件..."
    docker cp "$restore_file" "$(docker-compose ps -q redis):/data/dump.rdb" 2>/dev/null || {
        # 如果容器不存在，先启动再复制
        docker-compose up -d redis
        sleep 5
        docker cp "$restore_file" "$(docker-compose ps -q redis):/data/dump.rdb"
        docker-compose stop redis
    }
    
    # 启动Redis服务
    log "INFO" "启动Redis服务..."
    docker-compose start redis
    
    if [ $? -eq 0 ]; then
        log "INFO" "Redis恢复成功"
        
        # 清理临时文件
        [ "$restore_file" != "$backup_file" ] && rm -f "$restore_file"
        
        return 0
    else
        log "ERROR" "Redis恢复失败"
        
        # 清理临时文件
        [ "$restore_file" != "$backup_file" ] && rm -f "$restore_file"
        
        return 1
    fi
}

# ============================================================================
# Elasticsearch备份功能
# ============================================================================

# 备份Elasticsearch数据
backup_elasticsearch() {
    log "INFO" "开始备份Elasticsearch数据..."
    
    check_service "elasticsearch" || return 1
    check_command "curl" || return 1
    check_command "jq" || return 1
    
    local backup_name=$(generate_backup_filename "elasticsearch")
    local backup_dir="$BACKUP_DIR/elasticsearch/$backup_name"
    
    mkdir -p "$backup_dir"
    
    # 获取所有索引
    log "INFO" "获取Elasticsearch索引列表..."
    local indices=$(curl -s "http://$ES_HOST:$ES_PORT/_cat/indices?format=json" | jq -r '.[].index' | grep "^$ES_INDEX_PREFIX" || true)
    
    if [ -z "$indices" ]; then
        log "WARN" "未找到匹配的索引: $ES_INDEX_PREFIX*"
        return 0
    fi
    
    # 备份每个索引
    for index in $indices; do
        log "INFO" "备份索引: $index"
        
        # 导出索引映射
        curl -s "http://$ES_HOST:$ES_PORT/$index/_mapping" > "$backup_dir/${index}_mapping.json"
        
        # 导出索引设置
        curl -s "http://$ES_HOST:$ES_PORT/$index/_settings" > "$backup_dir/${index}_settings.json"
        
        # 导出索引数据
        curl -s "http://$ES_HOST:$ES_PORT/$index/_search?scroll=1m&size=1000" > "$backup_dir/${index}_data.json"
        
        # 处理滚动搜索
        local scroll_id=$(jq -r '._scroll_id' "$backup_dir/${index}_data.json")
        local batch=1
        
        while [ "$scroll_id" != "null" ] && [ -n "$scroll_id" ]; do
            local scroll_response=$(curl -s -X POST "http://$ES_HOST:$ES_PORT/_search/scroll" \
                -H "Content-Type: application/json" \
                -d "{\"scroll\":\"1m\",\"scroll_id\":\"$scroll_id\"}")
            
            local hits=$(echo "$scroll_response" | jq '.hits.hits | length')
            if [ "$hits" -eq 0 ]; then
                break
            fi
            
            echo "$scroll_response" > "$backup_dir/${index}_data_${batch}.json"
            scroll_id=$(echo "$scroll_response" | jq -r '._scroll_id')
            batch=$((batch + 1))
        done
        
        # 清理滚动上下文
        if [ "$scroll_id" != "null" ] && [ -n "$scroll_id" ]; then
            curl -s -X DELETE "http://$ES_HOST:$ES_PORT/_search/scroll" \
                -H "Content-Type: application/json" \
                -d "{\"scroll_id\":[\"$scroll_id\"]}"
        fi
    done
    
    # 创建备份元数据
    cat > "$backup_dir/metadata.json" << EOF
{
  "backup_time": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "elasticsearch_version": "$(curl -s "http://$ES_HOST:$ES_PORT/" | jq -r '.version.number')",
  "indices": $(echo "$indices" | jq -R . | jq -s .),
  "backup_type": "elasticsearch"
}
EOF
    
    # 打包备份目录
    local backup_file="$backup_dir.tar"
    tar -cf "$backup_file" -C "$(dirname "$backup_dir")" "$(basename "$backup_dir")"
    rm -rf "$backup_dir"
    
    if [ -f "$backup_file" ]; then
        log "INFO" "Elasticsearch备份成功: $backup_file"
        
        # 压缩和加密
        backup_file=$(compress_file "$backup_file")
        backup_file=$(encrypt_file "$backup_file")
        
        # 记录备份信息
        echo "$(date '+%Y-%m-%d %H:%M:%S'),elasticsearch,$backup_file,$(stat -f%z "$backup_file" 2>/dev/null || stat -c%s "$backup_file")" >> "$BACKUP_DIR/backup_log.csv"
        
        echo "$backup_file"
    else
        log "ERROR" "Elasticsearch备份失败"
        return 1
    fi
}

# 恢复Elasticsearch数据
restore_elasticsearch() {
    local backup_file=$1
    
    if [ ! -f "$backup_file" ]; then
        log "ERROR" "备份文件不存在: $backup_file"
        return 1
    fi
    
    log "INFO" "开始恢复Elasticsearch数据..."
    
    check_service "elasticsearch" || return 1
    check_command "curl" || return 1
    check_command "jq" || return 1
    
    create_temp_dir
    
    # 解密和解压
    local restore_file=$(decrypt_file "$backup_file")
    restore_file=$(decompress_file "$restore_file")
    
    # 解包备份
    tar -xf "$restore_file" -C "$TEMP_DIR"
    local backup_dir=$(find "$TEMP_DIR" -maxdepth 1 -type d -name "elasticsearch_*" | head -1)
    
    if [ ! -d "$backup_dir" ]; then
        log "ERROR" "无效的备份文件格式"
        return 1
    fi
    
    # 读取备份元数据
    local metadata_file="$backup_dir/metadata.json"
    if [ ! -f "$metadata_file" ]; then
        log "ERROR" "备份元数据文件不存在"
        return 1
    fi
    
    local indices=$(jq -r '.indices[]' "$metadata_file")
    
    # 恢复每个索引
    for index in $indices; do
        log "INFO" "恢复索引: $index"
        
        # 删除现有索引（如果存在）
        curl -s -X DELETE "http://$ES_HOST:$ES_PORT/$index" || true
        
        # 创建索引
        if [ -f "$backup_dir/${index}_settings.json" ]; then
            local settings=$(jq ".$index.settings" "$backup_dir/${index}_settings.json")
            curl -s -X PUT "http://$ES_HOST:$ES_PORT/$index" \
                -H "Content-Type: application/json" \
                -d "$settings"
        fi
        
        # 设置索引映射
        if [ -f "$backup_dir/${index}_mapping.json" ]; then
            local mapping=$(jq ".$index.mappings" "$backup_dir/${index}_mapping.json")
            curl -s -X PUT "http://$ES_HOST:$ES_PORT/$index/_mapping" \
                -H "Content-Type: application/json" \
                -d "$mapping"
        fi
        
        # 恢复索引数据
        for data_file in "$backup_dir"/${index}_data*.json; do
            if [ -f "$data_file" ]; then
                log "DEBUG" "恢复数据文件: $(basename "$data_file")"
                
                # 提取文档并批量插入
                jq -c '.hits.hits[]' "$data_file" | while read -r doc; do
                    local doc_id=$(echo "$doc" | jq -r '._id')
                    local doc_source=$(echo "$doc" | jq '._source')
                    
                    curl -s -X PUT "http://$ES_HOST:$ES_PORT/$index/_doc/$doc_id" \
                        -H "Content-Type: application/json" \
                        -d "$doc_source" > /dev/null
                done
            fi
        done
        
        # 刷新索引
        curl -s -X POST "http://$ES_HOST:$ES_PORT/$index/_refresh"
    done
    
    log "INFO" "Elasticsearch恢复成功"
    
    # 清理临时文件
    [ "$restore_file" != "$backup_file" ] && rm -f "$restore_file"
    
    return 0
}

# ============================================================================
# 文件备份功能
# ============================================================================

# 备份应用文件
backup_files() {
    log "INFO" "开始备份应用文件..."
    
    local backup_name=$(generate_backup_filename "files")
    local backup_file="$BACKUP_DIR/files/${backup_name}.tar"
    
    mkdir -p "$(dirname "$backup_file")"
    
    # 定义要备份的目录和文件
    local backup_paths=(
        "$PROJECT_ROOT/uploads"
        "$PROJECT_ROOT/data"
        "$PROJECT_ROOT/logs"
        "$PROJECT_ROOT/.env"
        "$PROJECT_ROOT/docker-compose.yml"
        "$PROJECT_ROOT/docker-compose.override.yml"
    )
    
    # 创建备份
    local tar_args=()
    for path in "${backup_paths[@]}"; do
        if [ -e "$path" ]; then
            tar_args+=("--exclude=*.log" "--exclude=*.tmp" "-C" "$(dirname "$path")" "$(basename "$path")")
        fi
    done
    
    if [ ${#tar_args[@]} -gt 0 ]; then
        tar -cf "$backup_file" "${tar_args[@]}"
        
        if [ $? -eq 0 ]; then
            log "INFO" "文件备份成功: $backup_file"
            
            # 压缩和加密
            backup_file=$(compress_file "$backup_file")
            backup_file=$(encrypt_file "$backup_file")
            
            # 记录备份信息
            echo "$(date '+%Y-%m-%d %H:%M:%S'),files,$backup_file,$(stat -f%z "$backup_file" 2>/dev/null || stat -c%s "$backup_file")" >> "$BACKUP_DIR/backup_log.csv"
            
            echo "$backup_file"
        else
            log "ERROR" "文件备份失败"
            rm -f "$backup_file"
            return 1
        fi
    else
        log "WARN" "没有找到要备份的文件"
        return 0
    fi
}

# 恢复应用文件
restore_files() {
    local backup_file=$1
    local target_dir=${2:-$PROJECT_ROOT}
    
    if [ ! -f "$backup_file" ]; then
        log "ERROR" "备份文件不存在: $backup_file"
        return 1
    fi
    
    log "INFO" "开始恢复应用文件到: $target_dir"
    
    # 解密和解压
    local restore_file=$(decrypt_file "$backup_file")
    restore_file=$(decompress_file "$restore_file")
    
    # 创建目标目录
    mkdir -p "$target_dir"
    
    # 恢复文件
    tar -xf "$restore_file" -C "$target_dir"
    
    if [ $? -eq 0 ]; then
        log "INFO" "文件恢复成功"
        
        # 清理临时文件
        [ "$restore_file" != "$backup_file" ] && rm -f "$restore_file"
        
        return 0
    else
        log "ERROR" "文件恢复失败"
        
        # 清理临时文件
        [ "$restore_file" != "$backup_file" ] && rm -f "$restore_file"
        
        return 1
    fi
}

# ============================================================================
# 完整备份和恢复
# ============================================================================

# 完整系统备份
full_backup() {
    log "INFO" "开始完整系统备份..."
    
    local backup_name=$(generate_backup_filename "full")
    local backup_summary="$BACKUP_DIR/full/${backup_name}_summary.txt"
    
    mkdir -p "$(dirname "$backup_summary")"
    
    # 记录备份开始时间
    echo "完整备份开始时间: $(date)" > "$backup_summary"
    echo "备份名称: $backup_name" >> "$backup_summary"
    echo "" >> "$backup_summary"
    
    local backup_success=true
    local backup_files=()
    
    # 备份PostgreSQL
    log "INFO" "备份PostgreSQL数据库..."
    if postgres_file=$(backup_postgres); then
        echo "PostgreSQL备份: 成功 - $postgres_file" >> "$backup_summary"
        backup_files+=("$postgres_file")
    else
        echo "PostgreSQL备份: 失败" >> "$backup_summary"
        backup_success=false
    fi
    
    # 备份Redis
    log "INFO" "备份Redis数据..."
    if redis_file=$(backup_redis); then
        echo "Redis备份: 成功 - $redis_file" >> "$backup_summary"
        backup_files+=("$redis_file")
    else
        echo "Redis备份: 失败" >> "$backup_summary"
        backup_success=false
    fi
    
    # 备份Elasticsearch
    log "INFO" "备份Elasticsearch数据..."
    if es_file=$(backup_elasticsearch); then
        echo "Elasticsearch备份: 成功 - $es_file" >> "$backup_summary"
        backup_files+=("$es_file")
    else
        echo "Elasticsearch备份: 失败" >> "$backup_summary"
        backup_success=false
    fi
    
    # 备份应用文件
    log "INFO" "备份应用文件..."
    if files_backup=$(backup_files); then
        echo "文件备份: 成功 - $files_backup" >> "$backup_summary"
        backup_files+=("$files_backup")
    else
        echo "文件备份: 失败" >> "$backup_summary"
        backup_success=false
    fi
    
    # 记录备份结束时间
    echo "" >> "$backup_summary"
    echo "完整备份结束时间: $(date)" >> "$backup_summary"
    
    if [ "$backup_success" = "true" ]; then
        log "INFO" "完整备份成功完成"
        echo "备份状态: 成功" >> "$backup_summary"
        
        # 记录到总日志
        echo "$(date '+%Y-%m-%d %H:%M:%S'),full,$backup_summary,$(wc -c < "$backup_summary")" >> "$BACKUP_DIR/backup_log.csv"
        
        # 上传到远程（如果配置了）
        if [ "$REMOTE_BACKUP" = "true" ]; then
            upload_to_remote "${backup_files[@]}" "$backup_summary"
        fi
        
        return 0
    else
        log "ERROR" "完整备份部分失败"
        echo "备份状态: 部分失败" >> "$backup_summary"
        return 1
    fi
}

# 完整系统恢复
full_restore() {
    local backup_dir=$1
    
    if [ ! -d "$backup_dir" ]; then
        log "ERROR" "备份目录不存在: $backup_dir"
        return 1
    fi
    
    log "INFO" "开始完整系统恢复..."
    log "WARN" "此操作将覆盖所有现有数据，请确认!"
    
    # 查找备份文件
    local postgres_backup=$(find "$backup_dir" -name "postgres_*" -type f | head -1)
    local redis_backup=$(find "$backup_dir" -name "redis_*" -type f | head -1)
    local es_backup=$(find "$backup_dir" -name "elasticsearch_*" -type f | head -1)
    local files_backup=$(find "$backup_dir" -name "files_*" -type f | head -1)
    
    local restore_success=true
    
    # 恢复PostgreSQL
    if [ -n "$postgres_backup" ]; then
        log "INFO" "恢复PostgreSQL数据库..."
        if ! restore_postgres "$postgres_backup"; then
            restore_success=false
        fi
    else
        log "WARN" "未找到PostgreSQL备份文件"
    fi
    
    # 恢复Redis
    if [ -n "$redis_backup" ]; then
        log "INFO" "恢复Redis数据..."
        if ! restore_redis "$redis_backup"; then
            restore_success=false
        fi
    else
        log "WARN" "未找到Redis备份文件"
    fi
    
    # 恢复Elasticsearch
    if [ -n "$es_backup" ]; then
        log "INFO" "恢复Elasticsearch数据..."
        if ! restore_elasticsearch "$es_backup"; then
            restore_success=false
        fi
    else
        log "WARN" "未找到Elasticsearch备份文件"
    fi
    
    # 恢复应用文件
    if [ -n "$files_backup" ]; then
        log "INFO" "恢复应用文件..."
        if ! restore_files "$files_backup"; then
            restore_success=false
        fi
    else
        log "WARN" "未找到文件备份"
    fi
    
    if [ "$restore_success" = "true" ]; then
        log "INFO" "完整恢复成功完成"
        return 0
    else
        log "ERROR" "完整恢复部分失败"
        return 1
    fi
}

# ============================================================================
# 远程备份功能
# ============================================================================

# 上传到远程服务器
upload_to_remote() {
    local files=("$@")
    
    if [ "$REMOTE_BACKUP" != "true" ] || [ -z "$REMOTE_HOST" ]; then
        return 0
    fi
    
    log "INFO" "上传备份到远程服务器: $REMOTE_HOST"
    
    for file in "${files[@]}"; do
        if [ -f "$file" ]; then
            log "INFO" "上传文件: $file"
            scp "$file" "$REMOTE_USER@$REMOTE_HOST:$REMOTE_PATH/" || {
                log "ERROR" "上传失败: $file"
            }
        fi
    done
}

# 上传到S3
upload_to_s3() {
    local files=("$@")
    
    if [ -z "$S3_BUCKET" ]; then
        return 0
    fi
    
    check_command "aws" || return 1
    
    log "INFO" "上传备份到S3: s3://$S3_BUCKET"
    
    for file in "${files[@]}"; do
        if [ -f "$file" ]; then
            log "INFO" "上传文件到S3: $file"
            aws s3 cp "$file" "s3://$S3_BUCKET/backups/$(basename "$file")" \
                --region "$S3_REGION" || {
                log "ERROR" "S3上传失败: $file"
            }
        fi
    done
}

# ============================================================================
# 维护功能
# ============================================================================

# 清理旧备份
cleanup_old_backups() {
    log "INFO" "清理旧备份文件..."
    
    # 清理本地备份
    find "$BACKUP_DIR" -type f -mtime +"$BACKUP_RETENTION_DAYS" -delete 2>/dev/null || true
    
    # 清理空目录
    find "$BACKUP_DIR" -type d -empty -delete 2>/dev/null || true
    
    # 清理远程备份（如果配置了）
    if [ "$REMOTE_BACKUP" = "true" ] && [ -n "$REMOTE_HOST" ]; then
        ssh "$REMOTE_USER@$REMOTE_HOST" "find $REMOTE_PATH -type f -mtime +$BACKUP_RETENTION_DAYS -delete" 2>/dev/null || true
    fi
    
    # 清理S3备份（如果配置了）
    if [ -n "$S3_BUCKET" ] && command -v aws >/dev/null 2>&1; then
        local cutoff_date=$(date -d "$BACKUP_RETENTION_DAYS days ago" +%Y-%m-%d 2>/dev/null || date -v-"${BACKUP_RETENTION_DAYS}d" +%Y-%m-%d)
        aws s3 ls "s3://$S3_BUCKET/backups/" --region "$S3_REGION" | \
            awk -v cutoff="$cutoff_date" '$1 < cutoff {print $4}' | \
            while read -r file; do
                aws s3 rm "s3://$S3_BUCKET/backups/$file" --region "$S3_REGION"
            done 2>/dev/null || true
    fi
    
    log "INFO" "旧备份清理完成"
}

# 列出备份
list_backups() {
    log "INFO" "备份文件列表:"
    
    if [ ! -f "$BACKUP_DIR/backup_log.csv" ]; then
        log "INFO" "没有找到备份记录"
        return 0
    fi
    
    echo "时间,类型,文件,大小(字节)"
    echo "----------------------------------------"
    cat "$BACKUP_DIR/backup_log.csv" | sort -r
}

# 验证备份完整性
verify_backup() {
    local backup_file=$1
    
    if [ ! -f "$backup_file" ]; then
        log "ERROR" "备份文件不存在: $backup_file"
        return 1
    fi
    
    log "INFO" "验证备份文件: $backup_file"
    
    # 检查文件是否损坏
    if [[ "$backup_file" == *.gz ]]; then
        if ! gzip -t "$backup_file" 2>/dev/null; then
            log "ERROR" "压缩文件损坏: $backup_file"
            return 1
        fi
    elif [[ "$backup_file" == *.tar* ]]; then
        if ! tar -tf "$backup_file" >/dev/null 2>&1; then
            log "ERROR" "tar文件损坏: $backup_file"
            return 1
        fi
    fi
    
    log "INFO" "备份文件验证通过: $backup_file"
    return 0
}

# ============================================================================
# 命令行参数处理
# ============================================================================

# 显示帮助
show_help() {
    cat << EOF
智能文档问答系统备份和恢复脚本

用法: $0 [命令] [选项]

备份命令:
  backup postgres         备份PostgreSQL数据库
  backup redis            备份Redis数据
  backup elasticsearch    备份Elasticsearch数据
  backup files            备份应用文件
  backup full             完整系统备份

恢复命令:
  restore postgres FILE   恢复PostgreSQL数据库
  restore redis FILE      恢复Redis数据
  restore elasticsearch FILE  恢复Elasticsearch数据
  restore files FILE [DIR]    恢复应用文件
  restore full DIR        完整系统恢复

维护命令:
  list                    列出备份文件
  cleanup                 清理旧备份
  verify FILE             验证备份完整性

选项:
  --backup-dir DIR        备份目录 (默认: ./backups)
  --retention-days DAYS   备份保留天数 (默认: 30)
  --compression           启用压缩 (默认: true)
  --encryption KEY        启用加密
  --remote-host HOST      远程备份主机
  --remote-user USER      远程备份用户
  --remote-path PATH      远程备份路径
  --s3-bucket BUCKET      S3备份桶
  --s3-region REGION      S3区域 (默认: us-east-1)
  --debug                 启用调试模式
  -h, --help              显示此帮助信息

示例:
  # 完整备份
  $0 backup full
  
  # 备份数据库
  $0 backup postgres
  
  # 恢复数据库
  $0 restore postgres /path/to/backup.sql.gz
  
  # 完整恢复
  $0 restore full /path/to/backup/dir
  
  # 清理旧备份
  $0 cleanup

EOF
}

# 解析命令行参数
parse_arguments() {
    COMMAND="${1:-help}"
    SUBCOMMAND="${2:-}"
    BACKUP_FILE="${3:-}"
    RESTORE_DIR="${4:-}"
    
    shift 2 2>/dev/null || shift $# 2>/dev/null || true
    
    while [[ $# -gt 0 ]]; do
        case $1 in
            --backup-dir)
                BACKUP_DIR="$2"
                shift 2
                ;;
            --retention-days)
                BACKUP_RETENTION_DAYS="$2"
                shift 2
                ;;
            --compression)
                BACKUP_COMPRESSION="true"
                shift
                ;;
            --no-compression)
                BACKUP_COMPRESSION="false"
                shift
                ;;
            --encryption)
                BACKUP_ENCRYPTION="true"
                ENCRYPTION_KEY="$2"
                shift 2
                ;;
            --remote-host)
                REMOTE_BACKUP="true"
                REMOTE_HOST="$2"
                shift 2
                ;;
            --remote-user)
                REMOTE_USER="$2"
                shift 2
                ;;
            --remote-path)
                REMOTE_PATH="$2"
                shift 2
                ;;
            --s3-bucket)
                S3_BUCKET="$2"
                shift 2
                ;;
            --s3-region)
                S3_REGION="$2"
                shift 2
                ;;
            --debug)
                DEBUG="true"
                shift
                ;;
            -h|--help)
                show_help
                exit 0
                ;;
            *)
                if [ -z "$BACKUP_FILE" ]; then
                    BACKUP_FILE="$1"
                elif [ -z "$RESTORE_DIR" ]; then
                    RESTORE_DIR="$1"
                else
                    log "ERROR" "未知参数: $1"
                    show_help
                    exit 1
                fi
                shift
                ;;
        esac
    done
}

# ============================================================================
# 主函数
# ============================================================================

main() {
    # 创建备份目录
    mkdir -p "$BACKUP_DIR"/{database,redis,elasticsearch,files,full}
    mkdir -p "$(dirname "$LOG_FILE")"
    
    # 创建备份日志文件（如果不存在）
    if [ ! -f "$BACKUP_DIR/backup_log.csv" ]; then
        echo "时间,类型,文件,大小" > "$BACKUP_DIR/backup_log.csv"
    fi
    
    log "INFO" "开始执行备份命令: $COMMAND $SUBCOMMAND"
    
    case $COMMAND in
        "backup")
            case $SUBCOMMAND in
                "postgres")
                    backup_postgres
                    ;;
                "redis")
                    backup_redis
                    ;;
                "elasticsearch")
                    backup_elasticsearch
                    ;;
                "files")
                    backup_files
                    ;;
                "full")
                    full_backup
                    ;;
                *)
                    log "ERROR" "未知备份类型: $SUBCOMMAND"
                    show_help
                    exit 1
                    ;;
            esac
            ;;
        "restore")
            case $SUBCOMMAND in
                "postgres")
                    restore_postgres "$BACKUP_FILE"
                    ;;
                "redis")
                    restore_redis "$BACKUP_FILE"
                    ;;
                "elasticsearch")
                    restore_elasticsearch "$BACKUP_FILE"
                    ;;
                "files")
                    restore_files "$BACKUP_FILE" "$RESTORE_DIR"
                    ;;
                "full")
                    full_restore "$BACKUP_FILE"
                    ;;
                *)
                    log "ERROR" "未知恢复类型: $SUBCOMMAND"
                    show_help
                    exit 1
                    ;;
            esac
            ;;
        "list")
            list_backups
            ;;
        "cleanup")
            cleanup_old_backups
            ;;
        "verify")
            verify_backup "$SUBCOMMAND"
            ;;
        "help")
            show_help
            ;;
        *)
            log "ERROR" "未知命令: $COMMAND"
            show_help
            exit 1
            ;;
    esac
    
    log "INFO" "备份命令执行完成"
}

# ============================================================================
# 脚本入口
# ============================================================================

# 解析参数并执行主函数
parse_arguments "$@"
main

# 清理临时文件
cleanup_temp_files