#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
API集成测试模块

本模块包含API接口的集成测试，验证各个API端点的功能和交互。

作者: Assistant
创建时间: 2024-01-20
"""

import pytest
import asyncio
from httpx import AsyncClient
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch, AsyncMock
import json
from datetime import datetime, timedelta
from typing import Dict, Any, List

# 导入应用相关模块
from src.main import app
from src.core.config import settings
from src.models.user import User
from src.services.auth_service import AuthService
from src.services.llm_service import LLMService


class TestAPIIntegration:
    """API集成测试类"""
    
    def setup_method(self):
        """测试方法设置"""
        self.client = TestClient(app)
        self.test_user_data = {
            "username": "testuser",
            "email": "test@example.com",
            "password": "testpassword123"
        }
        self.auth_headers = {}
    
    def teardown_method(self):
        """测试方法清理"""
        # 清理测试数据
        pass
    
    def test_health_check(self):
        """测试健康检查接口"""
        response = self.client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "timestamp" in data
        assert "version" in data
    
    def test_user_registration_flow(self):
        """测试用户注册流程"""
        # 注册新用户
        response = self.client.post("/api/v1/auth/register", json=self.test_user_data)
        assert response.status_code == 201
        data = response.json()
        assert data["message"] == "User registered successfully"
        assert "user_id" in data
        
        # 验证用户已创建
        user_id = data["user_id"]
        response = self.client.get(f"/api/v1/users/{user_id}")
        assert response.status_code == 200
        user_data = response.json()
        assert user_data["username"] == self.test_user_data["username"]
        assert user_data["email"] == self.test_user_data["email"]
    
    def test_user_login_flow(self):
        """测试用户登录流程"""
        # 先注册用户
        self.client.post("/api/v1/auth/register", json=self.test_user_data)
        
        # 登录
        login_data = {
            "username": self.test_user_data["username"],
            "password": self.test_user_data["password"]
        }
        response = self.client.post("/api/v1/auth/login", json=login_data)
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        
        # 保存认证头
        self.auth_headers = {"Authorization": f"Bearer {data['access_token']}"}
    
    def test_protected_endpoint_access(self):
        """测试受保护端点访问"""
        # 未认证访问
        response = self.client.get("/api/v1/users/profile")
        assert response.status_code == 401
        
        # 认证后访问
        self.test_user_login_flow()
        response = self.client.get("/api/v1/users/profile", headers=self.auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["username"] == self.test_user_data["username"]
    
    @patch('src.services.llm_service.LLMService.generate_response')
    def test_llm_chat_integration(self, mock_generate):
        """测试LLM聊天集成"""
        # 模拟LLM响应
        mock_generate.return_value = {
            "response": "Hello! How can I help you today?",
            "model": "gpt-3.5-turbo",
            "usage": {"prompt_tokens": 10, "completion_tokens": 8}
        }
        
        # 登录获取认证
        self.test_user_login_flow()
        
        # 发送聊天请求
        chat_data = {
            "message": "Hello, how are you?",
            "model": "gpt-3.5-turbo",
            "stream": False
        }
        response = self.client.post("/api/v1/chat", json=chat_data, headers=self.auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "response" in data
        assert "model" in data
        assert "usage" in data
    
    @patch('src.services.llm_service.LLMService.generate_stream')
    def test_llm_stream_integration(self, mock_stream):
        """测试LLM流式响应集成"""
        # 模拟流式响应
        async def mock_stream_generator():
            chunks = [
                {"delta": "Hello", "finish_reason": None},
                {"delta": " there!", "finish_reason": None},
                {"delta": "", "finish_reason": "stop"}
            ]
            for chunk in chunks:
                yield chunk
        
        mock_stream.return_value = mock_stream_generator()
        
        # 登录获取认证
        self.test_user_login_flow()
        
        # 发送流式聊天请求
        chat_data = {
            "message": "Hello, how are you?",
            "model": "gpt-3.5-turbo",
            "stream": True
        }
        response = self.client.post("/api/v1/chat/stream", json=chat_data, headers=self.auth_headers)
        assert response.status_code == 200
        assert response.headers["content-type"] == "text/event-stream"


class TestAsyncAPIIntegration:
    """异步API集成测试类"""
    
    @pytest.fixture
    async def async_client(self):
        """异步客户端fixture"""
        async with AsyncClient(app=app, base_url="http://test") as client:
            yield client
    
    async def test_async_chat_endpoint(self, async_client):
        """测试异步聊天端点"""
        # 模拟认证
        headers = {"Authorization": "Bearer test_token"}
        
        with patch('src.services.auth_service.AuthService.verify_token') as mock_verify:
            mock_verify.return_value = {"user_id": 1, "username": "testuser"}
            
            with patch('src.services.llm_service.LLMService.generate_response') as mock_generate:
                mock_generate.return_value = {
                    "response": "Async response",
                    "model": "gpt-3.5-turbo"
                }
                
                chat_data = {
                    "message": "Test async message",
                    "model": "gpt-3.5-turbo"
                }
                response = await async_client.post("/api/v1/chat", json=chat_data, headers=headers)
                assert response.status_code == 200
                data = response.json()
                assert data["response"] == "Async response"
    
    async def test_concurrent_requests(self, async_client):
        """测试并发请求处理"""
        headers = {"Authorization": "Bearer test_token"}
        
        with patch('src.services.auth_service.AuthService.verify_token') as mock_verify:
            mock_verify.return_value = {"user_id": 1, "username": "testuser"}
            
            with patch('src.services.llm_service.LLMService.generate_response') as mock_generate:
                mock_generate.return_value = {
                    "response": "Concurrent response",
                    "model": "gpt-3.5-turbo"
                }
                
                # 创建多个并发请求
                tasks = []
                for i in range(5):
                    chat_data = {
                        "message": f"Concurrent message {i}",
                        "model": "gpt-3.5-turbo"
                    }
                    task = async_client.post("/api/v1/chat", json=chat_data, headers=headers)
                    tasks.append(task)
                
                # 等待所有请求完成
                responses = await asyncio.gather(*tasks)
                
                # 验证所有响应
                for response in responses:
                    assert response.status_code == 200
                    data = response.json()
                    assert "response" in data


class TestErrorHandlingIntegration:
    """错误处理集成测试类"""
    
    def setup_method(self):
        """测试方法设置"""
        self.client = TestClient(app)
    
    def test_invalid_endpoint(self):
        """测试无效端点"""
        response = self.client.get("/api/v1/nonexistent")
        assert response.status_code == 404
        data = response.json()
        assert "detail" in data
    
    def test_invalid_request_data(self):
        """测试无效请求数据"""
        # 发送无效的JSON数据
        response = self.client.post("/api/v1/auth/register", json={})
        assert response.status_code == 422
        data = response.json()
        assert "detail" in data
    
    def test_authentication_errors(self):
        """测试认证错误"""
        # 无效token
        headers = {"Authorization": "Bearer invalid_token"}
        response = self.client.get("/api/v1/users/profile", headers=headers)
        assert response.status_code == 401
        
        # 过期token
        expired_headers = {"Authorization": "Bearer expired_token"}
        response = self.client.get("/api/v1/users/profile", headers=expired_headers)
        assert response.status_code == 401
    
    @patch('src.services.llm_service.LLMService.generate_response')
    def test_llm_service_errors(self, mock_generate):
        """测试LLM服务错误"""
        # 模拟LLM服务错误
        mock_generate.side_effect = Exception("LLM service unavailable")
        
        headers = {"Authorization": "Bearer test_token"}
        with patch('src.services.auth_service.AuthService.verify_token') as mock_verify:
            mock_verify.return_value = {"user_id": 1, "username": "testuser"}
            
            chat_data = {
                "message": "Test message",
                "model": "gpt-3.5-turbo"
            }
            response = self.client.post("/api/v1/chat", json=chat_data, headers=headers)
            assert response.status_code == 500
            data = response.json()
            assert "detail" in data


class TestPerformanceIntegration:
    """性能集成测试类"""
    
    def setup_method(self):
        """测试方法设置"""
        self.client = TestClient(app)
    
    def test_response_time(self):
        """测试响应时间"""
        import time
        
        start_time = time.time()
        response = self.client.get("/health")
        end_time = time.time()
        
        response_time = end_time - start_time
        assert response.status_code == 200
        assert response_time < 1.0  # 响应时间应小于1秒
    
    def test_rate_limiting(self):
        """测试速率限制"""
        # 快速发送多个请求
        responses = []
        for i in range(10):
            response = self.client.get("/health")
            responses.append(response)
        
        # 检查是否有速率限制响应
        status_codes = [r.status_code for r in responses]
        # 大部分请求应该成功
        success_count = status_codes.count(200)
        assert success_count >= 8
    
    def test_memory_usage(self):
        """测试内存使用"""
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss
        
        # 发送多个请求
        for i in range(50):
            response = self.client.get("/health")
            assert response.status_code == 200
        
        final_memory = process.memory_info().rss
        memory_increase = final_memory - initial_memory
        
        # 内存增长应该在合理范围内（小于50MB）
        assert memory_increase < 50 * 1024 * 1024


if __name__ == "__main__":
    pytest.main([__file__])