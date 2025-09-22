#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
用户服务模块

本模块提供用户相关的业务逻辑：
1. 用户注册和登录
2. 用户信息管理
3. 密码管理
4. 用户认证和授权
5. 用户统计和分析

Author: Assistant
Date: 2024
"""

import uuid
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, desc
from fastapi import HTTPException, status
from fastapi.security import HTTPBearer

from ..core.security import SecurityManager, get_security_manager
from ..core.logging import get_logger
from ..core.exceptions import (
    AuthenticationError, AuthorizationError, ValidationError,
    ResourceNotFoundError, ResourceConflictError
)
from ..models.database import User, UserRole, AuditLog
from ..models.schemas import (
    UserCreate, UserUpdate, UserResponse, UserLogin,
    UserPasswordChange, Token, UserStats
)

logger = get_logger(__name__)
security = HTTPBearer()


class UserService:
    """
    用户服务类
    
    提供用户管理的所有业务逻辑
    """
    
    def __init__(self, security_manager: SecurityManager = None):
        """
        初始化用户服务
        
        Args:
            security_manager: 安全管理器实例
        """
        self.security_manager = security_manager or get_security_manager()
        self.logger = logger
    
    async def register_user(
        self,
        user_data: UserCreate,
        db: Session,
        request_ip: str = None
    ) -> UserResponse:
        """
        注册新用户
        
        Args:
            user_data: 用户注册数据
            db: 数据库会话
            request_ip: 请求IP地址
            
        Returns:
            UserResponse: 用户响应数据
            
        Raises:
            ResourceConflictError: 用户名或邮箱已存在
            ValidationError: 数据验证失败
        """
        try:
            # 检查用户名是否已存在
            existing_user = db.query(User).filter(
                or_(
                    User.username == user_data.username,
                    User.email == user_data.email
                )
            ).first()
            
            if existing_user:
                if existing_user.username == user_data.username:
                    raise ResourceConflictError("用户名已存在")
                else:
                    raise ResourceConflictError("邮箱已存在")
            
            # 加密密码
            password_hash = self.security_manager.password_manager.hash_password(
                user_data.password
            )
            
            # 创建用户
            db_user = User(
                username=user_data.username,
                email=user_data.email,
                full_name=user_data.full_name,
                avatar_url=user_data.avatar_url,
                password_hash=password_hash,
                role=UserRole.USER,
                is_active=True,
                is_verified=False
            )
            
            db.add(db_user)
            db.commit()
            db.refresh(db_user)
            
            # 记录审计日志
            await self._log_audit(
                db=db,
                action="user_register",
                resource_type="user",
                resource_id=str(db_user.id),
                user_id=db_user.id,
                user_ip=request_ip,
                details={"username": user_data.username, "email": user_data.email}
            )
            
            self.logger.info(
                f"用户注册成功",
                extra={
                    "user_id": str(db_user.id),
                    "username": user_data.username,
                    "email": user_data.email,
                    "ip": request_ip
                }
            )
            
            return UserResponse.from_orm(db_user)
            
        except Exception as e:
            db.rollback()
            if isinstance(e, (ResourceConflictError, ValidationError)):
                raise
            
            self.logger.error(
                f"用户注册失败: {str(e)}",
                extra={
                    "username": user_data.username,
                    "email": user_data.email,
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="用户注册失败"
            )
    
    async def authenticate_user(
        self,
        login_data: UserLogin,
        db: Session,
        request_ip: str = None
    ) -> Token:
        """
        用户登录认证
        
        Args:
            login_data: 登录数据
            db: 数据库会话
            request_ip: 请求IP地址
            
        Returns:
            Token: 访问令牌
            
        Raises:
            AuthenticationError: 认证失败
        """
        try:
            # 查找用户（支持用户名或邮箱登录）
            user = db.query(User).filter(
                or_(
                    User.username == login_data.username,
                    User.email == login_data.username
                ),
                User.is_active == True
            ).first()
            
            if not user:
                raise AuthenticationError("用户名或密码错误")
            
            # 验证密码
            if not self.security_manager.password_manager.verify_password(
                login_data.password, user.password_hash
            ):
                # 记录登录失败
                await self._log_audit(
                    db=db,
                    action="login_failed",
                    resource_type="user",
                    resource_id=str(user.id),
                    user_id=user.id,
                    user_ip=request_ip,
                    success=False,
                    error_message="密码错误"
                )
                raise AuthenticationError("用户名或密码错误")
            
            # 生成访问令牌
            token_data = {
                "user_id": str(user.id),
                "username": user.username,
                "role": user.role.value
            }
            
            access_token = self.security_manager.jwt_manager.create_access_token(
                data=token_data
            )
            refresh_token = self.security_manager.jwt_manager.create_refresh_token(
                data=token_data
            )
            
            # 更新用户登录信息
            user.last_login = datetime.now()
            user.login_count += 1
            db.commit()
            
            # 记录登录成功
            await self._log_audit(
                db=db,
                action="login_success",
                resource_type="user",
                resource_id=str(user.id),
                user_id=user.id,
                user_ip=request_ip,
                details={"login_method": "password"}
            )
            
            self.logger.info(
                f"用户登录成功",
                extra={
                    "user_id": str(user.id),
                    "username": user.username,
                    "ip": request_ip
                }
            )
            
            return Token(
                access_token=access_token,
                refresh_token=refresh_token,
                token_type="bearer",
                expires_in=self.security_manager.jwt_manager.access_token_expire_minutes * 60
            )
            
        except AuthenticationError:
            raise
        except Exception as e:
            self.logger.error(
                f"用户登录失败: {str(e)}",
                extra={
                    "username": login_data.username,
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="登录失败"
            )
    
    async def get_user_by_id(
        self,
        user_id: uuid.UUID,
        db: Session
    ) -> UserResponse:
        """
        根据ID获取用户信息
        
        Args:
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            UserResponse: 用户响应数据
            
        Raises:
            ResourceNotFoundError: 用户不存在
        """
        user = db.query(User).filter(
            User.id == user_id,
            User.is_active == True
        ).first()
        
        if not user:
            raise ResourceNotFoundError("用户不存在")
        
        return UserResponse.from_orm(user)
    
    async def get_user_by_username(
        self,
        username: str,
        db: Session
    ) -> UserResponse:
        """
        根据用户名获取用户信息
        
        Args:
            username: 用户名
            db: 数据库会话
            
        Returns:
            UserResponse: 用户响应数据
            
        Raises:
            ResourceNotFoundError: 用户不存在
        """
        user = db.query(User).filter(
            User.username == username,
            User.is_active == True
        ).first()
        
        if not user:
            raise ResourceNotFoundError("用户不存在")
        
        return UserResponse.from_orm(user)
    
    async def update_user(
        self,
        user_id: uuid.UUID,
        user_data: UserUpdate,
        db: Session,
        current_user_id: uuid.UUID = None
    ) -> UserResponse:
        """
        更新用户信息
        
        Args:
            user_id: 用户ID
            user_data: 更新数据
            db: 数据库会话
            current_user_id: 当前用户ID
            
        Returns:
            UserResponse: 更新后的用户数据
            
        Raises:
            ResourceNotFoundError: 用户不存在
            AuthorizationError: 无权限操作
        """
        try:
            user = db.query(User).filter(
                User.id == user_id,
                User.is_active == True
            ).first()
            
            if not user:
                raise ResourceNotFoundError("用户不存在")
            
            # 权限检查：只能更新自己的信息或管理员可以更新任何用户
            if current_user_id and current_user_id != user_id:
                current_user = db.query(User).filter(User.id == current_user_id).first()
                if not current_user or current_user.role not in [UserRole.ADMIN, UserRole.MODERATOR]:
                    raise AuthorizationError("无权限操作")
            
            # 记录旧值
            old_values = {
                "full_name": user.full_name,
                "avatar_url": user.avatar_url,
                "preferences": user.preferences
            }
            
            # 更新字段
            update_data = user_data.dict(exclude_unset=True)
            for field, value in update_data.items():
                setattr(user, field, value)
            
            user.updated_at = datetime.now()
            db.commit()
            db.refresh(user)
            
            # 记录审计日志
            await self._log_audit(
                db=db,
                action="user_update",
                resource_type="user",
                resource_id=str(user.id),
                user_id=current_user_id or user.id,
                old_values=old_values,
                new_values=update_data
            )
            
            self.logger.info(
                f"用户信息更新成功",
                extra={
                    "user_id": str(user.id),
                    "updated_by": str(current_user_id) if current_user_id else str(user.id),
                    "updated_fields": list(update_data.keys())
                }
            )
            
            return UserResponse.from_orm(user)
            
        except (ResourceNotFoundError, AuthorizationError):
            raise
        except Exception as e:
            db.rollback()
            self.logger.error(
                f"用户信息更新失败: {str(e)}",
                extra={
                    "user_id": str(user_id),
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="用户信息更新失败"
            )
    
    async def change_password(
        self,
        user_id: uuid.UUID,
        password_data: UserPasswordChange,
        db: Session
    ) -> bool:
        """
        修改用户密码
        
        Args:
            user_id: 用户ID
            password_data: 密码修改数据
            db: 数据库会话
            
        Returns:
            bool: 是否成功
            
        Raises:
            ResourceNotFoundError: 用户不存在
            AuthenticationError: 旧密码错误
        """
        try:
            user = db.query(User).filter(
                User.id == user_id,
                User.is_active == True
            ).first()
            
            if not user:
                raise ResourceNotFoundError("用户不存在")
            
            # 验证旧密码
            if not self.security_manager.password_manager.verify_password(
                password_data.old_password, user.password_hash
            ):
                raise AuthenticationError("旧密码错误")
            
            # 加密新密码
            new_password_hash = self.security_manager.password_manager.hash_password(
                password_data.new_password
            )
            
            user.password_hash = new_password_hash
            user.updated_at = datetime.now()
            db.commit()
            
            # 记录审计日志
            await self._log_audit(
                db=db,
                action="password_change",
                resource_type="user",
                resource_id=str(user.id),
                user_id=user.id
            )
            
            self.logger.info(
                f"用户密码修改成功",
                extra={"user_id": str(user.id)}
            )
            
            return True
            
        except (ResourceNotFoundError, AuthenticationError):
            raise
        except Exception as e:
            db.rollback()
            self.logger.error(
                f"密码修改失败: {str(e)}",
                extra={
                    "user_id": str(user_id),
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="密码修改失败"
            )
    
    async def deactivate_user(
        self,
        user_id: uuid.UUID,
        db: Session,
        current_user_id: uuid.UUID
    ) -> bool:
        """
        停用用户账户
        
        Args:
            user_id: 用户ID
            db: 数据库会话
            current_user_id: 当前用户ID
            
        Returns:
            bool: 是否成功
            
        Raises:
            ResourceNotFoundError: 用户不存在
            AuthorizationError: 无权限操作
        """
        try:
            user = db.query(User).filter(User.id == user_id).first()
            
            if not user:
                raise ResourceNotFoundError("用户不存在")
            
            # 权限检查：只有管理员可以停用用户
            current_user = db.query(User).filter(User.id == current_user_id).first()
            if not current_user or current_user.role != UserRole.ADMIN:
                raise AuthorizationError("无权限操作")
            
            user.is_active = False
            user.updated_at = datetime.now()
            db.commit()
            
            # 记录审计日志
            await self._log_audit(
                db=db,
                action="user_deactivate",
                resource_type="user",
                resource_id=str(user.id),
                user_id=current_user_id
            )
            
            self.logger.info(
                f"用户账户已停用",
                extra={
                    "user_id": str(user.id),
                    "deactivated_by": str(current_user_id)
                }
            )
            
            return True
            
        except (ResourceNotFoundError, AuthorizationError):
            raise
        except Exception as e:
            db.rollback()
            self.logger.error(
                f"用户停用失败: {str(e)}",
                extra={
                    "user_id": str(user_id),
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="用户停用失败"
            )
    
    async def get_user_stats(
        self,
        user_id: uuid.UUID,
        db: Session
    ) -> UserStats:
        """
        获取用户统计信息
        
        Args:
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            UserStats: 用户统计数据
        """
        try:
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                raise ResourceNotFoundError("用户不存在")
            
            # 计算本月开始时间
            now = datetime.now()
            month_start = datetime(now.year, now.month, 1)
            
            # 查询统计数据
            from ..models.database import Document, Conversation, Message, Knowledge
            
            # 基础统计
            document_count = db.query(Document).filter(Document.owner_id == user_id).count()
            conversation_count = db.query(Conversation).filter(Conversation.user_id == user_id).count()
            knowledge_base_count = db.query(Knowledge).filter(Knowledge.owner_id == user_id).count()
            
            # 消息统计
            message_count = db.query(Message).join(Conversation).filter(
                Conversation.user_id == user_id
            ).count()
            
            # 令牌统计
            total_tokens_result = db.query(func.sum(Conversation.total_tokens)).filter(
                Conversation.user_id == user_id
            ).scalar()
            total_tokens_used = total_tokens_result or 0
            
            # 存储统计
            storage_result = db.query(func.sum(Document.file_size)).filter(
                Document.owner_id == user_id
            ).scalar()
            total_storage_used = storage_result or 0
            
            # 本月统计
            monthly_documents = db.query(Document).filter(
                Document.owner_id == user_id,
                Document.created_at >= month_start
            ).count()
            
            monthly_conversations = db.query(Conversation).filter(
                Conversation.user_id == user_id,
                Conversation.created_at >= month_start
            ).count()
            
            monthly_messages = db.query(Message).join(Conversation).filter(
                Conversation.user_id == user_id,
                Message.created_at >= month_start
            ).count()
            
            monthly_tokens_result = db.query(func.sum(Conversation.total_tokens)).filter(
                Conversation.user_id == user_id,
                Conversation.created_at >= month_start
            ).scalar()
            monthly_tokens = monthly_tokens_result or 0
            
            return UserStats(
                document_count=document_count,
                conversation_count=conversation_count,
                message_count=message_count,
                knowledge_base_count=knowledge_base_count,
                total_tokens_used=total_tokens_used,
                total_storage_used=total_storage_used,
                monthly_documents=monthly_documents,
                monthly_conversations=monthly_conversations,
                monthly_messages=monthly_messages,
                monthly_tokens=monthly_tokens
            )
            
        except ResourceNotFoundError:
            raise
        except Exception as e:
            self.logger.error(
                f"获取用户统计失败: {str(e)}",
                extra={
                    "user_id": str(user_id),
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="获取用户统计失败"
            )
    
    async def list_users(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 20,
        search: str = None,
        role: UserRole = None,
        is_active: bool = None
    ) -> List[UserResponse]:
        """
        获取用户列表
        
        Args:
            db: 数据库会话
            skip: 跳过数量
            limit: 限制数量
            search: 搜索关键词
            role: 用户角色过滤
            is_active: 激活状态过滤
            
        Returns:
            List[UserResponse]: 用户列表
        """
        try:
            query = db.query(User)
            
            # 搜索过滤
            if search:
                search_pattern = f"%{search}%"
                query = query.filter(
                    or_(
                        User.username.ilike(search_pattern),
                        User.email.ilike(search_pattern),
                        User.full_name.ilike(search_pattern)
                    )
                )
            
            # 角色过滤
            if role:
                query = query.filter(User.role == role)
            
            # 激活状态过滤
            if is_active is not None:
                query = query.filter(User.is_active == is_active)
            
            # 排序和分页
            users = query.order_by(desc(User.created_at)).offset(skip).limit(limit).all()
            
            return [UserResponse.from_orm(user) for user in users]
            
        except Exception as e:
            self.logger.error(
                f"获取用户列表失败: {str(e)}",
                extra={"error": str(e)}
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="获取用户列表失败"
            )
    
    async def _log_audit(
        self,
        db: Session,
        action: str,
        resource_type: str,
        resource_id: str = None,
        user_id: uuid.UUID = None,
        user_ip: str = None,
        success: bool = True,
        error_message: str = None,
        details: Dict[str, Any] = None,
        old_values: Dict[str, Any] = None,
        new_values: Dict[str, Any] = None
    ):
        """
        记录审计日志
        
        Args:
            db: 数据库会话
            action: 操作类型
            resource_type: 资源类型
            resource_id: 资源ID
            user_id: 用户ID
            user_ip: 用户IP
            success: 是否成功
            error_message: 错误消息
            details: 详细信息
            old_values: 旧值
            new_values: 新值
        """
        try:
            audit_log = AuditLog(
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                user_id=user_id,
                user_ip=user_ip,
                success=success,
                error_message=error_message,
                details=details or {},
                old_values=old_values,
                new_values=new_values
            )
            
            db.add(audit_log)
            db.commit()
            
        except Exception as e:
            self.logger.error(
                f"记录审计日志失败: {str(e)}",
                extra={
                    "action": action,
                    "resource_type": resource_type,
                    "error": str(e)
                }
            )


# 全局用户服务实例
_user_service = None


def get_user_service() -> UserService:
    """
    获取用户服务实例
    
    Returns:
        UserService: 用户服务实例
    """
    global _user_service
    if _user_service is None:
        _user_service = UserService()
    return _user_service


if __name__ == "__main__":
    # 测试代码
    import asyncio
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from ..models.database import Base, create_tables
    
    # 创建测试数据库
    engine = create_engine("sqlite:///:memory:", echo=True)
    create_tables(engine)
    
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    
    # 创建用户服务
    user_service = UserService()
    
    async def test_user_service():
        # 测试用户注册
        user_data = UserCreate(
            username="testuser",
            email="test@example.com",
            full_name="Test User",
            password="TestPass123!",
            confirm_password="TestPass123!"
        )
        
        try:
            user = await user_service.register_user(user_data, session)
            print(f"用户注册成功: {user}")
            
            # 测试用户登录
            login_data = UserLogin(
                username="testuser",
                password="TestPass123!"
            )
            
            token = await user_service.authenticate_user(login_data, session)
            print(f"用户登录成功: {token}")
            
            # 测试获取用户信息
            user_info = await user_service.get_user_by_id(user.id, session)
            print(f"用户信息: {user_info}")
            
            # 测试用户统计
            stats = await user_service.get_user_stats(user.id, session)
            print(f"用户统计: {stats}")
            
        except Exception as e:
            print(f"测试失败: {e}")
        finally:
            session.close()
    
    # 运行测试
    asyncio.run(test_user_service())
    print("用户服务测试完成！")