# Makefile for 智能文档问答系统
# 提供便捷的项目管理命令

# 项目配置
PROJECT_NAME := intelligent-qa-system
PYTHON := python3
PIP := pip3
PYTEST := pytest
DOCKER := docker
DOCKER_COMPOSE := docker-compose

# 目录配置
SRC_DIR := src
TESTS_DIR := tests
DOCS_DIR := docs
REPORTS_DIR := reports
LOGS_DIR := logs
DATA_DIR := data
CONFIG_DIR := config
SCRIPTS_DIR := scripts

# 虚拟环境配置
VENV_DIR := venv
VENV_ACTIVATE := $(VENV_DIR)/bin/activate

# 数据库配置
DB_NAME := intelligent_qa
DB_TEST_NAME := intelligent_qa_test
DB_USER := postgres
DB_HOST := localhost
DB_PORT := 5432

# Redis配置
REDIS_HOST := localhost
REDIS_PORT := 6379
REDIS_DB := 0
REDIS_TEST_DB := 1

# 服务配置
API_HOST := 0.0.0.0
API_PORT := 8000
WEB_HOST := 0.0.0.0
WEB_PORT := 3000

# Docker配置
DOCKER_IMAGE := $(PROJECT_NAME)
DOCKER_TAG := latest
DOCKER_REGISTRY := localhost:5000

# 颜色定义
RED := \033[31m
GREEN := \033[32m
YELLOW := \033[33m
BLUE := \033[34m
MAGENTA := \033[35m
CYAN := \033[36m
WHITE := \033[37m
RESET := \033[0m

# 默认目标
.DEFAULT_GOAL := help

# 帮助信息
.PHONY: help
help: ## 显示帮助信息
	@echo "$(CYAN)智能文档问答系统 - 项目管理命令$(RESET)"
	@echo ""
	@echo "$(YELLOW)环境管理:$(RESET)"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | grep -E '(setup|install|clean|venv)' | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(GREEN)%-20s$(RESET) %s\n", $$1, $$2}'
	@echo ""
	@echo "$(YELLOW)开发工具:$(RESET)"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | grep -E '(dev|run|serve|watch)' | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(GREEN)%-20s$(RESET) %s\n", $$1, $$2}'
	@echo ""
	@echo "$(YELLOW)测试相关:$(RESET)"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | grep -E '(test|coverage|benchmark)' | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(GREEN)%-20s$(RESET) %s\n", $$1, $$2}'
	@echo ""
	@echo "$(YELLOW)代码质量:$(RESET)"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | grep -E '(lint|format|check|security)' | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(GREEN)%-20s$(RESET) %s\n", $$1, $$2}'
	@echo ""
	@echo "$(YELLOW)数据库:$(RESET)"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | grep -E '(db|migrate|seed)' | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(GREEN)%-20s$(RESET) %s\n", $$1, $$2}'
	@echo ""
	@echo "$(YELLOW)部署相关:$(RESET)"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | grep -E '(build|deploy|docker|k8s)' | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(GREEN)%-20s$(RESET) %s\n", $$1, $$2}'
	@echo ""
	@echo "$(YELLOW)文档相关:$(RESET)"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | grep -E '(docs|api-docs)' | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(GREEN)%-20s$(RESET) %s\n", $$1, $$2}'
	@echo ""

# ============================================================================
# 环境管理
# ============================================================================

.PHONY: setup
setup: ## 初始化项目环境
	@echo "$(CYAN)🚀 初始化项目环境...$(RESET)"
	@$(MAKE) venv
	@$(MAKE) install
	@$(MAKE) setup-dirs
	@$(MAKE) setup-git
	@echo "$(GREEN)✅ 项目环境初始化完成$(RESET)"

.PHONY: venv
venv: ## 创建虚拟环境
	@echo "$(CYAN)📦 创建虚拟环境...$(RESET)"
	@if [ ! -d "$(VENV_DIR)" ]; then \
		$(PYTHON) -m venv $(VENV_DIR); \
		echo "$(GREEN)✅ 虚拟环境创建完成$(RESET)"; \
	else \
		echo "$(YELLOW)⚠️ 虚拟环境已存在$(RESET)"; \
	fi

.PHONY: install
install: ## 安装项目依赖
	@echo "$(CYAN)📥 安装项目依赖...$(RESET)"
	@. $(VENV_ACTIVATE) && $(PIP) install --upgrade pip
	@. $(VENV_ACTIVATE) && $(PIP) install -r requirements.txt
	@. $(VENV_ACTIVATE) && $(PIP) install -r requirements-dev.txt
	@echo "$(GREEN)✅ 依赖安装完成$(RESET)"

.PHONY: install-prod
install-prod: ## 安装生产环境依赖
	@echo "$(CYAN)📥 安装生产环境依赖...$(RESET)"
	@. $(VENV_ACTIVATE) && $(PIP) install --upgrade pip
	@. $(VENV_ACTIVATE) && $(PIP) install -r requirements.txt
	@echo "$(GREEN)✅ 生产环境依赖安装完成$(RESET)"

.PHONY: setup-dirs
setup-dirs: ## 创建项目目录结构
	@echo "$(CYAN)📁 创建项目目录结构...$(RESET)"
	@mkdir -p $(REPORTS_DIR) $(LOGS_DIR) $(DATA_DIR) $(CONFIG_DIR) $(SCRIPTS_DIR)
	@mkdir -p $(TESTS_DIR)/logs $(TESTS_DIR)/data $(TESTS_DIR)/fixtures
	@mkdir -p $(DOCS_DIR)/api $(DOCS_DIR)/user $(DOCS_DIR)/dev
	@mkdir -p data/uploads data/exports data/backups
	@mkdir -p logs/api logs/worker logs/scheduler
	@echo "$(GREEN)✅ 目录结构创建完成$(RESET)"

.PHONY: setup-git
setup-git: ## 设置Git钩子
	@echo "$(CYAN)🔧 设置Git钩子...$(RESET)"
	@if [ -d ".git" ]; then \
		cp scripts/git-hooks/* .git/hooks/ 2>/dev/null || true; \
		chmod +x .git/hooks/* 2>/dev/null || true; \
		echo "$(GREEN)✅ Git钩子设置完成$(RESET)"; \
	else \
		echo "$(YELLOW)⚠️ 不是Git仓库，跳过钩子设置$(RESET)"; \
	fi

.PHONY: clean
clean: ## 清理项目文件
	@echo "$(CYAN)🧹 清理项目文件...$(RESET)"
	@find . -type f -name "*.pyc" -delete
	@find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	@rm -rf build/ dist/ .coverage htmlcov/ .pytest_cache/
	@rm -rf $(REPORTS_DIR)/* $(LOGS_DIR)/* 2>/dev/null || true
	@echo "$(GREEN)✅ 清理完成$(RESET)"

.PHONY: clean-all
clean-all: clean ## 深度清理（包括虚拟环境）
	@echo "$(CYAN)🧹 深度清理...$(RESET)"
	@rm -rf $(VENV_DIR)
	@echo "$(GREEN)✅ 深度清理完成$(RESET)"

# ============================================================================
# 开发工具
# ============================================================================

.PHONY: dev
dev: ## 启动开发环境
	@echo "$(CYAN)🚀 启动开发环境...$(RESET)"
	@$(MAKE) db-start
	@$(MAKE) redis-start
	@$(MAKE) run-api &
	@$(MAKE) run-web &
	@echo "$(GREEN)✅ 开发环境启动完成$(RESET)"
	@echo "$(YELLOW)API服务: http://$(API_HOST):$(API_PORT)$(RESET)"
	@echo "$(YELLOW)Web服务: http://$(WEB_HOST):$(WEB_PORT)$(RESET)"

.PHONY: run-api
run-api: ## 启动API服务
	@echo "$(CYAN)🚀 启动API服务...$(RESET)"
	@. $(VENV_ACTIVATE) && cd $(SRC_DIR) && uvicorn main:app --host $(API_HOST) --port $(API_PORT) --reload

.PHONY: run-web
run-web: ## 启动Web服务
	@echo "$(CYAN)🚀 启动Web服务...$(RESET)"
	@cd web && npm run dev

.PHONY: run-worker
run-worker: ## 启动后台任务工作器
	@echo "$(CYAN)🚀 启动后台任务工作器...$(RESET)"
	@. $(VENV_ACTIVATE) && cd $(SRC_DIR) && celery -A core.celery worker --loglevel=info

.PHONY: run-scheduler
run-scheduler: ## 启动任务调度器
	@echo "$(CYAN)🚀 启动任务调度器...$(RESET)"
	@. $(VENV_ACTIVATE) && cd $(SRC_DIR) && celery -A core.celery beat --loglevel=info

.PHONY: run-flower
run-flower: ## 启动Celery监控面板
	@echo "$(CYAN)🚀 启动Celery监控面板...$(RESET)"
	@. $(VENV_ACTIVATE) && cd $(SRC_DIR) && celery -A core.celery flower

.PHONY: shell
shell: ## 启动Python交互式shell
	@echo "$(CYAN)🐍 启动Python shell...$(RESET)"
	@. $(VENV_ACTIVATE) && cd $(SRC_DIR) && python -i -c "from main import app; from core.database import get_db"

.PHONY: jupyter
jupyter: ## 启动Jupyter Notebook
	@echo "$(CYAN)📓 启动Jupyter Notebook...$(RESET)"
	@. $(VENV_ACTIVATE) && jupyter notebook --ip=0.0.0.0 --port=8888 --no-browser

.PHONY: watch
watch: ## 监控文件变化并自动重启
	@echo "$(CYAN)👀 监控文件变化...$(RESET)"
	@. $(VENV_ACTIVATE) && watchdog --patterns="*.py" --recursive --command="make run-api" $(SRC_DIR)

# ============================================================================
# 测试相关
# ============================================================================

.PHONY: test
test: ## 运行所有测试
	@echo "$(CYAN)🧪 运行所有测试...$(RESET)"
	@. $(VENV_ACTIVATE) && $(PYTHON) run_tests.py --all

.PHONY: test-unit
test-unit: ## 运行单元测试
	@echo "$(CYAN)🧪 运行单元测试...$(RESET)"
	@. $(VENV_ACTIVATE) && $(PYTHON) run_tests.py --unit

.PHONY: test-integration
test-integration: ## 运行集成测试
	@echo "$(CYAN)🧪 运行集成测试...$(RESET)"
	@. $(VENV_ACTIVATE) && $(PYTHON) run_tests.py --integration

.PHONY: test-e2e
test-e2e: ## 运行端到端测试
	@echo "$(CYAN)🧪 运行端到端测试...$(RESET)"
	@. $(VENV_ACTIVATE) && $(PYTHON) run_tests.py --e2e

.PHONY: test-performance
test-performance: ## 运行性能测试
	@echo "$(CYAN)🧪 运行性能测试...$(RESET)"
	@. $(VENV_ACTIVATE) && $(PYTHON) run_tests.py --performance

.PHONY: test-security
test-security: ## 运行安全测试
	@echo "$(CYAN)🧪 运行安全测试...$(RESET)"
	@. $(VENV_ACTIVATE) && $(PYTHON) run_tests.py --security

.PHONY: test-smoke
test-smoke: ## 运行冒烟测试
	@echo "$(CYAN)🧪 运行冒烟测试...$(RESET)"
	@. $(VENV_ACTIVATE) && $(PYTHON) run_tests.py --smoke

.PHONY: test-failed
test-failed: ## 重新运行失败的测试
	@echo "$(CYAN)🧪 重新运行失败的测试...$(RESET)"
	@. $(VENV_ACTIVATE) && $(PYTHON) run_tests.py --failed

.PHONY: test-watch
test-watch: ## 监控文件变化并自动运行测试
	@echo "$(CYAN)👀 监控测试文件变化...$(RESET)"
	@. $(VENV_ACTIVATE) && ptw --runner "python run_tests.py --unit"

.PHONY: coverage
coverage: ## 生成测试覆盖率报告
	@echo "$(CYAN)📊 生成测试覆盖率报告...$(RESET)"
	@. $(VENV_ACTIVATE) && $(PYTHON) run_tests.py --coverage
	@echo "$(GREEN)📄 覆盖率报告: htmlcov/index.html$(RESET)"

.PHONY: benchmark
benchmark: ## 运行基准测试
	@echo "$(CYAN)⚡ 运行基准测试...$(RESET)"
	@. $(VENV_ACTIVATE) && $(PYTEST) --benchmark-only --benchmark-sort=mean

# ============================================================================
# 代码质量
# ============================================================================

.PHONY: lint
lint: ## 代码风格检查
	@echo "$(CYAN)🔍 代码风格检查...$(RESET)"
	@. $(VENV_ACTIVATE) && flake8 $(SRC_DIR) $(TESTS_DIR)
	@. $(VENV_ACTIVATE) && pylint $(SRC_DIR)
	@. $(VENV_ACTIVATE) && mypy $(SRC_DIR)

.PHONY: format
format: ## 代码格式化
	@echo "$(CYAN)✨ 代码格式化...$(RESET)"
	@. $(VENV_ACTIVATE) && black $(SRC_DIR) $(TESTS_DIR)
	@. $(VENV_ACTIVATE) && isort $(SRC_DIR) $(TESTS_DIR)
	@echo "$(GREEN)✅ 代码格式化完成$(RESET)"

.PHONY: format-check
format-check: ## 检查代码格式
	@echo "$(CYAN)🔍 检查代码格式...$(RESET)"
	@. $(VENV_ACTIVATE) && black --check $(SRC_DIR) $(TESTS_DIR)
	@. $(VENV_ACTIVATE) && isort --check-only $(SRC_DIR) $(TESTS_DIR)

.PHONY: check
check: format-check lint ## 完整代码检查
	@echo "$(GREEN)✅ 代码检查完成$(RESET)"

.PHONY: security
security: ## 安全检查
	@echo "$(CYAN)🔒 安全检查...$(RESET)"
	@. $(VENV_ACTIVATE) && bandit -r $(SRC_DIR)
	@. $(VENV_ACTIVATE) && safety check
	@. $(VENV_ACTIVATE) && semgrep --config=auto $(SRC_DIR)

.PHONY: complexity
complexity: ## 代码复杂度分析
	@echo "$(CYAN)📈 代码复杂度分析...$(RESET)"
	@. $(VENV_ACTIVATE) && radon cc $(SRC_DIR) -a
	@. $(VENV_ACTIVATE) && radon mi $(SRC_DIR)

.PHONY: dependencies
dependencies: ## 依赖检查
	@echo "$(CYAN)📦 依赖检查...$(RESET)"
	@. $(VENV_ACTIVATE) && pip-audit
	@. $(VENV_ACTIVATE) && pipdeptree --warn fail

# ============================================================================
# 数据库
# ============================================================================

.PHONY: db-start
db-start: ## 启动数据库服务
	@echo "$(CYAN)🗄️ 启动数据库服务...$(RESET)"
	@$(DOCKER_COMPOSE) up -d postgres redis

.PHONY: db-stop
db-stop: ## 停止数据库服务
	@echo "$(CYAN)🗄️ 停止数据库服务...$(RESET)"
	@$(DOCKER_COMPOSE) stop postgres redis

.PHONY: db-create
db-create: ## 创建数据库
	@echo "$(CYAN)🗄️ 创建数据库...$(RESET)"
	@$(DOCKER) exec -it postgres createdb -U $(DB_USER) $(DB_NAME) || true
	@$(DOCKER) exec -it postgres createdb -U $(DB_USER) $(DB_TEST_NAME) || true
	@echo "$(GREEN)✅ 数据库创建完成$(RESET)"

.PHONY: db-drop
db-drop: ## 删除数据库
	@echo "$(CYAN)🗄️ 删除数据库...$(RESET)"
	@$(DOCKER) exec -it postgres dropdb -U $(DB_USER) $(DB_NAME) --if-exists
	@$(DOCKER) exec -it postgres dropdb -U $(DB_USER) $(DB_TEST_NAME) --if-exists
	@echo "$(GREEN)✅ 数据库删除完成$(RESET)"

.PHONY: db-reset
db-reset: db-drop db-create migrate ## 重置数据库
	@echo "$(GREEN)✅ 数据库重置完成$(RESET)"

.PHONY: migrate
migrate: ## 运行数据库迁移
	@echo "$(CYAN)🗄️ 运行数据库迁移...$(RESET)"
	@. $(VENV_ACTIVATE) && cd $(SRC_DIR) && alembic upgrade head

.PHONY: migrate-create
migrate-create: ## 创建新的迁移文件
	@echo "$(CYAN)🗄️ 创建迁移文件...$(RESET)"
	@read -p "迁移描述: " desc; \
	. $(VENV_ACTIVATE) && cd $(SRC_DIR) && alembic revision --autogenerate -m "$$desc"

.PHONY: migrate-history
migrate-history: ## 查看迁移历史
	@echo "$(CYAN)🗄️ 迁移历史...$(RESET)"
	@. $(VENV_ACTIVATE) && cd $(SRC_DIR) && alembic history

.PHONY: seed
seed: ## 填充测试数据
	@echo "$(CYAN)🌱 填充测试数据...$(RESET)"
	@. $(VENV_ACTIVATE) && cd $(SRC_DIR) && python scripts/seed_data.py

.PHONY: db-backup
db-backup: ## 备份数据库
	@echo "$(CYAN)💾 备份数据库...$(RESET)"
	@mkdir -p data/backups
	@$(DOCKER) exec postgres pg_dump -U $(DB_USER) $(DB_NAME) > data/backups/$(DB_NAME)_$(shell date +%Y%m%d_%H%M%S).sql
	@echo "$(GREEN)✅ 数据库备份完成$(RESET)"

.PHONY: db-restore
db-restore: ## 恢复数据库
	@echo "$(CYAN)📥 恢复数据库...$(RESET)"
	@read -p "备份文件路径: " file; \
	$(DOCKER) exec -i postgres psql -U $(DB_USER) -d $(DB_NAME) < "$$file"
	@echo "$(GREEN)✅ 数据库恢复完成$(RESET)"

.PHONY: redis-start
redis-start: ## 启动Redis服务
	@echo "$(CYAN)🔴 启动Redis服务...$(RESET)"
	@$(DOCKER_COMPOSE) up -d redis

.PHONY: redis-stop
redis-stop: ## 停止Redis服务
	@echo "$(CYAN)🔴 停止Redis服务...$(RESET)"
	@$(DOCKER_COMPOSE) stop redis

.PHONY: redis-cli
redis-cli: ## 连接Redis命令行
	@echo "$(CYAN)🔴 连接Redis...$(RESET)"
	@$(DOCKER) exec -it redis redis-cli

.PHONY: redis-flush
redis-flush: ## 清空Redis缓存
	@echo "$(CYAN)🔴 清空Redis缓存...$(RESET)"
	@$(DOCKER) exec redis redis-cli FLUSHALL
	@echo "$(GREEN)✅ Redis缓存清空完成$(RESET)"

# ============================================================================
# 部署相关
# ============================================================================

.PHONY: build
build: ## 构建应用
	@echo "$(CYAN)🔨 构建应用...$(RESET)"
	@$(MAKE) build-api
	@$(MAKE) build-web
	@echo "$(GREEN)✅ 应用构建完成$(RESET)"

.PHONY: build-api
build-api: ## 构建API服务
	@echo "$(CYAN)🔨 构建API服务...$(RESET)"
	@$(DOCKER) build -t $(DOCKER_IMAGE)-api:$(DOCKER_TAG) -f docker/Dockerfile.api .

.PHONY: build-web
build-web: ## 构建Web服务
	@echo "$(CYAN)🔨 构建Web服务...$(RESET)"
	@cd web && npm run build
	@$(DOCKER) build -t $(DOCKER_IMAGE)-web:$(DOCKER_TAG) -f docker/Dockerfile.web .

.PHONY: build-worker
build-worker: ## 构建Worker服务
	@echo "$(CYAN)🔨 构建Worker服务...$(RESET)"
	@$(DOCKER) build -t $(DOCKER_IMAGE)-worker:$(DOCKER_TAG) -f docker/Dockerfile.worker .

.PHONY: docker-up
docker-up: ## 启动Docker服务
	@echo "$(CYAN)🐳 启动Docker服务...$(RESET)"
	@$(DOCKER_COMPOSE) up -d
	@echo "$(GREEN)✅ Docker服务启动完成$(RESET)"

.PHONY: docker-down
docker-down: ## 停止Docker服务
	@echo "$(CYAN)🐳 停止Docker服务...$(RESET)"
	@$(DOCKER_COMPOSE) down

.PHONY: docker-logs
docker-logs: ## 查看Docker日志
	@echo "$(CYAN)🐳 查看Docker日志...$(RESET)"
	@$(DOCKER_COMPOSE) logs -f

.PHONY: docker-ps
docker-ps: ## 查看Docker容器状态
	@echo "$(CYAN)🐳 Docker容器状态...$(RESET)"
	@$(DOCKER_COMPOSE) ps

.PHONY: docker-clean
docker-clean: ## 清理Docker资源
	@echo "$(CYAN)🐳 清理Docker资源...$(RESET)"
	@$(DOCKER) system prune -f
	@$(DOCKER) volume prune -f
	@echo "$(GREEN)✅ Docker资源清理完成$(RESET)"

.PHONY: push
push: ## 推送Docker镜像
	@echo "$(CYAN)📤 推送Docker镜像...$(RESET)"
	@$(DOCKER) tag $(DOCKER_IMAGE)-api:$(DOCKER_TAG) $(DOCKER_REGISTRY)/$(DOCKER_IMAGE)-api:$(DOCKER_TAG)
	@$(DOCKER) tag $(DOCKER_IMAGE)-web:$(DOCKER_TAG) $(DOCKER_REGISTRY)/$(DOCKER_IMAGE)-web:$(DOCKER_TAG)
	@$(DOCKER) tag $(DOCKER_IMAGE)-worker:$(DOCKER_TAG) $(DOCKER_REGISTRY)/$(DOCKER_IMAGE)-worker:$(DOCKER_TAG)
	@$(DOCKER) push $(DOCKER_REGISTRY)/$(DOCKER_IMAGE)-api:$(DOCKER_TAG)
	@$(DOCKER) push $(DOCKER_REGISTRY)/$(DOCKER_IMAGE)-web:$(DOCKER_TAG)
	@$(DOCKER) push $(DOCKER_REGISTRY)/$(DOCKER_IMAGE)-worker:$(DOCKER_TAG)

.PHONY: deploy-dev
deploy-dev: ## 部署到开发环境
	@echo "$(CYAN)🚀 部署到开发环境...$(RESET)"
	@kubectl apply -f k8s/dev/
	@echo "$(GREEN)✅ 开发环境部署完成$(RESET)"

.PHONY: deploy-staging
deploy-staging: ## 部署到预发布环境
	@echo "$(CYAN)🚀 部署到预发布环境...$(RESET)"
	@kubectl apply -f k8s/staging/
	@echo "$(GREEN)✅ 预发布环境部署完成$(RESET)"

.PHONY: deploy-prod
deploy-prod: ## 部署到生产环境
	@echo "$(CYAN)🚀 部署到生产环境...$(RESET)"
	@read -p "确认部署到生产环境? [y/N]: " confirm; \
	if [ "$$confirm" = "y" ] || [ "$$confirm" = "Y" ]; then \
		kubectl apply -f k8s/prod/; \
		echo "$(GREEN)✅ 生产环境部署完成$(RESET)"; \
	else \
		echo "$(YELLOW)⚠️ 部署已取消$(RESET)"; \
	fi

.PHONY: k8s-status
k8s-status: ## 查看Kubernetes状态
	@echo "$(CYAN)☸️ Kubernetes状态...$(RESET)"
	@kubectl get pods,services,deployments,ingress

.PHONY: k8s-logs
k8s-logs: ## 查看Kubernetes日志
	@echo "$(CYAN)☸️ Kubernetes日志...$(RESET)"
	@kubectl logs -l app=$(PROJECT_NAME) --tail=100 -f

# ============================================================================
# 文档相关
# ============================================================================

.PHONY: docs
docs: ## 生成项目文档
	@echo "$(CYAN)📚 生成项目文档...$(RESET)"
	@$(MAKE) api-docs
	@$(MAKE) user-docs
	@echo "$(GREEN)✅ 文档生成完成$(RESET)"

.PHONY: api-docs
api-docs: ## 生成API文档
	@echo "$(CYAN)📚 生成API文档...$(RESET)"
	@. $(VENV_ACTIVATE) && cd $(SRC_DIR) && python -c "import main; import json; print(json.dumps(main.app.openapi(), indent=2))" > ../docs/api/openapi.json
	@echo "$(GREEN)✅ API文档生成完成$(RESET)"

.PHONY: user-docs
user-docs: ## 生成用户文档
	@echo "$(CYAN)📚 生成用户文档...$(RESET)"
	@cd docs && mkdocs build
	@echo "$(GREEN)✅ 用户文档生成完成$(RESET)"

.PHONY: docs-serve
docs-serve: ## 启动文档服务
	@echo "$(CYAN)📚 启动文档服务...$(RESET)"
	@cd docs && mkdocs serve

.PHONY: docs-deploy
docs-deploy: ## 部署文档
	@echo "$(CYAN)📚 部署文档...$(RESET)"
	@cd docs && mkdocs gh-deploy

# ============================================================================
# 监控和日志
# ============================================================================

.PHONY: logs
logs: ## 查看应用日志
	@echo "$(CYAN)📋 查看应用日志...$(RESET)"
	@tail -f $(LOGS_DIR)/*.log

.PHONY: logs-api
logs-api: ## 查看API日志
	@echo "$(CYAN)📋 查看API日志...$(RESET)"
	@tail -f $(LOGS_DIR)/api/*.log

.PHONY: logs-worker
logs-worker: ## 查看Worker日志
	@echo "$(CYAN)📋 查看Worker日志...$(RESET)"
	@tail -f $(LOGS_DIR)/worker/*.log

.PHONY: monitor
monitor: ## 启动监控面板
	@echo "$(CYAN)📊 启动监控面板...$(RESET)"
	@$(DOCKER_COMPOSE) up -d prometheus grafana
	@echo "$(GREEN)✅ 监控面板启动完成$(RESET)"
	@echo "$(YELLOW)Prometheus: http://localhost:9090$(RESET)"
	@echo "$(YELLOW)Grafana: http://localhost:3001$(RESET)"

.PHONY: health
health: ## 检查服务健康状态
	@echo "$(CYAN)🏥 检查服务健康状态...$(RESET)"
	@curl -f http://$(API_HOST):$(API_PORT)/health || echo "$(RED)❌ API服务异常$(RESET)"
	@curl -f http://$(WEB_HOST):$(WEB_PORT) || echo "$(RED)❌ Web服务异常$(RESET)"

# ============================================================================
# 数据管理
# ============================================================================

.PHONY: export-data
export-data: ## 导出数据
	@echo "$(CYAN)📤 导出数据...$(RESET)"
	@mkdir -p data/exports
	@. $(VENV_ACTIVATE) && cd $(SRC_DIR) && python scripts/export_data.py
	@echo "$(GREEN)✅ 数据导出完成$(RESET)"

.PHONY: import-data
import-data: ## 导入数据
	@echo "$(CYAN)📥 导入数据...$(RESET)"
	@read -p "数据文件路径: " file; \
	. $(VENV_ACTIVATE) && cd $(SRC_DIR) && python scripts/import_data.py "$$file"
	@echo "$(GREEN)✅ 数据导入完成$(RESET)"

.PHONY: sync-data
sync-data: ## 同步数据
	@echo "$(CYAN)🔄 同步数据...$(RESET)"
	@. $(VENV_ACTIVATE) && cd $(SRC_DIR) && python scripts/sync_data.py
	@echo "$(GREEN)✅ 数据同步完成$(RESET)"

# ============================================================================
# 工具命令
# ============================================================================

.PHONY: requirements
requirements: ## 更新依赖文件
	@echo "$(CYAN)📦 更新依赖文件...$(RESET)"
	@. $(VENV_ACTIVATE) && pip freeze > requirements.txt
	@echo "$(GREEN)✅ 依赖文件更新完成$(RESET)"

.PHONY: upgrade
upgrade: ## 升级依赖包
	@echo "$(CYAN)⬆️ 升级依赖包...$(RESET)"
	@. $(VENV_ACTIVATE) && pip list --outdated --format=freeze | grep -v '^\-e' | cut -d = -f 1 | xargs -n1 pip install -U
	@echo "$(GREEN)✅ 依赖包升级完成$(RESET)"

.PHONY: version
version: ## 显示版本信息
	@echo "$(CYAN)📋 版本信息...$(RESET)"
	@echo "项目: $(PROJECT_NAME)"
	@echo "Python: $(shell $(PYTHON) --version)"
	@echo "Docker: $(shell $(DOCKER) --version)"
	@echo "Kubernetes: $(shell kubectl version --client --short 2>/dev/null || echo '未安装')"

.PHONY: info
info: ## 显示项目信息
	@echo "$(CYAN)📋 项目信息...$(RESET)"
	@echo "项目名称: $(PROJECT_NAME)"
	@echo "项目目录: $(shell pwd)"
	@echo "源码目录: $(SRC_DIR)"
	@echo "测试目录: $(TESTS_DIR)"
	@echo "虚拟环境: $(VENV_DIR)"
	@echo "API地址: http://$(API_HOST):$(API_PORT)"
	@echo "Web地址: http://$(WEB_HOST):$(WEB_PORT)"

.PHONY: env
env: ## 显示环境变量
	@echo "$(CYAN)🌍 环境变量...$(RESET)"
	@env | grep -E '^(DB_|REDIS_|API_|WEB_|DOCKER_)' | sort

# ============================================================================
# 快捷命令
# ============================================================================

.PHONY: quick-start
quick-start: setup dev ## 快速启动（设置+开发环境）
	@echo "$(GREEN)🚀 快速启动完成$(RESET)"

.PHONY: quick-test
quick-test: test-unit test-integration ## 快速测试（单元+集成）
	@echo "$(GREEN)🧪 快速测试完成$(RESET)"

.PHONY: quick-deploy
quick-deploy: build push deploy-dev ## 快速部署（构建+推送+部署）
	@echo "$(GREEN)🚀 快速部署完成$(RESET)"

.PHONY: ci
ci: check test coverage ## CI流水线
	@echo "$(GREEN)✅ CI流水线完成$(RESET)"

.PHONY: cd
cd: build push ## CD流水线
	@echo "$(GREEN)✅ CD流水线完成$(RESET)"

# ============================================================================
# 特殊目标
# ============================================================================

# 防止文件名冲突
.PHONY: all
all: setup test build docs ## 完整构建流程
	@echo "$(GREEN)🎉 完整构建流程完成$(RESET)"

# 确保目录存在
$(REPORTS_DIR) $(LOGS_DIR) $(DATA_DIR):
	@mkdir -p $@

# 检查必要工具
check-tools:
	@command -v $(PYTHON) >/dev/null 2>&1 || { echo "$(RED)❌ Python未安装$(RESET)"; exit 1; }
	@command -v $(DOCKER) >/dev/null 2>&1 || { echo "$(RED)❌ Docker未安装$(RESET)"; exit 1; }
	@command -v $(DOCKER_COMPOSE) >/dev/null 2>&1 || { echo "$(RED)❌ Docker Compose未安装$(RESET)"; exit 1; }

# 包含本地配置（如果存在）
-include Makefile.local

# 显示所有可用目标
.PHONY: list
list: ## 列出所有可用目标
	@$(MAKE) -pRrq -f $(lastword $(MAKEFILE_LIST)) : 2>/dev/null | awk -v RS= -F: '/^# File/,/^# Finished Make data base/ {if ($$1 !~ "^[#.]") {print $$1}}' | sort | egrep -v -e '^[^[:alnum:]]' -e '^$@$$'

# 默认变量
MAKEFLAGS += --warn-undefined-variables
SHELL := bash
.SHELLFLAGS := -eu -o pipefail -c
.DEFAULT_GOAL := help
.DELETE_ON_ERROR:
.SUFFIXES: