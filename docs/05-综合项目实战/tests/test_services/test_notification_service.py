"""通知服务测试

测试通知服务的核心功能，包括邮件通知、短信通知、推送通知等。
"""

import pytest
import json
from unittest.mock import patch, MagicMock, AsyncMock
from typing import Any, Dict, List, Optional
from datetime import datetime, timedelta
from enum import Enum

from src.services.notification_service import NotificationService
from src.models.notification import Notification, NotificationTemplate, NotificationChannel, NotificationStatus
from src.core.exceptions import NotificationServiceError, ValidationError
from src.core.config import settings


class TestNotificationService:
    """通知服务测试类"""
    
    @pytest.fixture
    def notification_service(self):
        """创建通知服务实例"""
        return NotificationService()
    
    @pytest.fixture
    def sample_notification_data(self):
        """创建示例通知数据"""
        return {
            "recipient": "user@example.com",
            "subject": "测试通知",
            "content": "这是一条测试通知消息",
            "channel": NotificationChannel.EMAIL,
            "priority": "normal",
            "template_id": "welcome_template",
            "template_data": {
                "user_name": "张三",
                "activation_link": "https://example.com/activate/123"
            },
            "scheduled_at": None,
            "metadata": {
                "user_id": 123,
                "source": "registration"
            }
        }
    
    @pytest.fixture
    def sample_template_data(self):
        """创建示例模板数据"""
        return {
            "name": "欢迎邮件模板",
            "description": "用户注册成功后的欢迎邮件",
            "channel": NotificationChannel.EMAIL,
            "subject_template": "欢迎加入 {{app_name}}，{{user_name}}！",
            "content_template": """
            <html>
            <body>
                <h1>欢迎，{{user_name}}！</h1>
                <p>感谢您注册 {{app_name}}。请点击下面的链接激活您的账户：</p>
                <a href="{{activation_link}}">激活账户</a>
                <p>如果您没有注册账户，请忽略此邮件。</p>
            </body>
            </html>
            """,
            "variables": [
                {"name": "user_name", "type": "string", "required": True},
                {"name": "app_name", "type": "string", "required": True},
                {"name": "activation_link", "type": "url", "required": True}
            ],
            "settings": {
                "retry_policy": {
                    "max_retries": 3,
                    "retry_delay": 60
                },
                "rate_limit": {
                    "max_per_hour": 100,
                    "max_per_day": 1000
                }
            }
        }
    
    @pytest.fixture
    def mock_db_session(self):
        """创建模拟数据库会话"""
        session = MagicMock()
        session.add = MagicMock()
        session.commit = AsyncMock()
        session.rollback = AsyncMock()
        session.refresh = AsyncMock()
        session.query = MagicMock()
        session.execute = AsyncMock()
        session.close = AsyncMock()
        return session
    
    @pytest.fixture
    def mock_notification(self, sample_notification_data):
        """创建模拟通知对象"""
        notification = MagicMock(spec=Notification)
        notification.id = "notification_123"
        notification.recipient = sample_notification_data["recipient"]
        notification.subject = sample_notification_data["subject"]
        notification.content = sample_notification_data["content"]
        notification.channel = sample_notification_data["channel"]
        notification.status = NotificationStatus.PENDING
        notification.priority = sample_notification_data["priority"]
        notification.template_id = sample_notification_data["template_id"]
        notification.template_data = sample_notification_data["template_data"]
        notification.metadata = sample_notification_data["metadata"]
        notification.created_at = datetime.utcnow()
        notification.sent_at = None
        notification.error_message = None
        return notification
    
    @pytest.fixture
    def mock_template(self, sample_template_data):
        """创建模拟模板对象"""
        template = MagicMock(spec=NotificationTemplate)
        template.id = "template_123"
        template.name = sample_template_data["name"]
        template.description = sample_template_data["description"]
        template.channel = sample_template_data["channel"]
        template.subject_template = sample_template_data["subject_template"]
        template.content_template = sample_template_data["content_template"]
        template.variables = sample_template_data["variables"]
        template.settings = sample_template_data["settings"]
        template.is_active = True
        template.created_at = datetime.utcnow()
        template.updated_at = datetime.utcnow()
        return template
    
    @pytest.mark.asyncio
    async def test_send_notification_success(self, notification_service: NotificationService, 
                                           mock_db_session, sample_notification_data):
        """测试发送通知成功"""
        with patch.object(notification_service, 'get_db_session', return_value=mock_db_session):
            with patch('src.models.notification.Notification') as mock_notification_class:
                mock_notification = MagicMock()
                mock_notification.id = "notification_123"
                mock_notification_class.return_value = mock_notification
                
                with patch.object(notification_service, '_send_notification_async') as mock_send:
                    result = await notification_service.send_notification(
                        recipient=sample_notification_data["recipient"],
                        subject=sample_notification_data["subject"],
                        content=sample_notification_data["content"],
                        channel=sample_notification_data["channel"],
                        priority=sample_notification_data["priority"]
                    )
                    
                    assert result.id == "notification_123"
                    mock_db_session.add.assert_called_once_with(mock_notification)
                    mock_db_session.commit.assert_called_once()
                    mock_send.assert_called_once_with(mock_notification)
    
    @pytest.mark.asyncio
    async def test_send_notification_validation_error(self, notification_service: NotificationService):
        """测试发送通知验证错误"""
        # 测试空收件人
        with pytest.raises(ValidationError) as exc_info:
            await notification_service.send_notification(
                recipient="",
                subject="测试",
                content="内容",
                channel=NotificationChannel.EMAIL
            )
        assert "收件人不能为空" in str(exc_info.value)
        
        # 测试无效邮箱格式
        with pytest.raises(ValidationError) as exc_info:
            await notification_service.send_notification(
                recipient="invalid-email",
                subject="测试",
                content="内容",
                channel=NotificationChannel.EMAIL
            )
        assert "邮箱格式无效" in str(exc_info.value)
        
        # 测试空主题
        with pytest.raises(ValidationError) as exc_info:
            await notification_service.send_notification(
                recipient="user@example.com",
                subject="",
                content="内容",
                channel=NotificationChannel.EMAIL
            )
        assert "主题不能为空" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_send_notification_with_template_success(self, notification_service: NotificationService, 
                                                         mock_db_session, mock_template, 
                                                         sample_notification_data):
        """测试使用模板发送通知成功"""
        # 模拟获取模板
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=mock_template)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(notification_service, 'get_db_session', return_value=mock_db_session):
            with patch('src.models.notification.Notification') as mock_notification_class:
                mock_notification = MagicMock()
                mock_notification.id = "notification_123"
                mock_notification_class.return_value = mock_notification
                
                with patch.object(notification_service, '_render_template') as mock_render:
                    mock_render.return_value = {
                        "subject": "欢迎加入 MyApp，张三！",
                        "content": "<html><body><h1>欢迎，张三！</h1>...</body></html>"
                    }
                    
                    with patch.object(notification_service, '_send_notification_async') as mock_send:
                        result = await notification_service.send_notification_with_template(
                            recipient=sample_notification_data["recipient"],
                            template_id=sample_notification_data["template_id"],
                            template_data=sample_notification_data["template_data"],
                            channel=sample_notification_data["channel"]
                        )
                        
                        assert result.id == "notification_123"
                        mock_render.assert_called_once_with(
                            mock_template,
                            sample_notification_data["template_data"]
                        )
                        mock_send.assert_called_once_with(mock_notification)
    
    @pytest.mark.asyncio
    async def test_send_notification_with_template_not_found(self, notification_service: NotificationService, 
                                                           mock_db_session):
        """测试使用不存在的模板发送通知"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=None)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(notification_service, 'get_db_session', return_value=mock_db_session):
            with pytest.raises(NotificationServiceError) as exc_info:
                await notification_service.send_notification_with_template(
                    recipient="user@example.com",
                    template_id="nonexistent",
                    template_data={},
                    channel=NotificationChannel.EMAIL
                )
            
            assert "通知模板不存在" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_send_bulk_notifications_success(self, notification_service: NotificationService, 
                                                  mock_db_session):
        """测试批量发送通知成功"""
        recipients = [
            {"recipient": "user1@example.com", "data": {"name": "用户1"}},
            {"recipient": "user2@example.com", "data": {"name": "用户2"}},
            {"recipient": "user3@example.com", "data": {"name": "用户3"}}
        ]
        
        with patch.object(notification_service, 'send_notification_with_template') as mock_send:
            mock_notifications = [MagicMock(id=f"notification_{i}") for i in range(3)]
            mock_send.side_effect = mock_notifications
            
            result = await notification_service.send_bulk_notifications(
                template_id="welcome_template",
                recipients=recipients,
                channel=NotificationChannel.EMAIL
            )
            
            assert len(result) == 3
            assert mock_send.call_count == 3
            
            # 验证每个调用的参数
            for i, call in enumerate(mock_send.call_args_list):
                args, kwargs = call
                assert kwargs["recipient"] == recipients[i]["recipient"]
                assert kwargs["template_data"] == recipients[i]["data"]
    
    @pytest.mark.asyncio
    async def test_send_bulk_notifications_partial_failure(self, notification_service: NotificationService):
        """测试批量发送通知部分失败"""
        recipients = [
            {"recipient": "user1@example.com", "data": {"name": "用户1"}},
            {"recipient": "invalid-email", "data": {"name": "用户2"}},  # 无效邮箱
            {"recipient": "user3@example.com", "data": {"name": "用户3"}}
        ]
        
        with patch.object(notification_service, 'send_notification_with_template') as mock_send:
            # 第二个调用失败
            mock_send.side_effect = [
                MagicMock(id="notification_1"),
                ValidationError("邮箱格式无效"),
                MagicMock(id="notification_3")
            ]
            
            result = await notification_service.send_bulk_notifications(
                template_id="welcome_template",
                recipients=recipients,
                channel=NotificationChannel.EMAIL,
                ignore_errors=True
            )
            
            # 应该返回成功的通知，跳过失败的
            assert len(result) == 2
            assert result[0].id == "notification_1"
            assert result[1].id == "notification_3"
    
    @pytest.mark.asyncio
    async def test_schedule_notification_success(self, notification_service: NotificationService, 
                                               mock_db_session, sample_notification_data):
        """测试调度通知成功"""
        scheduled_time = datetime.utcnow() + timedelta(hours=1)
        
        with patch.object(notification_service, 'get_db_session', return_value=mock_db_session):
            with patch('src.models.notification.Notification') as mock_notification_class:
                mock_notification = MagicMock()
                mock_notification.id = "notification_123"
                mock_notification_class.return_value = mock_notification
                
                with patch.object(notification_service, '_schedule_notification_task') as mock_schedule:
                    result = await notification_service.schedule_notification(
                        recipient=sample_notification_data["recipient"],
                        subject=sample_notification_data["subject"],
                        content=sample_notification_data["content"],
                        channel=sample_notification_data["channel"],
                        scheduled_at=scheduled_time
                    )
                    
                    assert result.id == "notification_123"
                    assert mock_notification.scheduled_at == scheduled_time
                    assert mock_notification.status == NotificationStatus.SCHEDULED
                    mock_schedule.assert_called_once_with(mock_notification)
    
    @pytest.mark.asyncio
    async def test_schedule_notification_past_time(self, notification_service: NotificationService):
        """测试调度过去时间的通知"""
        past_time = datetime.utcnow() - timedelta(hours=1)
        
        with pytest.raises(ValidationError) as exc_info:
            await notification_service.schedule_notification(
                recipient="user@example.com",
                subject="测试",
                content="内容",
                channel=NotificationChannel.EMAIL,
                scheduled_at=past_time
            )
        
        assert "调度时间不能是过去的时间" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_cancel_scheduled_notification_success(self, notification_service: NotificationService, 
                                                       mock_db_session, mock_notification):
        """测试取消调度通知成功"""
        mock_notification.status = NotificationStatus.SCHEDULED
        
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=mock_notification)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(notification_service, 'get_db_session', return_value=mock_db_session):
            with patch.object(notification_service, '_cancel_notification_task') as mock_cancel:
                result = await notification_service.cancel_scheduled_notification("notification_123")
                
                assert result is True
                assert mock_notification.status == NotificationStatus.CANCELLED
                mock_db_session.commit.assert_called_once()
                mock_cancel.assert_called_once_with(mock_notification)
    
    @pytest.mark.asyncio
    async def test_cancel_scheduled_notification_not_scheduled(self, notification_service: NotificationService, 
                                                             mock_db_session, mock_notification):
        """测试取消非调度状态的通知"""
        mock_notification.status = NotificationStatus.SENT
        
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=mock_notification)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(notification_service, 'get_db_session', return_value=mock_db_session):
            with pytest.raises(NotificationServiceError) as exc_info:
                await notification_service.cancel_scheduled_notification("notification_123")
            
            assert "通知不在调度状态" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_get_notification_success(self, notification_service: NotificationService, 
                                          mock_db_session, mock_notification):
        """测试获取通知成功"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=mock_notification)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(notification_service, 'get_db_session', return_value=mock_db_session):
            result = await notification_service.get_notification("notification_123")
            
            assert result == mock_notification
            mock_db_session.query.assert_called_once_with(Notification)
    
    @pytest.mark.asyncio
    async def test_get_notification_not_found(self, notification_service: NotificationService, mock_db_session):
        """测试获取不存在的通知"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=None)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(notification_service, 'get_db_session', return_value=mock_db_session):
            result = await notification_service.get_notification("nonexistent")
            
            assert result is None
    
    @pytest.mark.asyncio
    async def test_get_notifications_by_recipient_success(self, notification_service: NotificationService, 
                                                        mock_db_session):
        """测试按收件人获取通知列表成功"""
        mock_notifications = [MagicMock(), MagicMock(), MagicMock()]
        
        mock_query = MagicMock()
        mock_query.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all = AsyncMock(
            return_value=mock_notifications
        )
        mock_db_session.query.return_value = mock_query
        
        with patch.object(notification_service, 'get_db_session', return_value=mock_db_session):
            result = await notification_service.get_notifications_by_recipient(
                recipient="user@example.com",
                status=NotificationStatus.SENT,
                limit=10,
                offset=0
            )
            
            assert result == mock_notifications
            mock_db_session.query.assert_called_once_with(Notification)
    
    @pytest.mark.asyncio
    async def test_retry_failed_notification_success(self, notification_service: NotificationService, 
                                                    mock_db_session, mock_notification):
        """测试重试失败通知成功"""
        mock_notification.status = NotificationStatus.FAILED
        mock_notification.retry_count = 1
        mock_notification.max_retries = 3
        
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=mock_notification)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(notification_service, 'get_db_session', return_value=mock_db_session):
            with patch.object(notification_service, '_send_notification_async') as mock_send:
                result = await notification_service.retry_failed_notification("notification_123")
                
                assert result is True
                assert mock_notification.status == NotificationStatus.PENDING
                assert mock_notification.retry_count == 2
                mock_db_session.commit.assert_called_once()
                mock_send.assert_called_once_with(mock_notification)
    
    @pytest.mark.asyncio
    async def test_retry_failed_notification_max_retries_exceeded(self, notification_service: NotificationService, 
                                                                mock_db_session, mock_notification):
        """测试重试失败通知超过最大重试次数"""
        mock_notification.status = NotificationStatus.FAILED
        mock_notification.retry_count = 3
        mock_notification.max_retries = 3
        
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=mock_notification)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(notification_service, 'get_db_session', return_value=mock_db_session):
            with pytest.raises(NotificationServiceError) as exc_info:
                await notification_service.retry_failed_notification("notification_123")
            
            assert "通知重试次数已达上限" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_create_template_success(self, notification_service: NotificationService, 
                                         mock_db_session, sample_template_data):
        """测试创建模板成功"""
        with patch.object(notification_service, 'get_db_session', return_value=mock_db_session):
            with patch('src.models.notification.NotificationTemplate') as mock_template_class:
                mock_template = MagicMock()
                mock_template.id = "template_123"
                mock_template_class.return_value = mock_template
                
                result = await notification_service.create_template(
                    name=sample_template_data["name"],
                    description=sample_template_data["description"],
                    channel=sample_template_data["channel"],
                    subject_template=sample_template_data["subject_template"],
                    content_template=sample_template_data["content_template"],
                    variables=sample_template_data["variables"]
                )
                
                assert result.id == "template_123"
                mock_db_session.add.assert_called_once_with(mock_template)
                mock_db_session.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_create_template_validation_error(self, notification_service: NotificationService):
        """测试创建模板验证错误"""
        # 测试空名称
        with pytest.raises(ValidationError) as exc_info:
            await notification_service.create_template(
                name="",
                description="描述",
                channel=NotificationChannel.EMAIL,
                subject_template="主题",
                content_template="内容",
                variables=[]
            )
        assert "模板名称不能为空" in str(exc_info.value)
        
        # 测试空主题模板
        with pytest.raises(ValidationError) as exc_info:
            await notification_service.create_template(
                name="测试模板",
                description="描述",
                channel=NotificationChannel.EMAIL,
                subject_template="",
                content_template="内容",
                variables=[]
            )
        assert "主题模板不能为空" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_update_template_success(self, notification_service: NotificationService, 
                                         mock_db_session, mock_template):
        """测试更新模板成功"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=mock_template)
        mock_db_session.query.return_value = mock_query
        
        update_data = {
            "name": "更新的模板",
            "description": "更新的描述"
        }
        
        with patch.object(notification_service, 'get_db_session', return_value=mock_db_session):
            result = await notification_service.update_template("template_123", **update_data)
            
            assert result == mock_template
            assert mock_template.name == update_data["name"]
            assert mock_template.description == update_data["description"]
            mock_db_session.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_delete_template_success(self, notification_service: NotificationService, 
                                         mock_db_session, mock_template):
        """测试删除模板成功"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=mock_template)
        mock_db_session.query.return_value = mock_query
        mock_db_session.delete = MagicMock()
        
        with patch.object(notification_service, 'get_db_session', return_value=mock_db_session):
            result = await notification_service.delete_template("template_123")
            
            assert result is True
            mock_db_session.delete.assert_called_once_with(mock_template)
            mock_db_session.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_notification_stats_success(self, notification_service: NotificationService, mock_db_session):
        """测试获取通知统计成功"""
        mock_stats = {
            "total_notifications": 1000,
            "sent_notifications": 850,
            "failed_notifications": 100,
            "pending_notifications": 50,
            "success_rate": 0.85,
            "channel_stats": {
                "email": {"sent": 500, "failed": 50},
                "sms": {"sent": 200, "failed": 20},
                "push": {"sent": 150, "failed": 30}
            },
            "daily_stats": [
                {"date": "2024-01-01", "sent": 100, "failed": 10},
                {"date": "2024-01-02", "sent": 120, "failed": 8}
            ]
        }
        
        with patch.object(notification_service, 'get_db_session', return_value=mock_db_session):
            with patch.object(notification_service, '_calculate_notification_stats', 
                             return_value=mock_stats):
                result = await notification_service.get_notification_stats()
                
                assert result == mock_stats
    
    def test_render_template_success(self, notification_service: NotificationService, mock_template):
        """测试渲染模板成功"""
        template_data = {
            "user_name": "张三",
            "app_name": "MyApp",
            "activation_link": "https://example.com/activate/123"
        }
        
        result = notification_service._render_template(mock_template, template_data)
        
        assert "张三" in result["subject"]
        assert "MyApp" in result["subject"]
        assert "张三" in result["content"]
        assert "https://example.com/activate/123" in result["content"]
    
    def test_render_template_missing_variable(self, notification_service: NotificationService, mock_template):
        """测试渲染模板缺少变量"""
        template_data = {
            "user_name": "张三",
            # 缺少 app_name 和 activation_link
        }
        
        with pytest.raises(NotificationServiceError) as exc_info:
            notification_service._render_template(mock_template, template_data)
        
        assert "模板变量缺失" in str(exc_info.value)
    
    def test_validate_template_variables_success(self, notification_service: NotificationService):
        """测试验证模板变量成功"""
        variables = [
            {"name": "user_name", "type": "string", "required": True},
            {"name": "age", "type": "number", "required": False}
        ]
        
        template_data = {
            "user_name": "张三",
            "age": 25
        }
        
        # 应该不抛出异常
        notification_service._validate_template_variables(variables, template_data)
    
    def test_validate_template_variables_missing_required(self, notification_service: NotificationService):
        """测试验证模板变量缺少必需变量"""
        variables = [
            {"name": "user_name", "type": "string", "required": True},
            {"name": "email", "type": "email", "required": True}
        ]
        
        template_data = {
            "user_name": "张三"
            # 缺少 email
        }
        
        with pytest.raises(ValidationError) as exc_info:
            notification_service._validate_template_variables(variables, template_data)
        
        assert "必需的模板变量缺失" in str(exc_info.value)
    
    def test_validate_template_variables_invalid_type(self, notification_service: NotificationService):
        """测试验证模板变量类型无效"""
        variables = [
            {"name": "age", "type": "number", "required": True}
        ]
        
        template_data = {
            "age": "not_a_number"
        }
        
        with pytest.raises(ValidationError) as exc_info:
            notification_service._validate_template_variables(variables, template_data)
        
        assert "模板变量类型无效" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_send_email_notification_success(self, notification_service: NotificationService):
        """测试发送邮件通知成功"""
        notification_data = {
            "recipient": "user@example.com",
            "subject": "测试邮件",
            "content": "<html><body>测试内容</body></html>",
            "attachments": []
        }
        
        with patch.object(notification_service, '_get_email_client') as mock_get_client:
            mock_client = MagicMock()
            mock_client.send_email = AsyncMock(return_value=True)
            mock_get_client.return_value = mock_client
            
            result = await notification_service._send_email_notification(notification_data)
            
            assert result is True
            mock_client.send_email.assert_called_once_with(
                to=notification_data["recipient"],
                subject=notification_data["subject"],
                html_content=notification_data["content"],
                attachments=notification_data["attachments"]
            )
    
    @pytest.mark.asyncio
    async def test_send_sms_notification_success(self, notification_service: NotificationService):
        """测试发送短信通知成功"""
        notification_data = {
            "recipient": "+8613800138000",
            "content": "您的验证码是：123456"
        }
        
        with patch.object(notification_service, '_get_sms_client') as mock_get_client:
            mock_client = MagicMock()
            mock_client.send_sms = AsyncMock(return_value=True)
            mock_get_client.return_value = mock_client
            
            result = await notification_service._send_sms_notification(notification_data)
            
            assert result is True
            mock_client.send_sms.assert_called_once_with(
                to=notification_data["recipient"],
                message=notification_data["content"]
            )
    
    @pytest.mark.asyncio
    async def test_send_push_notification_success(self, notification_service: NotificationService):
        """测试发送推送通知成功"""
        notification_data = {
            "recipient": "device_token_123",
            "title": "新消息",
            "content": "您有一条新消息",
            "data": {"type": "message", "id": 123}
        }
        
        with patch.object(notification_service, '_get_push_client') as mock_get_client:
            mock_client = MagicMock()
            mock_client.send_push = AsyncMock(return_value=True)
            mock_get_client.return_value = mock_client
            
            result = await notification_service._send_push_notification(notification_data)
            
            assert result is True
            mock_client.send_push.assert_called_once_with(
                token=notification_data["recipient"],
                title=notification_data["title"],
                body=notification_data["content"],
                data=notification_data["data"]
            )
    
    @pytest.mark.asyncio
    async def test_rate_limiting_success(self, notification_service: NotificationService):
        """测试速率限制成功"""
        recipient = "user@example.com"
        channel = NotificationChannel.EMAIL
        
        with patch.object(notification_service, '_check_rate_limit', return_value=True):
            with patch.object(notification_service, '_update_rate_limit_counter'):
                result = await notification_service._check_and_update_rate_limit(recipient, channel)
                
                assert result is True
    
    @pytest.mark.asyncio
    async def test_rate_limiting_exceeded(self, notification_service: NotificationService):
        """测试速率限制超出"""
        recipient = "user@example.com"
        channel = NotificationChannel.EMAIL
        
        with patch.object(notification_service, '_check_rate_limit', return_value=False):
            with pytest.raises(NotificationServiceError) as exc_info:
                await notification_service._check_and_update_rate_limit(recipient, channel)
            
            assert "发送频率超出限制" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_notification_preferences_success(self, notification_service: NotificationService, 
                                                   mock_db_session):
        """测试通知偏好设置成功"""
        user_id = 123
        preferences = {
            "email_enabled": True,
            "sms_enabled": False,
            "push_enabled": True,
            "quiet_hours": {
                "start": "22:00",
                "end": "08:00"
            },
            "categories": {
                "marketing": False,
                "security": True,
                "system": True
            }
        }
        
        with patch.object(notification_service, 'get_db_session', return_value=mock_db_session):
            with patch.object(notification_service, '_save_user_preferences') as mock_save:
                result = await notification_service.update_user_preferences(user_id, preferences)
                
                assert result is True
                mock_save.assert_called_once_with(user_id, preferences)
    
    @pytest.mark.asyncio
    async def test_check_user_preferences_success(self, notification_service: NotificationService):
        """测试检查用户偏好成功"""
        user_id = 123
        channel = NotificationChannel.EMAIL
        category = "marketing"
        
        preferences = {
            "email_enabled": True,
            "categories": {
                "marketing": False
            }
        }
        
        with patch.object(notification_service, '_get_user_preferences', return_value=preferences):
            result = await notification_service._check_user_preferences(user_id, channel, category)
            
            # 邮件启用但营销类别禁用
            assert result is False
    
    @pytest.mark.asyncio
    async def test_quiet_hours_check_success(self, notification_service: NotificationService):
        """测试免打扰时间检查成功"""
        preferences = {
            "quiet_hours": {
                "start": "22:00",
                "end": "08:00"
            }
        }
        
        # 模拟当前时间为凌晨2点（在免打扰时间内）
        with patch('datetime.datetime') as mock_datetime:
            mock_datetime.now.return_value.time.return_value.strftime.return_value = "02:00"
            
            result = notification_service._is_in_quiet_hours(preferences)
            
            assert result is True
    
    @pytest.mark.asyncio
    async def test_notification_delivery_tracking_success(self, notification_service: NotificationService, 
                                                         mock_db_session, mock_notification):
        """测试通知投递跟踪成功"""
        delivery_info = {
            "provider_id": "msg_123456",
            "status": "delivered",
            "delivered_at": datetime.utcnow(),
            "attempts": 1,
            "error_code": None,
            "error_message": None
        }
        
        with patch.object(notification_service, 'get_db_session', return_value=mock_db_session):
            with patch.object(notification_service, 'get_notification', return_value=mock_notification):
                result = await notification_service.update_delivery_status(
                    notification_id="notification_123",
                    **delivery_info
                )
                
                assert result is True
                assert mock_notification.provider_id == delivery_info["provider_id"]
                assert mock_notification.status == NotificationStatus.SENT
                mock_db_session.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_webhook_delivery_status_success(self, notification_service: NotificationService):
        """测试Webhook投递状态成功"""
        webhook_data = {
            "notification_id": "notification_123",
            "status": "delivered",
            "timestamp": datetime.utcnow().isoformat(),
            "provider_id": "msg_123456"
        }
        
        with patch.object(notification_service, 'update_delivery_status') as mock_update:
            result = await notification_service.handle_delivery_webhook(webhook_data)
            
            assert result is True
            mock_update.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_health_check_success(self, notification_service: NotificationService, mock_db_session):
        """测试健康检查成功"""
        with patch.object(notification_service, 'get_db_session', return_value=mock_db_session):
            with patch.object(notification_service, '_check_notification_providers', return_value=True):
                result = await notification_service.health_check()
                
                assert result['status'] == 'healthy'
                assert result['service'] == 'notification_service'
                assert 'database_connection' in result
                assert 'notification_providers' in result
                assert 'timestamp' in result
    
    @pytest.mark.asyncio
    async def test_cleanup_success(self, notification_service: NotificationService):
        """测试清理资源成功"""
        with patch.object(notification_service, '_cleanup_old_notifications') as mock_cleanup:
            result = await notification_service.cleanup()
            
            assert result is True
            mock_cleanup.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_notification_analytics_success(self, notification_service: NotificationService, mock_db_session):
        """测试通知分析成功"""
        expected_analytics = {
            "delivery_rates": {
                "email": 0.95,
                "sms": 0.98,
                "push": 0.85
            },
            "response_times": {
                "email": 2.5,
                "sms": 1.2,
                "push": 0.8
            },
            "popular_templates": [
                {"template_id": "welcome", "usage_count": 1000},
                {"template_id": "reset_password", "usage_count": 500}
            ],
            "failure_reasons": {
                "invalid_recipient": 45,
                "rate_limit_exceeded": 20,
                "provider_error": 15
            }
        }
        
        with patch.object(notification_service, 'get_db_session', return_value=mock_db_session):
            with patch.object(notification_service, '_calculate_notification_analytics', 
                             return_value=expected_analytics):
                result = await notification_service.get_notification_analytics()
                
                assert result == expected_analytics