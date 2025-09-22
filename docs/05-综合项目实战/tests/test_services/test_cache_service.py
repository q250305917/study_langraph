"""缓存服务测试

测试缓存服务的核心功能，包括数据存储、获取、删除、过期等。
"""

import pytest
import json
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock
from typing import Any, Dict, List, Optional
from datetime import datetime, timedelta

from src.services.cache_service import CacheService
from src.core.exceptions import CacheServiceError
from src.core.config import settings


class TestCacheService:
    """缓存服务测试类"""
    
    @pytest.fixture
    def cache_service(self):
        """创建缓存服务实例"""
        return CacheService()
    
    @pytest.fixture
    def sample_data(self):
        """创建示例数据"""
        return {
            "user_id": 123,
            "username": "testuser",
            "email": "test@example.com",
            "created_at": "2024-01-01T00:00:00Z",
            "preferences": {
                "theme": "dark",
                "language": "en"
            }
        }
    
    @pytest.fixture
    def mock_redis(self):
        """创建模拟Redis客户端"""
        mock_redis = MagicMock()
        mock_redis.ping = AsyncMock(return_value=True)
        mock_redis.get = AsyncMock(return_value=None)
        mock_redis.set = AsyncMock(return_value=True)
        mock_redis.delete = AsyncMock(return_value=1)
        mock_redis.exists = AsyncMock(return_value=1)
        mock_redis.expire = AsyncMock(return_value=True)
        mock_redis.ttl = AsyncMock(return_value=3600)
        mock_redis.keys = AsyncMock(return_value=[])
        mock_redis.flushdb = AsyncMock(return_value=True)
        mock_redis.info = AsyncMock(return_value={"used_memory": 1024})
        return mock_redis
    
    @pytest.mark.asyncio
    async def test_initialize_service_success(self, cache_service: CacheService, mock_redis):
        """测试服务初始化成功"""
        with patch('redis.asyncio.from_url') as mock_from_url:
            mock_from_url.return_value = mock_redis
            
            await cache_service.initialize()
        
        assert cache_service.redis is not None
        mock_from_url.assert_called_once_with(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True
        )
        mock_redis.ping.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_initialize_service_connection_failure(self, cache_service: CacheService):
        """测试服务初始化连接失败"""
        with patch('redis.asyncio.from_url') as mock_from_url:
            mock_redis = MagicMock()
            mock_redis.ping = AsyncMock(side_effect=Exception("Connection failed"))
            mock_from_url.return_value = mock_redis
            
            with pytest.raises(CacheServiceError) as exc_info:
                await cache_service.initialize()
            
            assert "缓存服务初始化失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_set_success(self, cache_service: CacheService, mock_redis, sample_data):
        """测试设置缓存成功"""
        cache_service.redis = mock_redis
        key = "user:123"
        
        result = await cache_service.set(key, sample_data, ttl=3600)
        
        assert result is True
        mock_redis.set.assert_called_once_with(
            key,
            json.dumps(sample_data, ensure_ascii=False),
            ex=3600
        )
    
    @pytest.mark.asyncio
    async def test_set_without_ttl(self, cache_service: CacheService, mock_redis, sample_data):
        """测试设置缓存不指定TTL"""
        cache_service.redis = mock_redis
        key = "user:123"
        
        result = await cache_service.set(key, sample_data)
        
        assert result is True
        mock_redis.set.assert_called_once_with(
            key,
            json.dumps(sample_data, ensure_ascii=False),
            ex=None
        )
    
    @pytest.mark.asyncio
    async def test_set_redis_error(self, cache_service: CacheService, mock_redis, sample_data):
        """测试设置缓存Redis错误"""
        cache_service.redis = mock_redis
        mock_redis.set = AsyncMock(side_effect=Exception("Redis error"))
        
        with pytest.raises(CacheServiceError) as exc_info:
            await cache_service.set("key", sample_data)
        
        assert "缓存设置失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_get_success(self, cache_service: CacheService, mock_redis, sample_data):
        """测试获取缓存成功"""
        cache_service.redis = mock_redis
        key = "user:123"
        mock_redis.get = AsyncMock(return_value=json.dumps(sample_data))
        
        result = await cache_service.get(key)
        
        assert result == sample_data
        mock_redis.get.assert_called_once_with(key)
    
    @pytest.mark.asyncio
    async def test_get_not_found(self, cache_service: CacheService, mock_redis):
        """测试获取不存在的缓存"""
        cache_service.redis = mock_redis
        key = "nonexistent:key"
        mock_redis.get = AsyncMock(return_value=None)
        
        result = await cache_service.get(key)
        
        assert result is None
        mock_redis.get.assert_called_once_with(key)
    
    @pytest.mark.asyncio
    async def test_get_with_default(self, cache_service: CacheService, mock_redis):
        """测试获取缓存使用默认值"""
        cache_service.redis = mock_redis
        key = "nonexistent:key"
        default_value = {"default": True}
        mock_redis.get = AsyncMock(return_value=None)
        
        result = await cache_service.get(key, default=default_value)
        
        assert result == default_value
    
    @pytest.mark.asyncio
    async def test_get_invalid_json(self, cache_service: CacheService, mock_redis):
        """测试获取无效JSON缓存"""
        cache_service.redis = mock_redis
        key = "invalid:json"
        mock_redis.get = AsyncMock(return_value="invalid json")
        
        with pytest.raises(CacheServiceError) as exc_info:
            await cache_service.get(key)
        
        assert "缓存数据解析失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_get_redis_error(self, cache_service: CacheService, mock_redis):
        """测试获取缓存Redis错误"""
        cache_service.redis = mock_redis
        mock_redis.get = AsyncMock(side_effect=Exception("Redis error"))
        
        with pytest.raises(CacheServiceError) as exc_info:
            await cache_service.get("key")
        
        assert "缓存获取失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_delete_success(self, cache_service: CacheService, mock_redis):
        """测试删除缓存成功"""
        cache_service.redis = mock_redis
        key = "user:123"
        mock_redis.delete = AsyncMock(return_value=1)
        
        result = await cache_service.delete(key)
        
        assert result is True
        mock_redis.delete.assert_called_once_with(key)
    
    @pytest.mark.asyncio
    async def test_delete_not_found(self, cache_service: CacheService, mock_redis):
        """测试删除不存在的缓存"""
        cache_service.redis = mock_redis
        key = "nonexistent:key"
        mock_redis.delete = AsyncMock(return_value=0)
        
        result = await cache_service.delete(key)
        
        assert result is False
        mock_redis.delete.assert_called_once_with(key)
    
    @pytest.mark.asyncio
    async def test_delete_multiple_keys(self, cache_service: CacheService, mock_redis):
        """测试删除多个缓存键"""
        cache_service.redis = mock_redis
        keys = ["user:123", "user:456", "user:789"]
        mock_redis.delete = AsyncMock(return_value=3)
        
        result = await cache_service.delete(*keys)
        
        assert result is True
        mock_redis.delete.assert_called_once_with(*keys)
    
    @pytest.mark.asyncio
    async def test_delete_redis_error(self, cache_service: CacheService, mock_redis):
        """测试删除缓存Redis错误"""
        cache_service.redis = mock_redis
        mock_redis.delete = AsyncMock(side_effect=Exception("Redis error"))
        
        with pytest.raises(CacheServiceError) as exc_info:
            await cache_service.delete("key")
        
        assert "缓存删除失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_exists_true(self, cache_service: CacheService, mock_redis):
        """测试检查缓存存在"""
        cache_service.redis = mock_redis
        key = "user:123"
        mock_redis.exists = AsyncMock(return_value=1)
        
        result = await cache_service.exists(key)
        
        assert result is True
        mock_redis.exists.assert_called_once_with(key)
    
    @pytest.mark.asyncio
    async def test_exists_false(self, cache_service: CacheService, mock_redis):
        """测试检查缓存不存在"""
        cache_service.redis = mock_redis
        key = "nonexistent:key"
        mock_redis.exists = AsyncMock(return_value=0)
        
        result = await cache_service.exists(key)
        
        assert result is False
        mock_redis.exists.assert_called_once_with(key)
    
    @pytest.mark.asyncio
    async def test_exists_redis_error(self, cache_service: CacheService, mock_redis):
        """测试检查缓存存在Redis错误"""
        cache_service.redis = mock_redis
        mock_redis.exists = AsyncMock(side_effect=Exception("Redis error"))
        
        with pytest.raises(CacheServiceError) as exc_info:
            await cache_service.exists("key")
        
        assert "缓存存在性检查失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_expire_success(self, cache_service: CacheService, mock_redis):
        """测试设置缓存过期时间成功"""
        cache_service.redis = mock_redis
        key = "user:123"
        ttl = 3600
        mock_redis.expire = AsyncMock(return_value=True)
        
        result = await cache_service.expire(key, ttl)
        
        assert result is True
        mock_redis.expire.assert_called_once_with(key, ttl)
    
    @pytest.mark.asyncio
    async def test_expire_key_not_found(self, cache_service: CacheService, mock_redis):
        """测试设置不存在键的过期时间"""
        cache_service.redis = mock_redis
        key = "nonexistent:key"
        ttl = 3600
        mock_redis.expire = AsyncMock(return_value=False)
        
        result = await cache_service.expire(key, ttl)
        
        assert result is False
        mock_redis.expire.assert_called_once_with(key, ttl)
    
    @pytest.mark.asyncio
    async def test_expire_redis_error(self, cache_service: CacheService, mock_redis):
        """测试设置过期时间Redis错误"""
        cache_service.redis = mock_redis
        mock_redis.expire = AsyncMock(side_effect=Exception("Redis error"))
        
        with pytest.raises(CacheServiceError) as exc_info:
            await cache_service.expire("key", 3600)
        
        assert "缓存过期时间设置失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_ttl_success(self, cache_service: CacheService, mock_redis):
        """测试获取缓存TTL成功"""
        cache_service.redis = mock_redis
        key = "user:123"
        mock_redis.ttl = AsyncMock(return_value=3600)
        
        result = await cache_service.ttl(key)
        
        assert result == 3600
        mock_redis.ttl.assert_called_once_with(key)
    
    @pytest.mark.asyncio
    async def test_ttl_key_not_found(self, cache_service: CacheService, mock_redis):
        """测试获取不存在键的TTL"""
        cache_service.redis = mock_redis
        key = "nonexistent:key"
        mock_redis.ttl = AsyncMock(return_value=-2)  # Redis返回-2表示键不存在
        
        result = await cache_service.ttl(key)
        
        assert result == -2
        mock_redis.ttl.assert_called_once_with(key)
    
    @pytest.mark.asyncio
    async def test_ttl_no_expiration(self, cache_service: CacheService, mock_redis):
        """测试获取无过期时间键的TTL"""
        cache_service.redis = mock_redis
        key = "persistent:key"
        mock_redis.ttl = AsyncMock(return_value=-1)  # Redis返回-1表示键存在但无过期时间
        
        result = await cache_service.ttl(key)
        
        assert result == -1
        mock_redis.ttl.assert_called_once_with(key)
    
    @pytest.mark.asyncio
    async def test_ttl_redis_error(self, cache_service: CacheService, mock_redis):
        """测试获取TTL Redis错误"""
        cache_service.redis = mock_redis
        mock_redis.ttl = AsyncMock(side_effect=Exception("Redis error"))
        
        with pytest.raises(CacheServiceError) as exc_info:
            await cache_service.ttl("key")
        
        assert "缓存TTL获取失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_keys_success(self, cache_service: CacheService, mock_redis):
        """测试获取匹配键成功"""
        cache_service.redis = mock_redis
        pattern = "user:*"
        expected_keys = ["user:123", "user:456", "user:789"]
        mock_redis.keys = AsyncMock(return_value=expected_keys)
        
        result = await cache_service.keys(pattern)
        
        assert result == expected_keys
        mock_redis.keys.assert_called_once_with(pattern)
    
    @pytest.mark.asyncio
    async def test_keys_no_matches(self, cache_service: CacheService, mock_redis):
        """测试获取匹配键无结果"""
        cache_service.redis = mock_redis
        pattern = "nonexistent:*"
        mock_redis.keys = AsyncMock(return_value=[])
        
        result = await cache_service.keys(pattern)
        
        assert result == []
        mock_redis.keys.assert_called_once_with(pattern)
    
    @pytest.mark.asyncio
    async def test_keys_redis_error(self, cache_service: CacheService, mock_redis):
        """测试获取匹配键Redis错误"""
        cache_service.redis = mock_redis
        mock_redis.keys = AsyncMock(side_effect=Exception("Redis error"))
        
        with pytest.raises(CacheServiceError) as exc_info:
            await cache_service.keys("pattern")
        
        assert "缓存键查询失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_clear_success(self, cache_service: CacheService, mock_redis):
        """测试清空缓存成功"""
        cache_service.redis = mock_redis
        mock_redis.flushdb = AsyncMock(return_value=True)
        
        result = await cache_service.clear()
        
        assert result is True
        mock_redis.flushdb.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_clear_redis_error(self, cache_service: CacheService, mock_redis):
        """测试清空缓存Redis错误"""
        cache_service.redis = mock_redis
        mock_redis.flushdb = AsyncMock(side_effect=Exception("Redis error"))
        
        with pytest.raises(CacheServiceError) as exc_info:
            await cache_service.clear()
        
        assert "缓存清空失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_mget_success(self, cache_service: CacheService, mock_redis, sample_data):
        """测试批量获取缓存成功"""
        cache_service.redis = mock_redis
        keys = ["user:123", "user:456", "user:789"]
        values = [
            json.dumps(sample_data),
            json.dumps({"user_id": 456}),
            None  # 不存在的键
        ]
        mock_redis.mget = AsyncMock(return_value=values)
        
        result = await cache_service.mget(keys)
        
        assert len(result) == 3
        assert result[0] == sample_data
        assert result[1] == {"user_id": 456}
        assert result[2] is None
        
        mock_redis.mget.assert_called_once_with(keys)
    
    @pytest.mark.asyncio
    async def test_mget_empty_keys(self, cache_service: CacheService, mock_redis):
        """测试批量获取空键列表"""
        cache_service.redis = mock_redis
        
        result = await cache_service.mget([])
        
        assert result == []
        mock_redis.mget.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_mget_redis_error(self, cache_service: CacheService, mock_redis):
        """测试批量获取缓存Redis错误"""
        cache_service.redis = mock_redis
        mock_redis.mget = AsyncMock(side_effect=Exception("Redis error"))
        
        with pytest.raises(CacheServiceError) as exc_info:
            await cache_service.mget(["key1", "key2"])
        
        assert "批量缓存获取失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_mset_success(self, cache_service: CacheService, mock_redis, sample_data):
        """测试批量设置缓存成功"""
        cache_service.redis = mock_redis
        data = {
            "user:123": sample_data,
            "user:456": {"user_id": 456},
            "user:789": {"user_id": 789}
        }
        mock_redis.mset = AsyncMock(return_value=True)
        
        result = await cache_service.mset(data, ttl=3600)
        
        assert result is True
        
        # 验证mset调用
        mock_redis.mset.assert_called_once()
        call_args = mock_redis.mset.call_args[0][0]
        
        # 验证数据被正确序列化
        for key, value in data.items():
            assert call_args[key] == json.dumps(value, ensure_ascii=False)
        
        # 验证TTL设置
        if mock_redis.expire.call_count > 0:
            assert mock_redis.expire.call_count == len(data)
    
    @pytest.mark.asyncio
    async def test_mset_without_ttl(self, cache_service: CacheService, mock_redis):
        """测试批量设置缓存不指定TTL"""
        cache_service.redis = mock_redis
        data = {"key1": "value1", "key2": "value2"}
        mock_redis.mset = AsyncMock(return_value=True)
        
        result = await cache_service.mset(data)
        
        assert result is True
        mock_redis.mset.assert_called_once()
        mock_redis.expire.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_mset_empty_data(self, cache_service: CacheService, mock_redis):
        """测试批量设置空数据"""
        cache_service.redis = mock_redis
        
        result = await cache_service.mset({})
        
        assert result is True
        mock_redis.mset.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_mset_redis_error(self, cache_service: CacheService, mock_redis):
        """测试批量设置缓存Redis错误"""
        cache_service.redis = mock_redis
        mock_redis.mset = AsyncMock(side_effect=Exception("Redis error"))
        
        with pytest.raises(CacheServiceError) as exc_info:
            await cache_service.mset({"key": "value"})
        
        assert "批量缓存设置失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_increment_success(self, cache_service: CacheService, mock_redis):
        """测试递增计数器成功"""
        cache_service.redis = mock_redis
        key = "counter:views"
        mock_redis.incr = AsyncMock(return_value=5)
        
        result = await cache_service.increment(key, amount=2)
        
        assert result == 5
        mock_redis.incr.assert_called_once_with(key, 2)
    
    @pytest.mark.asyncio
    async def test_increment_default_amount(self, cache_service: CacheService, mock_redis):
        """测试递增计数器默认步长"""
        cache_service.redis = mock_redis
        key = "counter:clicks"
        mock_redis.incr = AsyncMock(return_value=1)
        
        result = await cache_service.increment(key)
        
        assert result == 1
        mock_redis.incr.assert_called_once_with(key, 1)
    
    @pytest.mark.asyncio
    async def test_increment_redis_error(self, cache_service: CacheService, mock_redis):
        """测试递增计数器Redis错误"""
        cache_service.redis = mock_redis
        mock_redis.incr = AsyncMock(side_effect=Exception("Redis error"))
        
        with pytest.raises(CacheServiceError) as exc_info:
            await cache_service.increment("key")
        
        assert "计数器递增失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_decrement_success(self, cache_service: CacheService, mock_redis):
        """测试递减计数器成功"""
        cache_service.redis = mock_redis
        key = "counter:stock"
        mock_redis.decr = AsyncMock(return_value=8)
        
        result = await cache_service.decrement(key, amount=2)
        
        assert result == 8
        mock_redis.decr.assert_called_once_with(key, 2)
    
    @pytest.mark.asyncio
    async def test_decrement_default_amount(self, cache_service: CacheService, mock_redis):
        """测试递减计数器默认步长"""
        cache_service.redis = mock_redis
        key = "counter:remaining"
        mock_redis.decr = AsyncMock(return_value=9)
        
        result = await cache_service.decrement(key)
        
        assert result == 9
        mock_redis.decr.assert_called_once_with(key, 1)
    
    @pytest.mark.asyncio
    async def test_decrement_redis_error(self, cache_service: CacheService, mock_redis):
        """测试递减计数器Redis错误"""
        cache_service.redis = mock_redis
        mock_redis.decr = AsyncMock(side_effect=Exception("Redis error"))
        
        with pytest.raises(CacheServiceError) as exc_info:
            await cache_service.decrement("key")
        
        assert "计数器递减失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_get_or_set_cache_hit(self, cache_service: CacheService, mock_redis, sample_data):
        """测试获取或设置缓存命中"""
        cache_service.redis = mock_redis
        key = "user:123"
        mock_redis.get = AsyncMock(return_value=json.dumps(sample_data))
        
        async def fetch_function():
            return {"fetched": True}
        
        result = await cache_service.get_or_set(key, fetch_function, ttl=3600)
        
        assert result == sample_data
        mock_redis.get.assert_called_once_with(key)
        mock_redis.set.assert_not_called()  # 不应该调用set，因为缓存命中
    
    @pytest.mark.asyncio
    async def test_get_or_set_cache_miss(self, cache_service: CacheService, mock_redis):
        """测试获取或设置缓存未命中"""
        cache_service.redis = mock_redis
        key = "user:456"
        fetched_data = {"user_id": 456, "fetched": True}
        
        mock_redis.get = AsyncMock(return_value=None)
        mock_redis.set = AsyncMock(return_value=True)
        
        async def fetch_function():
            return fetched_data
        
        result = await cache_service.get_or_set(key, fetch_function, ttl=3600)
        
        assert result == fetched_data
        mock_redis.get.assert_called_once_with(key)
        mock_redis.set.assert_called_once_with(
            key,
            json.dumps(fetched_data, ensure_ascii=False),
            ex=3600
        )
    
    @pytest.mark.asyncio
    async def test_get_or_set_fetch_function_error(self, cache_service: CacheService, mock_redis):
        """测试获取或设置缓存获取函数错误"""
        cache_service.redis = mock_redis
        key = "user:error"
        mock_redis.get = AsyncMock(return_value=None)
        
        async def fetch_function():
            raise Exception("Fetch error")
        
        with pytest.raises(Exception) as exc_info:
            await cache_service.get_or_set(key, fetch_function)
        
        assert "Fetch error" in str(exc_info.value)
        mock_redis.set.assert_not_called()  # 获取失败时不应该设置缓存
    
    @pytest.mark.asyncio
    async def test_health_check_success(self, cache_service: CacheService, mock_redis):
        """测试健康检查成功"""
        cache_service.redis = mock_redis
        mock_redis.ping = AsyncMock(return_value=True)
        mock_redis.info = AsyncMock(return_value={
            "used_memory": 1024,
            "connected_clients": 5,
            "total_commands_processed": 1000
        })
        
        result = await cache_service.health_check()
        
        assert result['status'] == 'healthy'
        assert result['service'] == 'cache_service'
        assert 'memory_usage' in result
        assert 'connected_clients' in result
        assert 'total_commands' in result
        assert 'timestamp' in result
        
        mock_redis.ping.assert_called_once()
        mock_redis.info.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_health_check_failure(self, cache_service: CacheService, mock_redis):
        """测试健康检查失败"""
        cache_service.redis = mock_redis
        mock_redis.ping = AsyncMock(side_effect=Exception("Connection failed"))
        
        result = await cache_service.health_check()
        
        assert result['status'] == 'unhealthy'
        assert result['service'] == 'cache_service'
        assert 'error' in result
        assert 'timestamp' in result
    
    @pytest.mark.asyncio
    async def test_cleanup_success(self, cache_service: CacheService, mock_redis):
        """测试清理资源成功"""
        cache_service.redis = mock_redis
        mock_redis.close = AsyncMock()
        
        result = await cache_service.cleanup()
        
        assert result is True
        mock_redis.close.assert_called_once()
        assert cache_service.redis is None
    
    @pytest.mark.asyncio
    async def test_cleanup_no_redis(self, cache_service: CacheService):
        """测试清理无Redis连接的服务"""
        cache_service.redis = None
        
        result = await cache_service.cleanup()
        
        assert result is True
    
    @pytest.mark.asyncio
    async def test_get_stats_success(self, cache_service: CacheService, mock_redis):
        """测试获取缓存统计信息成功"""
        cache_service.redis = mock_redis
        mock_redis.info = AsyncMock(return_value={
            "used_memory": 2048,
            "used_memory_human": "2.00K",
            "connected_clients": 10,
            "total_commands_processed": 5000,
            "keyspace_hits": 800,
            "keyspace_misses": 200,
            "expired_keys": 50,
            "evicted_keys": 10
        })
        mock_redis.dbsize = AsyncMock(return_value=100)
        
        stats = await cache_service.get_stats()
        
        assert stats['memory_usage'] == 2048
        assert stats['memory_usage_human'] == "2.00K"
        assert stats['connected_clients'] == 10
        assert stats['total_commands'] == 5000
        assert stats['hit_rate'] == 0.8  # 800 / (800 + 200)
        assert stats['total_keys'] == 100
        assert stats['expired_keys'] == 50
        assert stats['evicted_keys'] == 10
        
        mock_redis.info.assert_called_once()
        mock_redis.dbsize.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_stats_zero_requests(self, cache_service: CacheService, mock_redis):
        """测试获取统计信息零请求情况"""
        cache_service.redis = mock_redis
        mock_redis.info = AsyncMock(return_value={
            "used_memory": 1024,
            "connected_clients": 1,
            "total_commands_processed": 0,
            "keyspace_hits": 0,
            "keyspace_misses": 0,
            "expired_keys": 0,
            "evicted_keys": 0
        })
        mock_redis.dbsize = AsyncMock(return_value=0)
        
        stats = await cache_service.get_stats()
        
        assert stats['hit_rate'] == 0.0  # 避免除零错误
        assert stats['total_keys'] == 0
    
    @pytest.mark.asyncio
    async def test_get_stats_redis_error(self, cache_service: CacheService, mock_redis):
        """测试获取统计信息Redis错误"""
        cache_service.redis = mock_redis
        mock_redis.info = AsyncMock(side_effect=Exception("Redis error"))
        
        with pytest.raises(CacheServiceError) as exc_info:
            await cache_service.get_stats()
        
        assert "缓存统计信息获取失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_concurrent_operations(self, cache_service: CacheService, mock_redis, sample_data):
        """测试并发操作"""
        cache_service.redis = mock_redis
        
        # 模拟并发设置和获取操作
        mock_redis.set = AsyncMock(return_value=True)
        mock_redis.get = AsyncMock(return_value=json.dumps(sample_data))
        
        # 并发执行多个操作
        tasks = []
        for i in range(10):
            tasks.append(cache_service.set(f"key:{i}", sample_data))
            tasks.append(cache_service.get(f"key:{i}"))
        
        results = await asyncio.gather(*tasks)
        
        # 验证所有操作都成功完成
        set_results = results[::2]  # 偶数索引是set操作结果
        get_results = results[1::2]  # 奇数索引是get操作结果
        
        assert all(result is True for result in set_results)
        assert all(result == sample_data for result in get_results)
        
        # 验证并发调用次数
        assert mock_redis.set.call_count == 10
        assert mock_redis.get.call_count == 10
    
    @pytest.mark.asyncio
    async def test_cache_key_validation(self, cache_service: CacheService):
        """测试缓存键验证"""
        # 测试空键
        with pytest.raises(CacheServiceError) as exc_info:
            await cache_service.set("", "value")
        assert "缓存键不能为空" in str(exc_info.value)
        
        # 测试None键
        with pytest.raises(CacheServiceError) as exc_info:
            await cache_service.set(None, "value")
        assert "缓存键不能为空" in str(exc_info.value)
        
        # 测试过长的键
        long_key = "x" * 1000
        with pytest.raises(CacheServiceError) as exc_info:
            await cache_service.set(long_key, "value")
        assert "缓存键长度超出限制" in str(exc_info.value)
    
    def test_serialize_data_success(self, cache_service: CacheService, sample_data):
        """测试数据序列化成功"""
        result = cache_service._serialize_data(sample_data)
        
        assert isinstance(result, str)
        assert json.loads(result) == sample_data
    
    def test_serialize_data_complex_types(self, cache_service: CacheService):
        """测试复杂类型数据序列化"""
        data = {
            "datetime": datetime.now().isoformat(),
            "list": [1, 2, 3],
            "nested": {"key": "value"},
            "boolean": True,
            "null": None
        }
        
        result = cache_service._serialize_data(data)
        deserialized = json.loads(result)
        
        assert deserialized == data
    
    def test_deserialize_data_success(self, cache_service: CacheService, sample_data):
        """测试数据反序列化成功"""
        serialized = json.dumps(sample_data)
        result = cache_service._deserialize_data(serialized)
        
        assert result == sample_data
    
    def test_deserialize_data_invalid_json(self, cache_service: CacheService):
        """测试反序列化无效JSON"""
        with pytest.raises(CacheServiceError) as exc_info:
            cache_service._deserialize_data("invalid json")
        
        assert "缓存数据解析失败" in str(exc_info.value)
    
    def test_deserialize_data_none(self, cache_service: CacheService):
        """测试反序列化None值"""
        result = cache_service._deserialize_data(None)
        assert result is None
    
    def test_generate_cache_key(self, cache_service: CacheService):
        """测试生成缓存键"""
        prefix = "user"
        identifier = "123"
        suffix = "profile"
        
        result = cache_service._generate_cache_key(prefix, identifier, suffix)
        
        assert result == "user:123:profile"
    
    def test_generate_cache_key_no_suffix(self, cache_service: CacheService):
        """测试生成缓存键无后缀"""
        prefix = "session"
        identifier = "abc123"
        
        result = cache_service._generate_cache_key(prefix, identifier)
        
        assert result == "session:abc123"
    
    def test_generate_cache_key_empty_parts(self, cache_service: CacheService):
        """测试生成缓存键空部分"""
        with pytest.raises(CacheServiceError) as exc_info:
            cache_service._generate_cache_key("", "123")
        
        assert "缓存键部分不能为空" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_cache_decorator_hit(self, cache_service: CacheService, mock_redis, sample_data):
        """测试缓存装饰器命中"""
        cache_service.redis = mock_redis
        mock_redis.get = AsyncMock(return_value=json.dumps(sample_data))
        
        call_count = 0
        
        @cache_service.cached("test_func", ttl=3600)
        async def test_function(user_id: int):
            nonlocal call_count
            call_count += 1
            return {"user_id": user_id, "data": "from_function"}
        
        result = await test_function(123)
        
        assert result == sample_data
        assert call_count == 0  # 函数不应该被调用，因为缓存命中
        mock_redis.get.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_cache_decorator_miss(self, cache_service: CacheService, mock_redis):
        """测试缓存装饰器未命中"""
        cache_service.redis = mock_redis
        mock_redis.get = AsyncMock(return_value=None)
        mock_redis.set = AsyncMock(return_value=True)
        
        call_count = 0
        function_result = {"user_id": 123, "data": "from_function"}
        
        @cache_service.cached("test_func", ttl=3600)
        async def test_function(user_id: int):
            nonlocal call_count
            call_count += 1
            return function_result
        
        result = await test_function(123)
        
        assert result == function_result
        assert call_count == 1  # 函数应该被调用一次
        mock_redis.get.assert_called_once()
        mock_redis.set.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_invalidate_pattern_success(self, cache_service: CacheService, mock_redis):
        """测试按模式失效缓存成功"""
        cache_service.redis = mock_redis
        pattern = "user:*"
        matching_keys = ["user:123", "user:456", "user:789"]
        
        mock_redis.keys = AsyncMock(return_value=matching_keys)
        mock_redis.delete = AsyncMock(return_value=len(matching_keys))
        
        result = await cache_service.invalidate_pattern(pattern)
        
        assert result == len(matching_keys)
        mock_redis.keys.assert_called_once_with(pattern)
        mock_redis.delete.assert_called_once_with(*matching_keys)
    
    @pytest.mark.asyncio
    async def test_invalidate_pattern_no_matches(self, cache_service: CacheService, mock_redis):
        """测试按模式失效缓存无匹配"""
        cache_service.redis = mock_redis
        pattern = "nonexistent:*"
        
        mock_redis.keys = AsyncMock(return_value=[])
        
        result = await cache_service.invalidate_pattern(pattern)
        
        assert result == 0
        mock_redis.keys.assert_called_once_with(pattern)
        mock_redis.delete.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_invalidate_pattern_redis_error(self, cache_service: CacheService, mock_redis):
        """测试按模式失效缓存Redis错误"""
        cache_service.redis = mock_redis
        mock_redis.keys = AsyncMock(side_effect=Exception("Redis error"))
        
        with pytest.raises(CacheServiceError) as exc_info:
            await cache_service.invalidate_pattern("pattern")
        
        assert "缓存模式失效失败" in str(exc_info.value)