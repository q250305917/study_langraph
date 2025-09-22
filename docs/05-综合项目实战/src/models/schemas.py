#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pydantic数据模型定义

本模块定义所有API请求和响应的数据结构：
1. 用户相关模型
2. 文档相关模型
3. 知识库相关模型
4. 对话相关模型
5. 消息相关模型
6. 文件上传相关模型
7. API密钥相关模型
8. 通用响应模型

Author: Assistant
Date: 2024
"""

import uuid
from datetime import datetime
from typing import List, Optional, Dict, Any, Union
from enum import Enum

from pydantic import BaseModel, Field, EmailStr, validator, root_validator
from pydantic.types import constr, conint, confloat

from .database import UserRole, DocumentStatus, MessageType, FileType


# ============================================================================
# 基础模型
# ============================================================================

class BaseResponse(BaseModel):
    """
    基础响应模型
    """
    success: bool = Field(description="操作是否成功")
    message: str = Field(description="响应消息")
    code: int = Field(default=200, description="状态码")
    timestamp: datetime = Field(default_factory=datetime.now, description="响应时间")


class PaginationParams(BaseModel):
    """
    分页参数模型
    """
    page: conint(ge=1) = Field(default=1, description="页码")
    size: conint(ge=1, le=100) = Field(default=20, description="每页大小")
    
    @property
    def offset(self) -> int:
        """计算偏移量"""
        return (self.page - 1) * self.size


class PaginationResponse(BaseModel):
    """
    分页响应模型
    """
    total: int = Field(description="总记录数")
    page: int = Field(description="当前页码")
    size: int = Field(description="每页大小")
    pages: int = Field(description="总页数")
    has_next: bool = Field(description="是否有下一页")
    has_prev: bool = Field(description="是否有上一页")
    
    @root_validator
    def calculate_pagination(cls, values):
        """计算分页信息"""
        total = values.get('total', 0)
        size = values.get('size', 20)
        page = values.get('page', 1)
        
        pages = (total + size - 1) // size if total > 0 else 0
        has_next = page < pages
        has_prev = page > 1
        
        values.update({
            'pages': pages,
            'has_next': has_next,
            'has_prev': has_prev
        })
        return values


# ============================================================================
# 用户相关模型
# ============================================================================

class UserBase(BaseModel):
    """
    用户基础模型
    """
    username: constr(min_length=3, max_length=50) = Field(description="用户名")
    email: EmailStr = Field(description="邮箱地址")
    full_name: Optional[str] = Field(None, max_length=100, description="全名")
    avatar_url: Optional[str] = Field(None, max_length=500, description="头像URL")
    
    @validator('username')
    def validate_username(cls, v):
        """验证用户名格式"""
        if not v.replace('_', '').replace('-', '').isalnum():
            raise ValueError('用户名只能包含字母、数字、下划线和连字符')
        return v.lower()


class UserCreate(UserBase):
    """
    用户创建模型
    """
    password: constr(min_length=8, max_length=128) = Field(description="密码")
    confirm_password: str = Field(description="确认密码")
    
    @validator('password')
    def validate_password(cls, v):
        """验证密码强度"""
        if not any(c.isupper() for c in v):
            raise ValueError('密码必须包含至少一个大写字母')
        if not any(c.islower() for c in v):
            raise ValueError('密码必须包含至少一个小写字母')
        if not any(c.isdigit() for c in v):
            raise ValueError('密码必须包含至少一个数字')
        if not any(c in '!@#$%^&*()_+-=[]{}|;:,.<>?' for c in v):
            raise ValueError('密码必须包含至少一个特殊字符')
        return v
    
    @root_validator
    def validate_passwords_match(cls, values):
        """验证密码确认"""
        password = values.get('password')
        confirm_password = values.get('confirm_password')
        if password and confirm_password and password != confirm_password:
            raise ValueError('两次输入的密码不一致')
        return values


class UserUpdate(BaseModel):
    """
    用户更新模型
    """
    full_name: Optional[str] = Field(None, max_length=100, description="全名")
    avatar_url: Optional[str] = Field(None, max_length=500, description="头像URL")
    preferences: Optional[Dict[str, Any]] = Field(None, description="用户偏好")


class UserResponse(UserBase):
    """
    用户响应模型
    """
    id: uuid.UUID = Field(description="用户ID")
    role: UserRole = Field(description="用户角色")
    is_active: bool = Field(description="是否激活")
    is_verified: bool = Field(description="是否已验证")
    created_at: datetime = Field(description="创建时间")
    updated_at: datetime = Field(description="更新时间")
    last_login: Optional[datetime] = Field(None, description="最后登录时间")
    
    # 统计信息
    document_count: int = Field(default=0, description="文档数量")
    conversation_count: int = Field(default=0, description="对话数量")
    
    class Config:
        from_attributes = True


class UserLogin(BaseModel):
    """
    用户登录模型
    """
    username: str = Field(description="用户名或邮箱")
    password: str = Field(description="密码")
    remember_me: bool = Field(default=False, description="记住我")


class UserPasswordChange(BaseModel):
    """
    用户密码修改模型
    """
    old_password: str = Field(description="旧密码")
    new_password: constr(min_length=8, max_length=128) = Field(description="新密码")
    confirm_password: str = Field(description="确认新密码")
    
    @root_validator
    def validate_passwords_match(cls, values):
        """验证密码确认"""
        new_password = values.get('new_password')
        confirm_password = values.get('confirm_password')
        if new_password and confirm_password and new_password != confirm_password:
            raise ValueError('两次输入的新密码不一致')
        return values


# ============================================================================
# 认证相关模型
# ============================================================================

class Token(BaseModel):
    """
    令牌模型
    """
    access_token: str = Field(description="访问令牌")
    refresh_token: str = Field(description="刷新令牌")
    token_type: str = Field(default="bearer", description="令牌类型")
    expires_in: int = Field(description="过期时间（秒）")


class TokenRefresh(BaseModel):
    """
    令牌刷新模型
    """
    refresh_token: str = Field(description="刷新令牌")


# ============================================================================
# 文档相关模型
# ============================================================================

class DocumentBase(BaseModel):
    """
    文档基础模型
    """
    title: constr(min_length=1, max_length=255) = Field(description="文档标题")
    description: Optional[str] = Field(None, description="文档描述")
    tags: Optional[List[str]] = Field(default_factory=list, description="标签列表")
    
    @validator('tags')
    def validate_tags(cls, v):
        """验证标签"""
        if v and len(v) > 10:
            raise ValueError('标签数量不能超过10个')
        return [tag.strip().lower() for tag in v if tag.strip()]


class DocumentCreate(DocumentBase):
    """
    文档创建模型
    """
    knowledge_id: Optional[uuid.UUID] = Field(None, description="知识库ID")


class DocumentUpdate(BaseModel):
    """
    文档更新模型
    """
    title: Optional[str] = Field(None, max_length=255, description="文档标题")
    description: Optional[str] = Field(None, description="文档描述")
    tags: Optional[List[str]] = Field(None, description="标签列表")
    knowledge_id: Optional[uuid.UUID] = Field(None, description="知识库ID")


class DocumentResponse(DocumentBase):
    """
    文档响应模型
    """
    id: uuid.UUID = Field(description="文档ID")
    filename: str = Field(description="文件名")
    file_size: int = Field(description="文件大小")
    file_type: FileType = Field(description="文件类型")
    status: DocumentStatus = Field(description="处理状态")
    is_vectorized: bool = Field(description="是否已向量化")
    vector_count: int = Field(description="向量数量")
    chunk_count: int = Field(description="分块数量")
    view_count: int = Field(description="查看次数")
    owner_id: uuid.UUID = Field(description="所有者ID")
    knowledge_id: Optional[uuid.UUID] = Field(None, description="知识库ID")
    created_at: datetime = Field(description="创建时间")
    updated_at: datetime = Field(description="更新时间")
    processed_at: Optional[datetime] = Field(None, description="处理时间")
    
    class Config:
        from_attributes = True


class DocumentUpload(BaseModel):
    """
    文档上传响应模型
    """
    upload_id: uuid.UUID = Field(description="上传ID")
    filename: str = Field(description="文件名")
    file_size: int = Field(description="文件大小")
    file_type: FileType = Field(description="文件类型")
    upload_url: Optional[str] = Field(None, description="上传URL")


# ============================================================================
# 知识库相关模型
# ============================================================================

class KnowledgeBase(BaseModel):
    """
    知识库基础模型
    """
    name: constr(min_length=1, max_length=100) = Field(description="知识库名称")
    description: Optional[str] = Field(None, description="知识库描述")
    
    @validator('name')
    def validate_name(cls, v):
        """验证知识库名称"""
        if not v.strip():
            raise ValueError('知识库名称不能为空')
        return v.strip()


class KnowledgeCreate(KnowledgeBase):
    """
    知识库创建模型
    """
    embedding_model: str = Field(default="text-embedding-ada-002", description="嵌入模型")
    chunk_size: conint(ge=100, le=2000) = Field(default=1000, description="分块大小")
    chunk_overlap: conint(ge=0, le=500) = Field(default=200, description="分块重叠")
    is_public: bool = Field(default=False, description="是否公开")


class KnowledgeUpdate(BaseModel):
    """
    知识库更新模型
    """
    name: Optional[str] = Field(None, max_length=100, description="知识库名称")
    description: Optional[str] = Field(None, description="知识库描述")
    is_public: Optional[bool] = Field(None, description="是否公开")
    is_active: Optional[bool] = Field(None, description="是否激活")


class KnowledgeResponse(KnowledgeBase):
    """
    知识库响应模型
    """
    id: uuid.UUID = Field(description="知识库ID")
    embedding_model: str = Field(description="嵌入模型")
    chunk_size: int = Field(description="分块大小")
    chunk_overlap: int = Field(description="分块重叠")
    is_public: bool = Field(description="是否公开")
    is_active: bool = Field(description="是否激活")
    document_count: int = Field(description="文档数量")
    vector_count: int = Field(description="向量数量")
    query_count: int = Field(description="查询次数")
    owner_id: uuid.UUID = Field(description="所有者ID")
    created_at: datetime = Field(description="创建时间")
    updated_at: datetime = Field(description="更新时间")
    
    class Config:
        from_attributes = True


# ============================================================================
# 对话相关模型
# ============================================================================

class ConversationBase(BaseModel):
    """
    对话基础模型
    """
    title: constr(min_length=1, max_length=255) = Field(description="对话标题")
    
    @validator('title')
    def validate_title(cls, v):
        """验证对话标题"""
        return v.strip()


class ConversationCreate(ConversationBase):
    """
    对话创建模型
    """
    knowledge_id: Optional[uuid.UUID] = Field(None, description="知识库ID")
    model_name: str = Field(default="gpt-3.5-turbo", description="模型名称")
    temperature: confloat(ge=0.0, le=2.0) = Field(default=0.7, description="温度参数")
    max_tokens: conint(ge=1, le=4000) = Field(default=2000, description="最大令牌数")
    system_prompt: Optional[str] = Field(None, description="系统提示")


class ConversationUpdate(BaseModel):
    """
    对话更新模型
    """
    title: Optional[str] = Field(None, max_length=255, description="对话标题")
    is_archived: Optional[bool] = Field(None, description="是否归档")


class ConversationResponse(ConversationBase):
    """
    对话响应模型
    """
    id: uuid.UUID = Field(description="对话ID")
    model_name: str = Field(description="模型名称")
    temperature: float = Field(description="温度参数")
    max_tokens: int = Field(description="最大令牌数")
    is_active: bool = Field(description="是否激活")
    is_archived: bool = Field(description="是否归档")
    message_count: int = Field(description="消息数量")
    total_tokens: int = Field(description="总令牌数")
    user_id: uuid.UUID = Field(description="用户ID")
    knowledge_id: Optional[uuid.UUID] = Field(None, description="知识库ID")
    created_at: datetime = Field(description="创建时间")
    updated_at: datetime = Field(description="更新时间")
    last_message_at: Optional[datetime] = Field(None, description="最后消息时间")
    
    class Config:
        from_attributes = True


# ============================================================================
# 消息相关模型
# ============================================================================

class MessageBase(BaseModel):
    """
    消息基础模型
    """
    content: str = Field(description="消息内容")
    message_type: MessageType = Field(description="消息类型")
    
    @validator('content')
    def validate_content(cls, v):
        """验证消息内容"""
        if not v.strip():
            raise ValueError('消息内容不能为空')
        return v.strip()


class MessageCreate(MessageBase):
    """
    消息创建模型
    """
    conversation_id: uuid.UUID = Field(description="对话ID")
    parent_id: Optional[uuid.UUID] = Field(None, description="父消息ID")
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="元数据")


class MessageResponse(MessageBase):
    """
    消息响应模型
    """
    id: uuid.UUID = Field(description="消息ID")
    conversation_id: uuid.UUID = Field(description="对话ID")
    parent_id: Optional[uuid.UUID] = Field(None, description="父消息ID")
    tokens: int = Field(description="令牌数")
    metadata: Dict[str, Any] = Field(description="元数据")
    retrieved_docs: Optional[List[Dict[str, Any]]] = Field(None, description="检索文档")
    similarity_scores: Optional[List[float]] = Field(None, description="相似度分数")
    created_at: datetime = Field(description="创建时间")
    
    class Config:
        from_attributes = True


# ============================================================================
# 问答相关模型
# ============================================================================

class QuestionRequest(BaseModel):
    """
    问答请求模型
    """
    question: constr(min_length=1, max_length=1000) = Field(description="问题内容")
    conversation_id: Optional[uuid.UUID] = Field(None, description="对话ID")
    knowledge_id: Optional[uuid.UUID] = Field(None, description="知识库ID")
    model_name: str = Field(default="gpt-3.5-turbo", description="模型名称")
    temperature: confloat(ge=0.0, le=2.0) = Field(default=0.7, description="温度参数")
    max_tokens: conint(ge=1, le=4000) = Field(default=2000, description="最大令牌数")
    stream: bool = Field(default=False, description="是否流式响应")
    
    # 检索参数
    top_k: conint(ge=1, le=20) = Field(default=5, description="检索文档数量")
    score_threshold: confloat(ge=0.0, le=1.0) = Field(default=0.7, description="相似度阈值")
    
    @validator('question')
    def validate_question(cls, v):
        """验证问题内容"""
        return v.strip()


class AnswerResponse(BaseModel):
    """
    问答响应模型
    """
    answer: str = Field(description="回答内容")
    conversation_id: uuid.UUID = Field(description="对话ID")
    message_id: uuid.UUID = Field(description="消息ID")
    tokens_used: int = Field(description="使用的令牌数")
    retrieved_docs: List[Dict[str, Any]] = Field(description="检索到的文档")
    similarity_scores: List[float] = Field(description="相似度分数")
    processing_time: float = Field(description="处理时间（秒）")
    model_name: str = Field(description="使用的模型")
    
    class Config:
        from_attributes = True


# ============================================================================
# 文件上传相关模型
# ============================================================================

class FileUploadResponse(BaseModel):
    """
    文件上传响应模型
    """
    id: uuid.UUID = Field(description="上传ID")
    original_filename: str = Field(description="原始文件名")
    file_size: int = Field(description="文件大小")
    file_type: FileType = Field(description="文件类型")
    upload_source: str = Field(description="上传来源")
    is_processed: bool = Field(description="是否已处理")
    document_id: Optional[uuid.UUID] = Field(None, description="文档ID")
    created_at: datetime = Field(description="创建时间")
    
    class Config:
        from_attributes = True


# ============================================================================
# API密钥相关模型
# ============================================================================

class APIKeyCreate(BaseModel):
    """
    API密钥创建模型
    """
    name: constr(min_length=1, max_length=100) = Field(description="密钥名称")
    permissions: List[str] = Field(default_factory=list, description="权限列表")
    rate_limit: conint(ge=1, le=10000) = Field(default=1000, description="速率限制")
    expires_at: Optional[datetime] = Field(None, description="过期时间")
    
    @validator('name')
    def validate_name(cls, v):
        """验证密钥名称"""
        return v.strip()


class APIKeyResponse(BaseModel):
    """
    API密钥响应模型
    """
    id: uuid.UUID = Field(description="密钥ID")
    name: str = Field(description="密钥名称")
    key_prefix: str = Field(description="密钥前缀")
    permissions: List[str] = Field(description="权限列表")
    rate_limit: int = Field(description="速率限制")
    is_active: bool = Field(description="是否激活")
    usage_count: int = Field(description="使用次数")
    last_used_at: Optional[datetime] = Field(None, description="最后使用时间")
    created_at: datetime = Field(description="创建时间")
    expires_at: Optional[datetime] = Field(None, description="过期时间")
    
    class Config:
        from_attributes = True


class APIKeyGenerated(APIKeyResponse):
    """
    API密钥生成响应模型（包含完整密钥）
    """
    api_key: str = Field(description="完整API密钥")


# ============================================================================
# 统计相关模型
# ============================================================================

class SystemStats(BaseModel):
    """
    系统统计模型
    """
    total_users: int = Field(description="总用户数")
    total_documents: int = Field(description="总文档数")
    total_conversations: int = Field(description="总对话数")
    total_messages: int = Field(description="总消息数")
    total_knowledge_bases: int = Field(description="总知识库数")
    total_vectors: int = Field(description="总向量数")
    
    # 今日统计
    today_users: int = Field(description="今日新增用户")
    today_documents: int = Field(description="今日新增文档")
    today_conversations: int = Field(description="今日新增对话")
    today_messages: int = Field(description="今日新增消息")
    
    # 存储统计
    total_storage_size: int = Field(description="总存储大小（字节）")
    avg_document_size: float = Field(description="平均文档大小（字节）")
    
    # 性能统计
    avg_response_time: float = Field(description="平均响应时间（秒）")
    avg_tokens_per_message: float = Field(description="平均每消息令牌数")


class UserStats(BaseModel):
    """
    用户统计模型
    """
    document_count: int = Field(description="文档数量")
    conversation_count: int = Field(description="对话数量")
    message_count: int = Field(description="消息数量")
    knowledge_base_count: int = Field(description="知识库数量")
    total_tokens_used: int = Field(description="总使用令牌数")
    total_storage_used: int = Field(description="总使用存储（字节）")
    
    # 本月统计
    monthly_documents: int = Field(description="本月新增文档")
    monthly_conversations: int = Field(description="本月新增对话")
    monthly_messages: int = Field(description="本月新增消息")
    monthly_tokens: int = Field(description="本月使用令牌")


# ============================================================================
# 搜索相关模型
# ============================================================================

class SearchRequest(BaseModel):
    """
    搜索请求模型
    """
    query: constr(min_length=1, max_length=500) = Field(description="搜索查询")
    knowledge_id: Optional[uuid.UUID] = Field(None, description="知识库ID")
    document_ids: Optional[List[uuid.UUID]] = Field(None, description="文档ID列表")
    top_k: conint(ge=1, le=50) = Field(default=10, description="返回结果数量")
    score_threshold: confloat(ge=0.0, le=1.0) = Field(default=0.5, description="相似度阈值")
    include_metadata: bool = Field(default=True, description="是否包含元数据")
    
    @validator('query')
    def validate_query(cls, v):
        """验证搜索查询"""
        return v.strip()


class SearchResult(BaseModel):
    """
    搜索结果模型
    """
    content: str = Field(description="内容片段")
    score: float = Field(description="相似度分数")
    document_id: uuid.UUID = Field(description="文档ID")
    document_title: str = Field(description="文档标题")
    chunk_index: int = Field(description="分块索引")
    metadata: Dict[str, Any] = Field(description="元数据")


class SearchResponse(BaseModel):
    """
    搜索响应模型
    """
    results: List[SearchResult] = Field(description="搜索结果")
    total_results: int = Field(description="总结果数")
    query_time: float = Field(description="查询时间（秒）")
    query: str = Field(description="搜索查询")


# ============================================================================
# 健康检查相关模型
# ============================================================================

class HealthCheck(BaseModel):
    """
    健康检查模型
    """
    status: str = Field(description="服务状态")
    timestamp: datetime = Field(default_factory=datetime.now, description="检查时间")
    version: str = Field(description="服务版本")
    uptime: float = Field(description="运行时间（秒）")
    
    # 组件状态
    database: str = Field(description="数据库状态")
    redis: str = Field(description="Redis状态")
    vector_store: str = Field(description="向量存储状态")
    ai_service: str = Field(description="AI服务状态")
    
    # 性能指标
    memory_usage: float = Field(description="内存使用率")
    cpu_usage: float = Field(description="CPU使用率")
    disk_usage: float = Field(description="磁盘使用率")


if __name__ == "__main__":
    # 测试代码
    import json
    
    # 测试用户创建模型
    user_data = {
        "username": "testuser",
        "email": "test@example.com",
        "full_name": "Test User",
        "password": "TestPass123!",
        "confirm_password": "TestPass123!"
    }
    
    try:
        user = UserCreate(**user_data)
        print(f"用户创建模型验证成功: {user}")
    except Exception as e:
        print(f"用户创建模型验证失败: {e}")
    
    # 测试分页参数
    pagination = PaginationParams(page=2, size=10)
    print(f"分页参数: page={pagination.page}, size={pagination.size}, offset={pagination.offset}")
    
    # 测试分页响应
    pagination_response = PaginationResponse(
        total=100,
        page=2,
        size=10
    )
    print(f"分页响应: {pagination_response}")
    
    # 测试问答请求
    question_data = {
        "question": "什么是人工智能？",
        "model_name": "gpt-3.5-turbo",
        "temperature": 0.7,
        "max_tokens": 1000
    }
    
    try:
        question = QuestionRequest(**question_data)
        print(f"问答请求模型验证成功: {question}")
    except Exception as e:
        print(f"问答请求模型验证失败: {e}")
    
    print("所有模型测试完成！")