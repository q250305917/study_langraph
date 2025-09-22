#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RAG服务测试模块

测试检索增强生成(RAG)服务功能，包括：
- 文档检索测试
- 上下文生成测试
- 答案生成测试
- 多轮对话测试
- 知识库集成测试
- 性能优化测试

作者: Assistant
创建时间: 2024-01-20
"""

import pytest
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock
from typing import List, Dict, Any, Optional

from src.services.rag_service import RAGService
from src.services.vector_service import VectorService
from src.services.llm_service import LLMService
from src.models.chat import ChatSession, ChatMessage
from src.models.document import Document, DocumentChunk
from src.models.user import User
from src.core.exceptions import RAGServiceError
from src.config import settings


class TestDocumentRetrieval:
    """
    文档检索测试类
    
    测试RAG服务的文档检索功能
    """
    
    @pytest.fixture
    def rag_service(self):
        """
        创建RAG服务实例
        
        Returns:
            RAGService: RAG服务实例
        """
        return RAGService()
    
    @pytest.fixture
    def sample_documents(self):
        """
        创建示例文档数据
        
        Returns:
            List[Dict]: 示例文档列表
        """
        return [
            {
                "id": "doc_1",
                "content": "Machine learning is a subset of artificial intelligence that focuses on algorithms.",
                "metadata": {
                    "title": "Introduction to Machine Learning",
                    "source": "ml_textbook.pdf",
                    "page": 1,
                    "relevance_score": 0.95
                }
            },
            {
                "id": "doc_2",
                "content": "Deep learning uses neural networks with multiple layers to model complex patterns.",
                "metadata": {
                    "title": "Deep Learning Fundamentals",
                    "source": "dl_guide.pdf",
                    "page": 15,
                    "relevance_score": 0.88
                }
            },
            {
                "id": "doc_3",
                "content": "Natural language processing enables computers to understand human language.",
                "metadata": {
                    "title": "NLP Basics",
                    "source": "nlp_handbook.pdf",
                    "page": 3,
                    "relevance_score": 0.82
                }
            }
        ]
    
    @pytest.mark.asyncio
    async def test_retrieve_relevant_documents_success(self, rag_service: RAGService, test_user: User, sample_documents: List[Dict]):
        """
        测试成功检索相关文档
        
        验证：
        - 文档检索正确执行
        - 返回相关文档
        - 相关性分数合理
        """
        query = "What is machine learning?"
        
        with patch.object(rag_service.vector_service, 'similarity_search') as mock_search:
            mock_search.return_value = sample_documents
            
            result = await rag_service.retrieve_relevant_documents(
                query=query,
                user_id=test_user.id,
                top_k=3
            )
        
        assert isinstance(result, list)
        assert len(result) == 3
        
        # 验证文档按相关性排序
        scores = [doc["metadata"]["relevance_score"] for doc in result]
        assert scores == sorted(scores, reverse=True)
        
        # 验证调用参数
        mock_search.assert_called_once_with(
            query=query,
            user_id=test_user.id,
            top_k=3,
            filters=None
        )
    
    @pytest.mark.asyncio
    async def test_retrieve_with_filters(self, rag_service: RAGService, test_user: User, sample_documents: List[Dict]):
        """
        测试带过滤条件的文档检索
        
        验证：
        - 过滤条件正确应用
        - 返回符合条件的文档
        """
        query = "deep learning concepts"
        filters = {
            "source": "dl_guide.pdf",
            "page_range": [10, 20]
        }
        
        filtered_docs = [doc for doc in sample_documents if "dl_guide.pdf" in doc["metadata"]["source"]]
        
        with patch.object(rag_service.vector_service, 'similarity_search') as mock_search:
            mock_search.return_value = filtered_docs
            
            result = await rag_service.retrieve_relevant_documents(
                query=query,
                user_id=test_user.id,
                top_k=5,
                filters=filters
            )
        
        assert len(result) == 1
        assert "dl_guide.pdf" in result[0]["metadata"]["source"]
        
        # 验证过滤条件传递
        mock_search.assert_called_once_with(
            query=query,
            user_id=test_user.id,
            top_k=5,
            filters=filters
        )
    
    @pytest.mark.asyncio
    async def test_retrieve_no_results(self, rag_service: RAGService, test_user: User):
        """
        测试无检索结果的情况
        
        验证：
        - 无结果时正确处理
        - 返回空列表
        """
        query = "very specific query with no matches"
        
        with patch.object(rag_service.vector_service, 'similarity_search') as mock_search:
            mock_search.return_value = []
            
            result = await rag_service.retrieve_relevant_documents(
                query=query,
                user_id=test_user.id,
                top_k=5
            )
        
        assert isinstance(result, list)
        assert len(result) == 0
    
    @pytest.mark.asyncio
    async def test_retrieve_with_threshold(self, rag_service: RAGService, test_user: User, sample_documents: List[Dict]):
        """
        测试带相关性阈值的检索
        
        验证：
        - 相关性阈值正确应用
        - 低于阈值的文档被过滤
        """
        query = "artificial intelligence"
        threshold = 0.85
        
        # 过滤高于阈值的文档
        high_relevance_docs = [
            doc for doc in sample_documents 
            if doc["metadata"]["relevance_score"] >= threshold
        ]
        
        with patch.object(rag_service.vector_service, 'similarity_search') as mock_search:
            mock_search.return_value = sample_documents
            
            result = await rag_service.retrieve_relevant_documents(
                query=query,
                user_id=test_user.id,
                top_k=5,
                threshold=threshold
            )
        
        # 验证只返回高于阈值的文档
        assert len(result) == len(high_relevance_docs)
        for doc in result:
            assert doc["metadata"]["relevance_score"] >= threshold
    
    @pytest.mark.asyncio
    async def test_retrieve_with_reranking(self, rag_service: RAGService, test_user: User, sample_documents: List[Dict]):
        """
        测试带重排序的文档检索
        
        验证：
        - 重排序算法正确应用
        - 文档顺序优化
        """
        query = "machine learning algorithms"
        
        with patch.object(rag_service.vector_service, 'similarity_search') as mock_search:
            mock_search.return_value = sample_documents
            
            with patch.object(rag_service, '_rerank_documents') as mock_rerank:
                # 模拟重排序结果
                reranked_docs = sample_documents[::-1]  # 反转顺序
                mock_rerank.return_value = reranked_docs
                
                result = await rag_service.retrieve_relevant_documents(
                    query=query,
                    user_id=test_user.id,
                    top_k=3,
                    enable_reranking=True
                )
        
        assert len(result) == 3
        
        # 验证重排序被调用
        mock_rerank.assert_called_once_with(
            query=query,
            documents=sample_documents
        )


class TestContextGeneration:
    """
    上下文生成测试类
    
    测试RAG服务的上下文生成功能
    """
    
    @pytest.fixture
    def rag_service(self):
        """
        创建RAG服务实例
        
        Returns:
            RAGService: RAG服务实例
        """
        return RAGService()
    
    @pytest.mark.asyncio
    async def test_generate_context_success(self, rag_service: RAGService, test_user: User):
        """
        测试成功生成上下文
        
        验证：
        - 上下文正确生成
        - 文档内容合理组织
        - 长度控制正确
        """
        query = "Explain machine learning"
        documents = [
            {
                "content": "Machine learning is a subset of AI that enables computers to learn.",
                "metadata": {"source": "ml_guide.pdf", "page": 1}
            },
            {
                "content": "There are three main types: supervised, unsupervised, and reinforcement learning.",
                "metadata": {"source": "ml_guide.pdf", "page": 2}
            }
        ]
        
        context = await rag_service.generate_context(
            query=query,
            documents=documents,
            max_length=500
        )
        
        assert isinstance(context, str)
        assert len(context) > 0
        assert len(context) <= 500
        
        # 验证包含文档内容
        assert "machine learning" in context.lower()
        assert "supervised" in context.lower() or "unsupervised" in context.lower()
    
    @pytest.mark.asyncio
    async def test_generate_context_with_template(self, rag_service: RAGService):
        """
        测试使用模板生成上下文
        
        验证：
        - 模板正确应用
        - 变量替换正确
        - 格式化正确
        """
        query = "What is deep learning?"
        documents = [
            {
                "content": "Deep learning uses neural networks with multiple layers.",
                "metadata": {"source": "dl_book.pdf"}
            }
        ]
        
        template = """Based on the following information:
        
{documents}
        
Please answer the question: {query}"""
        
        context = await rag_service.generate_context(
            query=query,
            documents=documents,
            template=template
        )
        
        assert "Based on the following information:" in context
        assert query in context
        assert "Deep learning uses neural networks" in context
    
    @pytest.mark.asyncio
    async def test_generate_context_empty_documents(self, rag_service: RAGService):
        """
        测试空文档列表的上下文生成
        
        验证：
        - 空文档时正确处理
        - 返回合理的默认上下文
        """
        query = "What is AI?"
        documents = []
        
        context = await rag_service.generate_context(
            query=query,
            documents=documents
        )
        
        assert isinstance(context, str)
        # 应该包含查询信息或默认提示
        assert len(context) > 0
    
    @pytest.mark.asyncio
    async def test_generate_context_length_limit(self, rag_service: RAGService):
        """
        测试上下文长度限制
        
        验证：
        - 长度限制正确应用
        - 内容截断合理
        - 重要信息保留
        """
        query = "Explain neural networks"
        
        # 创建长文档
        long_documents = [
            {
                "content": "This is a very long document about neural networks. " * 100,
                "metadata": {"source": "long_doc.pdf"}
            }
        ]
        
        max_length = 200
        context = await rag_service.generate_context(
            query=query,
            documents=long_documents,
            max_length=max_length
        )
        
        assert len(context) <= max_length
        assert "neural networks" in context.lower()
    
    @pytest.mark.asyncio
    async def test_generate_context_with_metadata(self, rag_service: RAGService):
        """
        测试包含元数据的上下文生成
        
        验证：
        - 元数据正确包含
        - 来源信息清晰
        - 格式化美观
        """
        query = "What are the applications of AI?"
        documents = [
            {
                "content": "AI is used in healthcare for diagnosis and treatment.",
                "metadata": {
                    "source": "ai_applications.pdf",
                    "page": 5,
                    "author": "Dr. Smith"
                }
            }
        ]
        
        context = await rag_service.generate_context(
            query=query,
            documents=documents,
            include_metadata=True
        )
        
        assert "ai_applications.pdf" in context
        assert "page 5" in context.lower() or "5" in context
        assert "healthcare" in context.lower()


class TestAnswerGeneration:
    """
    答案生成测试类
    
    测试RAG服务的答案生成功能
    """
    
    @pytest.fixture
    def rag_service(self):
        """
        创建RAG服务实例
        
        Returns:
            RAGService: RAG服务实例
        """
        return RAGService()
    
    @pytest.mark.asyncio
    async def test_generate_answer_success(self, rag_service: RAGService, test_user: User):
        """
        测试成功生成答案
        
        验证：
        - 答案正确生成
        - 基于上下文回答
        - 答案质量合理
        """
        query = "What is machine learning?"
        context = "Machine learning is a subset of artificial intelligence that enables computers to learn and improve from experience without being explicitly programmed."
        
        mock_response = {
            "answer": "Machine learning is a branch of artificial intelligence that allows computers to learn and make decisions from data without explicit programming. It involves algorithms that can identify patterns and make predictions.",
            "confidence": 0.92,
            "sources_used": ["ml_guide.pdf"],
            "reasoning": "Based on the provided context about machine learning being a subset of AI."
        }
        
        with patch.object(rag_service.llm_service, 'generate_response') as mock_generate:
            mock_generate.return_value = mock_response
            
            result = await rag_service.generate_answer(
                query=query,
                context=context,
                user_id=test_user.id
            )
        
        assert isinstance(result, dict)
        assert "answer" in result
        assert "confidence" in result
        assert len(result["answer"]) > 0
        assert result["confidence"] > 0.8
        
        # 验证LLM服务调用
        mock_generate.assert_called_once()
        call_args = mock_generate.call_args[1]
        assert call_args["prompt"].find(query) != -1
        assert call_args["prompt"].find(context) != -1
    
    @pytest.mark.asyncio
    async def test_generate_answer_with_chat_history(self, rag_service: RAGService, test_user: User):
        """
        测试基于聊天历史生成答案
        
        验证：
        - 聊天历史正确使用
        - 上下文连贯性
        - 多轮对话支持
        """
        query = "Can you give me more details?"
        context = "Deep learning is a subset of machine learning that uses neural networks."
        
        chat_history = [
            {"role": "user", "content": "What is deep learning?"},
            {"role": "assistant", "content": "Deep learning is a machine learning technique that uses neural networks with multiple layers."}
        ]
        
        mock_response = {
            "answer": "Deep learning uses multiple layers of neural networks to automatically learn features from data. It's particularly effective for tasks like image recognition and natural language processing.",
            "confidence": 0.89
        }
        
        with patch.object(rag_service.llm_service, 'generate_response') as mock_generate:
            mock_generate.return_value = mock_response
            
            result = await rag_service.generate_answer(
                query=query,
                context=context,
                user_id=test_user.id,
                chat_history=chat_history
            )
        
        assert "answer" in result
        assert "neural networks" in result["answer"].lower()
        
        # 验证聊天历史被包含在提示中
        mock_generate.assert_called_once()
        call_args = mock_generate.call_args[1]
        prompt = call_args["prompt"]
        assert "What is deep learning?" in prompt
    
    @pytest.mark.asyncio
    async def test_generate_answer_streaming(self, rag_service: RAGService, test_user: User):
        """
        测试流式答案生成
        
        验证：
        - 流式生成正确工作
        - 实时返回内容
        - 完整性保证
        """
        query = "Explain neural networks in detail"
        context = "Neural networks are computing systems inspired by biological neural networks."
        
        # 模拟流式响应
        async def mock_stream():
            chunks = [
                "Neural networks are",
                " computational models",
                " inspired by the brain",
                " that can learn patterns",
                " from data."
            ]
            for chunk in chunks:
                yield {"content": chunk, "done": False}
            yield {"content": "", "done": True}
        
        with patch.object(rag_service.llm_service, 'generate_response_stream') as mock_stream_generate:
            mock_stream_generate.return_value = mock_stream()
            
            result_chunks = []
            async for chunk in rag_service.generate_answer_stream(
                query=query,
                context=context,
                user_id=test_user.id
            ):
                result_chunks.append(chunk)
        
        assert len(result_chunks) > 0
        
        # 验证最后一个chunk标记完成
        last_chunk = result_chunks[-1]
        assert last_chunk.get("done") is True
        
        # 验证内容连贯性
        full_content = "".join([chunk.get("content", "") for chunk in result_chunks[:-1]])
        assert "neural networks" in full_content.lower()
    
    @pytest.mark.asyncio
    async def test_generate_answer_with_citations(self, rag_service: RAGService, test_user: User):
        """
        测试带引用的答案生成
        
        验证：
        - 引用信息正确生成
        - 来源追踪准确
        - 格式化正确
        """
        query = "What are the benefits of machine learning?"
        context = "Machine learning provides automation and improved decision-making capabilities."
        
        documents = [
            {
                "content": "ML automates complex tasks",
                "metadata": {"source": "ml_benefits.pdf", "page": 3}
            },
            {
                "content": "ML improves decision accuracy",
                "metadata": {"source": "ai_research.pdf", "page": 15}
            }
        ]
        
        mock_response = {
            "answer": "Machine learning offers several benefits including task automation and enhanced decision-making accuracy.",
            "citations": [
                {"source": "ml_benefits.pdf", "page": 3, "relevance": "automation"},
                {"source": "ai_research.pdf", "page": 15, "relevance": "decision accuracy"}
            ]
        }
        
        with patch.object(rag_service.llm_service, 'generate_response') as mock_generate:
            mock_generate.return_value = mock_response
            
            result = await rag_service.generate_answer(
                query=query,
                context=context,
                user_id=test_user.id,
                documents=documents,
                include_citations=True
            )
        
        assert "citations" in result
        assert len(result["citations"]) == 2
        
        # 验证引用格式
        for citation in result["citations"]:
            assert "source" in citation
            assert "page" in citation
    
    @pytest.mark.asyncio
    async def test_generate_answer_error_handling(self, rag_service: RAGService, test_user: User):
        """
        测试答案生成的错误处理
        
        验证：
        - LLM错误正确处理
        - 降级策略生效
        - 错误信息清晰
        """
        query = "What is AI?"
        context = "Artificial intelligence is the simulation of human intelligence."
        
        with patch.object(rag_service.llm_service, 'generate_response') as mock_generate:
            mock_generate.side_effect = Exception("LLM service unavailable")
            
            with pytest.raises(RAGServiceError) as exc_info:
                await rag_service.generate_answer(
                    query=query,
                    context=context,
                    user_id=test_user.id
                )
        
        assert "LLM service unavailable" in str(exc_info.value)


class TestMultiTurnConversation:
    """
    多轮对话测试类
    
    测试RAG服务的多轮对话功能
    """
    
    @pytest.fixture
    def rag_service(self):
        """
        创建RAG服务实例
        
        Returns:
            RAGService: RAG服务实例
        """
        return RAGService()
    
    @pytest.mark.asyncio
    async def test_multi_turn_conversation_success(self, rag_service: RAGService, test_user: User):
        """
        测试成功的多轮对话
        
        验证：
        - 对话上下文保持
        - 历史信息利用
        - 连贯性维护
        """
        session_id = "session_123"
        
        # 第一轮对话
        query1 = "What is machine learning?"
        
        with patch.object(rag_service, 'retrieve_relevant_documents') as mock_retrieve:
            mock_retrieve.return_value = [
                {"content": "ML is a subset of AI", "metadata": {"source": "ml.pdf"}}
            ]
            
            with patch.object(rag_service, 'generate_answer') as mock_generate:
                mock_generate.return_value = {
                    "answer": "Machine learning is a subset of artificial intelligence.",
                    "confidence": 0.9
                }
                
                result1 = await rag_service.process_query(
                    query=query1,
                    user_id=test_user.id,
                    session_id=session_id
                )
        
        # 第二轮对话（引用前一轮）
        query2 = "Can you give me examples of it?"
        
        with patch.object(rag_service, 'retrieve_relevant_documents') as mock_retrieve:
            mock_retrieve.return_value = [
                {"content": "Examples include image recognition", "metadata": {"source": "examples.pdf"}}
            ]
            
            with patch.object(rag_service, 'generate_answer') as mock_generate:
                mock_generate.return_value = {
                    "answer": "Examples of machine learning include image recognition, natural language processing, and recommendation systems.",
                    "confidence": 0.88
                }
                
                result2 = await rag_service.process_query(
                    query=query2,
                    user_id=test_user.id,
                    session_id=session_id
                )
        
        assert "answer" in result1
        assert "answer" in result2
        assert "examples" in result2["answer"].lower()
        
        # 验证第二轮调用包含了聊天历史
        mock_generate.assert_called()
        call_args = mock_generate.call_args[1]
        assert "chat_history" in call_args
    
    @pytest.mark.asyncio
    async def test_conversation_context_management(self, rag_service: RAGService, test_user: User):
        """
        测试对话上下文管理
        
        验证：
        - 上下文长度控制
        - 历史消息压缩
        - 重要信息保留
        """
        session_id = "session_456"
        
        # 模拟长对话历史
        long_history = [
            {"role": "user", "content": f"Question {i}"}
            for i in range(20)
        ]
        
        with patch.object(rag_service, '_get_conversation_history') as mock_get_history:
            mock_get_history.return_value = long_history
            
            with patch.object(rag_service, '_compress_conversation_history') as mock_compress:
                compressed_history = long_history[-10:]  # 保留最近10条
                mock_compress.return_value = compressed_history
                
                with patch.object(rag_service, 'generate_answer') as mock_generate:
                    mock_generate.return_value = {"answer": "Compressed context answer"}
                    
                    result = await rag_service.process_query(
                        query="New question",
                        user_id=test_user.id,
                        session_id=session_id
                    )
        
        # 验证历史压缩被调用
        mock_compress.assert_called_once_with(long_history)
        
        # 验证使用压缩后的历史
        mock_generate.assert_called_once()
        call_args = mock_generate.call_args[1]
        assert len(call_args["chat_history"]) <= 10
    
    @pytest.mark.asyncio
    async def test_conversation_topic_tracking(self, rag_service: RAGService, test_user: User):
        """
        测试对话主题跟踪
        
        验证：
        - 主题变化检测
        - 上下文切换处理
        - 相关性维护
        """
        session_id = "session_789"
        
        # 第一个主题：机器学习
        query1 = "What is machine learning?"
        
        with patch.object(rag_service, '_detect_topic_change') as mock_topic_change:
            mock_topic_change.return_value = False  # 新对话，无主题变化
            
            with patch.object(rag_service, 'process_query') as mock_process:
                mock_process.return_value = {"answer": "ML answer", "topic": "machine_learning"}
                
                result1 = await rag_service.process_query_with_topic_tracking(
                    query=query1,
                    user_id=test_user.id,
                    session_id=session_id
                )
        
        # 第二个主题：深度学习（相关主题）
        query2 = "What about deep learning?"
        
        with patch.object(rag_service, '_detect_topic_change') as mock_topic_change:
            mock_topic_change.return_value = False  # 相关主题，无需切换
            
            result2 = await rag_service.process_query_with_topic_tracking(
                query=query2,
                user_id=test_user.id,
                session_id=session_id
            )
        
        # 第三个主题：完全不同的主题
        query3 = "What's the weather like?"
        
        with patch.object(rag_service, '_detect_topic_change') as mock_topic_change:
            mock_topic_change.return_value = True  # 主题变化
            
            with patch.object(rag_service, '_reset_conversation_context') as mock_reset:
                result3 = await rag_service.process_query_with_topic_tracking(
                    query=query3,
                    user_id=test_user.id,
                    session_id=session_id
                )
        
        # 验证主题变化时重置上下文
        mock_reset.assert_called_once_with(session_id)


class TestKnowledgeBaseIntegration:
    """
    知识库集成测试类
    
    测试RAG服务与知识库的集成功能
    """
    
    @pytest.fixture
    def rag_service(self):
        """
        创建RAG服务实例
        
        Returns:
            RAGService: RAG服务实例
        """
        return RAGService()
    
    @pytest.mark.asyncio
    async def test_multiple_knowledge_base_search(self, rag_service: RAGService, test_user: User):
        """
        测试多知识库搜索
        
        验证：
        - 多个知识库同时搜索
        - 结果合并正确
        - 来源标识清晰
        """
        query = "What is artificial intelligence?"
        
        # 模拟多个知识库的搜索结果
        kb1_results = [
            {"content": "AI from academic papers", "metadata": {"kb": "academic", "source": "paper1.pdf"}}
        ]
        kb2_results = [
            {"content": "AI from industry reports", "metadata": {"kb": "industry", "source": "report1.pdf"}}
        ]
        
        with patch.object(rag_service, '_search_knowledge_base') as mock_search:
            def search_side_effect(kb_name, query, user_id, top_k):
                if kb_name == "academic":
                    return kb1_results
                elif kb_name == "industry":
                    return kb2_results
                return []
            
            mock_search.side_effect = search_side_effect
            
            result = await rag_service.search_multiple_knowledge_bases(
                query=query,
                user_id=test_user.id,
                knowledge_bases=["academic", "industry"],
                top_k_per_kb=5
            )
        
        assert len(result) == 2
        
        # 验证来源标识
        kb_sources = [doc["metadata"]["kb"] for doc in result]
        assert "academic" in kb_sources
        assert "industry" in kb_sources
    
    @pytest.mark.asyncio
    async def test_knowledge_base_filtering(self, rag_service: RAGService, test_user: User):
        """
        测试知识库过滤
        
        验证：
        - 用户权限过滤
        - 内容类型过滤
        - 时间范围过滤
        """
        query = "Recent AI developments"
        
        filters = {
            "user_access_level": "premium",
            "content_type": "research_paper",
            "date_range": {"start": "2023-01-01", "end": "2024-01-01"}
        }
        
        filtered_results = [
            {
                "content": "Recent AI breakthrough in 2023",
                "metadata": {
                    "access_level": "premium",
                    "content_type": "research_paper",
                    "date": "2023-06-15"
                }
            }
        ]
        
        with patch.object(rag_service.vector_service, 'similarity_search') as mock_search:
            mock_search.return_value = filtered_results
            
            result = await rag_service.retrieve_relevant_documents(
                query=query,
                user_id=test_user.id,
                filters=filters
            )
        
        assert len(result) == 1
        assert result[0]["metadata"]["access_level"] == "premium"
        assert result[0]["metadata"]["content_type"] == "research_paper"
    
    @pytest.mark.asyncio
    async def test_knowledge_base_update_integration(self, rag_service: RAGService, test_user: User):
        """
        测试知识库更新集成
        
        验证：
        - 实时更新检测
        - 增量索引更新
        - 缓存失效处理
        """
        # 模拟知识库更新事件
        update_event = {
            "type": "document_added",
            "document_id": "new_doc_123",
            "knowledge_base": "technical_docs",
            "timestamp": "2024-01-20T10:00:00Z"
        }
        
        with patch.object(rag_service, '_handle_knowledge_base_update') as mock_handle_update:
            mock_handle_update.return_value = True
            
            with patch.object(rag_service, '_invalidate_cache') as mock_invalidate:
                result = await rag_service.handle_knowledge_base_update(update_event)
        
        assert result is True
        
        # 验证更新处理和缓存失效
        mock_handle_update.assert_called_once_with(update_event)
        mock_invalidate.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_cross_knowledge_base_reasoning(self, rag_service: RAGService, test_user: User):
        """
        测试跨知识库推理
        
        验证：
        - 跨库信息整合
        - 关联性分析
        - 综合答案生成
        """
        query = "How does machine learning apply to healthcare?"
        
        # 来自不同知识库的相关文档
        ml_docs = [
            {"content": "ML algorithms for pattern recognition", "metadata": {"kb": "ml_research"}}
        ]
        healthcare_docs = [
            {"content": "Healthcare diagnosis challenges", "metadata": {"kb": "healthcare"}}
        ]
        
        with patch.object(rag_service, 'search_multiple_knowledge_bases') as mock_multi_search:
            mock_multi_search.return_value = ml_docs + healthcare_docs
            
            with patch.object(rag_service, '_perform_cross_kb_reasoning') as mock_reasoning:
                mock_reasoning.return_value = {
                    "integrated_context": "ML pattern recognition can help with healthcare diagnosis",
                    "cross_references": [("ml_research", "healthcare")]
                }
                
                result = await rag_service.generate_cross_kb_answer(
                    query=query,
                    user_id=test_user.id,
                    knowledge_bases=["ml_research", "healthcare"]
                )
        
        assert "integrated_context" in result
        assert "cross_references" in result
        
        # 验证跨库推理被调用
        mock_reasoning.assert_called_once()


class TestPerformanceOptimization:
    """
    性能优化测试类
    
    测试RAG服务的性能优化功能
    """
    
    @pytest.fixture
    def rag_service(self):
        """
        创建RAG服务实例
        
        Returns:
            RAGService: RAG服务实例
        """
        return RAGService()
    
    @pytest.mark.asyncio
    async def test_caching_optimization(self, rag_service: RAGService, test_user: User):
        """
        测试缓存优化
        
        验证：
        - 查询结果缓存
        - 缓存命中率
        - 缓存更新策略
        """
        query = "What is machine learning?"
        
        # 第一次查询
        with patch.object(rag_service, 'retrieve_relevant_documents') as mock_retrieve:
            mock_retrieve.return_value = [{"content": "ML is AI subset"}]
            
            with patch.object(rag_service, 'generate_answer') as mock_generate:
                mock_generate.return_value = {"answer": "ML answer", "confidence": 0.9}
                
                result1 = await rag_service.process_query_with_cache(
                    query=query,
                    user_id=test_user.id
                )
        
        # 第二次相同查询（应该使用缓存）
        result2 = await rag_service.process_query_with_cache(
            query=query,
            user_id=test_user.id
        )
        
        assert result1 == result2
        
        # 验证第二次查询使用了缓存（检索和生成只调用一次）
        mock_retrieve.assert_called_once()
        mock_generate.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_parallel_processing_optimization(self, rag_service: RAGService, test_user: User):
        """
        测试并行处理优化
        
        验证：
        - 并行文档检索
        - 并行向量计算
        - 性能提升效果
        """
        queries = [
            "What is machine learning?",
            "What is deep learning?",
            "What is neural networks?"
        ]
        
        with patch.object(rag_service, 'retrieve_relevant_documents') as mock_retrieve:
            mock_retrieve.return_value = [{"content": "Sample content"}]
            
            with patch.object(rag_service, 'generate_answer') as mock_generate:
                mock_generate.return_value = {"answer": "Sample answer"}
                
                results = await rag_service.process_queries_parallel(
                    queries=queries,
                    user_id=test_user.id,
                    max_workers=3
                )
        
        assert len(results) == len(queries)
        
        # 验证并行处理（所有查询都被处理）
        assert mock_retrieve.call_count == len(queries)
        assert mock_generate.call_count == len(queries)
    
    @pytest.mark.asyncio
    async def test_memory_optimization(self, rag_service: RAGService, test_user: User):
        """
        测试内存优化
        
        验证：
        - 内存使用控制
        - 大文档处理
        - 内存清理机制
        """
        # 模拟大量文档处理
        large_query = "Comprehensive analysis of AI technologies"
        
        with patch.object(rag_service, '_optimize_memory_usage') as mock_optimize:
            mock_optimize.return_value = True
            
            with patch.object(rag_service, 'retrieve_relevant_documents') as mock_retrieve:
                # 模拟大量文档
                large_docs = [{"content": f"Document {i}"} for i in range(1000)]
                mock_retrieve.return_value = large_docs
                
                result = await rag_service.process_large_query(
                    query=large_query,
                    user_id=test_user.id,
                    memory_limit="500MB"
                )
        
        # 验证内存优化被调用
        mock_optimize.assert_called()
        
        # 验证结果正确返回
        assert "answer" in result
    
    @pytest.mark.asyncio
    async def test_response_time_optimization(self, rag_service: RAGService, test_user: User):
        """
        测试响应时间优化
        
        验证：
        - 响应时间监控
        - 性能瓶颈识别
        - 优化策略应用
        """
        query = "Quick response test"
        
        with patch('time.time') as mock_time:
            # 模拟时间测量
            mock_time.side_effect = [0, 0.5, 1.0]  # 开始、中间、结束时间
            
            with patch.object(rag_service, '_apply_speed_optimizations') as mock_speed_opt:
                mock_speed_opt.return_value = True
                
                result = await rag_service.process_query_optimized(
                    query=query,
                    user_id=test_user.id,
                    target_response_time=1.0
                )
        
        assert "answer" in result
        assert "response_time" in result
        
        # 验证速度优化被应用
        mock_speed_opt.assert_called()
    
    @pytest.mark.asyncio
    async def test_batch_processing_optimization(self, rag_service: RAGService, test_user: User):
        """
        测试批处理优化
        
        验证：
        - 批量查询处理
        - 资源利用率优化
        - 吞吐量提升
        """
        batch_queries = [
            {"id": f"query_{i}", "text": f"Question {i}"}
            for i in range(50)
        ]
        
        with patch.object(rag_service, '_process_batch_efficiently') as mock_batch:
            mock_batch.return_value = [
                {"id": f"query_{i}", "answer": f"Answer {i}"}
                for i in range(50)
            ]
            
            results = await rag_service.process_query_batch(
                queries=batch_queries,
                user_id=test_user.id,
                batch_size=10
            )
        
        assert len(results) == len(batch_queries)
        
        # 验证批处理优化被调用
        mock_batch.assert_called()
        
        # 验证批处理参数
        call_args = mock_batch.call_args[1]
        assert call_args["batch_size"] == 10
    
    @pytest.mark.asyncio
    async def test_performance_monitoring(self, rag_service: RAGService):
        """
        测试性能监控
        
        验证：
        - 性能指标收集
        - 监控数据准确性
        - 报告生成正确
        """
        with patch.object(rag_service, '_collect_performance_metrics') as mock_collect:
            mock_metrics = {
                "avg_response_time": 0.8,
                "queries_per_second": 25,
                "cache_hit_rate": 0.75,
                "memory_usage": "60%",
                "error_rate": 0.02
            }
            mock_collect.return_value = mock_metrics
            
            metrics = await rag_service.get_performance_metrics()
        
        assert "avg_response_time" in metrics
        assert "queries_per_second" in metrics
        assert "cache_hit_rate" in metrics
        assert metrics["avg_response_time"] == 0.8
        assert metrics["cache_hit_rate"] == 0.75
        
        # 验证指标收集被调用
        mock_collect.assert_called_once()