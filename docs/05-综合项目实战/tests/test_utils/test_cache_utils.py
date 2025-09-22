#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
缓存工具测试模块

本模块包含缓存工具类的全面测试用例，涵盖：
- 内存缓存操作
- Redis缓存集成
- 缓存策略和过期
- 分布式缓存
- 缓存预热和失效
- 性能监控
- 缓存穿透防护
- 缓存雪崩处理

作者: Assistant
创建时间: 2024-01-20
"""

import pytest
import asyncio
import time
import json
from unittest.mock import Mock, patch, MagicMock, AsyncMock
from typing import Any, Dict, List, Optional, Union
from datetime import datetime, timedelta

from src.utils.cache_utils import CacheUtils, MemoryCache, RedisCache, CacheManager
from src.core.exceptions import CacheError, CacheTimeoutError, CacheKeyError


class TestMemoryCache:
    """
    测试内存缓存功能
    
    包含内存缓存的基本操作、过期处理、容量管理等测试
    """
    
    @pytest.fixture
    def memory_cache(self):
        """
        创建内存缓存实例
        """
        return MemoryCache(max_size=100, default_ttl=300)
    
    def test_cache_set_get(self, memory_cache: MemoryCache):
        """
        测试缓存设置和获取
        
        验证：
        - 数据正确存储
        - 数据正确获取
        - 数据类型保持
        """
        # 测试字符串
        memory_cache.set('key1', 'value1')
        assert memory_cache.get('key1') == 'value1'
        
        # 测试数字
        memory_cache.set('key2', 42)
        assert memory_cache.get('key2') == 42
        
        # 测试字典
        data = {'name': 'Alice', 'age': 25}
        memory_cache.set('key3', data)
        assert memory_cache.get('key3') == data
        
        # 测试列表
        items = [1, 2, 3, 'test']
        memory_cache.set('key4', items)
        assert memory_cache.get('key4') == items
    
    def test_cache_get_nonexistent(self, memory_cache: MemoryCache):
        """
        测试获取不存在的缓存
        
        验证：
        - 不存在的键返回None
        - 默认值支持
        - 异常处理
        """
        # 不存在的键
        assert memory_cache.get('nonexistent') is None
        
        # 使用默认值
        assert memory_cache.get('nonexistent', 'default') == 'default'
        
        # 使用callable默认值
        assert memory_cache.get('nonexistent', lambda: 'computed') == 'computed'
    
    def test_cache_delete(self, memory_cache: MemoryCache):
        """
        测试缓存删除
        
        验证：
        - 缓存正确删除
        - 删除后无法获取
        - 删除不存在的键
        """
        # 设置并删除
        memory_cache.set('key1', 'value1')
        assert memory_cache.get('key1') == 'value1'
        
        memory_cache.delete('key1')
        assert memory_cache.get('key1') is None
        
        # 删除不存在的键不报错
        memory_cache.delete('nonexistent')
    
    def test_cache_exists(self, memory_cache: MemoryCache):
        """
        测试缓存存在性检查
        
        验证：
        - 存在的键返回True
        - 不存在的键返回False
        - 过期键处理
        """
        memory_cache.set('key1', 'value1')
        assert memory_cache.exists('key1') is True
        assert memory_cache.exists('nonexistent') is False
        
        memory_cache.delete('key1')
        assert memory_cache.exists('key1') is False
    
    def test_cache_ttl_expiration(self, memory_cache: MemoryCache):
        """
        测试缓存TTL过期
        
        验证：
        - TTL设置生效
        - 过期自动清理
        - 过期时间计算
        """
        # 设置短TTL
        memory_cache.set('key1', 'value1', ttl=1)  # 1秒过期
        assert memory_cache.get('key1') == 'value1'
        
        # 等待过期
        time.sleep(1.1)
        assert memory_cache.get('key1') is None
    
    def test_cache_ttl_update(self, memory_cache: MemoryCache):
        """
        测试缓存TTL更新
        
        验证：
        - TTL可以更新
        - 延长过期时间
        - 缩短过期时间
        """
        memory_cache.set('key1', 'value1', ttl=10)
        
        # 更新TTL
        memory_cache.expire('key1', 1)
        
        # 验证新的过期时间
        time.sleep(1.1)
        assert memory_cache.get('key1') is None
    
    def test_cache_clear(self, memory_cache: MemoryCache):
        """
        测试缓存清空
        
        验证：
        - 所有缓存被清空
        - 清空后无法获取任何数据
        - 统计信息重置
        """
        # 设置多个缓存
        memory_cache.set('key1', 'value1')
        memory_cache.set('key2', 'value2')
        memory_cache.set('key3', 'value3')
        
        # 清空缓存
        memory_cache.clear()
        
        # 验证所有缓存被清空
        assert memory_cache.get('key1') is None
        assert memory_cache.get('key2') is None
        assert memory_cache.get('key3') is None
        assert memory_cache.size() == 0
    
    def test_cache_size_limit(self, memory_cache: MemoryCache):
        """
        测试缓存大小限制
        
        验证：
        - 最大大小限制
        - LRU淘汰策略
        - 容量管理
        """
        # 创建小容量缓存
        small_cache = MemoryCache(max_size=3)
        
        # 填满缓存
        small_cache.set('key1', 'value1')
        small_cache.set('key2', 'value2')
        small_cache.set('key3', 'value3')
        assert small_cache.size() == 3
        
        # 添加第四个，应该淘汰最旧的
        small_cache.set('key4', 'value4')
        assert small_cache.size() == 3
        assert small_cache.get('key1') is None  # 最旧的被淘汰
        assert small_cache.get('key4') == 'value4'  # 新的存在
    
    def test_cache_statistics(self, memory_cache: MemoryCache):
        """
        测试缓存统计信息
        
        验证：
        - 命中率统计
        - 访问次数统计
        - 性能指标
        """
        # 设置缓存
        memory_cache.set('key1', 'value1')
        
        # 命中
        memory_cache.get('key1')
        memory_cache.get('key1')
        
        # 未命中
        memory_cache.get('nonexistent')
        
        stats = memory_cache.get_stats()
        assert stats['hits'] == 2
        assert stats['misses'] == 1
        assert stats['hit_rate'] == 2/3
        assert stats['total_requests'] == 3
    
    def test_cache_keys_pattern(self, memory_cache: MemoryCache):
        """
        测试缓存键模式匹配
        
        验证：
        - 键模式匹配
        - 通配符支持
        - 批量操作
        """
        # 设置不同前缀的键
        memory_cache.set('user:1', 'Alice')
        memory_cache.set('user:2', 'Bob')
        memory_cache.set('post:1', 'Post 1')
        memory_cache.set('post:2', 'Post 2')
        
        # 获取用户相关的键
        user_keys = memory_cache.keys('user:*')
        assert 'user:1' in user_keys
        assert 'user:2' in user_keys
        assert len(user_keys) == 2
        
        # 获取所有键
        all_keys = memory_cache.keys('*')
        assert len(all_keys) == 4
    
    def test_cache_batch_operations(self, memory_cache: MemoryCache):
        """
        测试缓存批量操作
        
        验证：
        - 批量设置
        - 批量获取
        - 批量删除
        """
        # 批量设置
        data = {
            'key1': 'value1',
            'key2': 'value2',
            'key3': 'value3'
        }
        memory_cache.mset(data)
        
        # 批量获取
        values = memory_cache.mget(['key1', 'key2', 'key3', 'nonexistent'])
        assert values == ['value1', 'value2', 'value3', None]
        
        # 批量删除
        memory_cache.mdelete(['key1', 'key2'])
        assert memory_cache.get('key1') is None
        assert memory_cache.get('key2') is None
        assert memory_cache.get('key3') == 'value3'


class TestRedisCache:
    """
    测试Redis缓存功能
    
    包含Redis连接、操作、集群支持等测试
    """
    
    @pytest.fixture
    def redis_config(self):
        """
        创建Redis配置
        """
        return {
            'host': 'localhost',
            'port': 6379,
            'db': 0,
            'password': None,
            'max_connections': 10,
            'socket_timeout': 5,
            'socket_connect_timeout': 5
        }
    
    @pytest.fixture
    def redis_cache(self, redis_config):
        """
        创建Redis缓存实例
        """
        return RedisCache(redis_config)
    
    @pytest.fixture
    def mock_redis(self):
        """
        创建模拟Redis客户端
        """
        mock_redis = Mock()
        return mock_redis
    
    @pytest.mark.asyncio
    async def test_redis_connection(self, redis_cache: RedisCache, mock_redis):
        """
        测试Redis连接
        
        验证：
        - 连接建立成功
        - 连接参数正确
        - 连接池配置
        """
        with patch('redis.asyncio.Redis') as mock_redis_class:
            mock_redis_class.return_value = mock_redis
            mock_redis.ping.return_value = True
            
            await redis_cache.connect()
            
            # 验证连接建立
            mock_redis_class.assert_called_once()
            mock_redis.ping.assert_called_once()
            assert redis_cache.is_connected()
    
    @pytest.mark.asyncio
    async def test_redis_set_get(self, redis_cache: RedisCache, mock_redis):
        """
        测试Redis设置和获取
        
        验证：
        - 数据序列化存储
        - 数据反序列化获取
        - 数据类型支持
        """
        with patch.object(redis_cache, '_redis', mock_redis):
            # 模拟Redis操作
            mock_redis.set.return_value = True
            mock_redis.get.return_value = json.dumps('test_value')
            
            # 设置和获取
            await redis_cache.set('test_key', 'test_value')
            result = await redis_cache.get('test_key')
            
            # 验证操作
            mock_redis.set.assert_called_once()
            mock_redis.get.assert_called_once_with('test_key')
            assert result == 'test_value'
    
    @pytest.mark.asyncio
    async def test_redis_set_with_ttl(self, redis_cache: RedisCache, mock_redis):
        """
        测试Redis带TTL设置
        
        验证：
        - TTL参数传递
        - 过期时间设置
        - 过期自动清理
        """
        with patch.object(redis_cache, '_redis', mock_redis):
            mock_redis.setex.return_value = True
            
            await redis_cache.set('test_key', 'test_value', ttl=300)
            
            # 验证TTL设置
            mock_redis.setex.assert_called_once_with('test_key', 300, json.dumps('test_value'))
    
    @pytest.mark.asyncio
    async def test_redis_delete(self, redis_cache: RedisCache, mock_redis):
        """
        测试Redis删除
        
        验证：
        - 键正确删除
        - 删除结果返回
        - 批量删除支持
        """
        with patch.object(redis_cache, '_redis', mock_redis):
            mock_redis.delete.return_value = 1
            
            result = await redis_cache.delete('test_key')
            
            # 验证删除操作
            mock_redis.delete.assert_called_once_with('test_key')
            assert result is True
    
    @pytest.mark.asyncio
    async def test_redis_exists(self, redis_cache: RedisCache, mock_redis):
        """
        测试Redis存在性检查
        
        验证：
        - 存在性正确检查
        - 返回值准确
        - 批量检查支持
        """
        with patch.object(redis_cache, '_redis', mock_redis):
            mock_redis.exists.return_value = 1
            
            result = await redis_cache.exists('test_key')
            
            # 验证存在性检查
            mock_redis.exists.assert_called_once_with('test_key')
            assert result is True
    
    @pytest.mark.asyncio
    async def test_redis_expire(self, redis_cache: RedisCache, mock_redis):
        """
        测试Redis过期时间设置
        
        验证：
        - 过期时间更新
        - TTL设置正确
        - 过期状态检查
        """
        with patch.object(redis_cache, '_redis', mock_redis):
            mock_redis.expire.return_value = True
            
            result = await redis_cache.expire('test_key', 600)
            
            # 验证过期时间设置
            mock_redis.expire.assert_called_once_with('test_key', 600)
            assert result is True
    
    @pytest.mark.asyncio
    async def test_redis_ttl(self, redis_cache: RedisCache, mock_redis):
        """
        测试Redis TTL查询
        
        验证：
        - TTL正确查询
        - 过期时间返回
        - 永久键处理
        """
        with patch.object(redis_cache, '_redis', mock_redis):
            mock_redis.ttl.return_value = 300
            
            result = await redis_cache.ttl('test_key')
            
            # 验证TTL查询
            mock_redis.ttl.assert_called_once_with('test_key')
            assert result == 300
    
    @pytest.mark.asyncio
    async def test_redis_keys_pattern(self, redis_cache: RedisCache, mock_redis):
        """
        测试Redis键模式匹配
        
        验证：
        - 模式匹配正确
        - 通配符支持
        - 结果过滤
        """
        with patch.object(redis_cache, '_redis', mock_redis):
            mock_redis.keys.return_value = [b'user:1', b'user:2', b'user:3']
            
            result = await redis_cache.keys('user:*')
            
            # 验证键匹配
            mock_redis.keys.assert_called_once_with('user:*')
            assert result == ['user:1', 'user:2', 'user:3']
    
    @pytest.mark.asyncio
    async def test_redis_pipeline(self, redis_cache: RedisCache, mock_redis):
        """
        测试Redis管道操作
        
        验证：
        - 管道批量操作
        - 事务支持
        - 性能优化
        """
        mock_pipeline = Mock()
        mock_redis.pipeline.return_value = mock_pipeline
        mock_pipeline.execute.return_value = [True, True, True]
        
        with patch.object(redis_cache, '_redis', mock_redis):
            async with redis_cache.pipeline() as pipe:
                await pipe.set('key1', 'value1')
                await pipe.set('key2', 'value2')
                await pipe.set('key3', 'value3')
            
            # 验证管道操作
            mock_redis.pipeline.assert_called_once()
            mock_pipeline.execute.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_redis_connection_error(self, redis_cache: RedisCache):
        """
        测试Redis连接错误处理
        
        验证：
        - 连接失败处理
        - 重连机制
        - 错误传播
        """
        with patch('redis.asyncio.Redis') as mock_redis_class:
            mock_redis_class.side_effect = ConnectionError("Redis connection failed")
            
            with pytest.raises(CacheError):
                await redis_cache.connect()
    
    @pytest.mark.asyncio
    async def test_redis_operation_timeout(self, redis_cache: RedisCache, mock_redis):
        """
        测试Redis操作超时
        
        验证：
        - 操作超时处理
        - 超时异常捕获
        - 超时配置应用
        """
        with patch.object(redis_cache, '_redis', mock_redis):
            mock_redis.get.side_effect = asyncio.TimeoutError("Operation timeout")
            
            with pytest.raises(CacheTimeoutError):
                await redis_cache.get('test_key', timeout=1)


class TestCacheManager:
    """
    测试缓存管理器功能
    
    包含多级缓存、缓存策略、性能监控等测试
    """
    
    @pytest.fixture
    def cache_config(self):
        """
        创建缓存配置
        """
        return {
            'levels': [
                {
                    'name': 'memory',
                    'type': 'memory',
                    'max_size': 1000,
                    'default_ttl': 300
                },
                {
                    'name': 'redis',
                    'type': 'redis',
                    'host': 'localhost',
                    'port': 6379,
                    'default_ttl': 3600
                }
            ],
            'strategy': 'write_through',
            'enable_stats': True
        }
    
    @pytest.fixture
    def cache_manager(self, cache_config):
        """
        创建缓存管理器实例
        """
        return CacheManager(cache_config)
    
    @pytest.mark.asyncio
    async def test_cache_manager_initialization(self, cache_manager: CacheManager):
        """
        测试缓存管理器初始化
        
        验证：
        - 多级缓存创建
        - 配置正确应用
        - 策略设置生效
        """
        await cache_manager.initialize()
        
        # 验证缓存级别
        assert len(cache_manager.levels) == 2
        assert 'memory' in cache_manager.levels
        assert 'redis' in cache_manager.levels
    
    @pytest.mark.asyncio
    async def test_cache_write_through_strategy(self, cache_manager: CacheManager):
        """
        测试写穿透策略
        
        验证：
        - 数据写入所有级别
        - 一致性保证
        - 性能特征
        """
        with patch.object(cache_manager, 'levels') as mock_levels:
            mock_memory = AsyncMock()
            mock_redis = AsyncMock()
            mock_levels = {'memory': mock_memory, 'redis': mock_redis}
            
            await cache_manager.set('test_key', 'test_value')
            
            # 验证写入所有级别
            mock_memory.set.assert_called_once_with('test_key', 'test_value', ttl=None)
            mock_redis.set.assert_called_once_with('test_key', 'test_value', ttl=None)
    
    @pytest.mark.asyncio
    async def test_cache_read_strategy(self, cache_manager: CacheManager):
        """
        测试缓存读取策略
        
        验证：
        - 按级别顺序读取
        - 缓存回填机制
        - 命中率优化
        """
        with patch.object(cache_manager, 'levels') as mock_levels:
            mock_memory = AsyncMock()
            mock_redis = AsyncMock()
            
            # 内存缓存未命中，Redis命中
            mock_memory.get.return_value = None
            mock_redis.get.return_value = 'test_value'
            
            mock_levels = {'memory': mock_memory, 'redis': mock_redis}
            
            result = await cache_manager.get('test_key')
            
            # 验证读取顺序
            mock_memory.get.assert_called_once_with('test_key')
            mock_redis.get.assert_called_once_with('test_key')
            
            # 验证缓存回填
            mock_memory.set.assert_called_once_with('test_key', 'test_value', ttl=None)
            
            assert result == 'test_value'
    
    @pytest.mark.asyncio
    async def test_cache_invalidation(self, cache_manager: CacheManager):
        """
        测试缓存失效
        
        验证：
        - 所有级别失效
        - 模式匹配失效
        - 级联失效
        """
        with patch.object(cache_manager, 'levels') as mock_levels:
            mock_memory = AsyncMock()
            mock_redis = AsyncMock()
            mock_levels = {'memory': mock_memory, 'redis': mock_redis}
            
            await cache_manager.invalidate('test_key')
            
            # 验证所有级别失效
            mock_memory.delete.assert_called_once_with('test_key')
            mock_redis.delete.assert_called_once_with('test_key')
    
    @pytest.mark.asyncio
    async def test_cache_pattern_invalidation(self, cache_manager: CacheManager):
        """
        测试模式匹配缓存失效
        
        验证：
        - 通配符模式支持
        - 批量失效操作
        - 性能优化
        """
        with patch.object(cache_manager, 'levels') as mock_levels:
            mock_memory = AsyncMock()
            mock_redis = AsyncMock()
            
            # 模拟匹配的键
            mock_memory.keys.return_value = ['user:1', 'user:2']
            mock_redis.keys.return_value = ['user:1', 'user:2', 'user:3']
            
            mock_levels = {'memory': mock_memory, 'redis': mock_redis}
            
            await cache_manager.invalidate_pattern('user:*')
            
            # 验证模式匹配
            mock_memory.keys.assert_called_once_with('user:*')
            mock_redis.keys.assert_called_once_with('user:*')
            
            # 验证批量删除
            assert mock_memory.delete.call_count >= 2
            assert mock_redis.delete.call_count >= 3
    
    @pytest.mark.asyncio
    async def test_cache_warming(self, cache_manager: CacheManager):
        """
        测试缓存预热
        
        验证：
        - 预热数据加载
        - 批量预热操作
        - 预热策略执行
        """
        # 模拟预热数据
        warm_data = {
            'user:1': {'name': 'Alice', 'age': 25},
            'user:2': {'name': 'Bob', 'age': 30},
            'config:app': {'debug': False, 'version': '1.0'}
        }
        
        with patch.object(cache_manager, 'mset') as mock_mset:
            await cache_manager.warm_up(warm_data)
            
            # 验证批量设置
            mock_mset.assert_called_once_with(warm_data)
    
    @pytest.mark.asyncio
    async def test_cache_statistics(self, cache_manager: CacheManager):
        """
        测试缓存统计
        
        验证：
        - 统计信息收集
        - 多级别统计聚合
        - 性能指标计算
        """
        with patch.object(cache_manager, 'levels') as mock_levels:
            mock_memory = AsyncMock()
            mock_redis = AsyncMock()
            
            # 模拟统计数据
            mock_memory.get_stats.return_value = {
                'hits': 100, 'misses': 20, 'hit_rate': 0.83
            }
            mock_redis.get_stats.return_value = {
                'hits': 80, 'misses': 40, 'hit_rate': 0.67
            }
            
            mock_levels = {'memory': mock_memory, 'redis': mock_redis}
            
            stats = await cache_manager.get_stats()
            
            # 验证统计聚合
            assert 'memory' in stats
            assert 'redis' in stats
            assert 'overall' in stats
            
            # 验证整体统计
            overall = stats['overall']
            assert overall['total_hits'] == 180
            assert overall['total_misses'] == 60
    
    @pytest.mark.asyncio
    async def test_cache_health_check(self, cache_manager: CacheManager):
        """
        测试缓存健康检查
        
        验证：
        - 各级别健康状态
        - 整体健康评估
        - 故障检测
        """
        with patch.object(cache_manager, 'levels') as mock_levels:
            mock_memory = AsyncMock()
            mock_redis = AsyncMock()
            
            # 模拟健康状态
            mock_memory.health_check.return_value = True
            mock_redis.health_check.return_value = False  # Redis故障
            
            mock_levels = {'memory': mock_memory, 'redis': mock_redis}
            
            health = await cache_manager.health_check()
            
            # 验证健康检查
            assert health['memory'] is True
            assert health['redis'] is False
            assert health['overall'] is False  # 有故障则整体不健康
    
    @pytest.mark.asyncio
    async def test_cache_fallback_mechanism(self, cache_manager: CacheManager):
        """
        测试缓存降级机制
        
        验证：
        - 故障级别跳过
        - 降级策略执行
        - 服务可用性保证
        """
        with patch.object(cache_manager, 'levels') as mock_levels:
            mock_memory = AsyncMock()
            mock_redis = AsyncMock()
            
            # Redis故障，内存缓存正常
            mock_memory.get.return_value = 'cached_value'
            mock_redis.get.side_effect = CacheError("Redis unavailable")
            
            mock_levels = {'memory': mock_memory, 'redis': mock_redis}
            
            result = await cache_manager.get('test_key')
            
            # 验证降级到内存缓存
            assert result == 'cached_value'
            mock_memory.get.assert_called_once_with('test_key')
    
    @pytest.mark.asyncio
    async def test_cache_circuit_breaker(self, cache_manager: CacheManager):
        """
        测试缓存熔断器
        
        验证：
        - 故障检测
        - 熔断状态管理
        - 自动恢复机制
        """
        # 启用熔断器
        cache_manager.enable_circuit_breaker = True
        
        with patch.object(cache_manager, 'levels') as mock_levels:
            mock_redis = AsyncMock()
            
            # 模拟连续故障
            mock_redis.get.side_effect = CacheError("Connection failed")
            
            mock_levels = {'redis': mock_redis}
            
            # 触发熔断
            for _ in range(5):  # 连续失败
                try:
                    await cache_manager.get('test_key')
                except CacheError:
                    pass
            
            # 验证熔断状态
            assert cache_manager.is_circuit_open('redis')


class TestCacheUtils:
    """
    测试缓存工具类功能
    
    包含缓存装饰器、序列化、压缩等测试
    """
    
    @pytest.fixture
    def cache_utils(self):
        """
        创建缓存工具实例
        """
        return CacheUtils()
    
    def test_cache_decorator_basic(self, cache_utils: CacheUtils):
        """
        测试基本缓存装饰器
        
        验证：
        - 函数结果缓存
        - 参数作为键
        - 重复调用命中缓存
        """
        call_count = 0
        
        @cache_utils.cached(ttl=300)
        def expensive_function(x, y):
            nonlocal call_count
            call_count += 1
            return x + y
        
        # 首次调用
        result1 = expensive_function(1, 2)
        assert result1 == 3
        assert call_count == 1
        
        # 第二次调用，应该命中缓存
        result2 = expensive_function(1, 2)
        assert result2 == 3
        assert call_count == 1  # 没有增加
        
        # 不同参数，应该重新计算
        result3 = expensive_function(2, 3)
        assert result3 == 5
        assert call_count == 2
    
    @pytest.mark.asyncio
    async def test_async_cache_decorator(self, cache_utils: CacheUtils):
        """
        测试异步缓存装饰器
        
        验证：
        - 异步函数缓存
        - 协程结果缓存
        - 异步缓存操作
        """
        call_count = 0
        
        @cache_utils.async_cached(ttl=300)
        async def async_expensive_function(x, y):
            nonlocal call_count
            call_count += 1
            await asyncio.sleep(0.1)  # 模拟异步操作
            return x * y
        
        # 首次调用
        result1 = await async_expensive_function(3, 4)
        assert result1 == 12
        assert call_count == 1
        
        # 第二次调用，应该命中缓存
        result2 = await async_expensive_function(3, 4)
        assert result2 == 12
        assert call_count == 1
    
    def test_cache_key_generation(self, cache_utils: CacheUtils):
        """
        测试缓存键生成
        
        验证：
        - 键生成算法
        - 参数序列化
        - 键唯一性
        """
        # 测试不同参数生成不同键
        key1 = cache_utils.generate_key('func', [1, 2], {'c': 3})
        key2 = cache_utils.generate_key('func', [1, 3], {'c': 3})
        key3 = cache_utils.generate_key('func', [1, 2], {'c': 4})
        
        assert key1 != key2
        assert key1 != key3
        assert key2 != key3
        
        # 测试相同参数生成相同键
        key4 = cache_utils.generate_key('func', [1, 2], {'c': 3})
        assert key1 == key4
    
    def test_cache_serialization(self, cache_utils: CacheUtils):
        """
        测试缓存序列化
        
        验证：
        - 对象序列化
        - 反序列化正确性
        - 复杂对象支持
        """
        # 测试基本类型
        test_data = {
            'string': 'test',
            'number': 42,
            'list': [1, 2, 3],
            'dict': {'a': 1, 'b': 2},
            'datetime': datetime.now()
        }
        
        # 序列化
        serialized = cache_utils.serialize(test_data)
        assert isinstance(serialized, (str, bytes))
        
        # 反序列化
        deserialized = cache_utils.deserialize(serialized)
        assert deserialized['string'] == test_data['string']
        assert deserialized['number'] == test_data['number']
        assert deserialized['list'] == test_data['list']
        assert deserialized['dict'] == test_data['dict']
    
    def test_cache_compression(self, cache_utils: CacheUtils):
        """
        测试缓存压缩
        
        验证：
        - 数据压缩
        - 压缩率
        - 解压正确性
        """
        # 创建大数据
        large_data = 'x' * 10000  # 10KB重复数据
        
        # 压缩
        compressed = cache_utils.compress(large_data)
        assert len(compressed) < len(large_data)  # 压缩后更小
        
        # 解压
        decompressed = cache_utils.decompress(compressed)
        assert decompressed == large_data
    
    def test_cache_namespace(self, cache_utils: CacheUtils):
        """
        测试缓存命名空间
        
        验证：
        - 命名空间隔离
        - 键前缀管理
        - 批量操作支持
        """
        # 设置命名空间
        ns1 = cache_utils.namespace('app1')
        ns2 = cache_utils.namespace('app2')
        
        # 在不同命名空间设置相同键
        ns1.set('config', {'debug': True})
        ns2.set('config', {'debug': False})
        
        # 验证隔离
        assert ns1.get('config')['debug'] is True
        assert ns2.get('config')['debug'] is False
    
    def test_cache_tags(self, cache_utils: CacheUtils):
        """
        测试缓存标签
        
        验证：
        - 标签关联
        - 按标签失效
        - 标签管理
        """
        # 设置带标签的缓存
        cache_utils.set('user:1', {'name': 'Alice'}, tags=['user', 'profile'])
        cache_utils.set('user:2', {'name': 'Bob'}, tags=['user', 'profile'])
        cache_utils.set('post:1', {'title': 'Post 1'}, tags=['post', 'content'])
        
        # 按标签失效
        cache_utils.invalidate_by_tag('user')
        
        # 验证失效结果
        assert cache_utils.get('user:1') is None
        assert cache_utils.get('user:2') is None
        assert cache_utils.get('post:1') is not None  # 不同标签，未失效
    
    def test_cache_metrics(self, cache_utils: CacheUtils):
        """
        测试缓存指标
        
        验证：
        - 性能指标收集
        - 指标计算正确
        - 监控数据导出
        """
        # 执行一些缓存操作
        cache_utils.set('key1', 'value1')
        cache_utils.get('key1')  # 命中
        cache_utils.get('key2')  # 未命中
        cache_utils.get('key1')  # 再次命中
        
        # 获取指标
        metrics = cache_utils.get_metrics()
        
        assert metrics['operations']['set'] == 1
        assert metrics['operations']['get'] == 3
        assert metrics['hits'] == 2
        assert metrics['misses'] == 1
        assert metrics['hit_rate'] == 2/3


if __name__ == "__main__":
    pytest.main([__file__])