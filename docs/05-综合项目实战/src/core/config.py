#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
应用配置管理模块

本模块负责：
1. 环境变量读取和验证
2. 配置项类型检查
3. 默认值设置
4. 配置文件加载
5. 不同环境配置管理

Author: Assistant
Date: 2024
"""

import os
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import yaml
from pydantic import BaseSettings, Field, validator
from pydantic.networks import AnyHttpUrl, PostgresDsn, RedisDsn


class DatabaseSettings(BaseSettings):
    """
    数据库配置
    """
    # PostgreSQL配置
    postgres_server: str = Field(default="localhost", env="POSTGRES_SERVER")
    postgres_user: str = Field(default="postgres", env="POSTGRES_USER")
    postgres_password: str = Field(default="password", env="POSTGRES_PASSWORD")
    postgres_db: str = Field(default="doc_qa_db", env="POSTGRES_DB")
    postgres_port: int = Field(default=5432, env="POSTGRES_PORT")
    
    # 连接池配置
    db_pool_size: int = Field(default=20, env="DB_POOL_SIZE")
    db_max_overflow: int = Field(default=30, env="DB_MAX_OVERFLOW")
    db_pool_timeout: int = Field(default=30, env="DB_POOL_TIMEOUT")
    db_pool_recycle: int = Field(default=3600, env="DB_POOL_RECYCLE")
    
    @property
    def database_url(self) -> str:
        """构建数据库连接URL"""
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_server}:{self.postgres_port}/{self.postgres_db}"
        )
    
    @property
    def async_database_url(self) -> str:
        """构建异步数据库连接URL"""
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_server}:{self.postgres_port}/{self.postgres_db}"
        )


class RedisSettings(BaseSettings):
    """
    Redis配置
    """
    redis_host: str = Field(default="localhost", env="REDIS_HOST")
    redis_port: int = Field(default=6379, env="REDIS_PORT")
    redis_password: Optional[str] = Field(default=None, env="REDIS_PASSWORD")
    redis_db: int = Field(default=0, env="REDIS_DB")
    redis_ssl: bool = Field(default=False, env="REDIS_SSL")
    
    # 连接池配置
    redis_pool_size: int = Field(default=20, env="REDIS_POOL_SIZE")
    redis_timeout: int = Field(default=5, env="REDIS_TIMEOUT")
    
    @property
    def redis_url(self) -> str:
        """构建Redis连接URL"""
        scheme = "rediss" if self.redis_ssl else "redis"
        auth = f":{self.redis_password}@" if self.redis_password else ""
        return f"{scheme}://{auth}{self.redis_host}:{self.redis_port}/{self.redis_db}"


class AISettings(BaseSettings):
    """
    AI模型配置
    """
    # OpenAI配置
    openai_api_key: str = Field(..., env="OPENAI_API_KEY")
    openai_api_base: Optional[str] = Field(default=None, env="OPENAI_API_BASE")
    openai_model: str = Field(default="gpt-3.5-turbo", env="OPENAI_MODEL")
    openai_embedding_model: str = Field(default="text-embedding-ada-002", env="OPENAI_EMBEDDING_MODEL")
    
    # 模型参数
    max_tokens: int = Field(default=2048, env="MAX_TOKENS")
    temperature: float = Field(default=0.7, env="TEMPERATURE")
    top_p: float = Field(default=1.0, env="TOP_P")
    frequency_penalty: float = Field(default=0.0, env="FREQUENCY_PENALTY")
    presence_penalty: float = Field(default=0.0, env="PRESENCE_PENALTY")
    
    # 请求限制
    max_requests_per_minute: int = Field(default=60, env="MAX_REQUESTS_PER_MINUTE")
    max_tokens_per_minute: int = Field(default=100000, env="MAX_TOKENS_PER_MINUTE")
    
    @validator("temperature")
    def validate_temperature(cls, v):
        if not 0 <= v <= 2:
            raise ValueError("temperature must be between 0 and 2")
        return v
    
    @validator("top_p")
    def validate_top_p(cls, v):
        if not 0 <= v <= 1:
            raise ValueError("top_p must be between 0 and 1")
        return v


class VectorDBSettings(BaseSettings):
    """
    向量数据库配置
    """
    # Chroma配置
    chroma_host: str = Field(default="localhost", env="CHROMA_HOST")
    chroma_port: int = Field(default=8001, env="CHROMA_PORT")
    chroma_ssl: bool = Field(default=False, env="CHROMA_SSL")
    
    # 集合配置
    default_collection: str = Field(default="documents", env="DEFAULT_COLLECTION")
    embedding_dimension: int = Field(default=1536, env="EMBEDDING_DIMENSION")
    
    # 检索配置
    default_top_k: int = Field(default=5, env="DEFAULT_TOP_K")
    similarity_threshold: float = Field(default=0.7, env="SIMILARITY_THRESHOLD")
    
    @property
    def chroma_url(self) -> str:
        """构建Chroma连接URL"""
        scheme = "https" if self.chroma_ssl else "http"
        return f"{scheme}://{self.chroma_host}:{self.chroma_port}"


class SecuritySettings(BaseSettings):
    """
    安全配置
    """
    # JWT配置
    jwt_secret_key: str = Field(default_factory=lambda: secrets.token_urlsafe(32), env="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", env="JWT_ALGORITHM")
    jwt_access_token_expire_minutes: int = Field(default=30, env="JWT_ACCESS_TOKEN_EXPIRE_MINUTES")
    jwt_refresh_token_expire_days: int = Field(default=7, env="JWT_REFRESH_TOKEN_EXPIRE_DAYS")
    
    # 密码配置
    password_min_length: int = Field(default=8, env="PASSWORD_MIN_LENGTH")
    password_require_uppercase: bool = Field(default=True, env="PASSWORD_REQUIRE_UPPERCASE")
    password_require_lowercase: bool = Field(default=True, env="PASSWORD_REQUIRE_LOWERCASE")
    password_require_numbers: bool = Field(default=True, env="PASSWORD_REQUIRE_NUMBERS")
    password_require_symbols: bool = Field(default=True, env="PASSWORD_REQUIRE_SYMBOLS")
    
    # 限流配置
    rate_limit_calls: int = Field(default=100, env="RATE_LIMIT_CALLS")
    rate_limit_period: int = Field(default=60, env="RATE_LIMIT_PERIOD")
    
    # CORS配置
    cors_origins: List[str] = Field(default=["http://localhost:3000", "http://localhost:8501"], env="CORS_ORIGINS")
    allowed_hosts: List[str] = Field(default=["localhost", "127.0.0.1"], env="ALLOWED_HOSTS")


class FileSettings(BaseSettings):
    """
    文件处理配置
    """
    # 上传配置
    upload_dir: str = Field(default="data/uploads", env="UPLOAD_DIR")
    processed_dir: str = Field(default="data/processed", env="PROCESSED_DIR")
    temp_dir: str = Field(default="data/temp", env="TEMP_DIR")
    
    # 文件限制
    max_file_size: int = Field(default=100 * 1024 * 1024, env="MAX_FILE_SIZE")  # 100MB
    allowed_extensions: List[str] = Field(
        default=[".pdf", ".docx", ".txt", ".md", ".html", ".csv", ".xlsx"],
        env="ALLOWED_EXTENSIONS"
    )
    
    # 处理配置
    chunk_size: int = Field(default=1000, env="CHUNK_SIZE")
    chunk_overlap: int = Field(default=200, env="CHUNK_OVERLAP")
    max_chunks_per_document: int = Field(default=1000, env="MAX_CHUNKS_PER_DOCUMENT")


class MonitoringSettings(BaseSettings):
    """
    监控配置
    """
    # 指标配置
    enable_metrics: bool = Field(default=True, env="ENABLE_METRICS")
    metrics_port: int = Field(default=9090, env="METRICS_PORT")
    
    # 日志配置
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    log_format: str = Field(default="json", env="LOG_FORMAT")
    log_file: Optional[str] = Field(default="logs/app.log", env="LOG_FILE")
    log_rotation: str = Field(default="1 day", env="LOG_ROTATION")
    log_retention: str = Field(default="30 days", env="LOG_RETENTION")
    
    # 健康检查配置
    health_check_interval: int = Field(default=30, env="HEALTH_CHECK_INTERVAL")
    health_check_timeout: int = Field(default=10, env="HEALTH_CHECK_TIMEOUT")


class Settings(BaseSettings):
    """
    主配置类
    
    整合所有配置模块，提供统一的配置接口
    """
    # 基础配置
    app_name: str = Field(default="智能文档问答系统", env="APP_NAME")
    version: str = Field(default="1.0.0", env="VERSION")
    description: str = Field(default="基于LangChain和FastAPI的智能文档问答系统", env="DESCRIPTION")
    
    # 环境配置
    environment: str = Field(default="development", env="ENVIRONMENT")
    debug: bool = Field(default=True, env="DEBUG")
    testing: bool = Field(default=False, env="TESTING")
    
    # 服务器配置
    host: str = Field(default="0.0.0.0", env="HOST")
    port: int = Field(default=8000, env="PORT")
    workers: int = Field(default=1, env="WORKERS")
    
    # 功能开关
    enable_rate_limiting: bool = Field(default=True, env="ENABLE_RATE_LIMITING")
    enable_caching: bool = Field(default=True, env="ENABLE_CACHING")
    enable_async_tasks: bool = Field(default=True, env="ENABLE_ASYNC_TASKS")
    
    # 子配置
    database: DatabaseSettings = DatabaseSettings()
    redis: RedisSettings = RedisSettings()
    ai: AISettings = AISettings()
    vectordb: VectorDBSettings = VectorDBSettings()
    security: SecuritySettings = SecuritySettings()
    files: FileSettings = FileSettings()
    monitoring: MonitoringSettings = MonitoringSettings()
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        
    @validator("environment")
    def validate_environment(cls, v):
        allowed = ["development", "testing", "staging", "production"]
        if v not in allowed:
            raise ValueError(f"environment must be one of {allowed}")
        return v
    
    @validator("workers")
    def validate_workers(cls, v, values):
        if values.get("environment") == "production" and v < 2:
            raise ValueError("production environment should have at least 2 workers")
        return v
    
    @property
    def is_development(self) -> bool:
        """是否为开发环境"""
        return self.environment == "development"
    
    @property
    def is_production(self) -> bool:
        """是否为生产环境"""
        return self.environment == "production"
    
    @property
    def is_testing(self) -> bool:
        """是否为测试环境"""
        return self.environment == "testing" or self.testing
    
    def load_from_yaml(self, config_file: Union[str, Path]) -> None:
        """
        从YAML文件加载配置
        
        Args:
            config_file: 配置文件路径
        """
        config_path = Path(config_file)
        if not config_path.exists():
            raise FileNotFoundError(f"配置文件不存在: {config_path}")
        
        with open(config_path, 'r', encoding='utf-8') as f:
            config_data = yaml.safe_load(f)
        
        # 更新配置
        for key, value in config_data.items():
            if hasattr(self, key):
                if isinstance(getattr(self, key), BaseSettings):
                    # 更新子配置
                    sub_config = getattr(self, key)
                    for sub_key, sub_value in value.items():
                        if hasattr(sub_config, sub_key):
                            setattr(sub_config, sub_key, sub_value)
                else:
                    setattr(self, key, value)
    
    def to_dict(self) -> Dict[str, Any]:
        """
        转换为字典格式
        
        Returns:
            Dict[str, Any]: 配置字典
        """
        result = {}
        for field_name, field_value in self.__dict__.items():
            if isinstance(field_value, BaseSettings):
                result[field_name] = field_value.dict()
            else:
                result[field_name] = field_value
        return result


@lru_cache()
def get_settings() -> Settings:
    """
    获取配置实例（单例模式）
    
    Returns:
        Settings: 配置实例
    """
    settings = Settings()
    
    # 尝试加载配置文件
    config_file = os.getenv("CONFIG_FILE", "config/config.yaml")
    config_path = Path(config_file)
    
    if config_path.exists():
        try:
            settings.load_from_yaml(config_path)
        except Exception as e:
            print(f"警告：加载配置文件失败 {config_path}: {e}")
    
    return settings


# 导出常用配置
settings = get_settings()

# 兼容性别名
DATABASE_URL = settings.database.database_url
ASYNC_DATABASE_URL = settings.database.async_database_url
REDIS_URL = settings.redis.redis_url
CHROMA_URL = settings.vectordb.chroma_url