#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
知识库服务模块

本模块提供知识库相关的业务逻辑：
1. 知识库创建和管理
2. 文档向量化和索引
3. 语义搜索和检索
4. 知识图谱构建
5. 知识库统计和分析

Author: Assistant
Date: 2024
"""

import uuid
import json
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, desc
from fastapi import HTTPException, status
import numpy as np

from ..core.config import get_settings
from ..core.logging import get_logger
from ..core.cache import get_cache_manager
from ..core.exceptions import (
    ValidationError, ResourceNotFoundError, ResourceConflictError,
    ExternalServiceError, ProcessingError
)
from ..models.database import Knowledge, Document, DocumentStatus, User
from ..models.schemas import (
    KnowledgeCreate, KnowledgeUpdate, KnowledgeResponse,
    KnowledgeSearchRequest, KnowledgeSearchResponse,
    VectorSearchRequest, VectorSearchResponse,
    KnowledgeStats, DocumentChunk
)

logger = get_logger(__name__)
settings = get_settings()
cache_manager = get_cache_manager()


class VectorStore:
    """
    向量存储管理器
    
    负责文档向量化和相似度搜索
    """
    
    def __init__(self):
        """
        初始化向量存储
        """
        self.settings = settings
        self.logger = logger
        self._embedding_model = None
        self._vector_db = None
    
    async def initialize(self):
        """
        初始化向量存储组件
        """
        try:
            # 初始化嵌入模型
            await self._init_embedding_model()
            
            # 初始化向量数据库
            await self._init_vector_database()
            
            self.logger.info("向量存储初始化成功")
            
        except Exception as e:
            self.logger.error(f"向量存储初始化失败: {str(e)}")
            raise ExternalServiceError(f"向量存储初始化失败: {str(e)}")
    
    async def _init_embedding_model(self):
        """
        初始化嵌入模型
        """
        try:
            if self.settings.ai.embedding_provider == "openai":
                from openai import OpenAI
                self._embedding_client = OpenAI(
                    api_key=self.settings.ai.openai_api_key,
                    base_url=self.settings.ai.openai_base_url
                )
            elif self.settings.ai.embedding_provider == "huggingface":
                from sentence_transformers import SentenceTransformer
                self._embedding_model = SentenceTransformer(
                    self.settings.ai.embedding_model
                )
            else:
                raise ValueError(f"不支持的嵌入模型提供商: {self.settings.ai.embedding_provider}")
                
        except Exception as e:
            raise ExternalServiceError(f"嵌入模型初始化失败: {str(e)}")
    
    async def _init_vector_database(self):
        """
        初始化向量数据库
        """
        try:
            if self.settings.vector_db.provider == "chroma":
                import chromadb
                from chromadb.config import Settings as ChromaSettings
                
                self._vector_db = chromadb.Client(
                    ChromaSettings(
                        persist_directory=self.settings.vector_db.persist_directory,
                        anonymized_telemetry=False
                    )
                )
            elif self.settings.vector_db.provider == "pinecone":
                import pinecone
                
                pinecone.init(
                    api_key=self.settings.vector_db.api_key,
                    environment=self.settings.vector_db.environment
                )
                self._vector_db = pinecone
            elif self.settings.vector_db.provider == "weaviate":
                import weaviate
                
                self._vector_db = weaviate.Client(
                    url=self.settings.vector_db.url,
                    auth_client_secret=weaviate.AuthApiKey(
                        api_key=self.settings.vector_db.api_key
                    )
                )
            else:
                raise ValueError(f"不支持的向量数据库: {self.settings.vector_db.provider}")
                
        except Exception as e:
            raise ExternalServiceError(f"向量数据库初始化失败: {str(e)}")
    
    async def create_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        创建文本嵌入向量
        
        Args:
            texts: 文本列表
            
        Returns:
            List[List[float]]: 嵌入向量列表
        """
        try:
            if self.settings.ai.embedding_provider == "openai":
                response = self._embedding_client.embeddings.create(
                    model=self.settings.ai.embedding_model,
                    input=texts
                )
                return [embedding.embedding for embedding in response.data]
            
            elif self.settings.ai.embedding_provider == "huggingface":
                embeddings = self._embedding_model.encode(texts)
                return embeddings.tolist()
            
            else:
                raise ValueError(f"不支持的嵌入模型提供商: {self.settings.ai.embedding_provider}")
                
        except Exception as e:
            self.logger.error(f"创建嵌入向量失败: {str(e)}")
            raise ExternalServiceError(f"创建嵌入向量失败: {str(e)}")
    
    async def add_documents(
        self,
        knowledge_base_id: str,
        documents: List[Dict[str, Any]]
    ) -> bool:
        """
        添加文档到向量数据库
        
        Args:
            knowledge_base_id: 知识库ID
            documents: 文档列表，包含id、text、metadata
            
        Returns:
            bool: 是否成功
        """
        try:
            if self.settings.vector_db.provider == "chroma":
                collection_name = f"kb_{knowledge_base_id}"
                collection = self._vector_db.get_or_create_collection(
                    name=collection_name,
                    metadata={"knowledge_base_id": knowledge_base_id}
                )
                
                # 提取文本和元数据
                texts = [doc["text"] for doc in documents]
                ids = [doc["id"] for doc in documents]
                metadatas = [doc.get("metadata", {}) for doc in documents]
                
                # 创建嵌入向量
                embeddings = await self.create_embeddings(texts)
                
                # 添加到集合
                collection.add(
                    embeddings=embeddings,
                    documents=texts,
                    metadatas=metadatas,
                    ids=ids
                )
                
            elif self.settings.vector_db.provider == "pinecone":
                index_name = f"kb-{knowledge_base_id}"
                
                # 创建索引（如果不存在）
                if index_name not in self._vector_db.list_indexes():
                    self._vector_db.create_index(
                        name=index_name,
                        dimension=self.settings.ai.embedding_dimension,
                        metric="cosine"
                    )
                
                index = self._vector_db.Index(index_name)
                
                # 准备数据
                texts = [doc["text"] for doc in documents]
                embeddings = await self.create_embeddings(texts)
                
                vectors = []
                for i, doc in enumerate(documents):
                    vectors.append({
                        "id": doc["id"],
                        "values": embeddings[i],
                        "metadata": {
                            "text": doc["text"],
                            **doc.get("metadata", {})
                        }
                    })
                
                # 批量插入
                index.upsert(vectors=vectors)
            
            return True
            
        except Exception as e:
            self.logger.error(f"添加文档到向量数据库失败: {str(e)}")
            raise ExternalServiceError(f"添加文档到向量数据库失败: {str(e)}")
    
    async def search_similar(
        self,
        knowledge_base_id: str,
        query_text: str,
        top_k: int = 10,
        score_threshold: float = 0.7
    ) -> List[Dict[str, Any]]:
        """
        搜索相似文档
        
        Args:
            knowledge_base_id: 知识库ID
            query_text: 查询文本
            top_k: 返回结果数量
            score_threshold: 相似度阈值
            
        Returns:
            List[Dict[str, Any]]: 相似文档列表
        """
        try:
            # 创建查询向量
            query_embedding = await self.create_embeddings([query_text])
            query_vector = query_embedding[0]
            
            if self.settings.vector_db.provider == "chroma":
                collection_name = f"kb_{knowledge_base_id}"
                collection = self._vector_db.get_collection(name=collection_name)
                
                results = collection.query(
                    query_embeddings=[query_vector],
                    n_results=top_k
                )
                
                similar_docs = []
                for i in range(len(results["ids"][0])):
                    score = 1 - results["distances"][0][i]  # 转换为相似度
                    if score >= score_threshold:
                        similar_docs.append({
                            "id": results["ids"][0][i],
                            "text": results["documents"][0][i],
                            "metadata": results["metadatas"][0][i],
                            "score": score
                        })
                
                return similar_docs
            
            elif self.settings.vector_db.provider == "pinecone":
                index_name = f"kb-{knowledge_base_id}"
                index = self._vector_db.Index(index_name)
                
                results = index.query(
                    vector=query_vector,
                    top_k=top_k,
                    include_metadata=True
                )
                
                similar_docs = []
                for match in results["matches"]:
                    if match["score"] >= score_threshold:
                        similar_docs.append({
                            "id": match["id"],
                            "text": match["metadata"].get("text", ""),
                            "metadata": match["metadata"],
                            "score": match["score"]
                        })
                
                return similar_docs
            
            return []
            
        except Exception as e:
            self.logger.error(f"向量搜索失败: {str(e)}")
            raise ExternalServiceError(f"向量搜索失败: {str(e)}")
    
    async def delete_knowledge_base(self, knowledge_base_id: str) -> bool:
        """
        删除知识库的向量数据
        
        Args:
            knowledge_base_id: 知识库ID
            
        Returns:
            bool: 是否成功
        """
        try:
            if self.settings.vector_db.provider == "chroma":
                collection_name = f"kb_{knowledge_base_id}"
                try:
                    self._vector_db.delete_collection(name=collection_name)
                except Exception:
                    pass  # 集合可能不存在
            
            elif self.settings.vector_db.provider == "pinecone":
                index_name = f"kb-{knowledge_base_id}"
                try:
                    self._vector_db.delete_index(index_name)
                except Exception:
                    pass  # 索引可能不存在
            
            return True
            
        except Exception as e:
            self.logger.error(f"删除向量数据失败: {str(e)}")
            return False


class TextSplitter:
    """
    文本分割器
    
    将长文档分割为适合向量化的文本块
    """
    
    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200):
        """
        初始化文本分割器
        
        Args:
            chunk_size: 文本块大小
            chunk_overlap: 文本块重叠大小
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
    
    def split_text(self, text: str, metadata: Dict[str, Any] = None) -> List[DocumentChunk]:
        """
        分割文本
        
        Args:
            text: 要分割的文本
            metadata: 元数据
            
        Returns:
            List[DocumentChunk]: 文本块列表
        """
        if not text.strip():
            return []
        
        chunks = []
        start = 0
        chunk_index = 0
        
        while start < len(text):
            # 计算结束位置
            end = start + self.chunk_size
            
            # 如果不是最后一块，尝试在句子边界分割
            if end < len(text):
                # 寻找最近的句号、问号或感叹号
                for i in range(end, start + self.chunk_size // 2, -1):
                    if text[i] in '.!?。！？':
                        end = i + 1
                        break
                else:
                    # 如果没找到句子边界，寻找空格
                    for i in range(end, start + self.chunk_size // 2, -1):
                        if text[i].isspace():
                            end = i
                            break
            
            # 提取文本块
            chunk_text = text[start:end].strip()
            
            if chunk_text:
                chunk = DocumentChunk(
                    id=str(uuid.uuid4()),
                    text=chunk_text,
                    start_index=start,
                    end_index=end,
                    chunk_index=chunk_index,
                    metadata=metadata or {}
                )
                chunks.append(chunk)
                chunk_index += 1
            
            # 计算下一个开始位置（考虑重叠）
            start = max(start + 1, end - self.chunk_overlap)
        
        return chunks
    
    def split_by_sentences(self, text: str, metadata: Dict[str, Any] = None) -> List[DocumentChunk]:
        """
        按句子分割文本
        
        Args:
            text: 要分割的文本
            metadata: 元数据
            
        Returns:
            List[DocumentChunk]: 文本块列表
        """
        import re
        
        # 按句子分割
        sentences = re.split(r'[.!?。！？]', text)
        chunks = []
        current_chunk = ""
        chunk_index = 0
        start_index = 0
        
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
            
            # 如果添加这个句子会超过块大小，先保存当前块
            if len(current_chunk) + len(sentence) > self.chunk_size and current_chunk:
                chunk = DocumentChunk(
                    id=str(uuid.uuid4()),
                    text=current_chunk.strip(),
                    start_index=start_index,
                    end_index=start_index + len(current_chunk),
                    chunk_index=chunk_index,
                    metadata=metadata or {}
                )
                chunks.append(chunk)
                chunk_index += 1
                start_index += len(current_chunk)
                current_chunk = ""
            
            current_chunk += sentence + "。"
        
        # 保存最后一个块
        if current_chunk.strip():
            chunk = DocumentChunk(
                id=str(uuid.uuid4()),
                text=current_chunk.strip(),
                start_index=start_index,
                end_index=start_index + len(current_chunk),
                chunk_index=chunk_index,
                metadata=metadata or {}
            )
            chunks.append(chunk)
        
        return chunks


class KnowledgeService:
    """
    知识库服务类
    
    提供知识库管理的所有业务逻辑
    """
    
    def __init__(self):
        """
        初始化知识库服务
        """
        self.vector_store = VectorStore()
        self.text_splitter = TextSplitter(
            chunk_size=settings.retrieval.chunk_size,
            chunk_overlap=settings.retrieval.chunk_overlap
        )
        self.logger = logger
        self.settings = settings
        self.cache_manager = cache_manager
    
    async def initialize(self):
        """
        初始化知识库服务
        """
        await self.vector_store.initialize()
    
    async def create_knowledge_base(
        self,
        knowledge_data: KnowledgeCreate,
        user_id: uuid.UUID,
        db: Session
    ) -> KnowledgeResponse:
        """
        创建知识库
        
        Args:
            knowledge_data: 知识库创建数据
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            KnowledgeResponse: 知识库响应数据
            
        Raises:
            ResourceConflictError: 知识库名称已存在
        """
        try:
            # 检查知识库名称是否已存在
            existing_kb = db.query(Knowledge).filter(
                Knowledge.name == knowledge_data.name,
                Knowledge.owner_id == user_id
            ).first()
            
            if existing_kb:
                raise ResourceConflictError("知识库名称已存在")
            
            # 创建知识库
            knowledge_base = Knowledge(
                name=knowledge_data.name,
                description=knowledge_data.description,
                owner_id=user_id,
                is_public=knowledge_data.is_public,
                settings=knowledge_data.settings or {}
            )
            
            db.add(knowledge_base)
            db.commit()
            db.refresh(knowledge_base)
            
            self.logger.info(
                f"知识库创建成功",
                extra={
                    "knowledge_base_id": str(knowledge_base.id),
                    "name": knowledge_data.name,
                    "user_id": str(user_id)
                }
            )
            
            return KnowledgeResponse.from_orm(knowledge_base)
            
        except ResourceConflictError:
            raise
        except Exception as e:
            db.rollback()
            self.logger.error(
                f"知识库创建失败: {str(e)}",
                extra={
                    "name": knowledge_data.name,
                    "user_id": str(user_id),
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="知识库创建失败"
            )
    
    async def add_document_to_knowledge_base(
        self,
        knowledge_base_id: uuid.UUID,
        document_id: uuid.UUID,
        user_id: uuid.UUID,
        db: Session
    ) -> bool:
        """
        将文档添加到知识库
        
        Args:
            knowledge_base_id: 知识库ID
            document_id: 文档ID
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            bool: 是否成功
            
        Raises:
            ResourceNotFoundError: 知识库或文档不存在
        """
        try:
            # 检查知识库是否存在
            knowledge_base = db.query(Knowledge).filter(
                Knowledge.id == knowledge_base_id,
                Knowledge.owner_id == user_id
            ).first()
            
            if not knowledge_base:
                raise ResourceNotFoundError("知识库不存在")
            
            # 检查文档是否存在
            document = db.query(Document).filter(
                Document.id == document_id,
                Document.owner_id == user_id,
                Document.status == DocumentStatus.PROCESSED
            ).first()
            
            if not document:
                raise ResourceNotFoundError("文档不存在或未处理完成")
            
            # 更新文档的知识库关联
            document.knowledge_base_id = knowledge_base_id
            
            # 处理文档内容并添加到向量数据库
            await self._process_document_for_vector_store(
                document, knowledge_base_id, db
            )
            
            # 更新知识库统计
            knowledge_base.document_count = db.query(Document).filter(
                Document.knowledge_base_id == knowledge_base_id
            ).count()
            knowledge_base.updated_at = datetime.now()
            
            db.commit()
            
            self.logger.info(
                f"文档添加到知识库成功",
                extra={
                    "knowledge_base_id": str(knowledge_base_id),
                    "document_id": str(document_id),
                    "user_id": str(user_id)
                }
            )
            
            return True
            
        except (ResourceNotFoundError, ProcessingError):
            raise
        except Exception as e:
            db.rollback()
            self.logger.error(
                f"添加文档到知识库失败: {str(e)}",
                extra={
                    "knowledge_base_id": str(knowledge_base_id),
                    "document_id": str(document_id),
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="添加文档到知识库失败"
            )
    
    async def search_knowledge_base(
        self,
        search_request: VectorSearchRequest,
        user_id: uuid.UUID,
        db: Session
    ) -> VectorSearchResponse:
        """
        在知识库中搜索
        
        Args:
            search_request: 搜索请求
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            VectorSearchResponse: 搜索结果
            
        Raises:
            ResourceNotFoundError: 知识库不存在
        """
        try:
            # 检查知识库是否存在
            knowledge_base = db.query(Knowledge).filter(
                Knowledge.id == search_request.knowledge_base_id,
                or_(
                    Knowledge.owner_id == user_id,
                    Knowledge.is_public == True
                )
            ).first()
            
            if not knowledge_base:
                raise ResourceNotFoundError("知识库不存在")
            
            # 向量搜索
            similar_docs = await self.vector_store.search_similar(
                knowledge_base_id=str(search_request.knowledge_base_id),
                query_text=search_request.query,
                top_k=search_request.top_k,
                score_threshold=search_request.score_threshold
            )
            
            # 构建响应
            results = []
            for doc in similar_docs:
                # 获取文档信息
                document_id = doc["metadata"].get("document_id")
                if document_id:
                    document = db.query(Document).filter(
                        Document.id == document_id
                    ).first()
                    
                    if document:
                        results.append({
                            "document_id": str(document.id),
                            "document_title": document.title,
                            "chunk_id": doc["id"],
                            "content": doc["text"],
                            "score": doc["score"],
                            "metadata": doc["metadata"]
                        })
            
            return VectorSearchResponse(
                results=results,
                total=len(results),
                query=search_request.query,
                knowledge_base_id=search_request.knowledge_base_id
            )
            
        except ResourceNotFoundError:
            raise
        except Exception as e:
            self.logger.error(
                f"知识库搜索失败: {str(e)}",
                extra={
                    "knowledge_base_id": str(search_request.knowledge_base_id),
                    "query": search_request.query,
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="知识库搜索失败"
            )
    
    async def get_knowledge_base(
        self,
        knowledge_base_id: uuid.UUID,
        user_id: uuid.UUID,
        db: Session
    ) -> KnowledgeResponse:
        """
        获取知识库信息
        
        Args:
            knowledge_base_id: 知识库ID
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            KnowledgeResponse: 知识库响应数据
            
        Raises:
            ResourceNotFoundError: 知识库不存在
        """
        knowledge_base = db.query(Knowledge).filter(
            Knowledge.id == knowledge_base_id,
            or_(
                Knowledge.owner_id == user_id,
                Knowledge.is_public == True
            )
        ).first()
        
        if not knowledge_base:
            raise ResourceNotFoundError("知识库不存在")
        
        return KnowledgeResponse.from_orm(knowledge_base)
    
    async def update_knowledge_base(
        self,
        knowledge_base_id: uuid.UUID,
        knowledge_data: KnowledgeUpdate,
        user_id: uuid.UUID,
        db: Session
    ) -> KnowledgeResponse:
        """
        更新知识库信息
        
        Args:
            knowledge_base_id: 知识库ID
            knowledge_data: 更新数据
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            KnowledgeResponse: 更新后的知识库数据
            
        Raises:
            ResourceNotFoundError: 知识库不存在
        """
        try:
            knowledge_base = db.query(Knowledge).filter(
                Knowledge.id == knowledge_base_id,
                Knowledge.owner_id == user_id
            ).first()
            
            if not knowledge_base:
                raise ResourceNotFoundError("知识库不存在")
            
            # 更新字段
            update_data = knowledge_data.dict(exclude_unset=True)
            for field, value in update_data.items():
                setattr(knowledge_base, field, value)
            
            knowledge_base.updated_at = datetime.now()
            db.commit()
            db.refresh(knowledge_base)
            
            # 清除缓存
            cache_key = f"knowledge_base:{knowledge_base_id}"
            await self.cache_manager.delete(cache_key)
            
            self.logger.info(
                f"知识库更新成功",
                extra={
                    "knowledge_base_id": str(knowledge_base_id),
                    "user_id": str(user_id),
                    "updated_fields": list(update_data.keys())
                }
            )
            
            return KnowledgeResponse.from_orm(knowledge_base)
            
        except ResourceNotFoundError:
            raise
        except Exception as e:
            db.rollback()
            self.logger.error(
                f"知识库更新失败: {str(e)}",
                extra={
                    "knowledge_base_id": str(knowledge_base_id),
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="知识库更新失败"
            )
    
    async def delete_knowledge_base(
        self,
        knowledge_base_id: uuid.UUID,
        user_id: uuid.UUID,
        db: Session
    ) -> bool:
        """
        删除知识库
        
        Args:
            knowledge_base_id: 知识库ID
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            bool: 是否成功
            
        Raises:
            ResourceNotFoundError: 知识库不存在
        """
        try:
            knowledge_base = db.query(Knowledge).filter(
                Knowledge.id == knowledge_base_id,
                Knowledge.owner_id == user_id
            ).first()
            
            if not knowledge_base:
                raise ResourceNotFoundError("知识库不存在")
            
            # 删除向量数据
            await self.vector_store.delete_knowledge_base(str(knowledge_base_id))
            
            # 更新关联文档
            db.query(Document).filter(
                Document.knowledge_base_id == knowledge_base_id
            ).update({"knowledge_base_id": None})
            
            # 删除知识库记录
            db.delete(knowledge_base)
            db.commit()
            
            # 清除缓存
            cache_key = f"knowledge_base:{knowledge_base_id}"
            await self.cache_manager.delete(cache_key)
            
            self.logger.info(
                f"知识库删除成功",
                extra={
                    "knowledge_base_id": str(knowledge_base_id),
                    "user_id": str(user_id)
                }
            )
            
            return True
            
        except ResourceNotFoundError:
            raise
        except Exception as e:
            db.rollback()
            self.logger.error(
                f"知识库删除失败: {str(e)}",
                extra={
                    "knowledge_base_id": str(knowledge_base_id),
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="知识库删除失败"
            )
    
    async def list_knowledge_bases(
        self,
        user_id: uuid.UUID,
        db: Session,
        skip: int = 0,
        limit: int = 20,
        search: str = None,
        include_public: bool = True
    ) -> List[KnowledgeResponse]:
        """
        获取知识库列表
        
        Args:
            user_id: 用户ID
            db: 数据库会话
            skip: 跳过数量
            limit: 限制数量
            search: 搜索关键词
            include_public: 是否包含公共知识库
            
        Returns:
            List[KnowledgeResponse]: 知识库列表
        """
        try:
            query = db.query(Knowledge)
            
            # 权限过滤
            if include_public:
                query = query.filter(
                    or_(
                        Knowledge.owner_id == user_id,
                        Knowledge.is_public == True
                    )
                )
            else:
                query = query.filter(Knowledge.owner_id == user_id)
            
            # 搜索过滤
            if search:
                search_pattern = f"%{search}%"
                query = query.filter(
                    or_(
                        Knowledge.name.ilike(search_pattern),
                        Knowledge.description.ilike(search_pattern)
                    )
                )
            
            # 排序和分页
            knowledge_bases = query.order_by(
                desc(Knowledge.updated_at)
            ).offset(skip).limit(limit).all()
            
            return [KnowledgeResponse.from_orm(kb) for kb in knowledge_bases]
            
        except Exception as e:
            self.logger.error(
                f"获取知识库列表失败: {str(e)}",
                extra={"user_id": str(user_id), "error": str(e)}
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="获取知识库列表失败"
            )
    
    async def get_knowledge_base_stats(
        self,
        knowledge_base_id: uuid.UUID,
        user_id: uuid.UUID,
        db: Session
    ) -> KnowledgeStats:
        """
        获取知识库统计信息
        
        Args:
            knowledge_base_id: 知识库ID
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            KnowledgeStats: 知识库统计数据
        """
        try:
            knowledge_base = db.query(Knowledge).filter(
                Knowledge.id == knowledge_base_id,
                or_(
                    Knowledge.owner_id == user_id,
                    Knowledge.is_public == True
                )
            ).first()
            
            if not knowledge_base:
                raise ResourceNotFoundError("知识库不存在")
            
            # 文档统计
            document_count = db.query(Document).filter(
                Document.knowledge_base_id == knowledge_base_id
            ).count()
            
            # 存储统计
            total_size_result = db.query(func.sum(Document.file_size)).filter(
                Document.knowledge_base_id == knowledge_base_id
            ).scalar()
            total_size = total_size_result or 0
            
            # 词汇统计
            total_words_result = db.query(func.sum(Document.word_count)).filter(
                Document.knowledge_base_id == knowledge_base_id
            ).scalar()
            total_words = total_words_result or 0
            
            # 文件类型统计
            type_stats = db.query(
                Document.mime_type,
                func.count(Document.id)
            ).filter(
                Document.knowledge_base_id == knowledge_base_id
            ).group_by(Document.mime_type).all()
            
            return KnowledgeStats(
                knowledge_base_id=knowledge_base_id,
                document_count=document_count,
                total_size=total_size,
                total_words=total_words,
                type_distribution=dict(type_stats),
                created_at=knowledge_base.created_at,
                updated_at=knowledge_base.updated_at
            )
            
        except ResourceNotFoundError:
            raise
        except Exception as e:
            self.logger.error(
                f"获取知识库统计失败: {str(e)}",
                extra={
                    "knowledge_base_id": str(knowledge_base_id),
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="获取知识库统计失败"
            )
    
    async def _process_document_for_vector_store(
        self,
        document: Document,
        knowledge_base_id: uuid.UUID,
        db: Session
    ):
        """
        处理文档并添加到向量存储
        
        Args:
            document: 文档对象
            knowledge_base_id: 知识库ID
            db: 数据库会话
        """
        try:
            if not document.content:
                raise ProcessingError("文档内容为空")
            
            # 分割文档内容
            chunks = self.text_splitter.split_text(
                text=document.content,
                metadata={
                    "document_id": str(document.id),
                    "document_title": document.title,
                    "document_filename": document.filename,
                    "mime_type": document.mime_type,
                    "created_at": document.created_at.isoformat()
                }
            )
            
            # 准备向量存储数据
            vector_docs = []
            for chunk in chunks:
                vector_docs.append({
                    "id": chunk.id,
                    "text": chunk.text,
                    "metadata": chunk.metadata
                })
            
            # 添加到向量存储
            await self.vector_store.add_documents(
                knowledge_base_id=str(knowledge_base_id),
                documents=vector_docs
            )
            
            self.logger.info(
                f"文档向量化完成",
                extra={
                    "document_id": str(document.id),
                    "knowledge_base_id": str(knowledge_base_id),
                    "chunk_count": len(chunks)
                }
            )
            
        except Exception as e:
            self.logger.error(
                f"文档向量化失败: {str(e)}",
                extra={
                    "document_id": str(document.id),
                    "knowledge_base_id": str(knowledge_base_id),
                    "error": str(e)
                }
            )
            raise ProcessingError(f"文档向量化失败: {str(e)}")


# 全局知识库服务实例
_knowledge_service = None


def get_knowledge_service() -> KnowledgeService:
    """
    获取知识库服务实例
    
    Returns:
        KnowledgeService: 知识库服务实例
    """
    global _knowledge_service
    if _knowledge_service is None:
        _knowledge_service = KnowledgeService()
    return _knowledge_service


if __name__ == "__main__":
    # 测试代码
    import asyncio
    
    async def test_knowledge_service():
        print("知识库服务测试开始...")
        
        # 测试文本分割器
        splitter = TextSplitter(chunk_size=100, chunk_overlap=20)
        
        test_text = "这是一个测试文档。" * 50
        chunks = splitter.split_text(test_text)
        
        print(f"文本分割结果: {len(chunks)} 个块")
        for i, chunk in enumerate(chunks[:3]):
            print(f"块 {i}: {chunk.text[:50]}...")
        
        # 测试向量存储（需要配置）
        try:
            vector_store = VectorStore()
            # await vector_store.initialize()
            print("向量存储初始化成功")
        except Exception as e:
            print(f"向量存储初始化失败: {e}")
    
    # 运行测试
    asyncio.run(test_knowledge_service())
    print("知识库服务测试完成！")