#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
用户认证API测试模块

测试用户注册、登录、令牌验证等认证相关功能，包括：
- 用户注册测试
- 用户登录测试
- 令牌验证测试
- 密码重置测试
- 权限验证测试

作者: Assistant
创建时间: 2024-01-20
"""

import pytest
from fastapi import status
from httpx import AsyncClient
from sqlalchemy.orm import Session

from src.models.user import User
from src.core.security import verify_password, decode_access_token


class TestAuthAPI:
    """认证API测试类"""
    
    @pytest.mark.asyncio
    async def test_register_success(self, async_client: AsyncClient):
        """测试用户注册成功"""
        user_data = {
            "username": "newuser",
            "email": "newuser@example.com",
            "password": "newpassword123",
            "full_name": "New User"
        }
        
        response = await async_client.post("/api/v1/auth/register", json=user_data)
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["username"] == user_data["username"]
        assert data["email"] == user_data["email"]
        assert data["full_name"] == user_data["full_name"]
        assert "id" in data
        assert "password" not in data
        assert "hashed_password" not in data
    
    @pytest.mark.asyncio
    async def test_register_duplicate_username(self, async_client: AsyncClient, test_user: User):
        """测试注册重复用户名"""
        user_data = {
            "username": test_user.username,
            "email": "different@example.com",
            "password": "password123",
            "full_name": "Different User"
        }
        
        response = await async_client.post("/api/v1/auth/register", json=user_data)
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        data = response.json()
        assert "用户名已存在" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_register_duplicate_email(self, async_client: AsyncClient, test_user: User):
        """测试注册重复邮箱"""
        user_data = {
            "username": "differentuser",
            "email": test_user.email,
            "password": "password123",
            "full_name": "Different User"
        }
        
        response = await async_client.post("/api/v1/auth/register", json=user_data)
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        data = response.json()
        assert "邮箱已存在" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_register_invalid_data(self, async_client: AsyncClient):
        """测试注册无效数据"""
        # 测试缺少必填字段
        user_data = {
            "username": "newuser",
            "email": "invalid-email",  # 无效邮箱格式
            "password": "123",  # 密码太短
        }
        
        response = await async_client.post("/api/v1/auth/register", json=user_data)
        
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    @pytest.mark.asyncio
    async def test_login_success(self, async_client: AsyncClient, test_user: User, test_user_data: dict):
        """测试用户登录成功"""
        login_data = {
            "username": test_user_data["username"],
            "password": test_user_data["password"]
        }
        
        response = await async_client.post("/api/v1/auth/login", data=login_data)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        assert "expires_in" in data
        
        # 验证令牌有效性
        payload = decode_access_token(data["access_token"])
        assert payload["sub"] == str(test_user.id)
    
    @pytest.mark.asyncio
    async def test_login_with_email(self, async_client: AsyncClient, test_user: User, test_user_data: dict):
        """测试使用邮箱登录"""
        login_data = {
            "username": test_user_data["email"],  # 使用邮箱作为用户名
            "password": test_user_data["password"]
        }
        
        response = await async_client.post("/api/v1/auth/login", data=login_data)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "access_token" in data
    
    @pytest.mark.asyncio
    async def test_login_invalid_credentials(self, async_client: AsyncClient, test_user: User):
        """测试登录无效凭据"""
        login_data = {
            "username": test_user.username,
            "password": "wrongpassword"
        }
        
        response = await async_client.post("/api/v1/auth/login", data=login_data)
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        data = response.json()
        assert "用户名或密码错误" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_login_inactive_user(self, async_client: AsyncClient, db_session: Session):
        """测试登录非活跃用户"""
        # 创建非活跃用户
        inactive_user = User(
            username="inactiveuser",
            email="inactive@example.com",
            hashed_password="hashedpassword",
            is_active=False
        )
        db_session.add(inactive_user)
        db_session.commit()
        
        login_data = {
            "username": "inactiveuser",
            "password": "password"
        }
        
        response = await async_client.post("/api/v1/auth/login", data=login_data)
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        data = response.json()
        assert "账户已被禁用" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_refresh_token_success(self, async_client: AsyncClient, test_user: User, test_user_data: dict):
        """测试刷新令牌成功"""
        # 先登录获取刷新令牌
        login_data = {
            "username": test_user_data["username"],
            "password": test_user_data["password"]
        }
        
        login_response = await async_client.post("/api/v1/auth/login", data=login_data)
        login_result = login_response.json()
        refresh_token = login_result["refresh_token"]
        
        # 使用刷新令牌获取新的访问令牌
        refresh_data = {"refresh_token": refresh_token}
        response = await async_client.post("/api/v1/auth/refresh", json=refresh_data)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        
        # 新令牌应该不同于原令牌
        assert data["access_token"] != login_result["access_token"]
    
    @pytest.mark.asyncio
    async def test_refresh_token_invalid(self, async_client: AsyncClient):
        """测试无效刷新令牌"""
        refresh_data = {"refresh_token": "invalid_refresh_token"}
        response = await async_client.post("/api/v1/auth/refresh", json=refresh_data)
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        data = response.json()
        assert "无效的刷新令牌" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_logout_success(self, async_client: AsyncClient, auth_headers: dict):
        """测试用户登出成功"""
        response = await async_client.post("/api/v1/auth/logout", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["message"] == "登出成功"
    
    @pytest.mark.asyncio
    async def test_logout_without_auth(self, async_client: AsyncClient):
        """测试未认证用户登出"""
        response = await async_client.post("/api/v1/auth/logout")
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    @pytest.mark.asyncio
    async def test_password_reset_request_success(self, async_client: AsyncClient, test_user: User):
        """测试密码重置请求成功"""
        reset_data = {"email": test_user.email}
        response = await async_client.post("/api/v1/auth/password-reset-request", json=reset_data)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "密码重置邮件已发送" in data["message"]
    
    @pytest.mark.asyncio
    async def test_password_reset_request_nonexistent_email(self, async_client: AsyncClient):
        """测试不存在邮箱的密码重置请求"""
        reset_data = {"email": "nonexistent@example.com"}
        response = await async_client.post("/api/v1/auth/password-reset-request", json=reset_data)
        
        # 为了安全，即使邮箱不存在也返回成功
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "密码重置邮件已发送" in data["message"]
    
    @pytest.mark.asyncio
    async def test_password_reset_success(self, async_client: AsyncClient, test_user: User, db_session: Session):
        """测试密码重置成功"""
        # 模拟生成重置令牌（实际应用中由密码重置请求生成）
        from src.core.security import create_password_reset_token
        reset_token = create_password_reset_token(test_user.email)
        
        new_password = "newpassword123"
        reset_data = {
            "token": reset_token,
            "new_password": new_password
        }
        
        response = await async_client.post("/api/v1/auth/password-reset", json=reset_data)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "密码重置成功" in data["message"]
        
        # 验证密码已更改
        db_session.refresh(test_user)
        assert verify_password(new_password, test_user.hashed_password)
    
    @pytest.mark.asyncio
    async def test_password_reset_invalid_token(self, async_client: AsyncClient):
        """测试无效重置令牌"""
        reset_data = {
            "token": "invalid_reset_token",
            "new_password": "newpassword123"
        }
        
        response = await async_client.post("/api/v1/auth/password-reset", json=reset_data)
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        data = response.json()
        assert "无效或过期的重置令牌" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_get_current_user(self, async_client: AsyncClient, auth_headers: dict, test_user: User):
        """测试获取当前用户信息"""
        response = await async_client.get("/api/v1/auth/me", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == str(test_user.id)
        assert data["username"] == test_user.username
        assert data["email"] == test_user.email
        assert data["full_name"] == test_user.full_name
        assert "password" not in data
        assert "hashed_password" not in data
    
    @pytest.mark.asyncio
    async def test_get_current_user_without_auth(self, async_client: AsyncClient):
        """测试未认证获取当前用户"""
        response = await async_client.get("/api/v1/auth/me")
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    @pytest.mark.asyncio
    async def test_change_password_success(self, async_client: AsyncClient, auth_headers: dict, 
                                         test_user: User, test_user_data: dict, db_session: Session):
        """测试修改密码成功"""
        new_password = "newpassword456"
        change_data = {
            "current_password": test_user_data["password"],
            "new_password": new_password
        }
        
        response = await async_client.post("/api/v1/auth/change-password", 
                                          json=change_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "密码修改成功" in data["message"]
        
        # 验证密码已更改
        db_session.refresh(test_user)
        assert verify_password(new_password, test_user.hashed_password)
    
    @pytest.mark.asyncio
    async def test_change_password_wrong_current(self, async_client: AsyncClient, auth_headers: dict):
        """测试修改密码时当前密码错误"""
        change_data = {
            "current_password": "wrongpassword",
            "new_password": "newpassword456"
        }
        
        response = await async_client.post("/api/v1/auth/change-password", 
                                          json=change_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        data = response.json()
        assert "当前密码错误" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_change_password_without_auth(self, async_client: AsyncClient):
        """测试未认证修改密码"""
        change_data = {
            "current_password": "password",
            "new_password": "newpassword"
        }
        
        response = await async_client.post("/api/v1/auth/change-password", json=change_data)
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.integration
class TestAuthIntegration:
    """认证集成测试类"""
    
    @pytest.mark.asyncio
    async def test_full_auth_flow(self, async_client: AsyncClient):
        """测试完整认证流程"""
        # 1. 注册用户
        user_data = {
            "username": "flowuser",
            "email": "flowuser@example.com",
            "password": "flowpassword123",
            "full_name": "Flow User"
        }
        
        register_response = await async_client.post("/api/v1/auth/register", json=user_data)
        assert register_response.status_code == status.HTTP_201_CREATED
        
        # 2. 登录
        login_data = {
            "username": user_data["username"],
            "password": user_data["password"]
        }
        
        login_response = await async_client.post("/api/v1/auth/login", data=login_data)
        assert login_response.status_code == status.HTTP_200_OK
        login_result = login_response.json()
        
        # 3. 使用令牌访问受保护资源
        auth_headers = {"Authorization": f"Bearer {login_result['access_token']}"}
        me_response = await async_client.get("/api/v1/auth/me", headers=auth_headers)
        assert me_response.status_code == status.HTTP_200_OK
        
        # 4. 刷新令牌
        refresh_data = {"refresh_token": login_result["refresh_token"]}
        refresh_response = await async_client.post("/api/v1/auth/refresh", json=refresh_data)
        assert refresh_response.status_code == status.HTTP_200_OK
        
        # 5. 登出
        logout_response = await async_client.post("/api/v1/auth/logout", headers=auth_headers)
        assert logout_response.status_code == status.HTTP_200_OK
    
    @pytest.mark.asyncio
    async def test_concurrent_login_attempts(self, async_client: AsyncClient, test_user: User, test_user_data: dict):
        """测试并发登录尝试"""
        import asyncio
        
        login_data = {
            "username": test_user_data["username"],
            "password": test_user_data["password"]
        }
        
        # 并发发送多个登录请求
        tasks = [
            async_client.post("/api/v1/auth/login", data=login_data)
            for _ in range(5)
        ]
        
        responses = await asyncio.gather(*tasks)
        
        # 所有请求都应该成功
        for response in responses:
            assert response.status_code == status.HTTP_200_OK
            data = response.json()
            assert "access_token" in data