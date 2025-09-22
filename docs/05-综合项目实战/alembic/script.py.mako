"""${message}

迁移ID: ${up_revision}
创建时间: ${create_date}
${"下级迁移: " + down_revision if down_revision else ""}
${"分支标签: " + branch_labels if branch_labels else ""}
${"依赖: " + depends_on if depends_on else ""}
"""

from alembic import op
import sqlalchemy as sa
${imports if imports else ""}

# 迁移标识信息
revision = ${repr(up_revision)}
down_revision = ${repr(down_revision)}
branch_labels = ${repr(branch_labels)}
depends_on = ${repr(depends_on)}


def upgrade() -> None:
    """升级数据库结构
    
    执行数据库结构的升级操作，包括：
    - 创建新表
    - 添加新列
    - 创建索引
    - 添加约束
    - 数据迁移
    """
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    """降级数据库结构
    
    回滚数据库结构的变更，包括：
    - 删除表
    - 删除列
    - 删除索引
    - 删除约束
    - 数据回滚
    """
    ${downgrades if downgrades else "pass"}


# 辅助函数
def create_table_with_common_columns(table_name: str, *columns):
    """创建包含通用列的表
    
    Args:
        table_name: 表名
        *columns: 额外的列定义
    """
    op.create_table(
        table_name,
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', sa.UUID(), nullable=True),
        sa.Column('updated_by', sa.UUID(), nullable=True),
        sa.Column('is_deleted', sa.Boolean(), nullable=False, default=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        *columns,
        sa.PrimaryKeyConstraint('id'),
        sa.Index(f'ix_{table_name}_created_at', 'created_at'),
        sa.Index(f'ix_{table_name}_updated_at', 'updated_at'),
        sa.Index(f'ix_{table_name}_is_deleted', 'is_deleted'),
    )


def add_common_columns(table_name: str):
    """为现有表添加通用列
    
    Args:
        table_name: 表名
    """
    with op.batch_alter_table(table_name) as batch_op:
        batch_op.add_column(sa.Column('created_at', sa.DateTime(timezone=True), nullable=False))
        batch_op.add_column(sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False))
        batch_op.add_column(sa.Column('created_by', sa.UUID(), nullable=True))
        batch_op.add_column(sa.Column('updated_by', sa.UUID(), nullable=True))
        batch_op.add_column(sa.Column('is_deleted', sa.Boolean(), nullable=False, default=False))
        batch_op.add_column(sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True))
        
        # 添加索引
        batch_op.create_index(f'ix_{table_name}_created_at', ['created_at'])
        batch_op.create_index(f'ix_{table_name}_updated_at', ['updated_at'])
        batch_op.create_index(f'ix_{table_name}_is_deleted', ['is_deleted'])


def create_enum_type(enum_name: str, values: list):
    """创建枚举类型
    
    Args:
        enum_name: 枚举类型名称
        values: 枚举值列表
    """
    enum_type = sa.Enum(*values, name=enum_name)
    enum_type.create(op.get_bind())
    return enum_type


def drop_enum_type(enum_name: str):
    """删除枚举类型
    
    Args:
        enum_name: 枚举类型名称
    """
    enum_type = sa.Enum(name=enum_name)
    enum_type.drop(op.get_bind())


def create_full_text_index(table_name: str, column_name: str, index_name: str = None):
    """创建全文搜索索引
    
    Args:
        table_name: 表名
        column_name: 列名
        index_name: 索引名称
    """
    if index_name is None:
        index_name = f'ix_{table_name}_{column_name}_fulltext'
    
    # PostgreSQL全文搜索索引
    op.execute(f"""
        CREATE INDEX {index_name} ON {table_name} 
        USING gin(to_tsvector('english', {column_name}))
    """)


def drop_full_text_index(index_name: str):
    """删除全文搜索索引
    
    Args:
        index_name: 索引名称
    """
    op.drop_index(index_name)


def add_foreign_key_with_cascade(table_name: str, column_name: str, 
                                 referenced_table: str, referenced_column: str = 'id',
                                 constraint_name: str = None):
    """添加带级联删除的外键约束
    
    Args:
        table_name: 表名
        column_name: 列名
        referenced_table: 引用的表名
        referenced_column: 引用的列名
        constraint_name: 约束名称
    """
    if constraint_name is None:
        constraint_name = f'fk_{table_name}_{column_name}_{referenced_table}'
    
    op.create_foreign_key(
        constraint_name,
        table_name,
        referenced_table,
        [column_name],
        [referenced_column],
        ondelete='CASCADE'
    )


def create_trigger_updated_at(table_name: str):
    """创建自动更新updated_at字段的触发器
    
    Args:
        table_name: 表名
    """
    # PostgreSQL触发器
    op.execute(f"""
        CREATE OR REPLACE FUNCTION update_updated_at_column()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.updated_at = CURRENT_TIMESTAMP;
            RETURN NEW;
        END;
        $$ language 'plpgsql';
        
        CREATE TRIGGER update_{table_name}_updated_at
            BEFORE UPDATE ON {table_name}
            FOR EACH ROW
            EXECUTE FUNCTION update_updated_at_column();
    """)


def drop_trigger_updated_at(table_name: str):
    """删除updated_at字段的触发器
    
    Args:
        table_name: 表名
    """
    op.execute(f"DROP TRIGGER IF EXISTS update_{table_name}_updated_at ON {table_name}")
    op.execute("DROP FUNCTION IF EXISTS update_updated_at_column()")


# 数据迁移辅助函数
def migrate_data(source_table: str, target_table: str, column_mapping: dict):
    """数据迁移辅助函数
    
    Args:
        source_table: 源表名
        target_table: 目标表名
        column_mapping: 列映射字典 {source_column: target_column}
    """
    connection = op.get_bind()
    
    # 构建查询
    source_columns = list(column_mapping.keys())
    target_columns = list(column_mapping.values())
    
    select_sql = f"SELECT {', '.join(source_columns)} FROM {source_table}"
    insert_sql = f"INSERT INTO {target_table} ({', '.join(target_columns)}) VALUES ({', '.join(['%s'] * len(target_columns))})"
    
    # 执行迁移
    result = connection.execute(select_sql)
    for row in result:
        connection.execute(insert_sql, row)


def backup_table_data(table_name: str, backup_table_name: str = None):
    """备份表数据
    
    Args:
        table_name: 原表名
        backup_table_name: 备份表名
    """
    if backup_table_name is None:
        backup_table_name = f"{table_name}_backup"
    
    op.execute(f"CREATE TABLE {backup_table_name} AS SELECT * FROM {table_name}")


def restore_table_data(table_name: str, backup_table_name: str):
    """恢复表数据
    
    Args:
        table_name: 目标表名
        backup_table_name: 备份表名
    """
    op.execute(f"DELETE FROM {table_name}")
    op.execute(f"INSERT INTO {table_name} SELECT * FROM {backup_table_name}")
    op.execute(f"DROP TABLE {backup_table_name}")