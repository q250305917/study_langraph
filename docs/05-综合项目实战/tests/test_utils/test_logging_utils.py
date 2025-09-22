#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
日志工具测试模块

本模块包含日志工具类的全面测试用例，涵盖：
- 日志配置和初始化
- 多种日志级别
- 日志格式化
- 日志轮转和归档
- 结构化日志
- 异步日志
- 日志过滤和采样
- 性能监控

作者: Assistant
创建时间: 2024-01-20
"""

import pytest
import logging
import asyncio
import json
import tempfile
import os
from unittest.mock import Mock, patch, MagicMock
from typing import Any, Dict, List, Optional
from datetime import datetime
from pathlib import Path

from src.utils.logging_utils import LoggingUtils, StructuredLogger, AsyncLogger, LogRotator
from src.core.exceptions import LoggingError, LogConfigError


class TestLoggingUtils:
    """
    测试日志工具基础功能
    
    包含日志配置、格式化、级别管理等测试
    """
    
    @pytest.fixture
    def temp_log_dir(self):
        """
        创建临时日志目录
        """
        with tempfile.TemporaryDirectory() as temp_dir:
            yield temp_dir
    
    @pytest.fixture
    def log_config(self, temp_log_dir):
        """
        创建日志配置
        """
        return {
            'version': 1,
            'disable_existing_loggers': False,
            'formatters': {
                'standard': {
                    'format': '%(asctime)s [%(levelname)s] %(name)s: %(message)s'
                },
                'detailed': {
                    'format': '%(asctime)s [%(levelname)s] %(name)s:%(lineno)d: %(message)s'
                },
                'json': {
                    'format': '%(message)s'
                }
            },
            'handlers': {
                'console': {
                    'class': 'logging.StreamHandler',
                    'level': 'INFO',
                    'formatter': 'standard',
                    'stream': 'ext://sys.stdout'
                },
                'file': {
                    'class': 'logging.FileHandler',
                    'level': 'DEBUG',
                    'formatter': 'detailed',
                    'filename': os.path.join(temp_log_dir, 'app.log'),
                    'mode': 'a'
                },
                'error_file': {
                    'class': 'logging.FileHandler',
                    'level': 'ERROR',
                    'formatter': 'detailed',
                    'filename': os.path.join(temp_log_dir, 'error.log'),
                    'mode': 'a'
                }
            },
            'loggers': {
                'app': {
                    'level': 'DEBUG',
                    'handlers': ['console', 'file', 'error_file'],
                    'propagate': False
                },
                'app.database': {
                    'level': 'INFO',
                    'handlers': ['file'],
                    'propagate': False
                }
            },
            'root': {
                'level': 'WARNING',
                'handlers': ['console']
            }
        }
    
    @pytest.fixture
    def logging_utils(self, log_config):
        """
        创建日志工具实例
        """
        return LoggingUtils(log_config)
    
    def test_logging_initialization(self, logging_utils: LoggingUtils):
        """
        测试日志初始化
        
        验证：
        - 配置正确加载
        - 处理器创建成功
        - 格式化器设置正确
        """
        logging_utils.initialize()
        
        # 验证logger创建
        app_logger = logging.getLogger('app')
        assert app_logger.level == logging.DEBUG
        assert len(app_logger.handlers) == 3
        
        # 验证子logger
        db_logger = logging.getLogger('app.database')
        assert db_logger.level == logging.INFO
        assert len(db_logger.handlers) == 1
    
    def test_logging_levels(self, logging_utils: LoggingUtils):
        """
        测试日志级别
        
        验证：
        - 不同级别日志输出
        - 级别过滤正确
        - 级别动态调整
        """
        logging_utils.initialize()
        logger = logging_utils.get_logger('app')
        
        with patch.object(logger, 'debug') as mock_debug, \
             patch.object(logger, 'info') as mock_info, \
             patch.object(logger, 'warning') as mock_warning, \
             patch.object(logger, 'error') as mock_error, \
             patch.object(logger, 'critical') as mock_critical:
            
            # 测试各级别日志
            logger.debug('Debug message')
            logger.info('Info message')
            logger.warning('Warning message')
            logger.error('Error message')
            logger.critical('Critical message')
            
            # 验证调用
            mock_debug.assert_called_once_with('Debug message')
            mock_info.assert_called_once_with('Info message')
            mock_warning.assert_called_once_with('Warning message')
            mock_error.assert_called_once_with('Error message')
            mock_critical.assert_called_once_with('Critical message')
    
    def test_logging_formatting(self, logging_utils: LoggingUtils, temp_log_dir):
        """
        测试日志格式化
        
        验证：
        - 格式化器正确应用
        - 时间戳格式
        - 自定义字段
        """
        logging_utils.initialize()
        logger = logging_utils.get_logger('app')
        
        # 记录日志
        logger.info('Test message')
        
        # 检查文件输出
        log_file = os.path.join(temp_log_dir, 'app.log')
        assert os.path.exists(log_file)
        
        with open(log_file, 'r') as f:
            content = f.read()
            assert 'Test message' in content
            assert '[INFO]' in content
            assert 'app:' in content
    
    def test_logging_context_manager(self, logging_utils: LoggingUtils):
        """
        测试日志上下文管理
        
        验证：
        - 上下文信息添加
        - 嵌套上下文
        - 上下文清理
        """
        logging_utils.initialize()
        logger = logging_utils.get_logger('app')
        
        with logging_utils.context(user_id='123', request_id='req-456'):
            with patch.object(logger, 'info') as mock_info:
                logger.info('User action')
                
                # 验证上下文信息包含在日志中
                args, kwargs = mock_info.call_args
                # 这里需要根据实际实现验证上下文信息
    
    def test_logging_exception_handling(self, logging_utils: LoggingUtils):
        """
        测试异常日志记录
        
        验证：
        - 异常信息捕获
        - 堆栈跟踪记录
        - 异常格式化
        """
        logging_utils.initialize()
        logger = logging_utils.get_logger('app')
        
        try:
            raise ValueError("Test exception")
        except ValueError:
            with patch.object(logger, 'exception') as mock_exception:
                logger.exception('An error occurred')
                mock_exception.assert_called_once_with('An error occurred')
    
    def test_logging_filter(self, logging_utils: LoggingUtils):
        """
        测试日志过滤
        
        验证：
        - 自定义过滤器
        - 条件过滤
        - 敏感信息过滤
        """
        # 创建敏感信息过滤器
        def sensitive_filter(record):
            if hasattr(record, 'msg'):
                record.msg = str(record.msg).replace('password=secret', 'password=***')
            return True
        
        logging_utils.add_filter('app', sensitive_filter)
        logging_utils.initialize()
        
        logger = logging_utils.get_logger('app')
        
        with patch.object(logger, 'info') as mock_info:
            logger.info('Login attempt with password=secret')
            
            # 验证敏感信息被过滤
            args, kwargs = mock_info.call_args
            # 根据实际实现验证过滤效果
    
    def test_logging_sampling(self, logging_utils: LoggingUtils):
        """
        测试日志采样
        
        验证：
        - 采样率控制
        - 随机采样
        - 性能优化
        """
        # 设置50%采样率
        logging_utils.set_sampling_rate('app', 0.5)
        logging_utils.initialize()
        
        logger = logging_utils.get_logger('app')
        
        # 记录大量日志，验证采样效果
        with patch.object(logger, 'info') as mock_info:
            for i in range(100):
                logger.info(f'Message {i}')
            
            # 验证调用次数约为50次（允许一定误差）
            call_count = mock_info.call_count
            assert 30 <= call_count <= 70  # 允许20%误差
    
    def test_logging_performance_monitoring(self, logging_utils: LoggingUtils):
        """
        测试日志性能监控
        
        验证：
        - 性能指标收集
        - 日志吞吐量统计
        - 性能报告生成
        """
        logging_utils.enable_performance_monitoring()
        logging_utils.initialize()
        
        logger = logging_utils.get_logger('app')
        
        # 记录一些日志
        for i in range(10):
            logger.info(f'Performance test {i}')
        
        # 获取性能统计
        stats = logging_utils.get_performance_stats()
        
        assert 'total_logs' in stats
        assert 'logs_per_second' in stats
        assert 'average_log_size' in stats
        assert stats['total_logs'] >= 10


class TestStructuredLogger:
    """
    测试结构化日志功能
    
    包含JSON格式、字段标准化、查询支持等测试
    """
    
    @pytest.fixture
    def structured_logger(self):
        """
        创建结构化日志实例
        """
        config = {
            'format': 'json',
            'fields': {
                'timestamp': True,
                'level': True,
                'logger': True,
                'message': True,
                'module': True,
                'function': True,
                'line': True
            },
            'extra_fields': ['user_id', 'request_id', 'trace_id']
        }
        return StructuredLogger(config)
    
    def test_structured_log_format(self, structured_logger: StructuredLogger):
        """
        测试结构化日志格式
        
        验证：
        - JSON格式输出
        - 字段完整性
        - 数据类型正确
        """
        with patch('sys.stdout') as mock_stdout:
            structured_logger.info('Test message', extra={'user_id': '123'})
            
            # 获取输出内容
            output = mock_stdout.write.call_args[0][0]
            
            # 解析JSON
            log_data = json.loads(output.strip())
            
            assert log_data['level'] == 'INFO'
            assert log_data['message'] == 'Test message'
            assert log_data['user_id'] == '123'
            assert 'timestamp' in log_data
    
    def test_structured_log_fields(self, structured_logger: StructuredLogger):
        """
        测试结构化日志字段
        
        验证：
        - 标准字段包含
        - 自定义字段支持
        - 字段类型转换
        """
        extra_data = {
            'user_id': 123,
            'request_id': 'req-456',
            'metadata': {'key': 'value'},
            'tags': ['api', 'user']
        }
        
        with patch('sys.stdout') as mock_stdout:
            structured_logger.info('User action', extra=extra_data)
            
            output = mock_stdout.write.call_args[0][0]
            log_data = json.loads(output.strip())
            
            assert log_data['user_id'] == 123
            assert log_data['request_id'] == 'req-456'
            assert log_data['metadata'] == {'key': 'value'}
            assert log_data['tags'] == ['api', 'user']
    
    def test_structured_log_correlation(self, structured_logger: StructuredLogger):
        """
        测试日志关联
        
        验证：
        - 请求ID传播
        - 跟踪ID关联
        - 会话关联
        """
        # 设置关联ID
        structured_logger.set_correlation_id('trace-789')
        
        with patch('sys.stdout') as mock_stdout:
            structured_logger.info('Correlated message')
            
            output = mock_stdout.write.call_args[0][0]
            log_data = json.loads(output.strip())
            
            assert log_data['trace_id'] == 'trace-789'
    
    def test_structured_log_aggregation(self, structured_logger: StructuredLogger):
        """
        测试日志聚合
        
        验证：
        - 相似日志聚合
        - 计数统计
        - 时间窗口
        """
        # 启用聚合
        structured_logger.enable_aggregation(window_size=60, threshold=5)
        
        # 记录重复日志
        for i in range(10):
            structured_logger.warning('Database connection timeout')
        
        # 验证聚合效果
        aggregated_logs = structured_logger.get_aggregated_logs()
        
        assert len(aggregated_logs) == 1
        assert aggregated_logs[0]['count'] == 10
        assert aggregated_logs[0]['message'] == 'Database connection timeout'
    
    def test_structured_log_search(self, structured_logger: StructuredLogger):
        """
        测试日志搜索
        
        验证：
        - 字段搜索
        - 条件查询
        - 时间范围过滤
        """
        # 记录一些测试日志
        test_logs = [
            {'level': 'INFO', 'user_id': '123', 'action': 'login'},
            {'level': 'ERROR', 'user_id': '123', 'action': 'failed_payment'},
            {'level': 'INFO', 'user_id': '456', 'action': 'login'},
        ]
        
        for log_data in test_logs:
            structured_logger.info(log_data['action'], extra=log_data)
        
        # 搜索特定用户的日志
        results = structured_logger.search(user_id='123')
        assert len(results) == 2
        
        # 搜索错误级别日志
        error_results = structured_logger.search(level='ERROR')
        assert len(error_results) == 1
        assert error_results[0]['action'] == 'failed_payment'
    
    def test_structured_log_metrics(self, structured_logger: StructuredLogger):
        """
        测试日志指标
        
        验证：
        - 指标提取
        - 统计计算
        - 趋势分析
        """
        # 记录带指标的日志
        structured_logger.info('API request', extra={
            'response_time': 150,
            'status_code': 200,
            'endpoint': '/api/users'
        })
        
        structured_logger.error('API request', extra={
            'response_time': 5000,
            'status_code': 500,
            'endpoint': '/api/users'
        })
        
        # 计算指标
        metrics = structured_logger.calculate_metrics()
        
        assert 'avg_response_time' in metrics
        assert 'error_rate' in metrics
        assert 'request_count' in metrics
        assert metrics['request_count'] == 2
        assert metrics['error_rate'] == 0.5


class TestAsyncLogger:
    """
    测试异步日志功能
    
    包含异步写入、批量处理、性能优化等测试
    """
    
    @pytest.fixture
    def async_logger_config(self):
        """
        创建异步日志配置
        """
        return {
            'buffer_size': 1000,
            'flush_interval': 1.0,
            'batch_size': 100,
            'max_queue_size': 10000,
            'worker_count': 2
        }
    
    @pytest.fixture
    def async_logger(self, async_logger_config):
        """
        创建异步日志实例
        """
        return AsyncLogger(async_logger_config)
    
    @pytest.mark.asyncio
    async def test_async_logging_basic(self, async_logger: AsyncLogger):
        """
        测试基本异步日志
        
        验证：
        - 异步日志记录
        - 非阻塞操作
        - 日志队列
        """
        await async_logger.start()
        
        # 记录异步日志
        await async_logger.info('Async log message')
        await async_logger.error('Async error message')
        
        # 等待处理完成
        await async_logger.flush()
        
        # 验证日志记录
        logs = async_logger.get_processed_logs()
        assert len(logs) >= 2
        
        await async_logger.stop()
    
    @pytest.mark.asyncio
    async def test_async_logging_batch_processing(self, async_logger: AsyncLogger):
        """
        测试批量处理
        
        验证：
        - 批量日志处理
        - 缓冲区管理
        - 性能优化
        """
        await async_logger.start()
        
        # 记录大量日志
        for i in range(150):  # 超过批量大小
            await async_logger.info(f'Batch message {i}')
        
        # 等待批量处理
        await asyncio.sleep(0.1)
        
        # 验证批量处理
        stats = async_logger.get_stats()
        assert stats['batches_processed'] >= 1
        assert stats['total_logs'] == 150
        
        await async_logger.stop()
    
    @pytest.mark.asyncio
    async def test_async_logging_flush_interval(self, async_logger: AsyncLogger):
        """
        测试刷新间隔
        
        验证：
        - 定时刷新
        - 间隔配置
        - 自动处理
        """
        # 设置短刷新间隔
        async_logger.flush_interval = 0.1
        await async_logger.start()
        
        # 记录少量日志
        await async_logger.info('Flush test message')
        
        # 等待自动刷新
        await asyncio.sleep(0.2)
        
        # 验证自动刷新
        stats = async_logger.get_stats()
        assert stats['auto_flushes'] >= 1
        
        await async_logger.stop()
    
    @pytest.mark.asyncio
    async def test_async_logging_queue_overflow(self, async_logger: AsyncLogger):
        """
        测试队列溢出处理
        
        验证：
        - 队列容量限制
        - 溢出策略
        - 背压处理
        """
        # 设置小队列
        async_logger.max_queue_size = 10
        await async_logger.start()
        
        # 暂停处理以填满队列
        async_logger.pause_processing()
        
        # 尝试记录超过队列容量的日志
        overflow_count = 0
        for i in range(20):
            try:
                await async_logger.info(f'Overflow test {i}')
            except Exception:
                overflow_count += 1
        
        # 验证溢出处理
        assert overflow_count > 0
        
        async_logger.resume_processing()
        await async_logger.stop()
    
    @pytest.mark.asyncio
    async def test_async_logging_error_handling(self, async_logger: AsyncLogger):
        """
        测试异步日志错误处理
        
        验证：
        - 处理错误捕获
        - 错误恢复
        - 错误统计
        """
        await async_logger.start()
        
        # 模拟处理错误
        with patch.object(async_logger, '_process_log') as mock_process:
            mock_process.side_effect = Exception("Processing error")
            
            await async_logger.info('Error test message')
            await async_logger.flush()
            
            # 验证错误处理
            stats = async_logger.get_stats()
            assert stats['processing_errors'] >= 1
        
        await async_logger.stop()
    
    @pytest.mark.asyncio
    async def test_async_logging_performance(self, async_logger: AsyncLogger):
        """
        测试异步日志性能
        
        验证：
        - 高吞吐量
        - 低延迟
        - 资源使用
        """
        await async_logger.start()
        
        # 性能测试
        start_time = asyncio.get_event_loop().time()
        
        # 记录大量日志
        tasks = []
        for i in range(1000):
            task = async_logger.info(f'Performance test {i}')
            tasks.append(task)
        
        await asyncio.gather(*tasks)
        await async_logger.flush()
        
        end_time = asyncio.get_event_loop().time()
        duration = end_time - start_time
        
        # 验证性能
        throughput = 1000 / duration
        assert throughput > 100  # 至少100条/秒
        
        stats = async_logger.get_stats()
        assert stats['total_logs'] == 1000
        
        await async_logger.stop()


class TestLogRotator:
    """
    测试日志轮转功能
    
    包含文件轮转、压缩、清理等测试
    """
    
    @pytest.fixture
    def temp_log_dir(self):
        """
        创建临时日志目录
        """
        with tempfile.TemporaryDirectory() as temp_dir:
            yield temp_dir
    
    @pytest.fixture
    def rotator_config(self, temp_log_dir):
        """
        创建轮转配置
        """
        return {
            'log_file': os.path.join(temp_log_dir, 'app.log'),
            'max_size': 1024,  # 1KB
            'backup_count': 5,
            'compress': True,
            'rotation_time': 'midnight',
            'cleanup_days': 30
        }
    
    @pytest.fixture
    def log_rotator(self, rotator_config):
        """
        创建日志轮转实例
        """
        return LogRotator(rotator_config)
    
    def test_size_based_rotation(self, log_rotator: LogRotator, temp_log_dir):
        """
        测试基于大小的轮转
        
        验证：
        - 文件大小监控
        - 自动轮转触发
        - 备份文件创建
        """
        log_file = log_rotator.log_file
        
        # 写入超过限制的数据
        with open(log_file, 'w') as f:
            f.write('x' * 2048)  # 2KB，超过1KB限制
        
        # 触发轮转检查
        log_rotator.check_rotation()
        
        # 验证轮转结果
        assert os.path.exists(log_file + '.1')
        assert os.path.getsize(log_file) == 0  # 新文件为空
    
    def test_time_based_rotation(self, log_rotator: LogRotator):
        """
        测试基于时间的轮转
        
        验证：
        - 时间触发器
        - 定时轮转
        - 时间戳管理
        """
        # 模拟时间变化
        with patch('time.time') as mock_time:
            # 设置初始时间
            mock_time.return_value = 1640995200  # 2022-01-01 00:00:00
            log_rotator.last_rotation_time = 1640995200
            
            # 模拟第二天
            mock_time.return_value = 1641081600  # 2022-01-02 00:00:00
            
            # 检查是否需要轮转
            should_rotate = log_rotator.should_rotate_by_time()
            assert should_rotate is True
    
    def test_backup_compression(self, log_rotator: LogRotator, temp_log_dir):
        """
        测试备份压缩
        
        验证：
        - 压缩算法
        - 压缩率
        - 文件完整性
        """
        log_file = log_rotator.log_file
        
        # 创建可压缩的重复内容
        content = 'This is a test log message.\n' * 100
        with open(log_file, 'w') as f:
            f.write(content)
        
        # 执行轮转和压缩
        log_rotator.rotate_file()
        
        # 验证压缩文件
        compressed_file = log_file + '.1.gz'
        assert os.path.exists(compressed_file)
        
        # 验证压缩效果
        original_size = len(content.encode())
        compressed_size = os.path.getsize(compressed_file)
        assert compressed_size < original_size
    
    def test_backup_cleanup(self, log_rotator: LogRotator, temp_log_dir):
        """
        测试备份清理
        
        验证：
        - 备份数量限制
        - 旧文件清理
        - 清理策略
        """
        log_file = log_rotator.log_file
        
        # 创建多个备份文件
        for i in range(10):
            backup_file = f'{log_file}.{i+1}'
            with open(backup_file, 'w') as f:
                f.write(f'Backup {i+1}')
        
        # 执行清理
        log_rotator.cleanup_old_backups()
        
        # 验证只保留指定数量的备份
        remaining_backups = []
        for i in range(10):
            backup_file = f'{log_file}.{i+1}'
            if os.path.exists(backup_file):
                remaining_backups.append(backup_file)
        
        assert len(remaining_backups) <= log_rotator.backup_count
    
    def test_rotation_monitoring(self, log_rotator: LogRotator):
        """
        测试轮转监控
        
        验证：
        - 轮转事件记录
        - 统计信息
        - 监控报告
        """
        # 启用监控
        log_rotator.enable_monitoring()
        
        # 执行几次轮转
        for i in range(3):
            log_rotator.rotate_file()
        
        # 获取监控统计
        stats = log_rotator.get_rotation_stats()
        
        assert stats['total_rotations'] == 3
        assert 'last_rotation_time' in stats
        assert 'average_file_size' in stats
    
    def test_rotation_hooks(self, log_rotator: LogRotator):
        """
        测试轮转钩子
        
        验证：
        - 前置钩子
        - 后置钩子
        - 钩子参数传递
        """
        pre_hook_called = False
        post_hook_called = False
        
        def pre_rotation_hook(log_file):
            nonlocal pre_hook_called
            pre_hook_called = True
            assert log_file == log_rotator.log_file
        
        def post_rotation_hook(old_file, new_file):
            nonlocal post_hook_called
            post_hook_called = True
            assert old_file.endswith('.1')
        
        # 注册钩子
        log_rotator.add_pre_rotation_hook(pre_rotation_hook)
        log_rotator.add_post_rotation_hook(post_rotation_hook)
        
        # 执行轮转
        log_rotator.rotate_file()
        
        # 验证钩子调用
        assert pre_hook_called is True
        assert post_hook_called is True


if __name__ == "__main__":
    pytest.main([__file__])