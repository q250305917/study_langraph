#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能文档问答系统测试配置文件

提供测试所需的fixtures、配置和工具函数，包括：
- 数据库测试配置
- 认证测试工具
- 文件上传测试工具
- Mock服务配置
- 测试数据生成

作者: Assistant
创建时间: 2024-01-20
"""

import asyncio
import os
import tempfile
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import AsyncGenerator, Dict, Generator, List, Optional
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import AsyncClient
from sqlalchemy import create_engine, event
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# 导入应用模块
try:
    from src.main import app
    from src.core.config import get_settings
    from src.core.database import get_db, get_async_db
    from src.core.security import create_access_token, get_password_hash
    from src.models.database import Base
    from src.models.user import User
    from src.models.document import Document
    from src.models.knowledge_base import KnowledgeBase
    from src.models.chat import Chat, Message
    from src.services.cache_service import get_cache_service
    from src.services.auth_service import get_auth_service
except ImportError as e:
    pytest.skip(f"无法导入应用模块: {e}", allow_module_level=True)

# ============================================================================
# 测试配置
# ============================================================================

# 设置测试环境变量
os.environ["ENVIRONMENT"] = "testing"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test.db"
os.environ["REDIS_URL"] = "redis://localhost:6379/15"
os.environ["ELASTICSEARCH_URL"] = "http://localhost:9200"
os.environ["OPENAI_API_KEY"] = "test-key"

# 获取测试配置
settings = get_settings()


@pytest.fixture(scope="session")
def event_loop():
    """创建事件循环固件"""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
def settings():
    """测试设置固件"""
    os.environ.update({
        "ENVIRONMENT": "testing",
        "TESTING": "true",
        "DATABASE_URL": TEST_DATABASE_URL,
        "REDIS_URL": TEST_REDIS_URL,
        "SECRET_KEY": "test-secret-key",
        "JWT_SECRET_KEY": "test-jwt-secret",
        "LOG_LEVEL": "DEBUG",
    })
    return get_settings()


@pytest.fixture(scope="session")
def test_db_engine():
    """测试数据库引擎固件"""
    engine = create_engine(
        TEST_DATABASE_URL,
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
        echo=False,
    )
    
    # 创建所有表
    Base.metadata.create_all(bind=engine)
    
    yield engine
    
    # 清理
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture(scope="session")
def test_async_db_engine():
    """异步测试数据库引擎固件"""
    engine = create_async_engine(
        TEST_DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://"),
        poolclass=StaticPool,
        echo=False,
    )
    
    yield engine
    
    # 清理
    asyncio.run(engine.dispose())


@pytest.fixture
def db_session(test_db_engine) -> Generator[Session, None, None]:
    """数据库会话固件"""
    connection = test_db_engine.connect()
    transaction = connection.begin()
    
    # 创建会话
    SessionLocal = sessionmaker(bind=connection)
    session = SessionLocal()
    
    # 覆盖依赖
    def override_get_db():
        try:
            yield session
        finally:
            session.close()
    
    app.dependency_overrides[get_db] = override_get_db
    
    yield session
    
    # 清理
    session.close()
    transaction.rollback()
    connection.close()
    
    # 移除覆盖
    if get_db in app.dependency_overrides:
        del app.dependency_overrides[get_db]


@pytest.fixture
async def async_db_session(test_async_db_engine) -> AsyncGenerator[AsyncSession, None]:
    """异步数据库会话固件"""
    async with test_async_db_engine.begin() as connection:
        # 创建异步会话
        AsyncSessionLocal = sessionmaker(
            bind=connection,
            class_=AsyncSession,
            expire_on_commit=False,
        )
        
        async with AsyncSessionLocal() as session:
            # 覆盖依赖
            async def override_get_async_db():
                yield session
            
            app.dependency_overrides[get_async_db] = override_get_async_db
            
            yield session
            
            # 移除覆盖
            if get_async_db in app.dependency_overrides:
                del app.dependency_overrides[get_async_db]


@pytest.fixture
def client(db_session) -> TestClient:
    """测试客户端固件"""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
async def async_client(async_db_session) -> AsyncGenerator[AsyncClient, None]:
    """异步测试客户端固件"""
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client


@pytest.fixture
def mock_redis():
    """模拟Redis固件"""
    mock_redis = MagicMock()
    mock_redis.get = AsyncMock(return_value=None)
    mock_redis.set = AsyncMock(return_value=True)
    mock_redis.delete = AsyncMock(return_value=1)
    mock_redis.exists = AsyncMock(return_value=False)
    mock_redis.expire = AsyncMock(return_value=True)
    mock_redis.flushdb = AsyncMock(return_value=True)
    
    # 覆盖缓存服务
    def override_get_cache_service():
        return mock_redis
    
    app.dependency_overrides[get_cache_service] = override_get_cache_service
    
    yield mock_redis
    
    # 移除覆盖
    if get_cache_service in app.dependency_overrides:
        del app.dependency_overrides[get_cache_service]


@pytest.fixture
def test_user_data() -> Dict:
    """测试用户数据固件"""
    return {
        "username": "testuser",
        "email": "test@example.com",
        "password": "testpassword123",
        "full_name": "Test User",
        "is_active": True,
        "is_superuser": False,
    }


@pytest.fixture
def test_user(db_session, test_user_data) -> User:
    """测试用户固件"""
    user = User(
        id=uuid.uuid4(),
        username=test_user_data["username"],
        email=test_user_data["email"],
        hashed_password=get_password_hash(test_user_data["password"]),
        full_name=test_user_data["full_name"],
        is_active=test_user_data["is_active"],
        is_superuser=test_user_data["is_superuser"],
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    
    return user


@pytest.fixture
def test_superuser(db_session) -> User:
    """测试超级用户固件"""
    user = User(
        id=uuid.uuid4(),
        username="admin",
        email="admin@example.com",
        hashed_password=get_password_hash("adminpassword123"),
        full_name="Admin User",
        is_active=True,
        is_superuser=True,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    
    return user


@pytest.fixture
def auth_headers(test_user) -> Dict[str, str]:
    """认证头固件"""
    access_token = create_access_token(
        data={"sub": str(test_user.id)},
        expires_delta=timedelta(hours=1)
    )
    return {"Authorization": f"Bearer {access_token}"}


@pytest.fixture
def admin_auth_headers(test_superuser) -> Dict[str, str]:
    """管理员认证头固件"""
    access_token = create_access_token(
        data={"sub": str(test_superuser.id)},
        expires_delta=timedelta(hours=1)
    )
    return {"Authorization": f"Bearer {access_token}"}


@pytest.fixture
def test_knowledge_base(db_session, test_user) -> KnowledgeBase:
    """测试知识库固件"""
    kb = KnowledgeBase(
        id=uuid.uuid4(),
        name="Test Knowledge Base",
        description="A test knowledge base",
        owner_id=test_user.id,
        is_public=False,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    
    db_session.add(kb)
    db_session.commit()
    db_session.refresh(kb)
    
    return kb


@pytest.fixture
def test_document(db_session, test_user, test_knowledge_base) -> Document:
    """测试文档固件"""
    doc = Document(
        id=uuid.uuid4(),
        title="Test Document",
        content="This is a test document content.",
        file_path="/test/path/document.txt",
        file_size=1024,
        mime_type="text/plain",
        owner_id=test_user.id,
        knowledge_base_id=test_knowledge_base.id,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    
    db_session.add(doc)
    db_session.commit()
    db_session.refresh(doc)
    
    return doc


@pytest.fixture
def test_chat(db_session, test_user, test_knowledge_base) -> Chat:
    """测试对话固件"""
    chat = Chat(
        id=uuid.uuid4(),
        title="Test Chat",
        user_id=test_user.id,
        knowledge_base_id=test_knowledge_base.id,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    
    db_session.add(chat)
    db_session.commit()
    db_session.refresh(chat)
    
    return chat


@pytest.fixture
def test_message(db_session, test_chat) -> Message:
    """测试消息固件"""
    message = Message(
        id=uuid.uuid4(),
        chat_id=test_chat.id,
        content="Test message content",
        role="user",
        created_at=datetime.utcnow(),
    )
    
    db_session.add(message)
    db_session.commit()
    db_session.refresh(message)
    
    return message


@pytest.fixture
def temp_upload_dir() -> Generator[Path, None, None]:
    """临时上传目录固件"""
    with tempfile.TemporaryDirectory() as temp_dir:
        upload_dir = Path(temp_dir) / "uploads"
        upload_dir.mkdir(exist_ok=True)
        yield upload_dir


@pytest.fixture
def sample_files(temp_upload_dir) -> Dict[str, Path]:
    """示例文件固件"""
    files = {}
    
    # 创建文本文件
    txt_file = temp_upload_dir / "sample.txt"
    txt_file.write_text("This is a sample text file for testing.")
    files["txt"] = txt_file
    
    # 创建PDF文件（模拟）
    pdf_file = temp_upload_dir / "sample.pdf"
    pdf_file.write_bytes(b"%PDF-1.4 fake pdf content")
    files["pdf"] = pdf_file
    
    # 创建Word文档（模拟）
    docx_file = temp_upload_dir / "sample.docx"
    docx_file.write_bytes(b"PK fake docx content")
    files["docx"] = docx_file
    
    return files


@pytest.fixture
def mock_openai():
    """模拟OpenAI服务固件"""
    mock_openai = MagicMock()
    
    # 模拟聊天完成
    mock_openai.chat.completions.create = AsyncMock(
        return_value=MagicMock(
            choices=[
                MagicMock(
                    message=MagicMock(
                        content="This is a mocked AI response."
                    )
                )
            ]
        )
    )
    
    # 模拟嵌入
    mock_openai.embeddings.create = AsyncMock(
        return_value=MagicMock(
            data=[
                MagicMock(
                    embedding=[0.1] * 1536
                )
            ]
        )
    )
    
    return mock_openai


@pytest.fixture
def mock_vector_store():
    """模拟向量存储固件"""
    mock_store = MagicMock()
    
    mock_store.add_documents = AsyncMock(return_value=["doc1", "doc2"])
    mock_store.similarity_search = AsyncMock(
        return_value=[
            MagicMock(page_content="Relevant content 1", metadata={}),
            MagicMock(page_content="Relevant content 2", metadata={}),
        ]
    )
    mock_store.delete = AsyncMock(return_value=True)
    
    return mock_store


@pytest.fixture(autouse=True)
def cleanup_test_data(db_session):
    """自动清理测试数据固件"""
    yield
    
    # 测试后清理数据
    try:
        # 清理消息
        db_session.query(Message).delete()
        # 清理对话
        db_session.query(Chat).delete()
        # 清理文档
        db_session.query(Document).delete()
        # 清理知识库
        db_session.query(KnowledgeBase).delete()
        # 清理用户
        db_session.query(User).delete()
        
        db_session.commit()
    except Exception as e:
        db_session.rollback()
        print(f"清理测试数据时出错: {e}")


# 测试标记
pytestmark = [
    pytest.mark.asyncio,
]


# 测试配置钩子
def pytest_configure(config):
    """pytest配置钩子"""
    # 设置测试环境变量
    os.environ["TESTING"] = "true"
    os.environ["ENVIRONMENT"] = "testing"


def pytest_unconfigure(config):
    """pytest清理钩子"""
    # 清理环境变量
    os.environ.pop("TESTING", None)
    os.environ.pop("ENVIRONMENT", None)


# 测试收集钩子
def pytest_collection_modifyitems(config, items):
    """修改测试收集项"""
    # 为异步测试添加标记
    for item in items:
        if asyncio.iscoroutinefunction(item.function):
            item.add_marker(pytest.mark.asyncio)


# 测试报告钩子
def pytest_html_report_title(report):
    """自定义HTML报告标题"""
    report.title = "智能文档问答系统测试报告"


def pytest_html_results_summary(prefix, summary, postfix):
    """自定义HTML报告摘要"""
    prefix.extend([
        "<p>项目: 智能文档问答系统</p>",
        "<p>测试环境: Testing</p>",
        f"<p>测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>",
    ])