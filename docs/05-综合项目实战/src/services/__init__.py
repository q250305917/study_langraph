#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
服务层模块

本模块包含所有业务逻辑服务：
1. 用户服务 - 用户管理和认证
2. 文档服务 - 文档处理和管理
3. 知识库服务 - 知识库管理
4. 对话服务 - 对话和消息管理
5. 问答服务 - 智能问答功能
6. 文件服务 - 文件上传和处理
7. 搜索服务 - 向量搜索和检索
8. AI服务 - AI模型调用

Author: Assistant
Date: 2024
"""

from .user_service import UserService
from .document_service import DocumentService
from .knowledge_service import KnowledgeService
from .conversation_service import ConversationService
from .qa_service import QAService
from .file_service import FileService
from .search_service import SearchService
from .ai_service import AIService

__all__ = [
    "UserService",
    "DocumentService", 
    "KnowledgeService",
    "ConversationService",
    "QAService",
    "FileService",
    "SearchService",
    "AIService"
]