#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文档服务测试模块

测试文档处理服务的核心功能，包括：
- 文档上传和存储测试
- 文档内容提取测试
- 文档分块处理测试
- 向量化和索引测试
- 文档搜索测试
- 文档管理测试

作者: Assistant
创建时间: 2024-01-20
"""

import pytest
import tempfile
import os
from unittest.mock import patch, MagicMock, AsyncMock
from datetime import datetime
from pathlib import Path
from sqlalchemy.orm import Session
from fastapi import UploadFile
from io import BytesIO

from src.services.document_service import DocumentService
from src.models.document import Document, DocumentChunk
from src.models.user import User
from src.models.knowledge_base import KnowledgeBase
from src.schemas.document import DocumentCreate, DocumentUpdate
from src.core.exceptions import DocumentNotFoundError, DocumentProcessingError


class TestDocumentService:
    """文档服务测试类"""
    
    @pytest.fixture
    def document_service(self, db_session: Session):
        """创建文档服务实例"""
        return DocumentService(db_session)
    
    @pytest.fixture
    def sample_pdf_file(self):
        """创建示例PDF文件"""
        content = b"%PDF-1.4\n1 0 obj\n<<\n/Type /Catalog\n/Pages 2 0 R\n>>\nendobj\n2 0 obj\n<<\n/Type /Pages\n/Kids [3 0 R]\n/Count 1\n>>\nendobj\n3 0 obj\n<<\n/Type /Page\n/Parent 2 0 R\n/MediaBox [0 0 612 792]\n>>\nendobj\nxref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000074 00000 n \n0000000120 00000 n \ntrailer\n<<\n/Size 4\n/Root 1 0 R\n>>\nstartxref\n178\n%%EOF"
        return BytesIO(content)
    
    @pytest.fixture
    def sample_text_file(self):
        """创建示例文本文件"""
        content = "This is a sample text document for testing purposes. It contains multiple sentences and paragraphs to test text processing capabilities."
        return BytesIO(content.encode('utf-8'))
    
    @pytest.fixture
    def upload_file_pdf(self, sample_pdf_file):
        """创建PDF上传文件对象"""
        return UploadFile(
            filename="test_document.pdf",
            file=sample_pdf_file,
            content_type="application/pdf"
        )
    
    @pytest.fixture
    def upload_file_text(self, sample_text_file):
        """创建文本上传文件对象"""
        return UploadFile(
            filename="test_document.txt",
            file=sample_text_file,
            content_type="text/plain"
        )
    
    @pytest.mark.asyncio
    async def test_upload_document_success(self, document_service: DocumentService, 
                                          upload_file_pdf: UploadFile, test_user: User, 
                                          test_knowledge_base: KnowledgeBase):
        """测试文档上传成功"""
        document_data = DocumentCreate(
            title="Test PDF Document",
            description="A test PDF document",
            knowledge_base_id=test_knowledge_base.id,
            tags=["test", "pdf"]
        )
        
        with patch('src.services.document_service.DocumentService._save_file') as mock_save, \
             patch('src.services.document_service.DocumentService._extract_text') as mock_extract, \
             patch('src.services.document_service.DocumentService._create_chunks') as mock_chunks, \
             patch('src.services.document_service.DocumentService._index_document') as mock_index:
            
            mock_save.return_value = "/uploads/test_document.pdf"
            mock_extract.return_value = "Extracted text content from PDF"
            mock_chunks.return_value = [
                {"content": "Extracted text content", "metadata": {"page": 1}},
                {"content": "from PDF", "metadata": {"page": 1}}
            ]
            mock_index.return_value = True
            
            result = await document_service.upload_document(
                file=upload_file_pdf,
                document_data=document_data,
                user_id=test_user.id
            )
        
        assert result.title == document_data.title
        assert result.description == document_data.description
        assert result.file_name == "test_document.pdf"
        assert result.file_type == "application/pdf"
        assert result.file_size > 0
        assert result.user_id == test_user.id
        assert result.knowledge_base_id == test_knowledge_base.id
        assert result.status == "processing"
        assert result.tags == document_data.tags
        
        # 验证方法调用
        mock_save.assert_called_once()
        mock_extract.assert_called_once()
        mock_chunks.assert_called_once()
        mock_index.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_upload_document_invalid_file_type(self, document_service: DocumentService, 
                                                    test_user: User, test_knowledge_base: KnowledgeBase):
        """测试上传不支持的文件类型"""
        # 创建不支持的文件类型
        invalid_file = UploadFile(
            filename="test.exe",
            file=BytesIO(b"invalid content"),
            content_type="application/x-executable"
        )
        
        document_data = DocumentCreate(
            title="Invalid File",
            knowledge_base_id=test_knowledge_base.id
        )
        
        with pytest.raises(DocumentProcessingError) as exc_info:
            await document_service.upload_document(
                file=invalid_file,
                document_data=document_data,
                user_id=test_user.id
            )
        
        assert "不支持的文件类型" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_upload_document_file_too_large(self, document_service: DocumentService, 
                                                  test_user: User, test_knowledge_base: KnowledgeBase):
        """测试上传文件过大"""
        # 创建大文件（模拟）
        large_content = b"x" * (50 * 1024 * 1024 + 1)  # 超过50MB
        large_file = UploadFile(
            filename="large_file.txt",
            file=BytesIO(large_content),
            content_type="text/plain"
        )
        
        document_data = DocumentCreate(
            title="Large File",
            knowledge_base_id=test_knowledge_base.id
        )
        
        with pytest.raises(DocumentProcessingError) as exc_info:
            await document_service.upload_document(
                file=large_file,
                document_data=document_data,
                user_id=test_user.id
            )
        
        assert "文件大小超过限制" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_process_document_success(self, document_service: DocumentService, 
                                           test_document: Document):
        """测试文档处理成功"""
        with patch('src.services.document_service.DocumentService._extract_text') as mock_extract, \
             patch('src.services.document_service.DocumentService._create_chunks') as mock_chunks, \
             patch('src.services.document_service.DocumentService._index_document') as mock_index:
            
            mock_extract.return_value = "Processed document content"
            mock_chunks.return_value = [
                {"content": "Processed document", "metadata": {"chunk_id": 1}},
                {"content": "content", "metadata": {"chunk_id": 2}}
            ]
            mock_index.return_value = True
            
            result = await document_service.process_document(test_document.id)
        
        assert result.status == "completed"
        assert result.content is not None
        assert result.processed_at is not None
        
        # 验证方法调用
        mock_extract.assert_called_once()
        mock_chunks.assert_called_once()
        mock_index.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_process_document_not_found(self, document_service: DocumentService):
        """测试处理不存在的文档"""
        import uuid
        non_existent_id = uuid.uuid4()
        
        with pytest.raises(DocumentNotFoundError):
            await document_service.process_document(non_existent_id)
    
    @pytest.mark.asyncio
    async def test_process_document_extraction_error(self, document_service: DocumentService, 
                                                    test_document: Document):
        """测试文档处理时提取文本失败"""
        with patch('src.services.document_service.DocumentService._extract_text') as mock_extract:
            mock_extract.side_effect = Exception("Text extraction failed")
            
            result = await document_service.process_document(test_document.id)
        
        assert result.status == "failed"
        assert "Text extraction failed" in result.error_message
    
    def test_extract_text_pdf(self, document_service: DocumentService):
        """测试PDF文本提取"""
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp_file:
            # 写入简单的PDF内容
            tmp_file.write(b"%PDF-1.4\nHello World\n%%EOF")
            tmp_file.flush()
            
            with patch('PyPDF2.PdfReader') as mock_reader:
                mock_page = MagicMock()
                mock_page.extract_text.return_value = "Hello World"
                mock_reader.return_value.pages = [mock_page]
                
                result = document_service._extract_text(tmp_file.name, "application/pdf")
            
            assert "Hello World" in result
            
            # 清理临时文件
            os.unlink(tmp_file.name)
    
    def test_extract_text_docx(self, document_service: DocumentService):
        """测试DOCX文本提取"""
        with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp_file:
            tmp_file.write(b"fake docx content")
            tmp_file.flush()
            
            with patch('docx.Document') as mock_doc:
                mock_paragraph = MagicMock()
                mock_paragraph.text = "Document paragraph text"
                mock_doc.return_value.paragraphs = [mock_paragraph]
                
                result = document_service._extract_text(tmp_file.name, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
            
            assert "Document paragraph text" in result
            
            # 清理临时文件
            os.unlink(tmp_file.name)
    
    def test_extract_text_plain_text(self, document_service: DocumentService):
        """测试纯文本提取"""
        with tempfile.NamedTemporaryFile(mode='w', suffix=".txt", delete=False, encoding='utf-8') as tmp_file:
            tmp_file.write("This is plain text content")
            tmp_file.flush()
            
            result = document_service._extract_text(tmp_file.name, "text/plain")
            
            assert "This is plain text content" in result
            
            # 清理临时文件
            os.unlink(tmp_file.name)
    
    def test_extract_text_unsupported_format(self, document_service: DocumentService):
        """测试不支持的文件格式"""
        with tempfile.NamedTemporaryFile(suffix=".unknown", delete=False) as tmp_file:
            tmp_file.write(b"unknown content")
            tmp_file.flush()
            
            with pytest.raises(DocumentProcessingError) as exc_info:
                document_service._extract_text(tmp_file.name, "application/unknown")
            
            assert "不支持的文件格式" in str(exc_info.value)
            
            # 清理临时文件
            os.unlink(tmp_file.name)
    
    def test_create_chunks_success(self, document_service: DocumentService):
        """测试文本分块成功"""
        text = "This is a long document that needs to be split into chunks. " * 100
        
        with patch('langchain.text_splitter.RecursiveCharacterTextSplitter') as mock_splitter:
            mock_instance = MagicMock()
            mock_instance.split_text.return_value = [
                "This is chunk 1 content",
                "This is chunk 2 content",
                "This is chunk 3 content"
            ]
            mock_splitter.return_value = mock_instance
            
            chunks = document_service._create_chunks(text, {"source": "test.pdf"})
        
        assert len(chunks) == 3
        assert chunks[0]["content"] == "This is chunk 1 content"
        assert chunks[0]["metadata"]["source"] == "test.pdf"
        assert chunks[0]["metadata"]["chunk_index"] == 0
        assert chunks[1]["metadata"]["chunk_index"] == 1
        assert chunks[2]["metadata"]["chunk_index"] == 2
    
    def test_create_chunks_empty_text(self, document_service: DocumentService):
        """测试空文本分块"""
        chunks = document_service._create_chunks("", {})
        assert len(chunks) == 0
    
    @pytest.mark.asyncio
    async def test_index_document_success(self, document_service: DocumentService, 
                                         test_document: Document):
        """测试文档索引成功"""
        chunks = [
            {"content": "Test chunk 1", "metadata": {"chunk_index": 0}},
            {"content": "Test chunk 2", "metadata": {"chunk_index": 1}}
        ]
        
        with patch('src.services.vector_service.VectorService.add_documents') as mock_add:
            mock_add.return_value = ["vec_id_1", "vec_id_2"]
            
            result = await document_service._index_document(test_document, chunks)
        
        assert result is True
        mock_add.assert_called_once()
        
        # 验证数据库中创建了文档块
        assert len(test_document.chunks) == 2
        assert test_document.chunks[0].content == "Test chunk 1"
        assert test_document.chunks[0].chunk_index == 0
        assert test_document.chunks[1].content == "Test chunk 2"
        assert test_document.chunks[1].chunk_index == 1
    
    @pytest.mark.asyncio
    async def test_index_document_vector_service_error(self, document_service: DocumentService, 
                                                       test_document: Document):
        """测试向量服务错误"""
        chunks = [{"content": "Test chunk", "metadata": {"chunk_index": 0}}]
        
        with patch('src.services.vector_service.VectorService.add_documents') as mock_add:
            mock_add.side_effect = Exception("Vector service error")
            
            result = await document_service._index_document(test_document, chunks)
        
        assert result is False
    
    @pytest.mark.asyncio
    async def test_search_documents_success(self, document_service: DocumentService, 
                                           test_knowledge_base: KnowledgeBase):
        """测试文档搜索成功"""
        query = "test query"
        
        with patch('src.services.vector_service.VectorService.search') as mock_search:
            mock_search.return_value = [
                {
                    "content": "Relevant content 1",
                    "metadata": {"document_id": "doc1", "score": 0.9},
                    "score": 0.9
                },
                {
                    "content": "Relevant content 2",
                    "metadata": {"document_id": "doc2", "score": 0.8},
                    "score": 0.8
                }
            ]
            
            results = await document_service.search_documents(
                query=query,
                knowledge_base_id=test_knowledge_base.id,
                limit=10
            )
        
        assert len(results) == 2
        assert results[0]["content"] == "Relevant content 1"
        assert results[0]["score"] == 0.9
        assert results[1]["content"] == "Relevant content 2"
        assert results[1]["score"] == 0.8
        
        mock_search.assert_called_once_with(
            query=query,
            collection_name=f"kb_{test_knowledge_base.id}",
            limit=10,
            score_threshold=0.7
        )
    
    @pytest.mark.asyncio
    async def test_search_documents_with_filters(self, document_service: DocumentService, 
                                                 test_knowledge_base: KnowledgeBase):
        """测试带过滤条件的文档搜索"""
        query = "filtered query"
        filters = {
            "document_type": "pdf",
            "tags": ["important"]
        }
        
        with patch('src.services.vector_service.VectorService.search') as mock_search:
            mock_search.return_value = []
            
            await document_service.search_documents(
                query=query,
                knowledge_base_id=test_knowledge_base.id,
                filters=filters,
                limit=5
            )
        
        mock_search.assert_called_once_with(
            query=query,
            collection_name=f"kb_{test_knowledge_base.id}",
            limit=5,
            score_threshold=0.7,
            filters=filters
        )
    
    @pytest.mark.asyncio
    async def test_get_document_success(self, document_service: DocumentService, 
                                       test_document: Document):
        """测试获取文档成功"""
        result = await document_service.get_document(test_document.id)
        
        assert result.id == test_document.id
        assert result.title == test_document.title
        assert result.file_name == test_document.file_name
        assert result.status == test_document.status
    
    @pytest.mark.asyncio
    async def test_get_document_not_found(self, document_service: DocumentService):
        """测试获取不存在的文档"""
        import uuid
        non_existent_id = uuid.uuid4()
        
        with pytest.raises(DocumentNotFoundError):
            await document_service.get_document(non_existent_id)
    
    @pytest.mark.asyncio
    async def test_update_document_success(self, document_service: DocumentService, 
                                          test_document: Document):
        """测试更新文档成功"""
        update_data = DocumentUpdate(
            title="Updated Title",
            description="Updated description",
            tags=["updated", "test"]
        )
        
        result = await document_service.update_document(test_document.id, update_data)
        
        assert result.title == "Updated Title"
        assert result.description == "Updated description"
        assert result.tags == ["updated", "test"]
        assert result.updated_at > test_document.updated_at
    
    @pytest.mark.asyncio
    async def test_update_document_not_found(self, document_service: DocumentService):
        """测试更新不存在的文档"""
        import uuid
        non_existent_id = uuid.uuid4()
        
        update_data = DocumentUpdate(title="New Title")
        
        with pytest.raises(DocumentNotFoundError):
            await document_service.update_document(non_existent_id, update_data)
    
    @pytest.mark.asyncio
    async def test_delete_document_success(self, document_service: DocumentService, 
                                          test_document: Document):
        """测试删除文档成功"""
        with patch('src.services.vector_service.VectorService.delete_documents') as mock_delete, \
             patch('os.remove') as mock_remove:
            mock_delete.return_value = True
            
            result = await document_service.delete_document(test_document.id)
        
        assert result is True
        assert test_document.is_deleted is True
        assert test_document.deleted_at is not None
        
        # 验证向量数据库删除调用
        mock_delete.assert_called_once()
        # 验证文件删除调用
        if test_document.file_path:
            mock_remove.assert_called_once_with(test_document.file_path)
    
    @pytest.mark.asyncio
    async def test_delete_document_not_found(self, document_service: DocumentService):
        """测试删除不存在的文档"""
        import uuid
        non_existent_id = uuid.uuid4()
        
        with pytest.raises(DocumentNotFoundError):
            await document_service.delete_document(non_existent_id)
    
    @pytest.mark.asyncio
    async def test_get_documents_by_knowledge_base(self, document_service: DocumentService, 
                                                  test_knowledge_base: KnowledgeBase, 
                                                  test_document: Document):
        """测试按知识库获取文档列表"""
        # 确保测试文档属于测试知识库
        test_document.knowledge_base_id = test_knowledge_base.id
        
        results = await document_service.get_documents_by_knowledge_base(
            knowledge_base_id=test_knowledge_base.id,
            skip=0,
            limit=10
        )
        
        assert len(results) >= 1
        assert any(doc.id == test_document.id for doc in results)
    
    @pytest.mark.asyncio
    async def test_get_documents_by_user(self, document_service: DocumentService, 
                                        test_user: User, test_document: Document):
        """测试按用户获取文档列表"""
        # 确保测试文档属于测试用户
        test_document.user_id = test_user.id
        
        results = await document_service.get_documents_by_user(
            user_id=test_user.id,
            skip=0,
            limit=10
        )
        
        assert len(results) >= 1
        assert any(doc.id == test_document.id for doc in results)
    
    @pytest.mark.asyncio
    async def test_get_document_statistics(self, document_service: DocumentService, 
                                          test_knowledge_base: KnowledgeBase):
        """测试获取文档统计信息"""
        stats = await document_service.get_document_statistics(
            knowledge_base_id=test_knowledge_base.id
        )
        
        assert "total_documents" in stats
        assert "total_size" in stats
        assert "file_type_distribution" in stats
        assert "status_distribution" in stats
        assert "recent_uploads" in stats
        assert isinstance(stats["total_documents"], int)
        assert isinstance(stats["total_size"], int)
        assert isinstance(stats["file_type_distribution"], dict)
        assert isinstance(stats["status_distribution"], dict)
    
    def test_save_file_success(self, document_service: DocumentService, upload_file_text: UploadFile):
        """测试文件保存成功"""
        with patch('builtins.open', create=True) as mock_open, \
             patch('os.makedirs') as mock_makedirs, \
             patch('os.path.exists') as mock_exists:
            
            mock_exists.return_value = False  # 目录不存在
            mock_file = MagicMock()
            mock_open.return_value.__enter__.return_value = mock_file
            
            file_path = document_service._save_file(upload_file_text)
        
        assert file_path is not None
        assert file_path.endswith("test_document.txt")
        mock_makedirs.assert_called_once()
        mock_open.assert_called_once()
    
    def test_save_file_directory_exists(self, document_service: DocumentService, upload_file_text: UploadFile):
        """测试文件保存到已存在目录"""
        with patch('builtins.open', create=True) as mock_open, \
             patch('os.makedirs') as mock_makedirs, \
             patch('os.path.exists') as mock_exists:
            
            mock_exists.return_value = True  # 目录已存在
            mock_file = MagicMock()
            mock_open.return_value.__enter__.return_value = mock_file
            
            file_path = document_service._save_file(upload_file_text)
        
        assert file_path is not None
        mock_makedirs.assert_not_called()  # 不应该创建目录
        mock_open.assert_called_once()
    
    def test_validate_file_type_success(self, document_service: DocumentService):
        """测试文件类型验证成功"""
        # 测试支持的文件类型
        valid_types = [
            "application/pdf",
            "text/plain",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/msword"
        ]
        
        for file_type in valid_types:
            result = document_service._validate_file_type(file_type)
            assert result is True
    
    def test_validate_file_type_failure(self, document_service: DocumentService):
        """测试文件类型验证失败"""
        invalid_types = [
            "application/x-executable",
            "image/jpeg",
            "video/mp4",
            "audio/mpeg"
        ]
        
        for file_type in invalid_types:
            with pytest.raises(DocumentProcessingError) as exc_info:
                document_service._validate_file_type(file_type)
            assert "不支持的文件类型" in str(exc_info.value)
    
    def test_validate_file_size_success(self, document_service: DocumentService):
        """测试文件大小验证成功"""
        valid_sizes = [1024, 1024 * 1024, 10 * 1024 * 1024]  # 1KB, 1MB, 10MB
        
        for size in valid_sizes:
            result = document_service._validate_file_size(size)
            assert result is True
    
    def test_validate_file_size_failure(self, document_service: DocumentService):
        """测试文件大小验证失败"""
        invalid_sizes = [51 * 1024 * 1024, 100 * 1024 * 1024]  # 51MB, 100MB
        
        for size in invalid_sizes:
            with pytest.raises(DocumentProcessingError) as exc_info:
                document_service._validate_file_size(size)
            assert "文件大小超过限制" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_reindex_document_success(self, document_service: DocumentService, 
                                           test_document: Document):
        """测试重新索引文档成功"""
        # 设置文档已有内容
        test_document.content = "Existing document content"
        test_document.status = "completed"
        
        with patch('src.services.document_service.DocumentService._create_chunks') as mock_chunks, \
             patch('src.services.document_service.DocumentService._index_document') as mock_index:
            
            mock_chunks.return_value = [
                {"content": "Reindexed chunk 1", "metadata": {"chunk_index": 0}},
                {"content": "Reindexed chunk 2", "metadata": {"chunk_index": 1}}
            ]
            mock_index.return_value = True
            
            result = await document_service.reindex_document(test_document.id)
        
        assert result.status == "completed"
        mock_chunks.assert_called_once_with(test_document.content, {"document_id": str(test_document.id)})
        mock_index.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_reindex_document_no_content(self, document_service: DocumentService, 
                                              test_document: Document):
        """测试重新索引没有内容的文档"""
        test_document.content = None
        
        with pytest.raises(DocumentProcessingError) as exc_info:
            await document_service.reindex_document(test_document.id)
        
        assert "文档没有可索引的内容" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_batch_process_documents(self, document_service: DocumentService, 
                                          db_session: Session, test_user: User, 
                                          test_knowledge_base: KnowledgeBase):
        """测试批量处理文档"""
        # 创建多个待处理文档
        documents = []
        for i in range(3):
            doc = Document(
                title=f"Batch Document {i+1}",
                file_name=f"batch_doc_{i+1}.txt",
                file_type="text/plain",
                file_size=1024,
                file_path=f"/uploads/batch_doc_{i+1}.txt",
                user_id=test_user.id,
                knowledge_base_id=test_knowledge_base.id,
                status="pending"
            )
            documents.append(doc)
            db_session.add(doc)
        db_session.commit()
        
        with patch('src.services.document_service.DocumentService.process_document') as mock_process:
            mock_process.return_value = MagicMock(status="completed")
            
            results = await document_service.batch_process_documents(
                [doc.id for doc in documents]
            )
        
        assert len(results) == 3
        assert all(result["status"] == "success" for result in results)
        assert mock_process.call_count == 3
    
    @pytest.mark.asyncio
    async def test_batch_process_documents_with_errors(self, document_service: DocumentService, 
                                                       db_session: Session, test_user: User, 
                                                       test_knowledge_base: KnowledgeBase):
        """测试批量处理文档包含错误"""
        # 创建文档
        doc = Document(
            title="Error Document",
            file_name="error_doc.txt",
            file_type="text/plain",
            file_size=1024,
            file_path="/uploads/error_doc.txt",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id,
            status="pending"
        )
        db_session.add(doc)
        db_session.commit()
        
        with patch('src.services.document_service.DocumentService.process_document') as mock_process:
            mock_process.side_effect = DocumentProcessingError("Processing failed")
            
            results = await document_service.batch_process_documents([doc.id])
        
        assert len(results) == 1
        assert results[0]["status"] == "error"
        assert "Processing failed" in results[0]["error"]