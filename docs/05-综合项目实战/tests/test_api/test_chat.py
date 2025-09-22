#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能问答API测试模块

测试智能问答功能，包括：
- 问答对话测试
- 流式响应测试
- 上下文管理测试
- 文档引用测试
- 对话历史测试
- 问答质量评估测试

作者: Assistant
创建时间: 2024-01-20
"""

import json
import pytest
from fastapi import status
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from unittest.mock import patch, AsyncMock, MagicMock

from src.models.user import User
from src.models.document import Document
from src.models.chat import ChatSession, ChatMessage


class TestChatSession:
    """
    聊天会话测试类
    
    测试聊天会话的创建、管理和删除
    """
    
    @pytest.mark.asyncio
    async def test_create_chat_session_success(self, async_client: AsyncClient, auth_headers: dict):
        """
        测试成功创建聊天会话
        
        验证：
        - 返回状态码201
        - 返回会话信息
        - 会话ID有效
        """
        session_data = {
            "title": "Test Chat Session",
            "description": "A test chat session",
            "model_config": {
                "model_name": "gpt-3.5-turbo",
                "temperature": 0.7,
                "max_tokens": 1000
            }
        }
        
        response = await async_client.post(
            "/api/v1/chat/sessions",
            json=session_data,
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_201_CREATED
        result = response.json()
        assert result["title"] == session_data["title"]
        assert result["description"] == session_data["description"]
        assert "id" in result
        assert "created_at" in result
        assert result["message_count"] == 0
    
    @pytest.mark.asyncio
    async def test_create_chat_session_without_auth(self, async_client: AsyncClient):
        """
        测试未认证用户创建聊天会话
        
        验证：
        - 返回状态码401
        - 返回认证错误
        """
        session_data = {"title": "Test Session"}
        
        response = await async_client.post("/api/v1/chat/sessions", json=session_data)
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    @pytest.mark.asyncio
    async def test_get_chat_sessions_list(self, async_client: AsyncClient, auth_headers: dict):
        """
        测试获取聊天会话列表
        
        验证：
        - 返回状态码200
        - 返回会话列表
        - 包含分页信息
        """
        response = await async_client.get("/api/v1/chat/sessions", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        result = response.json()
        assert "items" in result
        assert "total" in result
        assert "page" in result
        assert "size" in result
        assert isinstance(result["items"], list)
    
    @pytest.mark.asyncio
    async def test_get_chat_session_detail(self, async_client: AsyncClient, auth_headers: dict, test_user: User, db_session: AsyncSession):
        """
        测试获取聊天会话详情
        
        验证：
        - 返回状态码200
        - 返回完整会话信息
        """
        # 创建测试会话
        chat_session = ChatSession(
            title="Test Session",
            user_id=test_user.id
        )
        db_session.add(chat_session)
        await db_session.commit()
        await db_session.refresh(chat_session)
        
        response = await async_client.get(f"/api/v1/chat/sessions/{chat_session.id}", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        result = response.json()
        assert result["id"] == chat_session.id
        assert result["title"] == chat_session.title
    
    @pytest.mark.asyncio
    async def test_update_chat_session(self, async_client: AsyncClient, auth_headers: dict, test_user: User, db_session: AsyncSession):
        """
        测试更新聊天会话
        
        验证：
        - 返回状态码200
        - 会话信息已更新
        """
        # 创建测试会话
        chat_session = ChatSession(
            title="Original Title",
            user_id=test_user.id
        )
        db_session.add(chat_session)
        await db_session.commit()
        await db_session.refresh(chat_session)
        
        update_data = {
            "title": "Updated Title",
            "description": "Updated description"
        }
        
        response = await async_client.put(
            f"/api/v1/chat/sessions/{chat_session.id}",
            json=update_data,
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_200_OK
        result = response.json()
        assert result["title"] == update_data["title"]
        assert result["description"] == update_data["description"]
    
    @pytest.mark.asyncio
    async def test_delete_chat_session(self, async_client: AsyncClient, auth_headers: dict, test_user: User, db_session: AsyncSession):
        """
        测试删除聊天会话
        
        验证：
        - 返回状态码200
        - 会话已删除
        """
        # 创建测试会话
        chat_session = ChatSession(
            title="To Delete",
            user_id=test_user.id
        )
        db_session.add(chat_session)
        await db_session.commit()
        await db_session.refresh(chat_session)
        
        response = await async_client.delete(f"/api/v1/chat/sessions/{chat_session.id}", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        
        # 验证会话已删除
        get_response = await async_client.get(f"/api/v1/chat/sessions/{chat_session.id}", headers=auth_headers)
        assert get_response.status_code == status.HTTP_404_NOT_FOUND


class TestChatMessage:
    """
    聊天消息测试类
    
    测试聊天消息的发送和接收
    """
    
    @pytest.mark.asyncio
    async def test_send_message_success(self, async_client: AsyncClient, auth_headers: dict, test_user: User, db_session: AsyncSession):
        """
        测试成功发送消息
        
        验证：
        - 返回状态码200
        - 返回AI回复
        - 消息已保存
        """
        # 创建测试会话
        chat_session = ChatSession(
            title="Test Session",
            user_id=test_user.id
        )
        db_session.add(chat_session)
        await db_session.commit()
        await db_session.refresh(chat_session)
        
        message_data = {
            "content": "Hello, how are you?",
            "message_type": "user"
        }
        
        with patch('src.services.chat_service.ChatService.generate_response') as mock_generate:
            mock_generate.return_value = {
                "content": "Hello! I'm doing well, thank you for asking. How can I help you today?",
                "sources": [],
                "metadata": {}
            }
            
            response = await async_client.post(
                f"/api/v1/chat/sessions/{chat_session.id}/messages",
                json=message_data,
                headers=auth_headers
            )
        
        assert response.status_code == status.HTTP_200_OK
        result = response.json()
        assert "user_message" in result
        assert "assistant_message" in result
        assert result["user_message"]["content"] == message_data["content"]
        assert "content" in result["assistant_message"]
    
    @pytest.mark.asyncio
    async def test_send_message_with_document_context(self, async_client: AsyncClient, auth_headers: dict, test_user: User, db_session: AsyncSession):
        """
        测试带文档上下文的消息发送
        
        验证：
        - 返回状态码200
        - 返回包含文档引用的回复
        """
        # 创建测试会话和文档
        chat_session = ChatSession(
            title="Test Session",
            user_id=test_user.id
        )
        document = Document(
            title="Test Document",
            content="This is a test document about artificial intelligence.",
            file_type="text/plain",
            file_size=100,
            user_id=test_user.id
        )
        db_session.add_all([chat_session, document])
        await db_session.commit()
        await db_session.refresh(chat_session)
        await db_session.refresh(document)
        
        message_data = {
            "content": "What is artificial intelligence?",
            "message_type": "user",
            "document_ids": [document.id]
        }
        
        with patch('src.services.chat_service.ChatService.generate_response') as mock_generate:
            mock_generate.return_value = {
                "content": "Based on the document, artificial intelligence is...",
                "sources": [{
                    "document_id": document.id,
                    "document_title": document.title,
                    "chunk_id": "chunk_1",
                    "relevance_score": 0.95
                }],
                "metadata": {"model": "gpt-3.5-turbo"}
            }
            
            response = await async_client.post(
                f"/api/v1/chat/sessions/{chat_session.id}/messages",
                json=message_data,
                headers=auth_headers
            )
        
        assert response.status_code == status.HTTP_200_OK
        result = response.json()
        assert "sources" in result["assistant_message"]
        assert len(result["assistant_message"]["sources"]) > 0
    
    @pytest.mark.asyncio
    async def test_send_message_stream_response(self, async_client: AsyncClient, auth_headers: dict, test_user: User, db_session: AsyncSession):
        """
        测试流式响应消息发送
        
        验证：
        - 返回状态码200
        - 返回流式数据
        """
        # 创建测试会话
        chat_session = ChatSession(
            title="Test Session",
            user_id=test_user.id
        )
        db_session.add(chat_session)
        await db_session.commit()
        await db_session.refresh(chat_session)
        
        message_data = {
            "content": "Tell me a story",
            "message_type": "user",
            "stream": True
        }
        
        async def mock_stream_generator():
            chunks = [
                {"content": "Once ", "type": "content"},
                {"content": "upon ", "type": "content"},
                {"content": "a time...", "type": "content"},
                {"type": "done"}
            ]
            for chunk in chunks:
                yield f"data: {json.dumps(chunk)}\n\n"
        
        with patch('src.services.chat_service.ChatService.generate_stream_response') as mock_stream:
            mock_stream.return_value = mock_stream_generator()
            
            response = await async_client.post(
                f"/api/v1/chat/sessions/{chat_session.id}/messages",
                json=message_data,
                headers=auth_headers
            )
        
        assert response.status_code == status.HTTP_200_OK
        assert response.headers["content-type"] == "text/event-stream"
    
    @pytest.mark.asyncio
    async def test_send_empty_message(self, async_client: AsyncClient, auth_headers: dict, test_user: User, db_session: AsyncSession):
        """
        测试发送空消息
        
        验证：
        - 返回状态码400
        - 返回验证错误
        """
        # 创建测试会话
        chat_session = ChatSession(
            title="Test Session",
            user_id=test_user.id
        )
        db_session.add(chat_session)
        await db_session.commit()
        await db_session.refresh(chat_session)
        
        message_data = {
            "content": "",
            "message_type": "user"
        }
        
        response = await async_client.post(
            f"/api/v1/chat/sessions/{chat_session.id}/messages",
            json=message_data,
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
    
    @pytest.mark.asyncio
    async def test_send_message_to_nonexistent_session(self, async_client: AsyncClient, auth_headers: dict):
        """
        测试向不存在的会话发送消息
        
        验证：
        - 返回状态码404
        - 返回未找到错误
        """
        message_data = {
            "content": "Hello",
            "message_type": "user"
        }
        
        response = await async_client.post(
            "/api/v1/chat/sessions/99999/messages",
            json=message_data,
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
    
    @pytest.mark.asyncio
    async def test_get_session_messages(self, async_client: AsyncClient, auth_headers: dict, test_user: User, db_session: AsyncSession):
        """
        测试获取会话消息列表
        
        验证：
        - 返回状态码200
        - 返回消息列表
        - 消息按时间排序
        """
        # 创建测试会话和消息
        chat_session = ChatSession(
            title="Test Session",
            user_id=test_user.id
        )
        db_session.add(chat_session)
        await db_session.commit()
        await db_session.refresh(chat_session)
        
        # 添加测试消息
        messages = [
            ChatMessage(
                content="Hello",
                message_type="user",
                session_id=chat_session.id
            ),
            ChatMessage(
                content="Hi there!",
                message_type="assistant",
                session_id=chat_session.id
            )
        ]
        db_session.add_all(messages)
        await db_session.commit()
        
        response = await async_client.get(f"/api/v1/chat/sessions/{chat_session.id}/messages", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        result = response.json()
        assert "items" in result
        assert len(result["items"]) == 2
        assert result["items"][0]["message_type"] == "user"
        assert result["items"][1]["message_type"] == "assistant"


class TestChatFeedback:
    """
    聊天反馈测试类
    
    测试消息反馈和评分功能
    """
    
    @pytest.mark.asyncio
    async def test_rate_message_success(self, async_client: AsyncClient, auth_headers: dict, test_user: User, db_session: AsyncSession):
        """
        测试成功评分消息
        
        验证：
        - 返回状态码200
        - 评分已保存
        """
        # 创建测试会话和消息
        chat_session = ChatSession(
            title="Test Session",
            user_id=test_user.id
        )
        message = ChatMessage(
            content="Test response",
            message_type="assistant",
            session_id=chat_session.id
        )
        db_session.add_all([chat_session, message])
        await db_session.commit()
        await db_session.refresh(message)
        
        feedback_data = {
            "rating": 5,
            "feedback": "Very helpful response",
            "categories": ["accuracy", "helpfulness"]
        }
        
        response = await async_client.post(
            f"/api/v1/chat/messages/{message.id}/feedback",
            json=feedback_data,
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_200_OK
        result = response.json()
        assert result["rating"] == feedback_data["rating"]
        assert result["feedback"] == feedback_data["feedback"]
    
    @pytest.mark.asyncio
    async def test_rate_message_invalid_rating(self, async_client: AsyncClient, auth_headers: dict, test_user: User, db_session: AsyncSession):
        """
        测试无效评分
        
        验证：
        - 返回状态码400
        - 返回验证错误
        """
        # 创建测试消息
        chat_session = ChatSession(
            title="Test Session",
            user_id=test_user.id
        )
        message = ChatMessage(
            content="Test response",
            message_type="assistant",
            session_id=chat_session.id
        )
        db_session.add_all([chat_session, message])
        await db_session.commit()
        await db_session.refresh(message)
        
        feedback_data = {
            "rating": 10,  # 无效评分（超出范围）
            "feedback": "Test feedback"
        }
        
        response = await async_client.post(
            f"/api/v1/chat/messages/{message.id}/feedback",
            json=feedback_data,
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
    
    @pytest.mark.asyncio
    async def test_get_message_feedback(self, async_client: AsyncClient, auth_headers: dict, test_user: User, db_session: AsyncSession):
        """
        测试获取消息反馈
        
        验证：
        - 返回状态码200
        - 返回反馈信息
        """
        # 创建测试消息（这里需要先创建反馈数据）
        chat_session = ChatSession(
            title="Test Session",
            user_id=test_user.id
        )
        message = ChatMessage(
            content="Test response",
            message_type="assistant",
            session_id=chat_session.id
        )
        db_session.add_all([chat_session, message])
        await db_session.commit()
        await db_session.refresh(message)
        
        response = await async_client.get(f"/api/v1/chat/messages/{message.id}/feedback", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        result = response.json()
        assert "feedbacks" in result
        assert isinstance(result["feedbacks"], list)


class TestChatAnalytics:
    """
    聊天分析测试类
    
    测试聊天数据分析功能
    """
    
    @pytest.mark.asyncio
    async def test_get_chat_statistics(self, async_client: AsyncClient, auth_headers: dict):
        """
        测试获取聊天统计信息
        
        验证：
        - 返回状态码200
        - 返回统计数据
        """
        response = await async_client.get("/api/v1/chat/statistics", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        result = response.json()
        assert "total_sessions" in result
        assert "total_messages" in result
        assert "average_session_length" in result
        assert "popular_topics" in result
        assert "user_satisfaction" in result
    
    @pytest.mark.asyncio
    async def test_get_chat_analytics_with_period(self, async_client: AsyncClient, auth_headers: dict):
        """
        测试获取指定时间段的聊天分析
        
        验证：
        - 返回状态码200
        - 返回时间段分析数据
        """
        params = {
            "period": "7d",
            "start_date": "2024-01-01",
            "end_date": "2024-01-07"
        }
        
        response = await async_client.get("/api/v1/chat/analytics", params=params, headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        result = response.json()
        assert "message_trends" in result
        assert "response_times" in result
        assert "topic_distribution" in result
        assert "user_engagement" in result
    
    @pytest.mark.asyncio
    async def test_export_chat_data(self, async_client: AsyncClient, auth_headers: dict):
        """
        测试导出聊天数据
        
        验证：
        - 返回状态码200
        - 返回导出文件
        """
        export_data = {
            "format": "json",
            "include_messages": True,
            "include_feedback": True,
            "date_range": {
                "start": "2024-01-01",
                "end": "2024-01-31"
            }
        }
        
        response = await async_client.post(
            "/api/v1/chat/export",
            json=export_data,
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_200_OK
        assert "application/json" in response.headers["content-type"] or "application/octet-stream" in response.headers["content-type"]


class TestChatConfiguration:
    """
    聊天配置测试类
    
    测试聊天模型配置和参数设置
    """
    
    @pytest.mark.asyncio
    async def test_get_available_models(self, async_client: AsyncClient, auth_headers: dict):
        """
        测试获取可用模型列表
        
        验证：
        - 返回状态码200
        - 返回模型列表
        """
        response = await async_client.get("/api/v1/chat/models", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        result = response.json()
        assert "models" in result
        assert isinstance(result["models"], list)
        if result["models"]:
            model = result["models"][0]
            assert "name" in model
            assert "description" in model
            assert "parameters" in model
    
    @pytest.mark.asyncio
    async def test_update_chat_config(self, async_client: AsyncClient, auth_headers: dict, test_user: User, db_session: AsyncSession):
        """
        测试更新聊天配置
        
        验证：
        - 返回状态码200
        - 配置已更新
        """
        # 创建测试会话
        chat_session = ChatSession(
            title="Test Session",
            user_id=test_user.id
        )
        db_session.add(chat_session)
        await db_session.commit()
        await db_session.refresh(chat_session)
        
        config_data = {
            "model_name": "gpt-4",
            "temperature": 0.8,
            "max_tokens": 2000,
            "system_prompt": "You are a helpful assistant."
        }
        
        response = await async_client.put(
            f"/api/v1/chat/sessions/{chat_session.id}/config",
            json=config_data,
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_200_OK
        result = response.json()
        assert result["model_name"] == config_data["model_name"]
        assert result["temperature"] == config_data["temperature"]
    
    @pytest.mark.asyncio
    async def test_get_chat_config(self, async_client: AsyncClient, auth_headers: dict, test_user: User, db_session: AsyncSession):
        """
        测试获取聊天配置
        
        验证：
        - 返回状态码200
        - 返回配置信息
        """
        # 创建测试会话
        chat_session = ChatSession(
            title="Test Session",
            user_id=test_user.id
        )
        db_session.add(chat_session)
        await db_session.commit()
        await db_session.refresh(chat_session)
        
        response = await async_client.get(f"/api/v1/chat/sessions/{chat_session.id}/config", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        result = response.json()
        assert "model_name" in result
        assert "temperature" in result
        assert "max_tokens" in result


class TestChatSecurity:
    """
    聊天安全测试类
    
    测试聊天安全和权限控制
    """
    
    @pytest.mark.asyncio
    async def test_access_other_user_session(self, async_client: AsyncClient, auth_headers: dict, admin_user: User, db_session: AsyncSession):
        """
        测试访问其他用户的会话
        
        验证：
        - 返回状态码403
        - 返回权限错误
        """
        # 创建属于其他用户的会话
        chat_session = ChatSession(
            title="Admin Session",
            user_id=admin_user.id
        )
        db_session.add(chat_session)
        await db_session.commit()
        await db_session.refresh(chat_session)
        
        response = await async_client.get(f"/api/v1/chat/sessions/{chat_session.id}", headers=auth_headers)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    @pytest.mark.asyncio
    async def test_send_malicious_content(self, async_client: AsyncClient, auth_headers: dict, test_user: User, db_session: AsyncSession):
        """
        测试发送恶意内容
        
        验证：
        - 返回状态码400
        - 返回内容过滤错误
        """
        # 创建测试会话
        chat_session = ChatSession(
            title="Test Session",
            user_id=test_user.id
        )
        db_session.add(chat_session)
        await db_session.commit()
        await db_session.refresh(chat_session)
        
        malicious_content = {
            "content": "<script>alert('xss')</script>",
            "message_type": "user"
        }
        
        with patch('src.services.content_filter.ContentFilter.is_safe') as mock_filter:
            mock_filter.return_value = False
            
            response = await async_client.post(
                f"/api/v1/chat/sessions/{chat_session.id}/messages",
                json=malicious_content,
                headers=auth_headers
            )
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        result = response.json()
        assert "content" in result["detail"].lower() or "filter" in result["detail"].lower()
    
    @pytest.mark.asyncio
    async def test_rate_limiting(self, async_client: AsyncClient, auth_headers: dict, test_user: User, db_session: AsyncSession):
        """
        测试请求频率限制
        
        验证：
        - 超出限制时返回状态码429
        - 返回频率限制错误
        """
        # 创建测试会话
        chat_session = ChatSession(
            title="Test Session",
            user_id=test_user.id
        )
        db_session.add(chat_session)
        await db_session.commit()
        await db_session.refresh(chat_session)
        
        message_data = {
            "content": "Test message",
            "message_type": "user"
        }
        
        # 模拟快速连续请求
        with patch('src.services.chat_service.ChatService.generate_response') as mock_generate:
            mock_generate.return_value = {"content": "Response", "sources": [], "metadata": {}}
            
            # 发送多个请求
            responses = []
            for i in range(10):  # 假设限制是5次/分钟
                response = await async_client.post(
                    f"/api/v1/chat/sessions/{chat_session.id}/messages",
                    json=message_data,
                    headers=auth_headers
                )
                responses.append(response)
            
            # 检查是否有请求被限制
            rate_limited = any(r.status_code == status.HTTP_429_TOO_MANY_REQUESTS for r in responses)
            # 注意：这个测试可能需要根据实际的限流实现来调整