#!/bin/bash
# 智能文档问答系统开发环境设置脚本
# 自动配置开发环境，包括依赖安装、数据库初始化、配置文件生成等

set -e

# ============================================================================
# 全局变量配置
# ============================================================================

# 脚本信息
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
LOG_FILE="$PROJECT_ROOT/logs/setup-dev.log"

# 开发环境配置
PYTHON_VERSION="3.11"
NODE_VERSION="18"
POETRY_VERSION="1.6.1"
DOCKER_COMPOSE_VERSION="2.20.0"

# 服务端口配置
API_PORT=8000
WEB_PORT=3000
POSTGRES_PORT=5432
REDIS_PORT=6379
ELASTICSEARCH_PORT=9200
FLOWER_PORT=5555
PGADMIN_PORT=5050

# 数据库配置
POSTGRES_DB="intelligent_qa_dev"
POSTGRES_USER="postgres"
POSTGRES_PASSWORD="dev_password_123"
REDIS_PASSWORD="dev_redis_123"

# 开发工具配置
INSTALL_VSCODE_EXTENSIONS=true
INSTALL_DEV_TOOLS=true
SETUP_PRE_COMMIT=true
SETUP_TESTING=true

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
        "SUCCESS")
            echo -e "${GREEN}[$timestamp] [SUCCESS]${NC} $message" | tee -a "$LOG_FILE"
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
    log "ERROR" "开发环境设置失败，请检查错误信息"
    exit $exit_code
}

# 设置错误陷阱
trap 'handle_error $LINENO' ERR

# 检查命令是否存在
check_command() {
    local cmd=$1
    if command -v "$cmd" >/dev/null 2>&1; then
        return 0
    else
        return 1
    fi
}

# 检查端口是否被占用
check_port() {
    local port=$1
    if lsof -Pi :"$port" -sTCP:LISTEN -t >/dev/null 2>&1; then
        return 0  # 端口被占用
    else
        return 1  # 端口空闲
    fi
}

# 等待用户确认
confirm() {
    local message=$1
    local default=${2:-"n"}
    
    if [ "$FORCE" = "true" ]; then
        return 0
    fi
    
    while true; do
        if [ "$default" = "y" ]; then
            read -p "$message [Y/n]: " -r response
            response=${response:-y}
        else
            read -p "$message [y/N]: " -r response
            response=${response:-n}
        fi
        
        case $response in
            [Yy]* ) return 0;;
            [Nn]* ) return 1;;
            * ) echo "请输入 y 或 n";;
        esac
    done
}

# 检测操作系统
detect_os() {
    if [[ "$OSTYPE" == "darwin"* ]]; then
        echo "macos"
    elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
        echo "linux"
    elif [[ "$OSTYPE" == "msys" ]] || [[ "$OSTYPE" == "cygwin" ]]; then
        echo "windows"
    else
        echo "unknown"
    fi
}

# ============================================================================
# 系统依赖检查和安装
# ============================================================================

# 检查系统依赖
check_system_dependencies() {
    log "INFO" "检查系统依赖..."
    
    local os=$(detect_os)
    local missing_deps=()
    
    # 检查基本工具
    local required_tools=("git" "curl" "wget" "unzip")
    
    for tool in "${required_tools[@]}"; do
        if ! check_command "$tool"; then
            missing_deps+=("$tool")
        fi
    done
    
    # 检查Docker
    if ! check_command "docker"; then
        missing_deps+=("docker")
    fi
    
    # 检查Docker Compose
    if ! check_command "docker-compose" && ! docker compose version >/dev/null 2>&1; then
        missing_deps+=("docker-compose")
    fi
    
    if [ ${#missing_deps[@]} -gt 0 ]; then
        log "WARN" "缺少以下依赖: ${missing_deps[*]}"
        
        if confirm "是否自动安装缺少的依赖?"; then
            install_system_dependencies "$os" "${missing_deps[@]}"
        else
            log "ERROR" "请手动安装缺少的依赖后重新运行脚本"
            exit 1
        fi
    else
        log "SUCCESS" "系统依赖检查通过"
    fi
}

# 安装系统依赖
install_system_dependencies() {
    local os=$1
    shift
    local deps=("$@")
    
    log "INFO" "安装系统依赖: ${deps[*]}"
    
    case $os in
        "macos")
            # 检查Homebrew
            if ! check_command "brew"; then
                log "INFO" "安装Homebrew..."
                /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
            fi
            
            # 安装依赖
            for dep in "${deps[@]}"; do
                case $dep in
                    "docker")
                        log "INFO" "安装Docker Desktop..."
                        brew install --cask docker
                        ;;
                    "docker-compose")
                        log "INFO" "安装Docker Compose..."
                        brew install docker-compose
                        ;;
                    *)
                        log "INFO" "安装 $dep..."
                        brew install "$dep"
                        ;;
                esac
            done
            ;;
        "linux")
            # 检测Linux发行版
            if [ -f /etc/debian_version ]; then
                # Debian/Ubuntu
                sudo apt-get update
                
                for dep in "${deps[@]}"; do
                    case $dep in
                        "docker")
                            log "INFO" "安装Docker..."
                            curl -fsSL https://get.docker.com -o get-docker.sh
                            sudo sh get-docker.sh
                            sudo usermod -aG docker "$USER"
                            rm get-docker.sh
                            ;;
                        "docker-compose")
                            log "INFO" "安装Docker Compose..."
                            sudo curl -L "https://github.com/docker/compose/releases/download/v$DOCKER_COMPOSE_VERSION/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
                            sudo chmod +x /usr/local/bin/docker-compose
                            ;;
                        *)
                            log "INFO" "安装 $dep..."
                            sudo apt-get install -y "$dep"
                            ;;
                    esac
                done
            elif [ -f /etc/redhat-release ]; then
                # RHEL/CentOS/Fedora
                for dep in "${deps[@]}"; do
                    case $dep in
                        "docker")
                            log "INFO" "安装Docker..."
                            curl -fsSL https://get.docker.com -o get-docker.sh
                            sudo sh get-docker.sh
                            sudo usermod -aG docker "$USER"
                            rm get-docker.sh
                            ;;
                        "docker-compose")
                            log "INFO" "安装Docker Compose..."
                            sudo curl -L "https://github.com/docker/compose/releases/download/v$DOCKER_COMPOSE_VERSION/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
                            sudo chmod +x /usr/local/bin/docker-compose
                            ;;
                        *)
                            log "INFO" "安装 $dep..."
                            sudo yum install -y "$dep" || sudo dnf install -y "$dep"
                            ;;
                    esac
                done
            fi
            ;;
        *)
            log "ERROR" "不支持的操作系统: $os"
            log "ERROR" "请手动安装以下依赖: ${deps[*]}"
            exit 1
            ;;
    esac
    
    log "SUCCESS" "系统依赖安装完成"
}

# ============================================================================
# Python环境设置
# ============================================================================

# 设置Python环境
setup_python_environment() {
    log "INFO" "设置Python开发环境..."
    
    # 检查Python版本
    if check_command "python3"; then
        local current_version=$(python3 --version | cut -d' ' -f2 | cut -d'.' -f1,2)
        log "INFO" "当前Python版本: $current_version"
        
        if [ "$current_version" != "$PYTHON_VERSION" ]; then
            log "WARN" "推荐Python版本: $PYTHON_VERSION，当前版本: $current_version"
        fi
    else
        log "ERROR" "未找到Python3，请先安装Python"
        exit 1
    fi
    
    # 安装Poetry
    if ! check_command "poetry"; then
        log "INFO" "安装Poetry..."
        curl -sSL https://install.python-poetry.org | python3 -
        
        # 添加Poetry到PATH
        export PATH="$HOME/.local/bin:$PATH"
        
        # 配置Poetry
        poetry config virtualenvs.create true
        poetry config virtualenvs.in-project true
    else
        log "INFO" "Poetry已安装: $(poetry --version)"
    fi
    
    # 进入项目目录
    cd "$PROJECT_ROOT"
    
    # 安装Python依赖
    if [ -f "pyproject.toml" ]; then
        log "INFO" "安装Python项目依赖..."
        poetry install --with dev,test
        
        # 激活虚拟环境
        log "INFO" "激活Poetry虚拟环境..."
        source "$(poetry env info --path)/bin/activate" || true
    else
        log "WARN" "未找到pyproject.toml文件，跳过Python依赖安装"
    fi
    
    log "SUCCESS" "Python环境设置完成"
}

# ============================================================================
# Node.js环境设置
# ============================================================================

# 设置Node.js环境
setup_nodejs_environment() {
    log "INFO" "设置Node.js开发环境..."
    
    # 检查Node.js
    if check_command "node"; then
        local current_version=$(node --version | cut -d'v' -f2 | cut -d'.' -f1)
        log "INFO" "当前Node.js版本: v$current_version"
        
        if [ "$current_version" -lt "$NODE_VERSION" ]; then
            log "WARN" "推荐Node.js版本: v$NODE_VERSION，当前版本: v$current_version"
        fi
    else
        log "INFO" "安装Node.js..."
        
        # 安装nvm
        if ! check_command "nvm"; then
            curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.0/install.sh | bash
            export NVM_DIR="$HOME/.nvm"
            [ -s "$NVM_DIR/nvm.sh" ] && \. "$NVM_DIR/nvm.sh"
        fi
        
        # 安装Node.js
        nvm install "$NODE_VERSION"
        nvm use "$NODE_VERSION"
        nvm alias default "$NODE_VERSION"
    fi
    
    # 检查npm
    if ! check_command "npm"; then
        log "ERROR" "npm未找到，请检查Node.js安装"
        exit 1
    fi
    
    # 安装yarn（可选）
    if ! check_command "yarn"; then
        log "INFO" "安装Yarn..."
        npm install -g yarn
    fi
    
    # 安装前端依赖
    local frontend_dir="$PROJECT_ROOT/frontend"
    if [ -d "$frontend_dir" ] && [ -f "$frontend_dir/package.json" ]; then
        log "INFO" "安装前端依赖..."
        cd "$frontend_dir"
        
        if [ -f "yarn.lock" ]; then
            yarn install
        else
            npm install
        fi
        
        cd "$PROJECT_ROOT"
    else
        log "WARN" "未找到前端项目，跳过前端依赖安装"
    fi
    
    log "SUCCESS" "Node.js环境设置完成"
}

# ============================================================================
# 配置文件生成
# ============================================================================

# 生成环境配置文件
generate_env_files() {
    log "INFO" "生成环境配置文件..."
    
    # 生成主环境配置文件
    local env_file="$PROJECT_ROOT/.env"
    if [ ! -f "$env_file" ]; then
        log "INFO" "创建 .env 文件..."
        cat > "$env_file" << EOF
# 智能文档问答系统开发环境配置
# 生成时间: $(date)

# ============================================================================
# 应用配置
# ============================================================================
ENVIRONMENT=development
DEBUG=true
SECRET_KEY=$(openssl rand -hex 32)
API_HOST=0.0.0.0
API_PORT=$API_PORT
WEB_PORT=$WEB_PORT

# ============================================================================
# 数据库配置
# ============================================================================
POSTGRES_HOST=localhost
POSTGRES_PORT=$POSTGRES_PORT
POSTGRES_DB=$POSTGRES_DB
POSTGRES_USER=$POSTGRES_USER
POSTGRES_PASSWORD=$POSTGRES_PASSWORD
DATABASE_URL=postgresql://$POSTGRES_USER:$POSTGRES_PASSWORD@localhost:$POSTGRES_PORT/$POSTGRES_DB

# ============================================================================
# Redis配置
# ============================================================================
REDIS_HOST=localhost
REDIS_PORT=$REDIS_PORT
REDIS_PASSWORD=$REDIS_PASSWORD
REDIS_URL=redis://:$REDIS_PASSWORD@localhost:$REDIS_PORT/0

# ============================================================================
# Elasticsearch配置
# ============================================================================
ELASTICSEARCH_HOST=localhost
ELASTICSEARCH_PORT=$ELASTICSEARCH_PORT
ELASTICSEARCH_URL=http://localhost:$ELASTICSEARCH_PORT
ELASTICSEARCH_INDEX_PREFIX=intelligent_qa_dev

# ============================================================================
# Celery配置
# ============================================================================
CELERY_BROKER_URL=redis://:$REDIS_PASSWORD@localhost:$REDIS_PORT/1
CELERY_RESULT_BACKEND=redis://:$REDIS_PASSWORD@localhost:$REDIS_PORT/2
FLOWER_PORT=$FLOWER_PORT

# ============================================================================
# 文件存储配置
# ============================================================================
UPLOAD_DIR=./uploads
MAX_FILE_SIZE=100MB
ALLOWED_EXTENSIONS=pdf,doc,docx,txt,md

# ============================================================================
# 日志配置
# ============================================================================
LOG_LEVEL=DEBUG
LOG_DIR=./logs
LOG_MAX_SIZE=100MB
LOG_BACKUP_COUNT=5

# ============================================================================
# AI模型配置
# ============================================================================
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_MODEL=gpt-3.5-turbo
EMBEDDING_MODEL=text-embedding-ada-002
MAX_TOKENS=4000
TEMPERATURE=0.7

# ============================================================================
# 开发工具配置
# ============================================================================
PGADMIN_PORT=$PGADMIN_PORT
PGADMIN_EMAIL=admin@example.com
PGADMIN_PASSWORD=admin123

# ============================================================================
# 测试配置
# ============================================================================
TEST_DATABASE_URL=postgresql://$POSTGRES_USER:$POSTGRES_PASSWORD@localhost:$POSTGRES_PORT/${POSTGRES_DB}_test
TEST_REDIS_URL=redis://:$REDIS_PASSWORD@localhost:$REDIS_PORT/15

EOF
        log "SUCCESS" "已创建 .env 文件"
    else
        log "INFO" ".env 文件已存在，跳过创建"
    fi
    
    # 生成开发环境覆盖配置
    local dev_override="$PROJECT_ROOT/docker-compose.dev.yml"
    if [ ! -f "$dev_override" ]; then
        log "INFO" "创建开发环境Docker Compose覆盖文件..."
        cat > "$dev_override" << EOF
# 开发环境Docker Compose覆盖配置
version: '3.8'

services:
  api:
    build:
      target: development
    volumes:
      - ./src:/app/src:cached
      - ./tests:/app/tests:cached
      - ./logs:/app/logs:cached
    environment:
      - DEBUG=true
      - LOG_LEVEL=DEBUG
    ports:
      - "$API_PORT:8000"
    command: >
      sh -c "poetry run uvicorn src.main:app
             --host 0.0.0.0
             --port 8000
             --reload
             --reload-dir src"

  web:
    build:
      target: development
    volumes:
      - ./frontend/src:/app/src:cached
      - ./frontend/public:/app/public:cached
    environment:
      - NODE_ENV=development
      - CHOKIDAR_USEPOLLING=true
    ports:
      - "$WEB_PORT:3000"
    command: npm run dev

  postgres:
    ports:
      - "$POSTGRES_PORT:5432"
    environment:
      - POSTGRES_DB=$POSTGRES_DB
      - POSTGRES_USER=$POSTGRES_USER
      - POSTGRES_PASSWORD=$POSTGRES_PASSWORD
    volumes:
      - postgres_dev_data:/var/lib/postgresql/data
      - ./scripts/init-db.sql:/docker-entrypoint-initdb.d/init-db.sql

  redis:
    ports:
      - "$REDIS_PORT:6379"
    command: redis-server --requirepass $REDIS_PASSWORD

  elasticsearch:
    ports:
      - "$ELASTICSEARCH_PORT:9200"
    environment:
      - discovery.type=single-node
      - "ES_JAVA_OPTS=-Xms512m -Xmx512m"
      - xpack.security.enabled=false

  flower:
    ports:
      - "$FLOWER_PORT:5555"
    environment:
      - CELERY_BROKER_URL=redis://:$REDIS_PASSWORD@redis:6379/1

  pgadmin:
    image: dpage/pgadmin4:latest
    container_name: intelligent_qa_pgadmin_dev
    environment:
      - PGADMIN_DEFAULT_EMAIL=$PGADMIN_EMAIL
      - PGADMIN_DEFAULT_PASSWORD=$PGADMIN_PASSWORD
    ports:
      - "$PGADMIN_PORT:80"
    volumes:
      - pgadmin_dev_data:/var/lib/pgadmin
    depends_on:
      - postgres
    networks:
      - intelligent_qa_network

volumes:
  postgres_dev_data:
  pgadmin_dev_data:

EOF
        log "SUCCESS" "已创建开发环境覆盖配置"
    else
        log "INFO" "开发环境覆盖配置已存在，跳过创建"
    fi
}

# 生成数据库初始化脚本
generate_db_init_script() {
    log "INFO" "生成数据库初始化脚本..."
    
    local init_script="$PROJECT_ROOT/scripts/init-db.sql"
    if [ ! -f "$init_script" ]; then
        mkdir -p "$(dirname "$init_script")"
        
        cat > "$init_script" << EOF
-- 智能文档问答系统数据库初始化脚本
-- 生成时间: $(date)

-- 创建开发数据库
CREATE DATABASE IF NOT EXISTS $POSTGRES_DB;

-- 创建测试数据库
CREATE DATABASE IF NOT EXISTS ${POSTGRES_DB}_test;

-- 创建扩展
\c $POSTGRES_DB;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";
CREATE EXTENSION IF NOT EXISTS "btree_gin";

\c ${POSTGRES_DB}_test;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";
CREATE EXTENSION IF NOT EXISTS "btree_gin";

-- 创建开发用户（如果需要）
-- CREATE USER dev_user WITH PASSWORD 'dev_password';
-- GRANT ALL PRIVILEGES ON DATABASE $POSTGRES_DB TO dev_user;
-- GRANT ALL PRIVILEGES ON DATABASE ${POSTGRES_DB}_test TO dev_user;

EOF
        log "SUCCESS" "已创建数据库初始化脚本"
    else
        log "INFO" "数据库初始化脚本已存在，跳过创建"
    fi
}

# ============================================================================
# 开发工具设置
# ============================================================================

# 设置代码质量工具
setup_code_quality_tools() {
    if [ "$SETUP_PRE_COMMIT" != "true" ]; then
        return 0
    fi
    
    log "INFO" "设置代码质量工具..."
    
    cd "$PROJECT_ROOT"
    
    # 安装pre-commit
    if ! check_command "pre-commit"; then
        log "INFO" "安装pre-commit..."
        poetry run pip install pre-commit
    fi
    
    # 创建pre-commit配置
    local precommit_config="$PROJECT_ROOT/.pre-commit-config.yaml"
    if [ ! -f "$precommit_config" ]; then
        log "INFO" "创建pre-commit配置..."
        cat > "$precommit_config" << EOF
# Pre-commit配置文件
repos:
  # Python代码格式化
  - repo: https://github.com/psf/black
    rev: 23.7.0
    hooks:
      - id: black
        language_version: python3
        args: [--line-length=88]

  # Python导入排序
  - repo: https://github.com/pycqa/isort
    rev: 5.12.0
    hooks:
      - id: isort
        args: [--profile=black]

  # Python代码检查
  - repo: https://github.com/pycqa/flake8
    rev: 6.0.0
    hooks:
      - id: flake8
        args: [--max-line-length=88, --extend-ignore=E203,W503]

  # Python类型检查
  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.5.1
    hooks:
      - id: mypy
        additional_dependencies: [types-all]

  # 通用检查
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v4.4.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-json
      - id: check-toml
      - id: check-merge-conflict
      - id: check-added-large-files
        args: [--maxkb=1000]
      - id: debug-statements
      - id: check-docstring-first

  # JavaScript/TypeScript格式化
  - repo: https://github.com/pre-commit/mirrors-prettier
    rev: v3.0.0
    hooks:
      - id: prettier
        files: \.(js|jsx|ts|tsx|json|css|scss|md)$

  # JavaScript/TypeScript检查
  - repo: https://github.com/pre-commit/mirrors-eslint
    rev: v8.44.0
    hooks:
      - id: eslint
        files: \.(js|jsx|ts|tsx)$
        additional_dependencies:
          - eslint@8.44.0
          - '@typescript-eslint/eslint-plugin@6.0.0'
          - '@typescript-eslint/parser@6.0.0'

  # Docker文件检查
  - repo: https://github.com/hadolint/hadolint
    rev: v2.12.0
    hooks:
      - id: hadolint-docker
        args: [--ignore, DL3008, --ignore, DL3009]

  # Shell脚本检查
  - repo: https://github.com/shellcheck-py/shellcheck-py
    rev: v0.9.0.5
    hooks:
      - id: shellcheck

EOF
        
        # 安装pre-commit hooks
        poetry run pre-commit install
        
        log "SUCCESS" "已设置pre-commit hooks"
    else
        log "INFO" "pre-commit配置已存在，跳过创建"
    fi
}

# 设置VS Code扩展
setup_vscode_extensions() {
    if [ "$INSTALL_VSCODE_EXTENSIONS" != "true" ]; then
        return 0
    fi
    
    log "INFO" "设置VS Code开发环境..."
    
    # 检查VS Code
    if ! check_command "code"; then
        log "WARN" "VS Code未安装或未添加到PATH，跳过扩展安装"
        return 0
    fi
    
    # 创建VS Code配置目录
    local vscode_dir="$PROJECT_ROOT/.vscode"
    mkdir -p "$vscode_dir"
    
    # 创建扩展推荐列表
    local extensions_file="$vscode_dir/extensions.json"
    if [ ! -f "$extensions_file" ]; then
        log "INFO" "创建VS Code扩展推荐列表..."
        cat > "$extensions_file" << EOF
{
  "recommendations": [
    "ms-python.python",
    "ms-python.black-formatter",
    "ms-python.isort",
    "ms-python.flake8",
    "ms-python.mypy-type-checker",
    "ms-vscode.vscode-typescript-next",
    "bradlc.vscode-tailwindcss",
    "esbenp.prettier-vscode",
    "dbaeumer.vscode-eslint",
    "ms-vscode.vscode-json",
    "redhat.vscode-yaml",
    "ms-vscode-remote.remote-containers",
    "ms-azuretools.vscode-docker",
    "GitLab.gitlab-workflow",
    "eamodio.gitlens",
    "ms-vscode.test-adapter-converter",
    "ms-python.pytest",
    "hbenl.vscode-test-explorer",
    "ms-vscode.makefile-tools",
    "ms-vscode.powershell",
    "redhat.vscode-xml",
    "ms-vscode.hexeditor"
  ]
}
EOF
    fi
    
    # 创建VS Code设置
    local settings_file="$vscode_dir/settings.json"
    if [ ! -f "$settings_file" ]; then
        log "INFO" "创建VS Code工作区设置..."
        cat > "$settings_file" << EOF
{
  "python.defaultInterpreterPath": "./venv/bin/python",
  "python.formatting.provider": "black",
  "python.linting.enabled": true,
  "python.linting.flake8Enabled": true,
  "python.linting.mypyEnabled": true,
  "python.testing.pytestEnabled": true,
  "python.testing.unittestEnabled": false,
  "python.testing.pytestArgs": [
    "tests"
  ],
  "editor.formatOnSave": true,
  "editor.codeActionsOnSave": {
    "source.organizeImports": true
  },
  "files.exclude": {
    "**/__pycache__": true,
    "**/.pytest_cache": true,
    "**/.mypy_cache": true,
    "**/node_modules": true,
    "**/.git": true,
    "**/.DS_Store": true,
    "**/venv": true,
    "**/.venv": true
  },
  "typescript.preferences.importModuleSpecifier": "relative",
  "eslint.workingDirectories": ["frontend"],
  "prettier.configPath": "frontend/.prettierrc",
  "docker.showStartPage": false,
  "git.autofetch": true,
  "terminal.integrated.defaultProfile.osx": "zsh",
  "terminal.integrated.defaultProfile.linux": "bash"
}
EOF
    fi
    
    # 创建启动配置
    local launch_file="$vscode_dir/launch.json"
    if [ ! -f "$launch_file" ]; then
        log "INFO" "创建VS Code调试配置..."
        cat > "$launch_file" << EOF
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Python: FastAPI",
      "type": "python",
      "request": "launch",
      "program": "${workspaceFolder}/src/main.py",
      "console": "integratedTerminal",
      "env": {
        "PYTHONPATH": "${workspaceFolder}"
      },
      "args": []
    },
    {
      "name": "Python: Pytest",
      "type": "python",
      "request": "launch",
      "module": "pytest",
      "args": [
        "tests/",
        "-v"
      ],
      "console": "integratedTerminal",
      "env": {
        "PYTHONPATH": "${workspaceFolder}"
      }
    },
    {
      "name": "Attach to Docker",
      "type": "python",
      "request": "attach",
      "connect": {
        "host": "localhost",
        "port": 5678
      },
      "pathMappings": [
        {
          "localRoot": "${workspaceFolder}",
          "remoteRoot": "/app"
        }
      ]
    }
  ]
}
EOF
    fi
    
    # 安装推荐的扩展
    if confirm "是否安装推荐的VS Code扩展?"; then
        log "INFO" "安装VS Code扩展..."
        
        local extensions=(
            "ms-python.python"
            "ms-python.black-formatter"
            "ms-python.isort"
            "ms-python.flake8"
            "ms-vscode.vscode-typescript-next"
            "esbenp.prettier-vscode"
            "dbaeumer.vscode-eslint"
            "ms-azuretools.vscode-docker"
            "eamodio.gitlens"
        )
        
        for ext in "${extensions[@]}"; do
            log "INFO" "安装扩展: $ext"
            code --install-extension "$ext" --force || true
        done
    fi
    
    log "SUCCESS" "VS Code开发环境设置完成"
}

# ============================================================================
# 服务启动和初始化
# ============================================================================

# 检查端口冲突
check_port_conflicts() {
    log "INFO" "检查端口冲突..."
    
    local ports=($API_PORT $WEB_PORT $POSTGRES_PORT $REDIS_PORT $ELASTICSEARCH_PORT $FLOWER_PORT $PGADMIN_PORT)
    local conflicts=()
    
    for port in "${ports[@]}"; do
        if check_port "$port"; then
            conflicts+=("$port")
        fi
    done
    
    if [ ${#conflicts[@]} -gt 0 ]; then
        log "WARN" "以下端口被占用: ${conflicts[*]}"
        
        if confirm "是否继续？这可能导致服务启动失败"; then
            return 0
        else
            log "ERROR" "请释放被占用的端口后重新运行脚本"
            exit 1
        fi
    else
        log "SUCCESS" "端口检查通过"
    fi
}

# 启动开发服务
start_development_services() {
    log "INFO" "启动开发服务..."
    
    cd "$PROJECT_ROOT"
    
    # 构建并启动服务
    log "INFO" "构建Docker镜像..."
    docker-compose -f docker-compose.yml -f docker-compose.dev.yml build
    
    log "INFO" "启动服务容器..."
    docker-compose -f docker-compose.yml -f docker-compose.dev.yml up -d
    
    # 等待服务启动
    log "INFO" "等待服务启动..."
    sleep 10
    
    # 检查服务状态
    local services=("postgres" "redis" "elasticsearch")
    for service in "${services[@]}"; do
        if docker-compose ps "$service" | grep -q "Up"; then
            log "SUCCESS" "服务 $service 启动成功"
        else
            log "ERROR" "服务 $service 启动失败"
        fi
    done
    
    # 运行数据库迁移
    log "INFO" "运行数据库迁移..."
    docker-compose -f docker-compose.yml -f docker-compose.dev.yml exec -T api poetry run alembic upgrade head || {
        log "WARN" "数据库迁移失败，可能是首次运行"
    }
    
    log "SUCCESS" "开发服务启动完成"
}

# 初始化开发数据
init_development_data() {
    log "INFO" "初始化开发数据..."
    
    # 创建测试用户
    log "INFO" "创建测试用户..."
    docker-compose -f docker-compose.yml -f docker-compose.dev.yml exec -T api poetry run python -c "
import asyncio
from src.core.database import get_db
from src.models.user import User
from src.core.security import get_password_hash

async def create_test_user():
    async for db in get_db():
        # 检查是否已存在测试用户
        existing_user = await db.execute('SELECT id FROM users WHERE email = \\'test@example.com\\'')
        if existing_user.fetchone():
            print('测试用户已存在')
            return
        
        # 创建测试用户
        user_data = {
            'email': 'test@example.com',
            'username': 'testuser',
            'hashed_password': get_password_hash('testpassword'),
            'is_active': True,
            'is_superuser': False
        }
        
        await db.execute(
            'INSERT INTO users (email, username, hashed_password, is_active, is_superuser) VALUES (:email, :username, :hashed_password, :is_active, :is_superuser)',
            user_data
        )
        await db.commit()
        print('测试用户创建成功')

asyncio.run(create_test_user())
" || log "WARN" "测试用户创建失败"
    
    # 创建示例文档
    log "INFO" "创建示例文档..."
    local sample_doc="$PROJECT_ROOT/uploads/sample.txt"
    mkdir -p "$(dirname "$sample_doc")"
    
    if [ ! -f "$sample_doc" ]; then
        cat > "$sample_doc" << EOF
智能文档问答系统示例文档

这是一个示例文档，用于测试智能文档问答系统的功能。

系统特性：
1. 文档上传和解析
2. 智能问答
3. 语义搜索
4. 多格式支持

技术栈：
- 后端：Python + FastAPI
- 前端：React + TypeScript
- 数据库：PostgreSQL + Redis + Elasticsearch
- AI：OpenAI GPT + Embeddings

使用方法：
1. 上传文档
2. 等待处理完成
3. 提出问题
4. 获得智能回答

这个系统可以帮助用户快速从大量文档中获取所需信息。
EOF
        log "SUCCESS" "已创建示例文档"
    fi
    
    log "SUCCESS" "开发数据初始化完成"
}

# ============================================================================
# 验证和测试
# ============================================================================

# 运行健康检查
run_health_checks() {
    log "INFO" "运行系统健康检查..."
    
    local health_checks=(
        "http://localhost:$API_PORT/health"
        "http://localhost:$WEB_PORT"
        "http://localhost:$ELASTICSEARCH_PORT"
        "http://localhost:$FLOWER_PORT"
        "http://localhost:$PGADMIN_PORT"
    )
    
    for url in "${health_checks[@]}"; do
        log "INFO" "检查: $url"
        
        local response=$(curl -s -o /dev/null -w "%{http_code}" "$url" 2>/dev/null || echo "000")
        
        if [ "$response" = "200" ] || [ "$response" = "302" ]; then
            log "SUCCESS" "$url - 健康 (HTTP $response)"
        else
            log "WARN" "$url - 不可用 (HTTP $response)"
        fi
    done
}

# 运行基础测试
run_basic_tests() {
    if [ "$SETUP_TESTING" != "true" ]; then
        return 0
    fi
    
    log "INFO" "运行基础测试..."
    
    cd "$PROJECT_ROOT"
    
    # 运行Python测试
    if [ -d "tests" ]; then
        log "INFO" "运行Python单元测试..."
        poetry run pytest tests/ -v --tb=short || {
            log "WARN" "部分Python测试失败"
        }
    fi
    
    # 运行前端测试
    local frontend_dir="$PROJECT_ROOT/frontend"
    if [ -d "$frontend_dir" ] && [ -f "$frontend_dir/package.json" ]; then
        log "INFO" "运行前端测试..."
        cd "$frontend_dir"
        
        if [ -f "yarn.lock" ]; then
            yarn test --watchAll=false || {
                log "WARN" "部分前端测试失败"
            }
        else
            npm test -- --watchAll=false || {
                log "WARN" "部分前端测试失败"
            }
        fi
        
        cd "$PROJECT_ROOT"
    fi
    
    log "SUCCESS" "基础测试完成"
}

# ============================================================================
# 主要设置函数
# ============================================================================

# 完整开发环境设置
full_setup() {
    log "INFO" "开始完整开发环境设置..."
    
    # 系统检查
    check_system_dependencies
    check_port_conflicts
    
    # 环境设置
    setup_python_environment
    setup_nodejs_environment
    
    # 配置生成
    generate_env_files
    generate_db_init_script
    
    # 开发工具
    setup_code_quality_tools
    setup_vscode_extensions
    
    # 服务启动
    start_development_services
    init_development_data
    
    # 验证
    sleep 5  # 等待服务完全启动
    run_health_checks
    run_basic_tests
    
    log "SUCCESS" "开发环境设置完成！"
    
    # 显示访问信息
    show_access_info
}

# 显示访问信息
show_access_info() {
    cat << EOF

${GREEN}=============================================================================
🎉 智能文档问答系统开发环境设置完成！
=============================================================================${NC}

${CYAN}📋 服务访问信息:${NC}
  • API服务:        http://localhost:$API_PORT
  • Web界面:        http://localhost:$WEB_PORT
  • API文档:        http://localhost:$API_PORT/docs
  • Flower监控:     http://localhost:$FLOWER_PORT
  • PgAdmin:        http://localhost:$PGADMIN_PORT
  • Elasticsearch:  http://localhost:$ELASTICSEARCH_PORT

${CYAN}🔑 默认登录信息:${NC}
  • 测试用户:       test@example.com / testpassword
  • PgAdmin:        admin@example.com / admin123

${CYAN}🛠️ 开发命令:${NC}
  • 启动服务:       make dev-up
  • 停止服务:       make dev-down
  • 查看日志:       make logs
  • 运行测试:       make test
  • 代码格式化:     make format
  • 代码检查:       make lint

${CYAN}📁 重要目录:${NC}
  • 源代码:         ./src/
  • 前端代码:       ./frontend/src/
  • 测试代码:       ./tests/
  • 上传文件:       ./uploads/
  • 日志文件:       ./logs/

${YELLOW}💡 提示:${NC}
  • 使用 'make help' 查看所有可用命令
  • 修改 .env 文件来调整配置
  • 使用 VS Code 打开项目获得最佳开发体验
  • 查看 README.md 了解更多信息

${GREEN}开始愉快的开发吧！ 🚀${NC}

EOF
}

# ============================================================================
# 命令行参数处理
# ============================================================================

# 显示帮助
show_help() {
    cat << EOF
智能文档问答系统开发环境设置脚本

用法: $0 [命令] [选项]

命令:
  full                完整开发环境设置 (默认)
  deps                仅检查和安装系统依赖
  python              仅设置Python环境
  nodejs              仅设置Node.js环境
  config              仅生成配置文件
  tools               仅设置开发工具
  services            仅启动开发服务
  test                仅运行测试
  health              仅运行健康检查

选项:
  --force             强制执行，不询问确认
  --no-vscode         跳过VS Code扩展安装
  --no-precommit      跳过pre-commit设置
  --no-testing        跳过测试设置
  --no-dev-tools      跳过开发工具安装
  --python-version VER Python版本 (默认: $PYTHON_VERSION)
  --node-version VER  Node.js版本 (默认: $NODE_VERSION)
  --api-port PORT     API服务端口 (默认: $API_PORT)
  --web-port PORT     Web服务端口 (默认: $WEB_PORT)
  --debug             启用调试模式
  -h, --help          显示此帮助信息

示例:
  # 完整设置
  $0
  
  # 仅设置Python环境
  $0 python
  
  # 强制完整设置
  $0 full --force
  
  # 自定义端口设置
  $0 --api-port 8080 --web-port 3001

EOF
}

# 解析命令行参数
parse_arguments() {
    COMMAND="${1:-full}"
    shift || true
    
    while [[ $# -gt 0 ]]; do
        case $1 in
            --force)
                FORCE="true"
                shift
                ;;
            --no-vscode)
                INSTALL_VSCODE_EXTENSIONS="false"
                shift
                ;;
            --no-precommit)
                SETUP_PRE_COMMIT="false"
                shift
                ;;
            --no-testing)
                SETUP_TESTING="false"
                shift
                ;;
            --no-dev-tools)
                INSTALL_DEV_TOOLS="false"
                shift
                ;;
            --python-version)
                PYTHON_VERSION="$2"
                shift 2
                ;;
            --node-version)
                NODE_VERSION="$2"
                shift 2
                ;;
            --api-port)
                API_PORT="$2"
                shift 2
                ;;
            --web-port)
                WEB_PORT="$2"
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
    mkdir -p "$(dirname "$LOG_FILE")"
    
    log "INFO" "开始执行开发环境设置命令: $COMMAND"
    log "INFO" "项目根目录: $PROJECT_ROOT"
    log "INFO" "操作系统: $(detect_os)"
    
    case $COMMAND in
        "full")
            full_setup
            ;;
        "deps")
            check_system_dependencies
            ;;
        "python")
            setup_python_environment
            ;;
        "nodejs")
            setup_nodejs_environment
            ;;
        "config")
            generate_env_files
            generate_db_init_script
            ;;
        "tools")
            setup_code_quality_tools
            setup_vscode_extensions
            ;;
        "services")
            check_port_conflicts
            start_development_services
            init_development_data
            ;;
        "test")
            run_basic_tests
            ;;
        "health")
            run_health_checks
            ;;
        *)
            log "ERROR" "未知命令: $COMMAND"
            show_help
            exit 1
            ;;
    esac
    
    log "INFO" "开发环境设置命令执行完成"
}

# ============================================================================
# 脚本入口
# ============================================================================

# 解析参数并执行主函数
parse_arguments "$@"
main