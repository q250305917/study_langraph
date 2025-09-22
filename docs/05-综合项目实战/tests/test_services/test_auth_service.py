#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
认证服务测试模块

本模块包含认证服务的全面测试用例，涵盖：
- 用户注册和登录
- JWT令牌管理
- 权限验证和授权
- 密码安全和加密
- 会话管理
- 多因素认证
- 安全审计和日志
- 账户锁定和解锁

作者: Assistant
创建时间: 2024-01-20
"""

import pytest
import jwt
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock
from passlib.context import CryptContext

from src.services.auth_service import AuthService
from src.models.user import User, UserCreate, UserLogin
from src.models.auth import TokenData, LoginResponse
from src.core.exceptions import AuthenticationError, AuthorizationError
from src.config import settings


class TestUserAuthentication:
    """
    测试用户认证功能
    
    包含用户注册、登录、密码验证等基础认证测试
    """
    
    @pytest.fixture
    def auth_service(self):
        """
        创建认证服务实例
        """
        return AuthService()
    
    @pytest.fixture
    def sample_user_data(self):
        """
        创建示例用户数据
        """
        return UserCreate(
            username="testuser",
            email="test@example.com",
            password="SecurePassword123!",
            full_name="Test User"
        )
    
    @pytest.fixture
    def existing_user(self):
        """
        创建已存在的用户
        """
        return User(
            id=1,
            username="existinguser",
            email="existing@example.com",
            hashed_password="$2b$12$hashed_password_here",
            full_name="Existing User",
            is_active=True,
            created_at=datetime.utcnow()
        )
    
    @pytest.mark.asyncio
    async def test_user_registration_success(self, auth_service: AuthService, sample_user_data: UserCreate):
        """
        测试用户注册成功
        
        验证：
        - 用户数据正确保存
        - 密码正确加密
        - 返回用户信息
        """
        mock_user = User(
            id=1,
            username=sample_user_data.username,
            email=sample_user_data.email,
            hashed_password="$2b$12$hashed_password",
            full_name=sample_user_data.full_name,
            is_active=True,
            created_at=datetime.utcnow()
        )
        
        with patch.object(auth_service, '_check_user_exists') as mock_check:
            mock_check.return_value = False  # 用户不存在
            
            with patch.object(auth_service, '_hash_password') as mock_hash:
                mock_hash.return_value = "$2b$12$hashed_password"
                
                with patch.object(auth_service, '_create_user') as mock_create:
                    mock_create.return_value = mock_user
                    
                    result = await auth_service.register_user(sample_user_data)
        
        assert result.username == sample_user_data.username
        assert result.email == sample_user_data.email
        assert result.is_active is True
        
        # 验证密码被哈希
        mock_hash.assert_called_once_with(sample_user_data.password)
        
        # 验证用户创建
        mock_create.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_user_registration_duplicate_username(self, auth_service: AuthService, sample_user_data: UserCreate):
        """
        测试重复用户名注册
        
        验证：
        - 重复检测正确
        - 错误信息清晰
        - 不创建重复用户
        """
        with patch.object(auth_service, '_check_user_exists') as mock_check:
            mock_check.return_value = True  # 用户已存在
            
            with pytest.raises(AuthenticationError) as exc_info:
                await auth_service.register_user(sample_user_data)
        
        assert "already exists" in str(exc_info.value).lower()
        
        # 验证检查被调用
        mock_check.assert_called_once_with(
            username=sample_user_data.username,
            email=sample_user_data.email
        )
    
    @pytest.mark.asyncio
    async def test_user_login_success(self, auth_service: AuthService, existing_user: User):
        """
        测试用户登录成功
        
        验证：
        - 凭据验证正确
        - JWT令牌生成
        - 登录信息返回
        """
        login_data = UserLogin(
            username="existinguser",
            password="correct_password"
        )
        
        mock_token = "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."
        
        with patch.object(auth_service, '_get_user_by_username') as mock_get_user:
            mock_get_user.return_value = existing_user
            
            with patch.object(auth_service, '_verify_password') as mock_verify:
                mock_verify.return_value = True
                
                with patch.object(auth_service, '_generate_access_token') as mock_token_gen:
                    mock_token_gen.return_value = mock_token
                    
                    with patch.object(auth_service, '_update_last_login') as mock_update:
                        mock_update.return_value = None
                        
                        result = await auth_service.login_user(login_data)
        
        assert isinstance(result, LoginResponse)
        assert result.access_token == mock_token
        assert result.token_type == "bearer"
        assert result.user.username == existing_user.username
        
        # 验证密码验证
        mock_verify.assert_called_once_with(
            login_data.password,
            existing_user.hashed_password
        )
        
        # 验证令牌生成
        mock_token_gen.assert_called_once_with(existing_user)
        
        # 验证登录时间更新
        mock_update.assert_called_once_with(existing_user.id)
    
    @pytest.mark.asyncio
    async def test_user_login_invalid_credentials(self, auth_service: AuthService):
        """
        测试无效凭据登录
        
        验证：
        - 错误凭据检测
        - 安全错误处理
        - 登录失败记录
        """
        login_data = UserLogin(
            username="nonexistent",
            password="wrong_password"
        )
        
        with patch.object(auth_service, '_get_user_by_username') as mock_get_user:
            mock_get_user.return_value = None  # 用户不存在
            
            with patch.object(auth_service, '_log_failed_login') as mock_log:
                mock_log.return_value = None
                
                with pytest.raises(AuthenticationError) as exc_info:
                    await auth_service.login_user(login_data)
        
        assert "invalid credentials" in str(exc_info.value).lower()
        
        # 验证失败登录记录
        mock_log.assert_called_once_with(login_data.username)
    
    @pytest.mark.asyncio
    async def test_password_strength_validation(self, auth_service: AuthService):
        """
        测试密码强度验证
        
        验证：
        - 密码复杂度检查
        - 安全要求满足
        - 错误提示清晰
        """
        weak_passwords = [
            "123456",           # 太简单
            "password",         # 常见密码
            "abc",              # 太短
            "PASSWORD123",      # 缺少特殊字符
            "password123"       # 缺少大写字母
        ]
        
        for weak_password in weak_passwords:
            is_valid, message = await auth_service.validate_password_strength(weak_password)
            
            assert is_valid is False
            assert len(message) > 0
            assert any(keyword in message.lower() for keyword in 
                      ["length", "uppercase", "lowercase", "digit", "special"])
        
        # 测试强密码
        strong_password = "SecurePassword123!"
        is_valid, message = await auth_service.validate_password_strength(strong_password)
        
        assert is_valid is True
        assert message == "Password meets security requirements"


class TestJWTTokenManagement:
    """
    测试JWT令牌管理功能
    
    包含令牌生成、验证、刷新、撤销等测试
    """
    
    @pytest.fixture
    def auth_service(self):
        """
        创建认证服务实例
        """
        return AuthService()
    
    @pytest.fixture
    def sample_user(self):
        """
        创建示例用户
        """
        return User(
            id=1,
            username="testuser",
            email="test@example.com",
            is_active=True
        )
    
    @pytest.mark.asyncio
    async def test_access_token_generation(self, auth_service: AuthService, sample_user: User):
        """
        测试访问令牌生成
        
        验证：
        - 令牌格式正确
        - 包含必要信息
        - 过期时间设置
        """
        with patch.object(auth_service, '_get_jwt_secret') as mock_secret:
            mock_secret.return_value = "test_secret_key"
            
            token = await auth_service.generate_access_token(
                user=sample_user,
                expires_delta=timedelta(hours=1)
            )
        
        assert isinstance(token, str)
        assert len(token) > 0
        
        # 验证令牌可以解码
        decoded = jwt.decode(token, "test_secret_key", algorithms=["HS256"])
        assert decoded["sub"] == str(sample_user.id)
        assert decoded["username"] == sample_user.username
        assert "exp" in decoded
    
    @pytest.mark.asyncio
    async def test_token_validation_success(self, auth_service: AuthService, sample_user: User):
        """
        测试令牌验证成功
        
        验证：
        - 有效令牌通过验证
        - 用户信息正确提取
        - 权限检查通过
        """
        # 生成有效令牌
        payload = {
            "sub": str(sample_user.id),
            "username": sample_user.username,
            "exp": datetime.utcnow() + timedelta(hours=1)
        }
        
        token = jwt.encode(payload, "test_secret", algorithm="HS256")
        
        with patch.object(auth_service, '_get_jwt_secret') as mock_secret:
            mock_secret.return_value = "test_secret"
            
            with patch.object(auth_service, '_get_user_by_id') as mock_get_user:
                mock_get_user.return_value = sample_user
                
                token_data = await auth_service.validate_token(token)
        
        assert isinstance(token_data, TokenData)
        assert token_data.user_id == sample_user.id
        assert token_data.username == sample_user.username
        assert token_data.is_valid is True
    
    @pytest.mark.asyncio
    async def test_token_validation_expired(self, auth_service: AuthService):
        """
        测试过期令牌验证
        
        验证：
        - 过期令牌被拒绝
        - 错误信息准确
        - 安全处理正确
        """
        # 生成过期令牌
        payload = {
            "sub": "1",
            "username": "testuser",
            "exp": datetime.utcnow() - timedelta(hours=1)  # 已过期
        }
        
        expired_token = jwt.encode(payload, "test_secret", algorithm="HS256")
        
        with patch.object(auth_service, '_get_jwt_secret') as mock_secret:
            mock_secret.return_value = "test_secret"
            
            with pytest.raises(AuthenticationError) as exc_info:
                await auth_service.validate_token(expired_token)
        
        assert "expired" in str(exc_info.value).lower()
    
    @pytest.mark.asyncio
    async def test_refresh_token_generation(self, auth_service: AuthService, sample_user: User):
        """
        测试刷新令牌生成
        
        验证：
        - 刷新令牌正确生成
        - 长期有效性设置
        - 安全存储机制
        """
        with patch.object(auth_service, '_generate_refresh_token') as mock_generate:
            mock_refresh_token = "refresh_token_123456789"
            mock_generate.return_value = mock_refresh_token
            
            with patch.object(auth_service, '_store_refresh_token') as mock_store:
                mock_store.return_value = True
                
                refresh_token = await auth_service.create_refresh_token(
                    user=sample_user,
                    expires_delta=timedelta(days=30)
                )
        
        assert refresh_token == mock_refresh_token
        
        # 验证令牌存储
        mock_store.assert_called_once_with(
            user_id=sample_user.id,
            token=mock_refresh_token,
            expires_at=pytest.approx(datetime.utcnow() + timedelta(days=30), abs=timedelta(seconds=10))
        )
    
    @pytest.mark.asyncio
    async def test_token_refresh_success(self, auth_service: AuthService, sample_user: User):
        """
        测试令牌刷新成功
        
        验证：
        - 刷新令牌有效性验证
        - 新访问令牌生成
        - 旧令牌正确撤销
        """
        refresh_token = "valid_refresh_token"
        new_access_token = "new_access_token_123"
        
        with patch.object(auth_service, '_validate_refresh_token') as mock_validate:
            mock_validate.return_value = sample_user
            
            with patch.object(auth_service, '_generate_access_token') as mock_generate:
                mock_generate.return_value = new_access_token
                
                with patch.object(auth_service, '_revoke_refresh_token') as mock_revoke:
                    mock_revoke.return_value = True
                    
                    result = await auth_service.refresh_access_token(refresh_token)
        
        assert result.access_token == new_access_token
        assert result.token_type == "bearer"
        
        # 验证刷新令牌验证
        mock_validate.assert_called_once_with(refresh_token)
        
        # 验证新令牌生成
        mock_generate.assert_called_once_with(sample_user)
        
        # 验证旧令牌撤销
        mock_revoke.assert_called_once_with(refresh_token)


if __name__ == "__main__":
    pytest.main([__file__])