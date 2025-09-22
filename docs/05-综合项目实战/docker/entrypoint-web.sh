#!/bin/bash
# Web前端服务启动脚本
# 智能文档问答系统 - Web前端容器启动配置

set -e

# ============================================================================
# 环境变量配置
# ============================================================================

# 设置默认环境变量
export NGINX_PORT="${NGINX_PORT:-80}"
export NGINX_SSL_PORT="${NGINX_SSL_PORT:-443}"
export NGINX_WORKER_PROCESSES="${NGINX_WORKER_PROCESSES:-auto}"
export NGINX_WORKER_CONNECTIONS="${NGINX_WORKER_CONNECTIONS:-1024}"
export NGINX_CLIENT_MAX_BODY_SIZE="${NGINX_CLIENT_MAX_BODY_SIZE:-100M}"
export NGINX_KEEPALIVE_TIMEOUT="${NGINX_KEEPALIVE_TIMEOUT:-65}"
export NGINX_GZIP="${NGINX_GZIP:-on}"
export NGINX_GZIP_TYPES="${NGINX_GZIP_TYPES:-text/plain text/css application/json application/javascript text/xml application/xml application/xml+rss text/javascript}"

# API后端配置
export API_HOST="${API_HOST:-api}"
export API_PORT="${API_PORT:-8000}"
export API_PROTOCOL="${API_PROTOCOL:-http}"

# SSL配置
export SSL_ENABLED="${SSL_ENABLED:-false}"
export SSL_CERT_PATH="${SSL_CERT_PATH:-/etc/nginx/ssl/cert.pem}"
export SSL_KEY_PATH="${SSL_KEY_PATH:-/etc/nginx/ssl/key.pem}"

# 缓存配置
export NGINX_CACHE_ENABLED="${NGINX_CACHE_ENABLED:-true}"
export NGINX_CACHE_MAX_SIZE="${NGINX_CACHE_MAX_SIZE:-1g}"
export NGINX_CACHE_INACTIVE="${NGINX_CACHE_INACTIVE:-60m}"

# 安全配置
export NGINX_SECURITY_HEADERS="${NGINX_SECURITY_HEADERS:-true}"
export NGINX_RATE_LIMIT="${NGINX_RATE_LIMIT:-true}"
export NGINX_RATE_LIMIT_REQUESTS="${NGINX_RATE_LIMIT_REQUESTS:-10r/s}"

# ============================================================================
# 工具函数
# ============================================================================

# 日志函数
log() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] [WEB] $1"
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
    
    log "WARNING: $service_name 服务启动超时，但Web服务仍可启动"
}

# 生成Nginx配置
generate_nginx_config() {
    log "生成Nginx配置文件..."
    
    # 创建配置目录
    mkdir -p /etc/nginx/conf.d /var/cache/nginx /var/log/nginx
    
    # 生成主配置文件
    cat > /etc/nginx/nginx.conf << EOF
user nginx;
worker_processes ${NGINX_WORKER_PROCESSES};
error_log /var/log/nginx/error.log warn;
pid /var/run/nginx.pid;

events {
    worker_connections ${NGINX_WORKER_CONNECTIONS};
    use epoll;
    multi_accept on;
}

http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;
    
    # 日志格式
    log_format main '\$remote_addr - \$remote_user [\$time_local] "\$request" '
                    '\$status \$body_bytes_sent "\$http_referer" '
                    '"\$http_user_agent" "\$http_x_forwarded_for"';
    
    access_log /var/log/nginx/access.log main;
    
    # 基础配置
    sendfile on;
    tcp_nopush on;
    tcp_nodelay on;
    keepalive_timeout ${NGINX_KEEPALIVE_TIMEOUT};
    types_hash_max_size 2048;
    client_max_body_size ${NGINX_CLIENT_MAX_BODY_SIZE};
    
    # Gzip压缩
    gzip ${NGINX_GZIP};
    gzip_vary on;
    gzip_proxied any;
    gzip_comp_level 6;
    gzip_types ${NGINX_GZIP_TYPES};
    
    # 缓存配置
EOF

    if [ "$NGINX_CACHE_ENABLED" = "true" ]; then
        cat >> /etc/nginx/nginx.conf << EOF
    proxy_cache_path /var/cache/nginx levels=1:2 keys_zone=app_cache:10m max_size=${NGINX_CACHE_MAX_SIZE} inactive=${NGINX_CACHE_INACTIVE};
EOF
    fi

    cat >> /etc/nginx/nginx.conf << EOF
    
    # 包含站点配置
    include /etc/nginx/conf.d/*.conf;
}
EOF

    # 生成站点配置文件
    cat > /etc/nginx/conf.d/default.conf << EOF
# 上游API服务器
upstream api_backend {
    server ${API_HOST}:${API_PORT} max_fails=3 fail_timeout=30s;
    keepalive 32;
}

# 限流配置
EOF

    if [ "$NGINX_RATE_LIMIT" = "true" ]; then
        cat >> /etc/nginx/conf.d/default.conf << EOF
limit_req_zone \$binary_remote_addr zone=api_limit:10m rate=${NGINX_RATE_LIMIT_REQUESTS};
limit_req_zone \$binary_remote_addr zone=upload_limit:10m rate=1r/s;

EOF
    fi

    cat >> /etc/nginx/conf.d/default.conf << EOF
server {
    listen ${NGINX_PORT};
    server_name _;
    root /usr/share/nginx/html;
    index index.html index.htm;
    
    # 安全头
EOF

    if [ "$NGINX_SECURITY_HEADERS" = "true" ]; then
        cat >> /etc/nginx/conf.d/default.conf << EOF
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    add_header Content-Security-Policy "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self' data:; connect-src 'self' ${API_PROTOCOL}://${API_HOST}:${API_PORT};" always;
    
EOF
    fi

    cat >> /etc/nginx/conf.d/default.conf << EOF
    # 静态文件缓存
    location ~* \.(js|css|png|jpg|jpeg|gif|ico|svg|woff|woff2|ttf|eot)\$ {
        expires 1y;
        add_header Cache-Control "public, immutable";
        access_log off;
    }
    
    # API代理
    location /api/ {
EOF

    if [ "$NGINX_RATE_LIMIT" = "true" ]; then
        cat >> /etc/nginx/conf.d/default.conf << EOF
        limit_req zone=api_limit burst=20 nodelay;
EOF
    fi

    cat >> /etc/nginx/conf.d/default.conf << EOF
        proxy_pass ${API_PROTOCOL}://${API_HOST}:${API_PORT}/api/;
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_cache_bypass \$http_upgrade;
        proxy_connect_timeout 30s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
EOF

    if [ "$NGINX_CACHE_ENABLED" = "true" ]; then
        cat >> /etc/nginx/conf.d/default.conf << EOF
        proxy_cache app_cache;
        proxy_cache_valid 200 302 10m;
        proxy_cache_valid 404 1m;
        proxy_cache_use_stale error timeout updating http_500 http_502 http_503 http_504;
EOF
    fi

    cat >> /etc/nginx/conf.d/default.conf << EOF
    }
    
    # WebSocket代理
    location /ws/ {
        proxy_pass ${API_PROTOCOL}://${API_HOST}:${API_PORT}/ws/;
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_connect_timeout 7d;
        proxy_send_timeout 7d;
        proxy_read_timeout 7d;
    }
    
    # 文件上传
    location /api/upload {
EOF

    if [ "$NGINX_RATE_LIMIT" = "true" ]; then
        cat >> /etc/nginx/conf.d/default.conf << EOF
        limit_req zone=upload_limit burst=5 nodelay;
EOF
    fi

    cat >> /etc/nginx/conf.d/default.conf << EOF
        proxy_pass ${API_PROTOCOL}://${API_HOST}:${API_PORT}/api/upload;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_connect_timeout 300s;
        proxy_send_timeout 300s;
        proxy_read_timeout 300s;
        client_max_body_size ${NGINX_CLIENT_MAX_BODY_SIZE};
    }
    
    # 健康检查
    location /health {
        access_log off;
        return 200 "healthy\\n";
        add_header Content-Type text/plain;
    }
    
    # SPA路由支持
    location / {
        try_files \$uri \$uri/ /index.html;
    }
    
    # 错误页面
    error_page 404 /index.html;
    error_page 500 502 503 504 /50x.html;
    location = /50x.html {
        root /usr/share/nginx/html;
    }
}
EOF

    # 如果启用SSL，生成HTTPS配置
    if [ "$SSL_ENABLED" = "true" ]; then
        generate_ssl_config
    fi
    
    log "Nginx配置文件生成完成"
}

# 生成SSL配置
generate_ssl_config() {
    log "生成SSL配置..."
    
    cat >> /etc/nginx/conf.d/default.conf << EOF

server {
    listen ${NGINX_SSL_PORT} ssl http2;
    server_name _;
    root /usr/share/nginx/html;
    index index.html index.htm;
    
    # SSL配置
    ssl_certificate ${SSL_CERT_PATH};
    ssl_certificate_key ${SSL_KEY_PATH};
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-RSA-AES128-GCM-SHA256:ECDHE-RSA-AES256-GCM-SHA384;
    ssl_prefer_server_ciphers off;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 10m;
    
    # HSTS
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    
    # 其他配置与HTTP相同...
    # (这里可以复制上面的location配置)
}
EOF
}

# 检查Nginx配置
check_nginx_config() {
    log "检查Nginx配置..."
    
    if nginx -t; then
        log "Nginx配置检查通过"
    else
        error_exit "Nginx配置检查失败"
    fi
}

# 健康检查
health_check() {
    log "执行健康检查..."
    
    for i in $(seq 1 30); do
        if curl -f "http://localhost:$NGINX_PORT/health" >/dev/null 2>&1; then
            log "Web服务健康检查通过"
            return 0
        fi
        sleep 2
    done
    
    log "WARNING: Web服务健康检查超时"
    return 1
}

# ============================================================================
# 主启动流程
# ============================================================================

main() {
    log "开始启动 Web 前端服务..."
    
    # 等待API服务（可选）
    wait_for_service "$API_HOST" "$API_PORT" "API" 30
    
    # 生成Nginx配置
    generate_nginx_config
    
    # 检查配置
    check_nginx_config
    
    # 设置权限
    chown -R nginx:nginx /var/cache/nginx /var/log/nginx /usr/share/nginx/html
    
    log "Web服务启动配置:"
    log "  - HTTP端口: $NGINX_PORT"
    if [ "$SSL_ENABLED" = "true" ]; then
        log "  - HTTPS端口: $NGINX_SSL_PORT"
        log "  - SSL证书: $SSL_CERT_PATH"
    fi
    log "  - Worker进程数: $NGINX_WORKER_PROCESSES"
    log "  - Worker连接数: $NGINX_WORKER_CONNECTIONS"
    log "  - 客户端最大请求体: $NGINX_CLIENT_MAX_BODY_SIZE"
    log "  - API后端: ${API_PROTOCOL}://${API_HOST}:${API_PORT}"
    log "  - Gzip压缩: $NGINX_GZIP"
    log "  - 缓存启用: $NGINX_CACHE_ENABLED"
    log "  - 安全头: $NGINX_SECURITY_HEADERS"
    log "  - 限流: $NGINX_RATE_LIMIT"
    
    log "启动Nginx..."
    
    # 启动Nginx
    exec nginx -g "daemon off;"
}

# ============================================================================
# 信号处理
# ============================================================================

# 优雅关闭处理
shutdown() {
    log "接收到关闭信号，正在优雅关闭Web服务..."
    
    # 发送quit信号给nginx主进程
    nginx -s quit
    
    log "Web 服务已关闭"
    exit 0
}

# 注册信号处理器
trap shutdown SIGTERM SIGINT

# ============================================================================
# 脚本执行
# ============================================================================

# 检查必要工具
command -v nc >/dev/null 2>&1 || log "WARNING: netcat 未安装，跳过服务等待"
command -v curl >/dev/null 2>&1 || log "WARNING: curl 未安装，跳过健康检查"
command -v nginx >/dev/null 2>&1 || error_exit "nginx 未安装"

# 执行主函数
main "$@"