#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
中间件模块

本模块提供各种中间件功能：
1. 请求/响应处理中间件
2. CORS跨域中间件
3. 限流中间件
4. 安全中间件
5. 监控中间件
6. 错误处理中间件

Author: Assistant
Date: 2024
"""

import time
import uuid
import json
from typing import Callable, Dict, Any, Optional, List, Set
from datetime import datetime, timedelta
from collections import defaultdict, deque

from fastapi import Request, Response, HTTPException, status
from fastapi.middleware.base import BaseHTTPMiddleware
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import RequestResponseEndpoint
from starlette.types import ASGIApp
import asyncio
from contextlib import asynccontextmanager

from .config import get_settings
from .logging import get_logger, log_request, log_error, log_performance
from .cache import get_cache_manager
from .exceptions import (
    RateLimitException,
    SecurityException,
    ValidationException
)


class RequestContextMiddleware(BaseHTTPMiddleware):
    """
    请求上下文中间件
    
    为每个请求添加唯一ID和上下文信息
    """
    
    def __init__(self, app: ASGIApp):
        """
        初始化请求上下文中间件
        
        Args:
            app: ASGI应用
        """
        super().__init__(app)
        self.logger = get_logger('middleware.context')
    
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """
        处理请求
        
        Args:
            request: 请求对象
            call_next: 下一个处理器
            
        Returns:
            Response: 响应对象
        """
        # 生成请求ID
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        
        # 记录请求开始时间
        start_time = time.time()
        request.state.start_time = start_time
        
        # 获取客户端信息
        client_ip = self._get_client_ip(request)
        user_agent = request.headers.get("user-agent", "")
        
        request.state.client_ip = client_ip
        request.state.user_agent = user_agent
        
        # 记录请求日志
        log_request(
            method=request.method,
            url=str(request.url),
            client_ip=client_ip,
            user_agent=user_agent,
            request_id=request_id
        )
        
        try:
            # 处理请求
            response = await call_next(request)
            
            # 计算处理时间
            process_time = time.time() - start_time
            
            # 添加响应头
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Process-Time"] = str(process_time)
            
            # 记录性能日志
            log_performance(
                endpoint=f"{request.method} {request.url.path}",
                duration=process_time,
                status_code=response.status_code,
                request_id=request_id
            )
            
            return response
        
        except Exception as e:
            # 记录错误日志
            process_time = time.time() - start_time
            log_error(
                error=str(e),
                endpoint=f"{request.method} {request.url.path}",
                request_id=request_id,
                duration=process_time
            )
            raise
    
    def _get_client_ip(self, request: Request) -> str:
        """
        获取客户端IP地址
        
        Args:
            request: 请求对象
            
        Returns:
            str: 客户端IP地址
        """
        # 检查代理头
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip
        
        # 返回直连IP
        return request.client.host if request.client else "unknown"


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    限流中间件
    
    实现基于IP和用户的请求限流
    """
    
    def __init__(self, app: ASGIApp, requests_per_minute: int = 60, 
                 requests_per_hour: int = 1000, burst_size: int = 10):
        """
        初始化限流中间件
        
        Args:
            app: ASGI应用
            requests_per_minute: 每分钟请求限制
            requests_per_hour: 每小时请求限制
            burst_size: 突发请求大小
        """
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.requests_per_hour = requests_per_hour
        self.burst_size = burst_size
        
        # 使用滑动窗口计数器
        self.minute_windows: Dict[str, deque] = defaultdict(deque)
        self.hour_windows: Dict[str, deque] = defaultdict(deque)
        self.burst_counters: Dict[str, int] = defaultdict(int)
        self.last_reset: Dict[str, datetime] = defaultdict(lambda: datetime.now())
        
        self.logger = get_logger('middleware.ratelimit')
        self.cache_manager = get_cache_manager()
    
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """
        处理请求
        
        Args:
            request: 请求对象
            call_next: 下一个处理器
            
        Returns:
            Response: 响应对象
            
        Raises:
            HTTPException: 限流异常
        """
        # 获取客户端标识
        client_id = self._get_client_id(request)
        
        # 检查是否在白名单中
        if await self._is_whitelisted(client_id, request):
            return await call_next(request)
        
        # 检查限流
        if not await self._check_rate_limit(client_id):
            self.logger.warning(f"Rate limit exceeded for client: {client_id}")
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={
                    "error": "Rate limit exceeded",
                    "message": "请求过于频繁，请稍后再试",
                    "retry_after": 60
                },
                headers={"Retry-After": "60"}
            )
        
        # 记录请求
        await self._record_request(client_id)
        
        return await call_next(request)
    
    def _get_client_id(self, request: Request) -> str:
        """
        获取客户端标识
        
        Args:
            request: 请求对象
            
        Returns:
            str: 客户端标识
        """
        # 优先使用用户ID（如果已认证）
        if hasattr(request.state, 'user_id'):
            return f"user:{request.state.user_id}"
        
        # 使用IP地址
        client_ip = getattr(request.state, 'client_ip', 'unknown')
        return f"ip:{client_ip}"
    
    async def _is_whitelisted(self, client_id: str, request: Request) -> bool:
        """
        检查是否在白名单中
        
        Args:
            client_id: 客户端标识
            request: 请求对象
            
        Returns:
            bool: 是否在白名单中
        """
        # 检查IP白名单
        settings = get_settings()
        if hasattr(settings, 'rate_limit') and hasattr(settings.rate_limit, 'whitelist_ips'):
            client_ip = getattr(request.state, 'client_ip', '')
            if client_ip in settings.rate_limit.whitelist_ips:
                return True
        
        # 检查用户白名单
        if client_id.startswith('user:'):
            user_id = client_id[5:]
            whitelist_key = f"rate_limit:whitelist:user:{user_id}"
            is_whitelisted = await self.cache_manager.get(whitelist_key)
            return is_whitelisted == "true"
        
        return False
    
    async def _check_rate_limit(self, client_id: str) -> bool:
        """
        检查限流
        
        Args:
            client_id: 客户端标识
            
        Returns:
            bool: 是否允许请求
        """
        now = datetime.now()
        
        # 检查突发限制
        if not self._check_burst_limit(client_id, now):
            return False
        
        # 检查分钟限制
        if not await self._check_minute_limit(client_id, now):
            return False
        
        # 检查小时限制
        if not await self._check_hour_limit(client_id, now):
            return False
        
        return True
    
    def _check_burst_limit(self, client_id: str, now: datetime) -> bool:
        """
        检查突发限制
        
        Args:
            client_id: 客户端标识
            now: 当前时间
            
        Returns:
            bool: 是否允许请求
        """
        # 重置突发计数器（每秒重置）
        last_reset = self.last_reset[client_id]
        if (now - last_reset).total_seconds() >= 1:
            self.burst_counters[client_id] = 0
            self.last_reset[client_id] = now
        
        # 检查突发限制
        if self.burst_counters[client_id] >= self.burst_size:
            return False
        
        return True
    
    async def _check_minute_limit(self, client_id: str, now: datetime) -> bool:
        """
        检查分钟限制
        
        Args:
            client_id: 客户端标识
            now: 当前时间
            
        Returns:
            bool: 是否允许请求
        """
        # 使用缓存存储计数
        minute_key = f"rate_limit:minute:{client_id}:{now.strftime('%Y%m%d%H%M')}"
        count = await self.cache_manager.get(minute_key)
        count = int(count) if count else 0
        
        if count >= self.requests_per_minute:
            return False
        
        return True
    
    async def _check_hour_limit(self, client_id: str, now: datetime) -> bool:
        """
        检查小时限制
        
        Args:
            client_id: 客户端标识
            now: 当前时间
            
        Returns:
            bool: 是否允许请求
        """
        # 使用缓存存储计数
        hour_key = f"rate_limit:hour:{client_id}:{now.strftime('%Y%m%d%H')}"
        count = await self.cache_manager.get(hour_key)
        count = int(count) if count else 0
        
        if count >= self.requests_per_hour:
            return False
        
        return True
    
    async def _record_request(self, client_id: str):
        """
        记录请求
        
        Args:
            client_id: 客户端标识
        """
        now = datetime.now()
        
        # 增加突发计数器
        self.burst_counters[client_id] += 1
        
        # 增加分钟计数
        minute_key = f"rate_limit:minute:{client_id}:{now.strftime('%Y%m%d%H%M')}"
        await self.cache_manager.increment(minute_key, expire=60)
        
        # 增加小时计数
        hour_key = f"rate_limit:hour:{client_id}:{now.strftime('%Y%m%d%H')}"
        await self.cache_manager.increment(hour_key, expire=3600)


class SecurityMiddleware(BaseHTTPMiddleware):
    """
    安全中间件
    
    实现各种安全检查和防护
    """
    
    def __init__(self, app: ASGIApp):
        """
        初始化安全中间件
        
        Args:
            app: ASGI应用
        """
        super().__init__(app)
        self.logger = get_logger('middleware.security')
        self.settings = get_settings()
        
        # 恶意IP黑名单
        self.blocked_ips: Set[str] = set()
        
        # 可疑请求模式
        self.suspicious_patterns = [
            r'<script[^>]*>.*?</script>',  # XSS
            r'union.*select',              # SQL注入
            r'\.\./',                     # 路径遍历
            r'eval\(',                     # 代码注入
            r'exec\(',                     # 代码执行
        ]
    
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """
        处理请求
        
        Args:
            request: 请求对象
            call_next: 下一个处理器
            
        Returns:
            Response: 响应对象
            
        Raises:
            HTTPException: 安全异常
        """
        # 检查IP黑名单
        client_ip = getattr(request.state, 'client_ip', '')
        if client_ip in self.blocked_ips:
            self.logger.warning(f"Blocked IP attempted access: {client_ip}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied"
            )
        
        # 检查请求大小
        if not await self._check_request_size(request):
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Request too large"
            )
        
        # 检查恶意模式
        if await self._check_malicious_patterns(request):
            self.logger.warning(f"Malicious request detected from {client_ip}")
            # 添加到黑名单
            self.blocked_ips.add(client_ip)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Malicious request detected"
            )
        
        # 处理请求
        response = await call_next(request)
        
        # 添加安全头
        self._add_security_headers(response)
        
        return response
    
    async def _check_request_size(self, request: Request) -> bool:
        """
        检查请求大小
        
        Args:
            request: 请求对象
            
        Returns:
            bool: 是否允许
        """
        content_length = request.headers.get("content-length")
        if content_length:
            size = int(content_length)
            max_size = getattr(self.settings, 'max_request_size', 10 * 1024 * 1024)  # 10MB
            return size <= max_size
        return True
    
    async def _check_malicious_patterns(self, request: Request) -> bool:
        """
        检查恶意模式
        
        Args:
            request: 请求对象
            
        Returns:
            bool: 是否检测到恶意模式
        """
        import re
        
        # 检查URL
        url_str = str(request.url).lower()
        for pattern in self.suspicious_patterns:
            if re.search(pattern, url_str, re.IGNORECASE):
                return True
        
        # 检查查询参数
        for key, value in request.query_params.items():
            combined = f"{key}={value}".lower()
            for pattern in self.suspicious_patterns:
                if re.search(pattern, combined, re.IGNORECASE):
                    return True
        
        # 检查请求体（如果是POST请求）
        if request.method in ["POST", "PUT", "PATCH"]:
            try:
                body = await request.body()
                if body:
                    body_str = body.decode('utf-8', errors='ignore').lower()
                    for pattern in self.suspicious_patterns:
                        if re.search(pattern, body_str, re.IGNORECASE):
                            return True
            except Exception:
                # 如果无法读取请求体，跳过检查
                pass
        
        return False
    
    def _add_security_headers(self, response: Response):
        """
        添加安全头
        
        Args:
            response: 响应对象
        """
        # 防止XSS攻击
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        
        # HTTPS相关
        if self.settings.security.use_https:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        
        # 内容安全策略
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self' https:; "
            "connect-src 'self' https:; "
            "frame-ancestors 'none';"
        )
        
        # 隐藏服务器信息
        response.headers["Server"] = "Unknown"


class ErrorHandlingMiddleware(BaseHTTPMiddleware):
    """
    错误处理中间件
    
    统一处理应用异常
    """
    
    def __init__(self, app: ASGIApp):
        """
        初始化错误处理中间件
        
        Args:
            app: ASGI应用
        """
        super().__init__(app)
        self.logger = get_logger('middleware.error')
    
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """
        处理请求
        
        Args:
            request: 请求对象
            call_next: 下一个处理器
            
        Returns:
            Response: 响应对象
        """
        try:
            return await call_next(request)
        
        except HTTPException:
            # FastAPI的HTTP异常直接抛出
            raise
        
        except RateLimitException as e:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "error": "rate_limit_exceeded",
                    "message": str(e),
                    "request_id": getattr(request.state, 'request_id', None)
                },
                headers={"Retry-After": "60"}
            )
        
        except SecurityException as e:
            self.logger.warning(f"Security exception: {e}")
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={
                    "error": "security_violation",
                    "message": "安全检查失败",
                    "request_id": getattr(request.state, 'request_id', None)
                }
            )
        
        except ValidationException as e:
            return JSONResponse(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                content={
                    "error": "validation_error",
                    "message": str(e),
                    "request_id": getattr(request.state, 'request_id', None)
                }
            )
        
        except Exception as e:
            # 记录未处理的异常
            request_id = getattr(request.state, 'request_id', 'unknown')
            self.logger.error(
                f"Unhandled exception in request {request_id}: {str(e)}",
                exc_info=True
            )
            
            # 返回通用错误响应
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={
                    "error": "internal_server_error",
                    "message": "服务器内部错误",
                    "request_id": request_id
                }
            )


class MonitoringMiddleware(BaseHTTPMiddleware):
    """
    监控中间件
    
    收集请求指标和性能数据
    """
    
    def __init__(self, app: ASGIApp):
        """
        初始化监控中间件
        
        Args:
            app: ASGI应用
        """
        super().__init__(app)
        self.logger = get_logger('middleware.monitoring')
        self.cache_manager = get_cache_manager()
        
        # 指标收集
        self.request_count = 0
        self.error_count = 0
        self.total_response_time = 0.0
    
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """
        处理请求
        
        Args:
            request: 请求对象
            call_next: 下一个处理器
            
        Returns:
            Response: 响应对象
        """
        start_time = time.time()
        
        try:
            response = await call_next(request)
            
            # 记录成功请求指标
            await self._record_metrics(request, response, start_time, success=True)
            
            return response
        
        except Exception as e:
            # 记录错误请求指标
            await self._record_metrics(request, None, start_time, success=False, error=str(e))
            raise
    
    async def _record_metrics(self, request: Request, response: Optional[Response], 
                            start_time: float, success: bool, error: str = None):
        """
        记录指标
        
        Args:
            request: 请求对象
            response: 响应对象
            start_time: 开始时间
            success: 是否成功
            error: 错误信息
        """
        end_time = time.time()
        duration = end_time - start_time
        
        # 更新内存指标
        self.request_count += 1
        self.total_response_time += duration
        if not success:
            self.error_count += 1
        
        # 构建指标数据
        metrics = {
            "timestamp": datetime.now().isoformat(),
            "method": request.method,
            "path": request.url.path,
            "duration": duration,
            "status_code": response.status_code if response else 500,
            "success": success,
            "client_ip": getattr(request.state, 'client_ip', 'unknown'),
            "user_agent": getattr(request.state, 'user_agent', ''),
            "request_id": getattr(request.state, 'request_id', ''),
        }
        
        if error:
            metrics["error"] = error
        
        # 存储到缓存（用于实时监控）
        metrics_key = f"metrics:request:{datetime.now().strftime('%Y%m%d%H%M')}"
        await self.cache_manager.list_push(metrics_key, json.dumps(metrics), expire=3600)
        
        # 更新聚合指标
        await self._update_aggregate_metrics(request.url.path, duration, success)
    
    async def _update_aggregate_metrics(self, path: str, duration: float, success: bool):
        """
        更新聚合指标
        
        Args:
            path: 请求路径
            duration: 持续时间
            success: 是否成功
        """
        now = datetime.now()
        minute_key = now.strftime('%Y%m%d%H%M')
        
        # 总请求数
        await self.cache_manager.increment(f"metrics:requests:total:{minute_key}", expire=3600)
        
        # 路径请求数
        await self.cache_manager.increment(f"metrics:requests:path:{path}:{minute_key}", expire=3600)
        
        # 响应时间
        await self.cache_manager.list_push(
            f"metrics:response_time:{minute_key}", 
            str(duration), 
            expire=3600
        )
        
        # 错误数
        if not success:
            await self.cache_manager.increment(f"metrics:errors:total:{minute_key}", expire=3600)
            await self.cache_manager.increment(f"metrics:errors:path:{path}:{minute_key}", expire=3600)
    
    async def get_current_metrics(self) -> Dict[str, Any]:
        """
        获取当前指标
        
        Returns:
            Dict[str, Any]: 当前指标
        """
        avg_response_time = (
            self.total_response_time / self.request_count 
            if self.request_count > 0 else 0
        )
        
        error_rate = (
            self.error_count / self.request_count 
            if self.request_count > 0 else 0
        )
        
        return {
            "request_count": self.request_count,
            "error_count": self.error_count,
            "error_rate": error_rate,
            "avg_response_time": avg_response_time,
            "uptime": time.time() - getattr(self, 'start_time', time.time())
        }


def setup_cors_middleware(app, settings):
    """
    设置CORS中间件
    
    Args:
        app: FastAPI应用
        settings: 配置对象
    """
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors.allowed_origins,
        allow_credentials=settings.cors.allow_credentials,
        allow_methods=settings.cors.allowed_methods,
        allow_headers=settings.cors.allowed_headers,
        expose_headers=["X-Request-ID", "X-Process-Time"],
        max_age=settings.cors.max_age,
    )


def setup_middleware(app):
    """
    设置所有中间件
    
    Args:
        app: FastAPI应用
    """
    settings = get_settings()
    
    # 错误处理中间件（最外层）
    app.add_middleware(ErrorHandlingMiddleware)
    
    # 监控中间件
    app.add_middleware(MonitoringMiddleware)
    
    # 安全中间件
    app.add_middleware(SecurityMiddleware)
    
    # 限流中间件
    if hasattr(settings, 'rate_limit') and settings.rate_limit.enabled:
        app.add_middleware(
            RateLimitMiddleware,
            requests_per_minute=settings.rate_limit.requests_per_minute,
            requests_per_hour=settings.rate_limit.requests_per_hour,
            burst_size=settings.rate_limit.burst_size
        )
    
    # CORS中间件
    setup_cors_middleware(app, settings)
    
    # 请求上下文中间件（最内层）
    app.add_middleware(RequestContextMiddleware)


if __name__ == "__main__":
    # 测试代码
    from fastapi import FastAPI
    
    app = FastAPI()
    setup_middleware(app)
    
    @app.get("/test")
    async def test_endpoint():
        return {"message": "Hello, World!"}
    
    print("Middleware setup complete")
    print("Available middleware:")
    for middleware in app.user_middleware:
        print(f"  - {middleware.cls.__name__}")