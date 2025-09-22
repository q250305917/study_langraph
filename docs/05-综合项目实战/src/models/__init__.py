#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据模型包

本包包含所有数据模型定义：
1. SQLAlchemy ORM模型
2. Pydantic数据模型
3. 数据库表结构
4. 数据验证模型

Author: Assistant
Date: 2024
"""

from .database import (
    Base,
    User,
    Document,
    Knowledge,
    Conversation,
    Message,
    FileUpload,
    APIKey,
    AuditLog
)

from .schemas import (
    # 用户相关
    UserCreate,
    UserUpdate,
    UserResponse,
    UserLogin,
    
    # 文档相关
    DocumentCreate,
    DocumentUpdate,
    DocumentResponse,
    DocumentQuery,
    
    # 知识库相关
    KnowledgeCreate,
    KnowledgeUpdate,
    KnowledgeResponse,
    KnowledgeQuery,
    
    # 对话相关
    ConversationCreate,
    ConversationUpdate,
    ConversationResponse,
    MessageCreate,
    MessageResponse,
    
    # 文件相关
    FileUploadResponse,
    
    # API密钥相关
    APIKeyCreate,
    APIKeyResponse,
    
    # 通用响应
    BaseResponse,
    PaginatedResponse,
    ErrorResponse
)

__all__ = [
    # 数据库模型
    "Base",
    "User",
    "Document",
    "Knowledge",
    "Conversation",
    "Message",
    "FileUpload",
    "APIKey",
    "AuditLog",
    
    # Pydantic模型
    "UserCreate",
    "UserUpdate",
    "UserResponse",
    "UserLogin",
    "DocumentCreate",
    "DocumentUpdate",
    "DocumentResponse",
    "DocumentQuery",
    "KnowledgeCreate",
    "KnowledgeUpdate",
    "KnowledgeResponse",
    "KnowledgeQuery",
    "ConversationCreate",
    "ConversationUpdate",
    "ConversationResponse",
    "MessageCreate",
    "MessageResponse",
    "FileUploadResponse",
    "APIKeyCreate",
    "APIKeyResponse",
    "BaseResponse",
    "PaginatedResponse",
    "ErrorResponse"
]