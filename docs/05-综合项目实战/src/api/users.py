"""用户管理API路由

提供用户信息管理相关的HTTP API接口。
包括用户信息查询、更新、删除、列表等功能。
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from ..core.database import get_db
from ..core.security import get_current_user, require_permission
from ..core.logging import get_logger, log_request, log_error
from ..core.exceptions import (
    AuthorizationError,
    ValidationError,
    ResourceNotFoundError
)
from ..models.database import User
from ..models.schemas import (
    UserResponse,
    UserUpdate,
    UserPasswordChange,
    BaseResponse,
    PaginationParams,
    PaginatedResponse,
    UserStats
)
from ..services.user_service import get_user_service, UserService

# 创建路由器
router = APIRouter(
    prefix="/users",
    tags=["用户管理"],
    responses={
        401: {"description": "认证失败"},
        403: {"description": "权限不足"},
        404: {"description": "用户不存在"},
        422: {"description": "数据验证失败"}
    }
)

# 获取日志记录器
logger = get_logger(__name__)


@router.get(
    "/me",
    response_model=BaseResponse[UserResponse],
    summary="获取当前用户信息",
    description="获取当前登录用户的详细信息"
)
@log_request
async def get_current_user_info(
    current_user: User = Depends(get_current_user)
) -> Dict[str, Any]:
    """获取当前用户信息接口
    
    Args:
        current_user: 当前登录用户
        
    Returns:
        包含用户信息的响应
    """
    try:
        logger.info(f"获取用户信息: {current_user.email}")
        
        return {
            "success": True,
            "message": "获取用户信息成功",
            "data": UserResponse.from_orm(current_user)
        }
        
    except Exception as e:
        log_error(logger, e, {"user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取用户信息失败"
        )


@router.put(
    "/me",
    response_model=BaseResponse[UserResponse],
    summary="更新当前用户信息",
    description="更新当前登录用户的信息"
)
@log_request
async def update_current_user(
    user_update: UserUpdate,
    current_user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service)
) -> Dict[str, Any]:
    """更新当前用户信息接口
    
    Args:
        user_update: 用户更新数据
        current_user: 当前登录用户
        user_service: 用户服务
        
    Returns:
        包含更新后用户信息的响应
        
    Raises:
        ValidationError: 数据验证失败
        HTTPException: 更新失败或其他错误
    """
    try:
        # 更新用户信息
        updated_user = await user_service.update_user(
            current_user.id,
            user_update
        )
        
        logger.info(f"用户信息更新成功: {current_user.email}")
        
        return {
            "success": True,
            "message": "用户信息更新成功",
            "data": UserResponse.from_orm(updated_user)
        }
        
    except ValidationError as e:
        log_error(logger, e, {"user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        )
    except Exception as e:
        log_error(logger, e, {"user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="用户信息更新失败"
        )


@router.post(
    "/me/change-password",
    response_model=BaseResponse[None],
    summary="修改密码",
    description="修改当前用户的密码"
)
@log_request
async def change_password(
    password_change: UserPasswordChange,
    current_user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service)
) -> Dict[str, Any]:
    """修改密码接口
    
    Args:
        password_change: 密码修改数据
        current_user: 当前登录用户
        user_service: 用户服务
        
    Returns:
        密码修改成功响应
        
    Raises:
        HTTPException: 密码验证失败或其他错误
    """
    try:
        # 修改密码
        success = await user_service.change_password(
            current_user.id,
            password_change.current_password,
            password_change.new_password
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="当前密码错误"
            )
        
        logger.info(f"密码修改成功: {current_user.email}")
        
        return {
            "success": True,
            "message": "密码修改成功",
            "data": None
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_error(logger, e, {"user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="密码修改失败"
        )


@router.delete(
    "/me",
    response_model=BaseResponse[None],
    summary="删除当前用户",
    description="删除当前登录用户的账户"
)
@log_request
async def delete_current_user(
    current_user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service)
) -> Dict[str, Any]:
    """删除当前用户接口
    
    Args:
        current_user: 当前登录用户
        user_service: 用户服务
        
    Returns:
        用户删除成功响应
    """
    try:
        # 删除用户
        await user_service.delete_user(current_user.id)
        
        logger.info(f"用户删除成功: {current_user.email}")
        
        return {
            "success": True,
            "message": "用户删除成功",
            "data": None
        }
        
    except Exception as e:
        log_error(logger, e, {"user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="用户删除失败"
        )


@router.get(
    "/",
    response_model=BaseResponse[PaginatedResponse[UserResponse]],
    summary="获取用户列表",
    description="获取系统中所有用户的列表（需要管理员权限）"
)
@log_request
@require_permission("user:read")
async def get_users(
    pagination: PaginationParams = Depends(),
    search: Optional[str] = Query(None, description="搜索关键词"),
    is_active: Optional[bool] = Query(None, description="是否激活"),
    current_user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service)
) -> Dict[str, Any]:
    """获取用户列表接口
    
    Args:
        pagination: 分页参数
        search: 搜索关键词
        is_active: 是否激活过滤
        current_user: 当前登录用户
        user_service: 用户服务
        
    Returns:
        包含用户列表的分页响应
    """
    try:
        # 获取用户列表
        users, total = await user_service.get_users(
            skip=pagination.skip,
            limit=pagination.limit,
            search=search,
            is_active=is_active
        )
        
        # 转换为响应模型
        user_responses = [UserResponse.from_orm(user) for user in users]
        
        logger.info(f"获取用户列表成功: total={total}, limit={pagination.limit}")
        
        return {
            "success": True,
            "message": "获取用户列表成功",
            "data": PaginatedResponse(
                items=user_responses,
                total=total,
                page=pagination.page,
                size=pagination.size,
                pages=(total + pagination.size - 1) // pagination.size
            )
        }
        
    except Exception as e:
        log_error(logger, e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取用户列表失败"
        )


@router.get(
    "/{user_id}",
    response_model=BaseResponse[UserResponse],
    summary="获取指定用户信息",
    description="根据用户ID获取用户详细信息（需要管理员权限）"
)
@log_request
@require_permission("user:read")
async def get_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service)
) -> Dict[str, Any]:
    """获取指定用户信息接口
    
    Args:
        user_id: 用户ID
        current_user: 当前登录用户
        user_service: 用户服务
        
    Returns:
        包含用户信息的响应
        
    Raises:
        HTTPException: 用户不存在或其他错误
    """
    try:
        # 获取用户信息
        user = await user_service.get_user_by_id(user_id)
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )
        
        logger.info(f"获取用户信息成功: user_id={user_id}")
        
        return {
            "success": True,
            "message": "获取用户信息成功",
            "data": UserResponse.from_orm(user)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_error(logger, e, {"user_id": user_id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取用户信息失败"
        )


@router.put(
    "/{user_id}",
    response_model=BaseResponse[UserResponse],
    summary="更新指定用户信息",
    description="根据用户ID更新用户信息（需要管理员权限）"
)
@log_request
@require_permission("user:write")
async def update_user(
    user_id: int,
    user_update: UserUpdate,
    current_user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service)
) -> Dict[str, Any]:
    """更新指定用户信息接口
    
    Args:
        user_id: 用户ID
        user_update: 用户更新数据
        current_user: 当前登录用户
        user_service: 用户服务
        
    Returns:
        包含更新后用户信息的响应
        
    Raises:
        HTTPException: 用户不存在或其他错误
    """
    try:
        # 检查用户是否存在
        user = await user_service.get_user_by_id(user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )
        
        # 更新用户信息
        updated_user = await user_service.update_user(user_id, user_update)
        
        logger.info(f"用户信息更新成功: user_id={user_id}")
        
        return {
            "success": True,
            "message": "用户信息更新成功",
            "data": UserResponse.from_orm(updated_user)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_error(logger, e, {"user_id": user_id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="用户信息更新失败"
        )


@router.delete(
    "/{user_id}",
    response_model=BaseResponse[None],
    summary="删除指定用户",
    description="根据用户ID删除用户（需要管理员权限）"
)
@log_request
@require_permission("user:delete")
async def delete_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service)
) -> Dict[str, Any]:
    """删除指定用户接口
    
    Args:
        user_id: 用户ID
        current_user: 当前登录用户
        user_service: 用户服务
        
    Returns:
        用户删除成功响应
        
    Raises:
        HTTPException: 用户不存在或其他错误
    """
    try:
        # 检查用户是否存在
        user = await user_service.get_user_by_id(user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="用户不存在"
            )
        
        # 不能删除自己
        if user_id == current_user.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="不能删除自己的账户"
            )
        
        # 删除用户
        await user_service.delete_user(user_id)
        
        logger.info(f"用户删除成功: user_id={user_id}")
        
        return {
            "success": True,
            "message": "用户删除成功",
            "data": None
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_error(logger, e, {"user_id": user_id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="用户删除失败"
        )


@router.post(
    "/{user_id}/deactivate",
    response_model=BaseResponse[None],
    summary="停用用户",
    description="停用指定用户账户（需要管理员权限）"
)
@log_request
@require_permission("user:write")
async def deactivate_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service)
) -> Dict[str, Any]:
    """停用用户接口
    
    Args:
        user_id: 用户ID
        current_user: 当前登录用户
        user_service: 用户服务
        
    Returns:
        用户停用成功响应
    """
    try:
        # 停用用户
        await user_service.deactivate_user(user_id)
        
        logger.info(f"用户停用成功: user_id={user_id}")
        
        return {
            "success": True,
            "message": "用户停用成功",
            "data": None
        }
        
    except Exception as e:
        log_error(logger, e, {"user_id": user_id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="用户停用失败"
        )


@router.get(
    "/stats/overview",
    response_model=BaseResponse[UserStats],
    summary="获取用户统计信息",
    description="获取用户相关的统计数据（需要管理员权限）"
)
@log_request
@require_permission("user:read")
async def get_user_stats(
    current_user: User = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service)
) -> Dict[str, Any]:
    """获取用户统计信息接口
    
    Args:
        current_user: 当前登录用户
        user_service: 用户服务
        
    Returns:
        包含用户统计信息的响应
    """
    try:
        # 获取用户统计信息
        stats = await user_service.get_user_stats()
        
        logger.info("获取用户统计信息成功")
        
        return {
            "success": True,
            "message": "获取用户统计信息成功",
            "data": stats
        }
        
    except Exception as e:
        log_error(logger, e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取用户统计信息失败"
        )


# 测试代码
if __name__ == "__main__":
    import uvicorn
    from fastapi import FastAPI
    
    app = FastAPI()
    app.include_router(router)
    
    uvicorn.run(app, host="0.0.0.0", port=8000)