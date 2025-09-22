#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文档管理API测试模块

测试文档上传、处理、搜索等功能，包括：
- 文档上传测试
- 文档列表和详情测试
- 文档搜索测试
- 文档删除测试
- 文档权限测试
- 文档处理状态测试
- 文档统计分析测试

作者: Assistant
创建时间: 2024-01-20
"""

import pytest
import json
from fastapi import status
from httpx import AsyncClient
from sqlalchemy.orm import Session
from unittest.mock import patch, AsyncMock

from src.models.document import Document
from src.models.user import User


class TestDocumentsAPI:
    """文档API测试类"""
    
    @pytest.mark.asyncio
    async def test_upload_document_success(self, async_client: AsyncClient, auth_headers: dict, 
                                          sample_files: dict, test_user: User):
        """测试上传文档成功"""
        with open(sample_files["txt"], "rb") as f:
            files = {"file": ("test_document.txt", f, "text/plain")}
            data = {
                "title": "Test Document",
                "description": "A test document for upload",
                "tags": json.dumps(["test", "document"])
            }
            
            with patch('src.services.document_service.DocumentService.process_document') as mock_process:
                mock_process.return_value = AsyncMock()
                
                response = await async_client.post("/api/v1/documents/upload", 
                                                   files=files, data=data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["title"] == "Test Document"
        assert data["description"] == "A test document for upload"
        assert "test" in data["tags"]
        assert "document" in data["tags"]
        assert data["status"] == "processing"
        assert data["user_id"] == str(test_user.id)
    
    @pytest.mark.asyncio
    async def test_upload_document_without_auth(self, async_client: AsyncClient, sample_files: dict):
        """测试未认证上传文档"""
        with open(sample_files["txt"], "rb") as f:
            files = {"file": ("test_document.txt", f, "text/plain")}
            data = {"title": "Test Document"}
            
            response = await async_client.post("/api/v1/documents/upload", 
                                               files=files, data=data)
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    @pytest.mark.asyncio
    async def test_upload_document_invalid_file_type(self, async_client: AsyncClient, auth_headers: dict):
        """测试上传不支持的文件类型"""
        files = {"file": ("test.exe", b"executable content", "application/x-executable")}
        data = {"title": "Invalid Document"}
        
        response = await async_client.post("/api/v1/documents/upload", 
                                           files=files, data=data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        data = response.json()
        assert "不支持的文件类型" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_upload_document_too_large(self, async_client: AsyncClient, auth_headers: dict):
        """测试上传文件过大"""
        # 模拟大文件
        large_content = b"x" * (50 * 1024 * 1024 + 1)  # 超过50MB
        files = {"file": ("large_file.txt", large_content, "text/plain")}
        data = {"title": "Large Document"}
        
        response = await async_client.post("/api/v1/documents/upload", 
                                           files=files, data=data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
        data = response.json()
        assert "文件大小超过限制" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_get_documents_list(self, async_client: AsyncClient, auth_headers: dict, 
                                     test_document: Document):
        """测试获取文档列表"""
        response = await async_client.get("/api/v1/documents/", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert "page" in data
        assert "size" in data
        assert len(data["items"]) >= 1
        
        # 验证文档数据结构
        doc_data = data["items"][0]
        assert "id" in doc_data
        assert "title" in doc_data
        assert "status" in doc_data
        assert "created_at" in doc_data
    
    @pytest.mark.asyncio
    async def test_get_documents_list_with_filters(self, async_client: AsyncClient, auth_headers: dict, 
                                                   test_document: Document):
        """测试带过滤条件的文档列表"""
        # 按状态过滤
        response = await async_client.get("/api/v1/documents/?status=completed", headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        
        # 按标签过滤
        response = await async_client.get("/api/v1/documents/?tags=test", headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        
        # 按文件类型过滤
        response = await async_client.get("/api/v1/documents/?file_type=text/plain", headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        
        # 搜索
        response = await async_client.get(f"/api/v1/documents/?search={test_document.title}", 
                                         headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data["items"]) >= 1
    
    @pytest.mark.asyncio
    async def test_get_documents_list_pagination(self, async_client: AsyncClient, auth_headers: dict):
        """测试文档列表分页"""
        response = await async_client.get("/api/v1/documents/?page=1&size=5", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["page"] == 1
        assert data["size"] == 5
        assert len(data["items"]) <= 5
    
    @pytest.mark.asyncio
    async def test_get_document_detail(self, async_client: AsyncClient, auth_headers: dict, 
                                      test_document: Document):
        """测试获取文档详情"""
        response = await async_client.get(f"/api/v1/documents/{test_document.id}", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == str(test_document.id)
        assert data["title"] == test_document.title
        assert data["description"] == test_document.description
        assert data["file_name"] == test_document.file_name
        assert data["file_type"] == test_document.file_type
        assert data["file_size"] == test_document.file_size
        assert data["status"] == test_document.status
    
    @pytest.mark.asyncio
    async def test_get_document_detail_not_found(self, async_client: AsyncClient, auth_headers: dict):
        """测试获取不存在的文档详情"""
        import uuid
        non_existent_id = uuid.uuid4()
        
        response = await async_client.get(f"/api/v1/documents/{non_existent_id}", headers=auth_headers)
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
        data = response.json()
        assert "文档不存在" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_get_document_detail_forbidden(self, async_client: AsyncClient, auth_headers: dict, 
                                                db_session: Session, test_user: User):
        """测试获取其他用户文档详情被禁止"""
        # 创建其他用户的文档
        other_user = User(
            username="otheruser",
            email="other@example.com",
            hashed_password="hashedpassword",
            full_name="Other User"
        )
        db_session.add(other_user)
        db_session.commit()
        
        other_document = Document(
            title="Other User Document",
            file_name="other.txt",
            file_path="/path/to/other.txt",
            file_type="text/plain",
            file_size=1024,
            user_id=other_user.id
        )
        db_session.add(other_document)
        db_session.commit()
        
        response = await async_client.get(f"/api/v1/documents/{other_document.id}", headers=auth_headers)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
        data = response.json()
        assert "权限不足" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_update_document_success(self, async_client: AsyncClient, auth_headers: dict, 
                                          test_document: Document, db_session: Session):
        """测试更新文档成功"""
        update_data = {
            "title": "Updated Document Title",
            "description": "Updated description",
            "tags": ["updated", "test"]
        }
        
        response = await async_client.put(f"/api/v1/documents/{test_document.id}", 
                                         json=update_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["title"] == update_data["title"]
        assert data["description"] == update_data["description"]
        assert set(data["tags"]) == set(update_data["tags"])
        
        # 验证数据库中的数据已更新
        db_session.refresh(test_document)
        assert test_document.title == update_data["title"]
        assert test_document.description == update_data["description"]
    
    @pytest.mark.asyncio
    async def test_update_document_forbidden(self, async_client: AsyncClient, auth_headers: dict, 
                                            db_session: Session):
        """测试更新其他用户文档被禁止"""
        # 创建其他用户的文档
        other_user = User(
            username="otheruser2",
            email="other2@example.com",
            hashed_password="hashedpassword",
            full_name="Other User 2"
        )
        db_session.add(other_user)
        db_session.commit()
        
        other_document = Document(
            title="Other User Document 2",
            file_name="other2.txt",
            file_path="/path/to/other2.txt",
            file_type="text/plain",
            file_size=1024,
            user_id=other_user.id
        )
        db_session.add(other_document)
        db_session.commit()
        
        update_data = {"title": "Unauthorized Update"}
        
        response = await async_client.put(f"/api/v1/documents/{other_document.id}", 
                                         json=update_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    @pytest.mark.asyncio
    async def test_delete_document_success(self, async_client: AsyncClient, auth_headers: dict, 
                                          test_document: Document, db_session: Session):
        """测试删除文档成功"""
        with patch('src.services.document_service.DocumentService.delete_document_files') as mock_delete:
            mock_delete.return_value = AsyncMock()
            
            response = await async_client.delete(f"/api/v1/documents/{test_document.id}", 
                                                 headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "文档删除成功" in data["message"]
        
        # 验证文档已被软删除
        db_session.refresh(test_document)
        assert test_document.is_deleted is True
        assert test_document.deleted_at is not None
    
    @pytest.mark.asyncio
    async def test_delete_document_forbidden(self, async_client: AsyncClient, auth_headers: dict, 
                                            db_session: Session):
        """测试删除其他用户文档被禁止"""
        # 创建其他用户的文档
        other_user = User(
            username="otheruser3",
            email="other3@example.com",
            hashed_password="hashedpassword",
            full_name="Other User 3"
        )
        db_session.add(other_user)
        db_session.commit()
        
        other_document = Document(
            title="Other User Document 3",
            file_name="other3.txt",
            file_path="/path/to/other3.txt",
            file_type="text/plain",
            file_size=1024,
            user_id=other_user.id
        )
        db_session.add(other_document)
        db_session.commit()
        
        response = await async_client.delete(f"/api/v1/documents/{other_document.id}", 
                                            headers=auth_headers)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    @pytest.mark.asyncio
    async def test_download_document(self, async_client: AsyncClient, auth_headers: dict, 
                                    test_document: Document):
        """测试下载文档"""
        with patch('src.services.document_service.DocumentService.get_document_content') as mock_content:
            mock_content.return_value = b"document content"
            
            response = await async_client.get(f"/api/v1/documents/{test_document.id}/download", 
                                             headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        assert response.headers["content-type"] == test_document.file_type
        assert "attachment" in response.headers["content-disposition"]
        assert test_document.file_name in response.headers["content-disposition"]
    
    @pytest.mark.asyncio
    async def test_get_document_content(self, async_client: AsyncClient, auth_headers: dict, 
                                       test_document: Document):
        """测试获取文档内容"""
        with patch('src.services.document_service.DocumentService.get_document_text') as mock_text:
            mock_text.return_value = "This is the document content."
            
            response = await async_client.get(f"/api/v1/documents/{test_document.id}/content", 
                                             headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "content" in data
        assert "metadata" in data
        assert data["content"] == "This is the document content."
    
    @pytest.mark.asyncio
    async def test_reprocess_document(self, async_client: AsyncClient, auth_headers: dict, 
                                     test_document: Document, db_session: Session):
        """测试重新处理文档"""
        with patch('src.services.document_service.DocumentService.reprocess_document') as mock_reprocess:
            mock_reprocess.return_value = AsyncMock()
            
            response = await async_client.post(f"/api/v1/documents/{test_document.id}/reprocess", 
                                              headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "文档重新处理已开始" in data["message"]
        
        # 验证文档状态已更新为处理中
        db_session.refresh(test_document)
        assert test_document.status == "processing"
    
    @pytest.mark.asyncio
    async def test_get_document_processing_status(self, async_client: AsyncClient, auth_headers: dict, 
                                                 test_document: Document):
        """测试获取文档处理状态"""
        response = await async_client.get(f"/api/v1/documents/{test_document.id}/status", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "status" in data
        assert "progress" in data
        assert "message" in data
        assert data["status"] == test_document.status
    
    @pytest.mark.asyncio
    async def test_get_document_statistics(self, async_client: AsyncClient, auth_headers: dict):
        """测试获取文档统计信息"""
        response = await async_client.get("/api/v1/documents/statistics", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "total_documents" in data
        assert "documents_by_status" in data
        assert "documents_by_type" in data
        assert "total_size" in data
        assert "recent_uploads" in data
    
    @pytest.mark.asyncio
    async def test_bulk_delete_documents(self, async_client: AsyncClient, auth_headers: dict, 
                                        db_session: Session, test_user: User):
        """测试批量删除文档"""
        # 创建多个测试文档
        documents = []
        for i in range(3):
            doc = Document(
                title=f"Bulk Delete Document {i}",
                file_name=f"bulk_{i}.txt",
                file_path=f"/path/to/bulk_{i}.txt",
                file_type="text/plain",
                file_size=1024,
                user_id=test_user.id
            )
            db_session.add(doc)
            documents.append(doc)
        
        db_session.commit()
        
        document_ids = [str(doc.id) for doc in documents]
        
        with patch('src.services.document_service.DocumentService.bulk_delete_documents') as mock_bulk_delete:
            mock_bulk_delete.return_value = AsyncMock()
            
            response = await async_client.delete("/api/v1/documents/bulk", 
                                                 json={"document_ids": document_ids}, 
                                                 headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "批量删除成功" in data["message"]
        assert data["deleted_count"] == 3
    
    @pytest.mark.asyncio
    async def test_search_documents(self, async_client: AsyncClient, auth_headers: dict, 
                                   test_document: Document):
        """测试搜索文档"""
        search_data = {
            "query": "test document",
            "filters": {
                "file_type": "text/plain",
                "status": "completed"
            },
            "limit": 10
        }
        
        with patch('src.services.search_service.SearchService.search_documents') as mock_search:
            mock_search.return_value = {
                "results": [
                    {
                        "document_id": str(test_document.id),
                        "title": test_document.title,
                        "score": 0.95,
                        "highlights": ["test document content"]
                    }
                ],
                "total": 1
            }
            
            response = await async_client.post("/api/v1/documents/search", 
                                              json=search_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "results" in data
        assert "total" in data
        assert len(data["results"]) >= 1
        assert data["results"][0]["document_id"] == str(test_document.id)


@pytest.mark.integration
class TestDocumentsIntegration:
    """文档集成测试类"""
    
    @pytest.mark.asyncio
    async def test_document_upload_and_processing_workflow(self, async_client: AsyncClient, 
                                                          auth_headers: dict, sample_files: dict):
        """测试文档上传和处理完整工作流"""
        # 1. 上传文档
        with open(sample_files["txt"], "rb") as f:
            files = {"file": ("workflow_test.txt", f, "text/plain")}
            data = {
                "title": "Workflow Test Document",
                "description": "Testing complete workflow",
                "tags": json.dumps(["workflow", "test"])
            }
            
            with patch('src.services.document_service.DocumentService.process_document') as mock_process:
                mock_process.return_value = AsyncMock()
                
                upload_response = await async_client.post("/api/v1/documents/upload", 
                                                          files=files, data=data, headers=auth_headers)
        
        assert upload_response.status_code == status.HTTP_201_CREATED
        document_id = upload_response.json()["id"]
        
        # 2. 检查处理状态
        status_response = await async_client.get(f"/api/v1/documents/{document_id}/status", 
                                                headers=auth_headers)
        assert status_response.status_code == status.HTTP_200_OK
        
        # 3. 获取文档详情
        detail_response = await async_client.get(f"/api/v1/documents/{document_id}", 
                                                headers=auth_headers)
        assert detail_response.status_code == status.HTTP_200_OK
        
        # 4. 更新文档信息
        update_data = {"description": "Updated workflow description"}
        update_response = await async_client.put(f"/api/v1/documents/{document_id}", 
                                                json=update_data, headers=auth_headers)
        assert update_response.status_code == status.HTTP_200_OK
        
        # 5. 删除文档
        with patch('src.services.document_service.DocumentService.delete_document_files') as mock_delete:
            mock_delete.return_value = AsyncMock()
            
            delete_response = await async_client.delete(f"/api/v1/documents/{document_id}", 
                                                       headers=auth_headers)
        assert delete_response.status_code == status.HTTP_200_OK
    
    @pytest.mark.asyncio
    async def test_document_search_and_retrieval(self, async_client: AsyncClient, auth_headers: dict, 
                                                 test_document: Document):
        """测试文档搜索和检索集成"""
        # 1. 搜索文档
        search_data = {"query": "test", "limit": 5}
        
        with patch('src.services.search_service.SearchService.search_documents') as mock_search:
            mock_search.return_value = {
                "results": [
                    {
                        "document_id": str(test_document.id),
                        "title": test_document.title,
                        "score": 0.95,
                        "highlights": ["test content"]
                    }
                ],
                "total": 1
            }
            
            search_response = await async_client.post("/api/v1/documents/search", 
                                                     json=search_data, headers=auth_headers)
        
        assert search_response.status_code == status.HTTP_200_OK
        search_results = search_response.json()
        
        # 2. 获取搜索结果中的文档详情
        if search_results["results"]:
            document_id = search_results["results"][0]["document_id"]
            detail_response = await async_client.get(f"/api/v1/documents/{document_id}", 
                                                    headers=auth_headers)
            assert detail_response.status_code == status.HTTP_200_OK
            
            # 3. 获取文档内容
            with patch('src.services.document_service.DocumentService.get_document_text') as mock_text:
                mock_text.return_value = "Document content for testing"
                
                content_response = await async_client.get(f"/api/v1/documents/{document_id}/content", 
                                                          headers=auth_headers)
            assert content_response.status_code == status.HTTP_200_OK
    
    @pytest.mark.asyncio
    async def test_document_permissions_and_access_control(self, async_client: AsyncClient, 
                                                          db_session: Session):
        """测试文档权限和访问控制集成"""
        # 创建两个用户
        user1 = User(
            username="user1",
            email="user1@example.com",
            hashed_password="hashedpassword",
            full_name="User One"
        )
        user2 = User(
            username="user2",
            email="user2@example.com",
            hashed_password="hashedpassword",
            full_name="User Two"
        )
        db_session.add_all([user1, user2])
        db_session.commit()
        
        # 创建用户1的文档
        doc1 = Document(
            title="User 1 Document",
            file_name="user1_doc.txt",
            file_path="/path/to/user1_doc.txt",
            file_type="text/plain",
            file_size=1024,
            user_id=user1.id
        )
        db_session.add(doc1)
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
        
        # 用户1可以访问自己的文档
        response1 = await async_client.get(f"/api/v1/documents/{doc1.id}", headers=user1_headers)
        assert response1.status_code == status.HTTP_200_OK
        
        # 用户2不能访问用户1的文档
        response2 = await async_client.get(f"/api/v1/documents/{doc1.id}", headers=user2_headers)
        assert response2.status_code == status.HTTP_403_FORBIDDEN
        
        # 用户2不能更新用户1的文档
        update_data = {"title": "Unauthorized Update"}
        response3 = await async_client.put(f"/api/v1/documents/{doc1.id}", 
                                          json=update_data, headers=user2_headers)
        assert response3.status_code == status.HTTP_403_FORBIDDEN
        
        # 用户2不能删除用户1的文档
        response4 = await async_client.delete(f"/api/v1/documents/{doc1.id}", headers=user2_headers)
        assert response4.status_code == status.HTTP_403_FORBIDDEN