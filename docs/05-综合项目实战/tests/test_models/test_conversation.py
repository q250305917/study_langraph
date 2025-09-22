"""对话模型测试模块

本模块包含对话模型的单元测试，测试对话的创建、验证、消息管理、
状态控制、权限管理、上下文处理等功能。
"""

import pytest
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from unittest.mock import Mock, patch

from src.models.conversation import Conversation, ConversationStatus, Message, MessageType, MessageRole
from src.models.user import User
from src.models.knowledge_base import KnowledgeBase
from src.core.exceptions import ValidationError, PermissionError


class TestConversationModel:
    """对话模型测试类
    
    测试对话模型的基本功能，包括创建、验证、状态管理等。
    """
    
    def test_conversation_creation(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试对话创建"""
        conversation = Conversation(
            title="测试对话",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        db_session.add(conversation)
        db_session.commit()
        
        assert conversation.id is not None
        assert conversation.title == "测试对话"
        assert conversation.status == ConversationStatus.ACTIVE
        assert conversation.created_at is not None
        assert conversation.updated_at is not None
        assert conversation.message_count == 0
    
    def test_conversation_validation(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试对话验证"""
        # 测试标题为空
        with pytest.raises(ValidationError):
            conversation = Conversation(
                title="",
                user_id=test_user.id,
                knowledge_base_id=test_knowledge_base.id
            )
            conversation.validate()
        
        # 测试标题过长
        with pytest.raises(ValidationError):
            conversation = Conversation(
                title="a" * 256,  # 超过255字符
                user_id=test_user.id,
                knowledge_base_id=test_knowledge_base.id
            )
            conversation.validate()
        
        # 测试用户ID为空
        with pytest.raises(ValidationError):
            conversation = Conversation(
                title="测试对话",
                user_id=None,
                knowledge_base_id=test_knowledge_base.id
            )
            conversation.validate()
    
    def test_conversation_status_management(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试对话状态管理"""
        conversation = Conversation(
            title="测试对话",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        # 测试激活状态
        assert conversation.is_active()
        assert not conversation.is_archived()
        
        # 测试归档
        conversation.archive()
        assert conversation.status == ConversationStatus.ARCHIVED
        assert conversation.is_archived()
        assert not conversation.is_active()
        assert conversation.archived_at is not None
        
        # 测试恢复
        conversation.restore()
        assert conversation.status == ConversationStatus.ACTIVE
        assert conversation.is_active()
        assert conversation.archived_at is None
        
        # 测试删除
        conversation.soft_delete()
        assert conversation.status == ConversationStatus.DELETED
        assert conversation.deleted_at is not None
    
    def test_conversation_message_management(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试对话消息管理"""
        conversation = Conversation(
            title="测试对话",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        db_session.add(conversation)
        db_session.commit()
        
        # 添加用户消息
        user_message = conversation.add_message(
            content="你好，请介绍一下Python",
            role=MessageRole.USER,
            message_type=MessageType.TEXT
        )
        
        assert user_message.conversation_id == conversation.id
        assert user_message.role == MessageRole.USER
        assert user_message.content == "你好，请介绍一下Python"
        
        # 添加助手消息
        assistant_message = conversation.add_message(
            content="Python是一种高级编程语言...",
            role=MessageRole.ASSISTANT,
            message_type=MessageType.TEXT
        )
        
        assert assistant_message.role == MessageRole.ASSISTANT
        
        # 测试消息计数
        conversation.update_message_count()
        assert conversation.message_count == 2
        
        # 测试消息查询
        messages = conversation.get_messages()
        assert len(messages) == 2
        assert messages[0] == user_message  # 按时间排序
        assert messages[1] == assistant_message
    
    def test_conversation_context_management(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试对话上下文管理"""
        conversation = Conversation(
            title="测试对话",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        db_session.add(conversation)
        db_session.commit()
        
        # 添加多条消息
        for i in range(10):
            conversation.add_message(
                content=f"消息{i}",
                role=MessageRole.USER if i % 2 == 0 else MessageRole.ASSISTANT,
                message_type=MessageType.TEXT
            )
        
        # 测试上下文获取（限制数量）
        context = conversation.get_context(limit=5)
        assert len(context) == 5
        
        # 测试上下文格式化
        formatted_context = conversation.format_context(limit=3)
        assert "用户: 消息8" in formatted_context
        assert "助手: 消息9" in formatted_context
        
        # 测试上下文摘要
        summary = conversation.get_context_summary()
        assert summary is not None
        assert len(summary) > 0
    
    def test_conversation_permissions(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试对话权限"""
        conversation = Conversation(
            title="测试对话",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        # 测试所有者权限
        assert conversation.can_read(test_user)
        assert conversation.can_write(test_user)
        assert conversation.can_delete(test_user)
        
        # 测试其他用户权限
        other_user = User(
            username="other_user",
            email="other@example.com",
            password_hash="hashed"
        )
        
        # 默认情况下其他用户无权限
        assert not conversation.can_read(other_user)
        assert not conversation.can_write(other_user)
        assert not conversation.can_delete(other_user)
        
        # 测试共享权限
        conversation.share_with_user(other_user, permission="read")
        assert conversation.can_read(other_user)
        assert not conversation.can_write(other_user)
        
        conversation.share_with_user(other_user, permission="write")
        assert conversation.can_write(other_user)
    
    def test_conversation_search(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试对话搜索"""
        conversation = Conversation(
            title="Python编程对话",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        db_session.add(conversation)
        db_session.commit()
        
        # 添加消息
        conversation.add_message(
            content="请介绍Python的特点",
            role=MessageRole.USER,
            message_type=MessageType.TEXT
        )
        conversation.add_message(
            content="Python具有简洁、易读的语法",
            role=MessageRole.ASSISTANT,
            message_type=MessageType.TEXT
        )
        
        # 测试消息搜索
        results = conversation.search_messages("Python")
        assert len(results) == 2
        
        results = conversation.search_messages("语法")
        assert len(results) == 1
        
        # 测试空搜索
        results = conversation.search_messages("Java")
        assert len(results) == 0


class TestMessageModel:
    """消息模型测试类
    
    测试消息模型的基本功能。
    """
    
    def test_message_creation(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试消息创建"""
        conversation = Conversation(
            title="测试对话",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        db_session.add(conversation)
        db_session.commit()
        
        message = Message(
            content="测试消息",
            role=MessageRole.USER,
            message_type=MessageType.TEXT,
            conversation_id=conversation.id
        )
        
        db_session.add(message)
        db_session.commit()
        
        assert message.id is not None
        assert message.content == "测试消息"
        assert message.role == MessageRole.USER
        assert message.message_type == MessageType.TEXT
        assert message.created_at is not None
    
    def test_message_validation(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试消息验证"""
        conversation = Conversation(
            title="测试对话",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        db_session.add(conversation)
        db_session.commit()
        
        # 测试内容为空
        with pytest.raises(ValidationError):
            message = Message(
                content="",
                role=MessageRole.USER,
                message_type=MessageType.TEXT,
                conversation_id=conversation.id
            )
            message.validate()
        
        # 测试内容过长
        with pytest.raises(ValidationError):
            message = Message(
                content="a" * 10001,  # 超过10000字符
                role=MessageRole.USER,
                message_type=MessageType.TEXT,
                conversation_id=conversation.id
            )
            message.validate()
    
    def test_message_metadata(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试消息元数据"""
        conversation = Conversation(
            title="测试对话",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        db_session.add(conversation)
        db_session.commit()
        
        message = Message(
            content="测试消息",
            role=MessageRole.ASSISTANT,
            message_type=MessageType.TEXT,
            conversation_id=conversation.id
        )
        
        # 设置元数据
        metadata = {
            "model": "gpt-3.5-turbo",
            "tokens_used": 150,
            "response_time": 1.2,
            "sources": ["doc1.pdf", "doc2.txt"]
        }
        message.set_metadata(metadata)
        
        assert message.get_metadata("model") == "gpt-3.5-turbo"
        assert message.get_metadata("tokens_used") == 150
        assert message.get_metadata("sources") == ["doc1.pdf", "doc2.txt"]
        
        # 更新元数据
        message.update_metadata({"confidence": 0.95})
        assert message.get_metadata("confidence") == 0.95
        assert message.get_metadata("model") == "gpt-3.5-turbo"  # 原有数据保持
    
    def test_message_attachments(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试消息附件"""
        conversation = Conversation(
            title="测试对话",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        db_session.add(conversation)
        db_session.commit()
        
        message = Message(
            content="请查看附件",
            role=MessageRole.USER,
            message_type=MessageType.TEXT,
            conversation_id=conversation.id
        )
        
        # 添加附件
        attachment1 = {
            "type": "file",
            "name": "document.pdf",
            "url": "/uploads/document.pdf",
            "size": 1024
        }
        attachment2 = {
            "type": "image",
            "name": "chart.png",
            "url": "/uploads/chart.png",
            "size": 2048
        }
        
        message.add_attachment(attachment1)
        message.add_attachment(attachment2)
        
        attachments = message.get_attachments()
        assert len(attachments) == 2
        assert attachments[0]["name"] == "document.pdf"
        assert attachments[1]["name"] == "chart.png"
        
        # 移除附件
        message.remove_attachment(0)
        attachments = message.get_attachments()
        assert len(attachments) == 1
        assert attachments[0]["name"] == "chart.png"


class TestConversationIntegration:
    """对话模型集成测试类
    
    测试对话模型与其他组件的集成功能。
    """
    
    @patch('src.services.ai_service.AIService')
    def test_conversation_ai_integration(self, mock_ai_service, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试对话AI集成"""
        mock_ai_service.generate_response.return_value = {
            "content": "这是AI生成的回复",
            "metadata": {
                "model": "gpt-3.5-turbo",
                "tokens_used": 100
            }
        }
        
        conversation = Conversation(
            title="测试对话",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        db_session.add(conversation)
        db_session.commit()
        
        # 用户发送消息
        user_message = conversation.add_message(
            content="你好",
            role=MessageRole.USER,
            message_type=MessageType.TEXT
        )
        
        # 生成AI回复
        ai_response = conversation.generate_ai_response(user_message.content)
        
        assert ai_response.content == "这是AI生成的回复"
        assert ai_response.role == MessageRole.ASSISTANT
        assert ai_response.get_metadata("model") == "gpt-3.5-turbo"
        
        mock_ai_service.generate_response.assert_called_once()
    
    @patch('src.services.cache_service.CacheService')
    def test_conversation_cache_integration(self, mock_cache_service, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试对话缓存集成"""
        conversation = Conversation(
            title="测试对话",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        db_session.add(conversation)
        db_session.commit()
        
        # 测试缓存键生成
        cache_key = conversation.get_cache_key()
        assert f"conversation:{conversation.id}" in cache_key
        
        # 测试缓存数据
        cache_data = conversation.to_cache_dict()
        assert cache_data["id"] == conversation.id
        assert cache_data["title"] == conversation.title
        assert "messages" not in cache_data  # 消息不应该被缓存
        
        # 测试缓存失效
        conversation.invalidate_cache()
        mock_cache_service.delete.assert_called_with(cache_key)
    
    def test_conversation_audit_logging(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试对话审计日志"""
        conversation = Conversation(
            title="测试对话",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        # 测试创建日志
        with patch('src.services.audit_service.AuditService.log_action') as mock_log:
            db_session.add(conversation)
            db_session.commit()
            
            mock_log.assert_called_with(
                action="conversation_created",
                user_id=test_user.id,
                resource_type="conversation",
                resource_id=conversation.id
            )
        
        # 测试消息添加日志
        with patch('src.services.audit_service.AuditService.log_action') as mock_log:
            conversation.add_message(
                content="测试消息",
                role=MessageRole.USER,
                message_type=MessageType.TEXT
            )
            
            mock_log.assert_called_with(
                action="message_added",
                user_id=test_user.id,
                resource_type="conversation",
                resource_id=conversation.id,
                details={"message_role": "user", "message_type": "text"}
            )
    
    def test_conversation_notification_integration(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试对话通知集成"""
        conversation = Conversation(
            title="测试对话",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        other_user = User(
            username="other_user",
            email="other@example.com",
            password_hash="hashed"
        )
        
        db_session.add_all([conversation, other_user])
        db_session.commit()
        
        # 测试共享通知
        with patch('src.services.notification_service.NotificationService.send_notification') as mock_notify:
            conversation.share_with_user(other_user, permission="read")
            
            mock_notify.assert_called_with(
                user_id=other_user.id,
                type="conversation_shared",
                title="对话分享",
                message=f"用户 {test_user.username} 与您分享了对话 '{conversation.title}'",
                data={"conversation_id": conversation.id, "permission": "read"}
            )


class TestConversationPerformance:
    """对话模型性能测试类
    
    测试对话模型在大数据量和高并发场景下的性能。
    """
    
    def test_large_conversation_performance(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试大型对话性能"""
        conversation = Conversation(
            title="大型对话",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        db_session.add(conversation)
        db_session.commit()
        
        # 创建大量消息
        import time
        start_time = time.time()
        
        messages = []
        for i in range(1000):
            message = Message(
                content=f"消息{i}",
                role=MessageRole.USER if i % 2 == 0 else MessageRole.ASSISTANT,
                message_type=MessageType.TEXT,
                conversation_id=conversation.id
            )
            messages.append(message)
        
        db_session.add_all(messages)
        db_session.commit()
        
        end_time = time.time()
        creation_time = end_time - start_time
        
        # 批量创建1000条消息应该在3秒内完成
        assert creation_time < 3.0
        
        # 测试上下文获取性能
        start_time = time.time()
        context = conversation.get_context(limit=50)
        end_time = time.time()
        context_time = end_time - start_time
        
        # 获取上下文应该在0.1秒内完成
        assert context_time < 0.1
        assert len(context) == 50
    
    def test_conversation_search_performance(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试对话搜索性能"""
        conversation = Conversation(
            title="搜索测试对话",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        db_session.add(conversation)
        db_session.commit()
        
        # 创建测试消息
        keywords = ["Python", "Java", "JavaScript", "Go", "Rust"]
        for i in range(500):
            keyword = keywords[i % len(keywords)]
            message = Message(
                content=f"关于{keyword}编程的问题{i}",
                role=MessageRole.USER if i % 2 == 0 else MessageRole.ASSISTANT,
                message_type=MessageType.TEXT,
                conversation_id=conversation.id
            )
            db_session.add(message)
        
        db_session.commit()
        
        # 测试搜索性能
        import time
        start_time = time.time()
        
        results = conversation.search_messages("Python")
        
        end_time = time.time()
        search_time = end_time - start_time
        
        # 搜索应该在0.3秒内完成
        assert search_time < 0.3
        assert len(results) == 100  # 500/5 = 100个Python消息
    
    def test_concurrent_conversation_access(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试并发对话访问"""
        conversation = Conversation(
            title="并发测试对话",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        db_session.add(conversation)
        db_session.commit()
        
        import threading
        import time
        
        results = []
        errors = []
        
        def add_message():
            try:
                # 模拟并发添加消息
                message = conversation.add_message(
                    content=f"并发消息{threading.current_thread().ident}",
                    role=MessageRole.USER,
                    message_type=MessageType.TEXT
                )
                results.append(message)
            except Exception as e:
                errors.append(e)
        
        # 创建10个并发线程
        threads = []
        for i in range(10):
            thread = threading.Thread(target=add_message)
            threads.append(thread)
        
        start_time = time.time()
        
        # 启动所有线程
        for thread in threads:
            thread.start()
        
        # 等待所有线程完成
        for thread in threads:
            thread.join()
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # 并发添加消息应该在2秒内完成
        assert total_time < 2.0
        assert len(results) == 10
        assert len(errors) == 0