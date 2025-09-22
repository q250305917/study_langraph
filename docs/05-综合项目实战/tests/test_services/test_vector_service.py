#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
向量服务测试模块

测试向量化和相似性搜索服务功能，包括：
- 文本向量化测试
- 向量存储测试
- 相似性搜索测试
- 向量索引管理测试
- 批量处理测试
- 性能优化测试

作者: Assistant
创建时间: 2024-01-20
"""

import pytest
import numpy as np
from unittest.mock import patch, MagicMock, AsyncMock
from typing import List, Dict, Any

from src.services.vector_service import VectorService
from src.core.exceptions import VectorServiceError
from src.core.config import settings


class TestVectorService:
    """向量服务测试类"""
    
    @pytest.fixture
    def vector_service(self):
        """创建向量服务实例"""
        return VectorService()
    
    @pytest.fixture
    def sample_documents(self):
        """创建示例文档数据"""
        return [
            {
                "id": "doc1",
                "content": "This is the first document about machine learning and AI.",
                "metadata": {
                    "document_id": "uuid1",
                    "chunk_index": 0,
                    "source": "ml_guide.pdf",
                    "page": 1
                }
            },
            {
                "id": "doc2",
                "content": "This document discusses natural language processing techniques.",
                "metadata": {
                    "document_id": "uuid2",
                    "chunk_index": 0,
                    "source": "nlp_handbook.pdf",
                    "page": 1
                }
            },
            {
                "id": "doc3",
                "content": "Deep learning models and neural networks are covered here.",
                "metadata": {
                    "document_id": "uuid3",
                    "chunk_index": 0,
                    "source": "dl_tutorial.pdf",
                    "page": 1
                }
            }
        ]
    
    @pytest.fixture
    def sample_embeddings(self):
        """创建示例向量数据"""
        return [
            np.random.rand(384).tolist(),  # 模拟384维向量
            np.random.rand(384).tolist(),
            np.random.rand(384).tolist()
        ]
    
    @pytest.mark.asyncio
    async def test_initialize_service_success(self, vector_service: VectorService):
        """测试服务初始化成功"""
        with patch('chromadb.Client') as mock_client:
            mock_client.return_value = MagicMock()
            
            await vector_service.initialize()
        
        assert vector_service.client is not None
        mock_client.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_initialize_service_failure(self, vector_service: VectorService):
        """测试服务初始化失败"""
        with patch('chromadb.Client') as mock_client:
            mock_client.side_effect = Exception("Connection failed")
            
            with pytest.raises(VectorServiceError) as exc_info:
                await vector_service.initialize()
            
            assert "向量数据库初始化失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_create_collection_success(self, vector_service: VectorService):
        """测试创建集合成功"""
        collection_name = "test_collection"
        
        with patch.object(vector_service, 'client') as mock_client:
            mock_collection = MagicMock()
            mock_client.create_collection.return_value = mock_collection
            
            result = await vector_service.create_collection(collection_name)
        
        assert result == mock_collection
        mock_client.create_collection.assert_called_once_with(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}
        )
    
    @pytest.mark.asyncio
    async def test_create_collection_already_exists(self, vector_service: VectorService):
        """测试创建已存在的集合"""
        collection_name = "existing_collection"
        
        with patch.object(vector_service, 'client') as mock_client:
            mock_client.create_collection.side_effect = Exception("Collection already exists")
            mock_collection = MagicMock()
            mock_client.get_collection.return_value = mock_collection
            
            result = await vector_service.create_collection(collection_name)
        
        assert result == mock_collection
        mock_client.get_collection.assert_called_once_with(collection_name)
    
    @pytest.mark.asyncio
    async def test_get_collection_success(self, vector_service: VectorService):
        """测试获取集合成功"""
        collection_name = "test_collection"
        
        with patch.object(vector_service, 'client') as mock_client:
            mock_collection = MagicMock()
            mock_client.get_collection.return_value = mock_collection
            
            result = await vector_service.get_collection(collection_name)
        
        assert result == mock_collection
        mock_client.get_collection.assert_called_once_with(collection_name)
    
    @pytest.mark.asyncio
    async def test_get_collection_not_found(self, vector_service: VectorService):
        """测试获取不存在的集合"""
        collection_name = "nonexistent_collection"
        
        with patch.object(vector_service, 'client') as mock_client:
            mock_client.get_collection.side_effect = Exception("Collection not found")
            
            with pytest.raises(VectorServiceError) as exc_info:
                await vector_service.get_collection(collection_name)
            
            assert "集合不存在" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_delete_collection_success(self, vector_service: VectorService):
        """测试删除集合成功"""
        collection_name = "test_collection"
        
        with patch.object(vector_service, 'client') as mock_client:
            mock_client.delete_collection.return_value = True
            
            result = await vector_service.delete_collection(collection_name)
        
        assert result is True
        mock_client.delete_collection.assert_called_once_with(collection_name)
    
    @pytest.mark.asyncio
    async def test_delete_collection_not_found(self, vector_service: VectorService):
        """测试删除不存在的集合"""
        collection_name = "nonexistent_collection"
        
        with patch.object(vector_service, 'client') as mock_client:
            mock_client.delete_collection.side_effect = Exception("Collection not found")
            
            result = await vector_service.delete_collection(collection_name)
        
        assert result is False
    
    @pytest.mark.asyncio
    async def test_generate_embeddings_success(self, vector_service: VectorService):
        """测试生成向量成功"""
        texts = ["Hello world", "Machine learning is great"]
        
        with patch('src.services.embedding_service.EmbeddingService.embed_documents') as mock_embed:
            mock_embed.return_value = [
                [0.1, 0.2, 0.3],  # 简化的3维向量
                [0.4, 0.5, 0.6]
            ]
            
            embeddings = await vector_service.generate_embeddings(texts)
        
        assert len(embeddings) == 2
        assert embeddings[0] == [0.1, 0.2, 0.3]
        assert embeddings[1] == [0.4, 0.5, 0.6]
        mock_embed.assert_called_once_with(texts)
    
    @pytest.mark.asyncio
    async def test_generate_embeddings_failure(self, vector_service: VectorService):
        """测试生成向量失败"""
        texts = ["Hello world"]
        
        with patch('src.services.embedding_service.EmbeddingService.embed_documents') as mock_embed:
            mock_embed.side_effect = Exception("Embedding service error")
            
            with pytest.raises(VectorServiceError) as exc_info:
                await vector_service.generate_embeddings(texts)
            
            assert "向量生成失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_add_documents_success(self, vector_service: VectorService, 
                                        sample_documents: List[Dict[str, Any]], 
                                        sample_embeddings: List[List[float]]):
        """测试添加文档成功"""
        collection_name = "test_collection"
        
        with patch.object(vector_service, 'get_collection') as mock_get_collection, \
             patch.object(vector_service, 'generate_embeddings') as mock_generate:
            
            mock_collection = MagicMock()
            mock_get_collection.return_value = mock_collection
            mock_generate.return_value = sample_embeddings
            
            result = await vector_service.add_documents(
                collection_name=collection_name,
                documents=sample_documents
            )
        
        assert len(result) == 3
        assert all(isinstance(doc_id, str) for doc_id in result)
        
        # 验证调用
        mock_get_collection.assert_called_once_with(collection_name)
        mock_generate.assert_called_once_with([doc["content"] for doc in sample_documents])
        mock_collection.add.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_add_documents_empty_list(self, vector_service: VectorService):
        """测试添加空文档列表"""
        collection_name = "test_collection"
        
        result = await vector_service.add_documents(
            collection_name=collection_name,
            documents=[]
        )
        
        assert result == []
    
    @pytest.mark.asyncio
    async def test_add_documents_collection_error(self, vector_service: VectorService, 
                                                  sample_documents: List[Dict[str, Any]]):
        """测试添加文档时集合错误"""
        collection_name = "test_collection"
        
        with patch.object(vector_service, 'get_collection') as mock_get_collection:
            mock_get_collection.side_effect = VectorServiceError("集合不存在")
            
            with pytest.raises(VectorServiceError):
                await vector_service.add_documents(
                    collection_name=collection_name,
                    documents=sample_documents
                )
    
    @pytest.mark.asyncio
    async def test_search_success(self, vector_service: VectorService):
        """测试搜索成功"""
        collection_name = "test_collection"
        query = "machine learning"
        
        with patch.object(vector_service, 'get_collection') as mock_get_collection, \
             patch.object(vector_service, 'generate_embeddings') as mock_generate:
            
            mock_collection = MagicMock()
            mock_get_collection.return_value = mock_collection
            mock_generate.return_value = [[0.1, 0.2, 0.3]]  # 查询向量
            
            # 模拟搜索结果
            mock_collection.query.return_value = {
                'ids': [['doc1', 'doc2']],
                'distances': [[0.1, 0.3]],
                'documents': [['First document content', 'Second document content']],
                'metadatas': [[
                    {'document_id': 'uuid1', 'source': 'file1.pdf'},
                    {'document_id': 'uuid2', 'source': 'file2.pdf'}
                ]]
            }
            
            results = await vector_service.search(
                collection_name=collection_name,
                query=query,
                limit=10,
                score_threshold=0.7
            )
        
        assert len(results) == 2
        assert results[0]['content'] == 'First document content'
        assert results[0]['score'] == 0.9  # 1 - 0.1 (distance)
        assert results[0]['metadata']['document_id'] == 'uuid1'
        assert results[1]['content'] == 'Second document content'
        assert results[1]['score'] == 0.7  # 1 - 0.3 (distance)
        
        # 验证调用
        mock_get_collection.assert_called_once_with(collection_name)
        mock_generate.assert_called_once_with([query])
        mock_collection.query.assert_called_once_with(
            query_embeddings=[[0.1, 0.2, 0.3]],
            n_results=10,
            include=['documents', 'metadatas', 'distances']
        )
    
    @pytest.mark.asyncio
    async def test_search_with_filters(self, vector_service: VectorService):
        """测试带过滤条件的搜索"""
        collection_name = "test_collection"
        query = "deep learning"
        filters = {"source": "ml_guide.pdf"}
        
        with patch.object(vector_service, 'get_collection') as mock_get_collection, \
             patch.object(vector_service, 'generate_embeddings') as mock_generate:
            
            mock_collection = MagicMock()
            mock_get_collection.return_value = mock_collection
            mock_generate.return_value = [[0.4, 0.5, 0.6]]
            
            mock_collection.query.return_value = {
                'ids': [['doc1']],
                'distances': [[0.2]],
                'documents': [['Filtered document content']],
                'metadatas': [[{'document_id': 'uuid1', 'source': 'ml_guide.pdf'}]]
            }
            
            results = await vector_service.search(
                collection_name=collection_name,
                query=query,
                filters=filters,
                limit=5
            )
        
        assert len(results) == 1
        assert results[0]['metadata']['source'] == 'ml_guide.pdf'
        
        # 验证过滤条件传递
        mock_collection.query.assert_called_once_with(
            query_embeddings=[[0.4, 0.5, 0.6]],
            n_results=5,
            include=['documents', 'metadatas', 'distances'],
            where=filters
        )
    
    @pytest.mark.asyncio
    async def test_search_score_threshold_filtering(self, vector_service: VectorService):
        """测试分数阈值过滤"""
        collection_name = "test_collection"
        query = "test query"
        
        with patch.object(vector_service, 'get_collection') as mock_get_collection, \
             patch.object(vector_service, 'generate_embeddings') as mock_generate:
            
            mock_collection = MagicMock()
            mock_get_collection.return_value = mock_collection
            mock_generate.return_value = [[0.1, 0.2, 0.3]]
            
            # 模拟搜索结果，包含高分和低分结果
            mock_collection.query.return_value = {
                'ids': [['doc1', 'doc2', 'doc3']],
                'distances': [[0.1, 0.4, 0.8]],  # 对应分数: 0.9, 0.6, 0.2
                'documents': [['High score doc', 'Medium score doc', 'Low score doc']],
                'metadatas': [[
                    {'document_id': 'uuid1'},
                    {'document_id': 'uuid2'},
                    {'document_id': 'uuid3'}
                ]]
            }
            
            results = await vector_service.search(
                collection_name=collection_name,
                query=query,
                score_threshold=0.7  # 只返回分数 >= 0.7 的结果
            )
        
        # 只有第一个文档分数 >= 0.7
        assert len(results) == 1
        assert results[0]['content'] == 'High score doc'
        assert results[0]['score'] == 0.9
    
    @pytest.mark.asyncio
    async def test_search_no_results(self, vector_service: VectorService):
        """测试搜索无结果"""
        collection_name = "test_collection"
        query = "nonexistent content"
        
        with patch.object(vector_service, 'get_collection') as mock_get_collection, \
             patch.object(vector_service, 'generate_embeddings') as mock_generate:
            
            mock_collection = MagicMock()
            mock_get_collection.return_value = mock_collection
            mock_generate.return_value = [[0.1, 0.2, 0.3]]
            
            mock_collection.query.return_value = {
                'ids': [[]],
                'distances': [[]],
                'documents': [[]],
                'metadatas': [[]]
            }
            
            results = await vector_service.search(
                collection_name=collection_name,
                query=query
            )
        
        assert results == []
    
    @pytest.mark.asyncio
    async def test_search_collection_not_found(self, vector_service: VectorService):
        """测试搜索不存在的集合"""
        collection_name = "nonexistent_collection"
        query = "test query"
        
        with patch.object(vector_service, 'get_collection') as mock_get_collection:
            mock_get_collection.side_effect = VectorServiceError("集合不存在")
            
            with pytest.raises(VectorServiceError):
                await vector_service.search(
                    collection_name=collection_name,
                    query=query
                )
    
    @pytest.mark.asyncio
    async def test_update_documents_success(self, vector_service: VectorService, 
                                           sample_documents: List[Dict[str, Any]]):
        """测试更新文档成功"""
        collection_name = "test_collection"
        
        # 修改文档内容
        updated_docs = sample_documents.copy()
        updated_docs[0]['content'] = "Updated content for first document"
        
        with patch.object(vector_service, 'get_collection') as mock_get_collection, \
             patch.object(vector_service, 'generate_embeddings') as mock_generate:
            
            mock_collection = MagicMock()
            mock_get_collection.return_value = mock_collection
            mock_generate.return_value = [[0.7, 0.8, 0.9]]  # 新向量
            
            result = await vector_service.update_documents(
                collection_name=collection_name,
                documents=updated_docs[:1]  # 只更新第一个文档
            )
        
        assert result is True
        
        # 验证调用
        mock_get_collection.assert_called_once_with(collection_name)
        mock_generate.assert_called_once_with(["Updated content for first document"])
        mock_collection.update.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_update_documents_empty_list(self, vector_service: VectorService):
        """测试更新空文档列表"""
        collection_name = "test_collection"
        
        result = await vector_service.update_documents(
            collection_name=collection_name,
            documents=[]
        )
        
        assert result is True
    
    @pytest.mark.asyncio
    async def test_delete_documents_success(self, vector_service: VectorService):
        """测试删除文档成功"""
        collection_name = "test_collection"
        document_ids = ["doc1", "doc2", "doc3"]
        
        with patch.object(vector_service, 'get_collection') as mock_get_collection:
            mock_collection = MagicMock()
            mock_get_collection.return_value = mock_collection
            
            result = await vector_service.delete_documents(
                collection_name=collection_name,
                document_ids=document_ids
            )
        
        assert result is True
        
        # 验证调用
        mock_get_collection.assert_called_once_with(collection_name)
        mock_collection.delete.assert_called_once_with(ids=document_ids)
    
    @pytest.mark.asyncio
    async def test_delete_documents_empty_list(self, vector_service: VectorService):
        """测试删除空文档列表"""
        collection_name = "test_collection"
        
        result = await vector_service.delete_documents(
            collection_name=collection_name,
            document_ids=[]
        )
        
        assert result is True
    
    @pytest.mark.asyncio
    async def test_delete_documents_collection_error(self, vector_service: VectorService):
        """测试删除文档时集合错误"""
        collection_name = "test_collection"
        document_ids = ["doc1"]
        
        with patch.object(vector_service, 'get_collection') as mock_get_collection:
            mock_get_collection.side_effect = VectorServiceError("集合不存在")
            
            result = await vector_service.delete_documents(
                collection_name=collection_name,
                document_ids=document_ids
            )
        
        assert result is False
    
    @pytest.mark.asyncio
    async def test_get_collection_stats_success(self, vector_service: VectorService):
        """测试获取集合统计信息成功"""
        collection_name = "test_collection"
        
        with patch.object(vector_service, 'get_collection') as mock_get_collection:
            mock_collection = MagicMock()
            mock_collection.count.return_value = 100
            mock_get_collection.return_value = mock_collection
            
            stats = await vector_service.get_collection_stats(collection_name)
        
        assert stats['name'] == collection_name
        assert stats['document_count'] == 100
        assert 'created_at' in stats
        
        # 验证调用
        mock_get_collection.assert_called_once_with(collection_name)
        mock_collection.count.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_collection_stats_not_found(self, vector_service: VectorService):
        """测试获取不存在集合的统计信息"""
        collection_name = "nonexistent_collection"
        
        with patch.object(vector_service, 'get_collection') as mock_get_collection:
            mock_get_collection.side_effect = VectorServiceError("集合不存在")
            
            with pytest.raises(VectorServiceError):
                await vector_service.get_collection_stats(collection_name)
    
    @pytest.mark.asyncio
    async def test_list_collections_success(self, vector_service: VectorService):
        """测试列出所有集合成功"""
        with patch.object(vector_service, 'client') as mock_client:
            mock_client.list_collections.return_value = [
                MagicMock(name="collection1"),
                MagicMock(name="collection2"),
                MagicMock(name="collection3")
            ]
            
            collections = await vector_service.list_collections()
        
        assert len(collections) == 3
        assert "collection1" in collections
        assert "collection2" in collections
        assert "collection3" in collections
        
        mock_client.list_collections.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_list_collections_empty(self, vector_service: VectorService):
        """测试列出空集合列表"""
        with patch.object(vector_service, 'client') as mock_client:
            mock_client.list_collections.return_value = []
            
            collections = await vector_service.list_collections()
        
        assert collections == []
    
    @pytest.mark.asyncio
    async def test_similarity_search_success(self, vector_service: VectorService):
        """测试相似性搜索成功"""
        collection_name = "test_collection"
        query_vector = [0.1, 0.2, 0.3]
        
        with patch.object(vector_service, 'get_collection') as mock_get_collection:
            mock_collection = MagicMock()
            mock_get_collection.return_value = mock_collection
            
            mock_collection.query.return_value = {
                'ids': [['doc1', 'doc2']],
                'distances': [[0.1, 0.2]],
                'documents': [['Similar doc 1', 'Similar doc 2']],
                'metadatas': [[
                    {'document_id': 'uuid1'},
                    {'document_id': 'uuid2'}
                ]]
            }
            
            results = await vector_service.similarity_search(
                collection_name=collection_name,
                query_vector=query_vector,
                limit=5
            )
        
        assert len(results) == 2
        assert results[0]['content'] == 'Similar doc 1'
        assert results[0]['score'] == 0.9  # 1 - 0.1
        assert results[1]['content'] == 'Similar doc 2'
        assert results[1]['score'] == 0.8  # 1 - 0.2
        
        # 验证调用
        mock_collection.query.assert_called_once_with(
            query_embeddings=[query_vector],
            n_results=5,
            include=['documents', 'metadatas', 'distances']
        )
    
    @pytest.mark.asyncio
    async def test_batch_add_documents_success(self, vector_service: VectorService, 
                                              sample_documents: List[Dict[str, Any]]):
        """测试批量添加文档成功"""
        collection_name = "test_collection"
        batch_size = 2
        
        with patch.object(vector_service, 'add_documents') as mock_add:
            mock_add.side_effect = [
                ["doc1", "doc2"],  # 第一批
                ["doc3"]           # 第二批
            ]
            
            result = await vector_service.batch_add_documents(
                collection_name=collection_name,
                documents=sample_documents,
                batch_size=batch_size
            )
        
        assert result == ["doc1", "doc2", "doc3"]
        assert mock_add.call_count == 2
        
        # 验证批次调用
        first_call_args = mock_add.call_args_list[0]
        second_call_args = mock_add.call_args_list[1]
        
        assert len(first_call_args[1]['documents']) == 2
        assert len(second_call_args[1]['documents']) == 1
    
    @pytest.mark.asyncio
    async def test_batch_add_documents_empty_list(self, vector_service: VectorService):
        """测试批量添加空文档列表"""
        collection_name = "test_collection"
        
        result = await vector_service.batch_add_documents(
            collection_name=collection_name,
            documents=[]
        )
        
        assert result == []
    
    @pytest.mark.asyncio
    async def test_health_check_success(self, vector_service: VectorService):
        """测试健康检查成功"""
        with patch.object(vector_service, 'client') as mock_client:
            mock_client.heartbeat.return_value = True
            
            result = await vector_service.health_check()
        
        assert result['status'] == 'healthy'
        assert result['service'] == 'vector_service'
        assert 'timestamp' in result
        
        mock_client.heartbeat.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_health_check_failure(self, vector_service: VectorService):
        """测试健康检查失败"""
        with patch.object(vector_service, 'client') as mock_client:
            mock_client.heartbeat.side_effect = Exception("Service unavailable")
            
            result = await vector_service.health_check()
        
        assert result['status'] == 'unhealthy'
        assert result['service'] == 'vector_service'
        assert 'error' in result
        assert 'timestamp' in result
    
    @pytest.mark.asyncio
    async def test_cleanup_success(self, vector_service: VectorService):
        """测试清理资源成功"""
        with patch.object(vector_service, 'client') as mock_client:
            mock_client.reset.return_value = True
            
            result = await vector_service.cleanup()
        
        assert result is True
        assert vector_service.client is None
        mock_client.reset.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_cleanup_failure(self, vector_service: VectorService):
        """测试清理资源失败"""
        with patch.object(vector_service, 'client') as mock_client:
            mock_client.reset.side_effect = Exception("Cleanup failed")
            
            result = await vector_service.cleanup()
        
        assert result is False
        # 即使清理失败，也应该重置客户端
        assert vector_service.client is None
    
    def test_calculate_similarity_score(self, vector_service: VectorService):
        """测试计算相似度分数"""
        # 测试不同距离值
        assert vector_service._calculate_similarity_score(0.0) == 1.0  # 完全相似
        assert vector_service._calculate_similarity_score(0.5) == 0.5  # 中等相似
        assert vector_service._calculate_similarity_score(1.0) == 0.0  # 完全不相似
        assert vector_service._calculate_similarity_score(2.0) == 0.0  # 距离超过1，分数为0
    
    def test_format_search_results(self, vector_service: VectorService):
        """测试格式化搜索结果"""
        raw_results = {
            'ids': [['doc1', 'doc2']],
            'distances': [[0.1, 0.3]],
            'documents': [['Content 1', 'Content 2']],
            'metadatas': [[
                {'document_id': 'uuid1', 'source': 'file1.pdf'},
                {'document_id': 'uuid2', 'source': 'file2.pdf'}
            ]]
        }
        
        formatted = vector_service._format_search_results(raw_results)
        
        assert len(formatted) == 2
        assert formatted[0]['id'] == 'doc1'
        assert formatted[0]['content'] == 'Content 1'
        assert formatted[0]['score'] == 0.9
        assert formatted[0]['metadata']['document_id'] == 'uuid1'
        assert formatted[1]['id'] == 'doc2'
        assert formatted[1]['content'] == 'Content 2'
        assert formatted[1]['score'] == 0.7
        assert formatted[1]['metadata']['document_id'] == 'uuid2'
    
    def test_format_search_results_empty(self, vector_service: VectorService):
        """测试格式化空搜索结果"""
        raw_results = {
            'ids': [[]],
            'distances': [[]],
            'documents': [[]],
            'metadatas': [[]]
        }
        
        formatted = vector_service._format_search_results(raw_results)
        
        assert formatted == []
    
    def test_validate_documents_success(self, vector_service: VectorService, 
                                       sample_documents: List[Dict[str, Any]]):
        """测试文档验证成功"""
        # 应该不抛出异常
        vector_service._validate_documents(sample_documents)
    
    def test_validate_documents_missing_content(self, vector_service: VectorService):
        """测试文档验证缺少内容"""
        invalid_docs = [
            {
                "id": "doc1",
                "metadata": {"source": "test.pdf"}
                # 缺少 content 字段
            }
        ]
        
        with pytest.raises(VectorServiceError) as exc_info:
            vector_service._validate_documents(invalid_docs)
        
        assert "文档必须包含content字段" in str(exc_info.value)
    
    def test_validate_documents_empty_content(self, vector_service: VectorService):
        """测试文档验证空内容"""
        invalid_docs = [
            {
                "id": "doc1",
                "content": "",  # 空内容
                "metadata": {"source": "test.pdf"}
            }
        ]
        
        with pytest.raises(VectorServiceError) as exc_info:
            vector_service._validate_documents(invalid_docs)
        
        assert "文档内容不能为空" in str(exc_info.value)
    
    def test_validate_documents_missing_metadata(self, vector_service: VectorService):
        """测试文档验证缺少元数据"""
        invalid_docs = [
            {
                "id": "doc1",
                "content": "Valid content"
                # 缺少 metadata 字段
            }
        ]
        
        with pytest.raises(VectorServiceError) as exc_info:
            vector_service._validate_documents(invalid_docs)
        
        assert "文档必须包含metadata字段" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_concurrent_operations(self, vector_service: VectorService, 
                                        sample_documents: List[Dict[str, Any]]):
        """测试并发操作"""
        import asyncio
        
        collection_name = "concurrent_test"
        
        with patch.object(vector_service, 'get_collection') as mock_get_collection, \
             patch.object(vector_service, 'generate_embeddings') as mock_generate:
            
            mock_collection = MagicMock()
            mock_get_collection.return_value = mock_collection
            mock_generate.return_value = [[0.1, 0.2, 0.3]] * len(sample_documents)
            
            # 并发添加文档
            tasks = [
                vector_service.add_documents(collection_name, [doc])
                for doc in sample_documents
            ]
            
            results = await asyncio.gather(*tasks)
        
        # 验证所有操作都成功完成
        assert len(results) == 3
        assert all(len(result) == 1 for result in results)
        
        # 验证并发调用次数
        assert mock_get_collection.call_count == 3
        assert mock_generate.call_count == 3