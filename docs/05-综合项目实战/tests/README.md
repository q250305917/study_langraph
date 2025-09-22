# 测试框架说明

本项目采用完整的测试框架，包含单元测试、集成测试、API测试和端到端测试。

## 目录结构

```
tests/
├── conftest.py                 # pytest配置和共享fixtures
├── test_models/                # 模型层测试
│   ├── test_user.py           # 用户模型测试
│   ├── test_document.py       # 文档模型测试
│   └── test_chat.py           # 聊天模型测试
├── test_services/              # 服务层测试
│   ├── test_llm_service.py     # LLM服务测试
│   ├── test_auth_service.py    # 认证服务测试
│   ├── test_user_service.py    # 用户服务测试
│   └── test_config_service.py  # 配置服务测试
├── test_utils/                 # 工具类测试
│   ├── test_file_utils.py      # 文件工具测试
│   ├── test_string_utils.py    # 字符串工具测试
│   ├── test_datetime_utils.py  # 日期时间工具测试
│   ├── test_database_utils.py  # 数据库工具测试
│   ├── test_cache_utils.py     # 缓存工具测试
│   ├── test_logging_utils.py   # 日志工具测试
│   └── test_security_utils.py  # 安全工具测试
├── test_api/                   # API测试
│   ├── test_auth_api.py        # 认证API测试
│   ├── test_user_api.py        # 用户API测试
│   ├── test_document_api.py    # 文档API测试
│   └── test_chat_api.py        # 聊天API测试
└── test_integration/           # 集成测试
    ├── test_api_integration.py # API集成测试
    ├── test_database_integration.py # 数据库集成测试
    └── test_e2e.py            # 端到端测试
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements-dev.txt
```

### 2. 运行测试

#### 使用简化脚本（推荐）

```bash
# 运行所有测试
python test.py

# 运行单元测试
python test.py unit

# 运行集成测试
python test.py integration

# 运行API测试
python test.py api

# 运行端到端测试
python test.py e2e

# 运行性能测试
python test.py performance

# 运行覆盖率测试
python test.py coverage

# 快速测试（跳过慢速测试）
python test.py quick

# 重新运行失败的测试
python test.py failed

# 运行指定测试文件
python test.py specific tests/test_models/test_user.py
```

#### 使用完整脚本

```bash
# 运行所有测试
python run_tests.py all

# 运行单元测试
python run_tests.py unit

# 运行集成测试
python run_tests.py integration

# 生成测试报告
python run_tests.py report

# 检查代码质量
python run_tests.py quality

# 清理测试产物
python run_tests.py clean
```

#### 直接使用pytest

```bash
# 运行所有测试
pytest

# 运行指定目录的测试
pytest tests/test_models/

# 运行指定文件的测试
pytest tests/test_models/test_user.py

# 运行指定测试函数
pytest tests/test_models/test_user.py::TestUser::test_create_user

# 运行带标记的测试
pytest -m "unit"
pytest -m "integration"
pytest -m "not slow"

# 生成覆盖率报告
pytest --cov=src --cov-report=html
```

### 3. 使用Makefile（如果可用）

```bash
# 查看可用命令
make help

# 运行测试
make test
make test-unit
make test-integration
make test-coverage

# 代码质量检查
make lint
make format
make type-check
```

## 测试标记

项目使用pytest标记来分类测试：

- `@pytest.mark.unit` - 单元测试
- `@pytest.mark.integration` - 集成测试
- `@pytest.mark.api` - API测试
- `@pytest.mark.e2e` - 端到端测试
- `@pytest.mark.performance` - 性能测试
- `@pytest.mark.slow` - 慢速测试
- `@pytest.mark.database` - 数据库相关测试
- `@pytest.mark.auth` - 认证相关测试
- `@pytest.mark.llm` - LLM相关测试
- `@pytest.mark.cache` - 缓存相关测试
- `@pytest.mark.security` - 安全相关测试
- `@pytest.mark.async` - 异步测试

## 测试配置

### pytest.ini

项目根目录的`pytest.ini`文件包含了pytest的配置，包括：

- 测试发现规则
- 输出格式配置
- 标记定义
- 警告过滤
- 日志配置

### .coveragerc

覆盖率配置文件，定义了：

- 源代码目录
- 排除的文件和目录
- 报告格式
- 覆盖率阈值

### conftest.py

包含共享的pytest fixtures，如：

- 数据库连接
- 测试客户端
- 模拟数据
- 环境配置

## 编写测试

### 测试文件命名

- 测试文件以`test_`开头或以`_test.py`结尾
- 测试类以`Test`开头
- 测试函数以`test_`开头

### 测试示例

```python
import pytest
from src.models.user import User

class TestUser:
    """用户模型测试类"""
    
    @pytest.mark.unit
    def test_create_user(self):
        """测试创建用户"""
        user = User(
            username="testuser",
            email="test@example.com",
            password="password123"
        )
        assert user.username == "testuser"
        assert user.email == "test@example.com"
    
    @pytest.mark.unit
    def test_user_validation(self):
        """测试用户数据验证"""
        with pytest.raises(ValueError):
            User(username="", email="invalid", password="123")
    
    @pytest.mark.database
    async def test_save_user(self, db_session):
        """测试保存用户到数据库"""
        user = User(
            username="testuser",
            email="test@example.com",
            password="password123"
        )
        await user.save(db_session)
        assert user.id is not None
```

### 使用Fixtures

```python
@pytest.fixture
def sample_user():
    """创建示例用户"""
    return User(
        username="testuser",
        email="test@example.com",
        password="password123"
    )

def test_user_methods(sample_user):
    """测试用户方法"""
    assert sample_user.is_valid()
    assert sample_user.get_display_name() == "testuser"
```

## 持续集成

项目配置了完整的CI/CD流程，包括：

1. 代码风格检查（flake8, black, isort）
2. 类型检查（mypy）
3. 安全检查（bandit, safety）
4. 单元测试和集成测试
5. 覆盖率报告
6. 测试报告生成

## 性能测试

性能测试使用pytest-benchmark和locust：

```python
@pytest.mark.performance
def test_api_performance(benchmark):
    """测试API性能"""
    result = benchmark(api_call, data)
    assert result.status_code == 200
```

## 调试测试

### 运行单个测试

```bash
pytest tests/test_models/test_user.py::TestUser::test_create_user -v
```

### 进入调试模式

```bash
pytest --pdb tests/test_models/test_user.py
```

### 查看详细输出

```bash
pytest -v -s tests/test_models/test_user.py
```

## 最佳实践

1. **测试隔离**：每个测试应该独立，不依赖其他测试的结果
2. **数据清理**：使用fixtures确保测试数据的创建和清理
3. **模拟外部依赖**：使用mock对象模拟外部服务和API
4. **测试覆盖率**：保持80%以上的代码覆盖率
5. **测试命名**：使用描述性的测试名称，清楚表达测试意图
6. **测试分层**：单元测试快速，集成测试全面，端到端测试关键路径
7. **持续运行**：在开发过程中频繁运行测试，及时发现问题

## 故障排除

### 常见问题

1. **导入错误**：确保项目根目录在Python路径中
2. **数据库连接**：检查测试数据库配置和连接
3. **异步测试**：使用`pytest-asyncio`处理异步测试
4. **环境变量**：确保测试环境变量正确设置

### 调试技巧

1. 使用`pytest --collect-only`查看测试发现情况
2. 使用`pytest --markers`查看可用标记
3. 使用`pytest --fixtures`查看可用fixtures
4. 使用`pytest -v`获取详细输出
5. 使用`pytest --tb=long`获取完整错误信息

## 贡献指南

1. 为新功能编写对应的测试
2. 确保所有测试通过
3. 保持测试覆盖率不下降
4. 遵循项目的测试命名和组织规范
5. 更新相关文档