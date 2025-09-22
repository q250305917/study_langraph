"""知识库模型测试模块

本模块包含知识库模型的单元测试，测试知识库的创建、验证、权限管理、
文档管理、搜索功能、统计分析等功能。
"""

import pytest
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from unittest.mock import Mock, patch

from src.models.knowledge_base import KnowledgeBase, KnowledgeBaseStatus, KnowledgeBaseType
from src.models.user import User
from src.models.document import Document
from src.core.exceptions import ValidationError, PermissionError


class TestKnowledgeBaseModel:
    """知识库模型测试类
    
    测试知识库模型的基本功能，包括创建、验证、状态管理等。
    """
    
    def test_knowledge_base_creation(self, db_session: Session, test_user: User):
        """测试知识库创建"""
        kb = KnowledgeBase(
            name="测试知识库",
            description="这是一个测试知识库",
            kb_type=KnowledgeBaseType.PRIVATE,
            owner_id=test_user.id
        )
        
        db_session.add(kb)
        db_session.commit()
        
        assert kb.id is not None
        assert kb.name == "测试知识库"
        assert kb.status == KnowledgeBaseStatus.ACTIVE
        assert kb.created_at is not None
        assert kb.updated_at is not None
        assert kb.document_count == 0
    
    def test_knowledge_base_validation(self, db_session: Session, test_user: User):
        """测试知识库验证"""
        # 测试名称为空
        with pytest.raises(ValidationError):
            kb = KnowledgeBase(
                name="",
                description="描述",
                owner_id=test_user.id
            )
            kb.validate()
        
        # 测试名称过长
        with pytest.raises(ValidationError):
            kb = KnowledgeBase(
                name="a" * 256,  # 超过255字符
                description="描述",
                owner_id=test_user.id
            )
            kb.validate()
        
        # 测试描述过长
        with pytest.raises(ValidationError):
            kb = KnowledgeBase(
                name="测试知识库",
                description="a" * 1001,  # 超过1000字符
                owner_id=test_user.id
            )
            kb.validate()
    
    def test_knowledge_base_status_management(self, db_session: Session, test_user: User):
        """测试知识库状态管理"""
        kb = KnowledgeBase(
            name="测试知识库",
            description="描述",
            owner_id=test_user.id
        )
        
        # 测试激活状态
        assert kb.is_active()
        assert not kb.is_archived()
        
        # 测试归档
        kb.archive()
        assert kb.status == KnowledgeBaseStatus.ARCHIVED
        assert kb.is_archived()
        assert not kb.is_active()
        assert kb.archived_at is not None
        
        # 测试恢复
        kb.restore()
        assert kb.status == KnowledgeBaseStatus.ACTIVE
        assert kb.is_active()
        assert kb.archived_at is None
    
    def test_knowledge_base_permissions(self, db_session: Session, test_user: User):
        """测试知识库权限"""
        kb = KnowledgeBase(
            name="测试知识库",
            description="描述",
            kb_type=KnowledgeBaseType.PRIVATE,
            owner_id=test_user.id
        )
        
        # 测试所有者权限
        assert kb.can_read(test_user)
        assert kb.can_write(test_user)
        assert kb.can_manage(test_user)
        assert kb.can_delete(test_user)
        
        # 测试其他用户权限
        other_user = User(
            username="other_user",
            email="other@example.com",
            password_hash="hashed"
        )
        
        # 私有知识库，其他用户无权限
        assert not kb.can_read(other_user)
        assert not kb.can_write(other_user)
        assert not kb.can_manage(other_user)
        assert not kb.can_delete(other_user)
        
        # 测试公共知识库
        kb.kb_type = KnowledgeBaseType.PUBLIC
        assert kb.can_read(other_user)
        assert not kb.can_write(other_user)  # 仍然不能写入
    
    def test_knowledge_base_member_management(self, db_session: Session, test_user: User):
        """测试知识库成员管理"""
        kb = KnowledgeBase(
            name="测试知识库",
            description="描述",
            owner_id=test_user.id
        )
        
        other_user = User(
            username="other_user",
            email="other@example.com",
            password_hash="hashed"
        )
        
        db_session.add_all([kb, other_user])
        db_session.commit()
        
        # 添加成员
        kb.add_member(other_user, role="editor")
        assert kb.is_member(other_user)
        assert kb.get_member_role(other_user) == "editor"
        
        # 测试成员权限
        assert kb.can_read(other_user)
        assert kb.can_write(other_user)
        assert not kb.can_manage(other_user)  # 编辑者不能管理
        
        # 更新成员角色
        kb.update_member_role(other_user, "admin")
        assert kb.get_member_role(other_user) == "admin"
        assert kb.can_manage(other_user)  # 管理员可以管理
        
        # 移除成员
        kb.remove_member(other_user)
        assert not kb.is_member(other_user)
        assert not kb.can_write(other_user)
    
    def test_knowledge_base_document_management(self, db_session: Session, test_user: User):
        """测试知识库文档管理"""
        kb = KnowledgeBase(
            name="测试知识库",
            description="描述",
            owner_id=test_user.id
        )
        
        db_session.add(kb)
        db_session.commit()
        
        # 添加文档
        doc1 = Document(
            title="文档1",
            content="内容1",
            user_id=test_user.id,
            knowledge_base_id=kb.id
        )
        doc2 = Document(
            title="文档2",
            content="内容2",
            user_id=test_user.id,
            knowledge_base_id=kb.id
        )
        
        db_session.add_all([doc1, doc2])
        db_session.commit()
        
        # 测试文档统计
        kb.update_document_count()
        assert kb.document_count == 2
        
        # 测试文档查询
        documents = kb.get_documents()
        assert len(documents) == 2
        assert doc1 in documents
        assert doc2 in documents
        
        # 测试分页查询
        page1 = kb.get_documents(page=1, per_page=1)
        assert len(page1) == 1
    
    def test_knowledge_base_search(self, db_session: Session, test_user: User):
        """测试知识库搜索"""
        kb = KnowledgeBase(
            name="Python知识库",
            description="关于Python编程的知识库",
            owner_id=test_user.id
        )
        
        db_session.add(kb)
        db_session.commit()
        
        # 添加文档
        doc1 = Document(
            title="Python基础",
            content="Python是一种编程语言",
            user_id=test_user.id,
            knowledge_base_id=kb.id
        )
        doc2 = Document(
            title="Java基础",
            content="Java也是一种编程语言",
            user_id=test_user.id,
            knowledge_base_id=kb.id
        )
        
        db_session.add_all([doc1, doc2])
        db_session.commit()
        
        # 测试文档搜索
        results = kb.search_documents("Python")
        assert len(results) == 1
        assert results[0] == doc1
        
        # 测试模糊搜索
        results = kb.search_documents("编程")
        assert len(results) == 2
    
    def test_knowledge_base_statistics(self, db_session: Session, test_user: User):
        """测试知识库统计"""
        kb = KnowledgeBase(
            name="测试知识库",
            description="描述",
            owner_id=test_user.id
        )
        
        db_session.add(kb)
        db_session.commit()
        
        # 添加文档
        for i in range(5):
            doc = Document(
                title=f"文档{i}",
                content=f"内容{i}" * 100,  # 不同长度的内容
                user_id=test_user.id,
                knowledge_base_id=kb.id
            )
            db_session.add(doc)
        
        db_session.commit()
        
        # 获取统计信息
        stats = kb.get_statistics()
        
        assert stats["document_count"] == 5
        assert stats["total_size"] > 0
        assert stats["avg_document_size"] > 0
        assert "created_at" in stats
        assert "last_updated" in stats
    
    def test_knowledge_base_export_import(self, db_session: Session, test_user: User):
        """测试知识库导出导入"""
        kb = KnowledgeBase(
            name="测试知识库",
            description="描述",
            owner_id=test_user.id
        )
        
        db_session.add(kb)
        db_session.commit()
        
        # 添加文档
        doc = Document(
            title="测试文档",
            content="测试内容",
            user_id=test_user.id,
            knowledge_base_id=kb.id
        )
        db_session.add(doc)
        db_session.commit()
        
        # 测试导出
        export_data = kb.export_data()
        
        assert export_data["name"] == kb.name
        assert export_data["description"] == kb.description
        assert len(export_data["documents"]) == 1
        assert export_data["documents"][0]["title"] == "测试文档"
        
        # 测试导入（创建新知识库）
        new_kb = KnowledgeBase.import_data(
            export_data,
            owner_id=test_user.id,
            name_suffix="_imported"
        )
        
        assert new_kb.name == "测试知识库_imported"
        assert new_kb.description == kb.description


class TestKnowledgeBaseIntegration:
    """知识库模型集成测试类
    
    测试知识库模型与其他组件的集成功能。
    """
    
    @patch('src.services.vector_service.VectorService')
    def test_knowledge_base_vector_integration(self, mock_vector_service, db_session: Session, test_user: User):
        """测试知识库向量化集成"""
        mock_vector_service.create_collection.return_value = "collection_id_123"
        
        kb = KnowledgeBase(
            name="测试知识库",
            description="描述",
            owner_id=test_user.id
        )
        
        # 测试向量集合创建
        collection_id = kb.create_vector_collection()
        assert collection_id == "collection_id_123"
        assert kb.vector_collection_id == "collection_id_123"
        
        mock_vector_service.create_collection.assert_called_once()
    
    @patch('src.services.cache_service.CacheService')
    def test_knowledge_base_cache_integration(self, mock_cache_service, db_session: Session, test_user: User):
        """测试知识库缓存集成"""
        kb = KnowledgeBase(
            name="测试知识库",
            description="描述",
            owner_id=test_user.id
        )
        
        db_session.add(kb)
        db_session.commit()
        
        # 测试缓存键生成
        cache_key = kb.get_cache_key()
        assert f"kb:{kb.id}" in cache_key
        
        # 测试缓存数据
        cache_data = kb.to_cache_dict()
        assert cache_data["id"] == kb.id
        assert cache_data["name"] == kb.name
        assert "documents" not in cache_data  # 文档不应该被缓存
        
        # 测试缓存失效
        kb.invalidate_cache()
        mock_cache_service.delete.assert_called_with(cache_key)
    
    def test_knowledge_base_audit_logging(self, db_session: Session, test_user: User):
        """测试知识库审计日志"""
        kb = KnowledgeBase(
            name="测试知识库",
            description="描述",
            owner_id=test_user.id
        )
        
        # 测试创建日志
        with patch('src.services.audit_service.AuditService.log_action') as mock_log:
            db_session.add(kb)
            db_session.commit()
            
            mock_log.assert_called_with(
                action="knowledge_base_created",
                user_id=test_user.id,
                resource_type="knowledge_base",
                resource_id=kb.id
            )
        
        # 测试更新日志
        with patch('src.services.audit_service.AuditService.log_action') as mock_log:
            kb.name = "更新后的名称"
            db_session.commit()
            
            mock_log.assert_called_with(
                action="knowledge_base_updated",
                user_id=test_user.id,
                resource_type="knowledge_base",
                resource_id=kb.id,
                changes={"name": {"old": "测试知识库", "new": "更新后的名称"}}
            )
    
    def test_knowledge_base_notification_integration(self, db_session: Session, test_user: User):
        """测试知识库通知集成"""
        kb = KnowledgeBase(
            name="测试知识库",
            description="描述",
            owner_id=test_user.id
        )
        
        other_user = User(
            username="other_user",
            email="other@example.com",
            password_hash="hashed"
        )
        
        db_session.add_all([kb, other_user])
        db_session.commit()
        
        # 测试成员添加通知
        with patch('src.services.notification_service.NotificationService.send_notification') as mock_notify:
            kb.add_member(other_user, role="editor")
            
            mock_notify.assert_called_with(
                user_id=other_user.id,
                type="knowledge_base_member_added",
                title="知识库成员邀请",
                message=f"您已被邀请加入知识库 '{kb.name}'",
                data={"knowledge_base_id": kb.id, "role": "editor"}
            )
    
    @patch('src.services.workflow_service.WorkflowService')
    def test_knowledge_base_workflow_integration(self, mock_workflow_service, db_session: Session, test_user: User):
        """测试知识库工作流集成"""
        kb = KnowledgeBase(
            name="测试知识库",
            description="描述",
            owner_id=test_user.id
        )
        
        db_session.add(kb)
        db_session.commit()
        
        # 测试自动化工作流触发
        kb.trigger_workflow("document_processing")
        
        mock_workflow_service.trigger.assert_called_with(
            workflow_type="document_processing",
            context={"knowledge_base_id": kb.id}
        )


class TestKnowledgeBasePerformance:
    """知识库模型性能测试类
    
    测试知识库模型在大数据量和高并发场景下的性能。
    """
    
    def test_large_knowledge_base_performance(self, db_session: Session, test_user: User):
        """测试大型知识库性能"""
        kb = KnowledgeBase(
            name="大型知识库",
            description="包含大量文档的知识库",
            owner_id=test_user.id
        )
        
        db_session.add(kb)
        db_session.commit()
        
        # 创建大量文档
        import time
        start_time = time.time()
        
        documents = []
        for i in range(1000):
            doc = Document(
                title=f"文档{i}",
                content=f"这是第{i}个文档的内容",
                user_id=test_user.id,
                knowledge_base_id=kb.id
            )
            documents.append(doc)
        
        db_session.add_all(documents)
        db_session.commit()
        
        end_time = time.time()
        creation_time = end_time - start_time
        
        # 批量创建1000个文档应该在5秒内完成
        assert creation_time < 5.0
        
        # 测试统计性能
        start_time = time.time()
        stats = kb.get_statistics()
        end_time = time.time()
        stats_time = end_time - start_time
        
        # 统计计算应该在1秒内完成
        assert stats_time < 1.0
        assert stats["document_count"] == 1000
    
    def test_knowledge_base_search_performance(self, db_session: Session, test_user: User):
        """测试知识库搜索性能"""
        kb = KnowledgeBase(
            name="搜索测试知识库",
            description="用于测试搜索性能",
            owner_id=test_user.id
        )
        
        db_session.add(kb)
        db_session.commit()
        
        # 创建测试文档
        keywords = ["Python", "Java", "JavaScript", "Go", "Rust"]
        for i in range(200):
            keyword = keywords[i % len(keywords)]
            doc = Document(
                title=f"{keyword}教程{i}",
                content=f"这是关于{keyword}编程的教程内容",
                user_id=test_user.id,
                knowledge_base_id=kb.id
            )
            db_session.add(doc)
        
        db_session.commit()
        
        # 测试搜索性能
        import time
        start_time = time.time()
        
        results = kb.search_documents("Python")
        
        end_time = time.time()
        search_time = end_time - start_time
        
        # 搜索应该在0.5秒内完成
        assert search_time < 0.5
        assert len(results) == 40  # 200/5 = 40个Python文档
    
    def test_concurrent_knowledge_base_access(self, db_session: Session, test_user: User):
        """测试并发知识库访问"""
        kb = KnowledgeBase(
            name="并发测试知识库",
            description="用于测试并发访问",
            owner_id=test_user.id
        )
        
        db_session.add(kb)
        db_session.commit()
        
        import threading
        import time
        
        results = []
        errors = []
        
        def access_knowledge_base():
            try:
                # 模拟并发访问
                stats = kb.get_statistics()
                results.append(stats)
            except Exception as e:
                errors.append(e)
        
        # 创建10个并发线程
        threads = []
        for i in range(10):
            thread = threading.Thread(target=access_knowledge_base)
            threads.append(thread)
        
        start_time = time.time()
        
        # 启动所有线程
        for thread in threads:
            thread.start()
        
        # 等待所有线程完成
        for thread in threads:
            thread.join()
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # 并发访问应该在2秒内完成
        assert total_time < 2.0
        assert len(results) == 10
        assert len(errors) == 0