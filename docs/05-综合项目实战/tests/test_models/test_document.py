"""文档模型测试模块

本模块包含文档模型的单元测试，测试文档的创建、验证、状态管理、
内容处理、元数据管理、权限控制等功能。
"""

import pytest
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from unittest.mock import Mock, patch

from src.models.document import Document, DocumentStatus, DocumentType
from src.models.user import User
from src.models.knowledge_base import KnowledgeBase
from src.core.exceptions import ValidationError, PermissionError


class TestDocumentModel:
    """文档模型测试类
    
    测试文档模型的基本功能，包括创建、验证、状态管理等。
    """
    
    def test_document_creation(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试文档创建"""
        document = Document(
            title="测试文档",
            content="这是一个测试文档的内容",
            file_path="/uploads/test.pdf",
            file_size=1024,
            file_type="application/pdf",
            document_type=DocumentType.PDF,
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        db_session.add(document)
        db_session.commit()
        
        assert document.id is not None
        assert document.title == "测试文档"
        assert document.status == DocumentStatus.PENDING
        assert document.created_at is not None
        assert document.updated_at is not None
    
    def test_document_validation(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试文档验证"""
        # 测试标题为空
        with pytest.raises(ValidationError):
            document = Document(
                title="",
                content="内容",
                user_id=test_user.id,
                knowledge_base_id=test_knowledge_base.id
            )
            document.validate()
        
        # 测试文件大小超限
        with pytest.raises(ValidationError):
            document = Document(
                title="测试文档",
                content="内容",
                file_size=100 * 1024 * 1024,  # 100MB
                user_id=test_user.id,
                knowledge_base_id=test_knowledge_base.id
            )
            document.validate()
    
    def test_document_status_management(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试文档状态管理"""
        document = Document(
            title="测试文档",
            content="内容",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        # 测试状态转换
        assert document.can_process()
        document.mark_processing()
        assert document.status == DocumentStatus.PROCESSING
        assert not document.can_process()
        
        document.mark_processed()
        assert document.status == DocumentStatus.PROCESSED
        assert document.processed_at is not None
        
        # 测试错误状态
        document.mark_failed("处理失败")
        assert document.status == DocumentStatus.FAILED
        assert document.error_message == "处理失败"
    
    def test_document_content_processing(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试文档内容处理"""
        document = Document(
            title="测试文档",
            content="这是一个包含多个段落的文档。\n\n第二段内容。",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        # 测试内容摘要
        summary = document.get_summary(max_length=20)
        assert len(summary) <= 20
        assert "..." in summary or len(document.content) <= 20
        
        # 测试内容分块
        chunks = document.get_chunks(chunk_size=10)
        assert len(chunks) > 1
        assert all(len(chunk) <= 10 for chunk in chunks)
    
    def test_document_metadata(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试文档元数据"""
        document = Document(
            title="测试文档",
            content="内容",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        # 设置元数据
        metadata = {
            "author": "张三",
            "tags": ["技术", "文档"],
            "language": "zh-CN"
        }
        document.set_metadata(metadata)
        
        assert document.get_metadata("author") == "张三"
        assert document.get_metadata("tags") == ["技术", "文档"]
        assert document.get_metadata("nonexistent") is None
        
        # 更新元数据
        document.update_metadata({"version": "1.0"})
        assert document.get_metadata("version") == "1.0"
        assert document.get_metadata("author") == "张三"  # 原有数据保持
    
    def test_document_permissions(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试文档权限"""
        document = Document(
            title="测试文档",
            content="内容",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        # 测试所有者权限
        assert document.can_read(test_user)
        assert document.can_edit(test_user)
        assert document.can_delete(test_user)
        
        # 测试其他用户权限
        other_user = User(
            username="other_user",
            email="other@example.com",
            password_hash="hashed"
        )
        
        # 默认情况下其他用户无权限
        assert not document.can_edit(other_user)
        assert not document.can_delete(other_user)
    
    def test_document_search_indexing(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试文档搜索索引"""
        document = Document(
            title="Python编程指南",
            content="Python是一种高级编程语言，广泛用于Web开发、数据科学等领域。",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        # 测试搜索向量生成
        search_vector = document.get_search_vector()
        assert "python" in search_vector.lower()
        assert "编程" in search_vector
        assert "指南" in search_vector
        
        # 测试关键词提取
        keywords = document.extract_keywords()
        assert "Python" in keywords
        assert "编程" in keywords
    
    def test_document_versioning(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试文档版本控制"""
        document = Document(
            title="测试文档",
            content="原始内容",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        # 创建版本
        version = document.create_version("更新内容", "修复错误")
        assert version.version_number == 1
        assert version.content == "更新内容"
        assert version.change_log == "修复错误"
        
        # 恢复版本
        document.restore_version(version.id)
        assert document.content == "更新内容"
    
    def test_document_relationships(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试文档关联关系"""
        document = Document(
            title="测试文档",
            content="内容",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        db_session.add(document)
        db_session.commit()
        
        # 测试用户关联
        assert document.user == test_user
        assert document in test_user.documents
        
        # 测试知识库关联
        assert document.knowledge_base == test_knowledge_base
        assert document in test_knowledge_base.documents


class TestDocumentIntegration:
    """文档模型集成测试类
    
    测试文档模型与其他组件的集成功能。
    """
    
    @patch('src.services.vector_service.VectorService')
    def test_document_vector_integration(self, mock_vector_service, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试文档向量化集成"""
        mock_vector_service.add_document.return_value = "vector_id_123"
        
        document = Document(
            title="测试文档",
            content="这是一个测试文档",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        # 测试向量化
        vector_id = document.vectorize()
        assert vector_id == "vector_id_123"
        assert document.vector_id == "vector_id_123"
        
        mock_vector_service.add_document.assert_called_once()
    
    @patch('src.services.ai_service.AIService')
    def test_document_ai_processing(self, mock_ai_service, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试文档AI处理集成"""
        mock_ai_service.extract_summary.return_value = "文档摘要"
        mock_ai_service.extract_keywords.return_value = ["关键词1", "关键词2"]
        
        document = Document(
            title="测试文档",
            content="这是一个很长的文档内容...",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        # 测试AI处理
        document.process_with_ai()
        
        assert document.summary == "文档摘要"
        assert document.keywords == ["关键词1", "关键词2"]
        
        mock_ai_service.extract_summary.assert_called_once()
        mock_ai_service.extract_keywords.assert_called_once()
    
    def test_document_cache_integration(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试文档缓存集成"""
        document = Document(
            title="测试文档",
            content="内容",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        db_session.add(document)
        db_session.commit()
        
        # 测试缓存键生成
        cache_key = document.get_cache_key()
        assert f"document:{document.id}" in cache_key
        
        # 测试缓存数据
        cache_data = document.to_cache_dict()
        assert cache_data["id"] == document.id
        assert cache_data["title"] == document.title
        assert "content" not in cache_data  # 内容不应该被缓存
    
    def test_document_audit_logging(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试文档审计日志"""
        document = Document(
            title="测试文档",
            content="内容",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        # 测试创建日志
        with patch('src.services.audit_service.AuditService.log_action') as mock_log:
            db_session.add(document)
            db_session.commit()
            
            mock_log.assert_called_with(
                action="document_created",
                user_id=test_user.id,
                resource_type="document",
                resource_id=document.id
            )
        
        # 测试更新日志
        with patch('src.services.audit_service.AuditService.log_action') as mock_log:
            document.title = "更新后的标题"
            db_session.commit()
            
            mock_log.assert_called_with(
                action="document_updated",
                user_id=test_user.id,
                resource_type="document",
                resource_id=document.id,
                changes={"title": {"old": "测试文档", "new": "更新后的标题"}}
            )
    
    def test_document_notification_integration(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试文档通知集成"""
        document = Document(
            title="测试文档",
            content="内容",
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        # 测试处理完成通知
        with patch('src.services.notification_service.NotificationService.send_notification') as mock_notify:
            document.mark_processed()
            
            mock_notify.assert_called_with(
                user_id=test_user.id,
                type="document_processed",
                title="文档处理完成",
                message=f"文档 '{document.title}' 已成功处理完成",
                data={"document_id": document.id}
            )
        
        # 测试处理失败通知
        with patch('src.services.notification_service.NotificationService.send_notification') as mock_notify:
            document.mark_failed("处理失败")
            
            mock_notify.assert_called_with(
                user_id=test_user.id,
                type="document_failed",
                title="文档处理失败",
                message=f"文档 '{document.title}' 处理失败: 处理失败",
                data={"document_id": document.id, "error": "处理失败"}
            )


class TestDocumentPerformance:
    """文档模型性能测试类
    
    测试文档模型在大数据量和高并发场景下的性能。
    """
    
    def test_bulk_document_creation(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试批量文档创建性能"""
        import time
        
        start_time = time.time()
        
        documents = []
        for i in range(100):
            document = Document(
                title=f"测试文档{i}",
                content=f"这是第{i}个测试文档的内容",
                user_id=test_user.id,
                knowledge_base_id=test_knowledge_base.id
            )
            documents.append(document)
        
        db_session.add_all(documents)
        db_session.commit()
        
        end_time = time.time()
        duration = end_time - start_time
        
        # 批量创建100个文档应该在1秒内完成
        assert duration < 1.0
        assert len(documents) == 100
    
    def test_document_search_performance(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试文档搜索性能"""
        # 创建测试数据
        for i in range(50):
            document = Document(
                title=f"Python教程{i}",
                content=f"这是关于Python编程的第{i}个教程",
                user_id=test_user.id,
                knowledge_base_id=test_knowledge_base.id
            )
            db_session.add(document)
        
        db_session.commit()
        
        import time
        start_time = time.time()
        
        # 执行搜索
        results = db_session.query(Document).filter(
            Document.title.contains("Python")
        ).limit(10).all()
        
        end_time = time.time()
        duration = end_time - start_time
        
        # 搜索应该在0.1秒内完成
        assert duration < 0.1
        assert len(results) == 10
    
    def test_document_content_processing_performance(self, db_session: Session, test_user: User, test_knowledge_base: KnowledgeBase):
        """测试文档内容处理性能"""
        # 创建大内容文档
        large_content = "这是一个很长的文档内容。" * 1000  # 约15KB
        
        document = Document(
            title="大文档",
            content=large_content,
            user_id=test_user.id,
            knowledge_base_id=test_knowledge_base.id
        )
        
        import time
        
        # 测试内容分块性能
        start_time = time.time()
        chunks = document.get_chunks(chunk_size=500)
        end_time = time.time()
        
        assert (end_time - start_time) < 0.1  # 分块应该在0.1秒内完成
        assert len(chunks) > 1
        
        # 测试摘要生成性能
        start_time = time.time()
        summary = document.get_summary(max_length=100)
        end_time = time.time()
        
        assert (end_time - start_time) < 0.05  # 摘要生成应该在0.05秒内完成
        assert len(summary) <= 100