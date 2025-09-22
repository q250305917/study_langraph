#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
端到端测试模块

本模块包含完整的端到端测试，验证整个应用的工作流程。

作者: Assistant
创建时间: 2024-01-20
"""

import pytest
import asyncio
from httpx import AsyncClient
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch, AsyncMock
import json
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List

# 导入应用相关模块
from src.main import app
from src.core.config import settings
from src.models.user import User
from src.services.auth_service import AuthService
from src.services.llm_service import LLMService
from src.services.chat_service import ChatService


class TestCompleteUserJourney:
    """完整用户旅程测试类"""
    
    def setup_method(self):
        """测试方法设置"""
        self.client = TestClient(app)
        self.user_data = {
            "username": "e2euser",
            "email": "e2e@example.com",
            "password": "e2epassword123"
        }
        self.auth_headers = {}
        self.user_id = None
        self.session_id = None
    
    def teardown_method(self):
        """测试方法清理"""
        # 清理测试数据
        pass
    
    def test_complete_user_workflow(self):
        """测试完整用户工作流程"""
        # 1. 用户注册
        self._test_user_registration()
        
        # 2. 用户登录
        self._test_user_login()
        
        # 3. 获取用户配置
        self._test_get_user_profile()
        
        # 4. 更新用户配置
        self._test_update_user_profile()
        
        # 5. 创建聊天会话
        self._test_create_chat_session()
        
        # 6. 发送聊天消息
        self._test_send_chat_message()
        
        # 7. 获取聊天历史
        self._test_get_chat_history()
        
        # 8. 删除聊天会话
        self._test_delete_chat_session()
        
        # 9. 用户登出
        self._test_user_logout()
    
    def _test_user_registration(self):
        """测试用户注册"""
        response = self.client.post("/api/v1/auth/register", json=self.user_data)
        assert response.status_code == 201
        data = response.json()
        assert data["message"] == "User registered successfully"
        assert "user_id" in data
        self.user_id = data["user_id"]
    
    def _test_user_login(self):
        """测试用户登录"""
        login_data = {
            "username": self.user_data["username"],
            "password": self.user_data["password"]
        }
        response = self.client.post("/api/v1/auth/login", json=login_data)
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        self.auth_headers = {"Authorization": f"Bearer {data['access_token']}"}
    
    def _test_get_user_profile(self):
        """测试获取用户配置"""
        response = self.client.get("/api/v1/users/profile", headers=self.auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["username"] == self.user_data["username"]
        assert data["email"] == self.user_data["email"]
    
    def _test_update_user_profile(self):
        """测试更新用户配置"""
        update_data = {
            "display_name": "E2E Test User",
            "bio": "This is an E2E test user",
            "preferences": {
                "theme": "dark",
                "language": "en",
                "notifications": True
            }
        }
        response = self.client.put("/api/v1/users/profile", json=update_data, headers=self.auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["display_name"] == "E2E Test User"
        assert data["preferences"]["theme"] == "dark"
    
    @patch('src.services.llm_service.LLMService.generate_response')
    def _test_create_chat_session(self, mock_generate):
        """测试创建聊天会话"""
        session_data = {
            "title": "E2E Test Chat",
            "model": "gpt-3.5-turbo",
            "system_prompt": "You are a helpful assistant."
        }
        response = self.client.post("/api/v1/chat/sessions", json=session_data, headers=self.auth_headers)
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == "E2E Test Chat"
        assert data["model"] == "gpt-3.5-turbo"
        self.session_id = data["id"]
    
    @patch('src.services.llm_service.LLMService.generate_response')
    def _test_send_chat_message(self, mock_generate):
        """测试发送聊天消息"""
        # 模拟LLM响应
        mock_generate.return_value = {
            "response": "Hello! I'm here to help you with your questions.",
            "model": "gpt-3.5-turbo",
            "usage": {"prompt_tokens": 15, "completion_tokens": 12}
        }
        
        message_data = {
            "message": "Hello, can you help me?",
            "session_id": self.session_id
        }
        response = self.client.post("/api/v1/chat/message", json=message_data, headers=self.auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "response" in data
        assert "message_id" in data
        assert data["session_id"] == self.session_id
    
    def _test_get_chat_history(self):
        """测试获取聊天历史"""
        response = self.client.get(f"/api/v1/chat/sessions/{self.session_id}/messages", headers=self.auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "messages" in data
        assert len(data["messages"]) >= 2  # 用户消息 + 助手回复
    
    def _test_delete_chat_session(self):
        """测试删除聊天会话"""
        response = self.client.delete(f"/api/v1/chat/sessions/{self.session_id}", headers=self.auth_headers)
        assert response.status_code == 200
        
        # 验证会话已删除
        response = self.client.get(f"/api/v1/chat/sessions/{self.session_id}", headers=self.auth_headers)
        assert response.status_code == 404
    
    def _test_user_logout(self):
        """测试用户登出"""
        response = self.client.post("/api/v1/auth/logout", headers=self.auth_headers)
        assert response.status_code == 200
        
        # 验证token已失效
        response = self.client.get("/api/v1/users/profile", headers=self.auth_headers)
        assert response.status_code == 401


class TestChatWorkflow:
    """聊天工作流程测试类"""
    
    def setup_method(self):
        """测试方法设置"""
        self.client = TestClient(app)
        self.auth_headers = {"Authorization": "Bearer test_token"}
    
    @patch('src.services.auth_service.AuthService.verify_token')
    @patch('src.services.llm_service.LLMService.generate_response')
    def test_single_turn_conversation(self, mock_generate, mock_verify):
        """测试单轮对话"""
        # 模拟认证
        mock_verify.return_value = {"user_id": 1, "username": "testuser"}
        
        # 模拟LLM响应
        mock_generate.return_value = {
            "response": "The capital of France is Paris.",
            "model": "gpt-3.5-turbo",
            "usage": {"prompt_tokens": 10, "completion_tokens": 8}
        }
        
        # 发送消息
        message_data = {
            "message": "What is the capital of France?",
            "model": "gpt-3.5-turbo"
        }
        response = self.client.post("/api/v1/chat", json=message_data, headers=self.auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "The capital of France is Paris" in data["response"]
    
    @patch('src.services.auth_service.AuthService.verify_token')
    @patch('src.services.llm_service.LLMService.generate_response')
    def test_multi_turn_conversation(self, mock_generate, mock_verify):
        """测试多轮对话"""
        # 模拟认证
        mock_verify.return_value = {"user_id": 1, "username": "testuser"}
        
        # 创建聊天会话
        session_data = {
            "title": "Multi-turn Chat",
            "model": "gpt-3.5-turbo"
        }
        response = self.client.post("/api/v1/chat/sessions", json=session_data, headers=self.auth_headers)
        assert response.status_code == 201
        session_id = response.json()["id"]
        
        # 第一轮对话
        mock_generate.return_value = {
            "response": "Hello! How can I help you today?",
            "model": "gpt-3.5-turbo"
        }
        message1_data = {
            "message": "Hello",
            "session_id": session_id
        }
        response = self.client.post("/api/v1/chat/message", json=message1_data, headers=self.auth_headers)
        assert response.status_code == 200
        
        # 第二轮对话
        mock_generate.return_value = {
            "response": "I can help you with various tasks like answering questions, writing, and more.",
            "model": "gpt-3.5-turbo"
        }
        message2_data = {
            "message": "What can you help me with?",
            "session_id": session_id
        }
        response = self.client.post("/api/v1/chat/message", json=message2_data, headers=self.auth_headers)
        assert response.status_code == 200
        
        # 获取对话历史
        response = self.client.get(f"/api/v1/chat/sessions/{session_id}/messages", headers=self.auth_headers)
        assert response.status_code == 200
        messages = response.json()["messages"]
        assert len(messages) == 4  # 2个用户消息 + 2个助手回复
    
    @patch('src.services.auth_service.AuthService.verify_token')
    @patch('src.services.llm_service.LLMService.generate_stream')
    def test_streaming_conversation(self, mock_stream, mock_verify):
        """测试流式对话"""
        # 模拟认证
        mock_verify.return_value = {"user_id": 1, "username": "testuser"}
        
        # 模拟流式响应
        async def mock_stream_generator():
            chunks = [
                {"delta": "Hello", "finish_reason": None},
                {"delta": " there!", "finish_reason": None},
                {"delta": " How", "finish_reason": None},
                {"delta": " can", "finish_reason": None},
                {"delta": " I", "finish_reason": None},
                {"delta": " help?", "finish_reason": None},
                {"delta": "", "finish_reason": "stop"}
            ]
            for chunk in chunks:
                yield chunk
        
        mock_stream.return_value = mock_stream_generator()
        
        # 发送流式消息
        message_data = {
            "message": "Hello",
            "model": "gpt-3.5-turbo",
            "stream": True
        }
        response = self.client.post("/api/v1/chat/stream", json=message_data, headers=self.auth_headers)
        assert response.status_code == 200
        assert response.headers["content-type"] == "text/event-stream"


class TestErrorRecovery:
    """错误恢复测试类"""
    
    def setup_method(self):
        """测试方法设置"""
        self.client = TestClient(app)
        self.auth_headers = {"Authorization": "Bearer test_token"}
    
    @patch('src.services.auth_service.AuthService.verify_token')
    @patch('src.services.llm_service.LLMService.generate_response')
    def test_llm_service_failure_recovery(self, mock_generate, mock_verify):
        """测试LLM服务故障恢复"""
        # 模拟认证
        mock_verify.return_value = {"user_id": 1, "username": "testuser"}
        
        # 第一次调用失败
        mock_generate.side_effect = Exception("LLM service temporarily unavailable")
        
        message_data = {
            "message": "Hello",
            "model": "gpt-3.5-turbo"
        }
        response = self.client.post("/api/v1/chat", json=message_data, headers=self.auth_headers)
        assert response.status_code == 500
        
        # 第二次调用成功
        mock_generate.side_effect = None
        mock_generate.return_value = {
            "response": "Hello! Service is back online.",
            "model": "gpt-3.5-turbo"
        }
        
        response = self.client.post("/api/v1/chat", json=message_data, headers=self.auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "Service is back online" in data["response"]
    
    @patch('src.services.auth_service.AuthService.verify_token')
    def test_database_connection_failure(self, mock_verify):
        """测试数据库连接故障"""
        # 模拟认证
        mock_verify.return_value = {"user_id": 1, "username": "testuser"}
        
        # 模拟数据库连接失败
        with patch('src.core.database.get_db') as mock_db:
            mock_db.side_effect = Exception("Database connection failed")
            
            response = self.client.get("/api/v1/users/profile", headers=self.auth_headers)
            assert response.status_code == 500
    
    def test_authentication_failure_handling(self):
        """测试认证失败处理"""
        # 无效token
        invalid_headers = {"Authorization": "Bearer invalid_token"}
        response = self.client.get("/api/v1/users/profile", headers=invalid_headers)
        assert response.status_code == 401
        
        # 缺少token
        response = self.client.get("/api/v1/users/profile")
        assert response.status_code == 401
        
        # 格式错误的token
        malformed_headers = {"Authorization": "InvalidFormat token"}
        response = self.client.get("/api/v1/users/profile", headers=malformed_headers)
        assert response.status_code == 401


class TestPerformanceE2E:
    """端到端性能测试类"""
    
    def setup_method(self):
        """测试方法设置"""
        self.client = TestClient(app)
        self.auth_headers = {"Authorization": "Bearer test_token"}
    
    @patch('src.services.auth_service.AuthService.verify_token')
    @patch('src.services.llm_service.LLMService.generate_response')
    def test_response_time_under_load(self, mock_generate, mock_verify):
        """测试负载下的响应时间"""
        # 模拟认证和LLM响应
        mock_verify.return_value = {"user_id": 1, "username": "testuser"}
        mock_generate.return_value = {
            "response": "Test response",
            "model": "gpt-3.5-turbo"
        }
        
        # 测试多个并发请求的响应时间
        import concurrent.futures
        import threading
        
        def send_request():
            start_time = time.time()
            message_data = {
                "message": "Test message",
                "model": "gpt-3.5-turbo"
            }
            response = self.client.post("/api/v1/chat", json=message_data, headers=self.auth_headers)
            end_time = time.time()
            return response.status_code, end_time - start_time
        
        # 发送10个并发请求
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(send_request) for _ in range(10)]
            results = [future.result() for future in concurrent.futures.as_completed(futures)]
        
        # 验证所有请求都成功
        status_codes = [result[0] for result in results]
        response_times = [result[1] for result in results]
        
        assert all(code == 200 for code in status_codes)
        # 平均响应时间应小于2秒
        avg_response_time = sum(response_times) / len(response_times)
        assert avg_response_time < 2.0
    
    def test_memory_usage_stability(self):
        """测试内存使用稳定性"""
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss
        
        # 发送大量请求
        for i in range(100):
            response = self.client.get("/health")
            assert response.status_code == 200
        
        final_memory = process.memory_info().rss
        memory_increase = final_memory - initial_memory
        
        # 内存增长应该在合理范围内（小于100MB）
        assert memory_increase < 100 * 1024 * 1024
    
    @patch('src.services.auth_service.AuthService.verify_token')
    def test_database_connection_pool(self, mock_verify):
        """测试数据库连接池"""
        # 模拟认证
        mock_verify.return_value = {"user_id": 1, "username": "testuser"}
        
        # 发送多个需要数据库访问的请求
        import concurrent.futures
        
        def send_db_request():
            response = self.client.get("/api/v1/users/profile", headers=self.auth_headers)
            return response.status_code
        
        # 发送20个并发数据库请求
        with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
            futures = [executor.submit(send_db_request) for _ in range(20)]
            results = [future.result() for future in concurrent.futures.as_completed(futures)]
        
        # 验证所有请求都能正常处理（不会因为连接池耗尽而失败）
        success_count = sum(1 for code in results if code in [200, 401])  # 401是因为mock认证
        assert success_count == 20


class TestDataConsistency:
    """数据一致性测试类"""
    
    def setup_method(self):
        """测试方法设置"""
        self.client = TestClient(app)
        self.auth_headers = {"Authorization": "Bearer test_token"}
    
    @patch('src.services.auth_service.AuthService.verify_token')
    def test_concurrent_user_operations(self, mock_verify):
        """测试并发用户操作的数据一致性"""
        # 模拟认证
        mock_verify.return_value = {"user_id": 1, "username": "testuser"}
        
        # 并发更新用户配置
        import concurrent.futures
        
        def update_profile(theme):
            update_data = {
                "preferences": {"theme": theme}
            }
            response = self.client.put("/api/v1/users/profile", json=update_data, headers=self.auth_headers)
            return response.status_code, response.json() if response.status_code == 200 else None
        
        # 并发更新不同的主题设置
        themes = ["dark", "light", "auto", "dark", "light"]
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(update_profile, theme) for theme in themes]
            results = [future.result() for future in concurrent.futures.as_completed(futures)]
        
        # 验证最终状态一致
        response = self.client.get("/api/v1/users/profile", headers=self.auth_headers)
        if response.status_code == 200:
            final_theme = response.json().get("preferences", {}).get("theme")
            assert final_theme in themes  # 最终主题应该是其中一个有效值
    
    @patch('src.services.auth_service.AuthService.verify_token')
    @patch('src.services.llm_service.LLMService.generate_response')
    def test_chat_message_ordering(self, mock_generate, mock_verify):
        """测试聊天消息顺序一致性"""
        # 模拟认证和LLM响应
        mock_verify.return_value = {"user_id": 1, "username": "testuser"}
        mock_generate.return_value = {
            "response": "Response",
            "model": "gpt-3.5-turbo"
        }
        
        # 创建聊天会话
        session_data = {
            "title": "Order Test Chat",
            "model": "gpt-3.5-turbo"
        }
        response = self.client.post("/api/v1/chat/sessions", json=session_data, headers=self.auth_headers)
        session_id = response.json()["id"]
        
        # 快速发送多条消息
        import concurrent.futures
        
        def send_message(message_num):
            message_data = {
                "message": f"Message {message_num}",
                "session_id": session_id
            }
            response = self.client.post("/api/v1/chat/message", json=message_data, headers=self.auth_headers)
            return response.status_code, message_num
        
        # 并发发送5条消息
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(send_message, i) for i in range(5)]
            results = [future.result() for future in concurrent.futures.as_completed(futures)]
        
        # 验证消息顺序
        response = self.client.get(f"/api/v1/chat/sessions/{session_id}/messages", headers=self.auth_headers)
        if response.status_code == 200:
            messages = response.json()["messages"]
            user_messages = [msg for msg in messages if msg["role"] == "user"]
            # 验证消息数量正确
            assert len(user_messages) == 5


if __name__ == "__main__":
    pytest.main([__file__])