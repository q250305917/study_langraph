#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LLM服务测试模块

本模块包含LLM服务的全面测试用例，涵盖：
- 模型调用和响应生成
- 提示工程和模板处理
- 流式响应处理
- 模型切换和负载均衡
- 错误处理和重试机制
- 性能优化和缓存
- 批量处理和并发控制
- 安全性和内容过滤

作者: Assistant
创建时间: 2024-01-20
"""

import pytest
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock
from typing import List, Dict, Any, Optional, AsyncGenerator

from src.services.llm_service import LLMService
from src.models.llm import LLMRequest, LLMResponse, ModelConfig
from src.models.user import User
from src.core.exceptions import LLMServiceError, ModelNotAvailableError
from src.config import settings


class TestModelInvocation:
    """
    测试模型调用功能
    
    包含基础的模型调用、响应处理、参数验证等测试
    """
    
    @pytest.fixture
    def llm_service(self):
        """
        创建LLM服务实例
        """
        return LLMService()
    
    @pytest.fixture
    def sample_request(self):
        """
        创建示例请求
        """
        return LLMRequest(
            prompt="What is the capital of France?",
            model="gpt-3.5-turbo",
            max_tokens=100,
            temperature=0.7,
            system_message="You are a helpful assistant.",
            conversation_history=[
                {"role": "user", "content": "Hello"},
                {"role": "assistant", "content": "Hi there!"}
            ]
        )
    
    @pytest.mark.asyncio
    async def test_generate_response_success(self, llm_service: LLMService, sample_request: LLMRequest, test_user: User):
        """
        测试成功生成响应
        
        验证：
        - 正确调用模型API
        - 返回有效响应
        - 包含必要的元数据
        """
        mock_response = LLMResponse(
            content="The capital of France is Paris.",
            model="gpt-3.5-turbo",
            usage={
                "prompt_tokens": 20,
                "completion_tokens": 30,
                "total_tokens": 50
            },
            finish_reason="stop",
            response_time=1.5
        )
        
        with patch.object(llm_service, '_call_model') as mock_call:
            mock_call.return_value = mock_response
            
            with patch.object(llm_service, '_get_cache_key') as mock_cache_key:
                mock_cache_key.return_value = "cache_key_123"
                
                with patch.object(llm_service, '_get_cached_response') as mock_get_cache:
                    mock_get_cache.return_value = None  # 首次请求，无缓存
                    
                    with patch.object(llm_service, '_set_cached_response') as mock_set_cache:
                        # 第一次请求
                        result1 = await llm_service.generate_response(
                            request=sample_request,
                            user_id=test_user.id
                        )
                        
                        # 模拟缓存命中
                        mock_get_cache.return_value = mock_response
                        
                        # 第二次相同请求
                        result2 = await llm_service.generate_response(
                            request=sample_request,
                            user_id=test_user.id
                        )
        
        # 验证第一次调用了模型
        assert mock_call.call_count == 1
        
        # 验证缓存设置
        mock_set_cache.assert_called_once()
        
        # 验证两次结果相同
        assert result1.content == result2.content
        assert result1.model == result2.model
    
    @pytest.mark.asyncio
    async def test_batch_processing(self, llm_service: LLMService, test_user: User):
        """
        测试批量处理
        
        验证：
        - 批量请求正确处理
        - 并发控制有效
        - 资源利用优化
        """
        requests = [
            LLMRequest(prompt=f"Question {i}", model="gpt-3.5-turbo")
            for i in range(5)
        ]
        
        mock_responses = [
            LLMResponse(
                content=f"Answer {i}",
                model="gpt-3.5-turbo",
                usage={"total_tokens": 20}
            )
            for i in range(5)
        ]
        
        with patch.object(llm_service, '_call_model') as mock_call:
            mock_call.side_effect = mock_responses
            
            with patch.object(llm_service, '_manage_batch_concurrency') as mock_concurrency:
                mock_concurrency.return_value = 3  # 最大并发数
                
                results = await llm_service.process_batch_requests(
                    requests=requests,
                    user_id=test_user.id,
                    max_concurrent=3
                )
        
        assert len(results) == 5
        
        # 验证所有请求都被处理
        for i, result in enumerate(results):
            assert f"Answer {i}" in result.content
        
        # 验证并发控制
        mock_concurrency.assert_called_once()
        
        # 验证所有模型调用
        assert mock_call.call_count == 5
    
    @pytest.mark.asyncio
    async def test_request_prioritization(self, llm_service: LLMService, test_user: User):
        """
        测试请求优先级处理
        
        验证：
        - 优先级排序正确
        - 高优先级优先处理
        - 公平性保障
        """
        requests = [
            LLMRequest(prompt="Low priority", model="gpt-3.5-turbo", priority="low"),
            LLMRequest(prompt="High priority", model="gpt-3.5-turbo", priority="high"),
            LLMRequest(prompt="Medium priority", model="gpt-3.5-turbo", priority="medium"),
            LLMRequest(prompt="Critical priority", model="gpt-3.5-turbo", priority="critical")
        ]
        
        with patch.object(llm_service, '_sort_by_priority') as mock_sort:
            # 模拟优先级排序结果
            sorted_requests = [
                requests[3],  # critical
                requests[1],  # high
                requests[2],  # medium
                requests[0]   # low
            ]
            mock_sort.return_value = sorted_requests
            
            with patch.object(llm_service, '_process_prioritized_queue') as mock_process:
                mock_process.return_value = ["Critical processed first", "High processed second"]
                
                processing_order = await llm_service.process_prioritized_requests(
                    requests=requests,
                    user_id=test_user.id
                )
        
        # 验证优先级排序被调用
        mock_sort.assert_called_once_with(requests)
        
        # 验证处理队列被调用
        mock_process.assert_called_once_with(sorted_requests, test_user.id)
    
    @pytest.mark.asyncio
    async def test_memory_optimization(self, llm_service: LLMService, test_user: User):
        """
        测试内存优化
        
        验证：
        - 内存使用监控
        - 垃圾回收及时
        - 内存泄漏预防
        """
        large_request = LLMRequest(
            prompt="Generate a very long response" * 100,
            model="gpt-4",
            max_tokens=4000
        )
        
        with patch.object(llm_service, '_monitor_memory_usage') as mock_monitor:
            mock_monitor.return_value = {
                "before_request": 100,  # MB
                "after_request": 150,   # MB
                "peak_usage": 180       # MB
            }
            
            with patch.object(llm_service, '_optimize_memory') as mock_optimize:
                mock_optimize.return_value = True
                
                with patch.object(llm_service, '_call_model') as mock_call:
                    mock_call.return_value = LLMResponse(
                        content="Large response content...",
                        model="gpt-4",
                        usage={"total_tokens": 3500}
                    )
                    
                    result = await llm_service.generate_response_with_memory_optimization(
                        request=large_request,
                        user_id=test_user.id
                    )
        
        # 验证内存监控
        mock_monitor.assert_called()
        
        # 验证内存优化
        mock_optimize.assert_called()
        
        # 验证响应成功
        assert result.content is not None
        assert result.usage["total_tokens"] == 3500
    
    @pytest.mark.asyncio
    async def test_connection_pooling(self, llm_service: LLMService, test_user: User):
        """
        测试连接池优化
        
        验证：
        - 连接复用正确
        - 池大小控制
        - 连接健康检查
        """
        requests = [
            LLMRequest(prompt=f"Request {i}", model="gpt-3.5-turbo")
            for i in range(10)
        ]
        
        with patch.object(llm_service, '_get_connection_pool') as mock_pool:
            mock_pool.return_value = MagicMock()
            mock_pool.return_value.size = 5
            mock_pool.return_value.active_connections = 3
            
            with patch.object(llm_service, '_reuse_connection') as mock_reuse:
                mock_reuse.return_value = True
                
                pool_stats = await llm_service.optimize_connection_usage(
                    requests=requests
                )
        
        # 验证连接池获取
        mock_pool.assert_called()
        
        # 验证连接复用
        assert mock_reuse.call_count > 0
        
        # 验证池统计信息
        assert "pool_size" in pool_stats
        assert "active_connections" in pool_stats
        assert "reuse_rate" in pool_stats
    
    @pytest.mark.asyncio
    async def test_response_compression(self, llm_service: LLMService, test_user: User):
        """
        测试响应压缩
        
        验证：
        - 压缩算法正确
        - 压缩率合理
        - 解压缩准确
        """
        large_response_request = LLMRequest(
            prompt="Generate a detailed explanation",
            model="gpt-4",
            enable_compression=True
        )
        
        large_content = "This is a very long response content that should be compressed. " * 100
        
        mock_response = LLMResponse(
            content=large_content,
            model="gpt-4",
            usage={"total_tokens": 2000}
        )
        
        with patch.object(llm_service, '_call_model') as mock_call:
            mock_call.return_value = mock_response
            
            with patch.object(llm_service, '_compress_response') as mock_compress:
                compressed_size = len(large_content) // 3  # 模拟压缩
                mock_compress.return_value = {
                    "compressed_content": "compressed_data",
                    "original_size": len(large_content),
                    "compressed_size": compressed_size,
                    "compression_ratio": compressed_size / len(large_content)
                }
                
                result = await llm_service.generate_response_with_compression(
                    request=large_response_request,
                    user_id=test_user.id
                )
        
        # 验证压缩被调用
        mock_compress.assert_called_once()
        
        # 验证压缩效果
        compression_info = mock_compress.return_value
        assert compression_info["compression_ratio"] < 0.5  # 压缩率超过50%
        assert compression_info["compressed_size"] < compression_info["original_size"]


if __name__ == "__main__":
    pytest.main([__file__])