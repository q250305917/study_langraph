#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自定义异常模块

本模块定义了系统中使用的各种异常类：
1. 基础异常类
2. 业务逻辑异常
3. 认证授权异常
4. 数据验证异常
5. 资源操作异常

Author: Assistant
Date: 2024
"""

from typing import Any, Dict, Optional


class CustomException(Exception):
    """
    自定义异常基类
    
    所有业务异常的基类，提供统一的异常处理接口
    """
    
    def __init__(
        self,
        detail: str,
        status_code: int = 500,
        error_code: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ):
        """
        初始化异常
        
        Args:
            detail: 异常详细信息
            status_code: HTTP状态码
            error_code: 错误代码
            context: 异常上下文信息
        """
        self.detail = detail
        self.status_code = status_code
        self.error_code = error_code or self.__class__.__name__
        self.context = context or {}
        super().__init__(self.detail)
    
    def to_dict(self) -> Dict[str, Any]:
        """
        转换为字典格式
        
        Returns:
            Dict[str, Any]: 异常信息字典
        """
        return {
            "error_code": self.error_code,
            "detail": self.detail,
            "status_code": self.status_code,
            "context": self.context
        }
    
    def __str__(self) -> str:
        """字符串表示"""
        return f"{self.error_code}: {self.detail}"
    
    def __repr__(self) -> str:
        """调试表示"""
        return (
            f"{self.__class__.__name__}("
            f"detail='{self.detail}', "
            f"status_code={self.status_code}, "
            f"error_code='{self.error_code}'"
            f")"
        )


# 认证和授权异常
class AuthenticationException(CustomException):
    """
    认证异常
    
    用户身份验证失败时抛出
    """
    
    def __init__(self, detail: str = "认证失败", **kwargs):
        super().__init__(detail, status_code=401, **kwargs)


class AuthorizationException(CustomException):
    """
    授权异常
    
    用户权限不足时抛出
    """
    
    def __init__(self, detail: str = "权限不足", **kwargs):
        super().__init__(detail, status_code=403, **kwargs)


class TokenExpiredException(AuthenticationException):
    """
    令牌过期异常
    
    访问令牌或刷新令牌过期时抛出
    """
    
    def __init__(self, detail: str = "令牌已过期", **kwargs):
        super().__init__(detail, error_code="TOKEN_EXPIRED", **kwargs)


class InvalidTokenException(AuthenticationException):
    """
    无效令牌异常
    
    令牌格式错误或无效时抛出
    """
    
    def __init__(self, detail: str = "无效的令牌", **kwargs):
        super().__init__(detail, error_code="INVALID_TOKEN", **kwargs)


# 数据验证异常
class ValidationException(CustomException):
    """
    数据验证异常
    
    输入数据验证失败时抛出
    """
    
    def __init__(self, detail: str = "数据验证失败", **kwargs):
        super().__init__(detail, status_code=400, **kwargs)


class InvalidParameterException(ValidationException):
    """
    无效参数异常
    
    请求参数无效时抛出
    """
    
    def __init__(self, parameter: str, detail: str = None, **kwargs):
        detail = detail or f"参数 '{parameter}' 无效"
        super().__init__(detail, error_code="INVALID_PARAMETER", **kwargs)
        self.context["parameter"] = parameter


class MissingParameterException(ValidationException):
    """
    缺少参数异常
    
    必需参数缺失时抛出
    """
    
    def __init__(self, parameter: str, **kwargs):
        detail = f"缺少必需参数: {parameter}"
        super().__init__(detail, error_code="MISSING_PARAMETER", **kwargs)
        self.context["parameter"] = parameter


# 资源操作异常
class ResourceNotFoundException(CustomException):
    """
    资源未找到异常
    
    请求的资源不存在时抛出
    """
    
    def __init__(self, resource_type: str, resource_id: Any = None, **kwargs):
        if resource_id:
            detail = f"{resource_type} (ID: {resource_id}) 未找到"
        else:
            detail = f"{resource_type} 未找到"
        super().__init__(detail, status_code=404, error_code="RESOURCE_NOT_FOUND", **kwargs)
        self.context.update({
            "resource_type": resource_type,
            "resource_id": resource_id
        })


class ResourceAlreadyExistsException(CustomException):
    """
    资源已存在异常
    
    尝试创建已存在的资源时抛出
    """
    
    def __init__(self, resource_type: str, resource_id: Any = None, **kwargs):
        if resource_id:
            detail = f"{resource_type} (ID: {resource_id}) 已存在"
        else:
            detail = f"{resource_type} 已存在"
        super().__init__(detail, status_code=409, error_code="RESOURCE_ALREADY_EXISTS", **kwargs)
        self.context.update({
            "resource_type": resource_type,
            "resource_id": resource_id
        })


class ResourceConflictException(CustomException):
    """
    资源冲突异常
    
    资源状态冲突时抛出
    """
    
    def __init__(self, detail: str = "资源状态冲突", **kwargs):
        super().__init__(detail, status_code=409, error_code="RESOURCE_CONFLICT", **kwargs)


# 文件操作异常
class FileOperationException(CustomException):
    """
    文件操作异常
    
    文件操作失败时抛出
    """
    
    def __init__(self, detail: str = "文件操作失败", **kwargs):
        super().__init__(detail, status_code=500, error_code="FILE_OPERATION_ERROR", **kwargs)


class FileNotSupportedException(FileOperationException):
    """
    文件类型不支持异常
    
    上传不支持的文件类型时抛出
    """
    
    def __init__(self, file_type: str, **kwargs):
        detail = f"不支持的文件类型: {file_type}"
        super().__init__(detail, status_code=400, error_code="FILE_TYPE_NOT_SUPPORTED", **kwargs)
        self.context["file_type"] = file_type


class FileSizeExceededException(FileOperationException):
    """
    文件大小超限异常
    
    上传文件大小超过限制时抛出
    """
    
    def __init__(self, file_size: int, max_size: int, **kwargs):
        detail = f"文件大小 ({file_size} bytes) 超过限制 ({max_size} bytes)"
        super().__init__(detail, status_code=413, error_code="FILE_SIZE_EXCEEDED", **kwargs)
        self.context.update({
            "file_size": file_size,
            "max_size": max_size
        })


class FileUploadException(FileOperationException):
    """
    文件上传异常
    
    文件上传过程中发生错误时抛出
    """
    
    def __init__(self, detail: str = "文件上传失败", **kwargs):
        super().__init__(detail, status_code=400, error_code="FILE_UPLOAD_ERROR", **kwargs)


# 数据库操作异常
class DatabaseException(CustomException):
    """
    数据库操作异常
    
    数据库操作失败时抛出
    """
    
    def __init__(self, detail: str = "数据库操作失败", **kwargs):
        super().__init__(detail, status_code=500, error_code="DATABASE_ERROR", **kwargs)


class DatabaseConnectionException(DatabaseException):
    """
    数据库连接异常
    
    数据库连接失败时抛出
    """
    
    def __init__(self, detail: str = "数据库连接失败", **kwargs):
        super().__init__(detail, error_code="DATABASE_CONNECTION_ERROR", **kwargs)


class DatabaseTransactionException(DatabaseException):
    """
    数据库事务异常
    
    数据库事务操作失败时抛出
    """
    
    def __init__(self, detail: str = "数据库事务失败", **kwargs):
        super().__init__(detail, error_code="DATABASE_TRANSACTION_ERROR", **kwargs)


# 外部服务异常
class ExternalServiceException(CustomException):
    """
    外部服务异常
    
    调用外部服务失败时抛出
    """
    
    def __init__(self, service_name: str, detail: str = None, **kwargs):
        detail = detail or f"外部服务 '{service_name}' 调用失败"
        super().__init__(detail, status_code=502, error_code="EXTERNAL_SERVICE_ERROR", **kwargs)
        self.context["service_name"] = service_name


class AIServiceException(ExternalServiceException):
    """
    AI服务异常
    
    AI模型调用失败时抛出
    """
    
    def __init__(self, detail: str = "AI服务调用失败", **kwargs):
        super().__init__("AI服务", detail, error_code="AI_SERVICE_ERROR", **kwargs)


class VectorDBException(ExternalServiceException):
    """
    向量数据库异常
    
    向量数据库操作失败时抛出
    """
    
    def __init__(self, detail: str = "向量数据库操作失败", **kwargs):
        super().__init__("向量数据库", detail, error_code="VECTOR_DB_ERROR", **kwargs)


# 业务逻辑异常
class BusinessLogicException(CustomException):
    """
    业务逻辑异常
    
    业务规则验证失败时抛出
    """
    
    def __init__(self, detail: str = "业务逻辑错误", **kwargs):
        super().__init__(detail, status_code=400, error_code="BUSINESS_LOGIC_ERROR", **kwargs)


class DocumentProcessingException(BusinessLogicException):
    """
    文档处理异常
    
    文档处理过程中发生错误时抛出
    """
    
    def __init__(self, detail: str = "文档处理失败", **kwargs):
        super().__init__(detail, error_code="DOCUMENT_PROCESSING_ERROR", **kwargs)


class KnowledgeBaseException(BusinessLogicException):
    """
    知识库异常
    
    知识库操作失败时抛出
    """
    
    def __init__(self, detail: str = "知识库操作失败", **kwargs):
        super().__init__(detail, error_code="KNOWLEDGE_BASE_ERROR", **kwargs)


class QuestionAnsweringException(BusinessLogicException):
    """
    问答异常
    
    问答过程中发生错误时抛出
    """
    
    def __init__(self, detail: str = "问答处理失败", **kwargs):
        super().__init__(detail, error_code="QA_ERROR", **kwargs)


# 限流和配额异常
class RateLimitException(CustomException):
    """
    限流异常
    
    请求频率超过限制时抛出
    """
    
    def __init__(self, detail: str = "请求频率超过限制", retry_after: int = None, **kwargs):
        super().__init__(detail, status_code=429, error_code="RATE_LIMIT_EXCEEDED", **kwargs)
        if retry_after:
            self.context["retry_after"] = retry_after


class QuotaExceededException(CustomException):
    """
    配额超限异常
    
    使用量超过配额时抛出
    """
    
    def __init__(self, quota_type: str, detail: str = None, **kwargs):
        detail = detail or f"{quota_type} 配额已用完"
        super().__init__(detail, status_code=429, error_code="QUOTA_EXCEEDED", **kwargs)
        self.context["quota_type"] = quota_type


# 配置和环境异常
class ConfigurationException(CustomException):
    """
    配置异常
    
    配置错误或缺失时抛出
    """
    
    def __init__(self, detail: str = "配置错误", **kwargs):
        super().__init__(detail, status_code=500, error_code="CONFIGURATION_ERROR", **kwargs)


class EnvironmentException(CustomException):
    """
    环境异常
    
    运行环境问题时抛出
    """
    
    def __init__(self, detail: str = "环境错误", **kwargs):
        super().__init__(detail, status_code=500, error_code="ENVIRONMENT_ERROR", **kwargs)


# 异常工厂函数
def create_validation_error(field: str, value: Any, message: str = None) -> ValidationException:
    """
    创建字段验证错误
    
    Args:
        field: 字段名
        value: 字段值
        message: 错误消息
        
    Returns:
        ValidationException: 验证异常
    """
    message = message or f"字段 '{field}' 的值 '{value}' 无效"
    return ValidationException(
        detail=message,
        error_code="FIELD_VALIDATION_ERROR",
        context={"field": field, "value": value}
    )


def create_resource_error(resource_type: str, operation: str, resource_id: Any = None) -> CustomException:
    """
    创建资源操作错误
    
    Args:
        resource_type: 资源类型
        operation: 操作类型
        resource_id: 资源ID
        
    Returns:
        CustomException: 资源异常
    """
    detail = f"{resource_type} {operation} 操作失败"
    if resource_id:
        detail += f" (ID: {resource_id})"
    
    return CustomException(
        detail=detail,
        status_code=500,
        error_code="RESOURCE_OPERATION_ERROR",
        context={
            "resource_type": resource_type,
            "operation": operation,
            "resource_id": resource_id
        }
    )


# 异常处理装饰器
def handle_exceptions(default_exception: type = CustomException):
    """
    异常处理装饰器
    
    将未处理的异常转换为自定义异常
    
    Args:
        default_exception: 默认异常类型
        
    Returns:
        装饰器函数
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except CustomException:
                # 重新抛出自定义异常
                raise
            except Exception as e:
                # 转换为自定义异常
                raise default_exception(
                    detail=f"操作失败: {str(e)}",
                    context={"original_error": str(e)}
                )
        return wrapper
    return decorator


# 异常映射字典
EXCEPTION_MAPPING = {
    "authentication": AuthenticationException,
    "authorization": AuthorizationException,
    "validation": ValidationException,
    "not_found": ResourceNotFoundException,
    "already_exists": ResourceAlreadyExistsException,
    "conflict": ResourceConflictException,
    "file_operation": FileOperationException,
    "database": DatabaseException,
    "external_service": ExternalServiceException,
    "business_logic": BusinessLogicException,
    "rate_limit": RateLimitException,
    "configuration": ConfigurationException,
}


def get_exception_class(exception_type: str) -> type:
    """
    根据异常类型获取异常类
    
    Args:
        exception_type: 异常类型字符串
        
    Returns:
        type: 异常类
    """
    return EXCEPTION_MAPPING.get(exception_type, CustomException)