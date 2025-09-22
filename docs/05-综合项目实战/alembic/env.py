"""Alembic环境配置文件

智能文档问答系统数据库迁移环境配置。
处理数据库连接、模型导入和迁移执行。
"""

import asyncio
import os
from logging.config import fileConfig
from typing import Any, Dict

from sqlalchemy import engine_from_config, pool
from sqlalchemy.ext.asyncio import AsyncEngine
from alembic import context

# 导入应用配置和模型
try:
    from src.core.config import get_settings
    from src.models.database import Base
    settings = get_settings()
except ImportError:
    # 如果无法导入，使用默认配置
    settings = None
    Base = None

# Alembic配置对象
config = context.config

# 设置日志配置
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# 设置目标元数据
if Base is not None:
    target_metadata = Base.metadata
else:
    target_metadata = None


def get_database_url() -> str:
    """获取数据库连接URL
    
    Returns:
        数据库连接URL字符串
    """
    # 优先使用环境变量
    database_url = os.getenv('DATABASE_URL')
    
    if database_url:
        return database_url
    
    # 使用配置文件中的URL
    if settings:
        return settings.DATABASE_URL
    
    # 从alembic配置中获取
    return config.get_main_option("sqlalchemy.url")


def include_object(object, name: str, type_: str, reflected: bool, compare_to: Any) -> bool:
    """决定是否在迁移中包含特定对象
    
    Args:
        object: 数据库对象
        name: 对象名称
        type_: 对象类型
        reflected: 是否为反射对象
        compare_to: 比较对象
        
    Returns:
        是否包含该对象
    """
    # 排除特定表
    excluded_tables = {
        'spatial_ref_sys',  # PostGIS系统表
        'alembic_version',  # Alembic版本表
    }
    
    if type_ == "table" and name in excluded_tables:
        return False
    
    # 排除临时表
    if type_ == "table" and name.startswith("temp_"):
        return False
    
    return True


def process_revision_directives(context, revision, directives):
    """处理修订指令
    
    Args:
        context: Alembic上下文
        revision: 修订版本
        directives: 指令列表
    """
    # 如果没有变更，不生成迁移文件
    if getattr(config.cmd_opts, 'autogenerate', False):
        script = directives[0]
        if script.upgrade_ops.is_empty():
            directives[:] = []


def get_engine_config() -> Dict[str, Any]:
    """获取数据库引擎配置
    
    Returns:
        引擎配置字典
    """
    config_dict = {
        'sqlalchemy.url': get_database_url(),
        'sqlalchemy.poolclass': pool.NullPool,
    }
    
    # 根据环境设置不同的配置
    environment = os.getenv('ENVIRONMENT', 'development')
    
    if environment == 'development':
        config_dict.update({
            'sqlalchemy.echo': 'false',
            'sqlalchemy.pool_size': '5',
            'sqlalchemy.max_overflow': '10',
        })
    elif environment == 'production':
        config_dict.update({
            'sqlalchemy.echo': 'false',
            'sqlalchemy.pool_size': '20',
            'sqlalchemy.max_overflow': '30',
            'sqlalchemy.pool_timeout': '30',
            'sqlalchemy.pool_recycle': '3600',
        })
    
    return config_dict


def run_migrations_offline() -> None:
    """在离线模式下运行迁移
    
    这种模式下不需要创建Engine，只需要URL即可。
    通过调用context.execute()生成SQL脚本。
    """
    url = get_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_object=include_object,
        process_revision_directives=process_revision_directives,
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    """执行迁移的核心函数
    
    Args:
        connection: 数据库连接
    """
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        include_object=include_object,
        process_revision_directives=process_revision_directives,
        compare_type=True,
        compare_server_default=True,
        # 渲染项目时的配置
        render_as_batch=True,
        # 事务配置
        transaction_per_migration=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """在在线模式下运行迁移
    
    这种模式下需要创建Engine并关联连接。
    """
    # 获取引擎配置
    config_dict = get_engine_config()
    
    # 创建引擎
    connectable = engine_from_config(
        config_dict,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        do_run_migrations(connection)


async def run_async_migrations() -> None:
    """异步运行迁移
    
    用于支持异步数据库操作。
    """
    # 获取引擎配置
    config_dict = get_engine_config()
    
    # 创建异步引擎
    connectable = AsyncEngine(
        engine_from_config(
            config_dict,
            prefix="sqlalchemy.",
            poolclass=pool.NullPool,
        )
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations() -> None:
    """运行迁移的主入口函数"""
    # 检查是否为异步模式
    if os.getenv('ASYNC_DB', 'false').lower() == 'true':
        asyncio.run(run_async_migrations())
    else:
        if context.is_offline_mode():
            run_migrations_offline()
        else:
            run_migrations_online()


# 执行迁移
if __name__ == '__main__':
    run_migrations()
else:
    # 当作为模块导入时执行
    run_migrations()