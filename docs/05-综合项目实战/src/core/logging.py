#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
日志记录模块

本模块提供统一的日志记录功能：
1. 结构化日志记录
2. 多种日志处理器
3. 日志格式化
4. 日志轮转和归档
5. 性能监控日志

Author: Assistant
Date: 2024
"""

import json
import logging
import logging.handlers
import sys
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Union

from pythonjsonlogger import jsonlogger

from .config import get_settings
from .exceptions import CustomException


class StructuredFormatter(jsonlogger.JsonFormatter):
    """
    结构化日志格式化器
    
    将日志记录格式化为JSON格式，便于日志分析和处理
    """
    
    def __init__(self, *args, **kwargs):
        """
        初始化格式化器
        """
        super().__init__(*args, **kwargs)
        self.hostname = self._get_hostname()
        self.service_name = get_settings().app.name
    
    def _get_hostname(self) -> str:
        """
        获取主机名
        
        Returns:
            str: 主机名
        """
        import socket
        try:
            return socket.gethostname()
        except Exception:
            return "unknown"
    
    def add_fields(self, log_record: Dict[str, Any], record: logging.LogRecord, message_dict: Dict[str, Any]):
        """
        添加自定义字段到日志记录
        
        Args:
            log_record: 日志记录字典
            record: 原始日志记录
            message_dict: 消息字典
        """
        super().add_fields(log_record, record, message_dict)
        
        # 添加基础字段
        log_record['timestamp'] = datetime.utcnow().isoformat() + 'Z'
        log_record['hostname'] = self.hostname
        log_record['service'] = self.service_name
        log_record['level'] = record.levelname
        log_record['logger'] = record.name
        log_record['thread'] = record.thread
        log_record['process'] = record.process
        
        # 添加文件和行号信息
        if record.pathname:
            log_record['file'] = {
                'path': record.pathname,
                'name': record.filename,
                'line': record.lineno,
                'function': record.funcName
            }
        
        # 处理异常信息
        if record.exc_info:
            log_record['exception'] = {
                'type': record.exc_info[0].__name__,
                'message': str(record.exc_info[1]),
                'traceback': traceback.format_exception(*record.exc_info)
            }
        
        # 处理自定义异常
        if hasattr(record, 'custom_exception') and isinstance(record.custom_exception, CustomException):
            exc = record.custom_exception
            log_record['custom_exception'] = {
                'error_code': exc.error_code,
                'status_code': exc.status_code,
                'context': exc.context
            }
        
        # 添加请求ID（如果存在）
        if hasattr(record, 'request_id'):
            log_record['request_id'] = record.request_id
        
        # 添加用户ID（如果存在）
        if hasattr(record, 'user_id'):
            log_record['user_id'] = record.user_id
        
        # 添加性能指标（如果存在）
        if hasattr(record, 'performance'):
            log_record['performance'] = record.performance
        
        # 添加业务标签（如果存在）
        if hasattr(record, 'tags'):
            log_record['tags'] = record.tags


class ColoredFormatter(logging.Formatter):
    """
    彩色日志格式化器
    
    为控制台输出添加颜色，提高可读性
    """
    
    # 颜色代码
    COLORS = {
        'DEBUG': '\033[36m',      # 青色
        'INFO': '\033[32m',       # 绿色
        'WARNING': '\033[33m',    # 黄色
        'ERROR': '\033[31m',      # 红色
        'CRITICAL': '\033[35m',   # 紫色
        'RESET': '\033[0m'        # 重置
    }
    
    def __init__(self, fmt: str = None):
        """
        初始化彩色格式化器
        
        Args:
            fmt: 日志格式字符串
        """
        if fmt is None:
            fmt = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        super().__init__(fmt)
    
    def format(self, record: logging.LogRecord) -> str:
        """
        格式化日志记录
        
        Args:
            record: 日志记录
            
        Returns:
            str: 格式化后的日志字符串
        """
        # 获取颜色
        color = self.COLORS.get(record.levelname, self.COLORS['RESET'])
        reset = self.COLORS['RESET']
        
        # 添加颜色
        record.levelname = f"{color}{record.levelname}{reset}"
        
        return super().format(record)


class LoggerManager:
    """
    日志管理器
    
    统一管理应用程序的日志配置和记录器
    """
    
    def __init__(self):
        """
        初始化日志管理器
        """
        self.settings = get_settings()
        self.loggers: Dict[str, logging.Logger] = {}
        self._setup_root_logger()
    
    def _setup_root_logger(self):
        """
        设置根日志记录器
        """
        root_logger = logging.getLogger()
        root_logger.setLevel(getattr(logging, self.settings.logging.level.upper()))
        
        # 清除现有处理器
        root_logger.handlers.clear()
        
        # 添加控制台处理器
        if self.settings.logging.console_enabled:
            console_handler = self._create_console_handler()
            root_logger.addHandler(console_handler)
        
        # 添加文件处理器
        if self.settings.logging.file_enabled:
            file_handler = self._create_file_handler()
            root_logger.addHandler(file_handler)
        
        # 添加错误文件处理器
        if self.settings.logging.error_file_enabled:
            error_handler = self._create_error_handler()
            root_logger.addHandler(error_handler)
    
    def _create_console_handler(self) -> logging.Handler:
        """
        创建控制台处理器
        
        Returns:
            logging.Handler: 控制台处理器
        """
        handler = logging.StreamHandler(sys.stdout)
        
        if self.settings.logging.format == "json":
            formatter = StructuredFormatter()
        else:
            formatter = ColoredFormatter()
        
        handler.setFormatter(formatter)
        handler.setLevel(getattr(logging, self.settings.logging.level.upper()))
        
        return handler
    
    def _create_file_handler(self) -> logging.Handler:
        """
        创建文件处理器
        
        Returns:
            logging.Handler: 文件处理器
        """
        # 确保日志目录存在
        log_dir = Path(self.settings.logging.file_path).parent
        log_dir.mkdir(parents=True, exist_ok=True)
        
        # 创建轮转文件处理器
        handler = logging.handlers.RotatingFileHandler(
            filename=self.settings.logging.file_path,
            maxBytes=self.settings.logging.max_file_size,
            backupCount=self.settings.logging.backup_count,
            encoding='utf-8'
        )
        
        # 设置格式化器
        if self.settings.logging.format == "json":
            formatter = StructuredFormatter()
        else:
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
        
        handler.setFormatter(formatter)
        handler.setLevel(getattr(logging, self.settings.logging.level.upper()))
        
        return handler
    
    def _create_error_handler(self) -> logging.Handler:
        """
        创建错误文件处理器
        
        Returns:
            logging.Handler: 错误文件处理器
        """
        # 错误日志文件路径
        error_file = Path(self.settings.logging.file_path).with_suffix('.error.log')
        
        # 确保日志目录存在
        error_file.parent.mkdir(parents=True, exist_ok=True)
        
        # 创建轮转文件处理器
        handler = logging.handlers.RotatingFileHandler(
            filename=str(error_file),
            maxBytes=self.settings.logging.max_file_size,
            backupCount=self.settings.logging.backup_count,
            encoding='utf-8'
        )
        
        # 只记录错误和严重错误
        handler.setLevel(logging.ERROR)
        
        # 设置格式化器
        formatter = StructuredFormatter()
        handler.setFormatter(formatter)
        
        return handler
    
    def get_logger(self, name: str) -> logging.Logger:
        """
        获取指定名称的日志记录器
        
        Args:
            name: 日志记录器名称
            
        Returns:
            logging.Logger: 日志记录器
        """
        if name not in self.loggers:
            logger = logging.getLogger(name)
            self.loggers[name] = logger
        
        return self.loggers[name]
    
    def log_request(self, request_id: str, method: str, path: str, 
                   status_code: int, duration: float, user_id: str = None):
        """
        记录请求日志
        
        Args:
            request_id: 请求ID
            method: HTTP方法
            path: 请求路径
            status_code: 状态码
            duration: 请求耗时
            user_id: 用户ID
        """
        logger = self.get_logger('request')
        
        extra = {
            'request_id': request_id,
            'user_id': user_id,
            'performance': {
                'duration': duration,
                'status_code': status_code
            },
            'tags': ['request', 'http']
        }
        
        message = f"{method} {path} - {status_code} - {duration:.3f}s"
        
        if status_code >= 500:
            logger.error(message, extra=extra)
        elif status_code >= 400:
            logger.warning(message, extra=extra)
        else:
            logger.info(message, extra=extra)
    
    def log_error(self, error: Exception, request_id: str = None, 
                 user_id: str = None, context: Dict[str, Any] = None):
        """
        记录错误日志
        
        Args:
            error: 异常对象
            request_id: 请求ID
            user_id: 用户ID
            context: 上下文信息
        """
        logger = self.get_logger('error')
        
        extra = {
            'request_id': request_id,
            'user_id': user_id,
            'tags': ['error']
        }
        
        # 添加自定义异常信息
        if isinstance(error, CustomException):
            extra['custom_exception'] = error
            extra['tags'].append('custom_exception')
        
        # 添加上下文信息
        if context:
            extra['context'] = context
        
        logger.error(f"Error occurred: {str(error)}", extra=extra, exc_info=True)
    
    def log_performance(self, operation: str, duration: float, 
                       request_id: str = None, user_id: str = None,
                       metadata: Dict[str, Any] = None):
        """
        记录性能日志
        
        Args:
            operation: 操作名称
            duration: 操作耗时
            request_id: 请求ID
            user_id: 用户ID
            metadata: 元数据
        """
        logger = self.get_logger('performance')
        
        extra = {
            'request_id': request_id,
            'user_id': user_id,
            'performance': {
                'operation': operation,
                'duration': duration,
                'metadata': metadata or {}
            },
            'tags': ['performance']
        }
        
        message = f"Operation '{operation}' completed in {duration:.3f}s"
        
        # 根据耗时判断日志级别
        if duration > 10.0:  # 超过10秒
            logger.warning(message, extra=extra)
        elif duration > 5.0:  # 超过5秒
            logger.info(message, extra=extra)
        else:
            logger.debug(message, extra=extra)
    
    def log_security(self, event: str, user_id: str = None, 
                    ip_address: str = None, details: Dict[str, Any] = None):
        """
        记录安全日志
        
        Args:
            event: 安全事件
            user_id: 用户ID
            ip_address: IP地址
            details: 详细信息
        """
        logger = self.get_logger('security')
        
        extra = {
            'user_id': user_id,
            'ip_address': ip_address,
            'security_event': event,
            'details': details or {},
            'tags': ['security', event.lower().replace(' ', '_')]
        }
        
        message = f"Security event: {event}"
        
        # 根据事件类型判断日志级别
        if any(keyword in event.lower() for keyword in ['failed', 'unauthorized', 'blocked']):
            logger.warning(message, extra=extra)
        else:
            logger.info(message, extra=extra)
    
    def log_business(self, event: str, user_id: str = None,
                    request_id: str = None, data: Dict[str, Any] = None):
        """
        记录业务日志
        
        Args:
            event: 业务事件
            user_id: 用户ID
            request_id: 请求ID
            data: 业务数据
        """
        logger = self.get_logger('business')
        
        extra = {
            'request_id': request_id,
            'user_id': user_id,
            'business_event': event,
            'data': data or {},
            'tags': ['business']
        }
        
        message = f"Business event: {event}"
        logger.info(message, extra=extra)


# 全局日志管理器实例
_logger_manager: Optional[LoggerManager] = None


def get_logger_manager() -> LoggerManager:
    """
    获取全局日志管理器实例
    
    Returns:
        LoggerManager: 日志管理器实例
    """
    global _logger_manager
    if _logger_manager is None:
        _logger_manager = LoggerManager()
    return _logger_manager


def get_logger(name: str) -> logging.Logger:
    """
    获取日志记录器
    
    Args:
        name: 日志记录器名称
        
    Returns:
        logging.Logger: 日志记录器
    """
    return get_logger_manager().get_logger(name)


# 便捷函数
def log_request(request_id: str, method: str, path: str, 
               status_code: int, duration: float, user_id: str = None):
    """
    记录请求日志的便捷函数
    """
    get_logger_manager().log_request(request_id, method, path, status_code, duration, user_id)


def log_error(error: Exception, request_id: str = None, 
             user_id: str = None, context: Dict[str, Any] = None):
    """
    记录错误日志的便捷函数
    """
    get_logger_manager().log_error(error, request_id, user_id, context)


def log_performance(operation: str, duration: float, 
                   request_id: str = None, user_id: str = None,
                   metadata: Dict[str, Any] = None):
    """
    记录性能日志的便捷函数
    """
    get_logger_manager().log_performance(operation, duration, request_id, user_id, metadata)


def log_security(event: str, user_id: str = None, 
                ip_address: str = None, details: Dict[str, Any] = None):
    """
    记录安全日志的便捷函数
    """
    get_logger_manager().log_security(event, user_id, ip_address, details)


def log_business(event: str, user_id: str = None,
                request_id: str = None, data: Dict[str, Any] = None):
    """
    记录业务日志的便捷函数
    """
    get_logger_manager().log_business(event, user_id, request_id, data)


# 性能监控装饰器
def log_execution_time(operation_name: str = None):
    """
    记录函数执行时间的装饰器
    
    Args:
        operation_name: 操作名称，默认使用函数名
        
    Returns:
        装饰器函数
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            import time
            
            start_time = time.time()
            try:
                result = func(*args, **kwargs)
                duration = time.time() - start_time
                
                op_name = operation_name or f"{func.__module__}.{func.__name__}"
                log_performance(op_name, duration)
                
                return result
            except Exception as e:
                duration = time.time() - start_time
                op_name = operation_name or f"{func.__module__}.{func.__name__}"
                
                log_performance(op_name, duration, metadata={"error": str(e)})
                log_error(e)
                raise
        
        return wrapper
    return decorator


# 日志上下文管理器
class LogContext:
    """
    日志上下文管理器
    
    用于在代码块中设置日志上下文信息
    """
    
    def __init__(self, request_id: str = None, user_id: str = None, **kwargs):
        """
        初始化日志上下文
        
        Args:
            request_id: 请求ID
            user_id: 用户ID
            **kwargs: 其他上下文信息
        """
        self.context = {
            'request_id': request_id,
            'user_id': user_id,
            **kwargs
        }
        self.old_factory = None
    
    def __enter__(self):
        """
        进入上下文
        """
        # 保存原始的记录工厂
        self.old_factory = logging.getLogRecordFactory()
        
        # 设置新的记录工厂
        def record_factory(*args, **kwargs):
            record = self.old_factory(*args, **kwargs)
            for key, value in self.context.items():
                if value is not None:
                    setattr(record, key, value)
            return record
        
        logging.setLogRecordFactory(record_factory)
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """
        退出上下文
        """
        # 恢复原始的记录工厂
        if self.old_factory:
            logging.setLogRecordFactory(self.old_factory)


# 初始化日志系统
def init_logging():
    """
    初始化日志系统
    
    在应用启动时调用此函数
    """
    get_logger_manager()
    
    # 记录启动日志
    logger = get_logger('startup')
    logger.info("Logging system initialized")


# 关闭日志系统
def shutdown_logging():
    """
    关闭日志系统
    
    在应用关闭时调用此函数
    """
    logger = get_logger('shutdown')
    logger.info("Shutting down logging system")
    
    # 关闭所有处理器
    logging.shutdown()


if __name__ == "__main__":
    # 测试代码
    init_logging()
    
    logger = get_logger('test')
    
    # 测试不同级别的日志
    logger.debug("This is a debug message")
    logger.info("This is an info message")
    logger.warning("This is a warning message")
    logger.error("This is an error message")
    logger.critical("This is a critical message")
    
    # 测试结构化日志
    with LogContext(request_id="test-123", user_id="user-456"):
        logger.info("Request processed successfully")
    
    # 测试性能日志
    @log_execution_time("test_operation")
    def test_function():
        import time
        time.sleep(0.1)
        return "result"
    
    test_function()
    
    shutdown_logging()