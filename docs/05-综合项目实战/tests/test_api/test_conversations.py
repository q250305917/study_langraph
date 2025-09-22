"""对话API测试

测试智能问答对话相关的API接口，包括对话创建、消息发送、历史记录查询等功能。
"""

import pytest
import json
from fastapi import status
from httpx import AsyncClient
from sqlalchemy.orm import Session
from unittest.mock import patch, AsyncMock

from src.models.conversation import Conversation
from src.models.message import Message
from src.models.knowledge_base import KnowledgeBase
from src.models.user import User


class TestConversationAPI:
    """对话API测试类"""
    
    @pytest.mark.asyncio
    async def test_create_conversation_success(self, async_client: AsyncClient, auth_headers: dict, 
                                              test_user: User, test_knowledge_base: KnowledgeBase):
        """测试创建对话成功"""
        conversation_data = {
            "title": "Test Conversation",
            "knowledge_base_id": str(test_knowledge_base.id),
            "system_prompt": "You are a helpful assistant.",
            "temperature": 0.7,
            "max_tokens": 2000
        }
        
        response = await async_client.post("/api/v1/conversations/", 
                                           json=conversation_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["title"] == conversation_data["title"]
        assert data["knowledge_base_id"] == conversation_data["knowledge_base_id"]
        assert data["system_prompt"] == conversation_data["system_prompt"]
        assert data["temperature"] == conversation_data["temperature"]
        assert data["max_tokens"] == conversation_data["max_tokens"]
        assert data["user_id"] == str(test_user.id)
        assert data["message_count"] == 0
    
    @pytest.mark.asyncio
    async def test_create_conversation_without_auth(self, async_client: AsyncClient):
        """测试未认证创建对话"""
        conversation_data = {
            "title": "Unauthorized Conversation",
            "knowledge_base_id": "some-kb-id"
        }
        
        response = await async_client.post("/api/v1/conversations/", json=conversation_data)
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    @pytest.mark.asyncio
    async def test_create_conversation_invalid_data(self, async_client: AsyncClient, auth_headers: dict):
        """测试创建对话无效数据"""
        conversation_data = {
            "title": "",  # 空标题
            "temperature": 2.0  # 无效温度值
        }
        
        response = await async_client.post("/api/v1/conversations/", 
                                           json=conversation_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    @pytest.mark.asyncio
    async def test_create_conversation_nonexistent_kb(self, async_client: AsyncClient, auth_headers: dict):
        """测试创建对话时指定不存在的知识库"""
        import uuid
        conversation_data = {
            "title": "Test Conversation",
            "knowledge_base_id": str(uuid.uuid4())
        }
        
        response = await async_client.post("/api/v1/conversations/", 
                                           json=conversation_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
        data = response.json()
        assert "知识库不存在" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_get_conversations_list(self, async_client: AsyncClient, auth_headers: dict, 
                                         test_conversation: Conversation):
        """测试获取对话列表"""
        response = await async_client.get("/api/v1/conversations/", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert "page" in data
        assert "size" in data
        assert len(data["items"]) >= 1
        
        # 验证对话数据结构
        conv_data = data["items"][0]
        assert "id" in conv_data
        assert "title" in conv_data
        assert "knowledge_base_id" in conv_data
        assert "message_count" in conv_data
        assert "created_at" in conv_data
        assert "updated_at" in conv_data
    
    @pytest.mark.asyncio
    async def test_get_conversations_list_with_filters(self, async_client: AsyncClient, 
                                                      auth_headers: dict, test_conversation: Conversation):
        """测试带过滤条件的对话列表"""
        # 按知识库过滤
        response = await async_client.get(f"/api/v1/conversations/?knowledge_base_id={test_conversation.knowledge_base_id}", 
                                         headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        
        # 搜索
        response = await async_client.get(f"/api/v1/conversations/?search={test_conversation.title}", 
                                         headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data["items"]) >= 1
    
    @pytest.mark.asyncio
    async def test_get_conversations_list_pagination(self, async_client: AsyncClient, auth_headers: dict):
        """测试对话列表分页"""
        response = await async_client.get("/api/v1/conversations/?page=1&size=5", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["page"] == 1
        assert data["size"] == 5
        assert len(data["items"]) <= 5
    
    @pytest.mark.asyncio
    async def test_get_conversation_detail(self, async_client: AsyncClient, auth_headers: dict, 
                                          test_conversation: Conversation):
        """测试获取对话详情"""
        response = await async_client.get(f"/api/v1/conversations/{test_conversation.id}", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == str(test_conversation.id)
        assert data["title"] == test_conversation.title
        assert data["knowledge_base_id"] == str(test_conversation.knowledge_base_id)
        assert data["system_prompt"] == test_conversation.system_prompt
        assert data["temperature"] == test_conversation.temperature
        assert data["max_tokens"] == test_conversation.max_tokens
        assert "message_count" in data
        assert "created_at" in data
        assert "updated_at" in data
    
    @pytest.mark.asyncio
    async def test_get_conversation_detail_not_found(self, async_client: AsyncClient, auth_headers: dict):
        """测试获取不存在的对话详情"""
        import uuid
        non_existent_id = uuid.uuid4()
        
        response = await async_client.get(f"/api/v1/conversations/{non_existent_id}", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
        data = response.json()
        assert "对话不存在" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_get_conversation_detail_forbidden(self, async_client: AsyncClient, auth_headers: dict, 
                                                    db_session: Session, test_knowledge_base: KnowledgeBase):
        """测试获取其他用户对话详情被禁止"""
        # 创建其他用户
        other_user = User(
            username="otheruser",
            email="other@example.com",
            hashed_password="hashedpassword",
            full_name="Other User"
        )
        db_session.add(other_user)
        db_session.commit()
        
        # 创建其他用户的对话
        other_conversation = Conversation(
            title="Other User Conversation",
            knowledge_base_id=test_knowledge_base.id,
            user_id=other_user.id
        )
        db_session.add(other_conversation)
        db_session.commit()
        
        response = await async_client.get(f"/api/v1/conversations/{other_conversation.id}", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
        data = response.json()
        assert "权限不足" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_update_conversation_success(self, async_client: AsyncClient, auth_headers: dict, 
                                              test_conversation: Conversation, db_session: Session):
        """测试更新对话成功"""
        update_data = {
            "title": "Updated Conversation Title",
            "system_prompt": "Updated system prompt",
            "temperature": 0.8,
            "max_tokens": 3000
        }
        
        response = await async_client.put(f"/api/v1/conversations/{test_conversation.id}", 
                                         json=update_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["title"] == update_data["title"]
        assert data["system_prompt"] == update_data["system_prompt"]
        assert data["temperature"] == update_data["temperature"]
        assert data["max_tokens"] == update_data["max_tokens"]
        
        # 验证数据库中的数据已更新
        db_session.refresh(test_conversation)
        assert test_conversation.title == update_data["title"]
        assert test_conversation.system_prompt == update_data["system_prompt"]
        assert test_conversation.temperature == update_data["temperature"]
        assert test_conversation.max_tokens == update_data["max_tokens"]
    
    @pytest.mark.asyncio
    async def test_update_conversation_forbidden(self, async_client: AsyncClient, auth_headers: dict, 
                                                db_session: Session, test_knowledge_base: KnowledgeBase):
        """测试更新其他用户对话被禁止"""
        # 创建其他用户的对话
        other_user = User(
            username="otheruser2",
            email="other2@example.com",
            hashed_password="hashedpassword",
            full_name="Other User 2"
        )
        db_session.add(other_user)
        db_session.commit()
        
        other_conversation = Conversation(
            title="Other User Conversation 2",
            knowledge_base_id=test_knowledge_base.id,
            user_id=other_user.id
        )
        db_session.add(other_conversation)
        db_session.commit()
        
        update_data = {"title": "Unauthorized Update"}
        
        response = await async_client.put(f"/api/v1/conversations/{other_conversation.id}", 
                                         json=update_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    @pytest.mark.asyncio
    async def test_delete_conversation_success(self, async_client: AsyncClient, auth_headers: dict, 
                                              test_conversation: Conversation, db_session: Session):
        """测试删除对话成功"""
        response = await async_client.delete(f"/api/v1/conversations/{test_conversation.id}", 
                                            headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "对话删除成功" in data["message"]
        
        # 验证对话已被软删除
        db_session.refresh(test_conversation)
        assert test_conversation.is_deleted is True
        assert test_conversation.deleted_at is not None
    
    @pytest.mark.asyncio
    async def test_delete_conversation_forbidden(self, async_client: AsyncClient, auth_headers: dict, 
                                                db_session: Session, test_knowledge_base: KnowledgeBase):
        """测试删除其他用户对话被禁止"""
        # 创建其他用户的对话
        other_user = User(
            username="otheruser3",
            email="other3@example.com",
            hashed_password="hashedpassword",
            full_name="Other User 3"
        )
        db_session.add(other_user)
        db_session.commit()
        
        other_conversation = Conversation(
            title="Other User Conversation 3",
            knowledge_base_id=test_knowledge_base.id,
            user_id=other_user.id
        )
        db_session.add(other_conversation)
        db_session.commit()
        
        response = await async_client.delete(f"/api/v1/conversations/{other_conversation.id}", 
                                            headers=auth_headers)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    @pytest.mark.asyncio
    async def test_send_message_success(self, async_client: AsyncClient, auth_headers: dict, 
                                       test_conversation: Conversation):
        """测试发送消息成功"""
        message_data = {
            "content": "Hello, how can you help me?",
            "message_type": "user",
            "include_context": True,
            "search_limit": 5
        }
        
        with patch('src.services.chat_service.ChatService.send_message') as mock_send:
            mock_send.return_value = {
                "message_id": "msg-123",
                "content": "Hello! I'm here to help you with any questions you have.",
                "message_type": "assistant",
                "context_used": [
                    {
                        "document_id": "doc-123",
                        "content": "Relevant context",
                        "score": 0.95
                    }
                ],
                "tokens_used": 150
            }
            
            response = await async_client.post(f"/api/v1/conversations/{test_conversation.id}/messages", 
                                              json=message_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert "user_message" in data
        assert "assistant_message" in data
        assert data["user_message"]["content"] == message_data["content"]
        assert data["assistant_message"]["content"] == "Hello! I'm here to help you with any questions you have."
        assert "context_used" in data
        assert "tokens_used" in data
    
    @pytest.mark.asyncio
    async def test_send_message_streaming(self, async_client: AsyncClient, auth_headers: dict, 
                                         test_conversation: Conversation):
        """测试流式发送消息"""
        message_data = {
            "content": "Tell me about AI",
            "message_type": "user",
            "stream": True
        }
        
        with patch('src.services.chat_service.ChatService.send_message_stream') as mock_stream:
            async def mock_generator():
                yield {"type": "start", "message_id": "msg-123"}
                yield {"type": "content", "content": "AI is "}
                yield {"type": "content", "content": "artificial intelligence"}
                yield {"type": "end", "tokens_used": 100}
            
            mock_stream.return_value = mock_generator()
            
            response = await async_client.post(f"/api/v1/conversations/{test_conversation.id}/messages", 
                                              json=message_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        assert response.headers["content-type"] == "text/event-stream"
    
    @pytest.mark.asyncio
    async def test_send_message_forbidden(self, async_client: AsyncClient, auth_headers: dict, 
                                         db_session: Session, test_knowledge_base: KnowledgeBase):
        """测试向其他用户对话发送消息被禁止"""
        # 创建其他用户的对话
        other_user = User(
            username="otheruser4",
            email="other4@example.com",
            hashed_password="hashedpassword",
            full_name="Other User 4"
        )
        db_session.add(other_user)
        db_session.commit()
        
        other_conversation = Conversation(
            title="Other User Conversation 4",
            knowledge_base_id=test_knowledge_base.id,
            user_id=other_user.id
        )
        db_session.add(other_conversation)
        db_session.commit()
        
        message_data = {"content": "Unauthorized message", "message_type": "user"}
        
        response = await async_client.post(f"/api/v1/conversations/{other_conversation.id}/messages", 
                                          json=message_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    @pytest.mark.asyncio
    async def test_get_conversation_messages(self, async_client: AsyncClient, auth_headers: dict, 
                                            test_conversation: Conversation, test_message: Message):
        """测试获取对话消息列表"""
        response = await async_client.get(f"/api/v1/conversations/{test_conversation.id}/messages", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert "page" in data
        assert "size" in data
        
        # 验证消息数据结构
        if len(data["items"]) > 0:
            msg_data = data["items"][0]
            assert "id" in msg_data
            assert "content" in msg_data
            assert "message_type" in msg_data
            assert "created_at" in msg_data
    
    @pytest.mark.asyncio
    async def test_get_conversation_messages_pagination(self, async_client: AsyncClient, 
                                                       auth_headers: dict, test_conversation: Conversation):
        """测试分页获取对话消息"""
        response = await async_client.get(f"/api/v1/conversations/{test_conversation.id}/messages?page=1&size=10", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["page"] == 1
        assert data["size"] == 10
        assert len(data["items"]) <= 10
    
    @pytest.mark.asyncio
    async def test_get_message_detail(self, async_client: AsyncClient, auth_headers: dict, 
                                     test_conversation: Conversation, test_message: Message):
        """测试获取消息详情"""
        response = await async_client.get(f"/api/v1/conversations/{test_conversation.id}/messages/{test_message.id}", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == str(test_message.id)
        assert data["content"] == test_message.content
        assert data["message_type"] == test_message.message_type
        assert "created_at" in data
        assert "metadata" in data
    
    @pytest.mark.asyncio
    async def test_update_message_success(self, async_client: AsyncClient, auth_headers: dict, 
                                         test_conversation: Conversation, test_message: Message, 
                                         db_session: Session):
        """测试更新消息成功"""
        update_data = {
            "content": "Updated message content",
            "metadata": {"edited": True, "edit_reason": "typo correction"}
        }
        
        response = await async_client.put(f"/api/v1/conversations/{test_conversation.id}/messages/{test_message.id}", 
                                         json=update_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["content"] == update_data["content"]
        assert data["metadata"]["edited"] is True
        
        # 验证数据库中的数据已更新
        db_session.refresh(test_message)
        assert test_message.content == update_data["content"]
    
    @pytest.mark.asyncio
    async def test_delete_message_success(self, async_client: AsyncClient, auth_headers: dict, 
                                         test_conversation: Conversation, test_message: Message, 
                                         db_session: Session):
        """测试删除消息成功"""
        response = await async_client.delete(f"/api/v1/conversations/{test_conversation.id}/messages/{test_message.id}", 
                                            headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "消息删除成功" in data["message"]
        
        # 验证消息已被软删除
        db_session.refresh(test_message)
        assert test_message.is_deleted is True
        assert test_message.deleted_at is not None
    
    @pytest.mark.asyncio
    async def test_regenerate_message(self, async_client: AsyncClient, auth_headers: dict, 
                                     test_conversation: Conversation, test_message: Message):
        """测试重新生成消息"""
        with patch('src.services.chat_service.ChatService.regenerate_message') as mock_regenerate:
            mock_regenerate.return_value = {
                "message_id": "msg-456",
                "content": "Regenerated response content",
                "message_type": "assistant",
                "tokens_used": 120
            }
            
            response = await async_client.post(f"/api/v1/conversations/{test_conversation.id}/messages/{test_message.id}/regenerate", 
                                              headers=auth_headers)
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["content"] == "Regenerated response content"
        assert data["message_type"] == "assistant"
        assert "tokens_used" in data
    
    @pytest.mark.asyncio
    async def test_get_conversation_statistics(self, async_client: AsyncClient, auth_headers: dict, 
                                              test_conversation: Conversation):
        """测试获取对话统计信息"""
        response = await async_client.get(f"/api/v1/conversations/{test_conversation.id}/statistics", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "message_count" in data
        assert "total_tokens" in data
        assert "average_response_time" in data
        assert "user_messages" in data
        assert "assistant_messages" in data
        assert "created_at" in data
        assert "last_activity" in data
    
    @pytest.mark.asyncio
    async def test_export_conversation(self, async_client: AsyncClient, auth_headers: dict, 
                                      test_conversation: Conversation):
        """测试导出对话"""
        export_data = {
            "format": "json",
            "include_metadata": True,
            "include_context": False
        }
        
        with patch('src.services.conversation_service.ConversationService.export_conversation') as mock_export:
            mock_export.return_value = {
                "export_url": "https://example.com/exports/conv-123.json",
                "expires_at": "2024-01-01T00:00:00Z"
            }
            
            response = await async_client.post(f"/api/v1/conversations/{test_conversation.id}/export", 
                                              json=export_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "export_url" in data
        assert "expires_at" in data
        assert "message" in data
        assert "导出任务已创建" in data["message"]


@pytest.mark.integration
class TestConversationIntegration:
    """对话集成测试类"""
    
    @pytest.mark.asyncio
    async def test_conversation_lifecycle(self, async_client: AsyncClient, auth_headers: dict, 
                                         test_knowledge_base: KnowledgeBase):
        """测试对话完整生命周期"""
        # 1. 创建对话
        conversation_data = {
            "title": "Lifecycle Conversation",
            "knowledge_base_id": str(test_knowledge_base.id),
            "system_prompt": "You are a helpful assistant.",
            "temperature": 0.7
        }
        
        create_response = await async_client.post("/api/v1/conversations/", 
                                                  json=conversation_data, headers=auth_headers)
        assert create_response.status_code == status.HTTP_201_CREATED
        conv_id = create_response.json()["id"]
        
        # 2. 发送用户消息
        message_data = {
            "content": "Hello, can you help me?",
            "message_type": "user"
        }
        
        with patch('src.services.chat_service.ChatService.send_message') as mock_send:
            mock_send.return_value = {
                "message_id": "msg-123",
                "content": "Hello! I'm here to help.",
                "message_type": "assistant",
                "tokens_used": 50
            }
            
            send_response = await async_client.post(f"/api/v1/conversations/{conv_id}/messages", 
                                                   json=message_data, headers=auth_headers)
        assert send_response.status_code == status.HTTP_201_CREATED
        
        # 3. 获取消息历史
        messages_response = await async_client.get(f"/api/v1/conversations/{conv_id}/messages", 
                                                  headers=auth_headers)
        assert messages_response.status_code == status.HTTP_200_OK
        messages_data = messages_response.json()
        assert messages_data["total"] >= 2  # 用户消息 + 助手回复
        
        # 4. 更新对话标题
        update_data = {"title": "Updated Lifecycle Conversation"}
        update_response = await async_client.put(f"/api/v1/conversations/{conv_id}", 
                                                json=update_data, headers=auth_headers)
        assert update_response.status_code == status.HTTP_200_OK
        
        # 5. 获取对话统计
        stats_response = await async_client.get(f"/api/v1/conversations/{conv_id}/statistics", 
                                               headers=auth_headers)
        assert stats_response.status_code == status.HTTP_200_OK
        
        # 6. 删除对话
        delete_response = await async_client.delete(f"/api/v1/conversations/{conv_id}", 
                                                   headers=auth_headers)
        assert delete_response.status_code == status.HTTP_200_OK
    
    @pytest.mark.asyncio
    async def test_multi_turn_conversation(self, async_client: AsyncClient, auth_headers: dict, 
                                          test_knowledge_base: KnowledgeBase):
        """测试多轮对话"""
        # 创建对话
        conversation_data = {
            "title": "Multi-turn Conversation",
            "knowledge_base_id": str(test_knowledge_base.id)
        }
        
        create_response = await async_client.post("/api/v1/conversations/", 
                                                  json=conversation_data, headers=auth_headers)
        conv_id = create_response.json()["id"]
        
        # 模拟多轮对话
        conversation_turns = [
            {"user": "What is AI?", "assistant": "AI stands for Artificial Intelligence."},
            {"user": "How does machine learning work?", "assistant": "Machine learning uses algorithms to learn from data."},
            {"user": "Can you give me an example?", "assistant": "Sure! Image recognition is a common example."}
        ]
        
        for i, turn in enumerate(conversation_turns):
            message_data = {
                "content": turn["user"],
                "message_type": "user"
            }
            
            with patch('src.services.chat_service.ChatService.send_message') as mock_send:
                mock_send.return_value = {
                    "message_id": f"msg-{i}-assistant",
                    "content": turn["assistant"],
                    "message_type": "assistant",
                    "tokens_used": 50 + i * 10
                }
                
                response = await async_client.post(f"/api/v1/conversations/{conv_id}/messages", 
                                                   json=message_data, headers=auth_headers)
            assert response.status_code == status.HTTP_201_CREATED
        
        # 验证消息历史
        messages_response = await async_client.get(f"/api/v1/conversations/{conv_id}/messages", 
                                                  headers=auth_headers)
        messages_data = messages_response.json()
        assert messages_data["total"] == len(conversation_turns) * 2  # 每轮包含用户和助手消息
        
        # 验证统计信息
        stats_response = await async_client.get(f"/api/v1/conversations/{conv_id}/statistics", 
                                               headers=auth_headers)
        stats_data = stats_response.json()
        assert stats_data["message_count"] == len(conversation_turns) * 2
        assert stats_data["user_messages"] == len(conversation_turns)
        assert stats_data["assistant_messages"] == len(conversation_turns)
    
    @pytest.mark.asyncio
    async def test_conversation_with_context_search(self, async_client: AsyncClient, auth_headers: dict, 
                                                   test_knowledge_base: KnowledgeBase):
        """测试带上下文搜索的对话"""
        # 创建对话
        conversation_data = {
            "title": "Context Search Conversation",
            "knowledge_base_id": str(test_knowledge_base.id)
        }
        
        create_response = await async_client.post("/api/v1/conversations/", 
                                                  json=conversation_data, headers=auth_headers)
        conv_id = create_response.json()["id"]
        
        # 发送需要上下文的消息
        message_data = {
            "content": "Tell me about the latest research in AI",
            "message_type": "user",
            "include_context": True,
            "search_limit": 5
        }
        
        with patch('src.services.chat_service.ChatService.send_message') as mock_send:
            mock_send.return_value = {
                "message_id": "msg-context",
                "content": "Based on the latest research, AI has made significant progress...",
                "message_type": "assistant",
                "context_used": [
                    {
                        "document_id": "doc-123",
                        "content": "Recent AI research shows...",
                        "score": 0.95,
                        "metadata": {"title": "AI Research Paper"}
                    },
                    {
                        "document_id": "doc-456",
                        "content": "Machine learning advances...",
                        "score": 0.87,
                        "metadata": {"title": "ML Progress Report"}
                    }
                ],
                "tokens_used": 200
            }
            
            response = await async_client.post(f"/api/v1/conversations/{conv_id}/messages", 
                                              json=message_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert "context_used" in data
        assert len(data["context_used"]) == 2
        assert data["context_used"][0]["score"] == 0.95
        assert "tokens_used" in data
    
    @pytest.mark.asyncio
    async def test_conversation_permissions(self, async_client: AsyncClient, db_session: Session, 
                                           test_knowledge_base: KnowledgeBase):
        """测试对话权限控制"""
        # 创建两个用户
        user1 = User(
            username="convuser1",
            email="convuser1@example.com",
            hashed_password="hashedpassword",
            full_name="Conv User One"
        )
        user2 = User(
            username="convuser2",
            email="convuser2@example.com",
            hashed_password="hashedpassword",
            full_name="Conv User Two"
        )
        db_session.add_all([user1, user2])
        db_session.commit()
        
        # 创建认证令牌
        from src.core.security import create_access_token
        from datetime import timedelta
        
        user1_token = create_access_token(
            data={"sub": str(user1.id)},
            expires_delta=timedelta(hours=1)
        )
        user1_headers = {"Authorization": f"Bearer {user1_token}"}
        
        user2_token = create_access_token(
            data={"sub": str(user2.id)},
            expires_delta=timedelta(hours=1)
        )
        user2_headers = {"Authorization": f"Bearer {user2_token}"}
        
        # 用户1创建对话
        conversation_data = {
            "title": "User1 Conversation",
            "knowledge_base_id": str(test_knowledge_base.id)
        }
        
        create_response = await async_client.post("/api/v1/conversations/", 
                                                  json=conversation_data, headers=user1_headers)
        conv_id = create_response.json()["id"]
        
        # 用户2不能访问用户1的对话
        access_response = await async_client.get(f"/api/v1/conversations/{conv_id}", 
                                                headers=user2_headers)
        assert access_response.status_code == status.HTTP_403_FORBIDDEN
        
        # 用户2不能向用户1的对话发送消息
        message_data = {"content": "Unauthorized message", "message_type": "user"}
        message_response = await async_client.post(f"/api/v1/conversations/{conv_id}/messages", 
                                                  json=message_data, headers=user2_headers)
        assert message_response.status_code == status.HTTP_403_FORBIDDEN
        
        # 用户2不能修改用户1的对话
        update_data = {"title": "Unauthorized update"}
        update_response = await async_client.put(f"/api/v1/conversations/{conv_id}", 
                                                json=update_data, headers=user2_headers)
        assert update_response.status_code == status.HTTP_403_FORBIDDEN
        
        # 用户2不能删除用户1的对话
        delete_response = await async_client.delete(f"/api/v1/conversations/{conv_id}", 
                                                   headers=user2_headers)
        assert delete_response.status_code == status.HTTP_403_FORBIDDEN