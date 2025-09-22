# 第3章：RAG系统设计与优化

## 学习目标

通过本章学习，你将掌握：

1. **RAG系统架构设计**：理解检索增强生成的核心原理和架构模式
2. **高级检索策略**：实现多种检索算法和优化技术
3. **向量数据库优化**：掌握向量存储和检索的最佳实践
4. **生成质量提升**：通过检索结果优化提升生成质量
5. **系统性能调优**：实现高性能、可扩展的RAG系统

## 1. RAG系统架构设计

### 1.1 核心架构组件

```python
"""
RAG系统核心架构模块
实现检索增强生成系统的基础组件和架构设计
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Tuple, Union
from dataclasses import dataclass, field
from enum import Enum
import logging
from datetime import datetime
import asyncio
import numpy as np
from concurrent.futures import ThreadPoolExecutor, as_completed

class RetrievalStrategy(Enum):
    """检索策略枚举"""
    SEMANTIC = "semantic"  # 语义检索
    KEYWORD = "keyword"    # 关键词检索
    HYBRID = "hybrid"      # 混合检索
    DENSE = "dense"        # 密集检索
    SPARSE = "sparse"      # 稀疏检索
    GRAPH = "graph"        # 图检索

class RerankingMethod(Enum):
    """重排序方法枚举"""
    CROSS_ENCODER = "cross_encoder"  # 交叉编码器
    LISTWISE = "listwise"            # 列表级排序
    PAIRWISE = "pairwise"            # 成对比较
    POINTWISE = "pointwise"          # 点级评分
    DIVERSITY = "diversity"          # 多样性重排

class GenerationMode(Enum):
    """生成模式枚举"""
    EXTRACTIVE = "extractive"    # 抽取式
    ABSTRACTIVE = "abstractive"  # 生成式
    HYBRID = "hybrid"            # 混合式
    FUSION = "fusion"            # 融合式

@dataclass
class DocumentChunk:
    """文档块数据类"""
    id: str
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    embedding: Optional[np.ndarray] = None
    score: float = 0.0
    source: Optional[str] = None
    chunk_index: int = 0
    total_chunks: int = 1
    
    def __post_init__(self):
        """初始化后处理"""
        if 'created_at' not in self.metadata:
            self.metadata['created_at'] = datetime.now().isoformat()

@dataclass
class RetrievalResult:
    """检索结果数据类"""
    query: str
    chunks: List[DocumentChunk]
    total_results: int
    retrieval_time: float
    strategy_used: RetrievalStrategy
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def top_score(self) -> float:
        """获取最高分数"""
        return max((chunk.score for chunk in self.chunks), default=0.0)
    
    @property
    def average_score(self) -> float:
        """获取平均分数"""
        if not self.chunks:
            return 0.0
        return sum(chunk.score for chunk in self.chunks) / len(self.chunks)

@dataclass
class GenerationResult:
    """生成结果数据类"""
    query: str
    response: str
    source_chunks: List[DocumentChunk]
    generation_time: float
    mode_used: GenerationMode
    confidence_score: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def source_count(self) -> int:
        """获取源文档数量"""
        return len(set(chunk.source for chunk in self.source_chunks if chunk.source))

class BaseRetriever(ABC):
    """检索器基类"""
    
    def __init__(self, name: str):
        self.name = name
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
    
    @abstractmethod
    async def retrieve(self, 
                      query: str, 
                      top_k: int = 10,
                      filters: Optional[Dict[str, Any]] = None) -> RetrievalResult:
        """检索文档"""
        pass
    
    @abstractmethod
    def add_documents(self, chunks: List[DocumentChunk]) -> bool:
        """添加文档"""
        pass
    
    @abstractmethod
    def update_document(self, chunk_id: str, chunk: DocumentChunk) -> bool:
        """更新文档"""
        pass
    
    @abstractmethod
    def delete_document(self, chunk_id: str) -> bool:
        """删除文档"""
        pass

class BaseReranker(ABC):
    """重排序器基类"""
    
    def __init__(self, name: str, method: RerankingMethod):
        self.name = name
        self.method = method
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
    
    @abstractmethod
    async def rerank(self, 
                    query: str, 
                    chunks: List[DocumentChunk],
                    top_k: Optional[int] = None) -> List[DocumentChunk]:
        """重新排序文档块"""
        pass

class BaseGenerator(ABC):
    """生成器基类"""
    
    def __init__(self, name: str, mode: GenerationMode):
        self.name = name
        self.mode = mode
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
    
    @abstractmethod
    async def generate(self, 
                      query: str, 
                      context_chunks: List[DocumentChunk],
                      **kwargs) -> GenerationResult:
        """生成回答"""
        pass

class RAGSystemConfig:
    """RAG系统配置类"""
    
    def __init__(self):
        # 检索配置
        self.retrieval_strategy = RetrievalStrategy.HYBRID
        self.top_k_retrieval = 20
        self.similarity_threshold = 0.7
        self.enable_reranking = True
        
        # 重排序配置
        self.reranking_method = RerankingMethod.CROSS_ENCODER
        self.top_k_reranking = 10
        self.diversity_threshold = 0.8
        
        # 生成配置
        self.generation_mode = GenerationMode.ABSTRACTIVE
        self.max_context_length = 4000
        self.temperature = 0.7
        self.max_tokens = 500
        
        # 性能配置
        self.enable_caching = True
        self.cache_ttl = 3600  # 1小时
        self.max_concurrent_requests = 10
        self.timeout_seconds = 30
        
        # 质量配置
        self.enable_quality_filtering = True
        self.min_chunk_length = 50
        self.max_chunk_length = 1000
        self.enable_deduplication = True
    
    def validate(self) -> List[str]:
        """验证配置"""
        errors = []
        
        if self.top_k_retrieval <= 0:
            errors.append("top_k_retrieval必须大于0")
        
        if self.similarity_threshold < 0 or self.similarity_threshold > 1:
            errors.append("similarity_threshold必须在0-1之间")
        
        if self.max_context_length <= 0:
            errors.append("max_context_length必须大于0")
        
        if self.temperature < 0 or self.temperature > 2:
            errors.append("temperature必须在0-2之间")
        
        return errors
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "retrieval_strategy": self.retrieval_strategy.value,
            "top_k_retrieval": self.top_k_retrieval,
            "similarity_threshold": self.similarity_threshold,
            "enable_reranking": self.enable_reranking,
            "reranking_method": self.reranking_method.value,
            "top_k_reranking": self.top_k_reranking,
            "generation_mode": self.generation_mode.value,
            "max_context_length": self.max_context_length,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens
        }
    
    @classmethod
    def from_dict(cls, config_dict: Dict[str, Any]) -> 'RAGSystemConfig':
        """从字典创建配置"""
        config = cls()
        
        if 'retrieval_strategy' in config_dict:
            config.retrieval_strategy = RetrievalStrategy(config_dict['retrieval_strategy'])
        if 'top_k_retrieval' in config_dict:
            config.top_k_retrieval = config_dict['top_k_retrieval']
        if 'similarity_threshold' in config_dict:
            config.similarity_threshold = config_dict['similarity_threshold']
        if 'enable_reranking' in config_dict:
            config.enable_reranking = config_dict['enable_reranking']
        if 'reranking_method' in config_dict:
            config.reranking_method = RerankingMethod(config_dict['reranking_method'])
        if 'top_k_reranking' in config_dict:
            config.top_k_reranking = config_dict['top_k_reranking']
        if 'generation_mode' in config_dict:
            config.generation_mode = GenerationMode(config_dict['generation_mode'])
        if 'max_context_length' in config_dict:
            config.max_context_length = config_dict['max_context_length']
        if 'temperature' in config_dict:
            config.temperature = config_dict['temperature']
        if 'max_tokens' in config_dict:
            config.max_tokens = config_dict['max_tokens']
        
        return config
```

### 1.2 核心RAG系统实现

```python
class RAGSystem:
    """RAG系统核心实现类"""
    
    def __init__(self, 
                 config: RAGSystemConfig,
                 retriever: BaseRetriever,
                 generator: BaseGenerator,
                 reranker: Optional[BaseReranker] = None):
        self.config = config
        self.retriever = retriever
        self.generator = generator
        self.reranker = reranker
        
        self.logger = logging.getLogger(f"{__name__}.RAGSystem")
        self.cache: Dict[str, Any] = {}
        self.executor = ThreadPoolExecutor(max_workers=config.max_concurrent_requests)
        
        # 验证配置
        config_errors = config.validate()
        if config_errors:
            raise ValueError(f"配置错误: {', '.join(config_errors)}")
    
    async def query(self, 
                   question: str,
                   filters: Optional[Dict[str, Any]] = None,
                   **kwargs) -> GenerationResult:
        """执行RAG查询"""
        start_time = datetime.now()
        
        try:
            # 1. 检查缓存
            cache_key = self._generate_cache_key(question, filters)
            if self.config.enable_caching and cache_key in self.cache:
                cached_result = self.cache[cache_key]
                if self._is_cache_valid(cached_result):
                    self.logger.info(f"返回缓存结果: {question[:50]}...")
                    return cached_result['result']
            
            # 2. 检索相关文档
            retrieval_result = await self.retriever.retrieve(
                query=question,
                top_k=self.config.top_k_retrieval,
                filters=filters
            )
            
            # 3. 过滤和预处理
            filtered_chunks = self._filter_chunks(retrieval_result.chunks)
            
            # 4. 重排序（如果启用）
            if self.config.enable_reranking and self.reranker:
                reranked_chunks = await self.reranker.rerank(
                    query=question,
                    chunks=filtered_chunks,
                    top_k=self.config.top_k_reranking
                )
            else:
                reranked_chunks = filtered_chunks[:self.config.top_k_reranking]
            
            # 5. 准备上下文
            context_chunks = self._prepare_context(reranked_chunks)
            
            # 6. 生成回答
            generation_result = await self.generator.generate(
                query=question,
                context_chunks=context_chunks,
                **kwargs
            )
            
            # 7. 后处理
            final_result = self._post_process_result(generation_result)
            
            # 8. 缓存结果
            if self.config.enable_caching:
                self.cache[cache_key] = {
                    'result': final_result,
                    'timestamp': datetime.now(),
                    'ttl': self.config.cache_ttl
                }
            
            # 9. 记录性能指标
            total_time = (datetime.now() - start_time).total_seconds()
            self._log_performance_metrics(question, total_time, retrieval_result, final_result)
            
            return final_result
            
        except Exception as e:
            self.logger.error(f"RAG查询失败: {str(e)}")
            raise
    
    def _generate_cache_key(self, question: str, filters: Optional[Dict[str, Any]]) -> str:
        """生成缓存键"""
        import hashlib
        
        key_data = {
            'question': question,
            'filters': filters or {},
            'config': self.config.to_dict()
        }
        
        key_str = str(sorted(key_data.items()))
        return hashlib.md5(key_str.encode()).hexdigest()
    
    def _is_cache_valid(self, cached_item: Dict[str, Any]) -> bool:
        """检查缓存是否有效"""
        if 'timestamp' not in cached_item or 'ttl' not in cached_item:
            return False

### 2.2 混合检索器

```python
class HybridRetriever(BaseRetriever):
    """混合检索器实现
    
    结合语义检索和关键词检索的优势
    """
    
    def __init__(self, 
                 semantic_retriever: SemanticRetriever,
                 keyword_retriever: 'KeywordRetriever',
                 fusion_weights: Tuple[float, float] = (0.7, 0.3),
                 name: str = "HybridRetriever"):
        super().__init__(name)
        self.semantic_retriever = semantic_retriever
        self.keyword_retriever = keyword_retriever
        self.semantic_weight, self.keyword_weight = fusion_weights
        
        # 验证权重
        if abs(self.semantic_weight + self.keyword_weight - 1.0) > 1e-6:
            raise ValueError("融合权重之和必须等于1.0")
    
    async def retrieve(self, 
                      query: str, 
                      top_k: int = 10,
                      filters: Optional[Dict[str, Any]] = None) -> RetrievalResult:
        """执行混合检索"""
        start_time = datetime.now()
        
        try:
            # 1. 并行执行两种检索
            semantic_task = self.semantic_retriever.retrieve(query, top_k * 2, filters)
            keyword_task = self.keyword_retriever.retrieve(query, top_k * 2, filters)
            
            semantic_result, keyword_result = await asyncio.gather(
                semantic_task, keyword_task
            )
            
            # 2. 融合结果
            fused_chunks = self._fuse_results(
                semantic_result.chunks,
                keyword_result.chunks,
                top_k
            )
            
            # 3. 计算检索时间
            retrieval_time = (datetime.now() - start_time).total_seconds()
            
            result = RetrievalResult(
                query=query,
                chunks=fused_chunks,
                total_results=len(fused_chunks),
                retrieval_time=retrieval_time,
                strategy_used=RetrievalStrategy.HYBRID,
                metadata={
                    'semantic_results': len(semantic_result.chunks),
                    'keyword_results': len(keyword_result.chunks),
                    'fusion_weights': (self.semantic_weight, self.keyword_weight)
                }
            )
            
            self.logger.info(f"混合检索完成: {len(fused_chunks)} 个结果")
            return result
            
        except Exception as e:
            self.logger.error(f"混合检索失败: {str(e)}")
            raise
    
    def _fuse_results(self, 
                     semantic_chunks: List[DocumentChunk],
                     keyword_chunks: List[DocumentChunk],
                     top_k: int) -> List[DocumentChunk]:
        """融合检索结果"""
        # 创建分数映射
        chunk_scores: Dict[str, float] = {}
        chunk_map: Dict[str, DocumentChunk] = {}
        
        # 处理语义检索结果
        for chunk in semantic_chunks:
            chunk_id = chunk.id
            chunk_scores[chunk_id] = chunk.score * self.semantic_weight
            chunk_map[chunk_id] = chunk
        
        # 处理关键词检索结果
        for chunk in keyword_chunks:
            chunk_id = chunk.id
            if chunk_id in chunk_scores:
                # 如果已存在，累加分数
                chunk_scores[chunk_id] += chunk.score * self.keyword_weight
            else:
                # 新的块
                chunk_scores[chunk_id] = chunk.score * self.keyword_weight
                chunk_map[chunk_id] = chunk
        
        # 按融合分数排序
        sorted_items = sorted(
            chunk_scores.items(), 
            key=lambda x: x[1], 
            reverse=True
        )
        
        # 构建最终结果
        fused_chunks = []
        for chunk_id, fused_score in sorted_items[:top_k]:
            chunk = chunk_map[chunk_id]
            chunk.score = fused_score  # 更新为融合分数
            chunk.metadata['fusion_score'] = fused_score
            fused_chunks.append(chunk)
        
        return fused_chunks
    
    def add_documents(self, chunks: List[DocumentChunk]) -> bool:
        """添加文档到混合检索器"""
        semantic_success = self.semantic_retriever.add_documents(chunks)
        keyword_success = self.keyword_retriever.add_documents(chunks)
        
        return semantic_success and keyword_success
    
    def update_document(self, chunk_id: str, chunk: DocumentChunk) -> bool:
        """更新文档"""
        semantic_success = self.semantic_retriever.update_document(chunk_id, chunk)
        keyword_success = self.keyword_retriever.update_document(chunk_id, chunk)
        
        return semantic_success and keyword_success
    
    def delete_document(self, chunk_id: str) -> bool:
        """删除文档"""
        semantic_success = self.semantic_retriever.delete_document(chunk_id)
        keyword_success = self.keyword_retriever.delete_document(chunk_id)
        
        return semantic_success and keyword_success

class KeywordRetriever(BaseRetriever):
    """关键词检索器实现"""
    
    def __init__(self, name: str = "KeywordRetriever"):
        super().__init__(name)
        self.inverted_index: Dict[str, List[str]] = {}  # 词 -> 文档ID列表
        self.documents: Dict[str, DocumentChunk] = {}   # 文档ID -> 文档
        self.term_frequencies: Dict[str, Dict[str, int]] = {}  # 文档ID -> {词: 频次}
        self.document_frequencies: Dict[str, int] = {}  # 词 -> 文档频次
        self.total_documents = 0
    
    async def retrieve(self, 
                      query: str, 
                      top_k: int = 10,
                      filters: Optional[Dict[str, Any]] = None) -> RetrievalResult:
        """执行关键词检索"""
        start_time = datetime.now()
        
        try:
            # 1. 查询预处理
            query_terms = self._preprocess_text(query)
            
            # 2. 计算TF-IDF分数
            doc_scores = self._calculate_tfidf_scores(query_terms)
            
            # 3. 排序并获取top-k
            sorted_docs = sorted(
                doc_scores.items(), 
                key=lambda x: x[1], 
                reverse=True
            )[:top_k]
            
            # 4. 构建结果
            result_chunks = []
            for doc_id, score in sorted_docs:
                if doc_id in self.documents:
                    chunk = self.documents[doc_id]
                    chunk.score = score
                    chunk.metadata['retrieval_method'] = 'keyword'
                    result_chunks.append(chunk)
            
            # 5. 计算检索时间
            retrieval_time = (datetime.now() - start_time).total_seconds()
            
            result = RetrievalResult(
                query=query,
                chunks=result_chunks,
                total_results=len(result_chunks),
                retrieval_time=retrieval_time,
                strategy_used=RetrievalStrategy.KEYWORD
            )
            
            self.logger.info(f"关键词检索完成: {len(result_chunks)} 个结果")
            return result
            
        except Exception as e:
            self.logger.error(f"关键词检索失败: {str(e)}")
            raise
    
    def _preprocess_text(self, text: str) -> List[str]:
        """文本预处理"""
        import re
        
        # 转小写
        text = text.lower()
        
        # 移除标点符号
        text = re.sub(r'[^\w\s]', ' ', text)
        
        # 分词
        terms = text.split()
        
        # 移除停用词（简化版）
        stop_words = {'的', '是', '在', '有', '和', '与', '或', '但', '而', '了', '着', '过'}
        terms = [term for term in terms if term not in stop_words and len(term) > 1]
        
        return terms
    
    def _calculate_tfidf_scores(self, query_terms: List[str]) -> Dict[str, float]:
        """计算TF-IDF分数"""
        import math
        
        doc_scores: Dict[str, float] = {}
        
        for term in query_terms:
            if term in self.inverted_index:
                # 计算IDF
                df = self.document_frequencies.get(term, 0)
                if df > 0:
                    idf = math.log(self.total_documents / df)
                    
                    # 为每个包含该词的文档计算分数
                    for doc_id in self.inverted_index[term]:
                        if doc_id in self.term_frequencies:
                            tf = self.term_frequencies[doc_id].get(term, 0)
                            tfidf_score = tf * idf
                            
                            if doc_id not in doc_scores:
                                doc_scores[doc_id] = 0.0
                            doc_scores[doc_id] += tfidf_score
        
        return doc_scores
    
    def add_documents(self, chunks: List[DocumentChunk]) -> bool:
        """添加文档到关键词检索器"""
        try:
            for chunk in chunks:
                self._index_document(chunk)
            
            self.logger.info(f"添加了 {len(chunks)} 个文档块到关键词检索器")
            return True
            
        except Exception as e:
            self.logger.error(f"添加文档失败: {str(e)}")
            return False
    
    def _index_document(self, chunk: DocumentChunk):
        """索引单个文档"""
        doc_id = chunk.id
        terms = self._preprocess_text(chunk.content)
        
        # 存储文档
        self.documents[doc_id] = chunk
        
        # 计算词频
        term_freq: Dict[str, int] = {}
        for term in terms:
            term_freq[term] = term_freq.get(term, 0) + 1
        
        self.term_frequencies[doc_id] = term_freq
        
        # 更新倒排索引
        for term in term_freq.keys():
            if term not in self.inverted_index:
                self.inverted_index[term] = []
                self.document_frequencies[term] = 0
            
            if doc_id not in self.inverted_index[term]:
                self.inverted_index[term].append(doc_id)
                self.document_frequencies[term] += 1
        
        self.total_documents += 1
    
    def update_document(self, chunk_id: str, chunk: DocumentChunk) -> bool:
        """更新文档"""
        try:
            # 先删除旧文档
            if chunk_id in self.documents:
                self.delete_document(chunk_id)
            
            # 重新索引新文档
            chunk.id = chunk_id  # 确保ID一致
            self._index_document(chunk)
            
            self.logger.info(f"更新文档块: {chunk_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"更新文档失败: {str(e)}")
            return False
    
    def delete_document(self, chunk_id: str) -> bool:
        """删除文档"""
        try:
            if chunk_id not in self.documents:
                self.logger.warning(f"未找到文档块: {chunk_id}")
                return False
            
            # 从倒排索引中移除
            if chunk_id in self.term_frequencies:
                for term in self.term_frequencies[chunk_id].keys():
                    if term in self.inverted_index:
                        if chunk_id in self.inverted_index[term]:
                            self.inverted_index[term].remove(chunk_id)
                            self.document_frequencies[term] -= 1
                            
                            # 如果没有文档包含该词，删除该词
                            if self.document_frequencies[term] == 0:
                                del self.inverted_index[term]
                                del self.document_frequencies[term]
                
                del self.term_frequencies[chunk_id]
            
            # 删除文档
            del self.documents[chunk_id]
            self.total_documents -= 1
            
            self.logger.info(f"删除文档块: {chunk_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"删除文档失败: {str(e)}")
            return False
```

## 3. 重排序器实现

### 3.1 交叉编码器重排序

```python
class CrossEncoderReranker(BaseReranker):
    """交叉编码器重排序器
    
    使用交叉编码器模型对检索结果进行重新排序
    """
    
    def __init__(self, 
                 model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2",
                 name: str = "CrossEncoderReranker"):
        super().__init__(name, RerankingMethod.CROSS_ENCODER)
        self.model_name = model_name
        self.model = None  # 实际应用中应加载真实模型
        self.max_length = 512
    
    async def rerank(self, 
                    query: str, 
                    chunks: List[DocumentChunk],
                    top_k: Optional[int] = None) -> List[DocumentChunk]:
        """使用交叉编码器重新排序"""
        if not chunks:
            return chunks
        
        try:
            # 1. 准备输入对
            query_chunk_pairs = [(query, chunk.content) for chunk in chunks]
            
            # 2. 批量计算相关性分数
            relevance_scores = await self._compute_relevance_scores(query_chunk_pairs)
            
            # 3. 更新分数并排序
            for i, chunk in enumerate(chunks):
                chunk.score = relevance_scores[i]
                chunk.metadata['reranker_score'] = relevance_scores[i]
                chunk.metadata['reranker_method'] = 'cross_encoder'
            
            # 4. 按新分数排序
            reranked_chunks = sorted(chunks, key=lambda x: x.score, reverse=True)
            
            # 5. 返回top-k结果
            if top_k:
                reranked_chunks = reranked_chunks[:top_k]
            
            self.logger.info(f"交叉编码器重排序完成: {len(reranked_chunks)} 个结果")
            return reranked_chunks
            
        except Exception as e:
            self.logger.error(f"交叉编码器重排序失败: {str(e)}")
            # 如果重排序失败，返回原始结果
            return chunks[:top_k] if top_k else chunks
    
    async def _compute_relevance_scores(self, query_chunk_pairs: List[Tuple[str, str]]) -> List[float]:
        """计算相关性分数"""
        # 这里应该调用实际的交叉编码器模型
        # 为演示目的，返回模拟分数
        scores = []
        
        for query, chunk_content in query_chunk_pairs:
            # 简单的相关性计算（实际应用中使用真实模型）
            query_words = set(query.lower().split())
            chunk_words = set(chunk_content.lower().split())
            
            if not query_words:
                score = 0.0
            else:
                overlap = len(query_words.intersection(chunk_words))
                score = overlap / len(query_words)
            
            # 添加一些随机性来模拟模型输出
            import random
            score = min(score + random.uniform(-0.1, 0.1), 1.0)
            scores.append(max(score, 0.0))
        
        return scores

class DiversityReranker(BaseReranker):
    """多样性重排序器
    
    在保持相关性的同时增加结果的多样性
    """
    
    def __init__(self, 
                 diversity_threshold: float = 0.8,
                 relevance_weight: float = 0.7,
                 name: str = "DiversityReranker"):
        super().__init__(name, RerankingMethod.DIVERSITY)
        self.diversity_threshold = diversity_threshold
        self.relevance_weight = relevance_weight
        self.diversity_weight = 1.0 - relevance_weight
    
    async def rerank(self, 
                    query: str, 
                    chunks: List[DocumentChunk],
                    top_k: Optional[int] = None) -> List[DocumentChunk]:
        """多样性重排序"""
        if not chunks:
            return chunks
        
        try:
            # 1. 按原始分数排序
            sorted_chunks = sorted(chunks, key=lambda x: x.score, reverse=True)
            
            # 2. 执行多样性选择
            diverse_chunks = self._select_diverse_chunks(sorted_chunks, top_k or len(chunks))
            
            # 3. 更新元数据
            for chunk in diverse_chunks:
                chunk.metadata['reranker_method'] = 'diversity'
                chunk.metadata['original_score'] = chunk.score
            
            self.logger.info(f"多样性重排序完成: {len(diverse_chunks)} 个结果")
            return diverse_chunks
            
        except Exception as e:
            self.logger.error(f"多样性重排序失败: {str(e)}")
            return chunks[:top_k] if top_k else chunks
    
    def _select_diverse_chunks(self, chunks: List[DocumentChunk], target_count: int) -> List[DocumentChunk]:
        """选择多样化的文档块"""
        if not chunks:
            return []
        
        selected = [chunks[0]]  # 选择分数最高的作为第一个
        remaining = chunks[1:]
        
        while len(selected) < target_count and remaining:
            best_chunk = None
            best_score = -1
            best_index = -1
            
            for i, candidate in enumerate(remaining):
                # 计算与已选择文档的最小相似度
                min_similarity = min(
                    self._calculate_similarity(candidate.content, selected_chunk.content)
                    for selected_chunk in selected
                )
                
                # 多样性分数（相似度越低，多样性越高）
                diversity_score = 1.0 - min_similarity
                
                # 综合分数
                combined_score = (
                    self.relevance_weight * candidate.score +
                    self.diversity_weight * diversity_score
                )
                
                if combined_score > best_score:
                    best_score = combined_score
                    best_chunk = candidate
                    best_index = i
            
            if best_chunk and best_index >= 0:
                selected.append(best_chunk)
                remaining.pop(best_index)
            else:
                break
        
        return selected
    
    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """计算文本相似度"""
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        
        if not words1 and not words2:
            return 1.0
        if not words1 or not words2:
            return 0.0
        
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        
        return len(intersection) / len(union)
 ```

## 4. 生成器实现

### 4.1 上下文感知生成器

```python
class ContextAwareGenerator(BaseGenerator):
    """上下文感知生成器
    
    根据检索到的上下文生成高质量回答
    """
    
    def __init__(self, 
                 llm_model: str = "gpt-3.5-turbo",
                 max_context_length: int = 4000,
                 temperature: float = 0.7,
                 name: str = "ContextAwareGenerator"):
        super().__init__(name, GenerationMethod.CONTEXT_AWARE)
        self.llm_model = llm_model
        self.max_context_length = max_context_length
        self.temperature = temperature
        self.prompt_template = self._create_prompt_template()
    
    def _create_prompt_template(self) -> str:
        """创建提示模板"""
        return """
你是一个专业的AI助手，请基于以下上下文信息回答用户的问题。

上下文信息：
{context}

用户问题：{query}

请遵循以下要求：
1. 仅基于提供的上下文信息回答问题
2. 如果上下文信息不足以回答问题，请明确说明
3. 保持回答的准确性和相关性
4. 使用清晰、简洁的语言
5. 如果可能，提供具体的例子或细节

回答：
"""
    
    async def generate(self, 
                      query: str, 
                      context_chunks: List[DocumentChunk],
                      generation_config: Optional[Dict[str, Any]] = None) -> GenerationResult:
        """生成回答"""
        start_time = datetime.now()
        
        try:
            # 1. 构建上下文
            context = self._build_context(context_chunks)
            
            # 2. 构建提示
            prompt = self.prompt_template.format(
                context=context,
                query=query
            )
            
            # 3. 生成回答
            response = await self._call_llm(prompt, generation_config)
            
            # 4. 计算生成时间
            generation_time = (datetime.now() - start_time).total_seconds()
            
            # 5. 构建结果
            result = GenerationResult(
                query=query,
                response=response,
                context_chunks=context_chunks,
                generation_time=generation_time,
                method_used=GenerationMethod.CONTEXT_AWARE,
                metadata={
                    'context_length': len(context),
                    'chunks_used': len(context_chunks),
                    'model': self.llm_model,
                    'temperature': self.temperature
                }
            )
            
            self.logger.info(f"上下文感知生成完成，耗时: {generation_time:.2f}秒")
            return result
            
        except Exception as e:
            self.logger.error(f"生成回答失败: {str(e)}")
            raise
    
    def _build_context(self, chunks: List[DocumentChunk]) -> str:
        """构建上下文字符串"""
        if not chunks:
            return "暂无相关上下文信息。"
        
        context_parts = []
        current_length = 0
        
        for i, chunk in enumerate(chunks):
            chunk_text = f"[文档{i+1}] {chunk.content}"
            
            # 检查长度限制
            if current_length + len(chunk_text) > self.max_context_length:
                break
            
            context_parts.append(chunk_text)
            current_length += len(chunk_text)
        
        return "\n\n".join(context_parts)
    
    async def _call_llm(self, prompt: str, config: Optional[Dict[str, Any]] = None) -> str:
        """调用LLM生成回答"""
        # 这里应该调用实际的LLM API
        # 为演示目的，返回模拟回答
        
        # 模拟API调用延迟
        import asyncio
        await asyncio.sleep(0.5)
        
        # 简单的模拟回答生成
        if "什么是" in prompt or "介绍" in prompt:
            return "根据提供的上下文信息，这是一个关于特定主题的详细介绍..."
        elif "如何" in prompt or "怎么" in prompt:
            return "基于上下文信息，以下是具体的操作步骤：\n1. 首先...\n2. 然后...\n3. 最后..."
        else:
            return "根据上下文信息分析，这个问题的答案是..."

class StreamingGenerator(BaseGenerator):
    """流式生成器
    
    支持流式输出的生成器
    """
    
    def __init__(self, 
                 llm_model: str = "gpt-3.5-turbo",
                 chunk_size: int = 50,
                 name: str = "StreamingGenerator"):
        super().__init__(name, GenerationMethod.STREAMING)
        self.llm_model = llm_model
        self.chunk_size = chunk_size
    
    async def generate_stream(self, 
                             query: str, 
                             context_chunks: List[DocumentChunk],
                             generation_config: Optional[Dict[str, Any]] = None) -> AsyncGenerator[str, None]:
        """流式生成回答"""
        try:
            # 构建提示
            context = self._build_context(context_chunks)
            prompt = f"基于以下上下文回答问题：\n{context}\n\n问题：{query}\n\n回答："
            
            # 模拟流式生成
            response_text = "这是一个基于上下文的详细回答。我们首先分析问题的核心要点，然后结合提供的上下文信息，给出准确和有用的答案。"
            
            # 按块输出
            words = response_text.split()
            current_chunk = []
            
            for word in words:
                current_chunk.append(word)
                
                if len(current_chunk) >= self.chunk_size:
                    yield " ".join(current_chunk) + " "
                    current_chunk = []
                    
                    # 模拟生成延迟
                    await asyncio.sleep(0.1)
            
            # 输出剩余内容
            if current_chunk:
                yield " ".join(current_chunk)
                
        except Exception as e:
            self.logger.error(f"流式生成失败: {str(e)}")
            yield f"生成过程中出现错误: {str(e)}"
    
    async def generate(self, 
                      query: str, 
                      context_chunks: List[DocumentChunk],
                      generation_config: Optional[Dict[str, Any]] = None) -> GenerationResult:
        """非流式生成（兼容基类接口）"""
        start_time = datetime.now()
        
        # 收集所有流式输出
        response_parts = []
        async for chunk in self.generate_stream(query, context_chunks, generation_config):
            response_parts.append(chunk)
        
        response = "".join(response_parts)
        generation_time = (datetime.now() - start_time).total_seconds()
        
        return GenerationResult(
            query=query,
            response=response,
            context_chunks=context_chunks,
            generation_time=generation_time,
            method_used=GenerationMethod.STREAMING
        )
    
    def _build_context(self, chunks: List[DocumentChunk]) -> str:
        """构建上下文"""
        if not chunks:
            return "暂无相关上下文信息。"
        
        context_parts = []
        for i, chunk in enumerate(chunks[:5]):  # 限制上下文数量
            context_parts.append(f"[{i+1}] {chunk.content}")
        
        return "\n".join(context_parts)
```

## 5. RAG系统集成

### 5.1 完整RAG系统实现

```python
class AdvancedRAGSystem:
    """高级RAG系统
    
    集成检索、重排序、生成等组件的完整RAG系统
    """
    
    def __init__(self, config: RAGSystemConfig):
        self.config = config
        self.logger = logging.getLogger(self.__class__.__name__)
        
        # 初始化组件
        self.retriever = self._create_retriever()
        self.reranker = self._create_reranker()
        self.generator = self._create_generator()
        
        # 缓存系统
        self.cache = {}
        self.cache_ttl = 3600  # 1小时
        
        # 性能监控
        self.metrics = {
            'total_queries': 0,
            'cache_hits': 0,
            'avg_retrieval_time': 0.0,
            'avg_generation_time': 0.0
        }
    
    def _create_retriever(self) -> BaseRetriever:
        """创建检索器"""
        if self.config.retrieval_strategy == RetrievalStrategy.SEMANTIC:
            return SemanticRetriever(
                embedding_model=self.config.embedding_model,
                vector_store_config=self.config.vector_store_config
            )
        elif self.config.retrieval_strategy == RetrievalStrategy.KEYWORD:
            return KeywordRetriever()
        elif self.config.retrieval_strategy == RetrievalStrategy.HYBRID:
            semantic_retriever = SemanticRetriever(
                embedding_model=self.config.embedding_model,
                vector_store_config=self.config.vector_store_config
            )
            keyword_retriever = KeywordRetriever()
            return HybridRetriever(
                semantic_retriever=semantic_retriever,
                keyword_retriever=keyword_retriever,
                fusion_weights=self.config.fusion_weights
            )
        else:
            raise ValueError(f"不支持的检索策略: {self.config.retrieval_strategy}")
    
    def _create_reranker(self) -> Optional[BaseReranker]:
        """创建重排序器"""
        if not self.config.enable_reranking:
            return None
        
        if self.config.reranking_method == RerankingMethod.CROSS_ENCODER:
            return CrossEncoderReranker(
                model_name=self.config.reranker_model
            )
        elif self.config.reranking_method == RerankingMethod.DIVERSITY:
            return DiversityReranker(
                diversity_threshold=self.config.diversity_threshold,
                relevance_weight=0.7
            )
        else:
            return None
    
    def _create_generator(self) -> BaseGenerator:
        """创建生成器"""
        if self.config.generation_method == GenerationMethod.CONTEXT_AWARE:
            return ContextAwareGenerator(
                llm_model=self.config.llm_model,
                max_context_length=self.config.max_context_length,
                temperature=self.config.temperature
            )
        elif self.config.generation_method == GenerationMethod.STREAMING:
            return StreamingGenerator(
                llm_model=self.config.llm_model
            )
        else:
            raise ValueError(f"不支持的生成方法: {self.config.generation_method}")
    
    async def query(self, 
                   query: str, 
                   filters: Optional[Dict[str, Any]] = None,
                   use_cache: bool = True) -> Dict[str, Any]:
        """执行RAG查询"""
        start_time = datetime.now()
        self.metrics['total_queries'] += 1
        
        try:
            # 1. 检查缓存
            if use_cache:
                cached_result = self._get_cached_result(query)
                if cached_result:
                    self.metrics['cache_hits'] += 1
                    self.logger.info(f"缓存命中: {query[:50]}...")
                    return cached_result
            
            # 2. 检索阶段
            retrieval_start = datetime.now()
            retrieval_result = await self.retriever.retrieve(
                query=query,
                top_k=self.config.top_k_retrieval,
                filters=filters
            )
            retrieval_time = (datetime.now() - retrieval_start).total_seconds()
            
            # 3. 重排序阶段
            reranked_chunks = retrieval_result.chunks
            if self.reranker:
                reranked_chunks = await self.reranker.rerank(
                    query=query,
                    chunks=retrieval_result.chunks,
                    top_k=self.config.top_k_final
                )
            
            # 4. 生成阶段
            generation_start = datetime.now()
            generation_result = await self.generator.generate(
                query=query,
                context_chunks=reranked_chunks[:self.config.top_k_final]
            )
            generation_time = (datetime.now() - generation_start).total_seconds()
            
            # 5. 构建最终结果
            total_time = (datetime.now() - start_time).total_seconds()
            
            result = {
                'query': query,
                'answer': generation_result.response,
                'sources': [
                    {
                        'id': chunk.id,
                        'content': chunk.content[:200] + '...' if len(chunk.content) > 200 else chunk.content,
                        'score': chunk.score,
                        'metadata': chunk.metadata
                    }
                    for chunk in reranked_chunks[:5]  # 只返回前5个源
                ],
                'performance': {
                    'total_time': total_time,
                    'retrieval_time': retrieval_time,
                    'generation_time': generation_time,
                    'chunks_retrieved': len(retrieval_result.chunks),
                    'chunks_used': len(reranked_chunks)
                },
                'metadata': {
                    'retrieval_strategy': self.config.retrieval_strategy.value,
                    'reranking_enabled': self.config.enable_reranking,
                    'generation_method': self.config.generation_method.value,
                    'timestamp': datetime.now().isoformat()
                }
            }
            
            # 6. 更新性能指标
            self._update_metrics(retrieval_time, generation_time)
            
            # 7. 缓存结果
            if use_cache:
                self._cache_result(query, result)
            
            self.logger.info(f"RAG查询完成，总耗时: {total_time:.2f}秒")
            return result
            
        except Exception as e:
            self.logger.error(f"RAG查询失败: {str(e)}")
            raise
    
    async def query_stream(self, 
                          query: str, 
                          filters: Optional[Dict[str, Any]] = None) -> AsyncGenerator[Dict[str, Any], None]:
        """流式RAG查询"""
        if not isinstance(self.generator, StreamingGenerator):
            raise ValueError("当前生成器不支持流式输出")
        
        try:
            # 检索和重排序
            retrieval_result = await self.retriever.retrieve(
                query=query,
                top_k=self.config.top_k_retrieval,
                filters=filters
            )
            
            reranked_chunks = retrieval_result.chunks
            if self.reranker:
                reranked_chunks = await self.reranker.rerank(
                    query=query,
                    chunks=retrieval_result.chunks,
                    top_k=self.config.top_k_final
                )
            
            # 先返回源信息
            yield {
                'type': 'sources',
                'data': [
                    {
                        'id': chunk.id,
                        'content': chunk.content[:200] + '...' if len(chunk.content) > 200 else chunk.content,
                        'score': chunk.score
                    }
                    for chunk in reranked_chunks[:3]
                ]
            }
            
            # 流式生成回答
            async for chunk in self.generator.generate_stream(
                query=query,
                context_chunks=reranked_chunks[:self.config.top_k_final]
            ):
                yield {
                    'type': 'content',
                    'data': chunk
                }
                
        except Exception as e:
            yield {
                'type': 'error',
                'data': str(e)
            }
    
    def _get_cached_result(self, query: str) -> Optional[Dict[str, Any]]:
        """获取缓存结果"""
        cache_key = hashlib.md5(query.encode()).hexdigest()
        
        if cache_key in self.cache:
            cached_item = self.cache[cache_key]
            
            # 检查是否过期
            if (datetime.now() - cached_item['timestamp']).total_seconds() < self.cache_ttl:
                return cached_item['result']
            else:
                # 删除过期缓存
                del self.cache[cache_key]
        
        return None
    
    def _cache_result(self, query: str, result: Dict[str, Any]):
        """缓存结果"""
        cache_key = hashlib.md5(query.encode()).hexdigest()
        
        self.cache[cache_key] = {
            'result': result,
            'timestamp': datetime.now()
        }
        
        # 简单的缓存清理（保持最多100个条目）
        if len(self.cache) > 100:
            oldest_key = min(self.cache.keys(), 
                           key=lambda k: self.cache[k]['timestamp'])
            del self.cache[oldest_key]
    
    def _update_metrics(self, retrieval_time: float, generation_time: float):
        """更新性能指标"""
        total_queries = self.metrics['total_queries']
        
        # 计算移动平均
        self.metrics['avg_retrieval_time'] = (
            (self.metrics['avg_retrieval_time'] * (total_queries - 1) + retrieval_time) / total_queries
        )
        
        self.metrics['avg_generation_time'] = (
            (self.metrics['avg_generation_time'] * (total_queries - 1) + generation_time) / total_queries
        )
    
    def get_metrics(self) -> Dict[str, Any]:
        """获取性能指标"""
        cache_hit_rate = (
            self.metrics['cache_hits'] / self.metrics['total_queries'] 
            if self.metrics['total_queries'] > 0 else 0.0
        )
        
        return {
            **self.metrics,
            'cache_hit_rate': cache_hit_rate,
            'cache_size': len(self.cache)
        }
    
    async def add_documents(self, documents: List[Dict[str, Any]]) -> bool:
        """添加文档到系统"""
        try:
            # 转换为DocumentChunk
            chunks = []
            for doc in documents:
                chunk = DocumentChunk(
                    id=doc.get('id', str(uuid.uuid4())),
                    content=doc['content'],
                    metadata=doc.get('metadata', {}),
                    score=0.0
                )
                chunks.append(chunk)
            
            # 添加到检索器
            success = self.retriever.add_documents(chunks)
            
            if success:
                self.logger.info(f"成功添加 {len(chunks)} 个文档")
            
            return success
            
        except Exception as e:
            self.logger.error(f"添加文档失败: {str(e)}")
            return False
    
    def clear_cache(self):
         """清空缓存"""
         self.cache.clear()
         self.logger.info("缓存已清空")
 ```

## 6. RAG系统优化策略

### 6.1 性能优化

```python
class RAGOptimizer:
    """RAG系统优化器
    
    提供各种优化策略和技术
    """
    
    def __init__(self, rag_system: AdvancedRAGSystem):
        self.rag_system = rag_system
        self.logger = logging.getLogger(self.__class__.__name__)
    
    async def optimize_retrieval(self, 
                               test_queries: List[str],
                               ground_truth: List[List[str]]) -> Dict[str, float]:
        """优化检索性能"""
        results = {
            'precision': 0.0,
            'recall': 0.0,
            'f1_score': 0.0,
            'avg_retrieval_time': 0.0
        }
        
        total_precision = 0.0
        total_recall = 0.0
        total_time = 0.0
        
        for i, query in enumerate(test_queries):
            start_time = datetime.now()
            
            # 执行检索
            retrieval_result = await self.rag_system.retriever.retrieve(
                query=query,
                top_k=10
            )
            
            retrieval_time = (datetime.now() - start_time).total_seconds()
            total_time += retrieval_time
            
            # 计算精确率和召回率
            retrieved_ids = [chunk.id for chunk in retrieval_result.chunks]
            relevant_ids = ground_truth[i]
            
            if retrieved_ids:
                precision = len(set(retrieved_ids) & set(relevant_ids)) / len(retrieved_ids)
                total_precision += precision
            
            if relevant_ids:
                recall = len(set(retrieved_ids) & set(relevant_ids)) / len(relevant_ids)
                total_recall += recall
        
        # 计算平均值
        num_queries = len(test_queries)
        results['precision'] = total_precision / num_queries
        results['recall'] = total_recall / num_queries
        results['f1_score'] = 2 * (results['precision'] * results['recall']) / (results['precision'] + results['recall'])
        results['avg_retrieval_time'] = total_time / num_queries
        
        self.logger.info(f"检索优化结果: {results}")
        return results
    
    def optimize_chunk_size(self, 
                           documents: List[str],
                           chunk_sizes: List[int] = [200, 500, 1000, 1500]) -> int:
        """优化文档分块大小"""
        best_size = chunk_sizes[0]
        best_score = 0.0
        
        for chunk_size in chunk_sizes:
            # 模拟不同分块大小的效果
            score = self._evaluate_chunk_size(documents, chunk_size)
            
            if score > best_score:
                best_score = score
                best_size = chunk_size
        
        self.logger.info(f"最优分块大小: {best_size}, 得分: {best_score:.3f}")
        return best_size
    
    def _evaluate_chunk_size(self, documents: List[str], chunk_size: int) -> float:
        """评估分块大小效果"""
        # 简化的评估逻辑
        total_chunks = 0
        total_overlap = 0
        
        for doc in documents:
            chunks = [doc[i:i+chunk_size] for i in range(0, len(doc), chunk_size//2)]
            total_chunks += len(chunks)
            
            # 计算重叠度
            for i in range(len(chunks)-1):
                overlap = len(set(chunks[i].split()) & set(chunks[i+1].split()))
                total_overlap += overlap
        
        # 综合评分（考虑块数量和重叠度）
        avg_chunks_per_doc = total_chunks / len(documents)
        avg_overlap = total_overlap / max(total_chunks - len(documents), 1)
        
        # 平衡块数量和重叠度
        score = 1.0 / (1.0 + abs(avg_chunks_per_doc - 5)) + avg_overlap * 0.1
        return score
    
    async def optimize_embedding_model(self, 
                                     test_queries: List[str],
                                     models: List[str]) -> str:
        """优化嵌入模型选择"""
        best_model = models[0]
        best_score = 0.0
        
        for model in models:
            # 测试不同嵌入模型的效果
            score = await self._evaluate_embedding_model(test_queries, model)
            
            if score > best_score:
                best_score = score
                best_model = model
        
        self.logger.info(f"最优嵌入模型: {best_model}, 得分: {best_score:.3f}")
        return best_model
    
    async def _evaluate_embedding_model(self, queries: List[str], model: str) -> float:
        """评估嵌入模型效果"""
        # 模拟模型评估
        import random
        await asyncio.sleep(0.1)  # 模拟计算时间
        
        # 简化的评分逻辑
        base_score = random.uniform(0.6, 0.9)
        
        # 根据模型名称调整得分
        if "large" in model.lower():
            base_score += 0.05
        if "multilingual" in model.lower():
            base_score += 0.03
        
        return min(base_score, 1.0)

class RAGEvaluator:
    """RAG系统评估器
    
    提供全面的RAG系统评估功能
    """
    
    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)
    
    async def evaluate_end_to_end(self, 
                                 rag_system: AdvancedRAGSystem,
                                 test_cases: List[Dict[str, Any]]) -> Dict[str, Any]:
        """端到端评估"""
        results = {
            'accuracy': 0.0,
            'relevance': 0.0,
            'coherence': 0.0,
            'fluency': 0.0,
            'avg_response_time': 0.0,
            'detailed_results': []
        }
        
        total_accuracy = 0.0
        total_relevance = 0.0
        total_coherence = 0.0
        total_fluency = 0.0
        total_time = 0.0
        
        for test_case in test_cases:
            query = test_case['query']
            expected_answer = test_case.get('expected_answer', '')
            
            start_time = datetime.now()
            
            # 执行RAG查询
            result = await rag_system.query(query)
            
            response_time = (datetime.now() - start_time).total_seconds()
            total_time += response_time
            
            # 评估各项指标
            accuracy = self._evaluate_accuracy(result['answer'], expected_answer)
            relevance = self._evaluate_relevance(query, result['answer'])
            coherence = self._evaluate_coherence(result['answer'])
            fluency = self._evaluate_fluency(result['answer'])
            
            total_accuracy += accuracy
            total_relevance += relevance
            total_coherence += coherence
            total_fluency += fluency
            
            # 记录详细结果
            results['detailed_results'].append({
                'query': query,
                'answer': result['answer'],
                'accuracy': accuracy,
                'relevance': relevance,
                'coherence': coherence,
                'fluency': fluency,
                'response_time': response_time,
                'sources_count': len(result['sources'])
            })
        
        # 计算平均值
        num_cases = len(test_cases)
        results['accuracy'] = total_accuracy / num_cases
        results['relevance'] = total_relevance / num_cases
        results['coherence'] = total_coherence / num_cases
        results['fluency'] = total_fluency / num_cases
        results['avg_response_time'] = total_time / num_cases
        
        self.logger.info(f"端到端评估完成: {results}")
        return results
    
    def _evaluate_accuracy(self, generated: str, expected: str) -> float:
        """评估准确性"""
        if not expected:
            return 0.5  # 无参考答案时给中等分
        
        # 简化的准确性评估
        generated_words = set(generated.lower().split())
        expected_words = set(expected.lower().split())
        
        if not expected_words:
            return 0.0
        
        intersection = generated_words & expected_words
        return len(intersection) / len(expected_words)
    
    def _evaluate_relevance(self, query: str, answer: str) -> float:
        """评估相关性"""
        query_words = set(query.lower().split())
        answer_words = set(answer.lower().split())
        
        if not query_words:
            return 0.0
        
        intersection = query_words & answer_words
        relevance = len(intersection) / len(query_words)
        
        # 考虑答案长度的影响
        length_factor = min(len(answer.split()) / 50, 1.0)  # 50词为理想长度
        
        return relevance * length_factor
    
    def _evaluate_coherence(self, text: str) -> float:
        """评估连贯性"""
        sentences = text.split('。')
        if len(sentences) < 2:
            return 0.8  # 单句默认连贯
        
        # 简化的连贯性评估
        coherence_score = 0.0
        
        for i in range(len(sentences) - 1):
            current_words = set(sentences[i].split())
            next_words = set(sentences[i + 1].split())
            
            # 计算相邻句子的词汇重叠
            if current_words and next_words:
                overlap = len(current_words & next_words)
                coherence_score += overlap / max(len(current_words), len(next_words))
        
        return min(coherence_score / (len(sentences) - 1), 1.0)
    
    def _evaluate_fluency(self, text: str) -> float:
        """评估流畅性"""
        # 简化的流畅性评估
        words = text.split()
        
        if len(words) < 5:
            return 0.5
        
        # 检查基本语法结构
        fluency_score = 0.8  # 基础分
        
        # 检查句子长度分布
        sentences = text.split('。')
        avg_sentence_length = sum(len(s.split()) for s in sentences) / len(sentences)
        
        if 10 <= avg_sentence_length <= 25:  # 理想句子长度
            fluency_score += 0.1
        
        # 检查重复词汇
        unique_words = len(set(words))
        repetition_ratio = unique_words / len(words)
        
        if repetition_ratio > 0.7:  # 词汇多样性好
            fluency_score += 0.1
        
        return min(fluency_score, 1.0)
```

## 7. 实践示例

### 7.1 基础RAG系统使用

```python
import asyncio
from typing import List, Dict, Any

async def basic_rag_example():
    """基础RAG系统使用示例"""
    
    # 1. 创建系统配置
    config = RAGSystemConfig(
        retrieval_strategy=RetrievalStrategy.SEMANTIC,
        embedding_model="sentence-transformers/all-MiniLM-L6-v2",
        llm_model="gpt-3.5-turbo",
        top_k_retrieval=10,
        top_k_final=5,
        enable_reranking=True,
        reranking_method=RerankingMethod.CROSS_ENCODER
    )
    
    # 2. 初始化RAG系统
    rag_system = AdvancedRAGSystem(config)
    
    # 3. 添加文档
    documents = [
        {
            "id": "doc1",
            "content": "人工智能是计算机科学的一个分支，致力于创建能够执行通常需要人类智能的任务的系统。",
            "metadata": {"source": "AI教科书", "chapter": "第1章"}
        },
        {
            "id": "doc2",
            "content": "机器学习是人工智能的一个子领域，专注于开发能够从数据中学习的算法。",
            "metadata": {"source": "ML指南", "chapter": "第2章"}
        },
        {
            "id": "doc3",
            "content": "深度学习是机器学习的一个分支，使用多层神经网络来模拟人脑的学习过程。",
            "metadata": {"source": "DL手册", "chapter": "第3章"}
        }
    ]
    
    success = await rag_system.add_documents(documents)
    print(f"文档添加结果: {success}")
    
    # 4. 执行查询
    query = "什么是机器学习？"
    result = await rag_system.query(query)
    
    print(f"\n查询: {query}")
    print(f"回答: {result['answer']}")
    print(f"\n相关源文档:")
    for i, source in enumerate(result['sources']):
        print(f"{i+1}. {source['content']} (得分: {source['score']:.3f})")
    
    print(f"\n性能指标:")
    print(f"总耗时: {result['performance']['total_time']:.2f}秒")
    print(f"检索耗时: {result['performance']['retrieval_time']:.2f}秒")
    print(f"生成耗时: {result['performance']['generation_time']:.2f}秒")

async def streaming_rag_example():
    """流式RAG系统使用示例"""
    
    # 配置流式生成
    config = RAGSystemConfig(
        retrieval_strategy=RetrievalStrategy.HYBRID,
        generation_method=GenerationMethod.STREAMING,
        llm_model="gpt-3.5-turbo"
    )
    
    rag_system = AdvancedRAGSystem(config)
    
    # 添加文档（省略...）
    
    query = "请详细解释深度学习的工作原理"
    print(f"查询: {query}\n")
    print("流式回答:")
    
    async for chunk in rag_system.query_stream(query):
        if chunk['type'] == 'sources':
            print("\n相关源文档:")
            for source in chunk['data']:
                print(f"- {source['content']}")
            print("\n回答: ", end="")
        elif chunk['type'] == 'content':
            print(chunk['data'], end="", flush=True)
        elif chunk['type'] == 'error':
            print(f"\n错误: {chunk['data']}")
    
    print("\n\n流式回答完成")

async def advanced_rag_example():
    """高级RAG系统使用示例"""
    
    # 高级配置
    config = RAGSystemConfig(
        retrieval_strategy=RetrievalStrategy.HYBRID,
        embedding_model="sentence-transformers/all-mpnet-base-v2",
        llm_model="gpt-4",
        top_k_retrieval=20,
        top_k_final=8,
        enable_reranking=True,
        reranking_method=RerankingMethod.DIVERSITY,
        diversity_threshold=0.7,
        max_context_length=6000,
        temperature=0.3,
        fusion_weights={'semantic': 0.7, 'keyword': 0.3}
    )
    
    rag_system = AdvancedRAGSystem(config)
    
    # 批量添加大量文档
    large_documents = [
        {
            "id": f"doc_{i}",
            "content": f"这是第{i}个文档的内容，包含了关于主题{i%5}的详细信息...",
            "metadata": {"topic": f"topic_{i%5}", "importance": i%3}
        }
        for i in range(100)
    ]
    
    await rag_system.add_documents(large_documents)
    
    # 使用过滤器查询
    query = "请介绍相关主题"
    filters = {"metadata.topic": "topic_1"}
    
    result = await rag_system.query(query, filters=filters)
    
    print(f"过滤查询结果:")
    print(f"回答: {result['answer']}")
    print(f"使用的文档数: {result['performance']['chunks_used']}")
    
    # 查看系统性能指标
    metrics = rag_system.get_metrics()
    print(f"\n系统性能指标:")
    print(f"总查询数: {metrics['total_queries']}")
    print(f"缓存命中率: {metrics['cache_hit_rate']:.2%}")
    print(f"平均检索时间: {metrics['avg_retrieval_time']:.3f}秒")
    print(f"平均生成时间: {metrics['avg_generation_time']:.3f}秒")

# 运行示例
if __name__ == "__main__":
    print("=== 基础RAG系统示例 ===")
    asyncio.run(basic_rag_example())
    
    print("\n=== 流式RAG系统示例 ===")
    asyncio.run(streaming_rag_example())
    
    print("\n=== 高级RAG系统示例 ===")
    asyncio.run(advanced_rag_example())
```

### 7.2 RAG系统优化示例

```python
async def rag_optimization_example():
    """RAG系统优化示例"""
    
    # 创建基础RAG系统
    config = RAGSystemConfig(
        retrieval_strategy=RetrievalStrategy.SEMANTIC,
        llm_model="gpt-3.5-turbo"
    )
    rag_system = AdvancedRAGSystem(config)
    
    # 创建优化器
    optimizer = RAGOptimizer(rag_system)
    
    # 1. 优化分块大小
    sample_documents = [
        "这是一个很长的文档内容，包含了大量的信息和细节..." * 50,
        "另一个文档的内容，讨论了不同的主题和概念..." * 30,
        "第三个文档提供了更多的背景信息和实例..." * 40
    ]
    
    optimal_chunk_size = optimizer.optimize_chunk_size(sample_documents)
    print(f"最优分块大小: {optimal_chunk_size}")
    
    # 2. 优化嵌入模型
    test_queries = [
        "什么是人工智能？",
        "机器学习如何工作？",
        "深度学习的应用有哪些？"
    ]
    
    candidate_models = [
        "sentence-transformers/all-MiniLM-L6-v2",
        "sentence-transformers/all-mpnet-base-v2",
        "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    ]
    
    optimal_model = await optimizer.optimize_embedding_model(test_queries, candidate_models)
    print(f"最优嵌入模型: {optimal_model}")
    
    # 3. 评估系统性能
    evaluator = RAGEvaluator()
    
    test_cases = [
        {
            "query": "什么是机器学习？",
            "expected_answer": "机器学习是人工智能的一个分支，专注于开发能够从数据中学习的算法。"
        },
        {
            "query": "深度学习有什么特点？",
            "expected_answer": "深度学习使用多层神经网络来模拟人脑的学习过程。"
        }
    ]
    
    evaluation_results = await evaluator.evaluate_end_to_end(rag_system, test_cases)
    
    print(f"\n系统评估结果:")
    print(f"准确性: {evaluation_results['accuracy']:.3f}")
    print(f"相关性: {evaluation_results['relevance']:.3f}")
    print(f"连贯性: {evaluation_results['coherence']:.3f}")
    print(f"流畅性: {evaluation_results['fluency']:.3f}")
    print(f"平均响应时间: {evaluation_results['avg_response_time']:.3f}秒")

# 运行优化示例
if __name__ == "__main__":
    asyncio.run(rag_optimization_example())
```

## 8. 总结

### 8.1 核心技术要点

1. **系统架构设计**
   - 模块化组件设计
   - 可配置的策略选择
   - 异步处理支持
   - 性能监控集成

2. **检索策略优化**
   - 语义检索：基于向量相似度
   - 关键词检索：基于词汇匹配
   - 混合检索：融合多种策略
   - 结果重排序：提升相关性

3. **生成质量提升**
   - 上下文感知生成
   - 流式输出支持
   - 提示工程优化
   - 多轮对话支持

4. **性能优化技术**
   - 智能缓存机制
   - 并行处理优化
   - 资源使用监控
   - 自适应参数调整

### 8.2 最佳实践

1. **文档预处理**
   - 合理的分块策略
   - 元数据丰富化
   - 质量过滤机制
   - 增量更新支持

2. **检索优化**
   - 多策略融合
   - 动态阈值调整
   - 结果多样性保证
   - 实时性能监控

3. **生成优化**
   - 上下文长度控制
   - 温度参数调优
   - 输出格式规范
   - 错误处理机制

4. **系统监控**
   - 性能指标跟踪
   - 错误日志记录
   - 用户反馈收集
   - 持续优化迭代

### 8.3 扩展方向

1. **多模态支持**
   - 图像内容检索
   - 音频信息处理
   - 视频内容分析
   - 跨模态融合

2. **知识图谱集成**
   - 实体关系抽取
   - 知识推理增强
   - 结构化信息利用
   - 语义网络构建

3. **个性化定制**
   - 用户偏好学习
   - 历史交互分析
   - 动态策略调整
   - 个性化推荐

4. **企业级部署**
   - 分布式架构
   - 高可用设计
   - 安全性保障
   - 监控告警系统

通过本章的学习，你已经掌握了RAG系统的核心设计原理和实现技术。这些知识将为你构建高质量的智能问答系统和知识检索应用奠定坚实的基础。在下一章中，我们将探讨多模态AI应用的开发技术。
        
        cache_age = (datetime.now() - cached_item['timestamp']).total_seconds()
        return cache_age < cached_item['ttl']
    
    def _filter_chunks(self, chunks: List[DocumentChunk]) -> List[DocumentChunk]:
        """过滤文档块"""
        filtered = []
        
        for chunk in chunks:
            # 分数过滤
            if chunk.score < self.config.similarity_threshold:
                continue
            
            # 长度过滤
            if self.config.enable_quality_filtering:
                content_length = len(chunk.content)
                if (content_length < self.config.min_chunk_length or 
                    content_length > self.config.max_chunk_length):
                    continue
            
            filtered.append(chunk)
        
        # 去重（如果启用）
        if self.config.enable_deduplication:
            filtered = self._deduplicate_chunks(filtered)
        
        return filtered
    
    def _deduplicate_chunks(self, chunks: List[DocumentChunk]) -> List[DocumentChunk]:
        """去重文档块"""
        seen_content = set()
        deduplicated = []
        
        for chunk in chunks:
            # 简单的内容去重
            content_hash = hash(chunk.content.strip().lower())
            if content_hash not in seen_content:
                seen_content.add(content_hash)
                deduplicated.append(chunk)
        
        return deduplicated
    
    def _prepare_context(self, chunks: List[DocumentChunk]) -> List[DocumentChunk]:
        """准备上下文"""
        # 按分数排序
        sorted_chunks = sorted(chunks, key=lambda x: x.score, reverse=True)
        
        # 控制总长度
        total_length = 0
        context_chunks = []
        
        for chunk in sorted_chunks:
            chunk_length = len(chunk.content)
            if total_length + chunk_length <= self.config.max_context_length:
                context_chunks.append(chunk)
                total_length += chunk_length
            else:
                break
        
        return context_chunks
    
    def _post_process_result(self, result: GenerationResult) -> GenerationResult:
        """后处理结果"""
        # 这里可以添加各种后处理逻辑
        # 例如：事实检查、格式化、质量评估等
        
        # 计算置信度分数
        if result.source_chunks:
            avg_source_score = sum(chunk.score for chunk in result.source_chunks) / len(result.source_chunks)
            result.confidence_score = min(avg_source_score, 1.0)
        
        return result
    
    def _log_performance_metrics(self, 
                                question: str, 
                                total_time: float,
                                retrieval_result: RetrievalResult,
                                generation_result: GenerationResult):
        """记录性能指标"""
        metrics = {
            'question_length': len(question),
            'total_time': total_time,
            'retrieval_time': retrieval_result.retrieval_time,
            'generation_time': generation_result.generation_time,
            'retrieved_chunks': len(retrieval_result.chunks),
            'used_chunks': len(generation_result.source_chunks),
            'response_length': len(generation_result.response),
            'confidence_score': generation_result.confidence_score
        }
        
        self.logger.info(f"RAG性能指标: {metrics}")
    
    async def add_documents(self, documents: List[str], metadata_list: Optional[List[Dict[str, Any]]] = None) -> bool:
        """添加文档到系统"""
        try:
            # 分块处理
            chunks = await self._chunk_documents(documents, metadata_list)
            
            # 添加到检索器
            success = self.retriever.add_documents(chunks)
            
            if success:
                self.logger.info(f"成功添加 {len(chunks)} 个文档块")
                # 清除缓存
                self.cache.clear()
            
            return success
            
        except Exception as e:
            self.logger.error(f"添加文档失败: {str(e)}")
            return False
    
    async def _chunk_documents(self, 
                              documents: List[str], 
                              metadata_list: Optional[List[Dict[str, Any]]] = None) -> List[DocumentChunk]:
        """文档分块"""
        chunks = []
        
        for i, document in enumerate(documents):
            metadata = metadata_list[i] if metadata_list and i < len(metadata_list) else {}
            
            # 简单的分块策略（实际应用中可以使用更复杂的分块算法）
            chunk_size = 500  # 字符数
            overlap = 50      # 重叠字符数
            
            doc_chunks = []
            start = 0
            chunk_index = 0
            
            while start < len(document):
                end = min(start + chunk_size, len(document))
                chunk_content = document[start:end]
                
                chunk = DocumentChunk(
                    id=f"doc_{i}_chunk_{chunk_index}",
                    content=chunk_content,
                    metadata=metadata.copy(),
                    source=metadata.get('source', f'document_{i}'),
                    chunk_index=chunk_index
                )
                
                doc_chunks.append(chunk)
                chunk_index += 1
                
                if end >= len(document):
                    break
                
                start = end - overlap
            
            # 更新总块数
            for chunk in doc_chunks:
                chunk.total_chunks = len(doc_chunks)
            
            chunks.extend(doc_chunks)
        
        return chunks
    
    def get_system_stats(self) -> Dict[str, Any]:
        """获取系统统计信息"""
        return {
            'config': self.config.to_dict(),
            'cache_size': len(self.cache),
            'retriever_name': self.retriever.name,
            'generator_name': self.generator.name,
            'reranker_name': self.reranker.name if self.reranker else None,
            'system_status': 'active'
        }
    
    def clear_cache(self):
        """清除缓存"""
        self.cache.clear()
        self.logger.info("缓存已清除")
    
    def __del__(self):
        """析构函数"""
        if hasattr(self, 'executor'):
            self.executor.shutdown(wait=True)
```

## 2. 高级检索策略实现

### 2.1 语义检索器

```python
class SemanticRetriever(BaseRetriever):
    """语义检索器实现"""
    
    def __init__(self, 
                 embedding_model: Any,
                 vector_store: Any,
                 name: str = "SemanticRetriever"):
        super().__init__(name)
        self.embedding_model = embedding_model
        self.vector_store = vector_store
        self.chunk_embeddings: Dict[str, np.ndarray] = {}
    
    async def retrieve(self, 
                      query: str, 
                      top_k: int = 10,
                      filters: Optional[Dict[str, Any]] = None) -> RetrievalResult:
        """执行语义检索"""
        start_time = datetime.now()
        
        try:
            # 1. 生成查询向量
            query_embedding = await self._get_query_embedding(query)
            
            # 2. 向量检索
            similar_chunks = await self._vector_search(
                query_embedding, top_k, filters
            )
            
            # 3. 计算检索时间
            retrieval_time = (datetime.now() - start_time).total_seconds()
            
            result = RetrievalResult(
                query=query,
                chunks=similar_chunks,
                total_results=len(similar_chunks),
                retrieval_time=retrieval_time,
                strategy_used=RetrievalStrategy.SEMANTIC
            )
            
            self.logger.info(f"语义检索完成: {len(similar_chunks)} 个结果")
            return result
            
        except Exception as e:
            self.logger.error(f"语义检索失败: {str(e)}")
            raise
    
    async def _get_query_embedding(self, query: str) -> np.ndarray:
        """获取查询向量"""
        # 这里应该调用实际的嵌入模型
        # 为演示目的，返回随机向量
        return np.random.rand(768)  # 假设768维向量
    
    async def _vector_search(self, 
                            query_embedding: np.ndarray, 
                            top_k: int,
                            filters: Optional[Dict[str, Any]]) -> List[DocumentChunk]:
        """向量搜索"""
        results = []
        
        # 这里应该调用实际的向量数据库
        # 为演示目的，返回模拟结果
        for i in range(min(top_k, 10)):
            chunk = DocumentChunk(
                id=f"semantic_chunk_{i}",
                content=f"这是语义检索返回的第{i+1}个相关文档块内容...",
                score=0.9 - i * 0.05,  # 递减的相似度分数
                metadata={'retrieval_method': 'semantic'}
            )
            results.append(chunk)
        
        return results
    
    def add_documents(self, chunks: List[DocumentChunk]) -> bool:
        """添加文档到语义检索器"""
        try:
            for chunk in chunks:
                # 生成嵌入向量
                embedding = self._generate_embedding(chunk.content)
                chunk.embedding = embedding
                self.chunk_embeddings[chunk.id] = embedding
                
                # 添加到向量存储
                # 这里应该调用实际的向量数据库API
            
            self.logger.info(f"添加了 {len(chunks)} 个文档块到语义检索器")
            return True
            
        except Exception as e:
            self.logger.error(f"添加文档失败: {str(e)}")
            return False
    
    def _generate_embedding(self, text: str) -> np.ndarray:
        """生成文本嵌入向量"""
        # 这里应该调用实际的嵌入模型
        return np.random.rand(768)
    
    def update_document(self, chunk_id: str, chunk: DocumentChunk) -> bool:
        """更新文档"""
        try:
            if chunk_id in self.chunk_embeddings:
                # 重新生成嵌入
                embedding = self._generate_embedding(chunk.content)
                chunk.embedding = embedding
                self.chunk_embeddings[chunk_id] = embedding
                
                # 更新向量存储
                # 这里应该调用实际的向量数据库API
                
                self.logger.info(f"更新文档块: {chunk_id}")
                return True
            else:
                self.logger.warning(f"未找到文档块: {chunk_id}")
                return False
                
        except Exception as e:
            self.logger.error(f"更新文档失败: {str(e)}")
            return False
    
    def delete_document(self, chunk_id: str) -> bool:
        """删除文档"""
        try:
            if chunk_id in self.chunk_embeddings:
                del self.chunk_embeddings[chunk_id]
                
                # 从向量存储删除
                # 这里应该调用实际的向量数据库API
                
                self.logger.info(f"删除文档块: {chunk_id}")
                return True
            else:
                self.logger.warning(f"未找到文档块: {chunk_id}")
                return False
                
        except Exception as e:
            self.logger.error(f"删除文档失败: {str(e)}")
            return False
```