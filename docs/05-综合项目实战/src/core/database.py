#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据库管理模块

本模块负责：
1. SQLAlchemy引擎和会话管理
2. 数据库连接池配置
3. 异步数据库操作支持
4. 数据库迁移管理
5. 连接健康检查

Author: Assistant
Date: 2024
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional

import asyncpg
from sqlalchemy import create_engine, event, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool, QueuePool

from .config import get_settings

# 获取配置
settings = get_settings()
logger = logging.getLogger(__name__)

# 创建基础模型类
Base = declarative_base()


class DatabaseManager:
    """
    数据库管理器
    
    负责管理同步和异步数据库连接，提供会话管理和健康检查功能
    """
    
    def __init__(self):
        """初始化数据库管理器"""
        self.sync_engine: Optional[create_engine] = None
        self.async_engine: Optional[AsyncEngine] = None
        self.sync_session_factory: Optional[sessionmaker] = None
        self.async_session_factory: Optional[async_sessionmaker] = None
        self._initialized = False
    
    async def initialize(self) -> None:
        """
        初始化数据库连接
        
        创建同步和异步引擎，配置连接池，设置事件监听器
        """
        if self._initialized:
            return
        
        try:
            # 创建同步引擎
            self.sync_engine = create_engine(
                settings.database.database_url,
                poolclass=QueuePool,
                pool_size=settings.database.db_pool_size,
                max_overflow=settings.database.db_max_overflow,
                pool_timeout=settings.database.db_pool_timeout,
                pool_recycle=settings.database.db_pool_recycle,
                pool_pre_ping=True,
                echo=settings.debug,
                future=True
            )
            
            # 创建异步引擎
            self.async_engine = create_async_engine(
                settings.database.async_database_url,
                poolclass=QueuePool,
                pool_size=settings.database.db_pool_size,
                max_overflow=settings.database.db_max_overflow,
                pool_timeout=settings.database.db_pool_timeout,
                pool_recycle=settings.database.db_pool_recycle,
                pool_pre_ping=True,
                echo=settings.debug,
                future=True
            )
            
            # 创建会话工厂
            self.sync_session_factory = sessionmaker(
                bind=self.sync_engine,
                class_=Session,
                expire_on_commit=False
            )
            
            self.async_session_factory = async_sessionmaker(
                bind=self.async_engine,
                class_=AsyncSession,
                expire_on_commit=False
            )
            
            # 设置事件监听器
            self._setup_event_listeners()
            
            # 测试连接
            await self._test_connections()
            
            self._initialized = True
            logger.info("数据库连接初始化成功")
            
        except Exception as e:
            logger.error(f"数据库初始化失败: {e}")
            raise
    
    def _setup_event_listeners(self) -> None:
        """
        设置数据库事件监听器
        
        监听连接事件，进行连接配置和日志记录
        """
        @event.listens_for(self.sync_engine, "connect")
        def set_sqlite_pragma(dbapi_connection, connection_record):
            """设置SQLite pragma（如果使用SQLite）"""
            if "sqlite" in str(dbapi_connection):
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()
        
        @event.listens_for(self.sync_engine, "checkout")
        def receive_checkout(dbapi_connection, connection_record, connection_proxy):
            """连接检出事件"""
            logger.debug("数据库连接已检出")
        
        @event.listens_for(self.sync_engine, "checkin")
        def receive_checkin(dbapi_connection, connection_record):
            """连接检入事件"""
            logger.debug("数据库连接已检入")
    
    async def _test_connections(self) -> None:
        """
        测试数据库连接
        
        验证同步和异步连接是否正常工作
        """
        # 测试同步连接
        try:
            with self.sync_engine.connect() as conn:
                result = conn.execute(text("SELECT 1"))
                assert result.scalar() == 1
            logger.info("同步数据库连接测试成功")
        except Exception as e:
            logger.error(f"同步数据库连接测试失败: {e}")
            raise
        
        # 测试异步连接
        try:
            async with self.async_engine.connect() as conn:
                result = await conn.execute(text("SELECT 1"))
                assert result.scalar() == 1
            logger.info("异步数据库连接测试成功")
        except Exception as e:
            logger.error(f"异步数据库连接测试失败: {e}")
            raise
    
    @asynccontextmanager
    async def get_async_session(self) -> AsyncGenerator[AsyncSession, None]:
        """
        获取异步数据库会话
        
        使用上下文管理器确保会话正确关闭
        
        Yields:
            AsyncSession: 异步数据库会话
        """
        if not self._initialized:
            await self.initialize()
        
        async with self.async_session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()
    
    @asynccontextmanager
    async def get_sync_session(self) -> AsyncGenerator[Session, None]:
        """
        获取同步数据库会话
        
        使用上下文管理器确保会话正确关闭
        
        Yields:
            Session: 同步数据库会话
        """
        if not self._initialized:
            await self.initialize()
        
        session = self.sync_session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
    
    async def health_check(self) -> dict:
        """
        数据库健康检查
        
        Returns:
            dict: 健康检查结果
        """
        result = {
            "database": "unknown",
            "sync_connection": False,
            "async_connection": False,
            "pool_status": {},
            "error": None
        }
        
        try:
            if not self._initialized:
                await self.initialize()
            
            # 检查同步连接
            try:
                with self.sync_engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                result["sync_connection"] = True
            except Exception as e:
                result["error"] = f"同步连接失败: {str(e)}"
            
            # 检查异步连接
            try:
                async with self.async_engine.connect() as conn:
                    await conn.execute(text("SELECT 1"))
                result["async_connection"] = True
            except Exception as e:
                if not result["error"]:
                    result["error"] = f"异步连接失败: {str(e)}"
            
            # 获取连接池状态
            if self.sync_engine:
                pool = self.sync_engine.pool
                result["pool_status"] = {
                    "size": pool.size(),
                    "checked_in": pool.checkedin(),
                    "checked_out": pool.checkedout(),
                    "overflow": pool.overflow(),
                    "invalid": pool.invalid()
                }
            
            # 设置整体状态
            if result["sync_connection"] and result["async_connection"]:
                result["database"] = "healthy"
            elif result["sync_connection"] or result["async_connection"]:
                result["database"] = "degraded"
            else:
                result["database"] = "unhealthy"
                
        except Exception as e:
            result["database"] = "error"
            result["error"] = str(e)
            logger.error(f"数据库健康检查失败: {e}")
        
        return result
    
    async def create_tables(self) -> None:
        """
        创建数据库表
        
        使用SQLAlchemy元数据创建所有表
        """
        if not self._initialized:
            await self.initialize()
        
        try:
            async with self.async_engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            logger.info("数据库表创建成功")
        except Exception as e:
            logger.error(f"数据库表创建失败: {e}")
            raise
    
    async def drop_tables(self) -> None:
        """
        删除数据库表
        
        警告：此操作将删除所有数据
        """
        if not self._initialized:
            await self.initialize()
        
        try:
            async with self.async_engine.begin() as conn:
                await conn.run_sync(Base.metadata.drop_all)
            logger.warning("数据库表已删除")
        except Exception as e:
            logger.error(f"数据库表删除失败: {e}")
            raise
    
    async def execute_sql(self, sql: str, params: dict = None) -> any:
        """
        执行原生SQL语句
        
        Args:
            sql: SQL语句
            params: 参数字典
            
        Returns:
            查询结果
        """
        if not self._initialized:
            await self.initialize()
        
        try:
            async with self.async_engine.connect() as conn:
                result = await conn.execute(text(sql), params or {})
                return result
        except Exception as e:
            logger.error(f"SQL执行失败: {e}")
            raise
    
    async def get_database_info(self) -> dict:
        """
        获取数据库信息
        
        Returns:
            dict: 数据库信息
        """
        if not self._initialized:
            await self.initialize()
        
        try:
            async with self.async_engine.connect() as conn:
                # 获取数据库版本
                version_result = await conn.execute(text("SELECT version()"))
                version = version_result.scalar()
                
                # 获取数据库大小
                size_result = await conn.execute(
                    text("SELECT pg_size_pretty(pg_database_size(current_database()))")
                )
                size = size_result.scalar()
                
                # 获取连接数
                connections_result = await conn.execute(
                    text("SELECT count(*) FROM pg_stat_activity")
                )
                connections = connections_result.scalar()
                
                return {
                    "version": version,
                    "size": size,
                    "connections": connections,
                    "url": settings.database.database_url.replace(
                        settings.database.postgres_password, "***"
                    )
                }
        except Exception as e:
            logger.error(f"获取数据库信息失败: {e}")
            return {"error": str(e)}
    
    async def cleanup(self) -> None:
        """
        清理数据库连接
        
        关闭所有连接和引擎
        """
        try:
            if self.async_engine:
                await self.async_engine.dispose()
                logger.info("异步数据库引擎已关闭")
            
            if self.sync_engine:
                self.sync_engine.dispose()
                logger.info("同步数据库引擎已关闭")
            
            self._initialized = False
            
        except Exception as e:
            logger.error(f"数据库清理失败: {e}")


# 全局数据库管理器实例
db_manager = DatabaseManager()


# 依赖注入函数
async def get_async_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI依赖注入：获取异步数据库会话
    
    Yields:
        AsyncSession: 异步数据库会话
    """
    async with db_manager.get_async_session() as session:
        yield session


async def get_sync_db() -> AsyncGenerator[Session, None]:
    """
    FastAPI依赖注入：获取同步数据库会话
    
    Yields:
        Session: 同步数据库会话
    """
    async with db_manager.get_sync_session() as session:
        yield session


# 数据库工具函数
async def init_db() -> None:
    """
    初始化数据库
    
    创建所有表和初始数据
    """
    await db_manager.initialize()
    await db_manager.create_tables()
    logger.info("数据库初始化完成")


async def reset_db() -> None:
    """
    重置数据库
    
    警告：此操作将删除所有数据
    """
    await db_manager.initialize()
    await db_manager.drop_tables()
    await db_manager.create_tables()
    logger.warning("数据库已重置")


# 数据库迁移支持
class DatabaseMigration:
    """
    数据库迁移管理器
    
    提供数据库版本管理和迁移功能
    """
    
    def __init__(self, db_manager: DatabaseManager):
        """初始化迁移管理器"""
        self.db_manager = db_manager
    
    async def get_current_version(self) -> str:
        """
        获取当前数据库版本
        
        Returns:
            str: 数据库版本
        """
        try:
            result = await self.db_manager.execute_sql(
                "SELECT version FROM schema_version ORDER BY id DESC LIMIT 1"
            )
            return result.scalar() or "0.0.0"
        except Exception:
            return "0.0.0"
    
    async def apply_migration(self, version: str, sql: str) -> None:
        """
        应用数据库迁移
        
        Args:
            version: 目标版本
            sql: 迁移SQL语句
        """
        try:
            async with self.db_manager.get_async_session() as session:
                # 执行迁移SQL
                await session.execute(text(sql))
                
                # 更新版本记录
                await session.execute(
                    text("INSERT INTO schema_version (version, applied_at) VALUES (:version, NOW())"),
                    {"version": version}
                )
                
                await session.commit()
                logger.info(f"数据库迁移到版本 {version} 成功")
                
        except Exception as e:
            logger.error(f"数据库迁移失败: {e}")
            raise