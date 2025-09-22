"""用户API测试

测试用户管理相关的API接口，包括用户信息查询、更新、删除等功能。
"""

import pytest
from fastapi import status
from httpx import AsyncClient
from sqlalchemy.orm import Session

from src.models.user import User


class TestUsersAPI:
    """用户API测试类"""
    
    @pytest.mark.asyncio
    async def test_get_user_profile(self, async_client: AsyncClient, auth_headers: dict, test_user: User):
        """测试获取用户资料"""
        response = await async_client.get(f"/api/v1/users/{test_user.id}", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == str(test_user.id)
        assert data["username"] == test_user.username
        assert data["email"] == test_user.email
        assert data["full_name"] == test_user.full_name
        assert "password" not in data
        assert "hashed_password" not in data
    
    @pytest.mark.asyncio
    async def test_get_user_profile_not_found(self, async_client: AsyncClient, auth_headers: dict):
        """测试获取不存在的用户资料"""
        import uuid
        non_existent_id = uuid.uuid4()
        
        response = await async_client.get(f"/api/v1/users/{non_existent_id}", headers=auth_headers)
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
        data = response.json()
        assert "用户不存在" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_get_user_profile_without_auth(self, async_client: AsyncClient, test_user: User):
        """测试未认证获取用户资料"""
        response = await async_client.get(f"/api/v1/users/{test_user.id}")
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    @pytest.mark.asyncio
    async def test_update_user_profile_success(self, async_client: AsyncClient, auth_headers: dict, 
                                             test_user: User, db_session: Session):
        """测试更新用户资料成功"""
        update_data = {
            "full_name": "Updated Full Name",
            "bio": "Updated bio information",
            "location": "Updated Location"
        }
        
        response = await async_client.put(f"/api/v1/users/{test_user.id}", 
                                         json=update_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["full_name"] == update_data["full_name"]
        assert data["bio"] == update_data["bio"]
        assert data["location"] == update_data["location"]
        
        # 验证数据库中的数据已更新
        db_session.refresh(test_user)
        assert test_user.full_name == update_data["full_name"]
    
    @pytest.mark.asyncio
    async def test_update_user_profile_partial(self, async_client: AsyncClient, auth_headers: dict, 
                                              test_user: User, db_session: Session):
        """测试部分更新用户资料"""
        update_data = {
            "full_name": "Partially Updated Name"
        }
        
        response = await async_client.put(f"/api/v1/users/{test_user.id}", 
                                         json=update_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["full_name"] == update_data["full_name"]
        assert data["email"] == test_user.email  # 其他字段保持不变
    
    @pytest.mark.asyncio
    async def test_update_user_profile_forbidden(self, async_client: AsyncClient, auth_headers: dict, 
                                                db_session: Session):
        """测试更新其他用户资料被禁止"""
        # 创建另一个用户
        other_user = User(
            username="otheruser",
            email="other@example.com",
            hashed_password="hashedpassword",
            full_name="Other User"
        )
        db_session.add(other_user)
        db_session.commit()
        db_session.refresh(other_user)
        
        update_data = {
            "full_name": "Unauthorized Update"
        }
        
        response = await async_client.put(f"/api/v1/users/{other_user.id}", 
                                         json=update_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
        data = response.json()
        assert "权限不足" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_update_user_profile_invalid_data(self, async_client: AsyncClient, auth_headers: dict, test_user: User):
        """测试更新用户资料无效数据"""
        update_data = {
            "email": "invalid-email-format",  # 无效邮箱格式
            "username": "a",  # 用户名太短
        }
        
        response = await async_client.put(f"/api/v1/users/{test_user.id}", 
                                         json=update_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    @pytest.mark.asyncio
    async def test_delete_user_success(self, async_client: AsyncClient, auth_headers: dict, 
                                      test_user: User, db_session: Session):
        """测试删除用户成功"""
        response = await async_client.delete(f"/api/v1/users/{test_user.id}", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "用户删除成功" in data["message"]
        
        # 验证用户已被软删除
        db_session.refresh(test_user)
        assert test_user.is_deleted is True
        assert test_user.deleted_at is not None
    
    @pytest.mark.asyncio
    async def test_delete_user_forbidden(self, async_client: AsyncClient, auth_headers: dict, 
                                        db_session: Session):
        """测试删除其他用户被禁止"""
        # 创建另一个用户
        other_user = User(
            username="otheruser2",
            email="other2@example.com",
            hashed_password="hashedpassword",
            full_name="Other User 2"
        )
        db_session.add(other_user)
        db_session.commit()
        db_session.refresh(other_user)
        
        response = await async_client.delete(f"/api/v1/users/{other_user.id}", headers=auth_headers)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
        data = response.json()
        assert "权限不足" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_get_users_list_admin(self, async_client: AsyncClient, admin_auth_headers: dict, 
                                       test_user: User, test_superuser: User):
        """测试管理员获取用户列表"""
        response = await async_client.get("/api/v1/users/", headers=admin_auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert "page" in data
        assert "size" in data
        assert len(data["items"]) >= 2  # 至少包含测试用户和超级用户
        
        # 验证用户数据结构
        user_data = data["items"][0]
        assert "id" in user_data
        assert "username" in user_data
        assert "email" in user_data
        assert "password" not in user_data
    
    @pytest.mark.asyncio
    async def test_get_users_list_forbidden(self, async_client: AsyncClient, auth_headers: dict):
        """测试普通用户获取用户列表被禁止"""
        response = await async_client.get("/api/v1/users/", headers=auth_headers)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
        data = response.json()
        assert "权限不足" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_get_users_list_with_pagination(self, async_client: AsyncClient, admin_auth_headers: dict):
        """测试分页获取用户列表"""
        # 测试第一页
        response = await async_client.get("/api/v1/users/?page=1&size=1", headers=admin_auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["page"] == 1
        assert data["size"] == 1
        assert len(data["items"]) <= 1
    
    @pytest.mark.asyncio
    async def test_get_users_list_with_search(self, async_client: AsyncClient, admin_auth_headers: dict, test_user: User):
        """测试搜索用户列表"""
        response = await async_client.get(f"/api/v1/users/?search={test_user.username}", 
                                         headers=admin_auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data["items"]) >= 1
        
        # 验证搜索结果包含目标用户
        usernames = [user["username"] for user in data["items"]]
        assert test_user.username in usernames
    
    @pytest.mark.asyncio
    async def test_admin_update_user(self, async_client: AsyncClient, admin_auth_headers: dict, 
                                    test_user: User, db_session: Session):
        """测试管理员更新用户信息"""
        update_data = {
            "is_active": False,
            "is_superuser": True,
            "full_name": "Admin Updated Name"
        }
        
        response = await async_client.put(f"/api/v1/users/{test_user.id}/admin", 
                                         json=update_data, headers=admin_auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["is_active"] == update_data["is_active"]
        assert data["is_superuser"] == update_data["is_superuser"]
        assert data["full_name"] == update_data["full_name"]
        
        # 验证数据库中的数据已更新
        db_session.refresh(test_user)
        assert test_user.is_active == update_data["is_active"]
        assert test_user.is_superuser == update_data["is_superuser"]
    
    @pytest.mark.asyncio
    async def test_admin_update_user_forbidden(self, async_client: AsyncClient, auth_headers: dict, test_user: User):
        """测试普通用户管理员更新被禁止"""
        update_data = {
            "is_active": False
        }
        
        response = await async_client.put(f"/api/v1/users/{test_user.id}/admin", 
                                         json=update_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    @pytest.mark.asyncio
    async def test_admin_delete_user(self, async_client: AsyncClient, admin_auth_headers: dict, 
                                    db_session: Session):
        """测试管理员删除用户"""
        # 创建要删除的用户
        user_to_delete = User(
            username="usertodelete",
            email="delete@example.com",
            hashed_password="hashedpassword",
            full_name="User To Delete"
        )
        db_session.add(user_to_delete)
        db_session.commit()
        db_session.refresh(user_to_delete)
        
        response = await async_client.delete(f"/api/v1/users/{user_to_delete.id}/admin", 
                                            headers=admin_auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "用户删除成功" in data["message"]
        
        # 验证用户已被软删除
        db_session.refresh(user_to_delete)
        assert user_to_delete.is_deleted is True
    
    @pytest.mark.asyncio
    async def test_get_user_statistics(self, async_client: AsyncClient, admin_auth_headers: dict):
        """测试获取用户统计信息"""
        response = await async_client.get("/api/v1/users/statistics", headers=admin_auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "total_users" in data
        assert "active_users" in data
        assert "inactive_users" in data
        assert "superusers" in data
        assert "new_users_today" in data
        assert "new_users_this_week" in data
        assert "new_users_this_month" in data
    
    @pytest.mark.asyncio
    async def test_get_user_statistics_forbidden(self, async_client: AsyncClient, auth_headers: dict):
        """测试普通用户获取统计信息被禁止"""
        response = await async_client.get("/api/v1/users/statistics", headers=auth_headers)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    @pytest.mark.asyncio
    async def test_upload_user_avatar(self, async_client: AsyncClient, auth_headers: dict, 
                                     test_user: User, sample_files: dict):
        """测试上传用户头像"""
        # 模拟图片文件
        with open(sample_files["txt"], "rb") as f:  # 使用文本文件模拟
            files = {"avatar": ("avatar.jpg", f, "image/jpeg")}
            response = await async_client.post(f"/api/v1/users/{test_user.id}/avatar", 
                                              files=files, headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "avatar_url" in data
        assert "message" in data
        assert "头像上传成功" in data["message"]
    
    @pytest.mark.asyncio
    async def test_upload_user_avatar_invalid_file(self, async_client: AsyncClient, auth_headers: dict, test_user: User):
        """测试上传无效头像文件"""
        # 模拟无效文件
        files = {"avatar": ("invalid.txt", b"invalid content", "text/plain")}
        response = await async_client.post(f"/api/v1/users/{test_user.id}/avatar", 
                                          files=files, headers=auth_headers)
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        data = response.json()
        assert "不支持的文件类型" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_get_user_activity_log(self, async_client: AsyncClient, auth_headers: dict, test_user: User):
        """测试获取用户活动日志"""
        response = await async_client.get(f"/api/v1/users/{test_user.id}/activity", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "items" in data
        assert "total" in data
        
        # 如果有活动记录，验证数据结构
        if data["items"]:
            activity = data["items"][0]
            assert "id" in activity
            assert "action" in activity
            assert "timestamp" in activity
            assert "details" in activity


@pytest.mark.integration
class TestUsersIntegration:
    """用户集成测试类"""
    
    @pytest.mark.asyncio
    async def test_user_lifecycle(self, async_client: AsyncClient, admin_auth_headers: dict):
        """测试用户完整生命周期"""
        # 1. 管理员创建用户
        user_data = {
            "username": "lifecycleuser",
            "email": "lifecycle@example.com",
            "password": "lifecyclepassword123",
            "full_name": "Lifecycle User"
        }
        
        create_response = await async_client.post("/api/v1/auth/register", json=user_data)
        assert create_response.status_code == status.HTTP_201_CREATED
        user_id = create_response.json()["id"]
        
        # 2. 获取用户信息
        get_response = await async_client.get(f"/api/v1/users/{user_id}", headers=admin_auth_headers)
        assert get_response.status_code == status.HTTP_200_OK
        
        # 3. 更新用户信息
        update_data = {"full_name": "Updated Lifecycle User"}
        update_response = await async_client.put(f"/api/v1/users/{user_id}/admin", 
                                                json=update_data, headers=admin_auth_headers)
        assert update_response.status_code == status.HTTP_200_OK
        
        # 4. 禁用用户
        disable_data = {"is_active": False}
        disable_response = await async_client.put(f"/api/v1/users/{user_id}/admin", 
                                                 json=disable_data, headers=admin_auth_headers)
        assert disable_response.status_code == status.HTTP_200_OK
        
        # 5. 删除用户
        delete_response = await async_client.delete(f"/api/v1/users/{user_id}/admin", 
                                                   headers=admin_auth_headers)
        assert delete_response.status_code == status.HTTP_200_OK
    
    @pytest.mark.asyncio
    async def test_user_permissions_cascade(self, async_client: AsyncClient, db_session: Session):
        """测试用户权限级联"""
        # 创建普通用户
        normal_user = User(
            username="normaluser",
            email="normal@example.com",
            hashed_password="hashedpassword",
            full_name="Normal User",
            is_superuser=False
        )
        db_session.add(normal_user)
        db_session.commit()
        
        # 创建管理员用户
        admin_user = User(
            username="adminuser",
            email="admin2@example.com",
            hashed_password="hashedpassword",
            full_name="Admin User",
            is_superuser=True
        )
        db_session.add(admin_user)
        db_session.commit()
        
        # 测试权限级联效果
        from src.core.security import create_access_token
        from datetime import timedelta
        
        # 普通用户令牌
        normal_token = create_access_token(
            data={"sub": str(normal_user.id)},
            expires_delta=timedelta(hours=1)
        )
        normal_headers = {"Authorization": f"Bearer {normal_token}"}
        
        # 管理员令牌
        admin_token = create_access_token(
            data={"sub": str(admin_user.id)},
            expires_delta=timedelta(hours=1)
        )
        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        
        # 普通用户不能访问用户列表
        normal_response = await async_client.get("/api/v1/users/", headers=normal_headers)
        assert normal_response.status_code == status.HTTP_403_FORBIDDEN
        
        # 管理员可以访问用户列表
        admin_response = await async_client.get("/api/v1/users/", headers=admin_headers)
        assert admin_response.status_code == status.HTTP_200_OK