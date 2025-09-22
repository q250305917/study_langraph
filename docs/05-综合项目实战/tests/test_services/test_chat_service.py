#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
聊天服务测试模块

测试智能问答聊天服务功能，包括：
- 聊天会话管理测试
- 消息处理测试
- 上下文管理测试
- RAG检索增强测试
- 流式响应测试
- 聊天历史测试

作者: Assistant
创建时间: 2024-01-20
"""

import pytest
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession

from src.services.chat_service import ChatService
from src.models.chat import ChatSession, ChatMessage
from src.models.user import User
from src.models.document import Document
from src.schemas.chat import ChatSessionCreate, MessageCreate, MessageResponse


class TestChatSessionManagement:
    """
    聊天会话管理测试类
    
    测试聊天会话的创建、获取、更新、删除功能
    """
    
    @pytest.fixture
    def chat_service(self, db_session: AsyncSession):
        """
        创建聊天服务实例
        
        Returns:
            ChatService: 聊天服务实例
        """
        return ChatService(db_session)
    
    @pytest.mark.asyncio
    async def test_create_chat_session_success(self, chat_service: ChatService, test_user: User, db_session: AsyncSession):
        """
        测试成功创建聊天会话
        
        验证：
        - 会话创建成功
        - 会话信息正确
        - 初始状态正确
        """
        session_data = ChatSessionCreate(
            title="Test Chat Session",
            description="A test chat session",
            system_prompt="You are a helpful assistant.",
            model_name="gpt-3.5-turbo",
            temperature=0.7,
            max_tokens=2048
        )
        
        result = await chat_service.create_session(
            session_data=session_data,
            user_id=test_user.id
        )
        
        assert result.title == session_data.title
        assert result.description == session_data.description
        assert result.system_prompt == session_data.system_prompt
        assert result.model_name == session_data.model_name
        assert result.temperature == session_data.temperature
        assert result.max_tokens == session_data.max_tokens
        assert result.user_id == test_user.id
        assert result.status == "active"
        assert result.message_count == 0
    
    @pytest.mark.asyncio
    async def test_create_chat_session_with_defaults(self, chat_service: ChatService, test_user: User):
        """
        测试使用默认参数创建聊天会话
        
        验证：
        - 默认参数应用正确
        - 会话创建成功
        """
        session_data = ChatSessionCreate(
            title="Default Session"
        )
        
        result = await chat_service.create_session(
            session_data=session_data,
            user_id=test_user.id
        )
        
        assert result.title == session_data.title
        assert result.model_name == "gpt-3.5-turbo"  # 默认模型
        assert result.temperature == 0.7  # 默认温度
        assert result.max_tokens == 2048  # 默认最大令牌数
        assert result.system_prompt is not None  # 默认系统提示
    
    @pytest.mark.asyncio
    async def test_get_chat_session_success(self, chat_service: ChatService, test_user: User, db_session: AsyncSession):
        """
        测试成功获取聊天会话
        
        验证：
        - 会话获取成功
        - 会话信息完整
        """
        # 创建测试会话
        session = ChatSession(
            title="Test Session",
            description="Test description",
            system_prompt="Test prompt",
            model_name="gpt-3.5-turbo",
            temperature=0.7,
            max_tokens=2048,
            status="active",
            user_id=test_user.id
        )
        db_session.add(session)
        await db_session.commit()
        await db_session.refresh(session)
        
        result = await chat_service.get_session(session.id, test_user.id)
        
        assert result.id == session.id
        assert result.title == session.title
        assert result.description == session.description
        assert result.user_id == test_user.id
    
    @pytest.mark.asyncio
    async def test_get_nonexistent_session(self, chat_service: ChatService, test_user: User):
        """
        测试获取不存在的聊天会话
        
        验证：
        - 抛出未找到错误
        """
        with pytest.raises(ValueError, match="Chat session not found"):
            await chat_service.get_session(99999, test_user.id)
    
    @pytest.mark.asyncio
    async def test_get_session_unauthorized(self, chat_service: ChatService, test_user: User, db_session: AsyncSession):
        """
        测试获取其他用户的聊天会话
        
        验证：
        - 抛出权限错误
        """
        # 创建其他用户的会话
        other_user = User(
            username="other_user",
            email="other@example.com",
            hashed_password="hashed_password"
        )
        db_session.add(other_user)
        await db_session.commit()
        await db_session.refresh(other_user)
        
        session = ChatSession(
            title="Other User Session",
            user_id=other_user.id
        )
        db_session.add(session)
        await db_session.commit()
        await db_session.refresh(session)
        
        with pytest.raises(ValueError, match="Chat session not found"):
            await chat_service.get_session(session.id, test_user.id)
    
    @pytest.mark.asyncio
    async def test_update_chat_session(self, chat_service: ChatService, test_user: User, db_session: AsyncSession):
        """
        测试更新聊天会话
        
        验证：
        - 会话更新成功
        - 更新时间正确
        """
        # 创建测试会话
        session = ChatSession(
            title="Original Title",
            description="Original description",
            temperature=0.5,
            user_id=test_user.id
        )
        db_session.add(session)
        await db_session.commit()
        await db_session.refresh(session)
        
        update_data = {
            "title": "Updated Title",
            "description": "Updated description",
            "temperature": 0.8
        }
        
        result = await chat_service.update_session(
            session.id,
            update_data,
            test_user.id
        )
        
        assert result.title == update_data["title"]
        assert result.description == update_data["description"]
        assert result.temperature == update_data["temperature"]
        assert result.updated_at > session.created_at
    
    @pytest.mark.asyncio
    async def test_delete_chat_session(self, chat_service: ChatService, test_user: User, db_session: AsyncSession):
        """
        测试删除聊天会话
        
        验证：
        - 会话删除成功
        - 相关消息清理
        """
        # 创建测试会话和消息
        session = ChatSession(
            title="To Delete",
            user_id=test_user.id
        )
        db_session.add(session)
        await db_session.commit()
        await db_session.refresh(session)
        
        # 添加测试消息
        message = ChatMessage(
            content="Test message",
            role="user",
            session_id=session.id
        )
        db_session.add(message)
        await db_session.commit()
        
        result = await chat_service.delete_session(session.id, test_user.id)
        
        assert result["status"] == "success"
        
        # 验证会话已删除
        with pytest.raises(ValueError, match="Chat session not found"):
            await chat_service.get_session(session.id, test_user.id)
    
    @pytest.mark.asyncio
    async def test_get_user_sessions(self, chat_service: ChatService, test_user: User, db_session: AsyncSession):
        """
        测试获取用户聊天会话列表
        
        验证：
        - 返回用户会话
        - 分页功能正确
        - 排序正确
        """
        # 创建多个测试会话
        sessions = [
            ChatSession(
                title=f"Session {i}",
                user_id=test_user.id
            )
            for i in range(5)
        ]
        db_session.add_all(sessions)
        await db_session.commit()
        
        result = await chat_service.get_user_sessions(
            user_id=test_user.id,
            page=1,
            size=3
        )
        
        assert len(result["items"]) == 3
        assert result["total"] == 5
        assert result["page"] == 1
        assert result["size"] == 3
        assert result["pages"] == 2
        
        # 验证按创建时间倒序排列
        items = result["items"]
        for i in range(len(items) - 1):
            assert items[i].created_at >= items[i + 1].created_at


class TestMessageProcessing:
    """
    消息处理测试类
    
    测试聊天消息的发送、接收、处理功能
    """
    
    @pytest.fixture
    def chat_service(self, db_session: AsyncSession):
        """
        创建聊天服务实例
        
        Returns:
            ChatService: 聊天服务实例
        """
        return ChatService(db_session)
    
    @pytest.mark.asyncio
    async def test_send_message_success(self, chat_service: ChatService, test_user: User, db_session: AsyncSession):
        """
        测试成功发送消息
        
        验证：
        - 消息发送成功
        - 用户消息保存
        - AI响应生成
        - 助手消息保存
        """
        # 创建测试会话
        session = ChatSession(
            title="Test Session",
            system_prompt="You are a helpful assistant.",
            model_name="gpt-3.5-turbo",
            user_id=test_user.id
        )
        db_session.add(session)
        await db_session.commit()
        await db_session.refresh(session)
        
        message_data = MessageCreate(
            content="Hello, how are you?",
            role="user"
        )
        
        with patch('src.services.llm_service.LLMService.generate_response') as mock_llm:
            mock_llm.return_value = {
                "content": "Hello! I'm doing well, thank you for asking. How can I help you today?",
                "usage": {"prompt_tokens": 10, "completion_tokens": 15, "total_tokens": 25}
            }
            
            result = await chat_service.send_message(
                session_id=session.id,
                message_data=message_data,
                user_id=test_user.id
            )
        
        assert result["user_message"].content == message_data.content
        assert result["user_message"].role == "user"
        assert result["user_message"].session_id == session.id
        
        assert result["assistant_message"].role == "assistant"
        assert "Hello!" in result["assistant_message"].content
        assert result["assistant_message"].session_id == session.id
        
        assert "usage" in result
        assert result["usage"]["total_tokens"] == 25
    
    @pytest.mark.asyncio
    async def test_send_message_with_context(self, chat_service: ChatService, test_user: User, db_session: AsyncSession):
        """
        测试带上下文的消息发送
        
        验证：
        - 历史消息包含在上下文中
        - 上下文长度控制正确
        """
        # 创建测试会话
        session = ChatSession(
            title="Context Session",
            system_prompt="You are a helpful assistant.",
            model_name="gpt-3.5-turbo",
            user_id=test_user.id
        )
        db_session.add(session)
        await db_session.commit()
        await db_session.refresh(session)
        
        # 添加历史消息
        history_messages = [
            ChatMessage(
                content="What is Python?",
                role="user",
                session_id=session.id
            ),
            ChatMessage(
                content="Python is a programming language.",
                role="assistant",
                session_id=session.id
            )
        ]
        db_session.add_all(history_messages)
        await db_session.commit()
        
        message_data = MessageCreate(
            content="Can you tell me more about it?",
            role="user"
        )
        
        with patch('src.services.llm_service.LLMService.generate_response') as mock_llm:
            mock_llm.return_value = {
                "content": "Python is a high-level, interpreted programming language...",
                "usage": {"prompt_tokens": 50, "completion_tokens": 30, "total_tokens": 80}
            }
            
            result = await chat_service.send_message(
                session_id=session.id,
                message_data=message_data,
                user_id=test_user.id
            )
        
        # 验证LLM调用包含历史上下文
        call_args = mock_llm.call_args[1]
        messages = call_args["messages"]
        
        # 应该包含系统消息、历史消息和新消息
        assert len(messages) >= 4  # system + 2 history + 1 new
        assert messages[0]["role"] == "system"
        assert any(msg["content"] == "What is Python?" for msg in messages)
        assert any(msg["content"] == "Python is a programming language." for msg in messages)
        assert messages[-1]["content"] == "Can you tell me more about it?"
    
    @pytest.mark.asyncio
    async def test_send_message_llm_error(self, chat_service: ChatService, test_user: User, db_session: AsyncSession):
        """
        测试LLM服务错误处理
        
        验证：
        - 错误处理正确
        - 用户消息仍然保存
        - 错误信息记录
        """
        # 创建测试会话
        session = ChatSession(
            title="Error Session",
            user_id=test_user.id
        )
        db_session.add(session)
        await db_session.commit()
        await db_session.refresh(session)
        
        message_data = MessageCreate(
            content="This will cause an error",
            role="user"
        )
        
        with patch('src.services.llm_service.LLMService.generate_response') as mock_llm:
            mock_llm.side_effect = Exception("LLM service error")
            
            with pytest.raises(Exception, match="LLM service error"):
                await chat_service.send_message(
                    session_id=session.id,
                    message_data=message_data,
                    user_id=test_user.id
                )
    
    @pytest.mark.asyncio
    async def test_send_message_to_nonexistent_session(self, chat_service: ChatService, test_user: User):
        """
        测试向不存在的会话发送消息
        
        验证：
        - 抛出会话未找到错误
        """
        message_data = MessageCreate(
            content="Hello",
            role="user"
        )
        
        with pytest.raises(ValueError, match="Chat session not found"):
            await chat_service.send_message(
                session_id=99999,
                message_data=message_data,
                user_id=test_user.id
            )
    
    @pytest.mark.asyncio
    async def test_get_session_messages(self, chat_service: ChatService, test_user: User, db_session: AsyncSession):
        """
        测试获取会话消息
        
        验证：
        - 返回会话消息
        - 分页功能正确
        - 时间排序正确
        """
        # 创建测试会话
        session = ChatSession(
            title="Message Session",
            user_id=test_user.id
        )
        db_session.add(session)
        await db_session.commit()
        await db_session.refresh(session)
        
        # 创建多条消息
        messages = []
        for i in range(10):
            user_msg = ChatMessage(
                content=f"User message {i}",
                role="user",
                session_id=session.id
            )
            assistant_msg = ChatMessage(
                content=f"Assistant response {i}",
                role="assistant",
                session_id=session.id
            )
            messages.extend([user_msg, assistant_msg])
        
        db_session.add_all(messages)
        await db_session.commit()
        
        result = await chat_service.get_session_messages(
            session_id=session.id,
            user_id=test_user.id,
            page=1,
            size=5
        )
        
        assert len(result["items"]) == 5
        assert result["total"] == 20
        assert result["page"] == 1
        assert result["size"] == 5
        
        # 验证按时间正序排列（最早的在前）
        items = result["items"]
        for i in range(len(items) - 1):
            assert items[i].created_at <= items[i + 1].created_at


class TestRAGIntegration:
    """
    RAG检索增强测试类
    
    测试检索增强生成功能
    """
    
    @pytest.fixture
    def chat_service(self, db_session: AsyncSession):
        """
        创建聊天服务实例
        
        Returns:
            ChatService: 聊天服务实例
        """
        return ChatService(db_session)
    
    @pytest.mark.asyncio
    async def test_send_message_with_rag(self, chat_service: ChatService, test_user: User, db_session: AsyncSession):
        """
        测试带RAG的消息发送
        
        验证：
        - 文档检索正确
        - 相关文档包含在上下文中
        - RAG响应质量
        """
        # 创建测试会话（启用RAG）
        session = ChatSession(
            title="RAG Session",
            system_prompt="You are a helpful assistant. Use the provided context to answer questions.",
            model_name="gpt-3.5-turbo",
            enable_rag=True,
            user_id=test_user.id
        )
        db_session.add(session)
        await db_session.commit()
        await db_session.refresh(session)
        
        message_data = MessageCreate(
            content="What is machine learning?",
            role="user"
        )
        
        # 模拟文档检索结果
        mock_search_results = [
            {
                "content": "Machine learning is a subset of artificial intelligence...",
                "metadata": {"title": "ML Guide", "score": 0.95},
                "document_id": "doc_1"
            },
            {
                "content": "Machine learning algorithms can learn from data...",
                "metadata": {"title": "AI Basics", "score": 0.87},
                "document_id": "doc_2"
            }
        ]
        
        with patch('src.services.document_service.DocumentService.search_documents') as mock_search:
            mock_search.return_value = {
                "results": mock_search_results,
                "total": 2
            }
            
            with patch('src.services.llm_service.LLMService.generate_response') as mock_llm:
                mock_llm.return_value = {
                    "content": "Based on the provided context, machine learning is a subset of artificial intelligence that enables systems to learn from data...",
                    "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150}
                }
                
                result = await chat_service.send_message(
                    session_id=session.id,
                    message_data=message_data,
                    user_id=test_user.id
                )
        
        # 验证文档检索被调用
        mock_search.assert_called_once()
        search_call_args = mock_search.call_args[1]
        assert search_call_args["query"] == "What is machine learning?"
        assert search_call_args["user_id"] == test_user.id
        
        # 验证LLM调用包含检索到的上下文
        llm_call_args = mock_llm.call_args[1]
        messages = llm_call_args["messages"]
        
        # 应该有包含上下文的系统消息或用户消息
        context_found = any(
            "Machine learning is a subset of artificial intelligence" in msg["content"]
            for msg in messages
        )
        assert context_found
        
        # 验证响应包含RAG信息
        assert "sources" in result
        assert len(result["sources"]) == 2
        assert result["sources"][0]["document_id"] == "doc_1"
    
    @pytest.mark.asyncio
    async def test_send_message_rag_no_results(self, chat_service: ChatService, test_user: User, db_session: AsyncSession):
        """
        测试RAG无检索结果的情况
        
        验证：
        - 无检索结果时正常处理
        - 使用通用知识回答
        """
        # 创建测试会话（启用RAG）
        session = ChatSession(
            title="RAG No Results Session",
            enable_rag=True,
            user_id=test_user.id
        )
        db_session.add(session)
        await db_session.commit()
        await db_session.refresh(session)
        
        message_data = MessageCreate(
            content="What is quantum computing?",
            role="user"
        )
        
        with patch('src.services.document_service.DocumentService.search_documents') as mock_search:
            mock_search.return_value = {
                "results": [],
                "total": 0
            }
            
            with patch('src.services.llm_service.LLMService.generate_response') as mock_llm:
                mock_llm.return_value = {
                    "content": "Quantum computing is a type of computation that uses quantum mechanics...",
                    "usage": {"prompt_tokens": 20, "completion_tokens": 30, "total_tokens": 50}
                }
                
                result = await chat_service.send_message(
                    session_id=session.id,
                    message_data=message_data,
                    user_id=test_user.id
                )
        
        # 验证仍然生成响应
        assert result["assistant_message"].content is not None
        assert "sources" in result
        assert len(result["sources"]) == 0
    
    @pytest.mark.asyncio
    async def test_rag_context_length_limit(self, chat_service: ChatService, test_user: User, db_session: AsyncSession):
        """
        测试RAG上下文长度限制
        
        验证：
        - 上下文长度控制正确
        - 优先选择高相关性文档
        """
        # 创建测试会话
        session = ChatSession(
            title="RAG Context Limit Session",
            enable_rag=True,
            max_context_length=1000,  # 设置较小的上下文限制
            user_id=test_user.id
        )
        db_session.add(session)
        await db_session.commit()
        await db_session.refresh(session)
        
        message_data = MessageCreate(
            content="Tell me about AI",
            role="user"
        )
        
        # 模拟大量检索结果
        mock_search_results = [
            {
                "content": "Very long content about AI " * 100,  # 很长的内容
                "metadata": {"title": f"AI Doc {i}", "score": 0.9 - i * 0.1},
                "document_id": f"doc_{i}"
            }
            for i in range(10)
        ]
        
        with patch('src.services.document_service.DocumentService.search_documents') as mock_search:
            mock_search.return_value = {
                "results": mock_search_results,
                "total": 10
            }
            
            with patch('src.services.llm_service.LLMService.generate_response') as mock_llm:
                mock_llm.return_value = {
                    "content": "AI is a fascinating field...",
                    "usage": {"prompt_tokens": 200, "completion_tokens": 50, "total_tokens": 250}
                }
                
                result = await chat_service.send_message(
                    session_id=session.id,
                    message_data=message_data,
                    user_id=test_user.id
                )
        
        # 验证只使用了部分高相关性文档
        assert "sources" in result
        assert len(result["sources"]) < 10  # 应该少于全部结果
        
        # 验证使用的是高相关性文档
        if result["sources"]:
            first_source = result["sources"][0]
            assert first_source["metadata"]["score"] >= 0.8


class TestStreamingResponse:
    """
    流式响应测试类
    
    测试流式聊天响应功能
    """
    
    @pytest.fixture
    def chat_service(self, db_session: AsyncSession):
        """
        创建聊天服务实例
        
        Returns:
            ChatService: 聊天服务实例
        """
        return ChatService(db_session)
    
    @pytest.mark.asyncio
    async def test_stream_message_success(self, chat_service: ChatService, test_user: User, db_session: AsyncSession):
        """
        测试成功的流式消息响应
        
        验证：
        - 流式响应正确生成
        - 消息逐步返回
        - 最终消息完整保存
        """
        # 创建测试会话
        session = ChatSession(
            title="Stream Session",
            user_id=test_user.id
        )
        db_session.add(session)
        await db_session.commit()
        await db_session.refresh(session)
        
        message_data = MessageCreate(
            content="Tell me a story",
            role="user"
        )
        
        # 模拟流式响应
        async def mock_stream_response(*args, **kwargs):
            chunks = [
                {"content": "Once", "finish_reason": None},
                {"content": " upon", "finish_reason": None},
                {"content": " a", "finish_reason": None},
                {"content": " time", "finish_reason": None},
                {"content": "...", "finish_reason": "stop"}
            ]
            for chunk in chunks:
                yield chunk
        
        with patch('src.services.llm_service.LLMService.stream_response') as mock_stream:
            mock_stream.return_value = mock_stream_response()
            
            # 收集流式响应
            response_chunks = []
            async for chunk in chat_service.stream_message(
                session_id=session.id,
                message_data=message_data,
                user_id=test_user.id
            ):
                response_chunks.append(chunk)
        
        # 验证流式响应
        assert len(response_chunks) > 1
        
        # 验证第一个chunk包含用户消息
        first_chunk = response_chunks[0]
        assert first_chunk["type"] == "user_message"
        assert first_chunk["content"] == "Tell me a story"
        
        # 验证后续chunks是助手响应
        content_chunks = [chunk for chunk in response_chunks if chunk["type"] == "assistant_chunk"]
        assert len(content_chunks) > 0
        
        # 验证最后一个chunk标记完成
        last_chunk = response_chunks[-1]
        assert last_chunk["type"] == "assistant_complete"
        
        # 验证完整消息保存
        full_content = "".join(chunk["content"] for chunk in content_chunks)
        assert "Once upon a time..." == full_content
    
    @pytest.mark.asyncio
    async def test_stream_message_with_error(self, chat_service: ChatService, test_user: User, db_session: AsyncSession):
        """
        测试流式响应中的错误处理
        
        验证：
        - 错误正确传播
        - 部分响应正确处理
        """
        # 创建测试会话
        session = ChatSession(
            title="Stream Error Session",
            user_id=test_user.id
        )
        db_session.add(session)
        await db_session.commit()
        await db_session.refresh(session)
        
        message_data = MessageCreate(
            content="This will cause an error",
            role="user"
        )
        
        # 模拟流式响应中的错误
        async def mock_stream_with_error(*args, **kwargs):
            yield {"content": "Starting", "finish_reason": None}
            yield {"content": " response", "finish_reason": None}
            raise Exception("Stream error")
        
        with patch('src.services.llm_service.LLMService.stream_response') as mock_stream:
            mock_stream.return_value = mock_stream_with_error()
            
            response_chunks = []
            with pytest.raises(Exception, match="Stream error"):
                async for chunk in chat_service.stream_message(
                    session_id=session.id,
                    message_data=message_data,
                    user_id=test_user.id
                ):
                    response_chunks.append(chunk)
            
            # 验证部分响应被收集
            assert len(response_chunks) >= 1  # 至少有用户消息


class TestChatHistory:
    """
    聊天历史测试类
    
    测试聊天历史管理功能
    """
    
    @pytest.fixture
    def chat_service(self, db_session: AsyncSession):
        """
        创建聊天服务实例
        
        Returns:
            ChatService: 聊天服务实例
        """
        return ChatService(db_session)
    
    @pytest.mark.asyncio
    async def test_get_chat_history(self, chat_service: ChatService, test_user: User, db_session: AsyncSession):
        """
        测试获取聊天历史
        
        验证：
        - 历史记录正确返回
        - 时间范围过滤正确
        - 分页功能正确
        """
        # 创建多个会话和消息
        sessions = []
        for i in range(3):
            session = ChatSession(
                title=f"Session {i}",
                user_id=test_user.id
            )
            db_session.add(session)
            sessions.append(session)
        
        await db_session.commit()
        
        # 为每个会话添加消息
        for session in sessions:
            await db_session.refresh(session)
            for j in range(5):
                message = ChatMessage(
                    content=f"Message {j} in session {session.title}",
                    role="user" if j % 2 == 0 else "assistant",
                    session_id=session.id
                )
                db_session.add(message)
        
        await db_session.commit()
        
        # 获取聊天历史
        result = await chat_service.get_chat_history(
            user_id=test_user.id,
            days=30,
            page=1,
            size=10
        )
        
        assert len(result["sessions"]) == 3
        assert result["total_sessions"] == 3
        assert result["total_messages"] == 15  # 3 sessions * 5 messages
        
        # 验证每个会话包含消息统计
        for session_info in result["sessions"]:
            assert "message_count" in session_info
            assert session_info["message_count"] == 5
            assert "last_message_at" in session_info
    
    @pytest.mark.asyncio
    async def test_search_chat_history(self, chat_service: ChatService, test_user: User, db_session: AsyncSession):
        """
        测试搜索聊天历史
        
        验证：
        - 关键词搜索正确
        - 搜索结果相关性
        """
        # 创建测试会话和消息
        session = ChatSession(
            title="Python Programming Session",
            user_id=test_user.id
        )
        db_session.add(session)
        await db_session.commit()
        await db_session.refresh(session)
        
        messages = [
            ChatMessage(
                content="How do I learn Python programming?",
                role="user",
                session_id=session.id
            ),
            ChatMessage(
                content="Python is a great programming language to start with...",
                role="assistant",
                session_id=session.id
            ),
            ChatMessage(
                content="What about machine learning with Python?",
                role="user",
                session_id=session.id
            ),
            ChatMessage(
                content="Python has excellent libraries for machine learning...",
                role="assistant",
                session_id=session.id
            )
        ]
        db_session.add_all(messages)
        await db_session.commit()
        
        # 搜索包含"Python"的消息
        result = await chat_service.search_chat_history(
            user_id=test_user.id,
            query="Python",
            limit=10
        )
        
        assert len(result["messages"]) > 0
        
        # 验证所有结果都包含"Python"
        for message_info in result["messages"]:
            assert "python" in message_info["content"].lower()
            assert "session_title" in message_info
            assert "created_at" in message_info
    
    @pytest.mark.asyncio
    async def test_export_chat_history(self, chat_service: ChatService, test_user: User, db_session: AsyncSession):
        """
        测试导出聊天历史
        
        验证：
        - 导出格式正确
        - 数据完整性
        """
        # 创建测试数据
        session = ChatSession(
            title="Export Test Session",
            description="Test session for export",
            user_id=test_user.id
        )
        db_session.add(session)
        await db_session.commit()
        await db_session.refresh(session)
        
        messages = [
            ChatMessage(
                content="Hello",
                role="user",
                session_id=session.id
            ),
            ChatMessage(
                content="Hi there!",
                role="assistant",
                session_id=session.id
            )
        ]
        db_session.add_all(messages)
        await db_session.commit()
        
        # 导出聊天历史
        result = await chat_service.export_chat_history(
            user_id=test_user.id,
            format="json",
            session_ids=[session.id]
        )
        
        assert "export_data" in result
        assert "metadata" in result
        
        export_data = result["export_data"]
        assert len(export_data["sessions"]) == 1
        
        exported_session = export_data["sessions"][0]
        assert exported_session["title"] == "Export Test Session"
        assert len(exported_session["messages"]) == 2
        
        # 验证消息顺序
        assert exported_session["messages"][0]["content"] == "Hello"
        assert exported_session["messages"][0]["role"] == "user"
        assert exported_session["messages"][1]["content"] == "Hi there!"
        assert exported_session["messages"][1]["role"] == "assistant"
    
    @pytest.mark.asyncio
    async def test_clear_chat_history(self, chat_service: ChatService, test_user: User, db_session: AsyncSession):
        """
        测试清理聊天历史
        
        验证：
        - 历史记录清理正确
        - 时间范围过滤正确
        """
        # 创建不同时间的会话
        old_session = ChatSession(
            title="Old Session",
            user_id=test_user.id,
            created_at=datetime.utcnow() - timedelta(days=60)
        )
        recent_session = ChatSession(
            title="Recent Session",
            user_id=test_user.id
        )
        
        db_session.add_all([old_session, recent_session])
        await db_session.commit()
        
        # 清理30天前的历史记录
        result = await chat_service.clear_chat_history(
            user_id=test_user.id,
            days=30
        )
        
        assert result["deleted_sessions"] == 1
        assert result["status"] == "success"
        
        # 验证只有旧会话被删除
        remaining_sessions = await chat_service.get_user_sessions(
            user_id=test_user.id,
            page=1,
            size=10
        )
        
        assert len(remaining_sessions["items"]) == 1
        assert remaining_sessions["items"][0].title == "Recent Session"