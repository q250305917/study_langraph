# LangChain 综合项目实战

> 基于 LangChain 的智能文档问答系统 - 从零到生产的完整实现

## 📋 项目概述

本项目是一个基于 LangChain 的智能文档问答系统，集成了现代 AI 技术栈，提供完整的从开发到部署的解决方案。系统支持多种文档格式的智能解析、向量化存储、语义搜索和智能问答功能。

### 🎯 核心功能

- **智能文档处理**: 支持 PDF、Word、TXT、Markdown 等多种格式
- **向量化存储**: 基于 Chroma/Pinecone 的高效向量数据库
- **语义搜索**: 先进的文档检索和相似度匹配
- **智能问答**: 基于 GPT/Claude 的上下文感知对话
- **用户管理**: 完整的认证授权系统
- **实时通信**: WebSocket 支持的实时对话
- **监控告警**: 全方位的系统监控和性能分析

### 🏗️ 技术架构

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   前端界面      │    │   API网关       │    │   核心服务      │
│   React/Vue     │◄──►│   Nginx         │◄──►│   FastAPI       │
│   WebSocket     │    │   负载均衡      │    │   LangChain     │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   缓存层        │    │   消息队列      │    │   数据存储      │
│   Redis         │    │   Celery        │    │   PostgreSQL    │
│   Session       │    │   异步任务      │    │   Vector DB     │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   监控系统      │    │   日志系统      │    │   AI服务        │
│   Prometheus    │    │   ELK Stack     │    │   OpenAI        │
│   Grafana       │    │   Structured    │    │   Anthropic     │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

## 🚀 快速开始

### 环境要求

- Python 3.9+
- Docker & Docker Compose
- Node.js 16+ (前端开发)
- PostgreSQL 13+
- Redis 6+

### 安装步骤

1. **克隆项目**
```bash
git clone <repository-url>
cd langchain-comprehensive-project
```

2. **环境配置**
```bash
# 复制环境变量模板
cp .env.example .env

# 编辑环境变量
vim .env
```

3. **Docker 部署（推荐）**
```bash
# 开发环境
docker-compose up -d

# 生产环境
docker-compose -f docker-compose.prod.yml up -d
```

4. **本地开发**
```bash
# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt

# 数据库迁移
alembic upgrade head

# 启动服务
uvicorn app.main:app --reload
```

### 🧪 测试运行

```bash
# 运行所有测试
python test.py

# 或使用 pytest
pytest

# 或使用 Makefile
make test
```

## 🎯 项目概述

智能文档问答系统是一个基于RAG（Retrieval-Augmented Generation）架构的企业级AI应用，支持多种文档格式的智能问答、知识图谱构建、多轮对话等功能。

### 核心功能

1. **文档处理与索引**
   - 支持PDF、Word、TXT、Markdown等多种格式
   - 智能文档分块和向量化
   - 多级索引和检索优化

2. **智能问答**
   - 基于上下文的精准回答
   - 多轮对话记忆
   - 引用来源追踪

3. **知识图谱**
   - 实体关系抽取
   - 知识图谱可视化
   - 图谱增强检索

4. **工作流编排**
   - 复杂查询分解
   - 多步推理链
   - 并行处理优化

5. **服务化部署**
   - RESTful API接口
   - 实时流式响应
   - 负载均衡和扩展

## 🏗️ 系统架构

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   前端界面      │    │   API网关       │    │   核心服务      │
│                 │    │                 │    │                 │
│ • Web界面       │◄──►│ • 路由管理      │◄──►│ • 问答引擎      │
│ • 移动端        │    │ • 认证授权      │    │ • 文档处理      │
│ • 管理后台      │    │ • 限流熔断      │    │ • 知识图谱      │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                                        │
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   存储层        │    │   向量数据库    │    │   监控运维      │
│                 │    │                 │    │                 │
│ • PostgreSQL    │◄──►│ • Chroma/Pinecone│◄──►│ • Prometheus    │
│ • Redis缓存     │    │ • 向量索引      │    │ • Grafana       │
│ • 文件存储      │    │ • 相似度搜索    │    │ • 日志聚合      │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

## 📚 技术栈

### 核心框架
- **LangChain**: 链式调用和组件集成
- **LangGraph**: 复杂工作流编排
- **LangServe**: 服务化部署
- **FastAPI**: Web框架
- **Streamlit**: 前端界面

### AI模型
- **OpenAI GPT-4**: 主要语言模型
- **OpenAI Embeddings**: 文本向量化
- **Hugging Face Transformers**: 开源模型支持

### 数据存储
- **PostgreSQL**: 关系数据存储
- **Redis**: 缓存和会话存储
- **Chroma**: 向量数据库
- **MinIO**: 对象存储

### 部署运维
- **Docker**: 容器化
- **Kubernetes**: 容器编排
- **Prometheus**: 监控
- **Grafana**: 可视化
- **ELK Stack**: 日志管理

## 🚀 快速开始

### 环境要求

- Python 3.9+
- Docker & Docker Compose
- 8GB+ RAM
- OpenAI API Key

### 安装步骤

1. **克隆项目**
   ```bash
   git clone <repository-url>
   cd intelligent-doc-qa
   ```

2. **环境配置**
   ```bash
   # 创建虚拟环境
   python -m venv venv
   source venv/bin/activate  # Linux/Mac
   # venv\Scripts\activate  # Windows
   
   # 安装依赖
   pip install -r requirements.txt
   ```

3. **配置文件**
   ```bash
   # 复制配置模板
   cp config/config.example.yaml config/config.yaml
   
   # 编辑配置文件，添加API密钥
   vim config/config.yaml
   ```

4. **启动服务**
   ```bash
   # 使用Docker Compose启动所有服务
   docker-compose up -d
   
   # 或者本地开发模式
   python main.py
   ```

5. **访问应用**
   - Web界面: http://localhost:8501
   - API文档: http://localhost:8000/docs
   - 监控面板: http://localhost:3000

## 📁 项目结构

```
langchain-comprehensive-project/
├── app/                          # 应用核心代码
│   ├── api/                      # API路由
│   ├── core/                     # 核心配置
│   ├── models/                   # 数据模型
│   ├── services/                 # 业务逻辑
│   ├── utils/                    # 工具函数
│   └── main.py                   # 应用入口
├── tests/                        # 测试代码
│   ├── unit/                     # 单元测试
│   ├── integration/              # 集成测试
│   ├── e2e/                      # 端到端测试
│   └── conftest.py               # 测试配置
├── frontend/                     # 前端代码
│   ├── src/                      # 源代码
│   ├── public/                   # 静态资源
│   └── package.json              # 依赖配置
├── config/                       # 配置文件
│   ├── nginx/                    # Nginx配置
│   ├── prometheus/               # 监控配置
│   └── grafana/                  # 仪表板配置
├── scripts/                      # 部署脚本
├── docs/                         # 项目文档
├── .github/workflows/            # CI/CD配置
├── docker-compose.yml            # Docker编排
├── Dockerfile                    # 容器配置
├── requirements.txt              # Python依赖
├── pytest.ini                   # 测试配置
├── .coveragerc                   # 覆盖率配置
├── .pre-commit-config.yaml       # 代码质量检查
└── README.md                     # 项目说明
```

## 🔧 开发指南

### 代码规范

项目使用以下工具确保代码质量：

- **Black**: 代码格式化
- **isort**: 导入排序
- **flake8**: 代码风格检查
- **mypy**: 类型检查
- **bandit**: 安全检查
- **pre-commit**: 提交前检查

```bash
# 安装 pre-commit hooks
pre-commit install

# 手动运行检查
pre-commit run --all-files
```

### API 文档

启动服务后访问：
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### 数据库操作

```bash
# 创建迁移
alembic revision --autogenerate -m "描述"

# 执行迁移
alembic upgrade head

# 回滚迁移
alembic downgrade -1
```

## 📊 监控和运维

### 监控面板

- **Grafana**: http://localhost:3000 (admin/admin)
- **Prometheus**: http://localhost:9090
- **Kibana**: http://localhost:5601

### 日志查看

```bash
# 查看应用日志
docker-compose logs -f app

# 查看所有服务日志
docker-compose logs -f

# 查看特定时间段日志
docker-compose logs --since="2024-01-01T00:00:00" app
```

### 性能监控

系统提供多维度监控：

- **应用性能**: 响应时间、吞吐量、错误率
- **系统资源**: CPU、内存、磁盘、网络
- **数据库**: 连接池、查询性能、慢查询
- **AI服务**: API调用次数、延迟、成本
- **用户行为**: 活跃用户、会话时长、功能使用

## 🔒 安全配置

### 环境变量

重要的安全配置项：

```bash
# JWT密钥（必须修改）
SECRET_KEY=your-super-secret-key

# 数据库密码
DATABASE_PASSWORD=secure-password

# API密钥
OPENAI_API_KEY=your-openai-key
ANTHROPIC_API_KEY=your-anthropic-key

# Redis密码
REDIS_PASSWORD=redis-password
```

### SSL/TLS

生产环境建议启用 HTTPS：

```bash
# 生成自签名证书（开发用）
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout config/nginx/ssl/key.pem \
  -out config/nginx/ssl/cert.pem
```

## 🚀 部署指南

### 开发环境

```bash
# 启动开发环境
docker-compose up -d

# 查看服务状态
docker-compose ps
```

### 生产环境

```bash
# 部署到生产环境
./scripts/deploy.sh production

# 或使用 Docker Compose
docker-compose -f docker-compose.prod.yml up -d
```

### CI/CD

项目配置了 GitHub Actions 自动化流水线：

- **代码检查**: 格式化、类型检查、安全扫描
- **自动测试**: 单元测试、集成测试、E2E测试
- **构建部署**: Docker镜像构建、自动部署
- **监控告警**: 部署状态通知、性能监控

## 📚 学习资源

### 官方文档

- [LangChain 官方文档](https://python.langchain.com/)
- [FastAPI 官方文档](https://fastapi.tiangolo.com/)
- [Docker 官方文档](https://docs.docker.com/)

### 相关教程

- [LangChain 入门教程](./docs/01-langchain-basics/)
- [LangGraph 工作流](./docs/02-langgraph-tutorial/)
- [LangServe 部署](./docs/04-langserve-tutorial/)



## 🤝 贡献指南

1. Fork 项目
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 开启 Pull Request

### 提交规范

使用 [Conventional Commits](https://www.conventionalcommits.org/) 规范：

```
feat: 新功能
fix: 修复bug
docs: 文档更新
style: 代码格式
refactor: 重构
test: 测试相关
chore: 构建过程或辅助工具的变动
```

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情。

## 🆘 问题反馈

如果您遇到问题或有建议，请：

1. 查看 [FAQ](./docs/FAQ.md)
2. 搜索 [Issues](../../issues)
3. 创建新的 [Issue](../../issues/new)

## 📞 联系我们

- 项目维护者: [Your Name](mailto:your.email@example.com)
- 技术支持: [Support Team](mailto:support@example.com)
- 社区讨论: [Discord](https://discord.gg/your-server)

---

⭐ 如果这个项目对您有帮助，请给我们一个 Star！

📝 **最后更新**: 2024年1月
🔄 **版本**: v1.0.0
👥 **贡献者**: [Contributors](../../graphs/contributors)