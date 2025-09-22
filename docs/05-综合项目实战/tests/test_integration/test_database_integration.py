#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据库集成测试模块

本模块包含数据库相关的集成测试，验证数据库操作和数据一致性。

作者: Assistant
创建时间: 2024-01-20
"""

import pytest
import asyncio
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from unittest.mock import Mock, patch
import tempfile
import os
from datetime import datetime, timedelta
from typing import Dict, Any, List

# 导入应用相关模块
from src.core.database import get_db, get_async_db
from src.models.user import User, UserProfile
from src.models.chat import ChatSession, ChatMessage
from src.services.user_service import UserService
from src.services.chat_service import ChatService


class TestDatabaseConnection:
    """数据库连接测试类"""
    
    def setup_method(self):
        """测试方法设置"""
        # 创建临时数据库
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.test_db_url = f"sqlite:///{self.temp_db.name}"
        self.engine = create_engine(self.test_db_url)
        self.SessionLocal = sessionmaker(bind=self.engine)
    
    def teardown_method(self):
        """测试方法清理"""
        self.engine.dispose()
        os.unlink(self.temp_db.name)
    
    def test_database_connection(self):
        """测试数据库连接"""
        with self.engine.connect() as connection:
            result = connection.execute(text("SELECT 1"))
            assert result.scalar() == 1
    
    def test_session_creation(self):
        """测试会话创建"""
        session = self.SessionLocal()
        try:
            # 测试会话是否可用
            result = session.execute(text("SELECT 1"))
            assert result.scalar() == 1
        finally:
            session.close()
    
    def test_transaction_rollback(self):
        """测试事务回滚"""
        session = self.SessionLocal()
        try:
            # 开始事务
            session.begin()
            
            # 执行一些操作
            session.execute(text("CREATE TABLE test_table (id INTEGER)"))
            session.execute(text("INSERT INTO test_table (id) VALUES (1)"))
            
            # 回滚事务
            session.rollback()
            
            # 验证表不存在
            with pytest.raises(Exception):
                session.execute(text("SELECT * FROM test_table"))
        finally:
            session.close()
    
    def test_transaction_commit(self):
        """测试事务提交"""
        session = self.SessionLocal()
        try:
            # 创建表并插入数据
            session.execute(text("CREATE TABLE test_table (id INTEGER)"))
            session.execute(text("INSERT INTO test_table (id) VALUES (1)"))
            session.commit()
            
            # 验证数据存在
            result = session.execute(text("SELECT id FROM test_table"))
            assert result.scalar() == 1
        finally:
            session.close()


class TestUserModelIntegration:
    """用户模型集成测试类"""
    
    def setup_method(self):
        """测试方法设置"""
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.test_db_url = f"sqlite:///{self.temp_db.name}"
        self.engine = create_engine(self.test_db_url)
        self.SessionLocal = sessionmaker(bind=self.engine)
        
        # 创建表
        User.metadata.create_all(self.engine)
    
    def teardown_method(self):
        """测试方法清理"""
        self.engine.dispose()
        os.unlink(self.temp_db.name)
    
    def test_user_creation(self):
        """测试用户创建"""
        session = self.SessionLocal()
        try:
            # 创建用户
            user = User(
                username="testuser",
                email="test@example.com",
                hashed_password="hashed_password"
            )
            session.add(user)
            session.commit()
            
            # 验证用户已创建
            saved_user = session.query(User).filter(User.username == "testuser").first()
            assert saved_user is not None
            assert saved_user.email == "test@example.com"
            assert saved_user.id is not None
        finally:
            session.close()
    
    def test_user_profile_relationship(self):
        """测试用户配置关系"""
        session = self.SessionLocal()
        try:
            # 创建用户
            user = User(
                username="testuser",
                email="test@example.com",
                hashed_password="hashed_password"
            )
            session.add(user)
            session.flush()  # 获取用户ID
            
            # 创建用户配置
            profile = UserProfile(
                user_id=user.id,
                display_name="Test User",
                bio="Test bio",
                preferences={"theme": "dark", "language": "en"}
            )
            session.add(profile)
            session.commit()
            
            # 验证关系
            saved_user = session.query(User).filter(User.username == "testuser").first()
            assert saved_user.profile is not None
            assert saved_user.profile.display_name == "Test User"
            assert saved_user.profile.preferences["theme"] == "dark"
        finally:
            session.close()
    
    def test_user_unique_constraints(self):
        """测试用户唯一约束"""
        session = self.SessionLocal()
        try:
            # 创建第一个用户
            user1 = User(
                username="testuser",
                email="test@example.com",
                hashed_password="hashed_password"
            )
            session.add(user1)
            session.commit()
            
            # 尝试创建重复用户名的用户
            user2 = User(
                username="testuser",
                email="test2@example.com",
                hashed_password="hashed_password"
            )
            session.add(user2)
            
            with pytest.raises(Exception):  # 应该抛出唯一约束异常
                session.commit()
        finally:
            session.rollback()
            session.close()


class TestChatModelIntegration:
    """聊天模型集成测试类"""
    
    def setup_method(self):
        """测试方法设置"""
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.test_db_url = f"sqlite:///{self.temp_db.name}"
        self.engine = create_engine(self.test_db_url)
        self.SessionLocal = sessionmaker(bind=self.engine)
        
        # 创建表
        User.metadata.create_all(self.engine)
        ChatSession.metadata.create_all(self.engine)
        ChatMessage.metadata.create_all(self.engine)
    
    def teardown_method(self):
        """测试方法清理"""
        self.engine.dispose()
        os.unlink(self.temp_db.name)
    
    def test_chat_session_creation(self):
        """测试聊天会话创建"""
        session = self.SessionLocal()
        try:
            # 创建用户
            user = User(
                username="testuser",
                email="test@example.com",
                hashed_password="hashed_password"
            )
            session.add(user)
            session.flush()
            
            # 创建聊天会话
            chat_session = ChatSession(
                user_id=user.id,
                title="Test Chat",
                model="gpt-3.5-turbo"
            )
            session.add(chat_session)
            session.commit()
            
            # 验证会话已创建
            saved_session = session.query(ChatSession).filter(
                ChatSession.title == "Test Chat"
            ).first()
            assert saved_session is not None
            assert saved_session.user_id == user.id
            assert saved_session.model == "gpt-3.5-turbo"
        finally:
            session.close()
    
    def test_chat_message_creation(self):
        """测试聊天消息创建"""
        session = self.SessionLocal()
        try:
            # 创建用户和会话
            user = User(
                username="testuser",
                email="test@example.com",
                hashed_password="hashed_password"
            )
            session.add(user)
            session.flush()
            
            chat_session = ChatSession(
                user_id=user.id,
                title="Test Chat",
                model="gpt-3.5-turbo"
            )
            session.add(chat_session)
            session.flush()
            
            # 创建聊天消息
            message = ChatMessage(
                session_id=chat_session.id,
                role="user",
                content="Hello, how are you?",
                metadata={"timestamp": datetime.utcnow().isoformat()}
            )
            session.add(message)
            session.commit()
            
            # 验证消息已创建
            saved_message = session.query(ChatMessage).filter(
                ChatMessage.content == "Hello, how are you?"
            ).first()
            assert saved_message is not None
            assert saved_message.role == "user"
            assert saved_message.session_id == chat_session.id
        finally:
            session.close()
    
    def test_chat_session_messages_relationship(self):
        """测试聊天会话和消息关系"""
        session = self.SessionLocal()
        try:
            # 创建用户和会话
            user = User(
                username="testuser",
                email="test@example.com",
                hashed_password="hashed_password"
            )
            session.add(user)
            session.flush()
            
            chat_session = ChatSession(
                user_id=user.id,
                title="Test Chat",
                model="gpt-3.5-turbo"
            )
            session.add(chat_session)
            session.flush()
            
            # 创建多条消息
            messages = [
                ChatMessage(
                    session_id=chat_session.id,
                    role="user",
                    content="Hello"
                ),
                ChatMessage(
                    session_id=chat_session.id,
                    role="assistant",
                    content="Hi there!"
                ),
                ChatMessage(
                    session_id=chat_session.id,
                    role="user",
                    content="How are you?"
                )
            ]
            for message in messages:
                session.add(message)
            session.commit()
            
            # 验证关系
            saved_session = session.query(ChatSession).filter(
                ChatSession.title == "Test Chat"
            ).first()
            assert len(saved_session.messages) == 3
            assert saved_session.messages[0].role == "user"
            assert saved_session.messages[1].role == "assistant"
            assert saved_session.messages[2].role == "user"
        finally:
            session.close()


class TestServiceIntegration:
    """服务集成测试类"""
    
    def setup_method(self):
        """测试方法设置"""
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.test_db_url = f"sqlite:///{self.temp_db.name}"
        self.engine = create_engine(self.test_db_url)
        self.SessionLocal = sessionmaker(bind=self.engine)
        
        # 创建表
        User.metadata.create_all(self.engine)
        ChatSession.metadata.create_all(self.engine)
        ChatMessage.metadata.create_all(self.engine)
        
        # 初始化服务
        self.user_service = UserService()
        self.chat_service = ChatService()
    
    def teardown_method(self):
        """测试方法清理"""
        self.engine.dispose()
        os.unlink(self.temp_db.name)
    
    def test_user_service_integration(self):
        """测试用户服务集成"""
        session = self.SessionLocal()
        try:
            # 使用服务创建用户
            user_data = {
                "username": "testuser",
                "email": "test@example.com",
                "password": "testpassword"
            }
            
            with patch.object(self.user_service, 'get_db_session', return_value=session):
                user = self.user_service.create_user(user_data)
                assert user.username == "testuser"
                assert user.email == "test@example.com"
                
                # 验证用户已保存到数据库
                saved_user = session.query(User).filter(User.id == user.id).first()
                assert saved_user is not None
        finally:
            session.close()
    
    def test_chat_service_integration(self):
        """测试聊天服务集成"""
        session = self.SessionLocal()
        try:
            # 创建用户
            user = User(
                username="testuser",
                email="test@example.com",
                hashed_password="hashed_password"
            )
            session.add(user)
            session.flush()
            
            # 使用服务创建聊天会话
            session_data = {
                "title": "Test Chat",
                "model": "gpt-3.5-turbo"
            }
            
            with patch.object(self.chat_service, 'get_db_session', return_value=session):
                chat_session = self.chat_service.create_session(user.id, session_data)
                assert chat_session.title == "Test Chat"
                assert chat_session.user_id == user.id
                
                # 添加消息
                message_data = {
                    "role": "user",
                    "content": "Hello!"
                }
                message = self.chat_service.add_message(chat_session.id, message_data)
                assert message.content == "Hello!"
                assert message.session_id == chat_session.id
        finally:
            session.close()


class TestAsyncDatabaseIntegration:
    """异步数据库集成测试类"""
    
    def setup_method(self):
        """测试方法设置"""
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.test_db_url = f"sqlite+aiosqlite:///{self.temp_db.name}"
        self.async_engine = create_async_engine(self.test_db_url)
    
    def teardown_method(self):
        """测试方法清理"""
        asyncio.run(self.async_engine.dispose())
        os.unlink(self.temp_db.name)
    
    async def test_async_database_connection(self):
        """测试异步数据库连接"""
        async with self.async_engine.begin() as conn:
            result = await conn.execute(text("SELECT 1"))
            assert result.scalar() == 1
    
    async def test_async_session_operations(self):
        """测试异步会话操作"""
        # 创建表
        async with self.async_engine.begin() as conn:
            await conn.run_sync(User.metadata.create_all)
        
        # 异步会话操作
        async with AsyncSession(self.async_engine) as session:
            # 创建用户
            user = User(
                username="asyncuser",
                email="async@example.com",
                hashed_password="hashed_password"
            )
            session.add(user)
            await session.commit()
            
            # 查询用户
            result = await session.execute(
                text("SELECT username FROM users WHERE username = :username"),
                {"username": "asyncuser"}
            )
            username = result.scalar()
            assert username == "asyncuser"
    
    async def test_concurrent_database_operations(self):
        """测试并发数据库操作"""
        # 创建表
        async with self.async_engine.begin() as conn:
            await conn.run_sync(User.metadata.create_all)
        
        async def create_user(username: str):
            async with AsyncSession(self.async_engine) as session:
                user = User(
                    username=username,
                    email=f"{username}@example.com",
                    hashed_password="hashed_password"
                )
                session.add(user)
                await session.commit()
                return user.id
        
        # 并发创建多个用户
        tasks = [create_user(f"user{i}") for i in range(5)]
        user_ids = await asyncio.gather(*tasks)
        
        # 验证所有用户都已创建
        assert len(user_ids) == 5
        assert all(user_id is not None for user_id in user_ids)
        
        # 验证数据库中的用户数量
        async with AsyncSession(self.async_engine) as session:
            result = await session.execute(text("SELECT COUNT(*) FROM users"))
            count = result.scalar()
            assert count == 5


if __name__ == "__main__":
    pytest.main([__file__])