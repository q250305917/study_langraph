#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能文档问答系统主入口文件

本文件是整个应用的启动入口，负责：
1. FastAPI应用初始化
2. 路由和中间件配置
3. 数据库连接管理
4. 应用生命周期管理
5. 开发和生产环境配置

Author: Assistant
Date: 2024
"""

import asyncio
import logging
import os
import signal
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

import uvicorn
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from prometheus_fastapi_instrumentator import Instrumentator

# 添加项目根目录到Python路径
sys.path.insert(0, str(Path(__file__).parent))

from src.api.routes import (
    auth_router,
    documents_router,
    knowledge_router,
    qa_router,
    admin_router,
    health_router
)
from src.core.config import get_settings
from src.core.database import DatabaseManager
from src.core.exceptions import (
    CustomException,
    ValidationException,
    AuthenticationException,
    AuthorizationException,
    ResourceNotFoundException
)
from src.core.logging_config import setup_logging
from src.core.middleware import (
    RequestLoggingMiddleware,
    SecurityHeadersMiddleware,
    RateLimitMiddleware,
    RequestIDMiddleware
)
from src.core.monitoring import MetricsCollector
from src.services.cache_service import CacheService
from src.services.task_service import TaskService

# 获取配置
settings = get_settings()

# 设置日志
setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    应用生命周期管理器
    
    负责应用启动和关闭时的资源管理：
    - 数据库连接初始化
    - 缓存服务启动
    - 任务队列初始化
    - 监控服务启动
    """
    logger.info("正在启动智能文档问答系统...")
    
    try:
        # 初始化数据库
        db_manager = DatabaseManager()
        await db_manager.initialize()
        app.state.db_manager = db_manager
        logger.info("数据库连接已建立")
        
        # 初始化缓存服务
        cache_service = CacheService()
        await cache_service.initialize()
        app.state.cache_service = cache_service
        logger.info("缓存服务已启动")
        
        # 初始化任务服务
        task_service = TaskService()
        await task_service.initialize()
        app.state.task_service = task_service
        logger.info("任务队列已启动")
        
        # 初始化监控服务
        metrics_collector = MetricsCollector()
        await metrics_collector.start()
        app.state.metrics_collector = metrics_collector
        logger.info("监控服务已启动")
        
        # 创建必要的目录
        for directory in ["data/uploads", "data/processed", "data/temp", "logs", "backups"]:
            Path(directory).mkdir(parents=True, exist_ok=True)
        
        logger.info("智能文档问答系统启动完成")
        
        yield
        
    except Exception as e:
        logger.error(f"应用启动失败: {e}")
        raise
    
    finally:
        # 清理资源
        logger.info("正在关闭智能文档问答系统...")
        
        try:
            # 停止监控服务
            if hasattr(app.state, 'metrics_collector'):
                await app.state.metrics_collector.stop()
                logger.info("监控服务已停止")
            
            # 停止任务服务
            if hasattr(app.state, 'task_service'):
                await app.state.task_service.cleanup()
                logger.info("任务队列已停止")
            
            # 停止缓存服务
            if hasattr(app.state, 'cache_service'):
                await app.state.cache_service.cleanup()
                logger.info("缓存服务已停止")
            
            # 关闭数据库连接
            if hasattr(app.state, 'db_manager'):
                await app.state.db_manager.cleanup()
                logger.info("数据库连接已关闭")
                
        except Exception as e:
            logger.error(f"资源清理失败: {e}")
        
        logger.info("智能文档问答系统已关闭")


def create_app() -> FastAPI:
    """
    创建FastAPI应用实例
    
    Returns:
        FastAPI: 配置完成的应用实例
    """
    # 创建FastAPI应用
    app = FastAPI(
        title=settings.app_name,
        description="基于LangChain和FastAPI的智能文档问答系统",
        version=settings.version,
        docs_url="/docs" if settings.debug else None,
        redoc_url="/redoc" if settings.debug else None,
        openapi_url="/openapi.json" if settings.debug else None,
        lifespan=lifespan
    )
    
    # 配置CORS
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    
    # 添加安全中间件
    if not settings.debug:
        app.add_middleware(
            TrustedHostMiddleware,
            allowed_hosts=settings.allowed_hosts
        )
    
    # 添加压缩中间件
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    
    # 添加自定义中间件
    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestLoggingMiddleware)
    
    # 添加限流中间件
    if settings.enable_rate_limiting:
        app.add_middleware(
            RateLimitMiddleware,
            calls=settings.rate_limit_calls,
            period=settings.rate_limit_period
        )
    
    # 配置Prometheus监控
    if settings.enable_metrics:
        instrumentator = Instrumentator(
            should_group_status_codes=False,
            should_ignore_untemplated=True,
            should_respect_env_var=True,
            should_instrument_requests_inprogress=True,
            excluded_handlers=["/health", "/metrics"],
            env_var_name="ENABLE_METRICS",
            inprogress_name="inprogress",
            inprogress_labels=True,
        )
        instrumentator.instrument(app).expose(app)
    
    return app


def setup_routes(app: FastAPI) -> None:
    """
    配置应用路由
    
    Args:
        app: FastAPI应用实例
    """
    # API路由
    app.include_router(health_router, prefix="/api/v1", tags=["健康检查"])
    app.include_router(auth_router, prefix="/api/v1/auth", tags=["认证"])
    app.include_router(documents_router, prefix="/api/v1/documents", tags=["文档管理"])
    app.include_router(knowledge_router, prefix="/api/v1/knowledge", tags=["知识库"])
    app.include_router(qa_router, prefix="/api/v1/qa", tags=["问答"])
    app.include_router(admin_router, prefix="/api/v1/admin", tags=["管理"])
    
    # 静态文件服务
    if Path("static").exists():
        app.mount("/static", StaticFiles(directory="static"), name="static")
    
    # 上传文件服务
    if Path("data/uploads").exists():
        app.mount("/uploads", StaticFiles(directory="data/uploads"), name="uploads")


def setup_exception_handlers(app: FastAPI) -> None:
    """
    配置异常处理器
    
    Args:
        app: FastAPI应用实例
    """
    
    @app.exception_handler(ValidationException)
    async def validation_exception_handler(request: Request, exc: ValidationException):
        """处理验证异常"""
        logger.warning(f"验证错误: {exc.detail}")
        return JSONResponse(
            status_code=400,
            content={
                "error": "validation_error",
                "message": exc.detail,
                "request_id": getattr(request.state, "request_id", None)
            }
        )
    
    @app.exception_handler(AuthenticationException)
    async def authentication_exception_handler(request: Request, exc: AuthenticationException):
        """处理认证异常"""
        logger.warning(f"认证失败: {exc.detail}")
        return JSONResponse(
            status_code=401,
            content={
                "error": "authentication_error",
                "message": exc.detail,
                "request_id": getattr(request.state, "request_id", None)
            }
        )
    
    @app.exception_handler(AuthorizationException)
    async def authorization_exception_handler(request: Request, exc: AuthorizationException):
        """处理授权异常"""
        logger.warning(f"授权失败: {exc.detail}")
        return JSONResponse(
            status_code=403,
            content={
                "error": "authorization_error",
                "message": exc.detail,
                "request_id": getattr(request.state, "request_id", None)
            }
        )
    
    @app.exception_handler(ResourceNotFoundException)
    async def not_found_exception_handler(request: Request, exc: ResourceNotFoundException):
        """处理资源未找到异常"""
        logger.warning(f"资源未找到: {exc.detail}")
        return JSONResponse(
            status_code=404,
            content={
                "error": "resource_not_found",
                "message": exc.detail,
                "request_id": getattr(request.state, "request_id", None)
            }
        )
    
    @app.exception_handler(CustomException)
    async def custom_exception_handler(request: Request, exc: CustomException):
        """处理自定义异常"""
        logger.error(f"业务异常: {exc.detail}")
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": "business_error",
                "message": exc.detail,
                "request_id": getattr(request.state, "request_id", None)
            }
        )
    
    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception):
        """处理通用异常"""
        logger.error(f"未处理的异常: {str(exc)}", exc_info=True)
        return JSONResponse(
            status_code=500,
            content={
                "error": "internal_server_error",
                "message": "服务器内部错误" if not settings.debug else str(exc),
                "request_id": getattr(request.state, "request_id", None)
            }
        )


def setup_signal_handlers():
    """
    设置信号处理器，用于优雅关闭
    """
    def signal_handler(signum, frame):
        logger.info(f"收到信号 {signum}，正在优雅关闭...")
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)


def main():
    """
    主函数，应用入口点
    """
    # 设置信号处理器
    setup_signal_handlers()
    
    # 创建应用
    app = create_app()
    
    # 配置路由
    setup_routes(app)
    
    # 配置异常处理器
    setup_exception_handlers(app)
    
    # 启动服务器
    if __name__ == "__main__":
        # 开发模式
        uvicorn.run(
            "main:app" if "--reload" in sys.argv else app,
            host=settings.host,
            port=settings.port,
            reload=settings.debug and "--reload" in sys.argv,
            workers=1 if settings.debug else settings.workers,
            log_level="debug" if settings.debug else "info",
            access_log=settings.debug,
            use_colors=True,
            loop="asyncio"
        )
    else:
        # 生产模式
        return app


if __name__ == "__main__":
    main()


# 导出应用实例（用于WSGI服务器）
app = create_app()
setup_routes(app)
setup_exception_handlers(app)