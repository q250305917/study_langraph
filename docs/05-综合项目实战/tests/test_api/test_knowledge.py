"""知识库API测试

测试知识库管理相关的API接口，包括知识库创建、查询、更新、删除，文档管理等功能。
"""

import pytest
import json
from fastapi import status
from httpx import AsyncClient
from sqlalchemy.orm import Session
from unittest.mock import patch, AsyncMock

from src.models.knowledge_base import KnowledgeBase
from src.models.document import Document
from src.models.user import User


class TestKnowledgeBaseAPI:
    """知识库API测试类"""
    
    @pytest.mark.asyncio
    async def test_create_knowledge_base_success(self, async_client: AsyncClient, auth_headers: dict, 
                                                test_user: User):
        """测试创建知识库成功"""
        kb_data = {
            "name": "Test Knowledge Base",
            "description": "A test knowledge base",
            "tags": ["test", "knowledge"],
            "is_public": False
        }
        
        response = await async_client.post("/api/v1/knowledge-bases/", 
                                           json=kb_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["name"] == kb_data["name"]
        assert data["description"] == kb_data["description"]
        assert set(data["tags"]) == set(kb_data["tags"])
        assert data["is_public"] == kb_data["is_public"]
        assert data["user_id"] == str(test_user.id)
        assert data["document_count"] == 0
    
    @pytest.mark.asyncio
    async def test_create_knowledge_base_without_auth(self, async_client: AsyncClient):
        """测试未认证创建知识库"""
        kb_data = {
            "name": "Unauthorized KB",
            "description": "Should not be created"
        }
        
        response = await async_client.post("/api/v1/knowledge-bases/", json=kb_data)
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    @pytest.mark.asyncio
    async def test_create_knowledge_base_invalid_data(self, async_client: AsyncClient, auth_headers: dict):
        """测试创建知识库无效数据"""
        kb_data = {
            "name": "",  # 空名称
            "description": "Invalid KB"
        }
        
        response = await async_client.post("/api/v1/knowledge-bases/", 
                                           json=kb_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    @pytest.mark.asyncio
    async def test_get_knowledge_bases_list(self, async_client: AsyncClient, auth_headers: dict, 
                                           test_knowledge_base: KnowledgeBase):
        """测试获取知识库列表"""
        response = await async_client.get("/api/v1/knowledge-bases/", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert "page" in data
        assert "size" in data
        assert len(data["items"]) >= 1
        
        # 验证知识库数据结构
        kb_data = data["items"][0]
        assert "id" in kb_data
        assert "name" in kb_data
        assert "description" in kb_data
        assert "document_count" in kb_data
        assert "created_at" in kb_data
    
    @pytest.mark.asyncio
    async def test_get_knowledge_bases_list_with_filters(self, async_client: AsyncClient, 
                                                        auth_headers: dict, test_knowledge_base: KnowledgeBase):
        """测试带过滤条件的知识库列表"""
        # 按标签过滤
        response = await async_client.get("/api/v1/knowledge-bases/?tags=test", headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        
        # 按公开状态过滤
        response = await async_client.get("/api/v1/knowledge-bases/?is_public=false", headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        
        # 搜索
        response = await async_client.get(f"/api/v1/knowledge-bases/?search={test_knowledge_base.name}", 
                                         headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data["items"]) >= 1
    
    @pytest.mark.asyncio
    async def test_get_knowledge_bases_list_pagination(self, async_client: AsyncClient, auth_headers: dict):
        """测试知识库列表分页"""
        response = await async_client.get("/api/v1/knowledge-bases/?page=1&size=5", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["page"] == 1
        assert data["size"] == 5
        assert len(data["items"]) <= 5
    
    @pytest.mark.asyncio
    async def test_get_knowledge_base_detail(self, async_client: AsyncClient, auth_headers: dict, 
                                            test_knowledge_base: KnowledgeBase):
        """测试获取知识库详情"""
        response = await async_client.get(f"/api/v1/knowledge-bases/{test_knowledge_base.id}", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == str(test_knowledge_base.id)
        assert data["name"] == test_knowledge_base.name
        assert data["description"] == test_knowledge_base.description
        assert data["is_public"] == test_knowledge_base.is_public
        assert "document_count" in data
        assert "created_at" in data
        assert "updated_at" in data
    
    @pytest.mark.asyncio
    async def test_get_knowledge_base_detail_not_found(self, async_client: AsyncClient, auth_headers: dict):
        """测试获取不存在的知识库详情"""
        import uuid
        non_existent_id = uuid.uuid4()
        
        response = await async_client.get(f"/api/v1/knowledge-bases/{non_existent_id}", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
        data = response.json()
        assert "知识库不存在" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_get_knowledge_base_detail_forbidden(self, async_client: AsyncClient, auth_headers: dict, 
                                                      db_session: Session):
        """测试获取其他用户私有知识库详情被禁止"""
        # 创建其他用户
        other_user = User(
            username="otheruser",
            email="other@example.com",
            hashed_password="hashedpassword",
            full_name="Other User"
        )
        db_session.add(other_user)
        db_session.commit()
        
        # 创建其他用户的私有知识库
        other_kb = KnowledgeBase(
            name="Other User KB",
            description="Private knowledge base",
            is_public=False,
            user_id=other_user.id
        )
        db_session.add(other_kb)
        db_session.commit()
        
        response = await async_client.get(f"/api/v1/knowledge-bases/{other_kb.id}", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
        data = response.json()
        assert "权限不足" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_get_public_knowledge_base(self, async_client: AsyncClient, auth_headers: dict, 
                                            db_session: Session):
        """测试获取公开知识库"""
        # 创建其他用户
        other_user = User(
            username="publicuser",
            email="public@example.com",
            hashed_password="hashedpassword",
            full_name="Public User"
        )
        db_session.add(other_user)
        db_session.commit()
        
        # 创建公开知识库
        public_kb = KnowledgeBase(
            name="Public KB",
            description="Public knowledge base",
            is_public=True,
            user_id=other_user.id
        )
        db_session.add(public_kb)
        db_session.commit()
        
        response = await async_client.get(f"/api/v1/knowledge-bases/{public_kb.id}", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["name"] == "Public KB"
        assert data["is_public"] is True
    
    @pytest.mark.asyncio
    async def test_update_knowledge_base_success(self, async_client: AsyncClient, auth_headers: dict, 
                                                test_knowledge_base: KnowledgeBase, db_session: Session):
        """测试更新知识库成功"""
        update_data = {
            "name": "Updated KB Name",
            "description": "Updated description",
            "tags": ["updated", "test"],
            "is_public": True
        }
        
        response = await async_client.put(f"/api/v1/knowledge-bases/{test_knowledge_base.id}", 
                                         json=update_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["name"] == update_data["name"]
        assert data["description"] == update_data["description"]
        assert set(data["tags"]) == set(update_data["tags"])
        assert data["is_public"] == update_data["is_public"]
        
        # 验证数据库中的数据已更新
        db_session.refresh(test_knowledge_base)
        assert test_knowledge_base.name == update_data["name"]
        assert test_knowledge_base.description == update_data["description"]
        assert test_knowledge_base.is_public == update_data["is_public"]
    
    @pytest.mark.asyncio
    async def test_update_knowledge_base_forbidden(self, async_client: AsyncClient, auth_headers: dict, 
                                                  db_session: Session):
        """测试更新其他用户知识库被禁止"""
        # 创建其他用户的知识库
        other_user = User(
            username="otheruser2",
            email="other2@example.com",
            hashed_password="hashedpassword",
            full_name="Other User 2"
        )
        db_session.add(other_user)
        db_session.commit()
        
        other_kb = KnowledgeBase(
            name="Other User KB 2",
            description="Should not be updated",
            user_id=other_user.id
        )
        db_session.add(other_kb)
        db_session.commit()
        
        update_data = {"name": "Unauthorized Update"}
        
        response = await async_client.put(f"/api/v1/knowledge-bases/{other_kb.id}", 
                                         json=update_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    @pytest.mark.asyncio
    async def test_delete_knowledge_base_success(self, async_client: AsyncClient, auth_headers: dict, 
                                                test_knowledge_base: KnowledgeBase, db_session: Session):
        """测试删除知识库成功"""
        with patch('src.services.knowledge_service.KnowledgeService.delete_knowledge_base') as mock_delete:
            mock_delete.return_value = AsyncMock()
            
            response = await async_client.delete(f"/api/v1/knowledge-bases/{test_knowledge_base.id}", 
                                                 headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "知识库删除成功" in data["message"]
        
        # 验证知识库已被软删除
        db_session.refresh(test_knowledge_base)
        assert test_knowledge_base.is_deleted is True
        assert test_knowledge_base.deleted_at is not None
    
    @pytest.mark.asyncio
    async def test_delete_knowledge_base_forbidden(self, async_client: AsyncClient, auth_headers: dict, 
                                                  db_session: Session):
        """测试删除其他用户知识库被禁止"""
        # 创建其他用户的知识库
        other_user = User(
            username="otheruser3",
            email="other3@example.com",
            hashed_password="hashedpassword",
            full_name="Other User 3"
        )
        db_session.add(other_user)
        db_session.commit()
        
        other_kb = KnowledgeBase(
            name="Other User KB 3",
            description="Should not be deleted",
            user_id=other_user.id
        )
        db_session.add(other_kb)
        db_session.commit()
        
        response = await async_client.delete(f"/api/v1/knowledge-bases/{other_kb.id}", 
                                            headers=auth_headers)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    @pytest.mark.asyncio
    async def test_add_document_to_knowledge_base(self, async_client: AsyncClient, auth_headers: dict, 
                                                 test_knowledge_base: KnowledgeBase, test_document: Document):
        """测试向知识库添加文档"""
        add_data = {"document_ids": [str(test_document.id)]}
        
        with patch('src.services.knowledge_service.KnowledgeService.add_documents') as mock_add:
            mock_add.return_value = AsyncMock()
            
            response = await async_client.post(f"/api/v1/knowledge-bases/{test_knowledge_base.id}/documents", 
                                              json=add_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "文档添加成功" in data["message"]
        assert data["added_count"] == 1
    
    @pytest.mark.asyncio
    async def test_add_document_to_knowledge_base_not_found(self, async_client: AsyncClient, 
                                                           auth_headers: dict, test_knowledge_base: KnowledgeBase):
        """测试向知识库添加不存在的文档"""
        import uuid
        non_existent_doc_id = uuid.uuid4()
        add_data = {"document_ids": [str(non_existent_doc_id)]}
        
        response = await async_client.post(f"/api/v1/knowledge-bases/{test_knowledge_base.id}/documents", 
                                          json=add_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
        data = response.json()
        assert "文档不存在" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_remove_document_from_knowledge_base(self, async_client: AsyncClient, auth_headers: dict, 
                                                      test_knowledge_base: KnowledgeBase, test_document: Document):
        """测试从知识库移除文档"""
        remove_data = {"document_ids": [str(test_document.id)]}
        
        with patch('src.services.knowledge_service.KnowledgeService.remove_documents') as mock_remove:
            mock_remove.return_value = AsyncMock()
            
            response = await async_client.delete(f"/api/v1/knowledge-bases/{test_knowledge_base.id}/documents", 
                                                 json=remove_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "文档移除成功" in data["message"]
        assert data["removed_count"] == 1
    
    @pytest.mark.asyncio
    async def test_get_knowledge_base_documents(self, async_client: AsyncClient, auth_headers: dict, 
                                               test_knowledge_base: KnowledgeBase):
        """测试获取知识库文档列表"""
        response = await async_client.get(f"/api/v1/knowledge-bases/{test_knowledge_base.id}/documents", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert "page" in data
        assert "size" in data
    
    @pytest.mark.asyncio
    async def test_get_knowledge_base_documents_with_pagination(self, async_client: AsyncClient, 
                                                               auth_headers: dict, test_knowledge_base: KnowledgeBase):
        """测试分页获取知识库文档列表"""
        response = await async_client.get(f"/api/v1/knowledge-bases/{test_knowledge_base.id}/documents?page=1&size=5", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["page"] == 1
        assert data["size"] == 5
        assert len(data["items"]) <= 5
    
    @pytest.mark.asyncio
    async def test_search_knowledge_base(self, async_client: AsyncClient, auth_headers: dict, 
                                        test_knowledge_base: KnowledgeBase):
        """测试搜索知识库"""
        search_data = {
            "query": "test query",
            "limit": 10,
            "include_metadata": True
        }
        
        with patch('src.services.search_service.SearchService.search_knowledge_base') as mock_search:
            mock_search.return_value = {
                "results": [
                    {
                        "document_id": "doc-123",
                        "content": "Test content",
                        "score": 0.95,
                        "metadata": {"page": 1}
                    }
                ],
                "total": 1
            }
            
            response = await async_client.post(f"/api/v1/knowledge-bases/{test_knowledge_base.id}/search", 
                                              json=search_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "results" in data
        assert "total" in data
        assert len(data["results"]) >= 1
    
    @pytest.mark.asyncio
    async def test_get_knowledge_base_statistics(self, async_client: AsyncClient, auth_headers: dict, 
                                                 test_knowledge_base: KnowledgeBase):
        """测试获取知识库统计信息"""
        response = await async_client.get(f"/api/v1/knowledge-bases/{test_knowledge_base.id}/statistics", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "document_count" in data
        assert "total_size" in data
        assert "document_types" in data
        assert "recent_activity" in data
        assert "search_stats" in data
    
    @pytest.mark.asyncio
    async def test_export_knowledge_base(self, async_client: AsyncClient, auth_headers: dict, 
                                        test_knowledge_base: KnowledgeBase):
        """测试导出知识库"""
        export_data = {
            "format": "json",
            "include_documents": True,
            "include_metadata": True
        }
        
        with patch('src.services.knowledge_service.KnowledgeService.export_knowledge_base') as mock_export:
            mock_export.return_value = {
                "export_url": "https://example.com/exports/kb-123.json",
                "expires_at": "2024-01-01T00:00:00Z"
            }
            
            response = await async_client.post(f"/api/v1/knowledge-bases/{test_knowledge_base.id}/export", 
                                              json=export_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "export_url" in data
        assert "expires_at" in data
        assert "message" in data
        assert "导出任务已创建" in data["message"]
    
    @pytest.mark.asyncio
    async def test_import_knowledge_base(self, async_client: AsyncClient, auth_headers: dict, 
                                        sample_files: dict):
        """测试导入知识库"""
        with open(sample_files["txt"], "rb") as f:
            files = {"file": ("import_data.json", f, "application/json")}
            data = {
                "name": "Imported KB",
                "description": "Imported from file",
                "merge_strategy": "replace"
            }
            
            with patch('src.services.knowledge_service.KnowledgeService.import_knowledge_base') as mock_import:
                mock_import.return_value = AsyncMock()
                
                response = await async_client.post("/api/v1/knowledge-bases/import", 
                                                   files=files, data=data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert "导入任务已创建" in data["message"]
        assert "task_id" in data
    
    @pytest.mark.asyncio
    async def test_clone_knowledge_base(self, async_client: AsyncClient, auth_headers: dict, 
                                       test_knowledge_base: KnowledgeBase):
        """测试克隆知识库"""
        clone_data = {
            "name": "Cloned KB",
            "description": "Cloned from original",
            "include_documents": True
        }
        
        with patch('src.services.knowledge_service.KnowledgeService.clone_knowledge_base') as mock_clone:
            mock_clone.return_value = AsyncMock()
            
            response = await async_client.post(f"/api/v1/knowledge-bases/{test_knowledge_base.id}/clone", 
                                              json=clone_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["name"] == clone_data["name"]
        assert data["description"] == clone_data["description"]
        assert "克隆成功" in data["message"]


@pytest.mark.integration
class TestKnowledgeBaseIntegration:
    """知识库集成测试类"""
    
    @pytest.mark.asyncio
    async def test_knowledge_base_lifecycle(self, async_client: AsyncClient, auth_headers: dict, 
                                           test_document: Document):
        """测试知识库完整生命周期"""
        # 1. 创建知识库
        kb_data = {
            "name": "Lifecycle KB",
            "description": "Testing complete lifecycle",
            "tags": ["lifecycle", "test"],
            "is_public": False
        }
        
        create_response = await async_client.post("/api/v1/knowledge-bases/", 
                                                  json=kb_data, headers=auth_headers)
        assert create_response.status_code == status.HTTP_201_CREATED
        kb_id = create_response.json()["id"]
        
        # 2. 添加文档到知识库
        add_data = {"document_ids": [str(test_document.id)]}
        
        with patch('src.services.knowledge_service.KnowledgeService.add_documents') as mock_add:
            mock_add.return_value = AsyncMock()
            
            add_response = await async_client.post(f"/api/v1/knowledge-bases/{kb_id}/documents", 
                                                  json=add_data, headers=auth_headers)
        assert add_response.status_code == status.HTTP_200_OK
        
        # 3. 搜索知识库
        search_data = {"query": "test", "limit": 5}
        
        with patch('src.services.search_service.SearchService.search_knowledge_base') as mock_search:
            mock_search.return_value = {"results": [], "total": 0}
            
            search_response = await async_client.post(f"/api/v1/knowledge-bases/{kb_id}/search", 
                                                     json=search_data, headers=auth_headers)
        assert search_response.status_code == status.HTTP_200_OK
        
        # 4. 获取统计信息
        stats_response = await async_client.get(f"/api/v1/knowledge-bases/{kb_id}/statistics", 
                                               headers=auth_headers)
        assert stats_response.status_code == status.HTTP_200_OK
        
        # 5. 更新知识库
        update_data = {"description": "Updated lifecycle description"}
        update_response = await async_client.put(f"/api/v1/knowledge-bases/{kb_id}", 
                                                json=update_data, headers=auth_headers)
        assert update_response.status_code == status.HTTP_200_OK
        
        # 6. 删除知识库
        with patch('src.services.knowledge_service.KnowledgeService.delete_knowledge_base') as mock_delete:
            mock_delete.return_value = AsyncMock()
            
            delete_response = await async_client.delete(f"/api/v1/knowledge-bases/{kb_id}", 
                                                       headers=auth_headers)
        assert delete_response.status_code == status.HTTP_200_OK
    
    @pytest.mark.asyncio
    async def test_knowledge_base_document_management(self, async_client: AsyncClient, auth_headers: dict, 
                                                     db_session: Session, test_user: User):
        """测试知识库文档管理集成"""
        # 创建知识库
        kb_data = {"name": "Document Management KB", "description": "Testing document management"}
        create_response = await async_client.post("/api/v1/knowledge-bases/", 
                                                  json=kb_data, headers=auth_headers)
        kb_id = create_response.json()["id"]
        
        # 创建多个测试文档
        documents = []
        for i in range(3):
            doc = Document(
                title=f"Test Document {i}",
                file_name=f"test_{i}.txt",
                file_path=f"/path/to/test_{i}.txt",
                file_type="text/plain",
                file_size=1024,
                user_id=test_user.id
            )
            db_session.add(doc)
            documents.append(doc)
        
        db_session.commit()
        
        # 批量添加文档
        document_ids = [str(doc.id) for doc in documents]
        add_data = {"document_ids": document_ids}
        
        with patch('src.services.knowledge_service.KnowledgeService.add_documents') as mock_add:
            mock_add.return_value = AsyncMock()
            
            add_response = await async_client.post(f"/api/v1/knowledge-bases/{kb_id}/documents", 
                                                  json=add_data, headers=auth_headers)
        assert add_response.status_code == status.HTTP_200_OK
        assert add_response.json()["added_count"] == 3
        
        # 获取文档列表
        list_response = await async_client.get(f"/api/v1/knowledge-bases/{kb_id}/documents", 
                                              headers=auth_headers)
        assert list_response.status_code == status.HTTP_200_OK
        
        # 移除部分文档
        remove_data = {"document_ids": document_ids[:2]}
        
        with patch('src.services.knowledge_service.KnowledgeService.remove_documents') as mock_remove:
            mock_remove.return_value = AsyncMock()
            
            remove_response = await async_client.delete(f"/api/v1/knowledge-bases/{kb_id}/documents", 
                                                       json=remove_data, headers=auth_headers)
        assert remove_response.status_code == status.HTTP_200_OK
        assert remove_response.json()["removed_count"] == 2
    
    @pytest.mark.asyncio
    async def test_knowledge_base_permissions_and_sharing(self, async_client: AsyncClient, 
                                                         db_session: Session):
        """测试知识库权限和共享集成"""
        # 创建两个用户
        user1 = User(
            username="kbuser1",
            email="kbuser1@example.com",
            hashed_password="hashedpassword",
            full_name="KB User One"
        )
        user2 = User(
            username="kbuser2",
            email="kbuser2@example.com",
            hashed_password="hashedpassword",
            full_name="KB User Two"
        )
        db_session.add_all([user1, user2])
        db_session.commit()
        
        # 创建认证令牌
        from src.core.security import create_access_token
        from datetime import timedelta
        
        user1_token = create_access_token(
            data={"sub": str(user1.id)},
            expires_delta=timedelta(hours=1)
        )
        user1_headers = {"Authorization": f"Bearer {user1_token}"}
        
        user2_token = create_access_token(
            data={"sub": str(user2.id)},
            expires_delta=timedelta(hours=1)
        )
        user2_headers = {"Authorization": f"Bearer {user2_token}"}
        
        # 用户1创建私有知识库
        private_kb_data = {"name": "Private KB", "description": "Private knowledge base", "is_public": False}
        private_response = await async_client.post("/api/v1/knowledge-bases/", 
                                                  json=private_kb_data, headers=user1_headers)
        private_kb_id = private_response.json()["id"]
        
        # 用户1创建公开知识库
        public_kb_data = {"name": "Public KB", "description": "Public knowledge base", "is_public": True}
        public_response = await async_client.post("/api/v1/knowledge-bases/", 
                                                 json=public_kb_data, headers=user1_headers)
        public_kb_id = public_response.json()["id"]
        
        # 用户2不能访问用户1的私有知识库
        private_access_response = await async_client.get(f"/api/v1/knowledge-bases/{private_kb_id}", 
                                                         headers=user2_headers)
        assert private_access_response.status_code == status.HTTP_403_FORBIDDEN
        
        # 用户2可以访问用户1的公开知识库
        public_access_response = await async_client.get(f"/api/v1/knowledge-bases/{public_kb_id}", 
                                                        headers=user2_headers)
        assert public_access_response.status_code == status.HTTP_200_OK
        
        # 用户2不能修改用户1的知识库
        update_data = {"description": "Unauthorized update"}
        update_response = await async_client.put(f"/api/v1/knowledge-bases/{public_kb_id}", 
                                                json=update_data, headers=user2_headers)
        assert update_response.status_code == status.HTTP_403_FORBIDDEN
        
        # 用户2可以搜索公开知识库
        search_data = {"query": "test", "limit": 5}
        
        with patch('src.services.search_service.SearchService.search_knowledge_base') as mock_search:
            mock_search.return_value = {"results": [], "total": 0}
            
            search_response = await async_client.post(f"/api/v1/knowledge-bases/{public_kb_id}/search", 
                                                     json=search_data, headers=user2_headers)
        assert search_response.status_code == status.HTTP_200_OK