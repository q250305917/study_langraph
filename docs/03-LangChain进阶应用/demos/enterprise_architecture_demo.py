#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LangChain企业级应用架构演示

本模块演示如何构建企业级LangChain应用架构，包括：
1. 微服务架构设计
2. 分布式部署策略
3. 安全与权限管理
4. 性能优化与监控
5. 高可用性设计

作者: LangChain进阶应用教程
日期: 2024
"""

import asyncio
import json
import logging
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Callable, Union
from contextlib import asynccontextmanager
import hashlib
import jwt
from functools import wraps

# 模拟企业级依赖
try:
    import redis
    import psycopg2
    from prometheus_client import Counter, Histogram, Gauge
except ImportError:
    # 模拟类定义
    class Counter:
        def __init__(self, name, description):
            self.name = name
            self.description = description
            self._value = 0
        
        def inc(self, amount=1):
            self._value += amount
    
    class Histogram:
        def __init__(self, name, description):
            self.name = name
            self.description = description
        
        def observe(self, value):
            pass
    
    class Gauge:
        def __init__(self, name, description):
            self.name = name
            self.description = description
            self._value = 0
        
        def set(self, value):
            self._value = value
    
    redis = None
    psycopg2 = None

# 模拟LangChain导入
try:
    from langchain.llms.base import LLM
    from langchain.schema import BaseMessage
    from langchain.callbacks.base import BaseCallbackHandler
except ImportError:
    # 模拟类定义
    class LLM:
        pass
    
    class BaseMessage:
        def __init__(self, content: str):
            self.content = content
    
    class BaseCallbackHandler:
        pass


class ServiceType(Enum):
    """服务类型枚举"""
    GATEWAY = "gateway"  # 网关服务
    AUTH = "auth"  # 认证服务
    LLM = "llm"  # LLM服务
    VECTOR = "vector"  # 向量服务
    CACHE = "cache"  # 缓存服务
    MONITOR = "monitor"  # 监控服务
    STORAGE = "storage"  # 存储服务


class DeploymentMode(Enum):
    """部署模式枚举"""
    STANDALONE = "standalone"  # 单机部署
    CLUSTER = "cluster"  # 集群部署
    KUBERNETES = "kubernetes"  # K8s部署
    SERVERLESS = "serverless"  # 无服务器部署


class SecurityLevel(Enum):
    """安全级别枚举"""
    PUBLIC = "public"  # 公开
    INTERNAL = "internal"  # 内部
    CONFIDENTIAL = "confidential"  # 机密
    RESTRICTED = "restricted"  # 限制


@dataclass
class ServiceConfig:
    """服务配置数据类"""
    name: str
    service_type: ServiceType
    host: str = "localhost"
    port: int = 8000
    replicas: int = 1
    resources: Dict[str, Any] = field(default_factory=dict)
    environment: Dict[str, str] = field(default_factory=dict)
    security_level: SecurityLevel = SecurityLevel.INTERNAL
    health_check_path: str = "/health"
    metrics_enabled: bool = True
    logging_level: str = "INFO"


@dataclass
class UserContext:
    """用户上下文数据类"""
    user_id: str
    username: str
    roles: List[str]
    permissions: List[str]
    organization: str
    session_id: str
    created_at: datetime = field(default_factory=datetime.now)
    expires_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RequestMetrics:
    """请求指标数据类"""
    request_id: str
    service_name: str
    endpoint: str
    method: str
    status_code: int
    response_time: float
    user_id: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class SecurityManager:
    """安全管理器
    
    负责认证、授权、加密等安全功能
    """
    
    def __init__(self, secret_key: str):
        self.secret_key = secret_key
        self.active_sessions: Dict[str, UserContext] = {}
        self.permission_cache: Dict[str, List[str]] = {}
        self.logger = logging.getLogger(f"{__name__}.SecurityManager")
    
    def generate_token(self, user_context: UserContext, expires_in: int = 3600) -> str:
        """生成JWT令牌
        
        Args:
            user_context: 用户上下文
            expires_in: 过期时间（秒）
            
        Returns:
            str: JWT令牌
        """
        payload = {
            "user_id": user_context.user_id,
            "username": user_context.username,
            "roles": user_context.roles,
            "organization": user_context.organization,
            "session_id": user_context.session_id,
            "exp": datetime.utcnow() + timedelta(seconds=expires_in),
            "iat": datetime.utcnow()
        }
        
        try:
            token = jwt.encode(payload, self.secret_key, algorithm="HS256")
            
            # 缓存会话
            user_context.expires_at = datetime.now() + timedelta(seconds=expires_in)
            self.active_sessions[user_context.session_id] = user_context
            
            self.logger.info(f"为用户 {user_context.username} 生成令牌")
            return token
            
        except Exception as e:
            self.logger.error(f"令牌生成失败: {str(e)}")
            raise
    
    def verify_token(self, token: str) -> Optional[UserContext]:
        """验证JWT令牌
        
        Args:
            token: JWT令牌
            
        Returns:
            Optional[UserContext]: 用户上下文
        """
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=["HS256"])
            session_id = payload.get("session_id")
            
            # 检查会话是否存在且未过期
            if session_id in self.active_sessions:
                user_context = self.active_sessions[session_id]
                if user_context.expires_at and user_context.expires_at > datetime.now():
                    return user_context
                else:
                    # 会话过期，清理
                    del self.active_sessions[session_id]
            
            return None
            
        except jwt.ExpiredSignatureError:
            self.logger.warning("令牌已过期")
            return None
        except jwt.InvalidTokenError:
            self.logger.warning("无效令牌")
            return None
        except Exception as e:
            self.logger.error(f"令牌验证失败: {str(e)}")
            return None
    
    def check_permission(self, user_context: UserContext, resource: str, action: str) -> bool:
        """检查权限
        
        Args:
            user_context: 用户上下文
            resource: 资源名称
            action: 操作类型
            
        Returns:
            bool: 是否有权限
        """
        # 简单的基于角色的权限检查
        permission_key = f"{resource}:{action}"
        
        # 管理员拥有所有权限
        if "admin" in user_context.roles:
            return True
        
        # 检查用户权限
        if permission_key in user_context.permissions:
            return True
        
        # 检查角色权限
        role_permissions = {
            "user": ["llm:query", "vector:search"],
            "developer": ["llm:query", "vector:search", "llm:fine_tune"],
            "analyst": ["llm:query", "vector:search", "analytics:view"]
        }
        
        for role in user_context.roles:
            if role in role_permissions and permission_key in role_permissions[role]:
                return True
        
        self.logger.warning(f"用户 {user_context.username} 缺少权限: {permission_key}")
        return False
    
    def encrypt_data(self, data: str) -> str:
        """加密数据
        
        Args:
            data: 原始数据
            
        Returns:
            str: 加密后的数据
        """
        # 简单的哈希加密（实际应用中应使用更强的加密算法）
        return hashlib.sha256((data + self.secret_key).encode()).hexdigest()
    
    def revoke_session(self, session_id: str):
        """撤销会话
        
        Args:
            session_id: 会话ID
        """
        if session_id in self.active_sessions:
            user = self.active_sessions[session_id]
            del self.active_sessions[session_id]
            self.logger.info(f"已撤销用户 {user.username} 的会话")
    
    def get_active_sessions(self) -> Dict[str, Dict[str, Any]]:
        """获取活跃会话
        
        Returns:
            Dict[str, Dict[str, Any]]: 活跃会话信息
        """
        sessions = {}
        for session_id, user_context in self.active_sessions.items():
            sessions[session_id] = {
                "user_id": user_context.user_id,
                "username": user_context.username,
                "organization": user_context.organization,
                "created_at": user_context.created_at.isoformat(),
                "expires_at": user_context.expires_at.isoformat() if user_context.expires_at else None
            }
        return sessions


class MetricsCollector:
    """指标收集器
    
    负责收集和管理系统性能指标
    """
    
    def __init__(self):
        # 定义指标
        self.request_count = Counter(
            "langchain_requests_total",
            "Total number of requests"
        )
        self.request_duration = Histogram(
            "langchain_request_duration_seconds",
            "Request duration in seconds"
        )
        self.active_connections = Gauge(
            "langchain_active_connections",
            "Number of active connections"
        )
        self.error_count = Counter(
            "langchain_errors_total",
            "Total number of errors"
        )
        
        self.metrics_data: List[RequestMetrics] = []
        self.logger = logging.getLogger(f"{__name__}.MetricsCollector")
    
    def record_request(self, metrics: RequestMetrics):
        """记录请求指标
        
        Args:
            metrics: 请求指标
        """
        # 更新Prometheus指标
        self.request_count.inc()
        self.request_duration.observe(metrics.response_time)
        
        if metrics.status_code >= 400:
            self.error_count.inc()
        
        # 存储详细指标
        self.metrics_data.append(metrics)
        
        # 保持最近1000条记录
        if len(self.metrics_data) > 1000:
            self.metrics_data = self.metrics_data[-1000:]
        
        self.logger.debug(f"记录请求指标: {metrics.request_id}")
    
    def get_metrics_summary(self, time_window: int = 3600) -> Dict[str, Any]:
        """获取指标摘要
        
        Args:
            time_window: 时间窗口（秒）
            
        Returns:
            Dict[str, Any]: 指标摘要
        """
        cutoff_time = datetime.now() - timedelta(seconds=time_window)
        recent_metrics = [
            m for m in self.metrics_data 
            if m.timestamp > cutoff_time
        ]
        
        if not recent_metrics:
            return {"message": "没有最近的指标数据"}
        
        # 计算统计信息
        total_requests = len(recent_metrics)
        error_requests = len([m for m in recent_metrics if m.status_code >= 400])
        avg_response_time = sum(m.response_time for m in recent_metrics) / total_requests
        
        # 按服务统计
        service_stats = {}
        for metrics in recent_metrics:
            service = metrics.service_name
            if service not in service_stats:
                service_stats[service] = {"requests": 0, "errors": 0, "total_time": 0}
            
            service_stats[service]["requests"] += 1
            service_stats[service]["total_time"] += metrics.response_time
            if metrics.status_code >= 400:
                service_stats[service]["errors"] += 1
        
        # 计算每个服务的平均响应时间
        for service, stats in service_stats.items():
            stats["avg_response_time"] = stats["total_time"] / stats["requests"]
            stats["error_rate"] = stats["errors"] / stats["requests"]
        
        return {
            "time_window": time_window,
            "total_requests": total_requests,
            "error_requests": error_requests,
            "error_rate": error_requests / total_requests if total_requests > 0 else 0,
            "avg_response_time": avg_response_time,
            "service_stats": service_stats
        }
    
    def get_health_status(self) -> Dict[str, Any]:
        """获取健康状态
        
        Returns:
            Dict[str, Any]: 健康状态
        """
        recent_metrics = self.get_metrics_summary(300)  # 最近5分钟
        
        if isinstance(recent_metrics, dict) and "message" in recent_metrics:
            return {"status": "unknown", "message": "没有足够的指标数据"}
        
        error_rate = recent_metrics["error_rate"]
        avg_response_time = recent_metrics["avg_response_time"]
        
        # 健康状态判断
        if error_rate > 0.1:  # 错误率超过10%
            status = "unhealthy"
        elif error_rate > 0.05 or avg_response_time > 5.0:  # 错误率超过5%或响应时间超过5秒
            status = "degraded"
        else:
            status = "healthy"
        
        return {
            "status": status,
            "error_rate": error_rate,
            "avg_response_time": avg_response_time,
            "total_requests": recent_metrics["total_requests"]
        }


class CacheManager:
    """缓存管理器
    
    负责缓存管理和数据存储
    """
    
    def __init__(self, redis_url: Optional[str] = None):
        self.redis_client = None
        self.local_cache: Dict[str, Any] = {}
        self.cache_stats = {"hits": 0, "misses": 0}
        self.logger = logging.getLogger(f"{__name__}.CacheManager")
        
        # 尝试连接Redis
        if redis_url and redis:
            try:
                self.redis_client = redis.from_url(redis_url)
                self.redis_client.ping()
                self.logger.info("Redis连接成功")
            except Exception as e:
                self.logger.warning(f"Redis连接失败，使用本地缓存: {str(e)}")
    
    def get(self, key: str) -> Optional[Any]:
        """获取缓存值
        
        Args:
            key: 缓存键
            
        Returns:
            Optional[Any]: 缓存值
        """
        try:
            # 优先使用Redis
            if self.redis_client:
                value = self.redis_client.get(key)
                if value:
                    self.cache_stats["hits"] += 1
                    return json.loads(value.decode())
            
            # 使用本地缓存
            if key in self.local_cache:
                self.cache_stats["hits"] += 1
                return self.local_cache[key]
            
            self.cache_stats["misses"] += 1
            return None
            
        except Exception as e:
            self.logger.error(f"缓存获取失败: {str(e)}")
            self.cache_stats["misses"] += 1
            return None
    
    def set(self, key: str, value: Any, ttl: int = 3600):
        """设置缓存值
        
        Args:
            key: 缓存键
            value: 缓存值
            ttl: 生存时间（秒）
        """
        try:
            # 使用Redis
            if self.redis_client:
                self.redis_client.setex(
                    key, 
                    ttl, 
                    json.dumps(value, ensure_ascii=False)
                )
            
            # 使用本地缓存
            self.local_cache[key] = value
            
            # 简单的TTL实现（实际应用中需要更复杂的过期机制）
            if len(self.local_cache) > 1000:
                # 清理最旧的一半缓存
                keys_to_remove = list(self.local_cache.keys())[:500]
                for k in keys_to_remove:
                    del self.local_cache[k]
            
        except Exception as e:
            self.logger.error(f"缓存设置失败: {str(e)}")
    
    def delete(self, key: str):
        """删除缓存值
        
        Args:
            key: 缓存键
        """
        try:
            if self.redis_client:
                self.redis_client.delete(key)
            
            if key in self.local_cache:
                del self.local_cache[key]
                
        except Exception as e:
            self.logger.error(f"缓存删除失败: {str(e)}")
    
    def get_stats(self) -> Dict[str, Any]:
        """获取缓存统计
        
        Returns:
            Dict[str, Any]: 缓存统计信息
        """
        total_requests = self.cache_stats["hits"] + self.cache_stats["misses"]
        hit_rate = self.cache_stats["hits"] / total_requests if total_requests > 0 else 0
        
        stats = {
            "hits": self.cache_stats["hits"],
            "misses": self.cache_stats["misses"],
            "hit_rate": hit_rate,
            "local_cache_size": len(self.local_cache)
        }
        
        if self.redis_client:
            try:
                info = self.redis_client.info()
                stats["redis_connected"] = True
                stats["redis_memory_used"] = info.get("used_memory_human", "unknown")
            except:
                stats["redis_connected"] = False
        else:
            stats["redis_connected"] = False
        
        return stats


class LoadBalancer:
    """负载均衡器
    
    负责请求分发和服务发现
    """
    
    def __init__(self):
        self.services: Dict[str, List[ServiceConfig]] = {}
        self.service_health: Dict[str, bool] = {}
        self.request_counts: Dict[str, int] = {}
        self.logger = logging.getLogger(f"{__name__}.LoadBalancer")
    
    def register_service(self, service_config: ServiceConfig):
        """注册服务
        
        Args:
            service_config: 服务配置
        """
        service_name = service_config.name
        
        if service_name not in self.services:
            self.services[service_name] = []
        
        self.services[service_name].append(service_config)
        service_key = f"{service_name}:{service_config.host}:{service_config.port}"
        self.service_health[service_key] = True
        self.request_counts[service_key] = 0
        
        self.logger.info(f"注册服务: {service_name} at {service_config.host}:{service_config.port}")
    
    def get_service_instance(self, service_name: str, strategy: str = "round_robin") -> Optional[ServiceConfig]:
        """获取服务实例
        
        Args:
            service_name: 服务名称
            strategy: 负载均衡策略
            
        Returns:
            Optional[ServiceConfig]: 服务实例
        """
        if service_name not in self.services:
            return None
        
        # 过滤健康的服务实例
        healthy_instances = []
        for instance in self.services[service_name]:
            service_key = f"{service_name}:{instance.host}:{instance.port}"
            if self.service_health.get(service_key, False):
                healthy_instances.append(instance)
        
        if not healthy_instances:
            self.logger.warning(f"没有健康的 {service_name} 服务实例")
            return None
        
        # 负载均衡策略
        if strategy == "round_robin":
            # 轮询策略
            min_requests = min(
                self.request_counts[f"{service_name}:{inst.host}:{inst.port}"]
                for inst in healthy_instances
            )
            for instance in healthy_instances:
                service_key = f"{service_name}:{instance.host}:{instance.port}"
                if self.request_counts[service_key] == min_requests:
                    self.request_counts[service_key] += 1
                    return instance
        
        elif strategy == "random":
            # 随机策略
            import random
            return random.choice(healthy_instances)
        
        # 默认返回第一个健康实例
        return healthy_instances[0]
    
    def mark_service_unhealthy(self, service_name: str, host: str, port: int):
        """标记服务为不健康
        
        Args:
            service_name: 服务名称
            host: 主机地址
            port: 端口号
        """
        service_key = f"{service_name}:{host}:{port}"
        self.service_health[service_key] = False
        self.logger.warning(f"服务标记为不健康: {service_key}")
    
    def mark_service_healthy(self, service_name: str, host: str, port: int):
        """标记服务为健康
        
        Args:
            service_name: 服务名称
            host: 主机地址
            port: 端口号
        """
        service_key = f"{service_name}:{host}:{port}"
        self.service_health[service_key] = True
        self.logger.info(f"服务标记为健康: {service_key}")
    
    def get_service_status(self) -> Dict[str, Any]:
        """获取服务状态
        
        Returns:
            Dict[str, Any]: 服务状态信息
        """
        status = {}
        
        for service_name, instances in self.services.items():
            status[service_name] = {
                "total_instances": len(instances),
                "healthy_instances": 0,
                "instances": []
            }
            
            for instance in instances:
                service_key = f"{service_name}:{instance.host}:{instance.port}"
                is_healthy = self.service_health.get(service_key, False)
                
                if is_healthy:
                    status[service_name]["healthy_instances"] += 1
                
                status[service_name]["instances"].append({
                    "host": instance.host,
                    "port": instance.port,
                    "healthy": is_healthy,
                    "request_count": self.request_counts.get(service_key, 0)
                })
        
        return status


class EnterpriseService(ABC):
    """企业级服务基类
    
    定义企业级服务的通用接口和功能
    """
    
    def __init__(self, config: ServiceConfig, security_manager: SecurityManager, 
                 metrics_collector: MetricsCollector, cache_manager: CacheManager):
        self.config = config
        self.security_manager = security_manager
        self.metrics_collector = metrics_collector
        self.cache_manager = cache_manager
        self.logger = logging.getLogger(f"{__name__}.{config.name}")
        self.is_running = False
        self.start_time = None
    
    @abstractmethod
    async def process_request(self, request_data: Dict[str, Any], 
                            user_context: Optional[UserContext] = None) -> Dict[str, Any]:
        """处理请求
        
        Args:
            request_data: 请求数据
            user_context: 用户上下文
            
        Returns:
            Dict[str, Any]: 响应数据
        """
        pass
    
    def require_auth(self, func):
        """认证装饰器
        
        Args:
            func: 被装饰的函数
            
        Returns:
            装饰后的函数
        """
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # 从请求中提取token
            token = kwargs.get("token")
            if not token:
                raise ValueError("缺少认证令牌")
            
            # 验证token
            user_context = self.security_manager.verify_token(token)
            if not user_context:
                raise ValueError("无效的认证令牌")
            
            # 将用户上下文添加到参数中
            kwargs["user_context"] = user_context
            return await func(*args, **kwargs)
        
        return wrapper
    
    def require_permission(self, resource: str, action: str):
        """权限检查装饰器
        
        Args:
            resource: 资源名称
            action: 操作类型
            
        Returns:
            装饰器函数
        """
        def decorator(func):
            @wraps(func)
            async def wrapper(*args, **kwargs):
                user_context = kwargs.get("user_context")
                if not user_context:
                    raise ValueError("缺少用户上下文")
                
                # 检查权限
                if not self.security_manager.check_permission(user_context, resource, action):
                    raise PermissionError(f"缺少权限: {resource}:{action}")
                
                return await func(*args, **kwargs)
            return wrapper
        return decorator
    
    async def handle_request(self, request_data: Dict[str, Any], 
                           user_context: Optional[UserContext] = None) -> Dict[str, Any]:
        """处理请求（带指标收集）
        
        Args:
            request_data: 请求数据
            user_context: 用户上下文
            
        Returns:
            Dict[str, Any]: 响应数据
        """
        request_id = str(uuid.uuid4())
        start_time = time.time()
        
        try:
            # 处理请求
            response = await self.process_request(request_data, user_context)
            
            # 记录成功指标
            response_time = time.time() - start_time
            metrics = RequestMetrics(
                request_id=request_id,
                service_name=self.config.name,
                endpoint=request_data.get("endpoint", "unknown"),
                method=request_data.get("method", "POST"),
                status_code=200,
                response_time=response_time,
                user_id=user_context.user_id if user_context else None
            )
            self.metrics_collector.record_request(metrics)
            
            return {
                "success": True,
                "data": response,
                "request_id": request_id,
                "response_time": response_time
            }
            
        except Exception as e:
            # 记录错误指标
            response_time = time.time() - start_time
            metrics = RequestMetrics(
                request_id=request_id,
                service_name=self.config.name,
                endpoint=request_data.get("endpoint", "unknown"),
                method=request_data.get("method", "POST"),
                status_code=500,
                response_time=response_time,
                user_id=user_context.user_id if user_context else None,
                error_message=str(e)
            )
            self.metrics_collector.record_request(metrics)
            
            self.logger.error(f"请求处理失败: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "request_id": request_id,
                "response_time": response_time
            }
    
    async def start(self):
        """启动服务"""
        self.is_running = True
        self.start_time = datetime.now()
        self.logger.info(f"服务 {self.config.name} 已启动")
    
    async def stop(self):
        """停止服务"""
        self.is_running = False
        self.logger.info(f"服务 {self.config.name} 已停止")
    
    def get_health(self) -> Dict[str, Any]:
        """获取健康状态
        
        Returns:
            Dict[str, Any]: 健康状态
        """
        uptime = (datetime.now() - self.start_time).total_seconds() if self.start_time else 0
        
        return {
            "service": self.config.name,
            "status": "healthy" if self.is_running else "stopped",
            "uptime": uptime,
            "version": "1.0.0",
            "timestamp": datetime.now().isoformat()
        }


class LLMService(EnterpriseService):
    """LLM服务
    
    提供大语言模型推理服务
    """
    
    def __init__(self, config: ServiceConfig, security_manager: SecurityManager,
                 metrics_collector: MetricsCollector, cache_manager: CacheManager):
        super().__init__(config, security_manager, metrics_collector, cache_manager)
        self.model_cache: Dict[str, Any] = {}
        self.request_queue: List[Dict[str, Any]] = []
    
    async def process_request(self, request_data: Dict[str, Any], 
                            user_context: Optional[UserContext] = None) -> Dict[str, Any]:
        """处理LLM推理请求
        
        Args:
            request_data: 请求数据
            user_context: 用户上下文
            
        Returns:
            Dict[str, Any]: 推理结果
        """
        prompt = request_data.get("prompt", "")
        model_name = request_data.get("model", "default")
        parameters = request_data.get("parameters", {})
        
        if not prompt:
            raise ValueError("缺少prompt参数")
        
        # 检查缓存
        cache_key = f"llm:{model_name}:{hashlib.md5(prompt.encode()).hexdigest()}"
        cached_result = self.cache_manager.get(cache_key)
        if cached_result:
            self.logger.info("返回缓存的LLM结果")
            return cached_result
        
        # 模拟LLM推理
        await asyncio.sleep(0.1)  # 模拟推理时间
        
        result = {
            "model": model_name,
            "prompt": prompt,
            "response": f"这是对提示 '{prompt[:50]}...' 的模拟回复",
            "tokens_used": len(prompt.split()) + 20,
            "parameters": parameters,
            "timestamp": datetime.now().isoformat()
        }
        
        # 缓存结果
        self.cache_manager.set(cache_key, result, ttl=1800)  # 30分钟缓存
        
        return result
    
    @asynccontextmanager
    async def batch_inference(self, requests: List[Dict[str, Any]]):
        """批量推理上下文管理器
        
        Args:
            requests: 请求列表
        """
        self.logger.info(f"开始批量推理，共 {len(requests)} 个请求")
        
        try:
            yield
        finally:
            self.logger.info("批量推理完成")
    
    async def fine_tune_model(self, training_data: List[Dict[str, Any]], 
                            model_name: str, user_context: UserContext) -> Dict[str, Any]:
        """微调模型
        
        Args:
            training_data: 训练数据
            model_name: 模型名称
            user_context: 用户上下文
            
        Returns:
            Dict[str, Any]: 微调结果
        """
        # 检查权限
        if not self.security_manager.check_permission(user_context, "llm", "fine_tune"):
            raise PermissionError("缺少模型微调权限")
        
        # 模拟微调过程
        self.logger.info(f"开始微调模型 {model_name}，训练数据: {len(training_data)} 条")
        await asyncio.sleep(1)  # 模拟微调时间
        
        fine_tuned_model_name = f"{model_name}_ft_{int(time.time())}"
        
        return {
            "original_model": model_name,
            "fine_tuned_model": fine_tuned_model_name,
            "training_samples": len(training_data),
            "status": "completed",
            "created_by": user_context.username,
            "created_at": datetime.now().isoformat()
        }


class VectorService(EnterpriseService):
    """向量服务
    
    提供向量存储和检索服务
    """
    
    def __init__(self, config: ServiceConfig, security_manager: SecurityManager,
                 metrics_collector: MetricsCollector, cache_manager: CacheManager):
        super().__init__(config, security_manager, metrics_collector, cache_manager)
        self.vector_store: Dict[str, List[float]] = {}
        self.metadata_store: Dict[str, Dict[str, Any]] = {}
        self.index_stats = {"total_vectors": 0, "dimensions": 0}
    
    async def process_request(self, request_data: Dict[str, Any], 
                            user_context: Optional[UserContext] = None) -> Dict[str, Any]:
        """处理向量服务请求
        
        Args:
            request_data: 请求数据
            user_context: 用户上下文
            
        Returns:
            Dict[str, Any]: 处理结果
        """
        action = request_data.get("action")
        
        if action == "search":
            return await self._search_vectors(request_data)
        elif action == "insert":
            return await self._insert_vectors(request_data)
        elif action == "delete":
            return await self._delete_vectors(request_data)
        elif action == "stats":
            return self._get_stats()
        else:
            raise ValueError(f"不支持的操作: {action}")
    
    async def _search_vectors(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """搜索向量
        
        Args:
            request_data: 请求数据
            
        Returns:
            Dict[str, Any]: 搜索结果
        """
        query_vector = request_data.get("vector", [])
        top_k = request_data.get("top_k", 10)
        
        if not query_vector:
            raise ValueError("缺少查询向量")
        
        # 检查缓存
        cache_key = f"vector_search:{hashlib.md5(str(query_vector).encode()).hexdigest()}:{top_k}"
        cached_result = self.cache_manager.get(cache_key)
        if cached_result:
            return cached_result
        
        # 模拟向量搜索
        await asyncio.sleep(0.05)  # 模拟搜索时间
        
        # 简单的模拟搜索结果
        results = []
        for i, (doc_id, vector) in enumerate(list(self.vector_store.items())[:top_k]):
            # 模拟相似度计算
            similarity = max(0, 1 - (i * 0.1))  # 递减的相似度
            
            results.append({
                "id": doc_id,
                "similarity": similarity,
                "metadata": self.metadata_store.get(doc_id, {})
            })
        
        result = {
            "query_vector_dim": len(query_vector),
            "results": results,
            "total_found": len(results),
            "search_time": 0.05
        }
        
        # 缓存结果
        self.cache_manager.set(cache_key, result, ttl=600)  # 10分钟缓存
        
        return result
    
    async def _insert_vectors(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """插入向量
        
        Args:
            request_data: 请求数据
            
        Returns:
            Dict[str, Any]: 插入结果
        """
        vectors = request_data.get("vectors", [])
        metadata_list = request_data.get("metadata", [])
        
        if not vectors:
            raise ValueError("缺少向量数据")
        
        inserted_count = 0
        for i, vector in enumerate(vectors):
            doc_id = f"doc_{int(time.time())}_{i}"
            self.vector_store[doc_id] = vector
            
            if i < len(metadata_list):
                self.metadata_store[doc_id] = metadata_list[i]
            
            inserted_count += 1
        
        # 更新统计信息
        self.index_stats["total_vectors"] = len(self.vector_store)
        if vectors:
            self.index_stats["dimensions"] = len(vectors[0])
        
        return {
            "inserted_count": inserted_count,
            "total_vectors": self.index_stats["total_vectors"]
        }
    
    async def _delete_vectors(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """删除向量
        
        Args:
            request_data: 请求数据
            
        Returns:
            Dict[str, Any]: 删除结果
        """
        doc_ids = request_data.get("ids", [])
        
        deleted_count = 0
        for doc_id in doc_ids:
            if doc_id in self.vector_store:
                del self.vector_store[doc_id]
                if doc_id in self.metadata_store:
                    del self.metadata_store[doc_id]
                deleted_count += 1
        
        # 更新统计信息
        self.index_stats["total_vectors"] = len(self.vector_store)
        
        return {
            "deleted_count": deleted_count,
            "total_vectors": self.index_stats["total_vectors"]
        }
    
    def _get_stats(self) -> Dict[str, Any]:
        """获取统计信息
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        return {
            "total_vectors": self.index_stats["total_vectors"],
            "dimensions": self.index_stats["dimensions"],
            "memory_usage": len(self.vector_store) * self.index_stats.get("dimensions", 0) * 4,  # 假设float32
            "metadata_count": len(self.metadata_store)
        }


class APIGateway(EnterpriseService):
    """API网关
    
    提供统一的API入口和路由功能
    """
    
    def __init__(self, config: ServiceConfig, security_manager: SecurityManager,
                 metrics_collector: MetricsCollector, cache_manager: CacheManager,
                 load_balancer: LoadBalancer):
        super().__init__(config, security_manager, metrics_collector, cache_manager)
        self.load_balancer = load_balancer
        self.rate_limits: Dict[str, Dict[str, Any]] = {}
        self.routes = {
            "/api/v1/llm": "llm-service",
            "/api/v1/vector": "vector-service",
            "/api/v1/auth": "auth-service"
        }
    
    async def process_request(self, request_data: Dict[str, Any], 
                            user_context: Optional[UserContext] = None) -> Dict[str, Any]:
        """处理网关请求
        
        Args:
            request_data: 请求数据
            user_context: 用户上下文
            
        Returns:
            Dict[str, Any]: 响应数据
        """
        path = request_data.get("path", "")
        method = request_data.get("method", "GET")
        
        # 路由匹配
        target_service = None
        for route_path, service_name in self.routes.items():
            if path.startswith(route_path):
                target_service = service_name
                break
        
        if not target_service:
            raise ValueError(f"未找到路由: {path}")
        
        # 速率限制检查
        if user_context:
            await self._check_rate_limit(user_context.user_id, path)
        
        # 获取服务实例
        service_instance = self.load_balancer.get_service_instance(target_service)
        if not service_instance:
            raise ValueError(f"服务 {target_service} 不可用")
        
        # 转发请求（模拟）
        self.logger.info(f"转发请求到 {target_service}: {service_instance.host}:{service_instance.port}")
        
        # 模拟服务调用
        await asyncio.sleep(0.02)  # 模拟网络延迟
        
        return {
            "service": target_service,
            "instance": f"{service_instance.host}:{service_instance.port}",
            "path": path,
            "method": method,
            "response": f"来自 {target_service} 的响应",
            "timestamp": datetime.now().isoformat()
        }
    
    async def _check_rate_limit(self, user_id: str, path: str):
        """检查速率限制
        
        Args:
            user_id: 用户ID
            path: 请求路径
        """
        current_time = time.time()
        window_size = 60  # 1分钟窗口
        max_requests = 100  # 每分钟最大请求数
        
        key = f"{user_id}:{path}"
        
        if key not in self.rate_limits:
            self.rate_limits[key] = {"requests": [], "blocked_until": 0}
        
        rate_limit_data = self.rate_limits[key]
        
        # 检查是否仍在阻塞期
        if current_time < rate_limit_data["blocked_until"]:
            raise ValueError("请求频率过高，请稍后再试")
        
        # 清理过期的请求记录
        rate_limit_data["requests"] = [
            req_time for req_time in rate_limit_data["requests"]
            if current_time - req_time < window_size
        ]
        
        # 检查是否超过限制
        if len(rate_limit_data["requests"]) >= max_requests:
            # 阻塞用户一段时间
            rate_limit_data["blocked_until"] = current_time + 60  # 阻塞1分钟
            raise ValueError("请求频率过高，已被暂时阻塞")
        
        # 记录当前请求
        rate_limit_data["requests"].append(current_time)
    
    def add_route(self, path: str, service_name: str):
        """添加路由
        
        Args:
            path: 路径
            service_name: 服务名称
        """
        self.routes[path] = service_name
        self.logger.info(f"添加路由: {path} -> {service_name}")
    
    def get_routes(self) -> Dict[str, str]:
        """获取所有路由
        
        Returns:
            Dict[str, str]: 路由映射
        """
        return self.routes.copy()


class EnterpriseArchitectureDemo:
    """企业级架构演示类
    
    提供完整的企业级LangChain应用架构演示
    """
    
    def __init__(self):
        # 初始化核心组件
        self.security_manager = SecurityManager("enterprise_secret_key_2024")
        self.metrics_collector = MetricsCollector()
        self.cache_manager = CacheManager()
        self.load_balancer = LoadBalancer()
        
        # 初始化服务
        self.services: Dict[str, EnterpriseService] = {}
        self.logger = logging.getLogger(f"{__name__}.EnterpriseArchitectureDemo")
        
        # 设置演示环境
        self._setup_demo_environment()
    
    def _setup_demo_environment(self):
        """设置演示环境"""
        # 创建服务配置
        llm_config = ServiceConfig(
            name="llm-service",
            service_type=ServiceType.LLM,
            host="localhost",
            port=8001,
            replicas=2
        )
        
        vector_config = ServiceConfig(
            name="vector-service",
            service_type=ServiceType.VECTOR,
            host="localhost",
            port=8002,
            replicas=2
        )
        
        gateway_config = ServiceConfig(
            name="api-gateway",
            service_type=ServiceType.GATEWAY,
            host="localhost",
            port=8000
        )
        
        # 创建服务实例
        self.services["llm"] = LLMService(
            llm_config, self.security_manager, 
            self.metrics_collector, self.cache_manager
        )
        
        self.services["vector"] = VectorService(
            vector_config, self.security_manager,
            self.metrics_collector, self.cache_manager
        )
        
        self.services["gateway"] = APIGateway(
            gateway_config, self.security_manager,
            self.metrics_collector, self.cache_manager,
            self.load_balancer
        )
        
        # 注册服务到负载均衡器
        self.load_balancer.register_service(llm_config)
        self.load_balancer.register_service(vector_config)
        
        # 创建演示用户
        self._create_demo_users()
    
    def _create_demo_users(self):
        """创建演示用户"""
        self.demo_users = {
            "admin": UserContext(
                user_id="user_001",
                username="admin",
                roles=["admin"],
                permissions=["*:*"],
                organization="demo_org",
                session_id=str(uuid.uuid4())
            ),
            "developer": UserContext(
                user_id="user_002",
                username="developer",
                roles=["developer"],
                permissions=["llm:query", "llm:fine_tune", "vector:search"],
                organization="demo_org",
                session_id=str(uuid.uuid4())
            ),
            "user": UserContext(
                user_id="user_003",
                username="regular_user",
                roles=["user"],
                permissions=["llm:query", "vector:search"],
                organization="demo_org",
                session_id=str(uuid.uuid4())
            )
        }
    
    def demo_security_management(self):
        """演示安全管理"""
        print("\n" + "="*60)
        print("🔐 安全管理演示")
        print("="*60)
        
        # 生成令牌
        print("\n📋 用户令牌生成:")
        tokens = {}
        for username, user_context in self.demo_users.items():
            token = self.security_manager.generate_token(user_context)
            tokens[username] = token
            print(f"\n🔹 {username}:")
            print(f"   用户ID: {user_context.user_id}")
            print(f"   角色: {', '.join(user_context.roles)}")
            print(f"   令牌: {token[:50]}...")
        
        # 验证令牌
        print("\n🔍 令牌验证:")
        for username, token in tokens.items():
            user_context = self.security_manager.verify_token(token)
            if user_context:
                print(f"\n✅ {username} 令牌验证成功")
                print(f"   会话ID: {user_context.session_id}")
                print(f"   过期时间: {user_context.expires_at}")
            else:
                print(f"\n❌ {username} 令牌验证失败")
        
        # 权限检查
        print("\n🛡️ 权限检查:")
        test_permissions = [
            ("llm", "query"),
            ("llm", "fine_tune"),
            ("vector", "search"),
            ("admin", "manage")
        ]
        
        for username, user_context in self.demo_users.items():
            print(f"\n🔹 {username} 权限:")
            for resource, action in test_permissions:
                has_permission = self.security_manager.check_permission(
                    user_context, resource, action
                )
                status = "✅" if has_permission else "❌"
                print(f"   {status} {resource}:{action}")
        
        # 活跃会话
        print("\n📊 活跃会话:")
        sessions = self.security_manager.get_active_sessions()
        print(json.dumps(sessions, indent=2, ensure_ascii=False))
    
    def demo_load_balancing(self):
        """演示负载均衡"""
        print("\n" + "="*60)
        print("⚖️ 负载均衡演示")
        print("="*60)
        
        # 注册多个服务实例
        print("\n📋 注册服务实例:")
        
        # LLM服务实例
        for i in range(3):
            config = ServiceConfig(
                name="llm-service",
                service_type=ServiceType.LLM,
                host=f"llm-host-{i+1}",
                port=8001 + i
            )
            self.load_balancer.register_service(config)
            print(f"   ✅ LLM服务实例 {i+1}: {config.host}:{config.port}")
        
        # 向量服务实例
        for i in range(2):
            config = ServiceConfig(
                name="vector-service",
                service_type=ServiceType.VECTOR,
                host=f"vector-host-{i+1}",
                port=8002 + i
            )
            self.load_balancer.register_service(config)
            print(f"   ✅ 向量服务实例 {i+1}: {config.host}:{config.port}")
        
        # 演示负载均衡
        print("\n🔄 负载均衡演示:")
        print("\n轮询策略 - LLM服务:")
        for i in range(5):
            instance = self.load_balancer.get_service_instance("llm-service", "round_robin")
            if instance:
                print(f"   请求 {i+1}: {instance.host}:{instance.port}")
        
        print("\n随机策略 - 向量服务:")
        for i in range(5):
            instance = self.load_balancer.get_service_instance("vector-service", "random")
            if instance:
                print(f"   请求 {i+1}: {instance.host}:{instance.port}")
        
        # 服务健康状态
        print("\n📊 服务状态:")
        status = self.load_balancer.get_service_status()
        print(json.dumps(status, indent=2, ensure_ascii=False))
        
        # 模拟服务故障
        print("\n⚠️ 模拟服务故障:")
        self.load_balancer.mark_service_unhealthy("llm-service", "llm-host-1", 8001)
        print("   ❌ llm-host-1:8001 标记为不健康")
        
        print("\n故障后的负载均衡:")
        for i in range(3):
            instance = self.load_balancer.get_service_instance("llm-service")
            if instance:
                print(f"   请求 {i+1}: {instance.host}:{instance.port}")
        
        # 恢复服务
        print("\n🔄 恢复服务:")
        self.load_balancer.mark_service_healthy("llm-service", "llm-host-1", 8001)
        print("   ✅ llm-host-1:8001 恢复健康")
    
    async def demo_service_communication(self):
        """演示服务间通信"""
        print("\n" + "="*60)
        print("🔗 服务间通信演示")
        print("="*60)
        
        # 启动服务
        print("\n🚀 启动服务:")
        for name, service in self.services.items():
            await service.start()
            print(f"   ✅ {name} 服务已启动")
        
        # 获取用户令牌
        admin_token = self.security_manager.generate_token(self.demo_users["admin"])
        user_token = self.security_manager.generate_token(self.demo_users["user"])
        
        # LLM服务调用
        print("\n🤖 LLM服务调用:")
        llm_request = {
            "endpoint": "/api/v1/llm/generate",
            "method": "POST",
            "prompt": "解释什么是企业级架构",
            "model": "gpt-4",
            "parameters": {"temperature": 0.7, "max_tokens": 100}
        }
        
        llm_response = await self.services["llm"].handle_request(
            llm_request, self.demo_users["admin"]
        )
        print(f"   📤 请求: {llm_request['prompt']}")
        print(f"   📥 响应: {llm_response['success']}")
        if llm_response["success"]:
            print(f"   🎯 结果: {llm_response['data']['response'][:100]}...")
        
        # 向量服务调用
        print("\n🔍 向量服务调用:")
        
        # 插入向量
        insert_request = {
            "endpoint": "/api/v1/vector/insert",
            "method": "POST",
            "action": "insert",
            "vectors": [[0.1, 0.2, 0.3, 0.4], [0.5, 0.6, 0.7, 0.8]],
            "metadata": [
                {"title": "文档1", "category": "技术"},
                {"title": "文档2", "category": "业务"}
            ]
        }
        
        insert_response = await self.services["vector"].handle_request(
            insert_request, self.demo_users["admin"]
        )
        print(f"   📤 插入向量: {len(insert_request['vectors'])} 个")
        print(f"   📥 插入结果: {insert_response['data']['inserted_count']} 个成功")
        
        # 搜索向量
        search_request = {
            "endpoint": "/api/v1/vector/search",
            "method": "POST",
            "action": "search",
            "vector": [0.1, 0.2, 0.3, 0.4],
            "top_k": 5
        }
        
        search_response = await self.services["vector"].handle_request(
            search_request, self.demo_users["user"]
        )
        print(f"   📤 搜索向量: top_k={search_request['top_k']}")
        print(f"   📥 搜索结果: {len(search_response['data']['results'])} 个匹配")
        
        # API网关调用
        print("\n🌐 API网关调用:")
        gateway_request = {
            "endpoint": "/api/v1/gateway/route",
            "method": "POST",
            "path": "/api/v1/llm/generate",
            "target_data": llm_request
        }
        
        gateway_response = await self.services["gateway"].handle_request(
            gateway_request, self.demo_users["user"]
        )
        print(f"   📤 网关路由: {gateway_request['path']}")
        print(f"   📥 路由结果: {gateway_response['data']['service']}")
    
    def demo_monitoring_metrics(self):
        """演示监控和指标"""
        print("\n" + "="*60)
        print("📊 监控和指标演示")
        print("="*60)
        
        # 生成一些模拟指标数据
        print("\n📈 生成模拟指标数据:")
        
        services = ["llm-service", "vector-service", "api-gateway"]
        endpoints = ["/generate", "/search", "/insert", "/route"]
        
        for i in range(20):
            metrics = RequestMetrics(
                request_id=f"req_{i:03d}",
                service_name=services[i % len(services)],
                endpoint=endpoints[i % len(endpoints)],
                method="POST",
                status_code=200 if i % 10 != 9 else 500,  # 10%错误率
                response_time=0.1 + (i % 5) * 0.05,  # 0.1-0.35秒
                user_id=f"user_{(i % 3) + 1:03d}",
                timestamp=datetime.now() - timedelta(seconds=i*10)
            )
            self.metrics_collector.record_request(metrics)
        
        print(f"   ✅ 生成了 20 条指标记录")
        
        # 指标摘要
        print("\n📋 指标摘要:")
        summary = self.metrics_collector.get_metrics_summary(3600)  # 1小时窗口
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        
        # 健康状态
        print("\n🏥 系统健康状态:")
        health = self.metrics_collector.get_health_status()
        print(json.dumps(health, indent=2, ensure_ascii=False))
        
        # 缓存统计
        print("\n💾 缓存统计:")
        cache_stats = self.cache_manager.get_stats()
        print(json.dumps(cache_stats, indent=2, ensure_ascii=False))
        
        # 服务健康检查
        print("\n🔍 服务健康检查:")
        for name, service in self.services.items():
            health_status = service.get_health()
            print(f"\n🔹 {name}:")
            print(json.dumps(health_status, indent=4, ensure_ascii=False))
    
    def demo_caching_strategy(self):
        """演示缓存策略"""
        print("\n" + "="*60)
        print("💾 缓存策略演示")
        print("="*60)
        
        # 设置测试数据
        test_data = {
            "user_profile_001": {"name": "张三", "role": "开发者", "department": "技术部"},
            "llm_response_abc123": {"prompt": "什么是AI?", "response": "人工智能是..."},
            "vector_search_xyz789": {"query": [0.1, 0.2], "results": [{"id": "doc1", "score": 0.95}]}
        }
        
        print("\n📝 设置缓存数据:")
        for key, value in test_data.items():
            self.cache_manager.set(key, value, ttl=1800)  # 30分钟TTL
            print(f"   ✅ 设置缓存: {key}")
        
        print("\n🔍 读取缓存数据:")
        for key in test_data.keys():
            cached_value = self.cache_manager.get(key)
            if cached_value:
                print(f"   ✅ 缓存命中: {key}")
                print(f"      数据: {str(cached_value)[:50]}...")
            else:
                print(f"   ❌ 缓存未命中: {key}")
        
        # 测试缓存未命中
        print("\n❓ 测试缓存未命中:")
        non_existent_key = "non_existent_key_123"
        result = self.cache_manager.get(non_existent_key)
        print(f"   查询不存在的键 '{non_existent_key}': {result}")
        
        # 缓存统计
        print("\n📊 缓存统计:")
        stats = self.cache_manager.get_stats()
        print(json.dumps(stats, indent=2, ensure_ascii=False))
        
        # 缓存清理
        print("\n🧹 缓存清理:")
        for key in list(test_data.keys())[:2]:  # 删除前两个
            self.cache_manager.delete(key)
            print(f"   🗑️ 删除缓存: {key}")
        
        # 验证删除
        print("\n✅ 验证删除:")
        for key in test_data.keys():
            cached_value = self.cache_manager.get(key)
            status = "存在" if cached_value else "已删除"
            print(f"   {key}: {status}")
    
    def demo_deployment_strategies(self):
        """演示部署策略"""
        print("\n" + "="*60)
        print("🚀 部署策略演示")
        print("="*60)
        
        deployment_configs = {
            DeploymentMode.STANDALONE: {
                "description": "单机部署 - 适合开发和小规模应用",
                "services": 1,
                "replicas": 1,
                "resources": {"cpu": "2 cores", "memory": "4GB"},
                "pros": ["简单部署", "低成本", "易于调试"],
                "cons": ["单点故障", "扩展性差", "性能有限"]
            },
            DeploymentMode.CLUSTER: {
                "description": "集群部署 - 适合中等规模企业应用",
                "services": 3,
                "replicas": 2,
                "resources": {"cpu": "8 cores", "memory": "16GB"},
                "pros": ["高可用", "负载分担", "故障恢复"],
                "cons": ["配置复杂", "成本较高", "网络依赖"]
            },
            DeploymentMode.KUBERNETES: {
                "description": "Kubernetes部署 - 适合大规模云原生应用",
                "services": 5,
                "replicas": 3,
                "resources": {"cpu": "16 cores", "memory": "32GB"},
                "pros": ["自动扩缩容", "服务发现", "滚动更新", "资源管理"],
                "cons": ["学习成本高", "运维复杂", "资源开销"]
            },
            DeploymentMode.SERVERLESS: {
                "description": "无服务器部署 - 适合事件驱动和按需计算",
                "services": "按需",
                "replicas": "自动",
                "resources": {"cpu": "动态分配", "memory": "动态分配"},
                "pros": ["按需付费", "自动扩展", "零运维", "快速部署"],
                "cons": ["冷启动延迟", "供应商锁定", "调试困难"]
            }
        }
        
        for mode, config in deployment_configs.items():
            print(f"\n🔹 {mode.value.upper()}:")
            print(f"   📝 描述: {config['description']}")
            print(f"   🏗️ 服务数: {config['services']}")
            print(f"   🔄 副本数: {config['replicas']}")
            print(f"   💻 资源需求: {config['resources']}")
            print(f"   ✅ 优势: {', '.join(config['pros'])}")
            print(f"   ⚠️ 劣势: {', '.join(config['cons'])}")
        
        # 部署建议
        print("\n💡 部署建议:")
        recommendations = {
            "开发环境": DeploymentMode.STANDALONE,
            "测试环境": DeploymentMode.CLUSTER,
            "生产环境": DeploymentMode.KUBERNETES,
            "边缘计算": DeploymentMode.SERVERLESS
        }
        
        for env, mode in recommendations.items():
            print(f"   🎯 {env}: 推荐使用 {mode.value}")
    
    def demo_security_best_practices(self):
        """演示安全最佳实践"""
        print("\n" + "="*60)
        print("🔒 安全最佳实践演示")
        print("="*60)
        
        security_practices = {
            "认证与授权": {
                "JWT令牌": "使用短期令牌，定期轮换",
                "多因素认证": "结合密码、短信、生物识别",
                "角色权限": "最小权限原则，基于角色的访问控制",
                "会话管理": "安全的会话存储和过期机制"
            },
            "数据保护": {
                "传输加密": "HTTPS/TLS 1.3加密所有通信",
                "存储加密": "敏感数据静态加密存储",
                "数据脱敏": "日志和监控中隐藏敏感信息",
                "备份安全": "加密备份，安全的恢复流程"
            },
            "网络安全": {
                "防火墙": "配置严格的入站和出站规则",
                "VPN接入": "远程访问通过VPN隧道",
                "DDoS防护": "流量监控和攻击检测",
                "API限流": "防止API滥用和暴力攻击"
            },
            "监控审计": {
                "访问日志": "记录所有用户操作和系统事件",
                "异常检测": "自动识别可疑行为模式",
                "合规报告": "定期生成安全合规报告",
                "事件响应": "建立安全事件响应流程"
            }
        }
        
        for category, practices in security_practices.items():
            print(f"\n🔹 {category}:")
            for practice, description in practices.items():
                print(f"   ✅ {practice}: {description}")
        
        # 安全检查清单
        print("\n📋 安全检查清单:")
        checklist = [
            "✅ 所有API端点都需要认证",
            "✅ 敏感操作需要额外权限验证",
            "✅ 用户输入进行严格验证和过滤",
            "✅ 错误信息不泄露系统内部信息",
            "✅ 定期更新依赖库和安全补丁",
            "✅ 实施代码安全审查流程",
            "✅ 配置安全的默认设置",
            "✅ 建立灾难恢复计划"
        ]
        
        for item in checklist:
            print(f"   {item}")
    
    async def run_comprehensive_demo(self):
        """运行完整的企业级架构演示"""
        print("🏢 LangChain企业级应用架构演示")
        print("="*80)
        
        try:
            # 1. 安全管理演示
            self.demo_security_management()
            
            # 2. 负载均衡演示
            self.demo_load_balancing()
            
            # 3. 服务间通信演示
            await self.demo_service_communication()
            
            # 4. 监控指标演示
            self.demo_monitoring_metrics()
            
            # 5. 缓存策略演示
            self.demo_caching_strategy()
            
            # 6. 部署策略演示
            self.demo_deployment_strategies()
            
            # 7. 安全最佳实践演示
            self.demo_security_best_practices()
            
            print("\n" + "="*80)
            print("🎉 企业级架构演示完成!")
            print("="*80)
            
        except Exception as e:
            print(f"\n❌ 演示过程中发生错误: {str(e)}")
            import traceback
            traceback.print_exc()
        
        finally:
            # 清理资源
            print("\n🧹 清理资源...")
            for name, service in self.services.items():
                await service.stop()
                print(f"   ✅ {name} 服务已停止")


def interactive_demo():
    """交互式演示函数"""
    print("🏢 LangChain企业级应用架构交互式演示")
    print("="*60)
    
    demo = EnterpriseArchitectureDemo()
    
    while True:
        print("\n📋 可用演示选项:")
        print("1. 安全管理演示")
        print("2. 负载均衡演示")
        print("3. 服务间通信演示")
        print("4. 监控指标演示")
        print("5. 缓存策略演示")
        print("6. 部署策略演示")
        print("7. 安全最佳实践演示")
        print("8. 运行完整演示")
        print("0. 退出")
        
        try:
            choice = input("\n请选择演示选项 (0-8): ").strip()
            
            if choice == "0":
                print("\n👋 感谢使用企业级架构演示!")
                break
            elif choice == "1":
                demo.demo_security_management()
            elif choice == "2":
                demo.demo_load_balancing()
            elif choice == "3":
                asyncio.run(demo.demo_service_communication())
            elif choice == "4":
                demo.demo_monitoring_metrics()
            elif choice == "5":
                demo.demo_caching_strategy()
            elif choice == "6":
                demo.demo_deployment_strategies()
            elif choice == "7":
                demo.demo_security_best_practices()
            elif choice == "8":
                asyncio.run(demo.run_comprehensive_demo())
            else:
                print("\n❌ 无效选择，请重新输入")
                
        except KeyboardInterrupt:
            print("\n\n👋 演示已中断")
            break
        except Exception as e:
            print(f"\n❌ 发生错误: {str(e)}")


if __name__ == "__main__":
    # 设置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 运行交互式演示
    interactive_demo()