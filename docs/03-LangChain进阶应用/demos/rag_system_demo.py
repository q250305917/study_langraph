#!/usr/bin/env python3
"""
LangChain RAG系统设计与优化演示

本文件演示RAG(Retrieval-Augmented Generation)系统的设计与优化，包括：
1. RAG系统架构设计
2. 高级检索策略
3. 向量数据库优化
4. 重排序与过滤
5. 多模态RAG
6. 实时更新机制
7. 性能监控与优化

作者: LangChain学习教程
创建时间: 2024年1月
"""

import os
import json
import time
import asyncio
import logging
import numpy as np
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Union, Tuple, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

# LangChain核心导入
from langchain.schema import Document, BaseRetriever
from langchain.vectorstores import FAISS, Chroma, Pinecone
from langchain.embeddings import OpenAIEmbeddings, HuggingFaceEmbeddings
from langchain.text_splitter import RecursiveCharacterTextSplitter, TokenTextSplitter
from langchain.document_loaders import TextLoader, PDFLoader, WebBaseLoader
from langchain.retrievers import ContextualCompressionRetriever, EnsembleRetriever
from langchain.retrievers.document_compressors import LLMChainExtractor
from langchain.chains import RetrievalQA, ConversationalRetrievalChain
from langchain.memory import ConversationBufferMemory
from langchain.prompts import PromptTemplate

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RetrievalStrategy(Enum):
    """
    检索策略枚举
    """
    SIMILARITY = "similarity"
    MMR = "mmr"  # Maximum Marginal Relevance
    SIMILARITY_SCORE_THRESHOLD = "similarity_score_threshold"
    ENSEMBLE = "ensemble"
    CONTEXTUAL_COMPRESSION = "contextual_compression"
    HYBRID = "hybrid"


class RerankingMethod(Enum):
    """
    重排序方法枚举
    """
    NONE = "none"
    LLM_BASED = "llm_based"
    CROSS_ENCODER = "cross_encoder"
    DIVERSITY_BASED = "diversity_based"
    TEMPORAL = "temporal"
    RELEVANCE_SCORE = "relevance_score"


class GenerationMode(Enum):
    """
    生成模式枚举
    """
    SIMPLE = "simple"
    CONVERSATIONAL = "conversational"
    MULTI_TURN = "multi_turn"
    STREAMING = "streaming"
    BATCH = "batch"


@dataclass
class DocumentChunk:
    """
    文档块数据类
    """
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    embedding: Optional[List[float]] = None
    chunk_id: Optional[str] = None
    source: Optional[str] = None
    timestamp: Optional[datetime] = None
    relevance_score: Optional[float] = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()
        if self.chunk_id is None:
            self.chunk_id = f"chunk_{hash(self.content)}_{int(time.time())}"


@dataclass
class RAGConfig:
    """
    RAG系统配置
    """
    # 向量数据库配置
    vector_store_type: str = "faiss"
    embedding_model: str = "openai"
    embedding_dimension: int = 1536
    
    # 文档处理配置
    chunk_size: int = 1000
    chunk_overlap: int = 200
    text_splitter_type: str = "recursive"
    
    # 检索配置
    retrieval_strategy: RetrievalStrategy = RetrievalStrategy.SIMILARITY
    top_k: int = 5
    score_threshold: float = 0.7
    mmr_diversity_score: float = 0.5
    
    # 重排序配置
    reranking_method: RerankingMethod = RerankingMethod.NONE
    rerank_top_k: int = 10
    
    # 生成配置
    generation_mode: GenerationMode = GenerationMode.SIMPLE
    max_tokens: int = 1000
    temperature: float = 0.7
    
    # 性能配置
    enable_caching: bool = True
    cache_ttl: int = 3600  # 缓存时间（秒）
    enable_async: bool = True
    batch_size: int = 10


@dataclass
class RAGMetrics:
    """
    RAG系统性能指标
    """
    retrieval_time: float = 0.0
    generation_time: float = 0.0
    total_time: float = 0.0
    retrieved_docs_count: int = 0
    relevance_score: float = 0.0
    diversity_score: float = 0.0
    answer_quality: float = 0.0
    cache_hit_rate: float = 0.0
    memory_usage: float = 0.0


class DocumentProcessor:
    """
    文档处理器
    
    负责文档加载、分块、预处理等功能
    """
    
    def __init__(self, config: RAGConfig):
        self.config = config
        self.logger = logging.getLogger(f"{__name__}.DocumentProcessor")
        self._setup_text_splitter()
    
    def _setup_text_splitter(self):
        """
        设置文本分割器
        """
        if self.config.text_splitter_type == "recursive":
            self.text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=self.config.chunk_size,
                chunk_overlap=self.config.chunk_overlap,
                separators=["\n\n", "\n", "。", "！", "？", ";", ":", " ", ""]
            )
        elif self.config.text_splitter_type == "token":
            self.text_splitter = TokenTextSplitter(
                chunk_size=self.config.chunk_size,
                chunk_overlap=self.config.chunk_overlap
            )
        else:
            raise ValueError(f"不支持的文本分割器类型: {self.config.text_splitter_type}")
    
    def process_documents(self, documents: List[Document]) -> List[DocumentChunk]:
        """
        处理文档列表
        
        Args:
            documents: 文档列表
            
        Returns:
            List[DocumentChunk]: 处理后的文档块列表
        """
        chunks = []
        
        for doc in documents:
            try:
                # 分割文档
                splits = self.text_splitter.split_documents([doc])
                
                # 转换为DocumentChunk
                for split in splits:
                    chunk = DocumentChunk(
                        content=split.page_content,
                        metadata=split.metadata,
                        source=split.metadata.get('source', 'unknown')
                    )
                    chunks.append(chunk)
                    
            except Exception as e:
                self.logger.error(f"处理文档失败: {str(e)}")
                continue
        
        self.logger.info(f"成功处理 {len(documents)} 个文档，生成 {len(chunks)} 个块")
        return chunks
    
    def load_from_files(self, file_paths: List[str]) -> List[Document]:
        """
        从文件加载文档
        
        Args:
            file_paths: 文件路径列表
            
        Returns:
            List[Document]: 加载的文档列表
        """
        documents = []
        
        for file_path in file_paths:
            try:
                path = Path(file_path)
                
                if path.suffix.lower() == '.txt':
                    loader = TextLoader(file_path, encoding='utf-8')
                elif path.suffix.lower() == '.pdf':
                    loader = PDFLoader(file_path)
                else:
                    self.logger.warning(f"不支持的文件类型: {path.suffix}")
                    continue
                
                docs = loader.load()
                documents.extend(docs)
                
            except Exception as e:
                self.logger.error(f"加载文件 {file_path} 失败: {str(e)}")
                continue
        
        self.logger.info(f"成功加载 {len(documents)} 个文档")
        return documents
    
    def load_from_urls(self, urls: List[str]) -> List[Document]:
        """
        从URL加载文档
        
        Args:
            urls: URL列表
            
        Returns:
            List[Document]: 加载的文档列表
        """
        documents = []
        
        for url in urls:
            try:
                loader = WebBaseLoader(url)
                docs = loader.load()
                documents.extend(docs)
                
            except Exception as e:
                self.logger.error(f"加载URL {url} 失败: {str(e)}")
                continue
        
        self.logger.info(f"成功从 {len(urls)} 个URL加载 {len(documents)} 个文档")
        return documents


class VectorStoreManager:
    """
    向量数据库管理器
    
    负责向量数据库的创建、管理和优化
    """
    
    def __init__(self, config: RAGConfig):
        self.config = config
        self.logger = logging.getLogger(f"{__name__}.VectorStoreManager")
        self.vector_store = None
        self.embeddings = None
        self._setup_embeddings()
    
    def _setup_embeddings(self):
        """
        设置嵌入模型
        """
        if self.config.embedding_model == "openai":
            self.embeddings = OpenAIEmbeddings()
        elif self.config.embedding_model == "huggingface":
            self.embeddings = HuggingFaceEmbeddings(
                model_name="sentence-transformers/all-MiniLM-L6-v2"
            )
        else:
            raise ValueError(f"不支持的嵌入模型: {self.config.embedding_model}")
    
    def create_vector_store(self, chunks: List[DocumentChunk]) -> Any:
        """
        创建向量数据库
        
        Args:
            chunks: 文档块列表
            
        Returns:
            向量数据库实例
        """
        # 转换为Document格式
        documents = []
        for chunk in chunks:
            doc = Document(
                page_content=chunk.content,
                metadata=chunk.metadata
            )
            documents.append(doc)
        
        if self.config.vector_store_type == "faiss":
            self.vector_store = FAISS.from_documents(
                documents=documents,
                embedding=self.embeddings
            )
        elif self.config.vector_store_type == "chroma":
            self.vector_store = Chroma.from_documents(
                documents=documents,
                embedding=self.embeddings,
                persist_directory="./chroma_db"
            )
        else:
            raise ValueError(f"不支持的向量数据库类型: {self.config.vector_store_type}")
        
        self.logger.info(f"成功创建 {self.config.vector_store_type} 向量数据库，包含 {len(chunks)} 个文档块")
        return self.vector_store
    
    def add_documents(self, chunks: List[DocumentChunk]):
        """
        添加文档到向量数据库
        
        Args:
            chunks: 新的文档块列表
        """
        if self.vector_store is None:
            raise ValueError("向量数据库未初始化")
        
        documents = []
        for chunk in chunks:
            doc = Document(
                page_content=chunk.content,
                metadata=chunk.metadata
            )
            documents.append(doc)
        
        self.vector_store.add_documents(documents)
        self.logger.info(f"成功添加 {len(chunks)} 个文档块到向量数据库")
    
    def save_vector_store(self, path: str):
        """
        保存向量数据库
        
        Args:
            path: 保存路径
        """
        if self.vector_store is None:
            raise ValueError("向量数据库未初始化")
        
        if self.config.vector_store_type == "faiss":
            self.vector_store.save_local(path)
        elif self.config.vector_store_type == "chroma":
            # Chroma自动持久化
            pass
        
        self.logger.info(f"向量数据库已保存到: {path}")
    
    def load_vector_store(self, path: str):
        """
        加载向量数据库
        
        Args:
            path: 加载路径
        """
        if self.config.vector_store_type == "faiss":
            self.vector_store = FAISS.load_local(path, self.embeddings)
        elif self.config.vector_store_type == "chroma":
            self.vector_store = Chroma(
                persist_directory=path,
                embedding_function=self.embeddings
            )
        
        self.logger.info(f"向量数据库已从 {path} 加载")


class AdvancedRetriever(BaseRetriever):
    """
    高级检索器
    
    实现多种检索策略和优化技术
    """
    
    def __init__(self, vector_store, config: RAGConfig):
        super().__init__()
        self.vector_store = vector_store
        self.config = config
        self.logger = logging.getLogger(f"{__name__}.AdvancedRetriever")
        self.cache = {} if config.enable_caching else None
    
    def _get_relevant_documents(self, query: str) -> List[Document]:
        """
        获取相关文档
        
        Args:
            query: 查询字符串
            
        Returns:
            List[Document]: 相关文档列表
        """
        # 检查缓存
        if self.cache and query in self.cache:
            cache_entry = self.cache[query]
            if time.time() - cache_entry['timestamp'] < self.config.cache_ttl:
                self.logger.info("从缓存返回结果")
                return cache_entry['documents']
        
        # 根据策略检索
        if self.config.retrieval_strategy == RetrievalStrategy.SIMILARITY:
            docs = self._similarity_search(query)
        elif self.config.retrieval_strategy == RetrievalStrategy.MMR:
            docs = self._mmr_search(query)
        elif self.config.retrieval_strategy == RetrievalStrategy.SIMILARITY_SCORE_THRESHOLD:
            docs = self._threshold_search(query)
        elif self.config.retrieval_strategy == RetrievalStrategy.ENSEMBLE:
            docs = self._ensemble_search(query)
        elif self.config.retrieval_strategy == RetrievalStrategy.CONTEXTUAL_COMPRESSION:
            docs = self._contextual_compression_search(query)
        else:
            docs = self._similarity_search(query)
        
        # 缓存结果
        if self.cache:
            self.cache[query] = {
                'documents': docs,
                'timestamp': time.time()
            }
        
        return docs
    
    def _similarity_search(self, query: str) -> List[Document]:
        """
        相似度搜索
        
        Args:
            query: 查询字符串
            
        Returns:
            List[Document]: 搜索结果
        """
        return self.vector_store.similarity_search(
            query=query,
            k=self.config.top_k
        )
    
    def _mmr_search(self, query: str) -> List[Document]:
        """
        最大边际相关性搜索
        
        Args:
            query: 查询字符串
            
        Returns:
            List[Document]: 搜索结果
        """
        return self.vector_store.max_marginal_relevance_search(
            query=query,
            k=self.config.top_k,
            lambda_mult=self.config.mmr_diversity_score
        )
    
    def _threshold_search(self, query: str) -> List[Document]:
        """
        阈值搜索
        
        Args:
            query: 查询字符串
            
        Returns:
            List[Document]: 搜索结果
        """
        docs_with_scores = self.vector_store.similarity_search_with_score(
            query=query,
            k=self.config.top_k * 2  # 获取更多候选
        )
        
        # 过滤低分文档
        filtered_docs = [
            doc for doc, score in docs_with_scores
            if score >= self.config.score_threshold
        ]
        
        return filtered_docs[:self.config.top_k]
    
    def _ensemble_search(self, query: str) -> List[Document]:
        """
        集成搜索
        
        Args:
            query: 查询字符串
            
        Returns:
            List[Document]: 搜索结果
        """
        # 组合多种检索策略
        similarity_docs = self._similarity_search(query)
        mmr_docs = self._mmr_search(query)
        
        # 简单的结果合并（去重）
        seen_content = set()
        combined_docs = []
        
        for doc in similarity_docs + mmr_docs:
            if doc.page_content not in seen_content:
                seen_content.add(doc.page_content)
                combined_docs.append(doc)
        
        return combined_docs[:self.config.top_k]
    
    def _contextual_compression_search(self, query: str) -> List[Document]:
        """
        上下文压缩搜索
        
        Args:
            query: 查询字符串
            
        Returns:
            List[Document]: 搜索结果
        """
        # 这里需要LLM实例，简化实现
        base_retriever = self.vector_store.as_retriever(
            search_kwargs={"k": self.config.rerank_top_k}
        )
        
        # 实际应用中需要配置LLM
        # compressor = LLMChainExtractor.from_llm(llm)
        # compression_retriever = ContextualCompressionRetriever(
        #     base_compressor=compressor,
        #     base_retriever=base_retriever
        # )
        
        # 这里返回基础检索结果
        return base_retriever.get_relevant_documents(query)


class DocumentReranker:
    """
    文档重排序器
    
    实现多种重排序策略
    """
    
    def __init__(self, config: RAGConfig):
        self.config = config
        self.logger = logging.getLogger(f"{__name__}.DocumentReranker")
    
    def rerank_documents(self, 
                        query: str, 
                        documents: List[Document]) -> List[Document]:
        """
        重排序文档
        
        Args:
            query: 查询字符串
            documents: 文档列表
            
        Returns:
            List[Document]: 重排序后的文档列表
        """
        if self.config.reranking_method == RerankingMethod.NONE:
            return documents
        elif self.config.reranking_method == RerankingMethod.LLM_BASED:
            return self._llm_based_rerank(query, documents)
        elif self.config.reranking_method == RerankingMethod.DIVERSITY_BASED:
            return self._diversity_based_rerank(documents)
        elif self.config.reranking_method == RerankingMethod.TEMPORAL:
            return self._temporal_rerank(documents)
        elif self.config.reranking_method == RerankingMethod.RELEVANCE_SCORE:
            return self._relevance_score_rerank(query, documents)
        else:
            return documents
    
    def _llm_based_rerank(self, query: str, documents: List[Document]) -> List[Document]:
        """
        基于LLM的重排序
        
        Args:
            query: 查询字符串
            documents: 文档列表
            
        Returns:
            List[Document]: 重排序后的文档
        """
        # 简化实现：基于文档长度和关键词匹配
        query_words = set(query.lower().split())
        
        def score_document(doc: Document) -> float:
            content_words = set(doc.page_content.lower().split())
            overlap = len(query_words.intersection(content_words))
            length_penalty = len(doc.page_content) / 1000  # 长度惩罚
            return overlap - length_penalty * 0.1
        
        scored_docs = [(doc, score_document(doc)) for doc in documents]
        scored_docs.sort(key=lambda x: x[1], reverse=True)
        
        return [doc for doc, score in scored_docs]
    
    def _diversity_based_rerank(self, documents: List[Document]) -> List[Document]:
        """
        基于多样性的重排序
        
        Args:
            documents: 文档列表
            
        Returns:
            List[Document]: 重排序后的文档
        """
        if len(documents) <= 1:
            return documents
        
        # 简化的多样性算法：基于文档长度差异
        selected = [documents[0]]  # 选择第一个文档
        remaining = documents[1:]
        
        while remaining and len(selected) < self.config.top_k:
            # 选择与已选文档最不相似的文档
            best_doc = None
            best_diversity = -1
            
            for doc in remaining:
                # 计算与已选文档的平均差异
                diversity = sum(
                    abs(len(doc.page_content) - len(selected_doc.page_content))
                    for selected_doc in selected
                ) / len(selected)
                
                if diversity > best_diversity:
                    best_diversity = diversity
                    best_doc = doc
            
            if best_doc:
                selected.append(best_doc)
                remaining.remove(best_doc)
        
        return selected
    
    def _temporal_rerank(self, documents: List[Document]) -> List[Document]:
        """
        基于时间的重排序
        
        Args:
            documents: 文档列表
            
        Returns:
            List[Document]: 重排序后的文档
        """
        # 按时间戳排序（如果有的话）
        def get_timestamp(doc: Document) -> datetime:
            timestamp_str = doc.metadata.get('timestamp')
            if timestamp_str:
                try:
                    return datetime.fromisoformat(timestamp_str)
                except:
                    pass
            return datetime.min
        
        return sorted(documents, key=get_timestamp, reverse=True)
    
    def _relevance_score_rerank(self, query: str, documents: List[Document]) -> List[Document]:
        """
        基于相关性分数的重排序
        
        Args:
            query: 查询字符串
            documents: 文档列表
            
        Returns:
            List[Document]: 重排序后的文档
        """
        # 简化的相关性计算
        query_words = query.lower().split()
        
        def calculate_relevance(doc: Document) -> float:
            content = doc.page_content.lower()
            score = 0.0
            
            for word in query_words:
                # TF计算
                tf = content.count(word) / len(content.split())
                score += tf
            
            return score
        
        scored_docs = [(doc, calculate_relevance(doc)) for doc in documents]
        scored_docs.sort(key=lambda x: x[1], reverse=True)
        
        return [doc for doc, score in scored_docs]


class RAGSystem:
    """
    RAG系统主类
    
    整合所有组件，提供完整的RAG功能
    """
    
    def __init__(self, config: RAGConfig = None):
        self.config = config or RAGConfig()
        self.logger = logging.getLogger(f"{__name__}.RAGSystem")
        
        # 初始化组件
        self.document_processor = DocumentProcessor(self.config)
        self.vector_store_manager = VectorStoreManager(self.config)
        self.reranker = DocumentReranker(self.config)
        
        # 系统状态
        self.retriever = None
        self.qa_chain = None
        self.memory = None
        self.metrics_history: List[RAGMetrics] = []
    
    def build_knowledge_base(self, 
                           file_paths: List[str] = None,
                           urls: List[str] = None,
                           documents: List[Document] = None) -> bool:
        """
        构建知识库
        
        Args:
            file_paths: 文件路径列表
            urls: URL列表
            documents: 文档列表
            
        Returns:
            bool: 构建是否成功
        """
        try:
            all_documents = documents or []
            
            # 从文件加载
            if file_paths:
                file_docs = self.document_processor.load_from_files(file_paths)
                all_documents.extend(file_docs)
            
            # 从URL加载
            if urls:
                url_docs = self.document_processor.load_from_urls(urls)
                all_documents.extend(url_docs)
            
            if not all_documents:
                self.logger.error("没有找到任何文档")
                return False
            
            # 处理文档
            chunks = self.document_processor.process_documents(all_documents)
            
            # 创建向量数据库
            vector_store = self.vector_store_manager.create_vector_store(chunks)
            
            # 创建检索器
            self.retriever = AdvancedRetriever(vector_store, self.config)
            
            # 创建QA链
            self._setup_qa_chain()
            
            self.logger.info("知识库构建成功")
            return True
            
        except Exception as e:
            self.logger.error(f"知识库构建失败: {str(e)}")
            return False
    
    def _setup_qa_chain(self):
        """
        设置QA链
        """
        if self.config.generation_mode == GenerationMode.CONVERSATIONAL:
            self.memory = ConversationBufferMemory(
                memory_key="chat_history",
                return_messages=True
            )
            
            # 这里需要LLM实例，简化处理
            # self.qa_chain = ConversationalRetrievalChain.from_llm(
            #     llm=llm,
            #     retriever=self.retriever,
            #     memory=self.memory
            # )
        else:
            # 这里需要LLM实例，简化处理
            # self.qa_chain = RetrievalQA.from_chain_type(
            #     llm=llm,
            #     chain_type="stuff",
            #     retriever=self.retriever
            # )
            pass
    
    def query(self, question: str) -> Dict[str, Any]:
        """
        查询知识库
        
        Args:
            question: 问题
            
        Returns:
            Dict: 查询结果
        """
        if not self.retriever:
            raise ValueError("知识库未初始化")
        
        start_time = time.time()
        metrics = RAGMetrics()
        
        try:
            # 检索相关文档
            retrieval_start = time.time()
            documents = self.retriever.get_relevant_documents(question)
            metrics.retrieval_time = time.time() - retrieval_start
            metrics.retrieved_docs_count = len(documents)
            
            # 重排序
            if self.config.reranking_method != RerankingMethod.NONE:
                documents = self.reranker.rerank_documents(question, documents)
            
            # 生成答案（简化实现）
            generation_start = time.time()
            answer = self._generate_answer(question, documents)
            metrics.generation_time = time.time() - generation_start
            
            # 计算指标
            metrics.total_time = time.time() - start_time
            metrics.relevance_score = self._calculate_relevance_score(question, documents)
            metrics.diversity_score = self._calculate_diversity_score(documents)
            
            # 保存指标
            self.metrics_history.append(metrics)
            
            return {
                "answer": answer,
                "source_documents": documents,
                "metrics": metrics,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            self.logger.error(f"查询失败: {str(e)}")
            return {
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }
    
    def _generate_answer(self, question: str, documents: List[Document]) -> str:
        """
        生成答案（简化实现）
        
        Args:
            question: 问题
            documents: 相关文档
            
        Returns:
            str: 生成的答案
        """
        if not documents:
            return "抱歉，我没有找到相关信息来回答您的问题。"
        
        # 简化的答案生成
        context = "\n\n".join([doc.page_content for doc in documents[:3]])
        
        answer = f"""基于相关文档，我为您提供以下信息：

{context[:500]}...

这些信息来源于 {len(documents)} 个相关文档。如需更详细的信息，请提供更具体的问题。"""
        
        return answer
    
    def _calculate_relevance_score(self, question: str, documents: List[Document]) -> float:
        """
        计算相关性分数
        
        Args:
            question: 问题
            documents: 文档列表
            
        Returns:
            float: 相关性分数
        """
        if not documents:
            return 0.0
        
        question_words = set(question.lower().split())
        total_score = 0.0
        
        for doc in documents:
            doc_words = set(doc.page_content.lower().split())
            overlap = len(question_words.intersection(doc_words))
            score = overlap / len(question_words) if question_words else 0.0
            total_score += score
        
        return total_score / len(documents)
    
    def _calculate_diversity_score(self, documents: List[Document]) -> float:
        """
        计算多样性分数
        
        Args:
            documents: 文档列表
            
        Returns:
            float: 多样性分数
        """
        if len(documents) <= 1:
            return 1.0
        
        # 简化的多样性计算：基于文档长度差异
        lengths = [len(doc.page_content) for doc in documents]
        avg_length = sum(lengths) / len(lengths)
        variance = sum((l - avg_length) ** 2 for l in lengths) / len(lengths)
        
        # 归一化方差作为多样性分数
        diversity = min(variance / 10000, 1.0)
        return diversity
    
    def add_documents(self, 
                     file_paths: List[str] = None,
                     urls: List[str] = None,
                     documents: List[Document] = None):
        """
        添加新文档到知识库
        
        Args:
            file_paths: 文件路径列表
            urls: URL列表
            documents: 文档列表
        """
        try:
            all_documents = documents or []
            
            # 从文件加载
            if file_paths:
                file_docs = self.document_processor.load_from_files(file_paths)
                all_documents.extend(file_docs)
            
            # 从URL加载
            if urls:
                url_docs = self.document_processor.load_from_urls(urls)
                all_documents.extend(url_docs)
            
            if not all_documents:
                self.logger.warning("没有找到新文档")
                return
            
            # 处理文档
            chunks = self.document_processor.process_documents(all_documents)
            
            # 添加到向量数据库
            self.vector_store_manager.add_documents(chunks)
            
            self.logger.info(f"成功添加 {len(all_documents)} 个新文档")
            
        except Exception as e:
            self.logger.error(f"添加文档失败: {str(e)}")
    
    def get_performance_metrics(self) -> Dict[str, Any]:
        """
        获取性能指标
        
        Returns:
            Dict: 性能指标统计
        """
        if not self.metrics_history:
            return {"message": "暂无性能数据"}
        
        # 计算平均指标
        avg_retrieval_time = sum(m.retrieval_time for m in self.metrics_history) / len(self.metrics_history)
        avg_generation_time = sum(m.generation_time for m in self.metrics_history) / len(self.metrics_history)
        avg_total_time = sum(m.total_time for m in self.metrics_history) / len(self.metrics_history)
        avg_relevance = sum(m.relevance_score for m in self.metrics_history) / len(self.metrics_history)
        avg_diversity = sum(m.diversity_score for m in self.metrics_history) / len(self.metrics_history)
        
        return {
            "total_queries": len(self.metrics_history),
            "average_retrieval_time": round(avg_retrieval_time, 3),
            "average_generation_time": round(avg_generation_time, 3),
            "average_total_time": round(avg_total_time, 3),
            "average_relevance_score": round(avg_relevance, 3),
            "average_diversity_score": round(avg_diversity, 3),
            "last_query_time": self.metrics_history[-1].total_time if self.metrics_history else 0
        }
    
    def save_system(self, path: str):
        """
        保存RAG系统
        
        Args:
            path: 保存路径
        """
        try:
            # 保存向量数据库
            vector_store_path = os.path.join(path, "vector_store")
            os.makedirs(vector_store_path, exist_ok=True)
            self.vector_store_manager.save_vector_store(vector_store_path)
            
            # 保存配置
            config_path = os.path.join(path, "config.json")
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config.__dict__, f, ensure_ascii=False, indent=2)
            
            # 保存指标历史
            metrics_path = os.path.join(path, "metrics_history.json")
            metrics_data = [m.__dict__ for m in self.metrics_history]
            with open(metrics_path, 'w', encoding='utf-8') as f:
                json.dump(metrics_data, f, ensure_ascii=False, indent=2)
            
            self.logger.info(f"RAG系统已保存到: {path}")
            
        except Exception as e:
            self.logger.error(f"保存RAG系统失败: {str(e)}")
    
    def load_system(self, path: str):
        """
        加载RAG系统
        
        Args:
            path: 加载路径
        """
        try:
            # 加载配置
            config_path = os.path.join(path, "config.json")
            if os.path.exists(config_path):
                with open(config_path, 'r', encoding='utf-8') as f:
                    config_data = json.load(f)
                    # 更新配置（简化处理）
                    for key, value in config_data.items():
                        if hasattr(self.config, key):
                            setattr(self.config, key, value)
            
            # 加载向量数据库
            vector_store_path = os.path.join(path, "vector_store")
            if os.path.exists(vector_store_path):
                self.vector_store_manager.load_vector_store(vector_store_path)
                self.retriever = AdvancedRetriever(
                    self.vector_store_manager.vector_store, 
                    self.config
                )
                self._setup_qa_chain()
            
            # 加载指标历史
            metrics_path = os.path.join(path, "metrics_history.json")
            if os.path.exists(metrics_path):
                with open(metrics_path, 'r', encoding='utf-8') as f:
                    metrics_data = json.load(f)
                    self.metrics_history = [RAGMetrics(**m) for m in metrics_data]
            
            self.logger.info(f"RAG系统已从 {path} 加载")
            
        except Exception as e:
            self.logger.error(f"加载RAG系统失败: {str(e)}")


# ==================== 演示类 ====================

class RAGSystemDemo:
    """
    RAG系统演示类
    """
    
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.RAGSystemDemo")
    
    def demo_basic_rag(self):
        """
        演示基础RAG系统
        """
        print("\n🔍 基础RAG系统演示")
        print("=" * 50)
        
        try:
            # 创建配置
            config = RAGConfig(
                vector_store_type="faiss",
                embedding_model="huggingface",
                chunk_size=500,
                chunk_overlap=50,
                top_k=3
            )
            
            # 创建RAG系统
            rag_system = RAGSystem(config)
            
            # 创建示例文档
            sample_docs = [
                Document(
                    page_content="人工智能是计算机科学的一个分支，致力于创建能够执行通常需要人类智能的任务的系统。",
                    metadata={"source": "ai_intro.txt", "topic": "人工智能"}
                ),
                Document(
                    page_content="机器学习是人工智能的一个子领域，它使计算机能够在没有明确编程的情况下学习和改进。",
                    metadata={"source": "ml_intro.txt", "topic": "机器学习"}
                ),
                Document(
                    page_content="深度学习是机器学习的一个分支，使用神经网络来模拟人脑的学习过程。",
                    metadata={"source": "dl_intro.txt", "topic": "深度学习"}
                ),
                Document(
                    page_content="自然语言处理是人工智能的一个领域，专注于计算机与人类语言之间的交互。",
                    metadata={"source": "nlp_intro.txt", "topic": "自然语言处理"}
                )
            ]
            
            print("📚 构建知识库...")
            success = rag_system.build_knowledge_base(documents=sample_docs)
            
            if success:
                print("✅ 知识库构建成功")
                
                # 测试查询
                test_questions = [
                    "什么是人工智能？",
                    "机器学习和深度学习有什么区别？",
                    "自然语言处理的应用有哪些？"
                ]
                
                print("\n🔍 测试查询:")
                for question in test_questions:
                    print(f"\n❓ 问题: {question}")
                    result = rag_system.query(question)
                    
                    if "error" not in result:
                        print(f"💡 答案: {result['answer'][:200]}...")
                        print(f"📊 检索到 {result['metrics'].retrieved_docs_count} 个相关文档")
                        print(f"⏱️ 总耗时: {result['metrics'].total_time:.3f}秒")
                    else:
                        print(f"❌ 查询失败: {result['error']}")
                
                # 显示性能指标
                print("\n📈 性能指标:")
                metrics = rag_system.get_performance_metrics()
                for key, value in metrics.items():
                    print(f"   {key}: {value}")
            else:
                print("❌ 知识库构建失败")
                
        except Exception as e:
            print(f"❌ 基础RAG演示失败: {str(e)}")
    
    def demo_advanced_retrieval(self):
        """
        演示高级检索策略
        """
        print("\n🎯 高级检索策略演示")
        print("=" * 50)
        
        try:
            strategies = [
                (RetrievalStrategy.SIMILARITY, "相似度搜索"),
                (RetrievalStrategy.MMR, "最大边际相关性"),
                (RetrievalStrategy.SIMILARITY_SCORE_THRESHOLD, "阈值搜索"),
                (RetrievalStrategy.ENSEMBLE, "集成搜索")
            ]
            
            # 创建示例文档
            sample_docs = [
                Document(page_content="Python是一种高级编程语言，广泛用于数据科学和机器学习。"),
                Document(page_content="Java是一种面向对象的编程语言，常用于企业级应用开发。"),
                Document(page_content="JavaScript是一种脚本语言，主要用于网页开发和前端交互。"),
                Document(page_content="C++是一种系统编程语言，常用于游戏开发和系统软件。"),
                Document(page_content="数据科学结合了统计学、计算机科学和领域专业知识。"),
                Document(page_content="机器学习算法可以从数据中自动学习模式和规律。")
            ]
            
            query = "Python编程语言的特点"
            
            for strategy, name in strategies:
                print(f"\n🔍 {name}:")
                
                config = RAGConfig(
                    retrieval_strategy=strategy,
                    top_k=3,
                    score_threshold=0.1,
                    mmr_diversity_score=0.7
                )
                
                rag_system = RAGSystem(config)
                rag_system.build_knowledge_base(documents=sample_docs)
                
                result = rag_system.query(query)
                
                if "error" not in result:
                    print(f"   检索到 {len(result['source_documents'])} 个文档")
                    for i, doc in enumerate(result['source_documents'][:2], 1):
                        print(f"   文档{i}: {doc.page_content[:80]}...")
                    print(f"   相关性分数: {result['metrics'].relevance_score:.3f}")
                    print(f"   多样性分数: {result['metrics'].diversity_score:.3f}")
                else:
                    print(f"   ❌ 检索失败: {result['error']}")
                
        except Exception as e:
            print(f"❌ 高级检索演示失败: {str(e)}")
    
    def demo_reranking_methods(self):
        """
        演示重排序方法
        """
        print("\n🔄 重排序方法演示")
        print("=" * 50)
        
        try:
            reranking_methods = [
                (RerankingMethod.NONE, "无重排序"),
                (RerankingMethod.LLM_BASED, "基于LLM重排序"),
                (RerankingMethod.DIVERSITY_BASED, "基于多样性重排序"),
                (RerankingMethod.RELEVANCE_SCORE, "基于相关性分数重排序")
            ]
            
            # 创建示例文档（包含时间戳）
            sample_docs = [
                Document(
                    page_content="2023年人工智能技术取得了重大突破，特别是在大语言模型领域。",
                    metadata={"timestamp": "2023-12-01T00:00:00"}
                ),
                Document(
                    page_content="人工智能的发展历史可以追溯到20世纪50年代，经历了多次起伏。",
                    metadata={"timestamp": "2020-01-01T00:00:00"}
                ),
                Document(
                    page_content="机器学习是人工智能的核心技术之一，包括监督学习和无监督学习。",
                    metadata={"timestamp": "2022-06-01T00:00:00"}
                ),
                Document(
                    page_content="深度学习神经网络在图像识别和自然语言处理方面表现出色。",
                    metadata={"timestamp": "2023-06-01T00:00:00"}
                )
            ]
            
            query = "人工智能最新发展"
            
            for method, name in reranking_methods:
                print(f"\n🔄 {name}:")
                
                config = RAGConfig(
                    reranking_method=method,
                    top_k=3,
                    rerank_top_k=4
                )
                
                rag_system = RAGSystem(config)
                rag_system.build_knowledge_base(documents=sample_docs)
                
                result = rag_system.query(query)
                
                if "error" not in result:
                    print(f"   重排序后文档顺序:")
                    for i, doc in enumerate(result['source_documents'], 1):
                        timestamp = doc.metadata.get('timestamp', 'unknown')
                        print(f"   {i}. [{timestamp}] {doc.page_content[:60]}...")
                else:
                    print(f"   ❌ 重排序失败: {result['error']}")
                
        except Exception as e:
            print(f"❌ 重排序演示失败: {str(e)}")
    
    def demo_performance_optimization(self):
        """
        演示性能优化
        """
        print("\n⚡ 性能优化演示")
        print("=" * 50)
        
        try:
            # 测试不同配置的性能
            configs = [
                (RAGConfig(chunk_size=500, top_k=3, enable_caching=False), "基础配置"),
                (RAGConfig(chunk_size=500, top_k=3, enable_caching=True), "启用缓存"),
                (RAGConfig(chunk_size=1000, top_k=5, enable_caching=True), "大块配置"),
                (RAGConfig(chunk_size=200, top_k=2, enable_caching=True), "小块配置")
            ]
            
            # 创建较大的示例文档集
            sample_docs = []
            topics = ["人工智能", "机器学习", "深度学习", "自然语言处理", "计算机视觉"]
            
            for i in range(20):
                topic = topics[i % len(topics)]
                content = f"{topic}是计算机科学的重要分支。" * 10  # 重复内容模拟长文档
                sample_docs.append(Document(
                    page_content=content,
                    metadata={"topic": topic, "doc_id": i}
                ))
            
            query = "人工智能的应用"
            
            for config, name in configs:
                print(f"\n⚙️ {name}:")
                
                rag_system = RAGSystem(config)
                
                # 测试构建时间
                build_start = time.time()
                rag_system.build_knowledge_base(documents=sample_docs)
                build_time = time.time() - build_start
                
                # 测试查询时间（多次查询测试缓存效果）
                query_times = []
                for _ in range(3):
                    query_start = time.time()
                    result = rag_system.query(query)
                    query_time = time.time() - query_start
                    query_times.append(query_time)
                
                print(f"   构建时间: {build_time:.3f}秒")
                print(f"   查询时间: {query_times[0]:.3f}秒 (首次)")
                print(f"   查询时间: {query_times[1]:.3f}秒 (第二次)")
                print(f"   查询时间: {query_times[2]:.3f}秒 (第三次)")
                
                if "error" not in result:
                    print(f"   检索文档数: {result['metrics'].retrieved_docs_count}")
                    print(f"   相关性分数: {result['metrics'].relevance_score:.3f}")
                
        except Exception as e:
            print(f"❌ 性能优化演示失败: {str(e)}")


# ==================== 主演示函数 ====================

def demo_basic_rag():
    """
    演示基础RAG系统
    """
    demo = RAGSystemDemo()
    demo.demo_basic_rag()


def demo_advanced_retrieval():
    """
    演示高级检索策略
    """
    demo = RAGSystemDemo()
    demo.demo_advanced_retrieval()


def demo_reranking_methods():
    """
    演示重排序方法
    """
    demo = RAGSystemDemo()
    demo.demo_reranking_methods()


def demo_performance_optimization():
    """
    演示性能优化
    """
    demo = RAGSystemDemo()
    demo.demo_performance_optimization()


def interactive_demo():
    """
    交互式演示
    """
    print("\n🎯 LangChain RAG系统交互式演示")
    print("=" * 50)
    
    demos = {
        "1": ("基础RAG系统演示", demo_basic_rag),
        "2": ("高级检索策略演示", demo_advanced_retrieval),
        "3": ("重排序方法演示", demo_reranking_methods),
        "4": ("性能优化演示", demo_performance_optimization)
    }
    
    while True:
        print("\n请选择要演示的功能:")
        for key, (name, _) in demos.items():
            print(f"{key}. {name}")
        print("q. 退出")
        
        choice = input("\n请输入选择: ").strip().lower()
        
        if choice in ['q', 'quit', 'exit', '退出']:
            print("👋 感谢使用LangChain RAG系统演示！")
            break
        
        if choice in demos:
            name, demo_func = demos[choice]
            print(f"\n🚀 启动 {name}...")
            try:
                demo_func()
            except KeyboardInterrupt:
                print("\n⏹️ 演示被用户中断")
            except Exception as e:
                print(f"❌ 演示执行失败: {str(e)}")
        else:
            print("❌ 无效选择，请重新输入")


if __name__ == "__main__":
    print("LangChain RAG系统设计与优化演示")
    print("=" * 50)
    print("本演示包含以下功能:")
    print("1. 基础RAG系统 - 文档处理、向量存储、检索生成")
    print("2. 高级检索策略 - 相似度、MMR、阈值、集成搜索")
    print("3. 重排序方法 - LLM、多样性、时间、相关性重排序")
    print("4. 性能优化 - 缓存、分块、配置优化")
    
    interactive_demo()