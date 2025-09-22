"""用户模型测试

测试用户模型的核心功能，包括用户创建、验证、权限管理等。
"""

import pytest
from datetime import datetime, timedelta
from sqlalchemy.exc import IntegrityError
from passlib.context import CryptContext

from src.models.user import User, UserRole, UserStatus
from src.core.security import verify_password, get_password_hash
from tests.conftest import TestDatabase


class TestUserModel:
    """用户模型测试类"""
    
    @pytest.fixture
    def sample_user_data(self):
        """创建示例用户数据"""
        return {
            "username": "testuser",
            "email": "test@example.com",
            "password": "SecurePassword123!",
            "full_name": "测试用户",
            "phone": "+8613800138000",
            "role": UserRole.USER,
            "status": UserStatus.ACTIVE
        }
    
    @pytest.fixture
    def admin_user_data(self):
        """创建管理员用户数据"""
        return {
            "username": "admin",
            "email": "admin@example.com",
            "password": "AdminPassword123!",
            "full_name": "管理员",
            "role": UserRole.ADMIN,
            "status": UserStatus.ACTIVE
        }
    
    @pytest.mark.asyncio
    async def test_create_user_success(self, db_session, sample_user_data):
        """测试创建用户成功"""
        # 创建用户
        user = User(
            username=sample_user_data["username"],
            email=sample_user_data["email"],
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name=sample_user_data["full_name"],
            phone=sample_user_data["phone"],
            role=sample_user_data["role"],
            status=sample_user_data["status"]
        )
        
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        # 验证用户属性
        assert user.id is not None
        assert user.username == sample_user_data["username"]
        assert user.email == sample_user_data["email"]
        assert user.full_name == sample_user_data["full_name"]
        assert user.phone == sample_user_data["phone"]
        assert user.role == sample_user_data["role"]
        assert user.status == sample_user_data["status"]
        assert user.is_active is True
        assert user.is_verified is False
        assert user.created_at is not None
        assert user.updated_at is not None
        
        # 验证密码哈希
        assert user.hashed_password != sample_user_data["password"]
        assert verify_password(sample_user_data["password"], user.hashed_password)
    
    @pytest.mark.asyncio
    async def test_create_user_duplicate_username(self, db_session, sample_user_data):
        """测试创建重复用户名的用户"""
        # 创建第一个用户
        user1 = User(
            username=sample_user_data["username"],
            email="user1@example.com",
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name="用户1"
        )
        db_session.add(user1)
        await db_session.commit()
        
        # 尝试创建相同用户名的用户
        user2 = User(
            username=sample_user_data["username"],  # 相同用户名
            email="user2@example.com",
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name="用户2"
        )
        db_session.add(user2)
        
        # 应该抛出完整性错误
        with pytest.raises(IntegrityError):
            await db_session.commit()
    
    @pytest.mark.asyncio
    async def test_create_user_duplicate_email(self, db_session, sample_user_data):
        """测试创建重复邮箱的用户"""
        # 创建第一个用户
        user1 = User(
            username="user1",
            email=sample_user_data["email"],
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name="用户1"
        )
        db_session.add(user1)
        await db_session.commit()
        
        # 尝试创建相同邮箱的用户
        user2 = User(
            username="user2",
            email=sample_user_data["email"],  # 相同邮箱
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name="用户2"
        )
        db_session.add(user2)
        
        # 应该抛出完整性错误
        with pytest.raises(IntegrityError):
            await db_session.commit()
    
    @pytest.mark.asyncio
    async def test_user_password_verification(self, db_session, sample_user_data):
        """测试用户密码验证"""
        user = User(
            username=sample_user_data["username"],
            email=sample_user_data["email"],
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name=sample_user_data["full_name"]
        )
        
        # 验证正确密码
        assert user.verify_password(sample_user_data["password"]) is True
        
        # 验证错误密码
        assert user.verify_password("WrongPassword") is False
        assert user.verify_password("") is False
        assert user.verify_password(None) is False
    
    @pytest.mark.asyncio
    async def test_user_set_password(self, db_session, sample_user_data):
        """测试用户设置密码"""
        user = User(
            username=sample_user_data["username"],
            email=sample_user_data["email"],
            full_name=sample_user_data["full_name"]
        )
        
        # 设置密码
        new_password = "NewPassword123!"
        user.set_password(new_password)
        
        # 验证新密码
        assert user.verify_password(new_password) is True
        assert user.verify_password(sample_user_data["password"]) is False
        
        # 验证密码已哈希
        assert user.hashed_password != new_password
    
    @pytest.mark.asyncio
    async def test_user_role_permissions(self, db_session, sample_user_data, admin_user_data):
        """测试用户角色权限"""
        # 创建普通用户
        user = User(
            username=sample_user_data["username"],
            email=sample_user_data["email"],
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name=sample_user_data["full_name"],
            role=UserRole.USER
        )
        
        # 创建管理员用户
        admin = User(
            username=admin_user_data["username"],
            email=admin_user_data["email"],
            hashed_password=get_password_hash(admin_user_data["password"]),
            full_name=admin_user_data["full_name"],
            role=UserRole.ADMIN
        )
        
        # 验证角色权限
        assert user.is_admin() is False
        assert user.is_user() is True
        
        assert admin.is_admin() is True
        assert admin.is_user() is False
        
        # 验证权限检查
        assert user.has_permission("read_own_data") is True
        assert user.has_permission("admin_access") is False
        
        assert admin.has_permission("read_own_data") is True
        assert admin.has_permission("admin_access") is True
        assert admin.has_permission("manage_users") is True
    
    @pytest.mark.asyncio
    async def test_user_status_management(self, db_session, sample_user_data):
        """测试用户状态管理"""
        user = User(
            username=sample_user_data["username"],
            email=sample_user_data["email"],
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name=sample_user_data["full_name"],
            status=UserStatus.ACTIVE
        )
        
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        # 验证初始状态
        assert user.status == UserStatus.ACTIVE
        assert user.is_active is True
        
        # 停用用户
        user.deactivate()
        assert user.status == UserStatus.INACTIVE
        assert user.is_active is False
        assert user.deactivated_at is not None
        
        # 重新激活用户
        user.activate()
        assert user.status == UserStatus.ACTIVE
        assert user.is_active is True
        assert user.deactivated_at is None
        
        # 封禁用户
        user.ban(reason="违反用户协议")
        assert user.status == UserStatus.BANNED
        assert user.is_active is False
        assert user.banned_at is not None
        assert user.ban_reason == "违反用户协议"
    
    @pytest.mark.asyncio
    async def test_user_verification(self, db_session, sample_user_data):
        """测试用户验证"""
        user = User(
            username=sample_user_data["username"],
            email=sample_user_data["email"],
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name=sample_user_data["full_name"]
        )
        
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        # 验证初始状态
        assert user.is_verified is False
        assert user.verified_at is None
        
        # 验证用户
        user.verify()
        assert user.is_verified is True
        assert user.verified_at is not None
        
        # 取消验证
        user.unverify()
        assert user.is_verified is False
        assert user.verified_at is None
    
    @pytest.mark.asyncio
    async def test_user_profile_update(self, db_session, sample_user_data):
        """测试用户资料更新"""
        user = User(
            username=sample_user_data["username"],
            email=sample_user_data["email"],
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name=sample_user_data["full_name"]
        )
        
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        original_updated_at = user.updated_at
        
        # 更新用户资料
        new_profile_data = {
            "full_name": "更新的姓名",
            "phone": "+8613900139000",
            "bio": "这是我的个人简介",
            "location": "北京市",
            "website": "https://example.com"
        }
        
        user.update_profile(**new_profile_data)
        
        # 验证更新
        assert user.full_name == new_profile_data["full_name"]
        assert user.phone == new_profile_data["phone"]
        assert user.bio == new_profile_data["bio"]
        assert user.location == new_profile_data["location"]
        assert user.website == new_profile_data["website"]
        assert user.updated_at > original_updated_at
    
    @pytest.mark.asyncio
    async def test_user_avatar_management(self, db_session, sample_user_data):
        """测试用户头像管理"""
        user = User(
            username=sample_user_data["username"],
            email=sample_user_data["email"],
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name=sample_user_data["full_name"]
        )
        
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        # 验证初始状态
        assert user.avatar_url is None
        
        # 设置头像
        avatar_url = "https://example.com/avatars/user123.jpg"
        user.set_avatar(avatar_url)
        assert user.avatar_url == avatar_url
        
        # 移除头像
        user.remove_avatar()
        assert user.avatar_url is None
    
    @pytest.mark.asyncio
    async def test_user_login_tracking(self, db_session, sample_user_data):
        """测试用户登录跟踪"""
        user = User(
            username=sample_user_data["username"],
            email=sample_user_data["email"],
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name=sample_user_data["full_name"]
        )
        
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        # 验证初始状态
        assert user.last_login_at is None
        assert user.login_count == 0
        
        # 记录登录
        login_ip = "192.168.1.100"
        user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        
        user.record_login(ip_address=login_ip, user_agent=user_agent)
        
        assert user.last_login_at is not None
        assert user.login_count == 1
        assert user.last_login_ip == login_ip
        assert user.last_user_agent == user_agent
        
        # 再次登录
        user.record_login(ip_address="192.168.1.101")
        assert user.login_count == 2
        assert user.last_login_ip == "192.168.1.101"
    
    @pytest.mark.asyncio
    async def test_user_password_reset(self, db_session, sample_user_data):
        """测试用户密码重置"""
        user = User(
            username=sample_user_data["username"],
            email=sample_user_data["email"],
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name=sample_user_data["full_name"]
        )
        
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        # 验证初始状态
        assert user.password_reset_token is None
        assert user.password_reset_expires is None
        
        # 生成密码重置令牌
        token = user.generate_password_reset_token()
        
        assert user.password_reset_token is not None
        assert user.password_reset_expires is not None
        assert user.password_reset_expires > datetime.utcnow()
        assert token == user.password_reset_token
        
        # 验证令牌
        assert user.verify_password_reset_token(token) is True
        assert user.verify_password_reset_token("invalid_token") is False
        
        # 重置密码
        new_password = "NewResetPassword123!"
        user.reset_password(token, new_password)
        
        assert user.verify_password(new_password) is True
        assert user.verify_password(sample_user_data["password"]) is False
        assert user.password_reset_token is None
        assert user.password_reset_expires is None
    
    @pytest.mark.asyncio
    async def test_user_password_reset_expired_token(self, db_session, sample_user_data):
        """测试过期的密码重置令牌"""
        user = User(
            username=sample_user_data["username"],
            email=sample_user_data["email"],
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name=sample_user_data["full_name"]
        )
        
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        # 生成过期的令牌
        token = user.generate_password_reset_token()
        user.password_reset_expires = datetime.utcnow() - timedelta(hours=1)  # 设置为过期
        
        # 验证过期令牌
        assert user.verify_password_reset_token(token) is False
        
        # 尝试使用过期令牌重置密码
        with pytest.raises(ValueError, match="密码重置令牌已过期"):
            user.reset_password(token, "NewPassword123!")
    
    @pytest.mark.asyncio
    async def test_user_email_verification(self, db_session, sample_user_data):
        """测试用户邮箱验证"""
        user = User(
            username=sample_user_data["username"],
            email=sample_user_data["email"],
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name=sample_user_data["full_name"]
        )
        
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        # 验证初始状态
        assert user.email_verification_token is None
        assert user.email_verification_expires is None
        assert user.is_verified is False
        
        # 生成邮箱验证令牌
        token = user.generate_email_verification_token()
        
        assert user.email_verification_token is not None
        assert user.email_verification_expires is not None
        assert user.email_verification_expires > datetime.utcnow()
        assert token == user.email_verification_token
        
        # 验证邮箱
        result = user.verify_email(token)
        
        assert result is True
        assert user.is_verified is True
        assert user.verified_at is not None
        assert user.email_verification_token is None
        assert user.email_verification_expires is None
    
    @pytest.mark.asyncio
    async def test_user_preferences(self, db_session, sample_user_data):
        """测试用户偏好设置"""
        user = User(
            username=sample_user_data["username"],
            email=sample_user_data["email"],
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name=sample_user_data["full_name"]
        )
        
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        # 验证初始偏好设置
        assert user.preferences == {}
        
        # 设置偏好
        preferences = {
            "language": "zh-CN",
            "timezone": "Asia/Shanghai",
            "theme": "dark",
            "notifications": {
                "email": True,
                "push": False,
                "sms": True
            },
            "privacy": {
                "profile_public": False,
                "show_email": False
            }
        }
        
        user.update_preferences(preferences)
        assert user.preferences == preferences
        
        # 获取特定偏好
        assert user.get_preference("language") == "zh-CN"
        assert user.get_preference("theme") == "dark"
        assert user.get_preference("nonexistent") is None
        assert user.get_preference("nonexistent", "default") == "default"
        
        # 设置单个偏好
        user.set_preference("language", "en-US")
        assert user.get_preference("language") == "en-US"
    
    @pytest.mark.asyncio
    async def test_user_activity_tracking(self, db_session, sample_user_data):
        """测试用户活动跟踪"""
        user = User(
            username=sample_user_data["username"],
            email=sample_user_data["email"],
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name=sample_user_data["full_name"]
        )
        
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        # 验证初始状态
        assert user.last_activity_at is None
        
        # 更新活动时间
        user.update_last_activity()
        assert user.last_activity_at is not None
        
        # 检查是否在线
        assert user.is_online() is True
        
        # 模拟离线状态（超过5分钟无活动）
        user.last_activity_at = datetime.utcnow() - timedelta(minutes=6)
        assert user.is_online() is False
    
    @pytest.mark.asyncio
    async def test_user_soft_delete(self, db_session, sample_user_data):
        """测试用户软删除"""
        user = User(
            username=sample_user_data["username"],
            email=sample_user_data["email"],
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name=sample_user_data["full_name"]
        )
        
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        # 验证初始状态
        assert user.deleted_at is None
        assert user.is_deleted is False
        
        # 软删除用户
        user.soft_delete()
        assert user.deleted_at is not None
        assert user.is_deleted is True
        assert user.status == UserStatus.DELETED
        
        # 恢复用户
        user.restore()
        assert user.deleted_at is None
        assert user.is_deleted is False
        assert user.status == UserStatus.ACTIVE
    
    @pytest.mark.asyncio
    async def test_user_serialization(self, db_session, sample_user_data):
        """测试用户序列化"""
        user = User(
            username=sample_user_data["username"],
            email=sample_user_data["email"],
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name=sample_user_data["full_name"],
            phone=sample_user_data["phone"],
            role=sample_user_data["role"],
            status=sample_user_data["status"]
        )
        
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        # 测试公开信息序列化
        public_data = user.to_dict(include_private=False)
        
        assert "id" in public_data
        assert "username" in public_data
        assert "full_name" in public_data
        assert "avatar_url" in public_data
        assert "created_at" in public_data
        
        # 不应包含敏感信息
        assert "hashed_password" not in public_data
        assert "email" not in public_data
        assert "phone" not in public_data
        
        # 测试私有信息序列化
        private_data = user.to_dict(include_private=True)
        
        assert "email" in private_data
        assert "phone" in private_data
        assert "role" in private_data
        assert "status" in private_data
        
        # 仍不应包含密码哈希
        assert "hashed_password" not in private_data
    
    @pytest.mark.asyncio
    async def test_user_search_and_filtering(self, db_session):
        """测试用户搜索和过滤"""
        # 创建多个测试用户
        users_data = [
            {
                "username": "alice",
                "email": "alice@example.com",
                "full_name": "Alice Smith",
                "role": UserRole.USER,
                "status": UserStatus.ACTIVE
            },
            {
                "username": "bob",
                "email": "bob@example.com",
                "full_name": "Bob Johnson",
                "role": UserRole.ADMIN,
                "status": UserStatus.ACTIVE
            },
            {
                "username": "charlie",
                "email": "charlie@example.com",
                "full_name": "Charlie Brown",
                "role": UserRole.USER,
                "status": UserStatus.INACTIVE
            }
        ]
        
        for user_data in users_data:
            user = User(
                username=user_data["username"],
                email=user_data["email"],
                hashed_password=get_password_hash("password123"),
                full_name=user_data["full_name"],
                role=user_data["role"],
                status=user_data["status"]
            )
            db_session.add(user)
        
        await db_session.commit()
        
        # 测试按角色过滤
        admin_users = await db_session.execute(
            db_session.query(User).filter(User.role == UserRole.ADMIN)
        )
        admin_users = admin_users.scalars().all()
        assert len(admin_users) == 1
        assert admin_users[0].username == "bob"
        
        # 测试按状态过滤
        active_users = await db_session.execute(
            db_session.query(User).filter(User.status == UserStatus.ACTIVE)
        )
        active_users = active_users.scalars().all()
        assert len(active_users) == 2
        
        # 测试按姓名搜索
        search_users = await db_session.execute(
            db_session.query(User).filter(User.full_name.ilike("%Smith%"))
        )
        search_users = search_users.scalars().all()
        assert len(search_users) == 1
        assert search_users[0].username == "alice"
    
    @pytest.mark.asyncio
    async def test_user_relationships(self, db_session, sample_user_data):
        """测试用户关联关系"""
        user = User(
            username=sample_user_data["username"],
            email=sample_user_data["email"],
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name=sample_user_data["full_name"]
        )
        
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        # 验证关联关系存在（这些关系在实际模型中定义）
        assert hasattr(user, 'documents')  # 用户的文档
        assert hasattr(user, 'knowledge_bases')  # 用户的知识库
        assert hasattr(user, 'conversations')  # 用户的对话
        assert hasattr(user, 'workflows')  # 用户的工作流
        
        # 初始状态下关联集合应为空
        assert len(user.documents) == 0
        assert len(user.knowledge_bases) == 0
        assert len(user.conversations) == 0
        assert len(user.workflows) == 0
    
    def test_user_model_validation(self):
        """测试用户模型验证"""
        # 测试必需字段
        with pytest.raises(TypeError):
            User()  # 缺少必需参数
        
        # 测试邮箱格式验证
        user = User(
            username="testuser",
            email="invalid-email",
            hashed_password="hashed_password",
            full_name="Test User"
        )
        
        # 邮箱格式验证应该在数据库层或应用层处理
        # 这里只是确保模型可以创建
        assert user.email == "invalid-email"
    
    def test_user_string_representation(self, sample_user_data):
        """测试用户字符串表示"""
        user = User(
            username=sample_user_data["username"],
            email=sample_user_data["email"],
            hashed_password=get_password_hash(sample_user_data["password"]),
            full_name=sample_user_data["full_name"]
        )
        
        # 测试 __str__ 方法
        assert str(user) == f"User({sample_user_data['username']})"
        
        # 测试 __repr__ 方法
        repr_str = repr(user)
        assert "User" in repr_str
        assert sample_user_data["username"] in repr_str
        assert sample_user_data["email"] in repr_str