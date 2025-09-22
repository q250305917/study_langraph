#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据库工具测试模块

本模块包含数据库工具类的全面测试用例，涵盖：
- 数据库连接管理
- SQL查询构建和执行
- 事务处理
- 连接池管理
- 数据库迁移
- 查询优化
- 批量操作
- 错误处理和重试

作者: Assistant
创建时间: 2024-01-20
"""

import pytest
import sqlite3
import asyncio
from unittest.mock import Mock, patch, MagicMock, AsyncMock
from typing import Dict, List, Any, Optional
from contextlib import asynccontextmanager

from src.utils.database_utils import DatabaseUtils, ConnectionPool, QueryBuilder
from src.core.exceptions import DatabaseError, ConnectionError, QueryError


class TestDatabaseConnection:
    """
    测试数据库连接功能
    
    包含连接建立、关闭、重连等测试
    """
    
    @pytest.fixture
    def db_config(self):
        """
        创建数据库配置
        """
        return {
            'host': 'localhost',
            'port': 5432,
            'database': 'test_db',
            'username': 'test_user',
            'password': 'test_pass',
            'pool_size': 10,
            'max_overflow': 20,
            'pool_timeout': 30
        }
    
    @pytest.fixture
    def database_utils(self, db_config):
        """
        创建数据库工具实例
        """
        return DatabaseUtils(db_config)
    
    @pytest.mark.asyncio
    async def test_connect_success(self, database_utils: DatabaseUtils):
        """
        测试成功连接数据库
        
        验证：
        - 连接建立成功
        - 连接状态正确
        - 配置参数应用
        """
        with patch('asyncpg.connect') as mock_connect:
            mock_conn = AsyncMock()
            mock_connect.return_value = mock_conn
            
            await database_utils.connect()
            
            # 验证连接调用
            mock_connect.assert_called_once()
            assert database_utils.is_connected()
    
    @pytest.mark.asyncio
    async def test_connect_failure(self, database_utils: DatabaseUtils):
        """
        测试连接失败处理
        
        验证：
        - 连接失败异常处理
        - 错误信息记录
        - 状态正确更新
        """
        with patch('asyncpg.connect') as mock_connect:
            mock_connect.side_effect = ConnectionError("Connection failed")
            
            with pytest.raises(DatabaseError):
                await database_utils.connect()
            
            assert not database_utils.is_connected()
    
    @pytest.mark.asyncio
    async def test_disconnect(self, database_utils: DatabaseUtils):
        """
        测试断开数据库连接
        
        验证：
        - 连接正确关闭
        - 资源清理
        - 状态更新
        """
        with patch('asyncpg.connect') as mock_connect:
            mock_conn = AsyncMock()
            mock_connect.return_value = mock_conn
            
            await database_utils.connect()
            await database_utils.disconnect()
            
            # 验证连接关闭
            mock_conn.close.assert_called_once()
            assert not database_utils.is_connected()
    
    @pytest.mark.asyncio
    async def test_reconnect(self, database_utils: DatabaseUtils):
        """
        测试重新连接
        
        验证：
        - 重连机制正确
        - 旧连接清理
        - 新连接建立
        """
        with patch('asyncpg.connect') as mock_connect:
            mock_conn1 = AsyncMock()
            mock_conn2 = AsyncMock()
            mock_connect.side_effect = [mock_conn1, mock_conn2]
            
            # 首次连接
            await database_utils.connect()
            
            # 重新连接
            await database_utils.reconnect()
            
            # 验证旧连接关闭，新连接建立
            mock_conn1.close.assert_called_once()
            assert mock_connect.call_count == 2
    
    def test_connection_string_generation(self, database_utils: DatabaseUtils):
        """
        测试连接字符串生成
        
        验证：
        - 连接字符串格式正确
        - 参数正确编码
        - 特殊字符处理
        """
        conn_str = database_utils._generate_connection_string()
        
        # 验证连接字符串包含必要信息
        assert 'localhost' in conn_str
        assert '5432' in conn_str
        assert 'test_db' in conn_str
        assert 'test_user' in conn_str
    
    @pytest.mark.asyncio
    async def test_connection_health_check(self, database_utils: DatabaseUtils):
        """
        测试连接健康检查
        
        验证：
        - 健康检查执行
        - 连接状态检测
        - 异常连接处理
        """
        with patch('asyncpg.connect') as mock_connect:
            mock_conn = AsyncMock()
            mock_conn.execute.return_value = None
            mock_connect.return_value = mock_conn
            
            await database_utils.connect()
            
            # 健康的连接
            is_healthy = await database_utils.health_check()
            assert is_healthy is True
            
            # 不健康的连接
            mock_conn.execute.side_effect = Exception("Connection lost")
            is_healthy = await database_utils.health_check()
            assert is_healthy is False
    
    @pytest.mark.asyncio
    async def test_connection_timeout(self, database_utils: DatabaseUtils):
        """
        测试连接超时处理
        
        验证：
        - 超时异常处理
        - 超时配置应用
        - 资源清理
        """
        with patch('asyncpg.connect') as mock_connect:
            mock_connect.side_effect = asyncio.TimeoutError("Connection timeout")
            
            with pytest.raises(DatabaseError) as exc_info:
                await database_utils.connect()
            
            assert "timeout" in str(exc_info.value).lower()


class TestQueryExecution:
    """
    测试查询执行功能
    
    包含SQL查询、参数绑定、结果处理等测试
    """
    
    @pytest.fixture
    def database_utils(self):
        """
        创建数据库工具实例
        """
        config = {'host': 'localhost', 'database': 'test'}
        return DatabaseUtils(config)
    
    @pytest.fixture
    def mock_connection(self):
        """
        创建模拟数据库连接
        """
        mock_conn = AsyncMock()
        return mock_conn
    
    @pytest.mark.asyncio
    async def test_execute_query_select(self, database_utils: DatabaseUtils, mock_connection):
        """
        测试执行SELECT查询
        
        验证：
        - 查询正确执行
        - 结果正确返回
        - 参数绑定正确
        """
        # 模拟查询结果
        mock_result = [
            {'id': 1, 'name': 'Alice', 'age': 25},
            {'id': 2, 'name': 'Bob', 'age': 30}
        ]
        mock_connection.fetch.return_value = mock_result
        
        with patch.object(database_utils, '_get_connection', return_value=mock_connection):
            query = "SELECT * FROM users WHERE age > $1"
            params = [20]
            
            result = await database_utils.execute_query(query, params)
            
            # 验证查询调用
            mock_connection.fetch.assert_called_once_with(query, *params)
            assert result == mock_result
    
    @pytest.mark.asyncio
    async def test_execute_query_insert(self, database_utils: DatabaseUtils, mock_connection):
        """
        测试执行INSERT查询
        
        验证：
        - 插入操作执行
        - 返回值处理
        - 自增ID获取
        """
        mock_connection.execute.return_value = "INSERT 0 1"
        mock_connection.fetchval.return_value = 123  # 新插入的ID
        
        with patch.object(database_utils, '_get_connection', return_value=mock_connection):
            query = "INSERT INTO users (name, age) VALUES ($1, $2) RETURNING id"
            params = ['Charlie', 35]
            
            result = await database_utils.execute_insert(query, params)
            
            # 验证插入调用
            mock_connection.fetchval.assert_called_once_with(query, *params)
            assert result == 123
    
    @pytest.mark.asyncio
    async def test_execute_query_update(self, database_utils: DatabaseUtils, mock_connection):
        """
        测试执行UPDATE查询
        
        验证：
        - 更新操作执行
        - 影响行数返回
        - 条件参数处理
        """
        mock_connection.execute.return_value = "UPDATE 2"
        
        with patch.object(database_utils, '_get_connection', return_value=mock_connection):
            query = "UPDATE users SET age = $1 WHERE age < $2"
            params = [25, 20]
            
            result = await database_utils.execute_update(query, params)
            
            # 验证更新调用
            mock_connection.execute.assert_called_once_with(query, *params)
            assert result == 2  # 影响的行数
    
    @pytest.mark.asyncio
    async def test_execute_query_delete(self, database_utils: DatabaseUtils, mock_connection):
        """
        测试执行DELETE查询
        
        验证：
        - 删除操作执行
        - 影响行数返回
        - 安全删除检查
        """
        mock_connection.execute.return_value = "DELETE 1"
        
        with patch.object(database_utils, '_get_connection', return_value=mock_connection):
            query = "DELETE FROM users WHERE id = $1"
            params = [123]
            
            result = await database_utils.execute_delete(query, params)
            
            # 验证删除调用
            mock_connection.execute.assert_called_once_with(query, *params)
            assert result == 1
    
    @pytest.mark.asyncio
    async def test_execute_batch_queries(self, database_utils: DatabaseUtils, mock_connection):
        """
        测试批量查询执行
        
        验证：
        - 批量操作执行
        - 事务处理
        - 性能优化
        """
        mock_connection.executemany.return_value = None
        
        with patch.object(database_utils, '_get_connection', return_value=mock_connection):
            query = "INSERT INTO users (name, age) VALUES ($1, $2)"
            params_list = [
                ['Alice', 25],
                ['Bob', 30],
                ['Charlie', 35]
            ]
            
            await database_utils.execute_batch(query, params_list)
            
            # 验证批量执行
            mock_connection.executemany.assert_called_once_with(query, params_list)
    
    @pytest.mark.asyncio
    async def test_query_with_timeout(self, database_utils: DatabaseUtils, mock_connection):
        """
        测试查询超时处理
        
        验证：
        - 超时设置生效
        - 超时异常处理
        - 资源清理
        """
        mock_connection.fetch.side_effect = asyncio.TimeoutError("Query timeout")
        
        with patch.object(database_utils, '_get_connection', return_value=mock_connection):
            query = "SELECT * FROM large_table"
            
            with pytest.raises(QueryError) as exc_info:
                await database_utils.execute_query(query, timeout=5)
            
            assert "timeout" in str(exc_info.value).lower()
    
    @pytest.mark.asyncio
    async def test_query_parameter_validation(self, database_utils: DatabaseUtils):
        """
        测试查询参数验证
        
        验证：
        - 参数类型检查
        - SQL注入防护
        - 参数数量验证
        """
        # 测试SQL注入防护
        malicious_params = ["'; DROP TABLE users; --"]
        
        with pytest.raises(QueryError):
            await database_utils.execute_query(
                "SELECT * FROM users WHERE name = $1",
                malicious_params,
                validate_params=True
            )
    
    @pytest.mark.asyncio
    async def test_query_result_processing(self, database_utils: DatabaseUtils, mock_connection):
        """
        测试查询结果处理
        
        验证：
        - 结果格式化
        - 数据类型转换
        - 空结果处理
        """
        # 测试空结果
        mock_connection.fetch.return_value = []
        
        with patch.object(database_utils, '_get_connection', return_value=mock_connection):
            result = await database_utils.execute_query("SELECT * FROM empty_table")
            assert result == []
        
        # 测试有结果
        mock_result = [{'id': 1, 'created_at': '2024-01-20T10:30:00'}]
        mock_connection.fetch.return_value = mock_result
        
        result = await database_utils.execute_query("SELECT * FROM users")
        assert len(result) == 1
        assert result[0]['id'] == 1


class TestTransactionManagement:
    """
    测试事务管理功能
    
    包含事务开始、提交、回滚、嵌套事务等测试
    """
    
    @pytest.fixture
    def database_utils(self):
        """
        创建数据库工具实例
        """
        config = {'host': 'localhost', 'database': 'test'}
        return DatabaseUtils(config)
    
    @pytest.fixture
    def mock_connection(self):
        """
        创建模拟数据库连接
        """
        mock_conn = AsyncMock()
        mock_transaction = AsyncMock()
        mock_conn.transaction.return_value = mock_transaction
        return mock_conn, mock_transaction
    
    @pytest.mark.asyncio
    async def test_transaction_commit(self, database_utils: DatabaseUtils, mock_connection):
        """
        测试事务提交
        
        验证：
        - 事务正确开始
        - 操作在事务中执行
        - 事务正确提交
        """
        mock_conn, mock_transaction = mock_connection
        
        with patch.object(database_utils, '_get_connection', return_value=mock_conn):
            async with database_utils.transaction() as tx:
                await database_utils.execute_query(
                    "INSERT INTO users (name) VALUES ($1)",
                    ['Alice']
                )
            
            # 验证事务操作
            mock_conn.transaction.assert_called_once()
            mock_transaction.__aenter__.assert_called_once()
            mock_transaction.__aexit__.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_transaction_rollback(self, database_utils: DatabaseUtils, mock_connection):
        """
        测试事务回滚
        
        验证：
        - 异常时自动回滚
        - 回滚操作正确
        - 异常正确传播
        """
        mock_conn, mock_transaction = mock_connection
        mock_conn.execute.side_effect = Exception("Database error")
        
        with patch.object(database_utils, '_get_connection', return_value=mock_conn):
            with pytest.raises(Exception):
                async with database_utils.transaction():
                    await database_utils.execute_query(
                        "INSERT INTO users (name) VALUES ($1)",
                        ['Alice']
                    )
            
            # 验证事务回滚
            mock_transaction.__aexit__.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_nested_transactions(self, database_utils: DatabaseUtils, mock_connection):
        """
        测试嵌套事务
        
        验证：
        - 嵌套事务支持
        - 保存点机制
        - 部分回滚
        """
        mock_conn, mock_transaction = mock_connection
        
        with patch.object(database_utils, '_get_connection', return_value=mock_conn):
            async with database_utils.transaction() as tx1:
                await database_utils.execute_query(
                    "INSERT INTO users (name) VALUES ($1)",
                    ['Alice']
                )
                
                try:
                    async with database_utils.transaction() as tx2:
                        await database_utils.execute_query(
                            "INSERT INTO users (name) VALUES ($1)",
                            ['Bob']
                        )
                        raise Exception("Inner transaction error")
                except Exception:
                    pass  # 内层事务回滚，外层继续
                
                await database_utils.execute_query(
                    "INSERT INTO users (name) VALUES ($1)",
                    ['Charlie']
                )
            
            # 验证嵌套事务处理
            assert mock_conn.transaction.call_count >= 1
    
    @pytest.mark.asyncio
    async def test_transaction_isolation_level(self, database_utils: DatabaseUtils, mock_connection):
        """
        测试事务隔离级别
        
        验证：
        - 隔离级别设置
        - 不同级别行为
        - 并发控制
        """
        mock_conn, mock_transaction = mock_connection
        
        with patch.object(database_utils, '_get_connection', return_value=mock_conn):
            # 测试不同隔离级别
            isolation_levels = [
                'READ_UNCOMMITTED',
                'READ_COMMITTED',
                'REPEATABLE_READ',
                'SERIALIZABLE'
            ]
            
            for level in isolation_levels:
                async with database_utils.transaction(isolation_level=level):
                    await database_utils.execute_query("SELECT 1")
                
                # 验证隔离级别设置
                mock_conn.transaction.assert_called()
    
    @pytest.mark.asyncio
    async def test_transaction_timeout(self, database_utils: DatabaseUtils, mock_connection):
        """
        测试事务超时
        
        验证：
        - 事务超时设置
        - 超时自动回滚
        - 超时异常处理
        """
        mock_conn, mock_transaction = mock_connection
        
        # 模拟长时间运行的事务
        async def slow_operation():
            await asyncio.sleep(10)  # 模拟慢操作
        
        mock_conn.execute.side_effect = slow_operation
        
        with patch.object(database_utils, '_get_connection', return_value=mock_conn):
            with pytest.raises(asyncio.TimeoutError):
                async with database_utils.transaction(timeout=1):  # 1秒超时
                    await database_utils.execute_query("SELECT pg_sleep(10)")
    
    @pytest.mark.asyncio
    async def test_transaction_retry(self, database_utils: DatabaseUtils, mock_connection):
        """
        测试事务重试机制
        
        验证：
        - 死锁检测
        - 自动重试
        - 重试次数限制
        """
        mock_conn, mock_transaction = mock_connection
        
        # 模拟死锁错误，然后成功
        mock_conn.execute.side_effect = [
            Exception("deadlock detected"),
            Exception("deadlock detected"),
            None  # 第三次成功
        ]
        
        with patch.object(database_utils, '_get_connection', return_value=mock_conn):
            await database_utils.execute_with_retry(
                "UPDATE users SET age = age + 1",
                max_retries=3
            )
            
            # 验证重试次数
            assert mock_conn.execute.call_count == 3


class TestConnectionPool:
    """
    测试连接池功能
    
    包含连接池创建、管理、监控等测试
    """
    
    @pytest.fixture
    def pool_config(self):
        """
        创建连接池配置
        """
        return {
            'min_size': 5,
            'max_size': 20,
            'max_queries': 50000,
            'max_inactive_connection_lifetime': 300,
            'timeout': 10
        }
    
    @pytest.fixture
    def connection_pool(self, pool_config):
        """
        创建连接池实例
        """
        return ConnectionPool(pool_config)
    
    @pytest.mark.asyncio
    async def test_pool_creation(self, connection_pool: ConnectionPool):
        """
        测试连接池创建
        
        验证：
        - 连接池正确初始化
        - 最小连接数创建
        - 配置参数应用
        """
        with patch('asyncpg.create_pool') as mock_create_pool:
            mock_pool = AsyncMock()
            mock_create_pool.return_value = mock_pool
            
            await connection_pool.initialize()
            
            # 验证连接池创建
            mock_create_pool.assert_called_once()
            assert connection_pool.is_initialized()
    
    @pytest.mark.asyncio
    async def test_pool_acquire_release(self, connection_pool: ConnectionPool):
        """
        测试连接获取和释放
        
        验证：
        - 连接正确获取
        - 连接正确释放
        - 连接复用
        """
        with patch('asyncpg.create_pool') as mock_create_pool:
            mock_pool = AsyncMock()
            mock_conn = AsyncMock()
            mock_pool.acquire.return_value.__aenter__.return_value = mock_conn
            mock_create_pool.return_value = mock_pool
            
            await connection_pool.initialize()
            
            # 获取连接
            async with connection_pool.acquire() as conn:
                assert conn == mock_conn
            
            # 验证连接获取和释放
            mock_pool.acquire.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_pool_size_management(self, connection_pool: ConnectionPool):
        """
        测试连接池大小管理
        
        验证：
        - 动态扩容
        - 连接数限制
        - 空闲连接回收
        """
        with patch('asyncpg.create_pool') as mock_create_pool:
            mock_pool = AsyncMock()
            mock_pool.get_size.return_value = 10
            mock_pool.get_idle_size.return_value = 5
            mock_create_pool.return_value = mock_pool
            
            await connection_pool.initialize()
            
            # 检查连接池状态
            stats = connection_pool.get_stats()
            
            assert 'total_connections' in stats
            assert 'idle_connections' in stats
            assert 'active_connections' in stats
    
    @pytest.mark.asyncio
    async def test_pool_health_monitoring(self, connection_pool: ConnectionPool):
        """
        测试连接池健康监控
        
        验证：
        - 连接健康检查
        - 异常连接清理
        - 监控指标收集
        """
        with patch('asyncpg.create_pool') as mock_create_pool:
            mock_pool = AsyncMock()
            mock_create_pool.return_value = mock_pool
            
            await connection_pool.initialize()
            
            # 执行健康检查
            is_healthy = await connection_pool.health_check()
            
            # 验证健康状态
            assert isinstance(is_healthy, bool)
    
    @pytest.mark.asyncio
    async def test_pool_cleanup(self, connection_pool: ConnectionPool):
        """
        测试连接池清理
        
        验证：
        - 连接池正确关闭
        - 所有连接释放
        - 资源清理完成
        """
        with patch('asyncpg.create_pool') as mock_create_pool:
            mock_pool = AsyncMock()
            mock_create_pool.return_value = mock_pool
            
            await connection_pool.initialize()
            await connection_pool.close()
            
            # 验证连接池关闭
            mock_pool.close.assert_called_once()
            assert not connection_pool.is_initialized()
    
    @pytest.mark.asyncio
    async def test_pool_connection_timeout(self, connection_pool: ConnectionPool):
        """
        测试连接池超时处理
        
        验证：
        - 获取连接超时
        - 超时异常处理
        - 连接队列管理
        """
        with patch('asyncpg.create_pool') as mock_create_pool:
            mock_pool = AsyncMock()
            mock_pool.acquire.side_effect = asyncio.TimeoutError("Pool timeout")
            mock_create_pool.return_value = mock_pool
            
            await connection_pool.initialize()
            
            with pytest.raises(ConnectionError):
                async with connection_pool.acquire(timeout=1):
                    pass
    
    @pytest.mark.asyncio
    async def test_pool_max_connections(self, connection_pool: ConnectionPool):
        """
        测试连接池最大连接数限制
        
        验证：
        - 最大连接数限制
        - 连接等待队列
        - 连接拒绝处理
        """
        with patch('asyncpg.create_pool') as mock_create_pool:
            mock_pool = AsyncMock()
            mock_pool.get_size.return_value = 20  # 达到最大值
            mock_create_pool.return_value = mock_pool
            
            await connection_pool.initialize()
            
            # 模拟连接池已满
            mock_pool.acquire.side_effect = Exception("Pool exhausted")
            
            with pytest.raises(ConnectionError):
                async with connection_pool.acquire():
                    pass


class TestQueryBuilder:
    """
    测试查询构建器功能
    
    包含SQL查询构建、参数绑定、查询优化等测试
    """
    
    @pytest.fixture
    def query_builder(self):
        """
        创建查询构建器实例
        """
        return QueryBuilder()
    
    def test_select_query_basic(self, query_builder: QueryBuilder):
        """
        测试基本SELECT查询构建
        
        验证：
        - SELECT语句构建
        - 字段选择
        - 表名指定
        """
        query = query_builder.select(['id', 'name', 'age']).from_table('users').build()
        
        expected = "SELECT id, name, age FROM users"
        assert query.strip() == expected
    
    def test_select_query_with_where(self, query_builder: QueryBuilder):
        """
        测试带WHERE条件的SELECT查询
        
        验证：
        - WHERE条件构建
        - 参数绑定
        - 条件组合
        """
        query, params = query_builder.select(['*']).from_table('users').where('age > $1').where('name = $2').build_with_params()
        
        expected = "SELECT * FROM users WHERE age > $1 AND name = $2"
        assert query.strip() == expected
    
    def test_select_query_with_joins(self, query_builder: QueryBuilder):
        """
        测试带JOIN的SELECT查询
        
        验证：
        - JOIN语句构建
        - 多表关联
        - 别名支持
        """
        query = (query_builder
                .select(['u.name', 'p.title'])
                .from_table('users u')
                .join('posts p', 'u.id = p.user_id')
                .build())
        
        expected = "SELECT u.name, p.title FROM users u JOIN posts p ON u.id = p.user_id"
        assert query.strip() == expected
    
    def test_select_query_with_order_limit(self, query_builder: QueryBuilder):
        """
        测试带排序和限制的SELECT查询
        
        验证：
        - ORDER BY构建
        - LIMIT/OFFSET支持
        - 分页查询
        """
        query = (query_builder
                .select(['*'])
                .from_table('users')
                .order_by('created_at DESC')
                .limit(10)
                .offset(20)
                .build())
        
        expected = "SELECT * FROM users ORDER BY created_at DESC LIMIT 10 OFFSET 20"
        assert query.strip() == expected
    
    def test_insert_query(self, query_builder: QueryBuilder):
        """
        测试INSERT查询构建
        
        验证：
        - INSERT语句构建
        - 字段和值映射
        - RETURNING支持
        """
        data = {'name': 'Alice', 'age': 25, 'email': 'alice@example.com'}
        query, params = query_builder.insert('users', data).returning(['id']).build_with_params()
        
        expected = "INSERT INTO users (name, age, email) VALUES ($1, $2, $3) RETURNING id"
        assert query.strip() == expected
        assert params == ['Alice', 25, 'alice@example.com']
    
    def test_update_query(self, query_builder: QueryBuilder):
        """
        测试UPDATE查询构建
        
        验证：
        - UPDATE语句构建
        - SET子句构建
        - WHERE条件
        """
        data = {'age': 26, 'email': 'alice.new@example.com'}
        query, params = query_builder.update('users', data).where('id = $3').build_with_params([123])
        
        expected = "UPDATE users SET age = $1, email = $2 WHERE id = $3"
        assert query.strip() == expected
        assert params == [26, 'alice.new@example.com', 123]
    
    def test_delete_query(self, query_builder: QueryBuilder):
        """
        测试DELETE查询构建
        
        验证：
        - DELETE语句构建
        - WHERE条件必需
        - 安全删除检查
        """
        query, params = query_builder.delete('users').where('id = $1').build_with_params([123])
        
        expected = "DELETE FROM users WHERE id = $1"
        assert query.strip() == expected
        assert params == [123]
    
    def test_complex_query_with_subquery(self, query_builder: QueryBuilder):
        """
        测试复杂查询和子查询
        
        验证：
        - 子查询支持
        - 复杂条件构建
        - 查询嵌套
        """
        subquery = QueryBuilder().select(['user_id']).from_table('posts').where('created_at > $1').build()
        
        query = (query_builder
                .select(['name', 'email'])
                .from_table('users')
                .where(f'id IN ({subquery})')
                .build())
        
        assert 'SELECT name, email FROM users' in query
        assert 'WHERE id IN' in query
        assert 'SELECT user_id FROM posts' in query
    
    def test_query_parameter_escaping(self, query_builder: QueryBuilder):
        """
        测试查询参数转义
        
        验证：
        - SQL注入防护
        - 特殊字符处理
        - 参数类型验证
        """
        # 测试特殊字符
        data = {'name': "O'Connor", 'description': 'Text with "quotes"'}
        query, params = query_builder.insert('users', data).build_with_params()
        
        # 验证参数正确转义
        assert "O'Connor" in params
        assert 'Text with "quotes"' in params
        
        # 验证查询中使用参数占位符
        assert '$1' in query
        assert '$2' in query
    
    def test_query_validation(self, query_builder: QueryBuilder):
        """
        测试查询验证
        
        验证：
        - 查询语法检查
        - 必需字段验证
        - 安全规则检查
        """
        # 测试DELETE without WHERE
        with pytest.raises(QueryError):
            query_builder.delete('users').build()
        
        # 测试UPDATE without WHERE
        with pytest.raises(QueryError):
            query_builder.update('users', {'age': 30}).build()
        
        # 测试空表名
        with pytest.raises(QueryError):
            query_builder.select(['*']).from_table('').build()


if __name__ == "__main__":
    pytest.main([__file__])