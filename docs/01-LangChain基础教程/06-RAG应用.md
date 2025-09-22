# 1.6 RAG应用开发

## 🎯 学习目标

通过本章学习，您将：
- 理解RAG（检索增强生成）的核心概念
- 掌握文档加载和预处理技术
- 学会构建向量数据库
- 实现完整的RAG应用
- 优化检索和生成效果

## 🧠 RAG基础概念

### 1. 什么是RAG

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件名: rag_basics.py
描述: RAG基础概念和架构演示
作者: AI Assistant
创建时间: 2024
"""

from langchain_community.document_loaders import TextLoader, PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser
from typing import List, Dict, Any
import os

class RAGBasics:
    """
    RAG基础概念演示类
    """
    
    def __init__(self):
        """
        初始化RAG基础演示
        """
        self.embeddings = OpenAIEmbeddings()
        self.llm = ChatOpenAI(
            model="gpt-3.5-turbo",
            temperature=0.1
        )
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200
        )
    
    def rag_architecture_overview(self):
        """
        RAG架构概览
        """
        print("=== RAG架构概览 ===")
        
        architecture = {
            "数据准备阶段": [
                "1. 文档加载 (Document Loading)",
                "2. 文本分割 (Text Splitting)",
                "3. 向量化 (Embedding)",
                "4. 向量存储 (Vector Store)"
            ],
            "查询阶段": [
                "1. 用户查询向量化",
                "2. 相似性检索",
                "3. 上下文构建",
                "4. LLM生成回答"
            ],
            "核心组件": [
                "文档加载器 (Document Loaders)",
                "文本分割器 (Text Splitters)",
                "嵌入模型 (Embedding Models)",
                "向量数据库 (Vector Databases)",
                "检索器 (Retrievers)",
                "语言模型 (Language Models)"
            ]
        }
        
        for stage, components in architecture.items():
            print(f"\n📋 {stage}:")
            for component in components:
                print(f"  • {component}")
    
    def simple_rag_demo(self):
        """
        简单RAG演示
        """
        print("\n=== 简单RAG演示 ===")
        
        # 创建示例文档
        sample_docs = [
            "Python是一种高级编程语言，由Guido van Rossum在1989年发明。它以简洁的语法和强大的功能而闻名。",
            "LangChain是一个用于构建LLM应用的框架，提供了丰富的工具和组件。",
            "向量数据库是存储和检索高维向量的专用数据库，常用于相似性搜索。",
            "RAG（检索增强生成）结合了信息检索和文本生成，能够基于外部知识回答问题。",
            "机器学习是人工智能的一个分支，通过算法让计算机从数据中学习模式。"
        ]
        
        print("📚 示例文档:")
        for i, doc in enumerate(sample_docs, 1):
            print(f"  {i}. {doc[:50]}...")
        
        try:
            # 创建文档对象
            from langchain_core.documents import Document
            documents = [Document(page_content=doc) for doc in sample_docs]
            
            # 分割文档（这里文档较短，主要演示流程）
            splits = self.text_splitter.split_documents(documents)
            print(f"\n📄 文档分割: {len(documents)}个文档 -> {len(splits)}个片段")
            
            # 创建向量存储
            vectorstore = Chroma.from_documents(
                documents=splits,
                embedding=self.embeddings,
                persist_directory="./chroma_db"
            )
            print("💾 向量存储创建完成")
            
            # 创建检索器
            retriever = vectorstore.as_retriever(search_kwargs={"k": 2})
            
            # 测试检索
            query = "什么是RAG？"
            retrieved_docs = retriever.invoke(query)
            
            print(f"\n🔍 查询: {query}")
            print(f"📖 检索到{len(retrieved_docs)}个相关文档:")
            for i, doc in enumerate(retrieved_docs, 1):
                print(f"  {i}. {doc.page_content}")
            
            # 创建RAG链
            rag_template = ChatPromptTemplate.from_template("""
            基于以下上下文回答问题：
            
            上下文：
            {context}
            
            问题：{question}
            
            请基于上下文提供准确的回答。如果上下文中没有相关信息，请说明。
            """)
            
            def format_docs(docs):
                return "\n\n".join(doc.page_content for doc in docs)
            
            rag_chain = (
                {"context": retriever | format_docs, "question": RunnablePassthrough()}
                | rag_template
                | self.llm
                | StrOutputParser()
            )
            
            # 测试RAG链
            answer = rag_chain.invoke(query)
            print(f"\n🤖 RAG回答: {answer}")
            
        except Exception as e:
            print(f"❌ RAG演示失败: {e}")
    
    def rag_vs_traditional_comparison(self):
        """
        RAG vs 传统方法对比
        """
        print("\n=== RAG vs 传统方法对比 ===")
        
        comparison = {
            "传统LLM": {
                "优点": ["响应速度快", "部署简单", "成本较低"],
                "缺点": ["知识有时效性", "无法获取最新信息", "可能产生幻觉"],
                "适用场景": ["通用对话", "创意写作", "代码生成"]
            },
            "RAG系统": {
                "优点": ["知识可更新", "回答有依据", "减少幻觉", "领域专业性强"],
                "缺点": ["系统复杂", "检索延迟", "依赖文档质量"],
                "适用场景": ["知识问答", "文档分析", "专业咨询"]
            }
        }
        
        for method, details in comparison.items():
            print(f"\n🔍 {method}:")
            for aspect, items in details.items():
                print(f"  {aspect}: {', '.join(items)}")
    
    def rag_challenges_and_solutions(self):
        """
        RAG挑战和解决方案
        """
        print("\n=== RAG挑战和解决方案 ===")
        
        challenges = {
            "检索质量问题": {
                "挑战": "检索到的文档与查询不相关",
                "解决方案": [
                    "优化文档分割策略",
                    "改进嵌入模型",
                    "使用混合检索（关键词+向量）",
                    "实现重排序机制"
                ]
            },
            "上下文长度限制": {
                "挑战": "检索到的文档超出模型上下文窗口",
                "解决方案": [
                    "智能文档摘要",
                    "分层检索策略",
                    "使用长上下文模型",
                    "动态上下文管理"
                ]
            },
            "知识冲突": {
                "挑战": "检索到的文档之间信息矛盾",
                "解决方案": [
                    "文档可信度评分",
                    "时间戳优先级",
                    "来源权威性判断",
                    "冲突检测和处理"
                ]
            },
            "实时性要求": {
                "挑战": "需要最新信息但文档库未及时更新",
                "解决方案": [
                    "自动文档更新机制",
                    "增量索引更新",
                    "外部API集成",
                    "混合检索策略"
                ]
            }
        }
        
        for challenge, details in challenges.items():
            print(f"\n⚠️ {challenge}:")
            print(f"  问题: {details['挑战']}")
            print(f"  解决方案:")
            for solution in details['解决方案']:
                print(f"    • {solution}")
```

### 2. 文档加载和预处理

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件名: document_processing.py
描述: 文档加载和预处理示例
作者: AI Assistant
创建时间: 2024
"""

from langchain_community.document_loaders import (
    TextLoader, PyPDFLoader, CSVLoader, 
    UnstructuredMarkdownLoader, WebBaseLoader
)
from langchain_text_splitters import (
    RecursiveCharacterTextSplitter,
    CharacterTextSplitter,
    TokenTextSplitter
)
from langchain_core.documents import Document
from typing import List, Dict, Any
import os
import tempfile

class DocumentProcessing:
    """
    文档处理演示类
    """
    
    def __init__(self):
        """
        初始化文档处理演示
        """
        self.temp_dir = tempfile.mkdtemp()
        print(f"📁 临时目录: {self.temp_dir}")
    
    def document_loaders_demo(self):
        """
        文档加载器演示
        """
        print("=== 文档加载器演示 ===")
        
        # 创建示例文件
        sample_files = self._create_sample_files()
        
        loaders = {
            "文本文件": (TextLoader, sample_files['txt']),
            "CSV文件": (CSVLoader, sample_files['csv']),
            "Markdown文件": (UnstructuredMarkdownLoader, sample_files['md'])
        }
        
        for file_type, (loader_class, file_path) in loaders.items():
            print(f"\n📄 加载{file_type}:")
            try:
                loader = loader_class(file_path)
                documents = loader.load()
                
                print(f"  文件路径: {file_path}")
                print(f"  文档数量: {len(documents)}")
                print(f"  内容预览: {documents[0].page_content[:100]}...")
                print(f"  元数据: {documents[0].metadata}")
                
            except Exception as e:
                print(f"  ❌ 加载失败: {e}")
    
    def web_loader_demo(self):
        """
        网页加载器演示
        """
        print("\n=== 网页加载器演示 ===")
        
        # 示例网页URL（使用公开的示例页面）
        urls = [
            "https://python.langchain.com/docs/get_started/introduction"
        ]
        
        for url in urls:
            print(f"\n🌐 加载网页: {url}")
            try:
                loader = WebBaseLoader(url)
                documents = loader.load()
                
                print(f"  文档数量: {len(documents)}")
                print(f"  内容长度: {len(documents[0].page_content)}字符")
                print(f"  内容预览: {documents[0].page_content[:200]}...")
                
            except Exception as e:
                print(f"  ❌ 网页加载失败: {e}")
    
    def text_splitters_demo(self):
        """
        文本分割器演示
        """
        print("\n=== 文本分割器演示 ===")
        
        # 示例长文本
        long_text = """
        人工智能（Artificial Intelligence，AI）是计算机科学的一个分支，它企图了解智能的实质，并生产出一种新的能以人类智能相似的方式做出反应的智能机器。
        
        机器学习是人工智能的一个重要分支，它通过算法使计算机能够从数据中学习并做出决策或预测，而无需被明确编程来执行特定任务。
        
        深度学习是机器学习的一个子集，它使用多层神经网络来模拟人脑的工作方式。深度学习在图像识别、自然语言处理、语音识别等领域取得了突破性进展。
        
        自然语言处理（Natural Language Processing，NLP）是人工智能和语言学的交叉领域，旨在让计算机能够理解、解释和生成人类语言。
        
        大语言模型（Large Language Models，LLMs）是近年来NLP领域的重大突破，如GPT系列、BERT等，它们能够理解和生成高质量的自然语言文本。
        """
        
        document = Document(page_content=long_text)
        
        splitters = {
            "递归字符分割器": RecursiveCharacterTextSplitter(
                chunk_size=200,
                chunk_overlap=50,
                separators=["\n\n", "\n", "。", "，", " "]
            ),
            "字符分割器": CharacterTextSplitter(
                chunk_size=200,
                chunk_overlap=50,
                separator="\n\n"
            ),
            "Token分割器": TokenTextSplitter(
                chunk_size=50,
                chunk_overlap=10
            )
        }
        
        print(f"📝 原始文本长度: {len(long_text)}字符")
        
        for splitter_name, splitter in splitters.items():
            print(f"\n🔪 {splitter_name}:")
            try:
                splits = splitter.split_documents([document])
                
                print(f"  分割片段数: {len(splits)}")
                print(f"  平均片段长度: {sum(len(split.page_content) for split in splits) // len(splits)}字符")
                
                # 显示前两个片段
                for i, split in enumerate(splits[:2]):
                    print(f"  片段{i+1}: {split.page_content[:100]}...")
                    
            except Exception as e:
                print(f"  ❌ 分割失败: {e}")
    
    def advanced_text_splitting(self):
        """
        高级文本分割技术
        """
        print("\n=== 高级文本分割技术 ===")
        
        # 代码文档分割
        code_text = """
        ```python
        def calculate_similarity(text1, text2):
            # 计算两个文本的相似度
            from sklearn.feature_extraction.text import TfidfVectorizer
            from sklearn.metrics.pairwise import cosine_similarity
            
            vectorizer = TfidfVectorizer()
            tfidf_matrix = vectorizer.fit_transform([text1, text2])
            similarity = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])
            return similarity[0][0]
        ```
        
        这个函数使用TF-IDF向量化和余弦相似度来计算文本相似度。
        
        ```python
        def preprocess_text(text):
            # 文本预处理
            import re
            import string
            
            # 转换为小写
            text = text.lower()
            
            # 移除标点符号
            text = text.translate(str.maketrans('', '', string.punctuation))
            
            # 移除多余空格
            text = re.sub(r'\s+', ' ', text).strip()
            
            return text
        ```
        """
        
        # 自定义分割器
        class CodeAwareTextSplitter(RecursiveCharacterTextSplitter):
            """
            代码感知的文本分割器
            """
            
            def __init__(self, **kwargs):
                # 为代码文档定制分隔符
                separators = [
                    "\n```\n",  # 代码块分隔
                    "\n\n",    # 段落分隔
                    "\n",      # 行分隔
                    "。",       # 句子分隔
                    " "        # 词分隔
                ]
                super().__init__(separators=separators, **kwargs)
        
        # 使用自定义分割器
        code_splitter = CodeAwareTextSplitter(
            chunk_size=300,
            chunk_overlap=50
        )
        
        code_document = Document(page_content=code_text)
        code_splits = code_splitter.split_documents([code_document])
        
        print(f"📄 代码文档分割:")
        print(f"  原始长度: {len(code_text)}字符")
        print(f"  分割片段: {len(code_splits)}个")
        
        for i, split in enumerate(code_splits):
            print(f"\n  片段{i+1}:")
            print(f"    长度: {len(split.page_content)}字符")
            print(f"    内容: {split.page_content[:150]}...")
    
    def document_metadata_enhancement(self):
        """
        文档元数据增强
        """
        print("\n=== 文档元数据增强 ===")
        
        # 创建带有丰富元数据的文档
        enhanced_documents = [
            Document(
                page_content="Python是一种高级编程语言，具有简洁的语法和强大的功能。",
                metadata={
                    "source": "programming_guide.txt",
                    "category": "编程语言",
                    "difficulty": "初级",
                    "last_updated": "2024-01-15",
                    "author": "技术团队",
                    "tags": ["Python", "编程", "入门"]
                }
            ),
            Document(
                page_content="机器学习算法可以分为监督学习、无监督学习和强化学习三大类。",
                metadata={
                    "source": "ml_handbook.pdf",
                    "category": "机器学习",
                    "difficulty": "中级",
                    "last_updated": "2024-01-20",
                    "author": "AI研究院",
                    "tags": ["机器学习", "算法", "分类"]
                }
            )
        ]
        
        print("📋 增强元数据示例:")
        for i, doc in enumerate(enhanced_documents, 1):
            print(f"\n  文档{i}:")
            print(f"    内容: {doc.page_content[:50]}...")
            print(f"    元数据:")
            for key, value in doc.metadata.items():
                print(f"      {key}: {value}")
        
        # 基于元数据的过滤示例
        def filter_by_metadata(documents: List[Document], **filters) -> List[Document]:
            """
            基于元数据过滤文档
            
            Args:
                documents: 文档列表
                **filters: 过滤条件
            
            Returns:
                List[Document]: 过滤后的文档
            """
            filtered_docs = []
            
            for doc in documents:
                match = True
                for key, value in filters.items():
                    if key not in doc.metadata or doc.metadata[key] != value:
                        match = False
                        break
                
                if match:
                    filtered_docs.append(doc)
            
            return filtered_docs
        
        # 测试过滤
        filtered_docs = filter_by_metadata(
            enhanced_documents,
            category="编程语言",
            difficulty="初级"
        )
        
        print(f"\n🔍 过滤结果 (category='编程语言', difficulty='初级'):")
        print(f"  匹配文档数: {len(filtered_docs)}")
        for doc in filtered_docs:
            print(f"  内容: {doc.page_content[:50]}...")
    
    def _create_sample_files(self) -> Dict[str, str]:
        """
        创建示例文件
        
        Returns:
            Dict[str, str]: 文件类型到路径的映射
        """
        files = {}
        
        # 创建文本文件
        txt_content = """
        LangChain是一个强大的框架，用于构建基于大语言模型的应用程序。
        它提供了丰富的组件和工具，帮助开发者快速构建智能应用。
        
        主要特性包括：
        1. 模块化设计
        2. 丰富的集成
        3. 灵活的链式调用
        4. 强大的代理系统
        """
        
        txt_path = os.path.join(self.temp_dir, "sample.txt")
        with open(txt_path, 'w', encoding='utf-8') as f:
            f.write(txt_content)
        files['txt'] = txt_path
        
        # 创建CSV文件
        csv_content = """名称,类型,描述
LangChain,框架,LLM应用开发框架
OpenAI,API,大语言模型API服务
Chroma,数据库,向量数据库
Pinecone,数据库,云端向量数据库"""
        
        csv_path = os.path.join(self.temp_dir, "sample.csv")
        with open(csv_path, 'w', encoding='utf-8') as f:
            f.write(csv_content)
        files['csv'] = csv_path
        
        # 创建Markdown文件
        md_content = """
        # RAG应用开发指南
        
        ## 什么是RAG
        
        RAG（Retrieval-Augmented Generation）是一种结合了信息检索和文本生成的技术。
        
        ## 核心组件
        
        - **文档加载器**: 加载各种格式的文档
        - **文本分割器**: 将长文档分割成小块
        - **嵌入模型**: 将文本转换为向量
        - **向量数据库**: 存储和检索向量
        
        ## 应用场景
        
        1. 知识问答系统
        2. 文档分析工具
        3. 智能客服
        4. 学术研究助手
        """
        
        md_path = os.path.join(self.temp_dir, "sample.md")
        with open(md_path, 'w', encoding='utf-8') as f:
            f.write(md_content)
        files['md'] = md_path
        
        return files
```

### 3. 向量数据库和检索

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件名: vector_stores_retrieval.py
描述: 向量数据库和检索示例
作者: AI Assistant
创建时间: 2024
"""

from langchain_community.vectorstores import Chroma, FAISS
from langchain_openai import OpenAIEmbeddings
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from typing import List, Dict, Any, Optional
import numpy as np
import os

class VectorStoresRetrieval:
    """
    向量数据库和检索演示类
    """
    
    def __init__(self):
        """
        初始化向量数据库和检索演示
        """
        self.embeddings = OpenAIEmbeddings()
        self.sample_documents = self._create_sample_documents()
    
    def vector_store_comparison(self):
        """
        向量数据库对比
        """
        print("=== 向量数据库对比 ===")
        
        vector_stores = {
            "Chroma": {
                "类型": "本地/云端",
                "特点": ["开源", "易于使用", "支持持久化", "内置过滤"],
                "适用场景": ["原型开发", "小到中型应用", "本地部署"]
            },
            "FAISS": {
                "类型": "本地",
                "特点": ["Facebook开源", "高性能", "多种索引算法", "内存高效"],
                "适用场景": ["大规模检索", "高性能要求", "研究项目"]
            },
            "Pinecone": {
                "类型": "云端",
                "特点": ["托管服务", "高可用", "自动扩展", "实时更新"],
                "适用场景": ["生产环境", "大规模应用", "企业级"]
            },
            "Weaviate": {
                "类型": "本地/云端",
                "特点": ["GraphQL API", "多模态", "实时索引", "丰富查询"],
                "适用场景": ["复杂查询", "多模态数据", "知识图谱"]
            }
        }
        
        for store_name, details in vector_stores.items():
            print(f"\n🗄️ {store_name}:")
            for aspect, info in details.items():
                if isinstance(info, list):
                    print(f"  {aspect}: {', '.join(info)}")
                else:
                    print(f"  {aspect}: {info}")
    
    def chroma_demo(self):
        """
        Chroma向量数据库演示
        """
        print("\n=== Chroma向量数据库演示 ===")
        
        try:
            # 创建Chroma向量存储
            vectorstore = Chroma.from_documents(
                documents=self.sample_documents,
                embedding=self.embeddings,
                persist_directory="./chroma_demo_db"
            )
            
            print(f"📚 已创建向量存储，包含{len(self.sample_documents)}个文档")
            
            # 基本相似性搜索
            query = "什么是机器学习？"
            similar_docs = vectorstore.similarity_search(query, k=3)
            
            print(f"\n🔍 查询: {query}")
            print(f"📖 找到{len(similar_docs)}个相似文档:")
            
            for i, doc in enumerate(similar_docs, 1):
                print(f"  {i}. {doc.page_content[:100]}...")
                print(f"     元数据: {doc.metadata}")
            
            # 带分数的相似性搜索
            similar_docs_with_scores = vectorstore.similarity_search_with_score(query, k=3)
            
            print(f"\n📊 带相似度分数的搜索结果:")
            for i, (doc, score) in enumerate(similar_docs_with_scores, 1):
                print(f"  {i}. 分数: {score:.4f}")
                print(f"     内容: {doc.page_content[:80]}...")
            
            # 基于元数据的过滤搜索
            filtered_docs = vectorstore.similarity_search(
                query,
                k=5,
                filter={"category": "技术"}
            )
            
            print(f"\n🎯 过滤搜索 (category='技术'):")
            print(f"📖 找到{len(filtered_docs)}个匹配文档")
            
            # 持久化
            vectorstore.persist()
            print("\n💾 向量存储已持久化")
            
        except Exception as e:
            print(f"❌ Chroma演示失败: {e}")
    
    def faiss_demo(self):
        """
        FAISS向量数据库演示
        """
        print("\n=== FAISS向量数据库演示 ===")
        
        try:
            # 创建FAISS向量存储
            vectorstore = FAISS.from_documents(
                documents=self.sample_documents,
                embedding=self.embeddings
            )
            
            print(f"📚 已创建FAISS向量存储，包含{len(self.sample_documents)}个文档")
            
            # 相似性搜索
            query = "深度学习的应用"
            similar_docs = vectorstore.similarity_search(query, k=3)
            
            print(f"\n🔍 查询: {query}")
            print(f"📖 FAISS搜索结果:")
            
            for i, doc in enumerate(similar_docs, 1):
                print(f"  {i}. {doc.page_content[:100]}...")
            
            # 保存和加载FAISS索引
            vectorstore.save_local("./faiss_demo_index")
            print("\n💾 FAISS索引已保存")
            
            # 加载索引
            loaded_vectorstore = FAISS.load_local(
                "./faiss_demo_index",
                self.embeddings,
                allow_dangerous_deserialization=True
            )
            
            # 测试加载的索引
            test_docs = loaded_vectorstore.similarity_search("人工智能", k=2)
            print(f"\n🔄 加载的索引测试: 找到{len(test_docs)}个文档")
            
        except Exception as e:
            print(f"❌ FAISS演示失败: {e}")
    
    def retriever_types_demo(self):
        """
        检索器类型演示
        """
        print("\n=== 检索器类型演示 ===")
        
        try:
            # 创建向量存储
            vectorstore = Chroma.from_documents(
                documents=self.sample_documents,
                embedding=self.embeddings
            )
            
            query = "机器学习算法"
            
            # 1. 相似性检索器
            similarity_retriever = vectorstore.as_retriever(
                search_type="similarity",
                search_kwargs={"k": 3}
            )
            
            similarity_docs = similarity_retriever.invoke(query)
            print(f"\n🎯 相似性检索器:")
            print(f"  查询: {query}")
            print(f"  结果数: {len(similarity_docs)}")
            
            # 2. 最大边际相关性检索器
            mmr_retriever = vectorstore.as_retriever(
                search_type="mmr",
                search_kwargs={"k": 3, "lambda_mult": 0.5}
            )
            
            mmr_docs = mmr_retriever.invoke(query)
            print(f"\n🔄 MMR检索器:")
            print(f"  查询: {query}")
            print(f"  结果数: {len(mmr_docs)}")
            print(f"  特点: 平衡相关性和多样性")
            
            # 3. 相似性分数阈值检索器
            threshold_retriever = vectorstore.as_retriever(
                search_type="similarity_score_threshold",
                search_kwargs={"score_threshold": 0.5}
            )
            
            threshold_docs = threshold_retriever.invoke(query)
            print(f"\n📊 分数阈值检索器:")
            print(f"  查询: {query}")
            print(f"  结果数: {len(threshold_docs)}")
            print(f"  特点: 只返回超过阈值的结果")
            
        except Exception as e:
            print(f"❌ 检索器演示失败: {e}")
    
    def custom_retriever_demo(self):
        """
        自定义检索器演示
        """
        print("\n=== 自定义检索器演示 ===")
        
        class HybridRetriever(BaseRetriever):
            """
            混合检索器：结合关键词和向量检索
            """
            
            def __init__(self, vectorstore, keyword_weight=0.3, vector_weight=0.7):
                """
                初始化混合检索器
                
                Args:
                    vectorstore: 向量存储
                    keyword_weight: 关键词权重
                    vector_weight: 向量权重
                """
                super().__init__()
                self.vectorstore = vectorstore
                self.keyword_weight = keyword_weight
                self.vector_weight = vector_weight
            
            def _get_relevant_documents(self, query: str) -> List[Document]:
                """
                获取相关文档
                
                Args:
                    query: 查询字符串
                
                Returns:
                    List[Document]: 相关文档列表
                """
                # 向量检索
                vector_docs = self.vectorstore.similarity_search_with_score(query, k=10)
                
                # 简单关键词匹配（实际应用中可以使用更复杂的算法）
                keyword_scores = {}
                query_words = query.lower().split()
                
                for doc, vector_score in vector_docs:
                    content_lower = doc.page_content.lower()
                    keyword_score = sum(1 for word in query_words if word in content_lower)
                    keyword_score = keyword_score / len(query_words)  # 归一化
                    
                    # 组合分数（注意：向量分数越小越好，所以需要转换）
                    combined_score = (
                        self.keyword_weight * keyword_score +
                        self.vector_weight * (1 - vector_score)  # 转换向量分数
                    )
                    
                    keyword_scores[doc.page_content] = (doc, combined_score)
                
                # 按组合分数排序
                sorted_docs = sorted(
                    keyword_scores.values(),
                    key=lambda x: x[1],
                    reverse=True
                )
                
                return [doc for doc, score in sorted_docs[:5]]
        
        try:
            # 创建向量存储
            vectorstore = Chroma.from_documents(
                documents=self.sample_documents,
                embedding=self.embeddings
            )
            
            # 创建自定义检索器
            hybrid_retriever = HybridRetriever(vectorstore)
            
            query = "深度学习神经网络"
            hybrid_docs = hybrid_retriever.invoke(query)
            
            print(f"🔧 自定义混合检索器:")
            print(f"  查询: {query}")
            print(f"  结果数: {len(hybrid_docs)}")
            print(f"  特点: 结合关键词和向量检索")
            
            for i, doc in enumerate(hybrid_docs[:3], 1):
                print(f"  {i}. {doc.page_content[:80]}...")
                
        except Exception as e:
            print(f"❌ 自定义检索器演示失败: {e}")
    
    def retrieval_optimization(self):
        """
        检索优化技术
        """
        print("\n=== 检索优化技术 ===")
        
        optimization_techniques = {
            "查询扩展": {
                "描述": "通过同义词、相关词扩展原始查询",
                "实现": "使用词典、词嵌入或LLM生成相关查询",
                "效果": "提高召回率，发现更多相关文档"
            },
            "查询重写": {
                "描述": "将自然语言查询转换为更适合检索的形式",
                "实现": "使用LLM重写查询，提取关键信息",
                "效果": "提高查询质量和检索精度"
            },
            "重排序": {
                "描述": "对初步检索结果进行重新排序",
                "实现": "使用交叉编码器或更复杂的相关性模型",
                "效果": "提高排序质量，相关文档排在前面"
            },
            "多阶段检索": {
                "描述": "先粗检索后精检索的两阶段策略",
                "实现": "第一阶段快速检索候选，第二阶段精确排序",
                "效果": "平衡检索速度和精度"
            },
            "负采样": {
                "描述": "在训练中使用负样本提高模型区分能力",
                "实现": "构造难负样本，改进嵌入模型",
                "效果": "提高嵌入质量和检索精度"
            }
        }
        
        for technique, details in optimization_techniques.items():
            print(f"\n🚀 {technique}:")
            for aspect, info in details.items():
                print(f"  {aspect}: {info}")
    
    def _create_sample_documents(self) -> List[Document]:
        """
        创建示例文档
        
        Returns:
            List[Document]: 示例文档列表
        """
        documents = [
            Document(
                page_content="人工智能是计算机科学的一个分支，旨在创建能够执行通常需要人类智能的任务的系统。",
                metadata={"category": "技术", "topic": "人工智能", "difficulty": "入门"}
            ),
            Document(
                page_content="机器学习是人工智能的一个子领域，通过算法让计算机从数据中学习模式和规律。",
                metadata={"category": "技术", "topic": "机器学习", "difficulty": "入门"}
            ),
            Document(
                page_content="深度学习使用多层神经网络来模拟人脑的工作方式，在图像识别和自然语言处理方面取得了突破。",
                metadata={"category": "技术", "topic": "深度学习", "difficulty": "中级"}
            ),
            Document(
                page_content="自然语言处理（NLP）是人工智能的一个分支，专注于让计算机理解和生成人类语言。",
                metadata={"category": "技术", "topic": "NLP", "difficulty": "中级"}
            ),
            Document(
                page_content="大语言模型如GPT和BERT通过在大量文本数据上训练，获得了强大的语言理解和生成能力。",
                metadata={"category": "技术", "topic": "LLM", "difficulty": "高级"}
            ),
            Document(
                page_content="向量数据库专门用于存储和检索高维向量，是构建相似性搜索和推荐系统的关键技术。",
                metadata={"category": "技术", "topic": "数据库", "difficulty": "中级"}
            ),
            Document(
                page_content="RAG（检索增强生成）结合了信息检索和文本生成，能够基于外部知识库回答问题。",
                metadata={"category": "技术", "topic": "RAG", "difficulty": "高级"}
            ),
            Document(
                page_content="Python是一种高级编程语言，因其简洁的语法和丰富的库而在AI领域广泛使用。",
                metadata={"category": "编程", "topic": "Python", "difficulty": "入门"}
            )
        ]
        
        return documents
```

### 4. 完整RAG应用实现

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件名: complete_rag_application.py
描述: 完整RAG应用实现
作者: AI Assistant
创建时间: 2024
"""

from langchain_community.document_loaders import TextLoader, DirectoryLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough, RunnableParallel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.documents import Document
from typing import List, Dict, Any, Optional
import os
import tempfile
import json

class CompleteRAGApplication:
    """
    完整RAG应用实现类
    """
    
    def __init__(self, persist_directory: str = "./rag_vectorstore"):
        """
        初始化RAG应用
        
        Args:
            persist_directory: 向量存储持久化目录
        """
        self.persist_directory = persist_directory
        self.embeddings = OpenAIEmbeddings()
        self.llm = ChatOpenAI(
            model="gpt-3.5-turbo",
            temperature=0.1
        )
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            separators=["\n\n", "\n", "。", "！", "？", "，", " "]
        )
        self.vectorstore = None
        self.retriever = None
        self.rag_chain = None
    
    def setup_knowledge_base(self, documents: List[Document]):
        """
        设置知识库
        
        Args:
            documents: 文档列表
        """
        print("📚 设置知识库...")
        
        try:
            # 分割文档
            splits = self.text_splitter.split_documents(documents)
            print(f"  文档分割: {len(documents)}个文档 -> {len(splits)}个片段")
            
            # 创建向量存储
            self.vectorstore = Chroma.from_documents(
                documents=splits,
                embedding=self.embeddings,
                persist_directory=self.persist_directory
            )
            
            # 创建检索器
            self.retriever = self.vectorstore.as_retriever(
                search_type="mmr",
                search_kwargs={"k": 5, "lambda_mult": 0.7}
            )
            
            print(f"  ✅ 知识库设置完成，包含{len(splits)}个文档片段")
            
        except Exception as e:
            print(f"  ❌ 知识库设置失败: {e}")
            raise
    
    def load_existing_knowledge_base(self):
        """
        加载已存在的知识库
        """
        print("📖 加载已存在的知识库...")
        
        try:
            if os.path.exists(self.persist_directory):
                self.vectorstore = Chroma(
                    persist_directory=self.persist_directory,
                    embedding_function=self.embeddings
                )
                
                self.retriever = self.vectorstore.as_retriever(
                    search_type="mmr",
                    search_kwargs={"k": 5, "lambda_mult": 0.7}
                )
                
                print("  ✅ 知识库加载成功")
                return True
            else:
                print("  ⚠️ 知识库不存在")
                return False
                
        except Exception as e:
            print(f"  ❌ 知识库加载失败: {e}")
            return False
    
    def build_rag_chain(self):
        """
        构建RAG链
        """
        print("🔗 构建RAG链...")
        
        if not self.retriever:
            raise ValueError("检索器未初始化，请先设置知识库")
        
        # 定义提示模板
        rag_prompt = ChatPromptTemplate.from_template("""
        你是一个专业的AI助手。请基于以下上下文信息回答用户的问题。
        
        上下文信息：
        {context}
        
        用户问题：{question}
        
        回答要求：
        1. 基于上下文信息提供准确、详细的回答
        2. 如果上下文中没有相关信息，请明确说明
        3. 保持回答的逻辑性和条理性
        4. 使用中文回答
        
        回答：
        """)
        
        # 定义文档格式化函数
        def format_docs(docs):
            """
            格式化检索到的文档
            
            Args:
                docs: 文档列表
            
            Returns:
                str: 格式化后的文档内容
            """
            formatted_docs = []
            for i, doc in enumerate(docs, 1):
                content = doc.page_content.strip()
                metadata = doc.metadata
                
                # 添加文档来源信息
                source_info = ""
                if "source" in metadata:
                    source_info = f" (来源: {metadata['source']})"
                
                formatted_docs.append(f"文档{i}{source_info}:\n{content}")
            
            return "\n\n".join(formatted_docs)
        
        # 构建RAG链
        self.rag_chain = (
            RunnableParallel({
                "context": self.retriever | format_docs,
                "question": RunnablePassthrough()
            })
            | rag_prompt
            | self.llm
            | StrOutputParser()
        )
        
        print("  ✅ RAG链构建完成")
    
    def query(self, question: str, return_sources: bool = False) -> Dict[str, Any]:
        """
        查询RAG系统
        
        Args:
            question: 用户问题
            return_sources: 是否返回源文档
        
        Returns:
            Dict[str, Any]: 查询结果
        """
        if not self.rag_chain:
            raise ValueError("RAG链未构建，请先调用build_rag_chain()")
        
        try:
            # 获取答案
            answer = self.rag_chain.invoke(question)
            
            result = {
                "question": question,
                "answer": answer
            }
            
            # 如果需要返回源文档
            if return_sources:
                source_docs = self.retriever.invoke(question)
                result["sources"] = [
                    {
                        "content": doc.page_content,
                        "metadata": doc.metadata
                    }
                    for doc in source_docs
                ]
            
            return result
            
        except Exception as e:
            return {
                "question": question,
                "answer": f"查询失败: {e}",
                "error": str(e)
            }
    
    def batch_query(self, questions: List[str]) -> List[Dict[str, Any]]:
        """
        批量查询
        
        Args:
            questions: 问题列表
        
        Returns:
            List[Dict[str, Any]]: 查询结果列表
        """
        results = []
        
        for question in questions:
            result = self.query(question)
            results.append(result)
        
        return results
    
    def add_documents(self, documents: List[Document]):
        """
        向知识库添加新文档
        
        Args:
            documents: 新文档列表
        """
        if not self.vectorstore:
            raise ValueError("向量存储未初始化")
        
        try:
            # 分割新文档
            splits = self.text_splitter.split_documents(documents)
            
            # 添加到向量存储
            self.vectorstore.add_documents(splits)
            
            # 持久化
            self.vectorstore.persist()
            
            print(f"✅ 已添加{len(splits)}个新文档片段到知识库")
            
        except Exception as e:
            print(f"❌ 添加文档失败: {e}")
            raise
    
    def get_knowledge_base_stats(self) -> Dict[str, Any]:
        """
        获取知识库统计信息
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        if not self.vectorstore:
            return {"error": "知识库未初始化"}
        
        try:
            # 获取集合信息
            collection = self.vectorstore._collection
            count = collection.count()
            
            return {
                "document_count": count,
                "persist_directory": self.persist_directory,
                "embedding_model": "OpenAI",
                "vector_store": "Chroma"
            }
            
        except Exception as e:
            return {"error": f"获取统计信息失败: {e}"}
    
    def demo_complete_workflow(self):
        """
        演示完整工作流程
        """
        print("🚀 完整RAG应用演示")
        print("=" * 50)
        
        # 1. 创建示例文档
        sample_documents = self._create_comprehensive_documents()
        
        # 2. 设置知识库
        self.setup_knowledge_base(sample_documents)
        
        # 3. 构建RAG链
        self.build_rag_chain()
        
        # 4. 测试查询
        test_questions = [
            "什么是机器学习？",
            "深度学习有哪些应用？",
            "如何选择合适的机器学习算法？",
            "RAG系统的优势是什么？",
            "Python在AI领域的作用是什么？"
        ]
        
        print("\n📋 测试查询:")
        for i, question in enumerate(test_questions, 1):
            print(f"\n{i}. 问题: {question}")
            
            result = self.query(question, return_sources=True)
            
            print(f"   回答: {result['answer'][:200]}...")
            
            if 'sources' in result:
                print(f"   源文档数: {len(result['sources'])}")
        
        # 5. 显示知识库统计
        stats = self.get_knowledge_base_stats()
        print(f"\n📊 知识库统计: {stats}")
        
        print("\n✅ 完整RAG应用演示完成")
    
    def _create_comprehensive_documents(self) -> List[Document]:
        """
        创建综合示例文档
        
        Returns:
            List[Document]: 综合文档列表
        """
        documents = [
            Document(
                page_content="""
                机器学习是人工智能的一个重要分支，它使计算机能够在没有明确编程的情况下学习和改进。
                机器学习算法通过分析大量数据来识别模式，并使用这些模式对新数据进行预测或决策。
                
                主要的机器学习类型包括：
                1. 监督学习：使用标记数据训练模型
                2. 无监督学习：从未标记数据中发现隐藏模式
                3. 强化学习：通过与环境交互学习最优策略
                """,
                metadata={
                    "source": "ml_guide.txt",
                    "category": "机器学习",
                    "topic": "基础概念",
                    "difficulty": "入门"
                }
            ),
            Document(
                page_content="""
                深度学习是机器学习的一个子集，使用多层神经网络来模拟人脑的工作方式。
                深度学习在许多领域都有重要应用：
                
                1. 计算机视觉：图像识别、物体检测、人脸识别
                2. 自然语言处理：机器翻译、文本生成、情感分析
                3. 语音识别：语音转文字、语音合成
                4. 推荐系统：个性化推荐、内容过滤
                5. 游戏AI：围棋、象棋等策略游戏
                
                深度学习的优势在于能够自动学习特征表示，无需人工特征工程。
                """,
                metadata={
                    "source": "deep_learning_handbook.pdf",
                    "category": "深度学习",
                    "topic": "应用领域",
                    "difficulty": "中级"
                }
            ),
            Document(
                page_content="""
                选择合适的机器学习算法需要考虑多个因素：
                
                1. 数据类型和规模：
                   - 结构化数据：决策树、随机森林、SVM
                   - 非结构化数据：深度学习模型
                   - 小数据集：简单模型，避免过拟合
                   - 大数据集：复杂模型，如深度神经网络
                
                2. 问题类型：
                   - 分类问题：逻辑回归、SVM、随机森林
                   - 回归问题：线性回归、决策树回归
                   - 聚类问题：K-means、层次聚类
                
                3. 性能要求：
                   - 高精度：集成方法、深度学习
                   - 快速推理：线性模型、决策树
                   - 可解释性：线性模型、决策树
                """,
                metadata={
                    "source": "algorithm_selection_guide.md",
                    "category": "机器学习",
                    "topic": "算法选择",
                    "difficulty": "中级"
                }
            ),
            Document(
                page_content="""
                RAG（检索增强生成）系统具有以下显著优势：
                
                1. 知识更新：可以实时更新知识库，无需重新训练模型
                2. 减少幻觉：基于真实文档生成回答，降低虚假信息
                3. 可追溯性：每个回答都有明确的来源文档
                4. 领域专业性：可以针对特定领域构建专业知识库
                5. 成本效益：相比训练大模型，构建RAG系统成本更低
                
                RAG系统特别适用于：
                - 企业内部知识管理
                - 客户服务自动化
                - 学术研究辅助
                - 法律文档分析
                - 医疗信息查询
                """,
                metadata={
                    "source": "rag_advantages.txt",
                    "category": "RAG",
                    "topic": "系统优势",
                    "difficulty": "高级"
                }
            ),
            Document(
                page_content="""
                Python在人工智能领域扮演着核心角色：
                
                1. 丰富的库生态：
                   - 机器学习：scikit-learn, XGBoost, LightGBM
                   - 深度学习：TensorFlow, PyTorch, Keras
                   - 数据处理：pandas, NumPy, SciPy
                   - 可视化：matplotlib, seaborn, plotly
                
                2. 简洁的语法：
                   - 易于学习和使用
                   - 代码可读性强
                   - 开发效率高
                
                3. 强大的社区支持：
                   - 活跃的开源社区
                   - 丰富的学习资源
                   - 持续的技术创新
                
                4. 跨平台兼容性：
                   - 支持多种操作系统
                   - 云端部署友好
                   - 容器化支持良好
                """,
                metadata={
                    "source": "python_ai_role.md",
                    "category": "编程语言",
                    "topic": "Python与AI",
                    "difficulty": "入门"
                }
            )
        ]
        
        return documents


def main():
    """
    主函数：演示RAG应用的各个组件
    """
    print("🎯 RAG应用开发教程演示")
    print("=" * 60)
    
    # 1. RAG基础概念演示
    rag_basics = RAGBasics()
    rag_basics.rag_architecture_overview()
    rag_basics.simple_rag_demo()
    rag_basics.rag_vs_traditional_comparison()
    rag_basics.rag_challenges_and_solutions()
    
    print("\n" + "=" * 60)
    
    # 2. 文档处理演示
    doc_processor = DocumentProcessing()
    doc_processor.document_loaders_demo()
    doc_processor.text_splitters_demo()
    doc_processor.advanced_text_splitting()
    doc_processor.document_metadata_enhancement()
    
    print("\n" + "=" * 60)
    
    # 3. 向量存储和检索演示
    vector_demo = VectorStoresRetrieval()
    vector_demo.vector_store_comparison()
    vector_demo.chroma_demo()
    vector_demo.faiss_demo()
    vector_demo.retriever_types_demo()
    vector_demo.custom_retriever_demo()
    vector_demo.retrieval_optimization()
    
    print("\n" + "=" * 60)
    
    # 4. 完整RAG应用演示
    rag_app = CompleteRAGApplication()
    rag_app.demo_complete_workflow()


if __name__ == "__main__":
    main()
```

## 🎯 实践练习

### 练习1：基础RAG系统

构建一个简单的RAG系统来回答关于Python编程的问题：

```python
# 练习：创建Python编程知识库
def create_python_knowledge_base():
    """
    创建Python编程知识库
    """
    documents = [
        Document(
            page_content="Python是一种解释型、面向对象的高级编程语言，具有简洁的语法和强大的功能。",
            metadata={"topic": "Python基础"}
        ),
        Document(
            page_content="Python的数据类型包括数字、字符串、列表、元组、字典和集合等。",
            metadata={"topic": "数据类型"}
        ),
        # 添加更多文档...
    ]
    
    # 实现RAG系统
    # TODO: 完成实现
    pass
```

### 练习2：多模态RAG

扩展RAG系统以支持图片和文本的混合检索：

```python
# 练习：多模态RAG系统
def create_multimodal_rag():
    """
    创建支持图片和文本的RAG系统
    """
    # TODO: 实现多模态嵌入
    # TODO: 实现混合检索
    # TODO: 实现多模态回答生成
    pass
```

### 练习3：RAG系统优化

优化RAG系统的检索质量和生成效果：

```python
# 练习：RAG系统优化
def optimize_rag_system():
    """
    优化RAG系统性能
    """
    # TODO: 实现查询扩展
    # TODO: 实现重排序机制
    # TODO: 实现答案质量评估
    pass
```

## ✅ 检查清单

完成本章学习后，您应该能够：

- [ ] 理解RAG的核心概念和架构
- [ ] 掌握各种文档加载器的使用
- [ ] 熟练使用文本分割器
- [ ] 了解不同向量数据库的特点
- [ ] 实现基本的相似性检索
- [ ] 构建完整的RAG应用
- [ ] 优化检索和生成效果
- [ ] 处理RAG系统的常见问题

## 🚀 下一步

恭喜您完成了RAG应用开发的学习！接下来建议：

1. **深入学习**：探索高级RAG技术，如多跳推理、图RAG等
2. **实践项目**：构建一个针对特定领域的RAG应用
3. **性能优化**：学习RAG系统的性能调优技术
4. **进阶主题**：学习LangGraph工作流编排

继续学习：[1.7 代理系统](./07-代理系统.md)