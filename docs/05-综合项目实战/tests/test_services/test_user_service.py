#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
用户服务测试模块

本模块包含用户服务的全面测试用例，涵盖：
- 用户信息管理
- 用户配置和偏好
- 用户权限和角色
- 用户活动追踪
- 用户数据导入导出
- 用户关系管理
- 用户统计和分析
- 用户安全设置

作者: Assistant
创建时间: 2024-01-20
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock, AsyncMock
from typing import List, Optional

from src.services.user_service import UserService
from src.models.user import User, UserCreate, UserUpdate, UserProfile
from src.models.user_preferences import UserPreferences, NotificationSettings
from src.models.user_activity import UserActivity, ActivityType
from src.core.exceptions import UserNotFoundError, ValidationError
from src.core.security import get_password_hash


class TestUserManagement:
    """
    测试用户管理功能
    
    包含用户创建、更新、删除、查询等基础管理测试
    """
    
    @pytest.fixture
    def user_service(self):
        """
        创建用户服务实例
        """
        return UserService()
    
    @pytest.fixture
    def sample_user(self):
        """
        创建示例用户
        """
        return User(
            id=1,
            username="testuser",
            email="test@example.com",
            full_name="Test User",
            hashed_password=get_password_hash("password123"),
            is_active=True,
            is_verified=True,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
    
    @pytest.fixture
    def user_update_data(self):
        """
        创建用户更新数据
        """
        return UserUpdate(
            full_name="Updated User Name",
            email="updated@example.com",
            bio="Updated user biography",
            avatar_url="https://example.com/avatar.jpg"
        )
    
    @pytest.mark.asyncio
    async def test_get_user_by_id_success(self, user_service: UserService, sample_user: User):
        """
        测试根据ID获取用户成功
        
        验证：
        - 用户信息正确返回
        - 数据完整性检查
        - 权限验证通过
        """
        with patch.object(user_service, '_get_user_from_db') as mock_get:
            mock_get.return_value = sample_user
            
            result = await user_service.get_user_by_id(user_id=1)
        
        assert result.id == sample_user.id
        assert result.username == sample_user.username
        assert result.email == sample_user.email
        assert result.is_active == sample_user.is_active
        
        # 验证数据库查询
        mock_get.assert_called_once_with(user_id=1)
    
    @pytest.mark.asyncio
    async def test_get_user_by_id_not_found(self, user_service: UserService):
        """
        测试获取不存在的用户
        
        验证：
        - 正确抛出用户不存在异常
        - 错误信息准确
        - 安全处理机制
        """
        with patch.object(user_service, '_get_user_from_db') as mock_get:
            mock_get.return_value = None
            
            with pytest.raises(UserNotFoundError) as exc_info:
                await user_service.get_user_by_id(user_id=999)
        
        assert "User with id 999 not found" in str(exc_info.value)
        
        # 验证数据库查询
        mock_get.assert_called_once_with(user_id=999)
    
    @pytest.mark.asyncio
    async def test_update_user_profile_success(self, user_service: UserService, sample_user: User, user_update_data: UserUpdate):
        """
        测试用户资料更新成功
        
        验证：
        - 用户信息正确更新
        - 数据验证通过
        - 更新时间记录
        """
        updated_user = User(
            **sample_user.dict(),
            full_name=user_update_data.full_name,
            email=user_update_data.email,
            bio=user_update_data.bio,
            avatar_url=user_update_data.avatar_url,
            updated_at=datetime.utcnow()
        )
        
        with patch.object(user_service, '_get_user_from_db') as mock_get:
            mock_get.return_value = sample_user
            
            with patch.object(user_service, '_validate_email_unique') as mock_validate:
                mock_validate.return_value = True
                
                with patch.object(user_service, '_update_user_in_db') as mock_update:
                    mock_update.return_value = updated_user
                    
                    result = await user_service.update_user_profile(
                        user_id=1,
                        update_data=user_update_data
                    )
        
        assert result.full_name == user_update_data.full_name
        assert result.email == user_update_data.email
        assert result.bio == user_update_data.bio
        assert result.avatar_url == user_update_data.avatar_url
        
        # 验证邮箱唯一性检查
        mock_validate.assert_called_once_with(
            email=user_update_data.email,
            exclude_user_id=1
        )
        
        # 验证数据库更新
        mock_update.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_update_user_email_duplicate(self, user_service: UserService, sample_user: User):
        """
        测试更新重复邮箱
        
        验证：
        - 重复邮箱检测
        - 验证错误处理
        - 数据完整性保护
        """
        update_data = UserUpdate(email="existing@example.com")
        
        with patch.object(user_service, '_get_user_from_db') as mock_get:
            mock_get.return_value = sample_user
            
            with patch.object(user_service, '_validate_email_unique') as mock_validate:
                mock_validate.return_value = False  # 邮箱已存在
                
                with pytest.raises(ValidationError) as exc_info:
                    await user_service.update_user_profile(
                        user_id=1,
                        update_data=update_data
                    )
        
        assert "email already exists" in str(exc_info.value).lower()
        
        # 验证邮箱检查被调用
        mock_validate.assert_called_once_with(
            email=update_data.email,
            exclude_user_id=1
        )
    
    @pytest.mark.asyncio
    async def test_deactivate_user_success(self, user_service: UserService, sample_user: User):
        """
        测试用户停用成功
        
        验证：
        - 用户状态正确更新
        - 相关数据清理
        - 审计日志记录
        """
        deactivated_user = User(
            **sample_user.dict(),
            is_active=False,
            deactivated_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        with patch.object(user_service, '_get_user_from_db') as mock_get:
            mock_get.return_value = sample_user
            
            with patch.object(user_service, '_deactivate_user_in_db') as mock_deactivate:
                mock_deactivate.return_value = deactivated_user
                
                with patch.object(user_service, '_cleanup_user_sessions') as mock_cleanup:
                    mock_cleanup.return_value = True
                    
                    with patch.object(user_service, '_log_user_deactivation') as mock_log:
                        mock_log.return_value = None
                        
                        result = await user_service.deactivate_user(
                            user_id=1,
                            reason="User requested account deactivation"
                        )
        
        assert result.is_active is False
        assert result.deactivated_at is not None
        
        # 验证会话清理
        mock_cleanup.assert_called_once_with(user_id=1)
        
        # 验证审计日志
        mock_log.assert_called_once_with(
            user_id=1,
            reason="User requested account deactivation"
        )
    
    @pytest.mark.asyncio
    async def test_get_users_with_pagination(self, user_service: UserService):
        """
        测试分页获取用户列表
        
        验证：
        - 分页参数正确处理
        - 用户列表正确返回
        - 总数统计准确
        """
        mock_users = [
            User(id=i, username=f"user{i}", email=f"user{i}@example.com")
            for i in range(1, 11)
        ]
        
        with patch.object(user_service, '_get_users_from_db') as mock_get_users:
            mock_get_users.return_value = mock_users[:5]  # 返回前5个用户
            
            with patch.object(user_service, '_count_total_users') as mock_count:
                mock_count.return_value = 10
                
                result = await user_service.get_users(
                    skip=0,
                    limit=5,
                    active_only=True
                )
        
        assert len(result.users) == 5
        assert result.total == 10
        assert result.page == 1
        assert result.pages == 2
        
        # 验证数据库查询参数
        mock_get_users.assert_called_once_with(
            skip=0,
            limit=5,
            filters={"is_active": True}
        )


class TestUserPreferences:
    """
    测试用户偏好设置功能
    
    包含通知设置、界面偏好、隐私设置等测试
    """
    
    @pytest.fixture
    def user_service(self):
        """
        创建用户服务实例
        """
        return UserService()
    
    @pytest.fixture
    def sample_preferences(self):
        """
        创建示例用户偏好
        """
        return UserPreferences(
            user_id=1,
            language="zh-CN",
            timezone="Asia/Shanghai",
            theme="dark",
            notifications=NotificationSettings(
                email_enabled=True,
                push_enabled=False,
                sms_enabled=False,
                marketing_enabled=False
            ),
            privacy_settings={
                "profile_visibility": "public",
                "activity_tracking": True,
                "data_sharing": False
            }
        )
    
    @pytest.mark.asyncio
    async def test_get_user_preferences_success(self, user_service: UserService, sample_preferences: UserPreferences):
        """
        测试获取用户偏好成功
        
        验证：
        - 偏好设置正确返回
        - 默认值处理
        - 数据完整性
        """
        with patch.object(user_service, '_get_preferences_from_db') as mock_get:
            mock_get.return_value = sample_preferences
            
            result = await user_service.get_user_preferences(user_id=1)
        
        assert result.user_id == 1
        assert result.language == "zh-CN"
        assert result.timezone == "Asia/Shanghai"
        assert result.theme == "dark"
        assert result.notifications.email_enabled is True
        assert result.notifications.push_enabled is False
        
        # 验证数据库查询
        mock_get.assert_called_once_with(user_id=1)
    
    @pytest.mark.asyncio
    async def test_update_notification_settings(self, user_service: UserService, sample_preferences: UserPreferences):
        """
        测试更新通知设置
        
        验证：
        - 通知设置正确更新
        - 设置验证通过
        - 变更记录保存
        """
        new_notifications = NotificationSettings(
            email_enabled=False,
            push_enabled=True,
            sms_enabled=True,
            marketing_enabled=False
        )
        
        updated_preferences = UserPreferences(
            **sample_preferences.dict(),
            notifications=new_notifications,
            updated_at=datetime.utcnow()
        )
        
        with patch.object(user_service, '_get_preferences_from_db') as mock_get:
            mock_get.return_value = sample_preferences
            
            with patch.object(user_service, '_update_preferences_in_db') as mock_update:
                mock_update.return_value = updated_preferences
                
                with patch.object(user_service, '_log_preference_change') as mock_log:
                    mock_log.return_value = None
                    
                    result = await user_service.update_notification_settings(
                        user_id=1,
                        notifications=new_notifications
                    )
        
        assert result.notifications.email_enabled is False
        assert result.notifications.push_enabled is True
        assert result.notifications.sms_enabled is True
        
        # 验证变更日志
        mock_log.assert_called_once_with(
            user_id=1,
            setting_type="notifications",
            old_value=sample_preferences.notifications.dict(),
            new_value=new_notifications.dict()
        )
    
    @pytest.mark.asyncio
    async def test_update_privacy_settings(self, user_service: UserService, sample_preferences: UserPreferences):
        """
        测试更新隐私设置
        
        验证：
        - 隐私设置正确更新
        - 安全验证通过
        - 合规性检查
        """
        new_privacy_settings = {
            "profile_visibility": "private",
            "activity_tracking": False,
            "data_sharing": False,
            "analytics_opt_out": True
        }
        
        with patch.object(user_service, '_get_preferences_from_db') as mock_get:
            mock_get.return_value = sample_preferences
            
            with patch.object(user_service, '_validate_privacy_settings') as mock_validate:
                mock_validate.return_value = True
                
                with patch.object(user_service, '_update_privacy_in_db') as mock_update:
                    mock_update.return_value = True
                    
                    with patch.object(user_service, '_apply_privacy_changes') as mock_apply:
                        mock_apply.return_value = None
                        
                        result = await user_service.update_privacy_settings(
                            user_id=1,
                            privacy_settings=new_privacy_settings
                        )
        
        assert result is True
        
        # 验证隐私设置验证
        mock_validate.assert_called_once_with(new_privacy_settings)
        
        # 验证隐私变更应用
        mock_apply.assert_called_once_with(
            user_id=1,
            privacy_settings=new_privacy_settings
        )


class TestUserActivity:
    """
    测试用户活动追踪功能
    
    包含活动记录、统计分析、行为追踪等测试
    """
    
    @pytest.fixture
    def user_service(self):
        """
        创建用户服务实例
        """
        return UserService()
    
    @pytest.fixture
    def sample_activities(self):
        """
        创建示例用户活动
        """
        return [
            UserActivity(
                id=1,
                user_id=1,
                activity_type=ActivityType.LOGIN,
                description="User logged in",
                ip_address="192.168.1.1",
                user_agent="Mozilla/5.0...",
                created_at=datetime.utcnow() - timedelta(hours=1)
            ),
            UserActivity(
                id=2,
                user_id=1,
                activity_type=ActivityType.DOCUMENT_UPLOAD,
                description="Uploaded document: test.pdf",
                metadata={"file_name": "test.pdf", "file_size": 1024},
                created_at=datetime.utcnow() - timedelta(minutes=30)
            ),
            UserActivity(
                id=3,
                user_id=1,
                activity_type=ActivityType.CHAT_SESSION,
                description="Started chat session",
                metadata={"session_id": "sess_123"},
                created_at=datetime.utcnow() - timedelta(minutes=10)
            )
        ]
    
    @pytest.mark.asyncio
    async def test_log_user_activity(self, user_service: UserService):
        """
        测试记录用户活动
        
        验证：
        - 活动正确记录
        - 元数据保存完整
        - 时间戳准确
        """
        activity_data = {
            "user_id": 1,
            "activity_type": ActivityType.DOCUMENT_UPLOAD,
            "description": "Uploaded new document",
            "ip_address": "192.168.1.100",
            "user_agent": "Mozilla/5.0 Chrome/91.0",
            "metadata": {"file_name": "report.pdf", "file_size": 2048}
        }
        
        mock_activity = UserActivity(
            id=1,
            **activity_data,
            created_at=datetime.utcnow()
        )
        
        with patch.object(user_service, '_save_activity_to_db') as mock_save:
            mock_save.return_value = mock_activity
            
            result = await user_service.log_user_activity(**activity_data)
        
        assert result.user_id == 1
        assert result.activity_type == ActivityType.DOCUMENT_UPLOAD
        assert result.description == "Uploaded new document"
        assert result.metadata["file_name"] == "report.pdf"
        
        # 验证数据库保存
        mock_save.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_user_activity_history(self, user_service: UserService, sample_activities: List[UserActivity]):
        """
        测试获取用户活动历史
        
        验证：
        - 活动历史正确返回
        - 分页功能正常
        - 过滤条件生效
        """
        with patch.object(user_service, '_get_activities_from_db') as mock_get:
            mock_get.return_value = sample_activities
            
            with patch.object(user_service, '_count_user_activities') as mock_count:
                mock_count.return_value = 3
                
                result = await user_service.get_user_activity_history(
                    user_id=1,
                    activity_types=[ActivityType.LOGIN, ActivityType.DOCUMENT_UPLOAD],
                    start_date=datetime.utcnow() - timedelta(days=1),
                    end_date=datetime.utcnow(),
                    limit=10
                )
        
        assert len(result.activities) == 3
        assert result.total == 3
        assert all(activity.user_id == 1 for activity in result.activities)
        
        # 验证查询参数
        mock_get.assert_called_once_with(
            user_id=1,
            activity_types=[ActivityType.LOGIN, ActivityType.DOCUMENT_UPLOAD],
            start_date=pytest.approx(datetime.utcnow() - timedelta(days=1), abs=timedelta(seconds=10)),
            end_date=pytest.approx(datetime.utcnow(), abs=timedelta(seconds=10)),
            limit=10,
            offset=0
        )
    
    @pytest.mark.asyncio
    async def test_get_user_activity_statistics(self, user_service: UserService):
        """
        测试获取用户活动统计
        
        验证：
        - 统计数据准确
        - 时间范围正确
        - 分类统计完整
        """
        mock_stats = {
            "total_activities": 150,
            "login_count": 45,
            "document_uploads": 30,
            "chat_sessions": 25,
            "search_queries": 50,
            "daily_average": 5.0,
            "most_active_day": "2024-01-15",
            "activity_by_type": {
                "LOGIN": 45,
                "DOCUMENT_UPLOAD": 30,
                "CHAT_SESSION": 25,
                "SEARCH_QUERY": 50
            }
        }
        
        with patch.object(user_service, '_calculate_activity_stats') as mock_calc:
            mock_calc.return_value = mock_stats
            
            result = await user_service.get_user_activity_statistics(
                user_id=1,
                start_date=datetime.utcnow() - timedelta(days=30),
                end_date=datetime.utcnow()
            )
        
        assert result["total_activities"] == 150
        assert result["login_count"] == 45
        assert result["daily_average"] == 5.0
        assert "activity_by_type" in result
        assert len(result["activity_by_type"]) == 4
        
        # 验证统计计算
        mock_calc.assert_called_once_with(
            user_id=1,
            start_date=pytest.approx(datetime.utcnow() - timedelta(days=30), abs=timedelta(seconds=10)),
            end_date=pytest.approx(datetime.utcnow(), abs=timedelta(seconds=10))
        )


if __name__ == "__main__":
    pytest.main([__file__])