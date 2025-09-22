#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
安全认证模块

本模块提供统一的安全认证功能：
1. JWT令牌管理
2. 用户认证和授权
3. 权限控制
4. 密码加密和验证
5. 安全中间件

Author: Assistant
Date: 2024
"""

import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Union
from enum import Enum

import bcrypt
import jwt
from passlib.context import CryptContext
from fastapi import HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel

from .config import get_settings
from .logging import get_logger
from .exceptions import (
    AuthenticationException,
    AuthorizationException,
    TokenExpiredException,
    InvalidTokenException
)


class UserRole(str, Enum):
    """
    用户角色枚举
    
    定义系统中的用户角色
    """
    ADMIN = "admin"          # 管理员
    USER = "user"            # 普通用户
    GUEST = "guest"          # 访客
    MODERATOR = "moderator"  # 版主
    DEVELOPER = "developer"  # 开发者


class Permission(str, Enum):
    """
    权限枚举
    
    定义系统中的权限
    """
    # 文档权限
    DOCUMENT_READ = "document:read"
    DOCUMENT_WRITE = "document:write"
    DOCUMENT_DELETE = "document:delete"
    DOCUMENT_ADMIN = "document:admin"
    
    # 知识库权限
    KNOWLEDGE_READ = "knowledge:read"
    KNOWLEDGE_WRITE = "knowledge:write"
    KNOWLEDGE_DELETE = "knowledge:delete"
    KNOWLEDGE_ADMIN = "knowledge:admin"
    
    # 用户权限
    USER_READ = "user:read"
    USER_WRITE = "user:write"
    USER_DELETE = "user:delete"
    USER_ADMIN = "user:admin"
    
    # 系统权限
    SYSTEM_READ = "system:read"
    SYSTEM_WRITE = "system:write"
    SYSTEM_ADMIN = "system:admin"
    
    # API权限
    API_READ = "api:read"
    API_WRITE = "api:write"
    API_ADMIN = "api:admin"


class TokenType(str, Enum):
    """
    令牌类型枚举
    """
    ACCESS = "access"
    REFRESH = "refresh"
    RESET_PASSWORD = "reset_password"
    EMAIL_VERIFICATION = "email_verification"


class UserInfo(BaseModel):
    """
    用户信息模型
    """
    user_id: str
    username: str
    email: Optional[str] = None
    role: UserRole
    permissions: List[Permission] = []
    is_active: bool = True
    is_verified: bool = False
    created_at: Optional[datetime] = None
    last_login: Optional[datetime] = None


class TokenPayload(BaseModel):
    """
    JWT令牌载荷模型
    """
    user_id: str
    username: str
    role: UserRole
    token_type: TokenType
    exp: datetime
    iat: datetime
    jti: Optional[str] = None  # JWT ID


class AuthTokens(BaseModel):
    """
    认证令牌模型
    """
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class PasswordManager:
    """
    密码管理器
    
    处理密码加密、验证和强度检查
    """
    
    def __init__(self):
        """
        初始化密码管理器
        """
        self.pwd_context = CryptContext(
            schemes=["bcrypt"],
            deprecated="auto",
            bcrypt__rounds=12
        )
        self.logger = get_logger('security.password')
    
    def hash_password(self, password: str) -> str:
        """
        加密密码
        
        Args:
            password: 明文密码
            
        Returns:
            str: 加密后的密码哈希
        """
        return self.pwd_context.hash(password)
    
    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """
        验证密码
        
        Args:
            plain_password: 明文密码
            hashed_password: 加密后的密码哈希
            
        Returns:
            bool: 密码是否正确
        """
        try:
            return self.pwd_context.verify(plain_password, hashed_password)
        except Exception as e:
            self.logger.error(f"Password verification failed: {e}")
            return False
    
    def check_password_strength(self, password: str) -> Dict[str, Any]:
        """
        检查密码强度
        
        Args:
            password: 密码
            
        Returns:
            Dict[str, Any]: 密码强度检查结果
        """
        result = {
            "is_strong": False,
            "score": 0,
            "issues": [],
            "suggestions": []
        }
        
        # 长度检查
        if len(password) < 8:
            result["issues"].append("密码长度至少8位")
            result["suggestions"].append("增加密码长度")
        else:
            result["score"] += 1
        
        # 包含大写字母
        if not any(c.isupper() for c in password):
            result["issues"].append("缺少大写字母")
            result["suggestions"].append("添加大写字母")
        else:
            result["score"] += 1
        
        # 包含小写字母
        if not any(c.islower() for c in password):
            result["issues"].append("缺少小写字母")
            result["suggestions"].append("添加小写字母")
        else:
            result["score"] += 1
        
        # 包含数字
        if not any(c.isdigit() for c in password):
            result["issues"].append("缺少数字")
            result["suggestions"].append("添加数字")
        else:
            result["score"] += 1
        
        # 包含特殊字符
        special_chars = "!@#$%^&*()_+-=[]{}|;:,.<>?"
        if not any(c in special_chars for c in password):
            result["issues"].append("缺少特殊字符")
            result["suggestions"].append("添加特殊字符")
        else:
            result["score"] += 1
        
        # 判断是否强密码
        result["is_strong"] = result["score"] >= 4 and len(password) >= 8
        
        return result
    
    def generate_random_password(self, length: int = 12) -> str:
        """
        生成随机密码
        
        Args:
            length: 密码长度
            
        Returns:
            str: 随机密码
        """
        import string
        
        # 确保包含各种字符类型
        chars = string.ascii_letters + string.digits + "!@#$%^&*"
        password = ''.join(secrets.choice(chars) for _ in range(length))
        
        # 确保至少包含一个大写字母、小写字母、数字和特殊字符
        if not any(c.isupper() for c in password):
            password = password[:-1] + secrets.choice(string.ascii_uppercase)
        if not any(c.islower() for c in password):
            password = password[:-1] + secrets.choice(string.ascii_lowercase)
        if not any(c.isdigit() for c in password):
            password = password[:-1] + secrets.choice(string.digits)
        if not any(c in "!@#$%^&*" for c in password):
            password = password[:-1] + secrets.choice("!@#$%^&*")
        
        return password


class JWTManager:
    """
    JWT令牌管理器
    
    处理JWT令牌的生成、验证和解析
    """
    
    def __init__(self):
        """
        初始化JWT管理器
        """
        self.settings = get_settings()
        self.logger = get_logger('security.jwt')
        self.algorithm = "HS256"
    
    def create_access_token(self, user_info: UserInfo) -> str:
        """
        创建访问令牌
        
        Args:
            user_info: 用户信息
            
        Returns:
            str: 访问令牌
        """
        now = datetime.utcnow()
        expire = now + timedelta(minutes=self.settings.security.access_token_expire_minutes)
        
        payload = {
            "user_id": user_info.user_id,
            "username": user_info.username,
            "role": user_info.role.value,
            "token_type": TokenType.ACCESS.value,
            "exp": expire,
            "iat": now,
            "jti": secrets.token_urlsafe(16)
        }
        
        return jwt.encode(payload, self.settings.security.secret_key, algorithm=self.algorithm)
    
    def create_refresh_token(self, user_info: UserInfo) -> str:
        """
        创建刷新令牌
        
        Args:
            user_info: 用户信息
            
        Returns:
            str: 刷新令牌
        """
        now = datetime.utcnow()
        expire = now + timedelta(days=self.settings.security.refresh_token_expire_days)
        
        payload = {
            "user_id": user_info.user_id,
            "username": user_info.username,
            "role": user_info.role.value,
            "token_type": TokenType.REFRESH.value,
            "exp": expire,
            "iat": now,
            "jti": secrets.token_urlsafe(16)
        }
        
        return jwt.encode(payload, self.settings.security.secret_key, algorithm=self.algorithm)
    
    def create_auth_tokens(self, user_info: UserInfo) -> AuthTokens:
        """
        创建认证令牌对
        
        Args:
            user_info: 用户信息
            
        Returns:
            AuthTokens: 认证令牌
        """
        access_token = self.create_access_token(user_info)
        refresh_token = self.create_refresh_token(user_info)
        
        return AuthTokens(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=self.settings.security.access_token_expire_minutes * 60
        )
    
    def verify_token(self, token: str, token_type: TokenType = TokenType.ACCESS) -> TokenPayload:
        """
        验证令牌
        
        Args:
            token: JWT令牌
            token_type: 令牌类型
            
        Returns:
            TokenPayload: 令牌载荷
            
        Raises:
            InvalidTokenException: 令牌无效
            TokenExpiredException: 令牌过期
        """
        try:
            payload = jwt.decode(
                token,
                self.settings.security.secret_key,
                algorithms=[self.algorithm]
            )
            
            # 检查令牌类型
            if payload.get("token_type") != token_type.value:
                raise InvalidTokenException(f"Invalid token type: expected {token_type.value}")
            
            return TokenPayload(**payload)
        
        except jwt.ExpiredSignatureError:
            raise TokenExpiredException("Token has expired")
        except jwt.InvalidTokenError as e:
            raise InvalidTokenException(f"Invalid token: {str(e)}")
        except Exception as e:
            self.logger.error(f"Token verification failed: {e}")
            raise InvalidTokenException("Token verification failed")
    
    def decode_token_without_verification(self, token: str) -> Dict[str, Any]:
        """
        不验证签名解码令牌（用于调试）
        
        Args:
            token: JWT令牌
            
        Returns:
            Dict[str, Any]: 令牌载荷
        """
        try:
            return jwt.decode(token, options={"verify_signature": False})
        except Exception as e:
            self.logger.error(f"Token decode failed: {e}")
            return {}


class PermissionManager:
    """
    权限管理器
    
    处理用户权限检查和角色权限映射
    """
    
    # 角色权限映射
    ROLE_PERMISSIONS = {
        UserRole.ADMIN: [
            # 管理员拥有所有权限
            Permission.DOCUMENT_READ, Permission.DOCUMENT_WRITE, Permission.DOCUMENT_DELETE, Permission.DOCUMENT_ADMIN,
            Permission.KNOWLEDGE_READ, Permission.KNOWLEDGE_WRITE, Permission.KNOWLEDGE_DELETE, Permission.KNOWLEDGE_ADMIN,
            Permission.USER_READ, Permission.USER_WRITE, Permission.USER_DELETE, Permission.USER_ADMIN,
            Permission.SYSTEM_READ, Permission.SYSTEM_WRITE, Permission.SYSTEM_ADMIN,
            Permission.API_READ, Permission.API_WRITE, Permission.API_ADMIN,
        ],
        UserRole.MODERATOR: [
            # 版主权限
            Permission.DOCUMENT_READ, Permission.DOCUMENT_WRITE, Permission.DOCUMENT_DELETE,
            Permission.KNOWLEDGE_READ, Permission.KNOWLEDGE_WRITE, Permission.KNOWLEDGE_DELETE,
            Permission.USER_READ, Permission.USER_WRITE,
            Permission.API_READ, Permission.API_WRITE,
        ],
        UserRole.DEVELOPER: [
            # 开发者权限
            Permission.DOCUMENT_READ, Permission.DOCUMENT_WRITE,
            Permission.KNOWLEDGE_READ, Permission.KNOWLEDGE_WRITE,
            Permission.SYSTEM_READ,
            Permission.API_READ, Permission.API_WRITE, Permission.API_ADMIN,
        ],
        UserRole.USER: [
            # 普通用户权限
            Permission.DOCUMENT_READ, Permission.DOCUMENT_WRITE,
            Permission.KNOWLEDGE_READ,
            Permission.API_READ,
        ],
        UserRole.GUEST: [
            # 访客权限
            Permission.DOCUMENT_READ,
            Permission.KNOWLEDGE_READ,
            Permission.API_READ,
        ],
    }
    
    def __init__(self):
        """
        初始化权限管理器
        """
        self.logger = get_logger('security.permission')
    
    def get_role_permissions(self, role: UserRole) -> List[Permission]:
        """
        获取角色权限
        
        Args:
            role: 用户角色
            
        Returns:
            List[Permission]: 权限列表
        """
        return self.ROLE_PERMISSIONS.get(role, [])
    
    def has_permission(self, user_role: UserRole, required_permission: Permission, 
                      user_permissions: List[Permission] = None) -> bool:
        """
        检查用户是否有指定权限
        
        Args:
            user_role: 用户角色
            required_permission: 需要的权限
            user_permissions: 用户自定义权限（可选）
            
        Returns:
            bool: 是否有权限
        """
        # 获取角色权限
        role_permissions = self.get_role_permissions(user_role)
        
        # 检查角色权限
        if required_permission in role_permissions:
            return True
        
        # 检查用户自定义权限
        if user_permissions and required_permission in user_permissions:
            return True
        
        return False
    
    def has_any_permission(self, user_role: UserRole, required_permissions: List[Permission],
                          user_permissions: List[Permission] = None) -> bool:
        """
        检查用户是否有任一权限
        
        Args:
            user_role: 用户角色
            required_permissions: 需要的权限列表
            user_permissions: 用户自定义权限（可选）
            
        Returns:
            bool: 是否有任一权限
        """
        return any(
            self.has_permission(user_role, perm, user_permissions)
            for perm in required_permissions
        )
    
    def has_all_permissions(self, user_role: UserRole, required_permissions: List[Permission],
                           user_permissions: List[Permission] = None) -> bool:
        """
        检查用户是否有所有权限
        
        Args:
            user_role: 用户角色
            required_permissions: 需要的权限列表
            user_permissions: 用户自定义权限（可选）
            
        Returns:
            bool: 是否有所有权限
        """
        return all(
            self.has_permission(user_role, perm, user_permissions)
            for perm in required_permissions
        )


class SecurityManager:
    """
    安全管理器
    
    统一管理安全相关功能
    """
    
    def __init__(self):
        """
        初始化安全管理器
        """
        self.password_manager = PasswordManager()
        self.jwt_manager = JWTManager()
        self.permission_manager = PermissionManager()
        self.logger = get_logger('security.manager')
    
    def authenticate_user(self, username: str, password: str, user_data: Dict[str, Any]) -> Optional[UserInfo]:
        """
        认证用户
        
        Args:
            username: 用户名
            password: 密码
            user_data: 用户数据（从数据库获取）
            
        Returns:
            Optional[UserInfo]: 用户信息，认证失败返回None
        """
        try:
            # 验证密码
            if not self.password_manager.verify_password(password, user_data.get("password_hash")):
                self.logger.warning(f"Password verification failed for user: {username}")
                return None
            
            # 检查用户状态
            if not user_data.get("is_active", True):
                self.logger.warning(f"Inactive user attempted login: {username}")
                return None
            
            # 创建用户信息
            user_info = UserInfo(
                user_id=user_data["user_id"],
                username=user_data["username"],
                email=user_data.get("email"),
                role=UserRole(user_data.get("role", UserRole.USER)),
                permissions=user_data.get("permissions", []),
                is_active=user_data.get("is_active", True),
                is_verified=user_data.get("is_verified", False),
                created_at=user_data.get("created_at"),
                last_login=user_data.get("last_login")
            )
            
            self.logger.info(f"User authenticated successfully: {username}")
            return user_info
        
        except Exception as e:
            self.logger.error(f"Authentication error for user {username}: {e}")
            return None
    
    def create_user_tokens(self, user_info: UserInfo) -> AuthTokens:
        """
        为用户创建认证令牌
        
        Args:
            user_info: 用户信息
            
        Returns:
            AuthTokens: 认证令牌
        """
        return self.jwt_manager.create_auth_tokens(user_info)
    
    def verify_access_token(self, token: str) -> UserInfo:
        """
        验证访问令牌
        
        Args:
            token: 访问令牌
            
        Returns:
            UserInfo: 用户信息
            
        Raises:
            AuthenticationException: 认证失败
        """
        try:
            payload = self.jwt_manager.verify_token(token, TokenType.ACCESS)
            
            # 创建用户信息（简化版，实际应用中可能需要从数据库获取完整信息）
            user_info = UserInfo(
                user_id=payload.user_id,
                username=payload.username,
                role=UserRole(payload.role)
            )
            
            return user_info
        
        except (InvalidTokenException, TokenExpiredException) as e:
            raise AuthenticationException(str(e))
    
    def refresh_access_token(self, refresh_token: str) -> AuthTokens:
        """
        刷新访问令牌
        
        Args:
            refresh_token: 刷新令牌
            
        Returns:
            AuthTokens: 新的认证令牌
            
        Raises:
            AuthenticationException: 认证失败
        """
        try:
            payload = self.jwt_manager.verify_token(refresh_token, TokenType.REFRESH)
            
            # 创建用户信息
            user_info = UserInfo(
                user_id=payload.user_id,
                username=payload.username,
                role=UserRole(payload.role)
            )
            
            # 生成新的令牌对
            return self.jwt_manager.create_auth_tokens(user_info)
        
        except (InvalidTokenException, TokenExpiredException) as e:
            raise AuthenticationException(str(e))
    
    def check_permission(self, user_info: UserInfo, required_permission: Permission) -> bool:
        """
        检查用户权限
        
        Args:
            user_info: 用户信息
            required_permission: 需要的权限
            
        Returns:
            bool: 是否有权限
        """
        return self.permission_manager.has_permission(
            user_info.role,
            required_permission,
            user_info.permissions
        )
    
    def require_permission(self, user_info: UserInfo, required_permission: Permission):
        """
        要求用户有指定权限
        
        Args:
            user_info: 用户信息
            required_permission: 需要的权限
            
        Raises:
            AuthorizationException: 权限不足
        """
        if not self.check_permission(user_info, required_permission):
            self.logger.warning(
                f"Permission denied for user {user_info.username}: {required_permission}"
            )
            raise AuthorizationException(f"需要权限: {required_permission.value}")
    
    def generate_api_key(self, user_id: str, name: str = None) -> str:
        """
        生成API密钥
        
        Args:
            user_id: 用户ID
            name: API密钥名称
            
        Returns:
            str: API密钥
        """
        # 生成随机密钥
        key_data = f"{user_id}:{name or 'default'}:{secrets.token_urlsafe(32)}"
        api_key = hashlib.sha256(key_data.encode()).hexdigest()
        
        self.logger.info(f"API key generated for user {user_id}")
        return api_key
    
    def hash_api_key(self, api_key: str) -> str:
        """
        哈希API密钥（用于存储）
        
        Args:
            api_key: API密钥
            
        Returns:
            str: 哈希值
        """
        return hashlib.sha256(api_key.encode()).hexdigest()


# 全局安全管理器实例
_security_manager: Optional[SecurityManager] = None


def get_security_manager() -> SecurityManager:
    """
    获取全局安全管理器实例
    
    Returns:
        SecurityManager: 安全管理器实例
    """
    global _security_manager
    if _security_manager is None:
        _security_manager = SecurityManager()
    return _security_manager


# FastAPI安全依赖
security = HTTPBearer()


async def get_current_user(credentials: HTTPAuthorizationCredentials = security) -> UserInfo:
    """
    获取当前用户（FastAPI依赖）
    
    Args:
        credentials: HTTP认证凭据
        
    Returns:
        UserInfo: 当前用户信息
        
    Raises:
        HTTPException: 认证失败
    """
    try:
        security_manager = get_security_manager()
        user_info = security_manager.verify_access_token(credentials.credentials)
        return user_info
    except AuthenticationException as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        )


def require_permissions(*permissions: Permission):
    """
    权限要求装饰器
    
    Args:
        *permissions: 需要的权限
        
    Returns:
        装饰器函数
    """
    def decorator(func):
        async def wrapper(*args, **kwargs):
            # 从参数中获取用户信息
            user_info = None
            for arg in args:
                if isinstance(arg, UserInfo):
                    user_info = arg
                    break
            
            if not user_info:
                # 从kwargs中查找
                user_info = kwargs.get('current_user')
            
            if not user_info:
                raise AuthorizationException("无法获取用户信息")
            
            # 检查权限
            security_manager = get_security_manager()
            for permission in permissions:
                security_manager.require_permission(user_info, permission)
            
            return await func(*args, **kwargs)
        
        return wrapper
    return decorator


# 便捷函数
def hash_password(password: str) -> str:
    """
    加密密码的便捷函数
    """
    return get_security_manager().password_manager.hash_password(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    验证密码的便捷函数
    """
    return get_security_manager().password_manager.verify_password(plain_password, hashed_password)


def create_access_token(user_info: UserInfo) -> str:
    """
    创建访问令牌的便捷函数
    """
    return get_security_manager().jwt_manager.create_access_token(user_info)


def verify_token(token: str) -> UserInfo:
    """
    验证令牌的便捷函数
    """
    return get_security_manager().verify_access_token(token)


if __name__ == "__main__":
    # 测试代码
    security_manager = get_security_manager()
    
    # 测试密码管理
    password = "TestPassword123!"
    hashed = security_manager.password_manager.hash_password(password)
    print(f"Hashed password: {hashed}")
    
    verified = security_manager.password_manager.verify_password(password, hashed)
    print(f"Password verified: {verified}")
    
    # 测试密码强度
    strength = security_manager.password_manager.check_password_strength(password)
    print(f"Password strength: {strength}")
    
    # 测试JWT
    user_info = UserInfo(
        user_id="test_user",
        username="testuser",
        email="test@example.com",
        role=UserRole.USER
    )
    
    tokens = security_manager.create_user_tokens(user_info)
    print(f"Access token: {tokens.access_token[:50]}...")
    
    # 验证令牌
    verified_user = security_manager.verify_access_token(tokens.access_token)
    print(f"Verified user: {verified_user.username}")
    
    # 测试权限
    has_read = security_manager.check_permission(user_info, Permission.DOCUMENT_READ)
    print(f"Has document read permission: {has_read}")
    
    has_admin = security_manager.check_permission(user_info, Permission.SYSTEM_ADMIN)
    print(f"Has system admin permission: {has_admin}")