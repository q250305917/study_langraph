#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据库模型定义

本模块定义所有SQLAlchemy ORM模型：
1. 用户模型
2. 文档模型
3. 知识库模型
4. 对话模型
5. 消息模型
6. 文件上传模型
7. API密钥模型
8. 审计日志模型

Author: Assistant
Date: 2024
"""

import uuid
from datetime import datetime
from typing import List, Optional
from enum import Enum as PyEnum

from sqlalchemy import (
    Column, String, Text, Integer, Float, Boolean, DateTime, 
    ForeignKey, JSON, LargeBinary, Enum, Index, UniqueConstraint
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, Session
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func

# 创建基类
Base = declarative_base()


class UserRole(PyEnum):
    """
    用户角色枚举
    """
    ADMIN = "admin"
    USER = "user"
    GUEST = "guest"
    MODERATOR = "moderator"
    DEVELOPER = "developer"


class DocumentStatus(PyEnum):
    """
    文档状态枚举
    """
    PENDING = "pending"      # 待处理
    PROCESSING = "processing"  # 处理中
    COMPLETED = "completed"   # 已完成
    FAILED = "failed"        # 处理失败
    ARCHIVED = "archived"     # 已归档


class MessageType(PyEnum):
    """
    消息类型枚举
    """
    USER = "user"           # 用户消息
    ASSISTANT = "assistant"  # 助手消息
    SYSTEM = "system"       # 系统消息
    FUNCTION = "function"   # 函数调用消息


class FileType(PyEnum):
    """
    文件类型枚举
    """
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"
    MD = "md"
    HTML = "html"
    CSV = "csv"
    XLSX = "xlsx"
    IMAGE = "image"
    OTHER = "other"


class User(Base):
    """
    用户模型
    
    存储用户基本信息和认证数据
    """
    __tablename__ = "users"
    
    # 主键
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # 基本信息
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    full_name = Column(String(100), nullable=True)
    avatar_url = Column(String(500), nullable=True)
    
    # 认证信息
    password_hash = Column(String(255), nullable=False)
    role = Column(Enum(UserRole), default=UserRole.USER, nullable=False)
    
    # 状态信息
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    is_superuser = Column(Boolean, default=False, nullable=False)
    
    # 时间戳
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    last_login = Column(DateTime(timezone=True), nullable=True)
    
    # 用户偏好设置
    preferences = Column(JSON, default=dict)
    
    # 统计信息
    login_count = Column(Integer, default=0)
    document_count = Column(Integer, default=0)
    conversation_count = Column(Integer, default=0)
    
    # 关联关系
    documents = relationship("Document", back_populates="owner", cascade="all, delete-orphan")
    conversations = relationship("Conversation", back_populates="user", cascade="all, delete-orphan")
    api_keys = relationship("APIKey", back_populates="user", cascade="all, delete-orphan")
    file_uploads = relationship("FileUpload", back_populates="user", cascade="all, delete-orphan")
    
    # 索引
    __table_args__ = (
        Index('idx_user_email_active', 'email', 'is_active'),
        Index('idx_user_username_active', 'username', 'is_active'),
        Index('idx_user_created_at', 'created_at'),
    )
    
    def __repr__(self):
        return f"<User(id={self.id}, username='{self.username}', email='{self.email}')>"


class Document(Base):
    """
    文档模型
    
    存储上传的文档信息和处理状态
    """
    __tablename__ = "documents"
    
    # 主键
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # 基本信息
    title = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=True)
    filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_size = Column(Integer, nullable=False)
    file_type = Column(Enum(FileType), nullable=False)
    mime_type = Column(String(100), nullable=True)
    
    # 文档内容
    content = Column(Text, nullable=True)  # 提取的文本内容
    content_hash = Column(String(64), nullable=True, index=True)  # 内容哈希
    
    # 处理状态
    status = Column(Enum(DocumentStatus), default=DocumentStatus.PENDING, nullable=False, index=True)
    processing_error = Column(Text, nullable=True)
    
    # 向量化信息
    is_vectorized = Column(Boolean, default=False, nullable=False)
    vector_count = Column(Integer, default=0)
    chunk_count = Column(Integer, default=0)
    
    # 元数据
    metadata = Column(JSON, default=dict)
    tags = Column(JSON, default=list)  # 标签列表
    
    # 统计信息
    view_count = Column(Integer, default=0)
    download_count = Column(Integer, default=0)
    
    # 关联信息
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    knowledge_id = Column(UUID(as_uuid=True), ForeignKey("knowledge_bases.id"), nullable=True, index=True)
    
    # 时间戳
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    processed_at = Column(DateTime(timezone=True), nullable=True)
    
    # 关联关系
    owner = relationship("User", back_populates="documents")
    knowledge_base = relationship("Knowledge", back_populates="documents")
    
    # 索引
    __table_args__ = (
        Index('idx_document_owner_status', 'owner_id', 'status'),
        Index('idx_document_knowledge_status', 'knowledge_id', 'status'),
        Index('idx_document_created_at', 'created_at'),
        Index('idx_document_content_hash', 'content_hash'),
    )
    
    def __repr__(self):
        return f"<Document(id={self.id}, title='{self.title}', status='{self.status}')>"


class Knowledge(Base):
    """
    知识库模型
    
    存储知识库信息和配置
    """
    __tablename__ = "knowledge_bases"
    
    # 主键
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # 基本信息
    name = Column(String(100), nullable=False, index=True)
    description = Column(Text, nullable=True)
    
    # 配置信息
    embedding_model = Column(String(100), default="text-embedding-ada-002")
    chunk_size = Column(Integer, default=1000)
    chunk_overlap = Column(Integer, default=200)
    
    # 向量数据库配置
    vector_store_type = Column(String(50), default="chroma")
    vector_store_config = Column(JSON, default=dict)
    
    # 状态信息
    is_public = Column(Boolean, default=False, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    
    # 统计信息
    document_count = Column(Integer, default=0)
    vector_count = Column(Integer, default=0)
    query_count = Column(Integer, default=0)
    
    # 关联信息
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    
    # 时间戳
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # 关联关系
    owner = relationship("User")
    documents = relationship("Document", back_populates="knowledge_base")
    conversations = relationship("Conversation", back_populates="knowledge_base")
    
    # 索引
    __table_args__ = (
        Index('idx_knowledge_owner_active', 'owner_id', 'is_active'),
        Index('idx_knowledge_public_active', 'is_public', 'is_active'),
        Index('idx_knowledge_created_at', 'created_at'),
    )
    
    def __repr__(self):
        return f"<Knowledge(id={self.id}, name='{self.name}', owner_id={self.owner_id})>"


class Conversation(Base):
    """
    对话模型
    
    存储用户对话会话信息
    """
    __tablename__ = "conversations"
    
    # 主键
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # 基本信息
    title = Column(String(255), nullable=False)
    
    # 配置信息
    model_name = Column(String(100), default="gpt-3.5-turbo")
    temperature = Column(Float, default=0.7)
    max_tokens = Column(Integer, default=2000)
    system_prompt = Column(Text, nullable=True)
    
    # 状态信息
    is_active = Column(Boolean, default=True, nullable=False)
    is_archived = Column(Boolean, default=False, nullable=False)
    
    # 统计信息
    message_count = Column(Integer, default=0)
    total_tokens = Column(Integer, default=0)
    
    # 关联信息
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    knowledge_id = Column(UUID(as_uuid=True), ForeignKey("knowledge_bases.id"), nullable=True, index=True)
    
    # 时间戳
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    last_message_at = Column(DateTime(timezone=True), nullable=True)
    
    # 关联关系
    user = relationship("User", back_populates="conversations")
    knowledge_base = relationship("Knowledge", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")
    
    # 索引
    __table_args__ = (
        Index('idx_conversation_user_active', 'user_id', 'is_active'),
        Index('idx_conversation_knowledge', 'knowledge_id'),
        Index('idx_conversation_updated_at', 'updated_at'),
    )
    
    def __repr__(self):
        return f"<Conversation(id={self.id}, title='{self.title}', user_id={self.user_id})>"


class Message(Base):
    """
    消息模型
    
    存储对话中的消息内容
    """
    __tablename__ = "messages"
    
    # 主键
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # 消息内容
    content = Column(Text, nullable=False)
    message_type = Column(Enum(MessageType), nullable=False, index=True)
    
    # 消息元数据
    metadata = Column(JSON, default=dict)
    tokens = Column(Integer, default=0)
    
    # 函数调用相关（如果是function类型）
    function_name = Column(String(100), nullable=True)
    function_args = Column(JSON, nullable=True)
    function_result = Column(Text, nullable=True)
    
    # 检索相关
    retrieved_docs = Column(JSON, nullable=True)  # 检索到的文档片段
    similarity_scores = Column(JSON, nullable=True)  # 相似度分数
    
    # 关联信息
    conversation_id = Column(UUID(as_uuid=True), ForeignKey("conversations.id"), nullable=False, index=True)
    parent_id = Column(UUID(as_uuid=True), ForeignKey("messages.id"), nullable=True, index=True)
    
    # 时间戳
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # 关联关系
    conversation = relationship("Conversation", back_populates="messages")
    parent = relationship("Message", remote_side=[id])
    children = relationship("Message")
    
    # 索引
    __table_args__ = (
        Index('idx_message_conversation_created', 'conversation_id', 'created_at'),
        Index('idx_message_type', 'message_type'),
        Index('idx_message_parent', 'parent_id'),
    )
    
    def __repr__(self):
        return f"<Message(id={self.id}, type='{self.message_type}', conversation_id={self.conversation_id})>"


class FileUpload(Base):
    """
    文件上传模型
    
    存储文件上传记录和状态
    """
    __tablename__ = "file_uploads"
    
    # 主键
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # 文件信息
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_size = Column(Integer, nullable=False)
    file_type = Column(Enum(FileType), nullable=False)
    mime_type = Column(String(100), nullable=True)
    
    # 上传信息
    upload_source = Column(String(50), default="web")  # web, api, batch
    upload_ip = Column(String(45), nullable=True)  # IPv4/IPv6
    
    # 处理状态
    is_processed = Column(Boolean, default=False, nullable=False)
    processing_error = Column(Text, nullable=True)
    
    # 关联信息
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id"), nullable=True, index=True)
    
    # 时间戳
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    processed_at = Column(DateTime(timezone=True), nullable=True)
    
    # 关联关系
    user = relationship("User", back_populates="file_uploads")
    document = relationship("Document")
    
    # 索引
    __table_args__ = (
        Index('idx_upload_user_created', 'user_id', 'created_at'),
        Index('idx_upload_processed', 'is_processed'),
        Index('idx_upload_document', 'document_id'),
    )
    
    def __repr__(self):
        return f"<FileUpload(id={self.id}, filename='{self.original_filename}', user_id={self.user_id})>"


class APIKey(Base):
    """
    API密钥模型
    
    存储用户API密钥信息
    """
    __tablename__ = "api_keys"
    
    # 主键
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # 密钥信息
    name = Column(String(100), nullable=False)
    key_hash = Column(String(64), nullable=False, unique=True, index=True)
    key_prefix = Column(String(10), nullable=False)  # 显示用的前缀
    
    # 权限和限制
    permissions = Column(JSON, default=list)  # 权限列表
    rate_limit = Column(Integer, default=1000)  # 每小时请求限制
    
    # 状态信息
    is_active = Column(Boolean, default=True, nullable=False)
    
    # 使用统计
    usage_count = Column(Integer, default=0)
    last_used_at = Column(DateTime(timezone=True), nullable=True)
    last_used_ip = Column(String(45), nullable=True)
    
    # 关联信息
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    
    # 时间戳
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    
    # 关联关系
    user = relationship("User", back_populates="api_keys")
    
    # 索引
    __table_args__ = (
        Index('idx_apikey_user_active', 'user_id', 'is_active'),
        Index('idx_apikey_expires', 'expires_at'),
        Index('idx_apikey_hash', 'key_hash'),
    )
    
    def __repr__(self):
        return f"<APIKey(id={self.id}, name='{self.name}', user_id={self.user_id})>"


class AuditLog(Base):
    """
    审计日志模型
    
    记录系统操作日志
    """
    __tablename__ = "audit_logs"
    
    # 主键
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # 操作信息
    action = Column(String(100), nullable=False, index=True)
    resource_type = Column(String(50), nullable=False, index=True)
    resource_id = Column(String(100), nullable=True, index=True)
    
    # 操作详情
    details = Column(JSON, default=dict)
    old_values = Column(JSON, nullable=True)
    new_values = Column(JSON, nullable=True)
    
    # 操作结果
    success = Column(Boolean, nullable=False, index=True)
    error_message = Column(Text, nullable=True)
    
    # 操作者信息
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True, index=True)
    user_ip = Column(String(45), nullable=True)
    user_agent = Column(String(500), nullable=True)
    
    # 请求信息
    request_id = Column(String(100), nullable=True, index=True)
    endpoint = Column(String(200), nullable=True)
    method = Column(String(10), nullable=True)
    
    # 时间戳
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # 关联关系
    user = relationship("User")
    
    # 索引
    __table_args__ = (
        Index('idx_audit_action_created', 'action', 'created_at'),
        Index('idx_audit_user_created', 'user_id', 'created_at'),
        Index('idx_audit_resource', 'resource_type', 'resource_id'),
        Index('idx_audit_success', 'success'),
        Index('idx_audit_request', 'request_id'),
    )
    
    def __repr__(self):
        return f"<AuditLog(id={self.id}, action='{self.action}', resource_type='{self.resource_type}')>"


# 数据库工具函数
def create_tables(engine):
    """
    创建所有数据库表
    
    Args:
        engine: SQLAlchemy引擎
    """
    Base.metadata.create_all(bind=engine)


def drop_tables(engine):
    """
    删除所有数据库表
    
    Args:
        engine: SQLAlchemy引擎
    """
    Base.metadata.drop_all(bind=engine)


def get_table_names():
    """
    获取所有表名
    
    Returns:
        List[str]: 表名列表
    """
    return list(Base.metadata.tables.keys())


if __name__ == "__main__":
    # 测试代码
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    
    # 创建内存数据库进行测试
    engine = create_engine("sqlite:///:memory:", echo=True)
    create_tables(engine)
    
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    
    # 创建测试用户
    test_user = User(
        username="testuser",
        email="test@example.com",
        password_hash="hashed_password",
        full_name="Test User"
    )
    session.add(test_user)
    session.commit()
    
    # 创建测试知识库
    test_knowledge = Knowledge(
        name="Test Knowledge Base",
        description="A test knowledge base",
        owner_id=test_user.id
    )
    session.add(test_knowledge)
    session.commit()
    
    # 创建测试文档
    test_document = Document(
        title="Test Document",
        filename="test.pdf",
        file_path="/path/to/test.pdf",
        file_size=1024,
        file_type=FileType.PDF,
        owner_id=test_user.id,
        knowledge_id=test_knowledge.id
    )
    session.add(test_document)
    session.commit()
    
    print(f"Created user: {test_user}")
    print(f"Created knowledge base: {test_knowledge}")
    print(f"Created document: {test_document}")
    
    # 查询测试
    users = session.query(User).all()
    print(f"Total users: {len(users)}")
    
    session.close()