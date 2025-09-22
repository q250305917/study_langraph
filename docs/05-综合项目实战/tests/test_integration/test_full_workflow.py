#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
完整工作流集成测试模块

本模块包含完整的端到端集成测试，验证整个系统的工作流程。
测试从用户注册、知识库创建、文档上传、AI对话到工作流执行的完整流程。

主要测试场景：
1. 用户生命周期管理
2. 知识库完整工作流
3. AI对话集成测试
4. 工作流端到端测试
5. 系统性能集成测试
6. 错误恢复集成测试

Author: Assistant
Date: 2024-01-20
"""

import pytest
import asyncio
import tempfile
import os
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, AsyncMock
from httpx import AsyncClient
from fastapi.testclient import TestClient

from src.main import app
from src.models.user import User
from src.models.knowledge_base import KnowledgeBase
from src.models.document import Document
from src.models.conversation import Conversation, Message
from src.models.workflow import Workflow, WorkflowStep, WorkflowExecution
from src.services.vector_service import VectorService
from src.services.ai_service import AIService
from src.services.cache_service import CacheService
from src.services.notification_service import NotificationService
from src.services.workflow_service import WorkflowService
from src.utils.security import SecurityManager
from src.utils.helpers import FileHelper, DataHelper
from tests.conftest import (
    test_db, test_client, test_user, test_knowledge_base,
    mock_vector_service, mock_ai_service, mock_cache_service
)


class TestUserLifecycleIntegration:
    """用户生命周期集成测试类
    
    测试用户从注册到使用系统各功能的完整流程。
    """
    
    @pytest.mark.asyncio
    async def test_complete_user_lifecycle(self, test_client, test_db):
        """测试完整用户生命周期"""
        # 1. 用户注册
        register_data = {
            "username": "integration_user",
            "email": "integration@test.com",
            "password": "SecurePass123!",
            "full_name": "集成测试用户"
        }
        
        response = test_client.post("/api/auth/register", json=register_data)
        assert response.status_code == 201
        user_data = response.json()
        user_id = user_data["id"]
        
        # 2. 用户登录
        login_data = {
            "username": "integration_user",
            "password": "SecurePass123!"
        }
        
        response = test_client.post("/api/auth/login", json=login_data)
        assert response.status_code == 200
        token_data = response.json()
        access_token = token_data["access_token"]
        
        headers = {"Authorization": f"Bearer {access_token}"}
        
        # 3. 获取用户信息
        response = test_client.get("/api/users/me", headers=headers)
        assert response.status_code == 200
        user_info = response.json()
        assert user_info["username"] == "integration_user"
        
        # 4. 更新用户资料
        update_data = {
            "full_name": "更新后的用户名",
            "bio": "这是集成测试用户"
        }
        
        response = test_client.put("/api/users/me", json=update_data, headers=headers)
        assert response.status_code == 200
        
        # 5. 创建知识库
        kb_data = {
            "name": "集成测试知识库",
            "description": "用于集成测试的知识库",
            "is_public": False
        }
        
        response = test_client.post("/api/knowledge-bases", json=kb_data, headers=headers)
        assert response.status_code == 201
        kb_info = response.json()
        kb_id = kb_info["id"]
        
        # 6. 上传文档
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            f.write("这是集成测试文档内容。\n包含一些测试信息。")
            temp_file = f.name
        
        try:
            with open(temp_file, 'rb') as f:
                files = {"file": ("test_doc.txt", f, "text/plain")}
                data = {"knowledge_base_id": kb_id}
                
                response = test_client.post(
                    "/api/documents/upload",
                    files=files,
                    data=data,
                    headers=headers
                )
                assert response.status_code == 201
                doc_info = response.json()
                doc_id = doc_info["id"]
        finally:
            os.unlink(temp_file)
        
        # 7. 创建对话
        conversation_data = {
            "title": "集成测试对话",
            "knowledge_base_id": kb_id
        }
        
        response = test_client.post(
            "/api/conversations",
            json=conversation_data,
            headers=headers
        )
        assert response.status_code == 201
        conv_info = response.json()
        conv_id = conv_info["id"]
        
        # 8. 发送消息
        message_data = {
            "content": "请介绍一下上传的文档内容",
            "conversation_id": conv_id
        }
        
        response = test_client.post(
            "/api/conversations/message",
            json=message_data,
            headers=headers
        )
        assert response.status_code == 200
        
        # 9. 获取对话历史
        response = test_client.get(f"/api/conversations/{conv_id}/messages", headers=headers)
        assert response.status_code == 200
        messages = response.json()
        assert len(messages) >= 2  # 用户消息和AI回复
        
        # 10. 删除资源
        # 删除文档
        response = test_client.delete(f"/api/documents/{doc_id}", headers=headers)
        assert response.status_code == 204
        
        # 删除知识库
        response = test_client.delete(f"/api/knowledge-bases/{kb_id}", headers=headers)
        assert response.status_code == 204
        
        # 11. 用户注销
        response = test_client.post("/api/auth/logout", headers=headers)
        assert response.status_code == 200
    
    @pytest.mark.asyncio
    async def test_user_permission_integration(self, test_client, test_db):
        """测试用户权限集成"""
        # 创建管理员用户
        admin_data = {
            "username": "admin_user",
            "email": "admin@test.com",
            "password": "AdminPass123!",
            "role": "admin"
        }
        
        response = test_client.post("/api/auth/register", json=admin_data)
        assert response.status_code == 201
        
        # 管理员登录
        login_data = {"username": "admin_user", "password": "AdminPass123!"}
        response = test_client.post("/api/auth/login", json=login_data)
        admin_token = response.json()["access_token"]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        
        # 创建普通用户
        user_data = {
            "username": "normal_user",
            "email": "normal@test.com",
            "password": "UserPass123!"
        }
        
        response = test_client.post("/api/auth/register", json=user_data)
        user_id = response.json()["id"]
        
        # 普通用户登录
        login_data = {"username": "normal_user", "password": "UserPass123!"}
        response = test_client.post("/api/auth/login", json=login_data)
        user_token = response.json()["access_token"]
        user_headers = {"Authorization": f"Bearer {user_token}"}
        
        # 测试管理员权限
        response = test_client.get("/api/admin/users", headers=admin_headers)
        assert response.status_code == 200
        
        # 测试普通用户无管理员权限
        response = test_client.get("/api/admin/users", headers=user_headers)
        assert response.status_code == 403
        
        # 管理员可以管理用户
        update_data = {"is_active": False}
        response = test_client.put(
            f"/api/admin/users/{user_id}",
            json=update_data,
            headers=admin_headers
        )
        assert response.status_code == 200
        
        # 被禁用的用户无法访问
        response = test_client.get("/api/users/me", headers=user_headers)
        assert response.status_code == 401


class TestKnowledgeBaseWorkflowIntegration:
    """知识库工作流集成测试类
    
    测试知识库从创建到使用的完整工作流程。
    """
    
    @pytest.mark.asyncio
    async def test_knowledge_base_complete_workflow(
        self, test_client, test_user, mock_vector_service, mock_ai_service
    ):
        """测试知识库完整工作流"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # 1. 创建知识库
        kb_data = {
            "name": "技术文档库",
            "description": "存储技术文档的知识库",
            "is_public": True,
            "settings": {
                "chunk_size": 1000,
                "chunk_overlap": 200,
                "embedding_model": "text-embedding-ada-002"
            }
        }
        
        response = test_client.post("/api/knowledge-bases", json=kb_data, headers=headers)
        assert response.status_code == 201
        kb_info = response.json()
        kb_id = kb_info["id"]
        
        # 2. 批量上传文档
        documents = [
            ("Python基础.txt", "Python是一种高级编程语言，具有简洁的语法和强大的功能。"),
            ("FastAPI教程.txt", "FastAPI是一个现代、快速的Web框架，用于构建API。"),
            ("数据库设计.txt", "数据库设计是软件开发中的重要环节，需要考虑性能和扩展性。")
        ]
        
        doc_ids = []
        for filename, content in documents:
            with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
                f.write(content)
                temp_file = f.name
            
            try:
                with open(temp_file, 'rb') as f:
                    files = {"file": (filename, f, "text/plain")}
                    data = {"knowledge_base_id": kb_id}
                    
                    response = test_client.post(
                        "/api/documents/upload",
                        files=files,
                        data=data,
                        headers=headers
                    )
                    assert response.status_code == 201
                    doc_ids.append(response.json()["id"])
            finally:
                os.unlink(temp_file)
        
        # 3. 等待文档处理完成
        import time
        time.sleep(2)  # 模拟处理时间
        
        # 4. 验证文档状态
        for doc_id in doc_ids:
            response = test_client.get(f"/api/documents/{doc_id}", headers=headers)
            assert response.status_code == 200
            doc_info = response.json()
            assert doc_info["status"] == "processed"
        
        # 5. 搜索文档
        search_data = {
            "query": "Python编程",
            "knowledge_base_id": kb_id,
            "limit": 5
        }
        
        response = test_client.post("/api/search", json=search_data, headers=headers)
        assert response.status_code == 200
        search_results = response.json()
        assert len(search_results["results"]) > 0
        
        # 6. 创建基于知识库的对话
        conversation_data = {
            "title": "技术咨询对话",
            "knowledge_base_id": kb_id,
            "settings": {
                "temperature": 0.7,
                "max_tokens": 1000
            }
        }
        
        response = test_client.post(
            "/api/conversations",
            json=conversation_data,
            headers=headers
        )
        assert response.status_code == 201
        conv_id = response.json()["id"]
        
        # 7. 进行多轮对话
        questions = [
            "什么是Python？",
            "FastAPI有什么优势？",
            "数据库设计需要注意什么？"
        ]
        
        for question in questions:
            message_data = {
                "content": question,
                "conversation_id": conv_id
            }
            
            response = test_client.post(
                "/api/conversations/message",
                json=message_data,
                headers=headers
            )
            assert response.status_code == 200
            
            # 验证AI回复包含相关信息
            ai_response = response.json()
            assert len(ai_response["content"]) > 0
        
        # 8. 获取知识库统计信息
        response = test_client.get(f"/api/knowledge-bases/{kb_id}/stats", headers=headers)
        assert response.status_code == 200
        stats = response.json()
        assert stats["document_count"] == 3
        assert stats["total_chunks"] > 0
        
        # 9. 导出知识库
        response = test_client.post(
            f"/api/knowledge-bases/{kb_id}/export",
            headers=headers
        )
        assert response.status_code == 200
        
        # 10. 更新知识库设置
        update_data = {
            "settings": {
                "chunk_size": 1500,
                "chunk_overlap": 300
            }
        }
        
        response = test_client.put(
            f"/api/knowledge-bases/{kb_id}",
            json=update_data,
            headers=headers
        )
        assert response.status_code == 200
    
    @pytest.mark.asyncio
    async def test_knowledge_base_collaboration(
        self, test_client, test_db
    ):
        """测试知识库协作功能"""
        # 创建两个用户
        users = []
        for i in range(2):
            user_data = {
                "username": f"collab_user_{i}",
                "email": f"collab{i}@test.com",
                "password": "CollabPass123!"
            }
            
            response = test_client.post("/api/auth/register", json=user_data)
            user_id = response.json()["id"]
            
            # 登录获取token
            login_data = {"username": f"collab_user_{i}", "password": "CollabPass123!"}
            response = test_client.post("/api/auth/login", json=login_data)
            token = response.json()["access_token"]
            
            users.append({
                "id": user_id,
                "token": token,
                "headers": {"Authorization": f"Bearer {token}"}
            })
        
        owner = users[0]
        collaborator = users[1]
        
        # 1. 所有者创建知识库
        kb_data = {
            "name": "协作知识库",
            "description": "用于测试协作功能",
            "is_public": False
        }
        
        response = test_client.post(
            "/api/knowledge-bases",
            json=kb_data,
            headers=owner["headers"]
        )
        assert response.status_code == 201
        kb_id = response.json()["id"]
        
        # 2. 协作者无法访问私有知识库
        response = test_client.get(
            f"/api/knowledge-bases/{kb_id}",
            headers=collaborator["headers"]
        )
        assert response.status_code == 403
        
        # 3. 所有者添加协作者
        member_data = {
            "user_id": collaborator["id"],
            "role": "editor"
        }
        
        response = test_client.post(
            f"/api/knowledge-bases/{kb_id}/members",
            json=member_data,
            headers=owner["headers"]
        )
        assert response.status_code == 201
        
        # 4. 协作者现在可以访问
        response = test_client.get(
            f"/api/knowledge-bases/{kb_id}",
            headers=collaborator["headers"]
        )
        assert response.status_code == 200
        
        # 5. 协作者上传文档
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            f.write("协作者上传的文档内容")
            temp_file = f.name
        
        try:
            with open(temp_file, 'rb') as f:
                files = {"file": ("collab_doc.txt", f, "text/plain")}
                data = {"knowledge_base_id": kb_id}
                
                response = test_client.post(
                    "/api/documents/upload",
                    files=files,
                    data=data,
                    headers=collaborator["headers"]
                )
                assert response.status_code == 201
        finally:
            os.unlink(temp_file)
        
        # 6. 所有者可以看到协作者的文档
        response = test_client.get(
            f"/api/knowledge-bases/{kb_id}/documents",
            headers=owner["headers"]
        )
        assert response.status_code == 200
        documents = response.json()
        assert len(documents) == 1
        
        # 7. 更改协作者权限为只读
        update_data = {"role": "viewer"}
        response = test_client.put(
            f"/api/knowledge-bases/{kb_id}/members/{collaborator['id']}",
            json=update_data,
            headers=owner["headers"]
        )
        assert response.status_code == 200
        
        # 8. 协作者无法再上传文档
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            f.write("尝试上传的文档")
            temp_file = f.name
        
        try:
            with open(temp_file, 'rb') as f:
                files = {"file": ("denied_doc.txt", f, "text/plain")}
                data = {"knowledge_base_id": kb_id}
                
                response = test_client.post(
                    "/api/documents/upload",
                    files=files,
                    data=data,
                    headers=collaborator["headers"]
                )
                assert response.status_code == 403
        finally:
            os.unlink(temp_file)


class TestAIConversationIntegration:
    """AI对话集成测试类
    
    测试AI对话功能的完整集成。
    """
    
    @pytest.mark.asyncio
    async def test_ai_conversation_with_context(
        self, test_client, test_user, mock_ai_service
    ):
        """测试带上下文的AI对话"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # 配置AI服务mock
        mock_ai_service.generate_response.return_value = {
            "content": "这是AI的回复",
            "usage": {"prompt_tokens": 100, "completion_tokens": 50}
        }
        
        # 1. 创建对话
        conversation_data = {
            "title": "AI助手对话",
            "settings": {
                "model": "gpt-3.5-turbo",
                "temperature": 0.7,
                "max_tokens": 1000,
                "system_prompt": "你是一个有用的AI助手"
            }
        }
        
        response = test_client.post(
            "/api/conversations",
            json=conversation_data,
            headers=headers
        )
        assert response.status_code == 201
        conv_id = response.json()["id"]
        
        # 2. 进行多轮对话，测试上下文保持
        conversation_flow = [
            ("我的名字是张三", "你好张三！很高兴认识你。"),
            ("我喜欢编程", "编程是一个很有趣的领域！你主要使用什么编程语言？"),
            ("我的名字是什么？", "你的名字是张三。"),
            ("我喜欢什么？", "你喜欢编程。")
        ]
        
        for user_msg, expected_context in conversation_flow:
            # 发送用户消息
            message_data = {
                "content": user_msg,
                "conversation_id": conv_id
            }
            
            # 更新mock返回值以反映上下文
            mock_ai_service.generate_response.return_value = {
                "content": expected_context,
                "usage": {"prompt_tokens": 100, "completion_tokens": 50}
            }
            
            response = test_client.post(
                "/api/conversations/message",
                json=message_data,
                headers=headers
            )
            assert response.status_code == 200
            
            ai_response = response.json()
            assert expected_context in ai_response["content"]
        
        # 3. 获取完整对话历史
        response = test_client.get(
            f"/api/conversations/{conv_id}/messages",
            headers=headers
        )
        assert response.status_code == 200
        messages = response.json()
        assert len(messages) == 8  # 4轮对话 = 8条消息
        
        # 4. 测试对话摘要
        response = test_client.post(
            f"/api/conversations/{conv_id}/summarize",
            headers=headers
        )
        assert response.status_code == 200
        summary = response.json()
        assert "summary" in summary
    
    @pytest.mark.asyncio
    async def test_ai_conversation_with_knowledge_base(
        self, test_client, test_user, mock_ai_service, mock_vector_service
    ):
        """测试基于知识库的AI对话"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # 1. 创建知识库并上传文档
        kb_data = {
            "name": "AI知识库",
            "description": "用于AI对话的知识库"
        }
        
        response = test_client.post("/api/knowledge-bases", json=kb_data, headers=headers)
        kb_id = response.json()["id"]
        
        # 上传测试文档
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            f.write("人工智能是计算机科学的一个分支，致力于创建能够执行通常需要人类智能的任务的系统。")
            temp_file = f.name
        
        try:
            with open(temp_file, 'rb') as f:
                files = {"file": ("ai_intro.txt", f, "text/plain")}
                data = {"knowledge_base_id": kb_id}
                
                response = test_client.post(
                    "/api/documents/upload",
                    files=files,
                    data=data,
                    headers=headers
                )
                assert response.status_code == 201
        finally:
            os.unlink(temp_file)
        
        # 2. 配置向量搜索mock
        mock_vector_service.search.return_value = [
            {
                "content": "人工智能是计算机科学的一个分支",
                "score": 0.95,
                "metadata": {"document_id": "doc1", "chunk_id": "chunk1"}
            }
        ]
        
        # 3. 创建基于知识库的对话
        conversation_data = {
            "title": "AI知识问答",
            "knowledge_base_id": kb_id,
            "settings": {
                "use_knowledge_base": True,
                "search_threshold": 0.8
            }
        }
        
        response = test_client.post(
            "/api/conversations",
            json=conversation_data,
            headers=headers
        )
        conv_id = response.json()["id"]
        
        # 4. 询问知识库相关问题
        mock_ai_service.generate_response.return_value = {
            "content": "根据知识库内容，人工智能是计算机科学的一个分支，致力于创建能够执行通常需要人类智能的任务的系统。",
            "usage": {"prompt_tokens": 150, "completion_tokens": 80},
            "sources": ["ai_intro.txt"]
        }
        
        message_data = {
            "content": "什么是人工智能？",
            "conversation_id": conv_id
        }
        
        response = test_client.post(
            "/api/conversations/message",
            json=message_data,
            headers=headers
        )
        assert response.status_code == 200
        
        ai_response = response.json()
        assert "人工智能" in ai_response["content"]
        assert "sources" in ai_response
        
        # 5. 验证向量搜索被调用
        mock_vector_service.search.assert_called()
    
    @pytest.mark.asyncio
    async def test_ai_conversation_error_handling(
        self, test_client, test_user, mock_ai_service
    ):
        """测试AI对话错误处理"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # 创建对话
        conversation_data = {"title": "错误测试对话"}
        response = test_client.post(
            "/api/conversations",
            json=conversation_data,
            headers=headers
        )
        conv_id = response.json()["id"]
        
        # 1. 测试AI服务异常
        mock_ai_service.generate_response.side_effect = Exception("AI服务暂时不可用")
        
        message_data = {
            "content": "测试消息",
            "conversation_id": conv_id
        }
        
        response = test_client.post(
            "/api/conversations/message",
            json=message_data,
            headers=headers
        )
        assert response.status_code == 500
        
        # 2. 测试恢复后正常工作
        mock_ai_service.generate_response.side_effect = None
        mock_ai_service.generate_response.return_value = {
            "content": "服务已恢复正常",
            "usage": {"prompt_tokens": 50, "completion_tokens": 25}
        }
        
        response = test_client.post(
            "/api/conversations/message",
            json=message_data,
            headers=headers
        )
        assert response.status_code == 200
        
        # 3. 测试超长消息处理
        long_message_data = {
            "content": "测试" * 10000,  # 超长消息
            "conversation_id": conv_id
        }
        
        response = test_client.post(
            "/api/conversations/message",
            json=long_message_data,
            headers=headers
        )
        # 应该被截断或拒绝
        assert response.status_code in [400, 413]


class TestWorkflowEndToEndIntegration:
    """工作流端到端集成测试类
    
    测试工作流从创建到执行的完整流程。
    """
    
    @pytest.mark.asyncio
    async def test_document_processing_workflow(
        self, test_client, test_user, mock_vector_service, mock_ai_service
    ):
        """测试文档处理工作流"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # 1. 创建文档处理工作流
        workflow_data = {
            "name": "文档处理流程",
            "description": "自动处理上传的文档",
            "trigger_type": "document_upload",
            "steps": [
                {
                    "name": "文档解析",
                    "type": "document_parse",
                    "config": {"extract_metadata": True}
                },
                {
                    "name": "内容分块",
                    "type": "text_chunk",
                    "config": {"chunk_size": 1000, "overlap": 200}
                },
                {
                    "name": "向量化",
                    "type": "vectorize",
                    "config": {"model": "text-embedding-ada-002"}
                },
                {
                    "name": "索引存储",
                    "type": "index_store",
                    "config": {"collection": "documents"}
                }
            ]
        }
        
        response = test_client.post(
            "/api/workflows",
            json=workflow_data,
            headers=headers
        )
        assert response.status_code == 201
        workflow_id = response.json()["id"]
        
        # 2. 创建知识库
        kb_data = {
            "name": "工作流测试库",
            "workflow_id": workflow_id
        }
        
        response = test_client.post("/api/knowledge-bases", json=kb_data, headers=headers)
        kb_id = response.json()["id"]
        
        # 3. 上传文档触发工作流
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            f.write("这是一个测试文档，包含多个段落。\n\n第二段内容用于测试分块功能。")
            temp_file = f.name
        
        try:
            with open(temp_file, 'rb') as f:
                files = {"file": ("workflow_test.txt", f, "text/plain")}
                data = {"knowledge_base_id": kb_id}
                
                response = test_client.post(
                    "/api/documents/upload",
                    files=files,
                    data=data,
                    headers=headers
                )
                assert response.status_code == 201
                doc_id = response.json()["id"]
        finally:
            os.unlink(temp_file)
        
        # 4. 检查工作流执行状态
        import time
        time.sleep(1)  # 等待工作流执行
        
        response = test_client.get(
            f"/api/workflows/{workflow_id}/executions",
            headers=headers
        )
        assert response.status_code == 200
        executions = response.json()
        assert len(executions) > 0
        
        execution_id = executions[0]["id"]
        
        # 5. 获取执行详情
        response = test_client.get(
            f"/api/workflows/executions/{execution_id}",
            headers=headers
        )
        assert response.status_code == 200
        execution_detail = response.json()
        assert execution_detail["status"] in ["running", "completed"]
        
        # 6. 验证文档处理结果
        response = test_client.get(f"/api/documents/{doc_id}", headers=headers)
        doc_info = response.json()
        assert doc_info["status"] == "processed"
        assert "chunks" in doc_info
    
    @pytest.mark.asyncio
    async def test_notification_workflow(
        self, test_client, test_user
    ):
        """测试通知工作流"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # 1. 创建通知工作流
        workflow_data = {
            "name": "用户通知流程",
            "description": "处理用户通知",
            "trigger_type": "user_action",
            "steps": [
                {
                    "name": "检查通知偏好",
                    "type": "check_preferences",
                    "config": {}
                },
                {
                    "name": "发送邮件",
                    "type": "send_email",
                    "config": {"template": "user_notification"}
                },
                {
                    "name": "记录日志",
                    "type": "log_event",
                    "config": {"level": "info"}
                }
            ]
        }
        
        response = test_client.post(
            "/api/workflows",
            json=workflow_data,
            headers=headers
        )
        workflow_id = response.json()["id"]
        
        # 2. 手动触发工作流
        trigger_data = {
            "workflow_id": workflow_id,
            "input_data": {
                "user_id": test_user["id"],
                "event_type": "document_uploaded",
                "message": "您的文档已成功上传"
            }
        }
        
        response = test_client.post(
            "/api/workflows/trigger",
            json=trigger_data,
            headers=headers
        )
        assert response.status_code == 200
        execution_id = response.json()["execution_id"]
        
        # 3. 监控执行进度
        max_attempts = 10
        for attempt in range(max_attempts):
            response = test_client.get(
                f"/api/workflows/executions/{execution_id}",
                headers=headers
            )
            execution = response.json()
            
            if execution["status"] == "completed":
                break
            elif execution["status"] == "failed":
                pytest.fail(f"工作流执行失败: {execution.get('error')}")
            
            time.sleep(0.5)
        
        assert execution["status"] == "completed"
        assert len(execution["step_results"]) == 3
    
    @pytest.mark.asyncio
    async def test_complex_workflow_with_conditions(
        self, test_client, test_user
    ):
        """测试包含条件分支的复杂工作流"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # 创建条件工作流
        workflow_data = {
            "name": "条件处理流程",
            "description": "根据条件执行不同步骤",
            "trigger_type": "manual",
            "steps": [
                {
                    "name": "检查文件类型",
                    "type": "check_file_type",
                    "config": {}
                },
                {
                    "name": "处理文本文件",
                    "type": "process_text",
                    "condition": "file_type == 'text'",
                    "config": {"extract_text": True}
                },
                {
                    "name": "处理图片文件",
                    "type": "process_image",
                    "condition": "file_type == 'image'",
                    "config": {"extract_metadata": True}
                },
                {
                    "name": "完成处理",
                    "type": "finalize",
                    "config": {"notify_user": True}
                }
            ]
        }
        
        response = test_client.post(
            "/api/workflows",
            json=workflow_data,
            headers=headers
        )
        workflow_id = response.json()["id"]
        
        # 测试文本文件处理路径
        trigger_data = {
            "workflow_id": workflow_id,
            "input_data": {
                "file_path": "test.txt",
                "file_type": "text"
            }
        }
        
        response = test_client.post(
            "/api/workflows/trigger",
            json=trigger_data,
            headers=headers
        )
        text_execution_id = response.json()["execution_id"]
        
        # 测试图片文件处理路径
        trigger_data["input_data"] = {
            "file_path": "test.jpg",
            "file_type": "image"
        }
        
        response = test_client.post(
            "/api/workflows/trigger",
            json=trigger_data,
            headers=headers
        )
        image_execution_id = response.json()["execution_id"]
        
        # 验证两个执行路径的结果
        for execution_id, expected_steps in [
            (text_execution_id, ["检查文件类型", "处理文本文件", "完成处理"]),
            (image_execution_id, ["检查文件类型", "处理图片文件", "完成处理"])
        ]:
            # 等待执行完成
            time.sleep(1)
            
            response = test_client.get(
                f"/api/workflows/executions/{execution_id}",
                headers=headers
            )
            execution = response.json()
            
            executed_steps = [step["name"] for step in execution["step_results"]]
            assert executed_steps == expected_steps


class TestSystemPerformanceIntegration:
    """系统性能集成测试类
    
    测试系统在高负载下的性能表现。
    """
    
    @pytest.mark.asyncio
    async def test_concurrent_user_operations(
        self, test_client, test_db
    ):
        """测试并发用户操作"""
        import asyncio
        import aiohttp
        
        # 创建多个用户
        users = []
        for i in range(10):
            user_data = {
                "username": f"perf_user_{i}",
                "email": f"perf{i}@test.com",
                "password": "PerfPass123!"
            }
            
            response = test_client.post("/api/auth/register", json=user_data)
            user_id = response.json()["id"]
            
            # 登录获取token
            login_data = {"username": f"perf_user_{i}", "password": "PerfPass123!"}
            response = test_client.post("/api/auth/login", json=login_data)
            token = response.json()["access_token"]
            
            users.append({"id": user_id, "token": token})
        
        async def user_operations(user):
            """单个用户的操作序列"""
            headers = {"Authorization": f"Bearer {user['token']}"}
            
            # 创建知识库
            kb_data = {
                "name": f"性能测试库_{user['id']}",
                "description": "性能测试用知识库"
            }
            
            async with aiohttp.ClientSession() as session:
                # 创建知识库
                async with session.post(
                    "http://localhost:8000/api/knowledge-bases",
                    json=kb_data,
                    headers=headers
                ) as resp:
                    kb_info = await resp.json()
                    kb_id = kb_info["id"]
                
                # 创建对话
                conv_data = {
                    "title": f"性能测试对话_{user['id']}",
                    "knowledge_base_id": kb_id
                }
                
                async with session.post(
                    "http://localhost:8000/api/conversations",
                    json=conv_data,
                    headers=headers
                ) as resp:
                    conv_info = await resp.json()
                    conv_id = conv_info["id"]
                
                # 发送多条消息
                for j in range(5):
                    message_data = {
                        "content": f"用户{user['id']}的第{j+1}条消息",
                        "conversation_id": conv_id
                    }
                    
                    async with session.post(
                        "http://localhost:8000/api/conversations/message",
                        json=message_data,
                        headers=headers
                    ) as resp:
                        assert resp.status == 200
        
        # 并发执行用户操作
        start_time = time.time()
        await asyncio.gather(*[user_operations(user) for user in users])
        end_time = time.time()
        
        # 验证性能指标
        total_time = end_time - start_time
        assert total_time < 30  # 所有操作应在30秒内完成
        
        # 验证数据一致性
        response = test_client.get("/api/admin/stats")
        if response.status_code == 200:
            stats = response.json()
            assert stats["total_users"] >= 10
            assert stats["total_knowledge_bases"] >= 10
            assert stats["total_conversations"] >= 10
    
    @pytest.mark.asyncio
    async def test_large_document_processing(
        self, test_client, test_user, mock_vector_service
    ):
        """测试大文档处理性能"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # 创建知识库
        kb_data = {
            "name": "大文档测试库",
            "description": "用于测试大文档处理"
        }
        
        response = test_client.post("/api/knowledge-bases", json=kb_data, headers=headers)
        kb_id = response.json()["id"]
        
        # 创建大文档（模拟）
        large_content = "这是一个大文档的内容。" * 10000  # 约200KB
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            f.write(large_content)
            temp_file = f.name
        
        try:
            start_time = time.time()
            
            with open(temp_file, 'rb') as f:
                files = {"file": ("large_doc.txt", f, "text/plain")}
                data = {"knowledge_base_id": kb_id}
                
                response = test_client.post(
                    "/api/documents/upload",
                    files=files,
                    data=data,
                    headers=headers
                )
                assert response.status_code == 201
                doc_id = response.json()["id"]
            
            upload_time = time.time() - start_time
            
            # 等待处理完成
            max_wait = 60  # 最多等待60秒
            wait_start = time.time()
            
            while time.time() - wait_start < max_wait:
                response = test_client.get(f"/api/documents/{doc_id}", headers=headers)
                doc_info = response.json()
                
                if doc_info["status"] == "processed":
                    break
                elif doc_info["status"] == "failed":
                    pytest.fail(f"文档处理失败: {doc_info.get('error')}")
                
                time.sleep(1)
            
            processing_time = time.time() - wait_start
            
            # 验证性能指标
            assert upload_time < 10  # 上传应在10秒内完成
            assert processing_time < 60  # 处理应在60秒内完成
            assert doc_info["status"] == "processed"
            
            # 验证分块结果
            assert "chunks" in doc_info
            assert len(doc_info["chunks"]) > 10  # 大文档应该被分成多个块
            
        finally:
            os.unlink(temp_file)
    
    @pytest.mark.asyncio
    async def test_memory_usage_under_load(
        self, test_client, test_user
    ):
        """测试负载下的内存使用"""
        import psutil
        import os
        
        # 获取当前进程
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # 执行大量操作
        for i in range(100):
            # 创建对话
            conv_data = {"title": f"内存测试对话_{i}"}
            response = test_client.post(
                "/api/conversations",
                json=conv_data,
                headers=headers
            )
            conv_id = response.json()["id"]
            
            # 发送消息
            message_data = {
                "content": f"测试消息_{i}",
                "conversation_id": conv_id
            }
            
            response = test_client.post(
                "/api/conversations/message",
                json=message_data,
                headers=headers
            )
            
            # 每10次操作检查一次内存
            if i % 10 == 0:
                current_memory = process.memory_info().rss / 1024 / 1024
                memory_increase = current_memory - initial_memory
                
                # 内存增长不应超过500MB
                assert memory_increase < 500, f"内存使用过多: {memory_increase}MB"
        
        # 最终内存检查
        final_memory = process.memory_info().rss / 1024 / 1024
        total_increase = final_memory - initial_memory
        
        # 总内存增长不应超过1GB
        assert total_increase < 1024, f"总内存增长过多: {total_increase}MB"


class TestErrorRecoveryIntegration:
    """错误恢复集成测试类
    
    测试系统在各种错误情况下的恢复能力。
    """
    
    @pytest.mark.asyncio
    async def test_database_connection_recovery(
        self, test_client, test_user
    ):
        """测试数据库连接恢复"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # 正常操作
        response = test_client.get("/api/users/me", headers=headers)
        assert response.status_code == 200
        
        # 模拟数据库连接问题
        with patch('src.database.get_db') as mock_db:
            mock_db.side_effect = Exception("数据库连接失败")
            
            response = test_client.get("/api/users/me", headers=headers)
            assert response.status_code == 500
        
        # 恢复后应该正常工作
        response = test_client.get("/api/users/me", headers=headers)
        assert response.status_code == 200
    
    @pytest.mark.asyncio
    async def test_external_service_failure_recovery(
        self, test_client, test_user, mock_ai_service
    ):
        """测试外部服务故障恢复"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # 创建对话
        conv_data = {"title": "故障恢复测试"}
        response = test_client.post(
            "/api/conversations",
            json=conv_data,
            headers=headers
        )
        conv_id = response.json()["id"]
        
        # 模拟AI服务故障
        mock_ai_service.generate_response.side_effect = Exception("AI服务不可用")
        
        message_data = {
            "content": "测试消息",
            "conversation_id": conv_id
        }
        
        # 第一次请求应该失败
        response = test_client.post(
            "/api/conversations/message",
            json=message_data,
            headers=headers
        )
        assert response.status_code == 500
        
        # 恢复AI服务
        mock_ai_service.generate_response.side_effect = None
        mock_ai_service.generate_response.return_value = {
            "content": "服务已恢复",
            "usage": {"prompt_tokens": 10, "completion_tokens": 5}
        }
        
        # 重试应该成功
        response = test_client.post(
            "/api/conversations/message",
            json=message_data,
            headers=headers
        )
        assert response.status_code == 200
        assert "服务已恢复" in response.json()["content"]
    
    @pytest.mark.asyncio
    async def test_partial_failure_handling(
        self, test_client, test_user, mock_vector_service
    ):
        """测试部分失败处理"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # 创建知识库
        kb_data = {"name": "部分失败测试库"}
        response = test_client.post("/api/knowledge-bases", json=kb_data, headers=headers)
        kb_id = response.json()["id"]
        
        # 批量上传文档，模拟部分失败
        documents = [
            ("success1.txt", "成功文档1"),
            ("failure.txt", "失败文档"),
            ("success2.txt", "成功文档2")
        ]
        
        # 配置向量服务模拟部分失败
        def mock_add_document(doc_id, content, metadata):
            if "failure" in metadata.get("filename", ""):
                raise Exception("向量化失败")
            return {"success": True}
        
        mock_vector_service.add_document.side_effect = mock_add_document
        
        results = []
        for filename, content in documents:
            with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
                f.write(content)
                temp_file = f.name
            
            try:
                with open(temp_file, 'rb') as f:
                    files = {"file": (filename, f, "text/plain")}
                    data = {"knowledge_base_id": kb_id}
                    
                    response = test_client.post(
                        "/api/documents/upload",
                        files=files,
                        data=data,
                        headers=headers
                    )
                    results.append((filename, response.status_code))
            finally:
                os.unlink(temp_file)
        
        # 验证结果：成功的文档应该上传成功，失败的应该有错误处理
        success_count = sum(1 for _, status in results if status == 201)
        assert success_count >= 2  # 至少有2个成功
        
        # 检查知识库状态
        response = test_client.get(f"/api/knowledge-bases/{kb_id}", headers=headers)
        kb_info = response.json()
        assert kb_info["document_count"] >= 2  # 成功的文档应该被计入
    
    @pytest.mark.asyncio
    async def test_transaction_rollback(
        self, test_client, test_user, test_db
    ):
        """测试事务回滚"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # 获取初始状态
        response = test_client.get("/api/knowledge-bases", headers=headers)
        initial_count = len(response.json())
        
        # 模拟创建知识库时发生错误
        with patch('src.services.knowledge_base_service.KnowledgeBaseService.create') as mock_create:
            mock_create.side_effect = Exception("创建过程中发生错误")
            
            kb_data = {
                "name": "事务测试库",
                "description": "测试事务回滚"
            }
            
            response = test_client.post(
                "/api/knowledge-bases",
                json=kb_data,
                headers=headers
            )
            assert response.status_code == 500
        
        # 验证数据库状态没有改变
        response = test_client.get("/api/knowledge-bases", headers=headers)
        final_count = len(response.json())
        assert final_count == initial_count  # 数量应该没有变化
    
    @pytest.mark.asyncio
    async def test_cascading_failure_recovery(
        self, test_client, test_user, mock_vector_service, mock_ai_service
    ):
        """测试级联故障恢复"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # 创建知识库和对话
        kb_data = {"name": "级联故障测试库"}
        response = test_client.post("/api/knowledge-bases", json=kb_data, headers=headers)
        kb_id = response.json()["id"]
        
        conv_data = {"title": "级联故障测试", "knowledge_base_id": kb_id}
        response = test_client.post("/api/conversations", json=conv_data, headers=headers)
        conv_id = response.json()["id"]
        
        # 模拟多个服务同时故障
        mock_vector_service.search.side_effect = Exception("向量服务故障")
        mock_ai_service.generate_response.side_effect = Exception("AI服务故障")
        
        message_data = {
            "content": "测试级联故障",
            "conversation_id": conv_id
        }
        
        # 请求应该失败
        response = test_client.post(
            "/api/conversations/message",
            json=message_data,
            headers=headers
        )
        assert response.status_code == 500
        
        # 逐步恢复服务
        # 1. 先恢复向量服务
        mock_vector_service.search.side_effect = None
        mock_vector_service.search.return_value = []
        
        # AI服务仍然故障，应该仍然失败
        response = test_client.post(
            "/api/conversations/message",
            json=message_data,
            headers=headers
        )
        assert response.status_code == 500
        
        # 2. 恢复AI服务
        mock_ai_service.generate_response.side_effect = None
        mock_ai_service.generate_response.return_value = {
            "content": "所有服务已恢复",
            "usage": {"prompt_tokens": 20, "completion_tokens": 10}
        }
        
        # 现在应该成功
        response = test_client.post(
            "/api/conversations/message",
            json=message_data,
            headers=headers
        )
        assert response.status_code == 200
        assert "所有服务已恢复" in response.json()["content"]


class TestDataConsistencyIntegration:
    """数据一致性集成测试类
    
    测试系统在各种操作下的数据一致性。
    """
    
    @pytest.mark.asyncio
    async def test_concurrent_document_operations(
        self, test_client, test_db
    ):
        """测试并发文档操作的数据一致性"""
        import asyncio
        import threading
        
        # 创建用户和知识库
        user_data = {
            "username": "consistency_user",
            "email": "consistency@test.com",
            "password": "ConsistencyPass123!"
        }
        
        response = test_client.post("/api/auth/register", json=user_data)
        user_id = response.json()["id"]
        
        login_data = {"username": "consistency_user", "password": "ConsistencyPass123!"}
        response = test_client.post("/api/auth/login", json=login_data)
        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        kb_data = {"name": "一致性测试库"}
        response = test_client.post("/api/knowledge-bases", json=kb_data, headers=headers)
        kb_id = response.json()["id"]
        
        # 并发上传文档
        def upload_document(doc_index):
            content = f"并发测试文档 {doc_index} 的内容"
            
            with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
                f.write(content)
                temp_file = f.name
            
            try:
                with open(temp_file, 'rb') as f:
                    files = {"file": (f"concurrent_doc_{doc_index}.txt", f, "text/plain")}
                    data = {"knowledge_base_id": kb_id}
                    
                    response = test_client.post(
                        "/api/documents/upload",
                        files=files,
                        data=data,
                        headers=headers
                    )
                    return response.status_code == 201
            finally:
                os.unlink(temp_file)
        
        # 启动多个线程并发上传
        threads = []
        results = []
        
        for i in range(10):
            thread = threading.Thread(
                target=lambda idx=i: results.append(upload_document(idx))
            )
            threads.append(thread)
            thread.start()
        
        # 等待所有线程完成
        for thread in threads:
            thread.join()
        
        # 验证结果
        success_count = sum(results)
        assert success_count == 10  # 所有上传都应该成功
        
        # 验证知识库状态一致性
        response = test_client.get(f"/api/knowledge-bases/{kb_id}", headers=headers)
        kb_info = response.json()
        assert kb_info["document_count"] == 10
        
        # 验证文档列表
        response = test_client.get(f"/api/knowledge-bases/{kb_id}/documents", headers=headers)
        documents = response.json()
        assert len(documents) == 10
        
        # 验证每个文档的唯一性
        doc_names = [doc["filename"] for doc in documents]
        assert len(set(doc_names)) == 10  # 所有文档名都应该是唯一的
    
    @pytest.mark.asyncio
    async def test_user_permission_consistency(
        self, test_client, test_db
    ):
        """测试用户权限一致性"""
        # 创建管理员和普通用户
        admin_data = {
            "username": "admin_consistency",
            "email": "admin_consistency@test.com",
            "password": "AdminPass123!",
            "role": "admin"
        }
        
        response = test_client.post("/api/auth/register", json=admin_data)
        admin_id = response.json()["id"]
        
        user_data = {
            "username": "user_consistency",
            "email": "user_consistency@test.com",
            "password": "UserPass123!"
        }
        
        response = test_client.post("/api/auth/register", json=user_data)
        user_id = response.json()["id"]
        
        # 获取tokens
        admin_login = {"username": "admin_consistency", "password": "AdminPass123!"}
        response = test_client.post("/api/auth/login", json=admin_login)
        admin_token = response.json()["access_token"]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        
        user_login = {"username": "user_consistency", "password": "UserPass123!"}
        response = test_client.post("/api/auth/login", json=user_login)
        user_token = response.json()["access_token"]
        user_headers = {"Authorization": f"Bearer {user_token}"}
        
        # 普通用户创建私有知识库
        kb_data = {
            "name": "私有知识库",
            "is_public": False
        }
        
        response = test_client.post("/api/knowledge-bases", json=kb_data, headers=user_headers)
        kb_id = response.json()["id"]
        
        # 验证权限一致性
        # 1. 用户可以访问自己的知识库
        response = test_client.get(f"/api/knowledge-bases/{kb_id}", headers=user_headers)
        assert response.status_code == 200
        
        # 2. 管理员可以访问所有知识库
        response = test_client.get(f"/api/knowledge-bases/{kb_id}", headers=admin_headers)
        assert response.status_code == 200
        
        # 3. 创建另一个用户，不应该能访问
        other_user_data = {
            "username": "other_user",
            "email": "other@test.com",
            "password": "OtherPass123!"
        }
        
        response = test_client.post("/api/auth/register", json=other_user_data)
        
        other_login = {"username": "other_user", "password": "OtherPass123!"}
        response = test_client.post("/api/auth/login", json=other_login)
        other_token = response.json()["access_token"]
        other_headers = {"Authorization": f"Bearer {other_token}"}
        
        response = test_client.get(f"/api/knowledge-bases/{kb_id}", headers=other_headers)
        assert response.status_code == 403
        
        # 4. 添加协作者后应该能访问
        member_data = {
            "user_id": response.json()["id"],  # other_user的ID
            "role": "viewer"
        }
        
        response = test_client.post(
            f"/api/knowledge-bases/{kb_id}/members",
            json=member_data,
            headers=user_headers
        )
        assert response.status_code == 201
        
        # 现在other_user应该能访问
        response = test_client.get(f"/api/knowledge-bases/{kb_id}", headers=other_headers)
        assert response.status_code == 200
    
    @pytest.mark.asyncio
    async def test_workflow_state_consistency(
        self, test_client, test_user
    ):
        """测试工作流状态一致性"""
        headers = {"Authorization": f"Bearer {test_user['token']}"}
        
        # 创建工作流
        workflow_data = {
            "name": "状态一致性测试流程",
            "description": "测试工作流状态一致性",
            "trigger_type": "manual",
            "steps": [
                {
                    "name": "步骤1",
                    "type": "test_step",
                    "config": {"duration": 1}
                },
                {
                    "name": "步骤2",
                    "type": "test_step",
                    "config": {"duration": 2}
                },
                {
                    "name": "步骤3",
                    "type": "test_step",
                    "config": {"duration": 1}
                }
            ]
        }
        
        response = test_client.post("/api/workflows", json=workflow_data, headers=headers)
        workflow_id = response.json()["id"]
        
        # 触发工作流执行
        trigger_data = {
            "workflow_id": workflow_id,
            "input_data": {"test": "data"}
        }
        
        response = test_client.post("/api/workflows/trigger", json=trigger_data, headers=headers)
        execution_id = response.json()["execution_id"]
        
        # 监控执行状态变化
        states = []
        max_checks = 20
        
        for _ in range(max_checks):
            response = test_client.get(
                f"/api/workflows/executions/{execution_id}",
                headers=headers
            )
            execution = response.json()
            states.append(execution["status"])
            
            if execution["status"] in ["completed", "failed"]:
                break
            
            time.sleep(0.5)
        
        # 验证状态转换的一致性
        # 状态应该按照 pending -> running -> completed 的顺序变化
        assert "pending" in states or "running" in states[0:2]
        assert states[-1] in ["completed", "failed"]
        
        # 验证最终状态
        final_execution = states[-1]
        if final_execution == "completed":
            # 所有步骤都应该完成
            response = test_client.get(
                f"/api/workflows/executions/{execution_id}",
                headers=headers
            )
            execution_detail = response.json()
            assert len(execution_detail["step_results"]) == 3
            
            for step_result in execution_detail["step_results"]:
                assert step_result["status"] == "completed"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])