#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
缓存管理模块

本模块提供统一的缓存管理功能：
1. Redis缓存操作
2. 内存缓存
3. 多级缓存策略
4. 缓存装饰器
5. 缓存失效策略

Author: Assistant
Date: 2024
"""

import asyncio
import json
import pickle
import time
from abc import ABC, abstractmethod
from functools import wraps
from typing import Any, Dict, List, Optional, Union, Callable
from datetime import datetime, timedelta

import redis.asyncio as redis
from cachetools import TTLCache, LRUCache

from .config import get_settings
from .logging import get_logger
from .exceptions import CustomException


class CacheException(CustomException):
    """
    缓存异常
    
    缓存操作失败时抛出
    """
    
    def __init__(self, detail: str = "缓存操作失败", **kwargs):
        super().__init__(detail, status_code=500, error_code="CACHE_ERROR", **kwargs)


class CacheBackend(ABC):
    """
    缓存后端抽象基类
    
    定义缓存操作的统一接口
    """
    
    @abstractmethod
    async def get(self, key: str) -> Optional[Any]:
        """
        获取缓存值
        
        Args:
            key: 缓存键
            
        Returns:
            Optional[Any]: 缓存值，不存在时返回None
        """
        pass
    
    @abstractmethod
    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """
        设置缓存值
        
        Args:
            key: 缓存键
            value: 缓存值
            ttl: 过期时间（秒）
            
        Returns:
            bool: 是否设置成功
        """
        pass
    
    @abstractmethod
    async def delete(self, key: str) -> bool:
        """
        删除缓存
        
        Args:
            key: 缓存键
            
        Returns:
            bool: 是否删除成功
        """
        pass
    
    @abstractmethod
    async def exists(self, key: str) -> bool:
        """
        检查缓存是否存在
        
        Args:
            key: 缓存键
            
        Returns:
            bool: 是否存在
        """
        pass
    
    @abstractmethod
    async def clear(self, pattern: str = None) -> int:
        """
        清除缓存
        
        Args:
            pattern: 键模式，None表示清除所有
            
        Returns:
            int: 清除的键数量
        """
        pass


class RedisBackend(CacheBackend):
    """
    Redis缓存后端
    
    使用Redis作为缓存存储
    """
    
    def __init__(self, redis_client: redis.Redis):
        """
        初始化Redis后端
        
        Args:
            redis_client: Redis客户端
        """
        self.redis = redis_client
        self.logger = get_logger('cache.redis')
    
    async def get(self, key: str) -> Optional[Any]:
        """
        获取缓存值
        
        Args:
            key: 缓存键
            
        Returns:
            Optional[Any]: 缓存值
        """
        try:
            data = await self.redis.get(key)
            if data is None:
                return None
            
            # 尝试反序列化
            try:
                return pickle.loads(data)
            except (pickle.PickleError, TypeError):
                # 如果pickle失败，尝试JSON
                try:
                    return json.loads(data.decode('utf-8'))
                except (json.JSONDecodeError, UnicodeDecodeError):
                    # 如果都失败，返回原始字符串
                    return data.decode('utf-8')
        
        except Exception as e:
            self.logger.error(f"Failed to get cache key '{key}': {e}")
            return None
    
    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """
        设置缓存值
        
        Args:
            key: 缓存键
            value: 缓存值
            ttl: 过期时间（秒）
            
        Returns:
            bool: 是否设置成功
        """
        try:
            # 序列化数据
            if isinstance(value, (str, int, float, bool)):
                data = str(value).encode('utf-8')
            elif isinstance(value, (dict, list, tuple)):
                data = json.dumps(value, ensure_ascii=False).encode('utf-8')
            else:
                data = pickle.dumps(value)
            
            # 设置缓存
            if ttl:
                result = await self.redis.setex(key, ttl, data)
            else:
                result = await self.redis.set(key, data)
            
            return bool(result)
        
        except Exception as e:
            self.logger.error(f"Failed to set cache key '{key}': {e}")
            return False
    
    async def delete(self, key: str) -> bool:
        """
        删除缓存
        
        Args:
            key: 缓存键
            
        Returns:
            bool: 是否删除成功
        """
        try:
            result = await self.redis.delete(key)
            return result > 0
        except Exception as e:
            self.logger.error(f"Failed to delete cache key '{key}': {e}")
            return False
    
    async def exists(self, key: str) -> bool:
        """
        检查缓存是否存在
        
        Args:
            key: 缓存键
            
        Returns:
            bool: 是否存在
        """
        try:
            result = await self.redis.exists(key)
            return result > 0
        except Exception as e:
            self.logger.error(f"Failed to check cache key '{key}': {e}")
            return False
    
    async def clear(self, pattern: str = None) -> int:
        """
        清除缓存
        
        Args:
            pattern: 键模式
            
        Returns:
            int: 清除的键数量
        """
        try:
            if pattern:
                keys = await self.redis.keys(pattern)
                if keys:
                    return await self.redis.delete(*keys)
                return 0
            else:
                return await self.redis.flushdb()
        except Exception as e:
            self.logger.error(f"Failed to clear cache with pattern '{pattern}': {e}")
            return 0
    
    async def get_ttl(self, key: str) -> Optional[int]:
        """
        获取键的剩余过期时间
        
        Args:
            key: 缓存键
            
        Returns:
            Optional[int]: 剩余秒数，-1表示永不过期，None表示键不存在
        """
        try:
            ttl = await self.redis.ttl(key)
            if ttl == -2:  # 键不存在
                return None
            return ttl
        except Exception as e:
            self.logger.error(f"Failed to get TTL for key '{key}': {e}")
            return None
    
    async def expire(self, key: str, ttl: int) -> bool:
        """
        设置键的过期时间
        
        Args:
            key: 缓存键
            ttl: 过期时间（秒）
            
        Returns:
            bool: 是否设置成功
        """
        try:
            result = await self.redis.expire(key, ttl)
            return bool(result)
        except Exception as e:
            self.logger.error(f"Failed to set expire for key '{key}': {e}")
            return False


class MemoryBackend(CacheBackend):
    """
    内存缓存后端
    
    使用内存作为缓存存储
    """
    
    def __init__(self, max_size: int = 1000, default_ttl: int = 3600):
        """
        初始化内存后端
        
        Args:
            max_size: 最大缓存条目数
            default_ttl: 默认过期时间（秒）
        """
        self.cache = TTLCache(maxsize=max_size, ttl=default_ttl)
        self.logger = get_logger('cache.memory')
    
    async def get(self, key: str) -> Optional[Any]:
        """
        获取缓存值
        
        Args:
            key: 缓存键
            
        Returns:
            Optional[Any]: 缓存值
        """
        try:
            return self.cache.get(key)
        except Exception as e:
            self.logger.error(f"Failed to get memory cache key '{key}': {e}")
            return None
    
    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """
        设置缓存值
        
        Args:
            key: 缓存键
            value: 缓存值
            ttl: 过期时间（秒）
            
        Returns:
            bool: 是否设置成功
        """
        try:
            if ttl:
                # 创建带TTL的临时缓存
                temp_cache = TTLCache(maxsize=1, ttl=ttl)
                temp_cache[key] = value
                self.cache[key] = value
            else:
                self.cache[key] = value
            return True
        except Exception as e:
            self.logger.error(f"Failed to set memory cache key '{key}': {e}")
            return False
    
    async def delete(self, key: str) -> bool:
        """
        删除缓存
        
        Args:
            key: 缓存键
            
        Returns:
            bool: 是否删除成功
        """
        try:
            if key in self.cache:
                del self.cache[key]
                return True
            return False
        except Exception as e:
            self.logger.error(f"Failed to delete memory cache key '{key}': {e}")
            return False
    
    async def exists(self, key: str) -> bool:
        """
        检查缓存是否存在
        
        Args:
            key: 缓存键
            
        Returns:
            bool: 是否存在
        """
        return key in self.cache
    
    async def clear(self, pattern: str = None) -> int:
        """
        清除缓存
        
        Args:
            pattern: 键模式（简单的前缀匹配）
            
        Returns:
            int: 清除的键数量
        """
        try:
            if pattern:
                keys_to_delete = [key for key in self.cache.keys() if key.startswith(pattern.replace('*', ''))]
                for key in keys_to_delete:
                    del self.cache[key]
                return len(keys_to_delete)
            else:
                count = len(self.cache)
                self.cache.clear()
                return count
        except Exception as e:
            self.logger.error(f"Failed to clear memory cache with pattern '{pattern}': {e}")
            return 0


class MultiLevelCache:
    """
    多级缓存管理器
    
    支持L1（内存）+ L2（Redis）的多级缓存策略
    """
    
    def __init__(self, l1_backend: CacheBackend, l2_backend: CacheBackend):
        """
        初始化多级缓存
        
        Args:
            l1_backend: L1缓存后端（通常是内存）
            l2_backend: L2缓存后端（通常是Redis）
        """
        self.l1 = l1_backend
        self.l2 = l2_backend
        self.logger = get_logger('cache.multilevel')
    
    async def get(self, key: str) -> Optional[Any]:
        """
        获取缓存值
        
        先从L1获取，如果不存在则从L2获取并回填到L1
        
        Args:
            key: 缓存键
            
        Returns:
            Optional[Any]: 缓存值
        """
        # 先从L1获取
        value = await self.l1.get(key)
        if value is not None:
            self.logger.debug(f"Cache hit in L1 for key '{key}'")
            return value
        
        # 从L2获取
        value = await self.l2.get(key)
        if value is not None:
            self.logger.debug(f"Cache hit in L2 for key '{key}', promoting to L1")
            # 回填到L1
            await self.l1.set(key, value)
            return value
        
        self.logger.debug(f"Cache miss for key '{key}'")
        return None
    
    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """
        设置缓存值
        
        同时设置到L1和L2
        
        Args:
            key: 缓存键
            value: 缓存值
            ttl: 过期时间（秒）
            
        Returns:
            bool: 是否设置成功
        """
        # 设置到L1和L2
        l1_result = await self.l1.set(key, value, ttl)
        l2_result = await self.l2.set(key, value, ttl)
        
        # 只要有一个成功就认为成功
        return l1_result or l2_result
    
    async def delete(self, key: str) -> bool:
        """
        删除缓存
        
        从L1和L2都删除
        
        Args:
            key: 缓存键
            
        Returns:
            bool: 是否删除成功
        """
        l1_result = await self.l1.delete(key)
        l2_result = await self.l2.delete(key)
        
        return l1_result or l2_result
    
    async def exists(self, key: str) -> bool:
        """
        检查缓存是否存在
        
        Args:
            key: 缓存键
            
        Returns:
            bool: 是否存在
        """
        return await self.l1.exists(key) or await self.l2.exists(key)
    
    async def clear(self, pattern: str = None) -> int:
        """
        清除缓存
        
        Args:
            pattern: 键模式
            
        Returns:
            int: 清除的键数量
        """
        l1_count = await self.l1.clear(pattern)
        l2_count = await self.l2.clear(pattern)
        
        return max(l1_count, l2_count)


class CacheManager:
    """
    缓存管理器
    
    统一管理应用程序的缓存操作
    """
    
    def __init__(self):
        """
        初始化缓存管理器
        """
        self.settings = get_settings()
        self.logger = get_logger('cache.manager')
        self._redis_client: Optional[redis.Redis] = None
        self._cache_backend: Optional[CacheBackend] = None
    
    async def initialize(self):
        """
        初始化缓存系统
        """
        try:
            # 创建Redis客户端
            if self.settings.redis.enabled:
                self._redis_client = redis.Redis(
                    host=self.settings.redis.host,
                    port=self.settings.redis.port,
                    db=self.settings.redis.db,
                    password=self.settings.redis.password,
                    decode_responses=False,
                    socket_connect_timeout=self.settings.redis.socket_connect_timeout,
                    socket_timeout=self.settings.redis.socket_timeout,
                    retry_on_timeout=True,
                    health_check_interval=30
                )
                
                # 测试连接
                await self._redis_client.ping()
                self.logger.info("Redis connection established")
                
                # 创建多级缓存
                memory_backend = MemoryBackend(
                    max_size=self.settings.redis.max_memory_cache_size,
                    default_ttl=self.settings.redis.default_ttl
                )
                redis_backend = RedisBackend(self._redis_client)
                self._cache_backend = MultiLevelCache(memory_backend, redis_backend)
            else:
                # 只使用内存缓存
                self._cache_backend = MemoryBackend(
                    max_size=1000,
                    default_ttl=3600
                )
                self.logger.info("Using memory-only cache")
        
        except Exception as e:
            self.logger.error(f"Failed to initialize cache: {e}")
            # 降级到内存缓存
            self._cache_backend = MemoryBackend()
            self.logger.warning("Fallback to memory-only cache")
    
    async def close(self):
        """
        关闭缓存系统
        """
        if self._redis_client:
            await self._redis_client.close()
            self.logger.info("Redis connection closed")
    
    @property
    def backend(self) -> CacheBackend:
        """
        获取缓存后端
        
        Returns:
            CacheBackend: 缓存后端
        """
        if self._cache_backend is None:
            raise CacheException("Cache not initialized")
        return self._cache_backend
    
    def _make_key(self, namespace: str, key: str) -> str:
        """
        生成缓存键
        
        Args:
            namespace: 命名空间
            key: 原始键
            
        Returns:
            str: 完整的缓存键
        """
        prefix = self.settings.redis.key_prefix
        return f"{prefix}:{namespace}:{key}"
    
    async def get(self, namespace: str, key: str) -> Optional[Any]:
        """
        获取缓存值
        
        Args:
            namespace: 命名空间
            key: 缓存键
            
        Returns:
            Optional[Any]: 缓存值
        """
        cache_key = self._make_key(namespace, key)
        return await self.backend.get(cache_key)
    
    async def set(self, namespace: str, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """
        设置缓存值
        
        Args:
            namespace: 命名空间
            key: 缓存键
            value: 缓存值
            ttl: 过期时间（秒）
            
        Returns:
            bool: 是否设置成功
        """
        cache_key = self._make_key(namespace, key)
        ttl = ttl or self.settings.redis.default_ttl
        return await self.backend.set(cache_key, value, ttl)
    
    async def delete(self, namespace: str, key: str) -> bool:
        """
        删除缓存
        
        Args:
            namespace: 命名空间
            key: 缓存键
            
        Returns:
            bool: 是否删除成功
        """
        cache_key = self._make_key(namespace, key)
        return await self.backend.delete(cache_key)
    
    async def exists(self, namespace: str, key: str) -> bool:
        """
        检查缓存是否存在
        
        Args:
            namespace: 命名空间
            key: 缓存键
            
        Returns:
            bool: 是否存在
        """
        cache_key = self._make_key(namespace, key)
        return await self.backend.exists(cache_key)
    
    async def clear_namespace(self, namespace: str) -> int:
        """
        清除命名空间下的所有缓存
        
        Args:
            namespace: 命名空间
            
        Returns:
            int: 清除的键数量
        """
        pattern = self._make_key(namespace, "*")
        return await self.backend.clear(pattern)
    
    async def get_or_set(self, namespace: str, key: str, factory: Callable, ttl: Optional[int] = None) -> Any:
        """
        获取缓存值，如果不存在则通过工厂函数生成并缓存
        
        Args:
            namespace: 命名空间
            key: 缓存键
            factory: 工厂函数
            ttl: 过期时间（秒）
            
        Returns:
            Any: 缓存值
        """
        value = await self.get(namespace, key)
        if value is not None:
            return value
        
        # 生成新值
        if asyncio.iscoroutinefunction(factory):
            value = await factory()
        else:
            value = factory()
        
        # 缓存新值
        await self.set(namespace, key, value, ttl)
        return value


# 全局缓存管理器实例
_cache_manager: Optional[CacheManager] = None


async def get_cache_manager() -> CacheManager:
    """
    获取全局缓存管理器实例
    
    Returns:
        CacheManager: 缓存管理器实例
    """
    global _cache_manager
    if _cache_manager is None:
        _cache_manager = CacheManager()
        await _cache_manager.initialize()
    return _cache_manager


# 缓存装饰器
def cached(namespace: str, key_func: Callable = None, ttl: Optional[int] = None):
    """
    缓存装饰器
    
    Args:
        namespace: 命名空间
        key_func: 键生成函数
        ttl: 过期时间（秒）
        
    Returns:
        装饰器函数
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # 生成缓存键
            if key_func:
                cache_key = key_func(*args, **kwargs)
            else:
                # 默认使用函数名和参数生成键
                import hashlib
                key_data = f"{func.__name__}:{str(args)}:{str(sorted(kwargs.items()))}"
                cache_key = hashlib.md5(key_data.encode()).hexdigest()
            
            cache_manager = await get_cache_manager()
            
            # 尝试从缓存获取
            cached_result = await cache_manager.get(namespace, cache_key)
            if cached_result is not None:
                return cached_result
            
            # 执行函数
            if asyncio.iscoroutinefunction(func):
                result = await func(*args, **kwargs)
            else:
                result = func(*args, **kwargs)
            
            # 缓存结果
            await cache_manager.set(namespace, cache_key, result, ttl)
            return result
        
        return wrapper
    return decorator


# 缓存失效装饰器
def cache_invalidate(namespace: str, key_func: Callable = None):
    """
    缓存失效装饰器
    
    Args:
        namespace: 命名空间
        key_func: 键生成函数
        
    Returns:
        装饰器函数
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # 执行函数
            if asyncio.iscoroutinefunction(func):
                result = await func(*args, **kwargs)
            else:
                result = func(*args, **kwargs)
            
            # 失效缓存
            cache_manager = await get_cache_manager()
            
            if key_func:
                cache_key = key_func(*args, **kwargs)
                await cache_manager.delete(namespace, cache_key)
            else:
                # 清除整个命名空间
                await cache_manager.clear_namespace(namespace)
            
            return result
        
        return wrapper
    return decorator


# 初始化和关闭函数
async def init_cache():
    """
    初始化缓存系统
    """
    await get_cache_manager()


async def close_cache():
    """
    关闭缓存系统
    """
    global _cache_manager
    if _cache_manager:
        await _cache_manager.close()
        _cache_manager = None


if __name__ == "__main__":
    # 测试代码
    async def test_cache():
        # 初始化缓存
        await init_cache()
        cache_manager = await get_cache_manager()
        
        # 测试基本操作
        await cache_manager.set("test", "key1", "value1", 60)
        value = await cache_manager.get("test", "key1")
        print(f"Cached value: {value}")
        
        # 测试装饰器
        @cached("function", ttl=30)
        async def expensive_function(x: int) -> int:
            print(f"Computing expensive function for {x}")
            await asyncio.sleep(1)  # 模拟耗时操作
            return x * x
        
        # 第一次调用
        result1 = await expensive_function(5)
        print(f"Result 1: {result1}")
        
        # 第二次调用（应该从缓存获取）
        result2 = await expensive_function(5)
        print(f"Result 2: {result2}")
        
        # 关闭缓存
        await close_cache()
    
    asyncio.run(test_cache())