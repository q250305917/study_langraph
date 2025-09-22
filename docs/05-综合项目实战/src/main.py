"""主应用程序入口文件

智能文档问答系统的FastAPI应用程序主入口。
整合所有路由、中间件、数据库连接等组件。
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Dict, Any

from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.openapi.utils import get_openapi

from .core.config import get_settings
from .core.database import init_db, close_db
from .core.cache import init_cache, close_cache
from .core.logging import setup_logging, get_logger
from .core.middleware import setup_middleware
from .core.exceptions import (
    ValidationError,
    AuthenticationError,
    AuthorizationError,
    ResourceNotFoundError,
    ExternalServiceError,
    BusinessLogicError,
    RateLimitError,
    ConfigurationError
)

# 导入API路由
from .api import (
    auth_router,
    users_router,
    documents_router,
    knowledge_router,
    chat_router,
    health_router
)

# 获取配置
settings = get_settings()

# 设置日志
setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用程序生命周期管理
    
    Args:
        app: FastAPI应用实例
    """
    # 启动时执行
    logger.info("应用程序启动中...")
    
    try:
        # 初始化数据库
        await init_db()
        logger.info("数据库初始化完成")
        
        # 初始化缓存
        await init_cache()
        logger.info("缓存初始化完成")
        
        logger.info("应用程序启动完成")
        
    except Exception as e:
        logger.error(f"应用程序启动失败: {str(e)}")
        raise
    
    yield
    
    # 关闭时执行
    logger.info("应用程序关闭中...")
    
    try:
        # 关闭缓存
        await close_cache()
        logger.info("缓存连接已关闭")
        
        # 关闭数据库
        await close_db()
        logger.info("数据库连接已关闭")
        
        logger.info("应用程序关闭完成")
        
    except Exception as e:
        logger.error(f"应用程序关闭时出错: {str(e)}")


# 创建FastAPI应用实例
app = FastAPI(
    title="智能文档问答系统",
    description="基于LangChain和FastAPI构建的智能文档问答系统，支持文档上传、知识库管理、AI对话等功能。",
    version="1.0.0",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    openapi_url="/openapi.json" if settings.DEBUG else None,
    lifespan=lifespan
)


# 设置CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_HOSTS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 设置自定义中间件
setup_middleware(app)


# 全局异常处理器
@app.exception_handler(ValidationError)
async def validation_exception_handler(request: Request, exc: ValidationError) -> JSONResponse:
    """数据验证异常处理器"""
    logger.warning(f"数据验证失败: {str(exc)} - {request.url}")
    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "message": "数据验证失败",
            "error": str(exc),
            "error_type": "validation_error"
        }
    )


@app.exception_handler(AuthenticationError)
async def authentication_exception_handler(request: Request, exc: AuthenticationError) -> JSONResponse:
    """认证异常处理器"""
    logger.warning(f"认证失败: {str(exc)} - {request.url}")
    return JSONResponse(
        status_code=401,
        content={
            "success": False,
            "message": "认证失败",
            "error": str(exc),
            "error_type": "authentication_error"
        }
    )


@app.exception_handler(AuthorizationError)
async def authorization_exception_handler(request: Request, exc: AuthorizationError) -> JSONResponse:
    """授权异常处理器"""
    logger.warning(f"权限不足: {str(exc)} - {request.url}")
    return JSONResponse(
        status_code=403,
        content={
            "success": False,
            "message": "权限不足",
            "error": str(exc),
            "error_type": "authorization_error"
        }
    )


@app.exception_handler(ResourceNotFoundError)
async def not_found_exception_handler(request: Request, exc: ResourceNotFoundError) -> JSONResponse:
    """资源未找到异常处理器"""
    logger.info(f"资源未找到: {str(exc)} - {request.url}")
    return JSONResponse(
        status_code=404,
        content={
            "success": False,
            "message": "资源未找到",
            "error": str(exc),
            "error_type": "not_found_error"
        }
    )


@app.exception_handler(ExternalServiceError)
async def external_service_exception_handler(request: Request, exc: ExternalServiceError) -> JSONResponse:
    """外部服务异常处理器"""
    logger.error(f"外部服务错误: {str(exc)} - {request.url}")
    return JSONResponse(
        status_code=503,
        content={
            "success": False,
            "message": "外部服务暂时不可用",
            "error": str(exc),
            "error_type": "external_service_error"
        }
    )


@app.exception_handler(BusinessLogicError)
async def business_logic_exception_handler(request: Request, exc: BusinessLogicError) -> JSONResponse:
    """业务逻辑异常处理器"""
    logger.warning(f"业务逻辑错误: {str(exc)} - {request.url}")
    return JSONResponse(
        status_code=400,
        content={
            "success": False,
            "message": "业务逻辑错误",
            "error": str(exc),
            "error_type": "business_logic_error"
        }
    )


@app.exception_handler(RateLimitError)
async def rate_limit_exception_handler(request: Request, exc: RateLimitError) -> JSONResponse:
    """限流异常处理器"""
    logger.warning(f"请求频率超限: {str(exc)} - {request.url}")
    return JSONResponse(
        status_code=429,
        content={
            "success": False,
            "message": "请求频率超限",
            "error": str(exc),
            "error_type": "rate_limit_error"
        }
    )


@app.exception_handler(ConfigurationError)
async def configuration_exception_handler(request: Request, exc: ConfigurationError) -> JSONResponse:
    """配置异常处理器"""
    logger.error(f"配置错误: {str(exc)} - {request.url}")
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "message": "系统配置错误",
            "error": str(exc),
            "error_type": "configuration_error"
        }
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """HTTP异常处理器"""
    logger.warning(f"HTTP异常: {exc.status_code} - {exc.detail} - {request.url}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "message": exc.detail,
            "error_type": "http_error"
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """通用异常处理器"""
    logger.error(f"未处理的异常: {str(exc)} - {request.url}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "message": "服务器内部错误",
            "error_type": "internal_error"
        }
    )


# 注册API路由
app.include_router(auth_router, prefix="/api/v1")
app.include_router(users_router, prefix="/api/v1")
app.include_router(documents_router, prefix="/api/v1")
app.include_router(knowledge_router, prefix="/api/v1")
app.include_router(chat_router, prefix="/api/v1")
app.include_router(health_router, prefix="/api/v1")


# 根路径
@app.get("/", summary="根路径", description="API根路径，返回基本信息")
async def root() -> Dict[str, Any]:
    """根路径接口
    
    Returns:
        API基本信息
    """
    return {
        "success": True,
        "message": "智能文档问答系统API",
        "data": {
            "name": "智能文档问答系统",
            "version": "1.0.0",
            "description": "基于LangChain和FastAPI构建的智能文档问答系统",
            "docs_url": "/docs" if settings.DEBUG else None,
            "health_check": "/api/v1/health"
        }
    }


# 自定义OpenAPI文档
def custom_openapi():
    """自定义OpenAPI文档
    
    Returns:
        OpenAPI文档配置
    """
    if app.openapi_schema:
        return app.openapi_schema
    
    openapi_schema = get_openapi(
        title="智能文档问答系统 API",
        version="1.0.0",
        description="基于LangChain和FastAPI构建的智能文档问答系统API文档",
        routes=app.routes,
    )
    
    # 添加安全定义
    openapi_schema["components"]["securitySchemes"] = {
        "BearerAuth": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": "JWT认证令牌"
        }
    }
    
    # 添加全局安全要求
    openapi_schema["security"] = [{"BearerAuth": []}]
    
    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi


# 自定义Swagger UI
@app.get("/docs", include_in_schema=False)
async def custom_swagger_ui_html():
    """自定义Swagger UI页面
    
    Returns:
        自定义的Swagger UI HTML页面
    """
    if not settings.DEBUG:
        raise HTTPException(status_code=404, detail="文档页面在生产环境中不可用")
    
    return get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} - Swagger UI",
        oauth2_redirect_url=app.swagger_ui_oauth2_redirect_url,
        swagger_js_url="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js",
        swagger_css_url="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css",
    )


# 应用信息接口
@app.get("/api/v1/info", summary="应用信息", description="获取应用程序信息")
async def get_app_info() -> Dict[str, Any]:
    """获取应用程序信息接口
    
    Returns:
        应用程序详细信息
    """
    return {
        "success": True,
        "message": "应用信息获取成功",
        "data": {
            "name": app.title,
            "version": app.version,
            "description": app.description,
            "debug_mode": settings.DEBUG,
            "environment": settings.ENVIRONMENT,
            "database_url": settings.DATABASE_URL.replace(settings.DATABASE_PASSWORD, "***") if settings.DATABASE_PASSWORD else settings.DATABASE_URL,
            "cache_enabled": bool(settings.REDIS_URL),
            "features": {
                "authentication": True,
                "document_upload": True,
                "knowledge_base": True,
                "ai_chat": True,
                "file_processing": True,
                "vector_search": True
            }
        }
    }


if __name__ == "__main__":
    import uvicorn
    
    # 开发环境运行配置
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
        log_level="info" if settings.DEBUG else "warning",
        access_log=settings.DEBUG
    )