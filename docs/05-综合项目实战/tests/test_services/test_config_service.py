#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置服务测试模块

本模块包含配置服务的全面测试用例，涵盖：
- 系统配置管理
- 动态配置更新
- 配置验证和校验
- 配置缓存机制
- 配置版本控制
- 环境配置切换
- 配置安全和加密
- 配置备份和恢复

作者: Assistant
创建时间: 2024-01-20
"""

import pytest
import json
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock, AsyncMock
from typing import Dict, Any, Optional

from src.services.config_service import ConfigService
from src.models.config import SystemConfig, ConfigItem, ConfigUpdate
from src.models.config_schema import ConfigSchema, ValidationRule
from src.core.exceptions import ConfigNotFoundError, ValidationError, ConfigLockError
from src.core.cache import CacheManager


class TestSystemConfiguration:
    """
    测试系统配置管理功能
    
    包含配置读取、更新、验证等基础配置管理测试
    """
    
    @pytest.fixture
    def config_service(self):
        """
        创建配置服务实例
        """
        return ConfigService()
    
    @pytest.fixture
    def sample_config(self):
        """
        创建示例系统配置
        """
        return SystemConfig(
            id=1,
            key="app.settings",
            value={
                "max_file_size": 10485760,  # 10MB
                "allowed_file_types": [".pdf", ".txt", ".docx"],
                "session_timeout": 3600,
                "enable_analytics": True,
                "api_rate_limit": 1000
            },
            description="Application general settings",
            category="application",
            is_encrypted=False,
            is_readonly=False,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
    
    @pytest.fixture
    def config_schema(self):
        """
        创建配置验证模式
        """
        return ConfigSchema(
            key="app.settings",
            schema={
                "type": "object",
                "properties": {
                    "max_file_size": {
                        "type": "integer",
                        "minimum": 1024,
                        "maximum": 104857600
                    },
                    "allowed_file_types": {
                        "type": "array",
                        "items": {"type": "string"},
                        "minItems": 1
                    },
                    "session_timeout": {
                        "type": "integer",
                        "minimum": 300,
                        "maximum": 86400
                    },
                    "enable_analytics": {"type": "boolean"},
                    "api_rate_limit": {
                        "type": "integer",
                        "minimum": 100
                    }
                },
                "required": ["max_file_size", "session_timeout"]
            },
            validation_rules=[
                ValidationRule(
                    name="file_size_check",
                    expression="max_file_size <= 104857600",
                    message="File size cannot exceed 100MB"
                )
            ]
        )
    
    @pytest.mark.asyncio
    async def test_get_config_success(self, config_service: ConfigService, sample_config: SystemConfig):
        """
        测试获取配置成功
        
        验证：
        - 配置正确返回
        - 缓存机制生效
        - 数据完整性检查
        """
        with patch.object(config_service, '_get_config_from_cache') as mock_cache:
            mock_cache.return_value = None  # 缓存未命中
            
            with patch.object(config_service, '_get_config_from_db') as mock_db:
                mock_db.return_value = sample_config
                
                with patch.object(config_service, '_set_config_cache') as mock_set_cache:
                    mock_set_cache.return_value = None
                    
                    result = await config_service.get_config("app.settings")
        
        assert result.key == "app.settings"
        assert result.value["max_file_size"] == 10485760
        assert result.value["session_timeout"] == 3600
        assert result.category == "application"
        
        # 验证数据库查询
        mock_db.assert_called_once_with("app.settings")
        
        # 验证缓存设置
        mock_set_cache.assert_called_once_with("app.settings", sample_config)
    
    @pytest.mark.asyncio
    async def test_get_config_from_cache(self, config_service: ConfigService, sample_config: SystemConfig):
        """
        测试从缓存获取配置
        
        验证：
        - 缓存命中正确返回
        - 数据库查询跳过
        - 性能优化生效
        """
        with patch.object(config_service, '_get_config_from_cache') as mock_cache:
            mock_cache.return_value = sample_config  # 缓存命中
            
            with patch.object(config_service, '_get_config_from_db') as mock_db:
                mock_db.return_value = None  # 不应该被调用
                
                result = await config_service.get_config("app.settings")
        
        assert result.key == "app.settings"
        assert result.value["max_file_size"] == 10485760
        
        # 验证缓存查询
        mock_cache.assert_called_once_with("app.settings")
        
        # 验证数据库未被查询
        mock_db.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_get_config_not_found(self, config_service: ConfigService):
        """
        测试获取不存在的配置
        
        验证：
        - 正确抛出配置不存在异常
        - 错误信息准确
        - 缓存处理正确
        """
        with patch.object(config_service, '_get_config_from_cache') as mock_cache:
            mock_cache.return_value = None
            
            with patch.object(config_service, '_get_config_from_db') as mock_db:
                mock_db.return_value = None
                
                with pytest.raises(ConfigNotFoundError) as exc_info:
                    await config_service.get_config("nonexistent.config")
        
        assert "Config 'nonexistent.config' not found" in str(exc_info.value)
        
        # 验证查询尝试
        mock_cache.assert_called_once_with("nonexistent.config")
        mock_db.assert_called_once_with("nonexistent.config")
    
    @pytest.mark.asyncio
    async def test_update_config_success(self, config_service: ConfigService, sample_config: SystemConfig, config_schema: ConfigSchema):
        """
        测试配置更新成功
        
        验证：
        - 配置正确更新
        - 验证规则通过
        - 缓存正确刷新
        """
        update_data = ConfigUpdate(
            value={
                "max_file_size": 20971520,  # 20MB
                "allowed_file_types": [".pdf", ".txt", ".docx", ".xlsx"],
                "session_timeout": 7200,
                "enable_analytics": False,
                "api_rate_limit": 2000
            },
            description="Updated application settings"
        )
        
        updated_config = SystemConfig(
            **sample_config.dict(),
            value=update_data.value,
            description=update_data.description,
            updated_at=datetime.utcnow()
        )
        
        with patch.object(config_service, '_get_config_from_db') as mock_get:
            mock_get.return_value = sample_config
            
            with patch.object(config_service, '_get_config_schema') as mock_schema:
                mock_schema.return_value = config_schema
                
                with patch.object(config_service, '_validate_config_value') as mock_validate:
                    mock_validate.return_value = True
                    
                    with patch.object(config_service, '_update_config_in_db') as mock_update:
                        mock_update.return_value = updated_config
                        
                        with patch.object(config_service, '_invalidate_config_cache') as mock_invalidate:
                            mock_invalidate.return_value = None
                            
                            result = await config_service.update_config(
                                "app.settings",
                                update_data
                            )
        
        assert result.value["max_file_size"] == 20971520
        assert result.value["session_timeout"] == 7200
        assert result.value["enable_analytics"] is False
        assert result.description == "Updated application settings"
        
        # 验证配置验证
        mock_validate.assert_called_once_with(
            update_data.value,
            config_schema
        )
        
        # 验证数据库更新
        mock_update.assert_called_once()
        
        # 验证缓存失效
        mock_invalidate.assert_called_once_with("app.settings")
    
    @pytest.mark.asyncio
    async def test_update_config_validation_error(self, config_service: ConfigService, sample_config: SystemConfig, config_schema: ConfigSchema):
        """
        测试配置更新验证失败
        
        验证：
        - 验证错误正确检测
        - 配置不被更新
        - 错误信息详细
        """
        invalid_update = ConfigUpdate(
            value={
                "max_file_size": 209715200,  # 200MB，超过限制
                "session_timeout": 100,      # 低于最小值
                "api_rate_limit": 50         # 低于最小值
            }
        )
        
        with patch.object(config_service, '_get_config_from_db') as mock_get:
            mock_get.return_value = sample_config
            
            with patch.object(config_service, '_get_config_schema') as mock_schema:
                mock_schema.return_value = config_schema
                
                with patch.object(config_service, '_validate_config_value') as mock_validate:
                    mock_validate.side_effect = ValidationError(
                        "Validation failed: max_file_size exceeds maximum allowed value"
                    )
                    
                    with pytest.raises(ValidationError) as exc_info:
                        await config_service.update_config(
                            "app.settings",
                            invalid_update
                        )
        
        assert "max_file_size exceeds maximum" in str(exc_info.value)
        
        # 验证验证被调用
        mock_validate.assert_called_once_with(
            invalid_update.value,
            config_schema
        )
    
    @pytest.mark.asyncio
    async def test_update_readonly_config(self, config_service: ConfigService):
        """
        测试更新只读配置
        
        验证：
        - 只读配置保护
        - 权限检查生效
        - 错误处理正确
        """
        readonly_config = SystemConfig(
            id=1,
            key="system.readonly",
            value={"version": "1.0.0"},
            is_readonly=True,
            created_at=datetime.utcnow()
        )
        
        update_data = ConfigUpdate(value={"version": "2.0.0"})
        
        with patch.object(config_service, '_get_config_from_db') as mock_get:
            mock_get.return_value = readonly_config
            
            with pytest.raises(ValidationError) as exc_info:
                await config_service.update_config(
                    "system.readonly",
                    update_data
                )
        
        assert "readonly" in str(exc_info.value).lower()
        
        # 验证配置获取
        mock_get.assert_called_once_with("system.readonly")


class TestConfigValidation:
    """
    测试配置验证功能
    
    包含数据类型验证、业务规则验证、依赖关系验证等测试
    """
    
    @pytest.fixture
    def config_service(self):
        """
        创建配置服务实例
        """
        return ConfigService()
    
    @pytest.fixture
    def complex_schema(self):
        """
        创建复杂配置验证模式
        """
        return ConfigSchema(
            key="database.settings",
            schema={
                "type": "object",
                "properties": {
                    "host": {"type": "string", "minLength": 1},
                    "port": {"type": "integer", "minimum": 1, "maximum": 65535},
                    "database": {"type": "string", "minLength": 1},
                    "username": {"type": "string", "minLength": 1},
                    "password": {"type": "string", "minLength": 8},
                    "ssl_enabled": {"type": "boolean"},
                    "connection_pool": {
                        "type": "object",
                        "properties": {
                            "min_connections": {"type": "integer", "minimum": 1},
                            "max_connections": {"type": "integer", "minimum": 1},
                            "timeout": {"type": "integer", "minimum": 1}
                        },
                        "required": ["min_connections", "max_connections"]
                    }
                },
                "required": ["host", "port", "database", "username", "password"]
            },
            validation_rules=[
                ValidationRule(
                    name="pool_size_check",
                    expression="connection_pool.max_connections >= connection_pool.min_connections",
                    message="Max connections must be greater than or equal to min connections"
                ),
                ValidationRule(
                    name="ssl_port_check",
                    expression="not ssl_enabled or port != 80",
                    message="SSL should not use port 80"
                )
            ]
        )
    
    @pytest.mark.asyncio
    async def test_validate_config_schema_success(self, config_service: ConfigService, complex_schema: ConfigSchema):
        """
        测试配置模式验证成功
        
        验证：
        - 有效配置通过验证
        - 所有字段正确检查
        - 业务规则满足
        """
        valid_config = {
            "host": "localhost",
            "port": 5432,
            "database": "myapp",
            "username": "dbuser",
            "password": "securepassword123",
            "ssl_enabled": True,
            "connection_pool": {
                "min_connections": 5,
                "max_connections": 20,
                "timeout": 30
            }
        }
        
        with patch.object(config_service, '_validate_json_schema') as mock_json_validate:
            mock_json_validate.return_value = True
            
            with patch.object(config_service, '_validate_business_rules') as mock_rules_validate:
                mock_rules_validate.return_value = True
                
                result = await config_service.validate_config_value(
                    valid_config,
                    complex_schema
                )
        
        assert result is True
        
        # 验证JSON模式验证
        mock_json_validate.assert_called_once_with(
            valid_config,
            complex_schema.schema
        )
        
        # 验证业务规则验证
        mock_rules_validate.assert_called_once_with(
            valid_config,
            complex_schema.validation_rules
        )
    
    @pytest.mark.asyncio
    async def test_validate_config_schema_failure(self, config_service: ConfigService, complex_schema: ConfigSchema):
        """
        测试配置模式验证失败
        
        验证：
        - 无效配置被拒绝
        - 错误信息详细
        - 验证过程完整
        """
        invalid_config = {
            "host": "",              # 空字符串，不符合minLength
            "port": 70000,          # 超出端口范围
            "database": "myapp",
            "username": "dbuser",
            "password": "123",       # 密码太短
            "ssl_enabled": True,
            "connection_pool": {
                "min_connections": 20,
                "max_connections": 5,  # 违反业务规则
                "timeout": 30
            }
        }
        
        with patch.object(config_service, '_validate_json_schema') as mock_json_validate:
            mock_json_validate.side_effect = ValidationError(
                "Schema validation failed: host cannot be empty, port out of range, password too short"
            )
            
            with pytest.raises(ValidationError) as exc_info:
                await config_service.validate_config_value(
                    invalid_config,
                    complex_schema
                )
        
        error_message = str(exc_info.value)
        assert "host cannot be empty" in error_message
        assert "port out of range" in error_message
        assert "password too short" in error_message
        
        # 验证JSON模式验证被调用
        mock_json_validate.assert_called_once_with(
            invalid_config,
            complex_schema.schema
        )
    
    @pytest.mark.asyncio
    async def test_validate_business_rules(self, config_service: ConfigService):
        """
        测试业务规则验证
        
        验证：
        - 自定义规则正确执行
        - 表达式计算准确
        - 错误信息清晰
        """
        config_value = {
            "ssl_enabled": True,
            "port": 80,
            "connection_pool": {
                "min_connections": 10,
                "max_connections": 5
            }
        }
        
        validation_rules = [
            ValidationRule(
                name="pool_size_check",
                expression="connection_pool.max_connections >= connection_pool.min_connections",
                message="Max connections must be >= min connections"
            ),
            ValidationRule(
                name="ssl_port_check",
                expression="not ssl_enabled or port != 80",
                message="SSL should not use port 80"
            )
        ]
        
        with patch.object(config_service, '_evaluate_rule_expression') as mock_evaluate:
            mock_evaluate.side_effect = [False, False]  # 两个规则都失败
            
            with pytest.raises(ValidationError) as exc_info:
                await config_service.validate_business_rules(
                    config_value,
                    validation_rules
                )
        
        error_message = str(exc_info.value)
        assert "Max connections must be >= min connections" in error_message
        assert "SSL should not use port 80" in error_message
        
        # 验证规则表达式计算
        assert mock_evaluate.call_count == 2


class TestConfigCaching:
    """
    测试配置缓存功能
    
    包含缓存策略、缓存失效、缓存预热等测试
    """
    
    @pytest.fixture
    def config_service(self):
        """
        创建配置服务实例
        """
        return ConfigService()
    
    @pytest.fixture
    def cache_manager(self):
        """
        创建缓存管理器模拟
        """
        return MagicMock(spec=CacheManager)
    
    @pytest.mark.asyncio
    async def test_config_cache_hit(self, config_service: ConfigService, cache_manager: MagicMock):
        """
        测试配置缓存命中
        
        验证：
        - 缓存正确命中
        - 数据库查询跳过
        - 性能提升明显
        """
        cached_config = SystemConfig(
            key="cached.config",
            value={"setting": "cached_value"},
            category="test"
        )
        
        with patch.object(config_service, 'cache_manager', cache_manager):
            cache_manager.get.return_value = cached_config
            
            with patch.object(config_service, '_get_config_from_db') as mock_db:
                mock_db.return_value = None  # 不应该被调用
                
                result = await config_service.get_config("cached.config")
        
        assert result.key == "cached.config"
        assert result.value["setting"] == "cached_value"
        
        # 验证缓存查询
        cache_manager.get.assert_called_once_with("config:cached.config")
        
        # 验证数据库未被查询
        mock_db.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_config_cache_miss(self, config_service: ConfigService, cache_manager: MagicMock):
        """
        测试配置缓存未命中
        
        验证：
        - 缓存未命中处理
        - 数据库查询执行
        - 缓存正确更新
        """
        db_config = SystemConfig(
            key="db.config",
            value={"setting": "db_value"},
            category="test"
        )
        
        with patch.object(config_service, 'cache_manager', cache_manager):
            cache_manager.get.return_value = None  # 缓存未命中
            cache_manager.set.return_value = None
            
            with patch.object(config_service, '_get_config_from_db') as mock_db:
                mock_db.return_value = db_config
                
                result = await config_service.get_config("db.config")
        
        assert result.key == "db.config"
        assert result.value["setting"] == "db_value"
        
        # 验证缓存查询
        cache_manager.get.assert_called_once_with("config:db.config")
        
        # 验证数据库查询
        mock_db.assert_called_once_with("db.config")
        
        # 验证缓存设置
        cache_manager.set.assert_called_once_with(
            "config:db.config",
            db_config,
            ttl=3600  # 默认TTL
        )
    
    @pytest.mark.asyncio
    async def test_config_cache_invalidation(self, config_service: ConfigService, cache_manager: MagicMock):
        """
        测试配置缓存失效
        
        验证：
        - 缓存正确失效
        - 相关缓存清理
        - 失效策略生效
        """
        with patch.object(config_service, 'cache_manager', cache_manager):
            cache_manager.delete.return_value = True
            cache_manager.delete_pattern.return_value = 5  # 删除了5个相关缓存
            
            result = await config_service.invalidate_config_cache(
                "app.settings",
                invalidate_related=True
            )
        
        assert result is True
        
        # 验证主缓存删除
        cache_manager.delete.assert_called_once_with("config:app.settings")
        
        # 验证相关缓存删除
        cache_manager.delete_pattern.assert_called_once_with("config:app.*")
    
    @pytest.mark.asyncio
    async def test_config_cache_warmup(self, config_service: ConfigService, cache_manager: MagicMock):
        """
        测试配置缓存预热
        
        验证：
        - 缓存预热正确执行
        - 关键配置优先加载
        - 预热性能优化
        """
        critical_configs = [
            SystemConfig(key="app.settings", value={"key": "value1"}),
            SystemConfig(key="db.settings", value={"key": "value2"}),
            SystemConfig(key="cache.settings", value={"key": "value3"})
        ]
        
        with patch.object(config_service, 'cache_manager', cache_manager):
            cache_manager.set_many.return_value = True
            
            with patch.object(config_service, '_get_critical_configs') as mock_get_critical:
                mock_get_critical.return_value = critical_configs
                
                result = await config_service.warmup_config_cache()
        
        assert result is True
        
        # 验证关键配置获取
        mock_get_critical.assert_called_once()
        
        # 验证批量缓存设置
        cache_manager.set_many.assert_called_once()
        call_args = cache_manager.set_many.call_args[0][0]
        assert len(call_args) == 3
        assert "config:app.settings" in call_args
        assert "config:db.settings" in call_args
        assert "config:cache.settings" in call_args


if __name__ == "__main__":
    pytest.main([__file__])