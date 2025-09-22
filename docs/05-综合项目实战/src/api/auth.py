"""认证和授权API路由

提供用户认证、授权、令牌管理等相关的HTTP API接口。
包括用户注册、登录、令牌刷新、密码重置等功能。
"""

from datetime import timedelta
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session

from ..core.database import get_db
from ..core.security import get_security_manager, SecurityManager
from ..core.logging import get_logger, log_request, log_error
from ..core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    ValidationError,
    ResourceNotFoundError
)
from ..models.schemas import (
    UserCreate,
    UserLogin,
    UserResponse,
    TokenResponse,
    TokenRefresh,
    PasswordReset,
    PasswordResetRequest,
    BaseResponse
)
from ..services.user_service import get_user_service, UserService

# 创建路由器
router = APIRouter(
    prefix="/auth",
    tags=["认证授权"],
    responses={
        401: {"description": "认证失败"},
        403: {"description": "权限不足"},
        422: {"description": "数据验证失败"}
    }
)

# 获取日志记录器
logger = get_logger(__name__)

# HTTP Bearer 安全方案
security = HTTPBearer()


@router.post(
    "/register",
    response_model=BaseResponse[UserResponse],
    status_code=status.HTTP_201_CREATED,
    summary="用户注册",
    description="注册新用户账户"
)
@log_request
async def register(
    user_data: UserCreate,
    db: Session = Depends(get_db),
    user_service: UserService = Depends(get_user_service)
) -> Dict[str, Any]:
    """用户注册接口
    
    Args:
        user_data: 用户注册数据
        db: 数据库会话
        user_service: 用户服务
        
    Returns:
        包含用户信息的响应
        
    Raises:
        ValidationError: 数据验证失败
        HTTPException: 用户已存在或其他错误
    """
    try:
        # 检查用户是否已存在
        existing_user = await user_service.get_user_by_email(user_data.email)
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="用户邮箱已存在"
            )
        
        # 创建用户
        user = await user_service.create_user(user_data)
        
        logger.info(f"用户注册成功: {user.email}")
        
        return {
            "success": True,
            "message": "用户注册成功",
            "data": UserResponse.from_orm(user)
        }
        
    except ValidationError as e:
        log_error(logger, e, {"email": user_data.email})
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        )
    except Exception as e:
        log_error(logger, e, {"email": user_data.email})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="用户注册失败"
        )


@router.post(
    "/login",
    response_model=BaseResponse[TokenResponse],
    summary="用户登录",
    description="用户登录获取访问令牌"
)
@log_request
async def login(
    login_data: UserLogin,
    db: Session = Depends(get_db),
    user_service: UserService = Depends(get_user_service),
    security_manager: SecurityManager = Depends(get_security_manager)
) -> Dict[str, Any]:
    """用户登录接口
    
    Args:
        login_data: 登录数据
        db: 数据库会话
        user_service: 用户服务
        security_manager: 安全管理器
        
    Returns:
        包含访问令牌的响应
        
    Raises:
        HTTPException: 认证失败或其他错误
    """
    try:
        # 验证用户凭据
        user = await user_service.authenticate_user(
            login_data.email,
            login_data.password
        )
        
        if not user:
            raise AuthenticationError("邮箱或密码错误")
        
        if not user.is_active:
            raise AuthenticationError("用户账户已被停用")
        
        # 生成访问令牌
        access_token = security_manager.jwt_manager.create_access_token(
            data={"sub": str(user.id), "email": user.email}
        )
        
        # 生成刷新令牌
        refresh_token = security_manager.jwt_manager.create_refresh_token(
            data={"sub": str(user.id)}
        )
        
        # 更新最后登录时间
        await user_service.update_last_login(user.id)
        
        logger.info(f"用户登录成功: {user.email}")
        
        return {
            "success": True,
            "message": "登录成功",
            "data": TokenResponse(
                access_token=access_token,
                refresh_token=refresh_token,
                token_type="bearer",
                expires_in=3600
            )
        }
        
    except AuthenticationError as e:
        log_error(logger, e, {"email": login_data.email})
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )
    except Exception as e:
        log_error(logger, e, {"email": login_data.email})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="登录失败"
        )


@router.post(
    "/refresh",
    response_model=BaseResponse[TokenResponse],
    summary="刷新令牌",
    description="使用刷新令牌获取新的访问令牌"
)
@log_request
async def refresh_token(
    refresh_data: TokenRefresh,
    security_manager: SecurityManager = Depends(get_security_manager)
) -> Dict[str, Any]:
    """刷新访问令牌接口
    
    Args:
        refresh_data: 刷新令牌数据
        security_manager: 安全管理器
        
    Returns:
        包含新访问令牌的响应
        
    Raises:
        HTTPException: 令牌无效或其他错误
    """
    try:
        # 验证刷新令牌
        payload = security_manager.jwt_manager.verify_refresh_token(
            refresh_data.refresh_token
        )
        
        user_id = payload.get("sub")
        if not user_id:
            raise AuthenticationError("无效的刷新令牌")
        
        # 生成新的访问令牌
        access_token = security_manager.jwt_manager.create_access_token(
            data={"sub": user_id}
        )
        
        logger.info(f"令牌刷新成功: user_id={user_id}")
        
        return {
            "success": True,
            "message": "令牌刷新成功",
            "data": TokenResponse(
                access_token=access_token,
                refresh_token=refresh_data.refresh_token,
                token_type="bearer",
                expires_in=3600
            )
        }
        
    except AuthenticationError as e:
        log_error(logger, e)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )
    except Exception as e:
        log_error(logger, e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="令牌刷新失败"
        )


@router.post(
    "/logout",
    response_model=BaseResponse[None],
    summary="用户登出",
    description="用户登出，使令牌失效"
)
@log_request
async def logout(
    token: str = Depends(security),
    security_manager: SecurityManager = Depends(get_security_manager)
) -> Dict[str, Any]:
    """用户登出接口
    
    Args:
        token: 访问令牌
        security_manager: 安全管理器
        
    Returns:
        登出成功响应
    """
    try:
        # 将令牌加入黑名单
        security_manager.jwt_manager.blacklist_token(token.credentials)
        
        logger.info("用户登出成功")
        
        return {
            "success": True,
            "message": "登出成功",
            "data": None
        }
        
    except Exception as e:
        log_error(logger, e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="登出失败"
        )


@router.post(
    "/password-reset-request",
    response_model=BaseResponse[None],
    summary="请求密码重置",
    description="发送密码重置邮件"
)
@log_request
async def request_password_reset(
    reset_request: PasswordResetRequest,
    db: Session = Depends(get_db),
    user_service: UserService = Depends(get_user_service)
) -> Dict[str, Any]:
    """请求密码重置接口
    
    Args:
        reset_request: 密码重置请求数据
        db: 数据库会话
        user_service: 用户服务
        
    Returns:
        密码重置请求成功响应
    """
    try:
        # 检查用户是否存在
        user = await user_service.get_user_by_email(reset_request.email)
        if not user:
            # 为了安全，即使用户不存在也返回成功
            logger.warning(f"密码重置请求：用户不存在 {reset_request.email}")
        else:
            # TODO: 实现发送密码重置邮件的逻辑
            logger.info(f"密码重置请求成功: {reset_request.email}")
        
        return {
            "success": True,
            "message": "如果邮箱存在，密码重置邮件已发送",
            "data": None
        }
        
    except Exception as e:
        log_error(logger, e, {"email": reset_request.email})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="密码重置请求失败"
        )


@router.post(
    "/password-reset",
    response_model=BaseResponse[None],
    summary="重置密码",
    description="使用重置令牌重置密码"
)
@log_request
async def reset_password(
    reset_data: PasswordReset,
    db: Session = Depends(get_db),
    user_service: UserService = Depends(get_user_service),
    security_manager: SecurityManager = Depends(get_security_manager)
) -> Dict[str, Any]:
    """重置密码接口
    
    Args:
        reset_data: 密码重置数据
        db: 数据库会话
        user_service: 用户服务
        security_manager: 安全管理器
        
    Returns:
        密码重置成功响应
        
    Raises:
        HTTPException: 令牌无效或其他错误
    """
    try:
        # 验证重置令牌
        payload = security_manager.jwt_manager.verify_token(reset_data.token)
        user_id = payload.get("sub")
        
        if not user_id:
            raise AuthenticationError("无效的重置令牌")
        
        # 重置密码
        await user_service.reset_password(int(user_id), reset_data.new_password)
        
        logger.info(f"密码重置成功: user_id={user_id}")
        
        return {
            "success": True,
            "message": "密码重置成功",
            "data": None
        }
        
    except AuthenticationError as e:
        log_error(logger, e)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )
    except Exception as e:
        log_error(logger, e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="密码重置失败"
        )


# 测试代码
if __name__ == "__main__":
    import uvicorn
    from fastapi import FastAPI
    
    app = FastAPI()
    app.include_router(router)
    
    uvicorn.run(app, host="0.0.0.0", port=8000)