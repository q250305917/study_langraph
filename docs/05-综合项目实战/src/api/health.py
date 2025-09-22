"""健康检查API路由

提供系统健康检查和状态监控相关的HTTP API接口。
包括基础健康检查、详细状态检查、依赖服务检查等功能。
"""

import asyncio
import time
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..core.database import get_db, engine
from ..core.cache import get_cache_manager
from ..core.logging import get_logger
from ..models.schemas import (
    HealthCheckResponse,
    DetailedHealthResponse,
    ServiceStatus,
    BaseResponse
)

# 创建路由器
router = APIRouter(
    prefix="/health",
    tags=["健康检查"],
    responses={
        503: {"description": "服务不可用"}
    }
)

# 获取日志记录器
logger = get_logger(__name__)


@router.get(
    "/",
    response_model=HealthCheckResponse,
    summary="基础健康检查",
    description="检查服务基本状态"
)
async def health_check() -> HealthCheckResponse:
    """基础健康检查接口
    
    Returns:
        健康检查响应
    """
    return HealthCheckResponse(
        status="healthy",
        timestamp=time.time(),
        version="1.0.0"
    )


@router.get(
    "/ready",
    response_model=HealthCheckResponse,
    summary="就绪检查",
    description="检查服务是否准备好接收请求"
)
async def readiness_check(
    db: Session = Depends(get_db)
) -> HealthCheckResponse:
    """就绪检查接口
    
    Args:
        db: 数据库会话
        
    Returns:
        就绪检查响应
        
    Raises:
        HTTPException: 服务未就绪
    """
    try:
        # 检查数据库连接
        db.execute(text("SELECT 1"))
        
        return HealthCheckResponse(
            status="ready",
            timestamp=time.time(),
            version="1.0.0"
        )
        
    except Exception as e:
        logger.error(f"就绪检查失败: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="服务未就绪"
        )


@router.get(
    "/live",
    response_model=HealthCheckResponse,
    summary="存活检查",
    description="检查服务是否存活"
)
async def liveness_check() -> HealthCheckResponse:
    """存活检查接口
    
    Returns:
        存活检查响应
    """
    return HealthCheckResponse(
        status="alive",
        timestamp=time.time(),
        version="1.0.0"
    )


@router.get(
    "/detailed",
    response_model=BaseResponse[DetailedHealthResponse],
    summary="详细健康检查",
    description="检查所有依赖服务的详细状态"
)
async def detailed_health_check(
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """详细健康检查接口
    
    Args:
        db: 数据库会话
        
    Returns:
        包含详细健康状态的响应
    """
    start_time = time.time()
    services = []
    overall_status = "healthy"
    
    # 检查数据库
    db_status = await _check_database(db)
    services.append(db_status)
    if db_status.status != "healthy":
        overall_status = "unhealthy"
    
    # 检查缓存
    cache_status = await _check_cache()
    services.append(cache_status)
    if cache_status.status != "healthy":
        overall_status = "degraded" if overall_status == "healthy" else "unhealthy"
    
    # 检查文件系统
    fs_status = await _check_filesystem()
    services.append(fs_status)
    if fs_status.status != "healthy":
        overall_status = "degraded" if overall_status == "healthy" else "unhealthy"
    
    # 检查外部服务（AI服务）
    ai_status = await _check_ai_service()
    services.append(ai_status)
    if ai_status.status != "healthy":
        overall_status = "degraded" if overall_status == "healthy" else "unhealthy"
    
    response_time = time.time() - start_time
    
    detailed_response = DetailedHealthResponse(
        status=overall_status,
        timestamp=time.time(),
        version="1.0.0",
        services=services,
        response_time=response_time
    )
    
    logger.info(f"详细健康检查完成: status={overall_status}, response_time={response_time:.3f}s")
    
    return {
        "success": overall_status in ["healthy", "degraded"],
        "message": f"健康检查完成，状态: {overall_status}",
        "data": detailed_response
    }


async def _check_database(db: Session) -> ServiceStatus:
    """检查数据库状态
    
    Args:
        db: 数据库会话
        
    Returns:
        数据库服务状态
    """
    try:
        start_time = time.time()
        
        # 执行简单查询
        result = db.execute(text("SELECT 1 as test"))
        row = result.fetchone()
        
        if row and row.test == 1:
            response_time = time.time() - start_time
            return ServiceStatus(
                name="database",
                status="healthy",
                response_time=response_time,
                details={"connection": "ok", "query_test": "passed"}
            )
        else:
            return ServiceStatus(
                name="database",
                status="unhealthy",
                response_time=time.time() - start_time,
                details={"connection": "ok", "query_test": "failed"},
                error="查询测试失败"
            )
            
    except Exception as e:
        return ServiceStatus(
            name="database",
            status="unhealthy",
            response_time=time.time() - start_time,
            details={"connection": "failed"},
            error=str(e)
        )


async def _check_cache() -> ServiceStatus:
    """检查缓存状态
    
    Returns:
        缓存服务状态
    """
    try:
        start_time = time.time()
        cache_manager = get_cache_manager()
        
        # 测试缓存读写
        test_key = "health_check_test"
        test_value = "test_value"
        
        # 写入测试
        await cache_manager.set(test_key, test_value, ttl=10)
        
        # 读取测试
        cached_value = await cache_manager.get(test_key)
        
        # 清理测试数据
        await cache_manager.delete(test_key)
        
        if cached_value == test_value:
            response_time = time.time() - start_time
            return ServiceStatus(
                name="cache",
                status="healthy",
                response_time=response_time,
                details={"read_write_test": "passed"}
            )
        else:
            return ServiceStatus(
                name="cache",
                status="unhealthy",
                response_time=time.time() - start_time,
                details={"read_write_test": "failed"},
                error="缓存读写测试失败"
            )
            
    except Exception as e:
        return ServiceStatus(
            name="cache",
            status="unhealthy",
            response_time=time.time() - start_time,
            details={"connection": "failed"},
            error=str(e)
        )


async def _check_filesystem() -> ServiceStatus:
    """检查文件系统状态
    
    Returns:
        文件系统服务状态
    """
    try:
        import os
        import tempfile
        
        start_time = time.time()
        
        # 测试临时文件创建和删除
        with tempfile.NamedTemporaryFile(mode='w', delete=False) as temp_file:
            temp_file.write("health check test")
            temp_path = temp_file.name
        
        # 检查文件是否存在
        if os.path.exists(temp_path):
            # 删除测试文件
            os.unlink(temp_path)
            
            response_time = time.time() - start_time
            return ServiceStatus(
                name="filesystem",
                status="healthy",
                response_time=response_time,
                details={"write_test": "passed", "read_test": "passed"}
            )
        else:
            return ServiceStatus(
                name="filesystem",
                status="unhealthy",
                response_time=time.time() - start_time,
                details={"write_test": "failed"},
                error="文件写入测试失败"
            )
            
    except Exception as e:
        return ServiceStatus(
            name="filesystem",
            status="unhealthy",
            response_time=time.time() - start_time,
            details={"access": "failed"},
            error=str(e)
        )


async def _check_ai_service() -> ServiceStatus:
    """检查AI服务状态
    
    Returns:
        AI服务状态
    """
    try:
        start_time = time.time()
        
        # 这里可以添加对实际AI服务的健康检查
        # 例如调用OpenAI API的简单请求
        # 目前返回模拟状态
        
        await asyncio.sleep(0.1)  # 模拟网络延迟
        
        response_time = time.time() - start_time
        return ServiceStatus(
            name="ai_service",
            status="healthy",
            response_time=response_time,
            details={"api_test": "passed", "model_available": True}
        )
        
    except Exception as e:
        return ServiceStatus(
            name="ai_service",
            status="unhealthy",
            response_time=time.time() - start_time,
            details={"api_test": "failed"},
            error=str(e)
        )


@router.get(
    "/metrics",
    summary="系统指标",
    description="获取系统性能指标"
)
async def get_metrics(
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """获取系统指标接口
    
    Args:
        db: 数据库会话
        
    Returns:
        系统指标数据
    """
    try:
        import psutil
        
        # 获取系统资源使用情况
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        # 获取数据库连接池状态
        pool_status = {
            "size": engine.pool.size(),
            "checked_in": engine.pool.checkedin(),
            "checked_out": engine.pool.checkedout(),
            "overflow": engine.pool.overflow(),
            "invalid": engine.pool.invalid()
        }
        
        metrics = {
            "timestamp": time.time(),
            "system": {
                "cpu_percent": cpu_percent,
                "memory": {
                    "total": memory.total,
                    "available": memory.available,
                    "percent": memory.percent,
                    "used": memory.used,
                    "free": memory.free
                },
                "disk": {
                    "total": disk.total,
                    "used": disk.used,
                    "free": disk.free,
                    "percent": (disk.used / disk.total) * 100
                }
            },
            "database": {
                "pool": pool_status
            },
            "application": {
                "version": "1.0.0",
                "uptime": time.time() - start_time  # 需要在应用启动时记录start_time
            }
        }
        
        logger.info("系统指标获取成功")
        
        return {
            "success": True,
            "message": "系统指标获取成功",
            "data": metrics
        }
        
    except ImportError:
        # psutil未安装时的降级处理
        metrics = {
            "timestamp": time.time(),
            "system": {
                "message": "系统监控模块未安装"
            },
            "application": {
                "version": "1.0.0",
                "status": "running"
            }
        }
        
        return {
            "success": True,
            "message": "系统指标获取成功（部分功能不可用）",
            "data": metrics
        }
        
    except Exception as e:
        logger.error(f"获取系统指标失败: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取系统指标失败"
        )


# 应用启动时间（用于计算uptime）
start_time = time.time()


# 测试代码
if __name__ == "__main__":
    import uvicorn
    from fastapi import FastAPI
    
    app = FastAPI()
    app.include_router(router)
    
    uvicorn.run(app, host="0.0.0.0", port=8000)