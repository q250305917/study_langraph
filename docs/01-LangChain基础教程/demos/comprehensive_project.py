#!/usr/bin/env python3
"""
LangChain 综合项目示例：智能文档助手

这是一个综合性的项目，整合了LangChain的多个核心功能：
- 文档处理和RAG
- 代理系统
- 工具集成
- 内存管理
- 链式操作
- 提示工程

功能特性：
1. 文档上传和处理
2. 智能问答
3. 文档摘要生成
4. 多轮对话
5. 工具调用（计算、搜索等）
6. 对话历史管理
"""

import os
import json
import sqlite3
import tempfile
import shutil
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path

# LangChain核心组件
from langchain.llms import OpenAI
from langchain.chat_models import ChatOpenAI
from langchain.embeddings import OpenAIEmbeddings
from langchain.vectorstores import Chroma
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.document_loaders import TextLoader, PyPDFLoader
from langchain.chains import RetrievalQA, ConversationalRetrievalChain
from langchain.chains.summarize import load_summarize_chain
from langchain.chains import LLMChain
from langchain.agents import Tool, AgentType, initialize_agent
from langchain.tools import BaseTool
from langchain.memory import ConversationBufferWindowMemory, ConversationSummaryBufferMemory
from langchain.prompts import PromptTemplate, ChatPromptTemplate
from langchain.schema import Document
from langchain.callbacks import StreamingStdOutCallbackHandler

# 数据模型
from pydantic import BaseModel, Field
from dataclasses import dataclass
from enum import Enum


class TaskType(Enum):
    """
    任务类型枚举
    """
    QUESTION_ANSWER = "question_answer"
    DOCUMENT_SUMMARY = "document_summary"
    CALCULATION = "calculation"
    SEARCH = "search"
    ANALYSIS = "analysis"


@dataclass
class ChatSession:
    """
    聊天会话数据类
    """
    session_id: str
    user_id: str
    created_at: datetime
    last_activity: datetime
    message_count: int = 0
    documents: List[str] = None
    
    def __post_init__(self):
        if self.documents is None:
            self.documents = []


class DocumentInfo(BaseModel):
    """
    文档信息模型
    """
    file_path: str = Field(description="文档文件路径")
    file_name: str = Field(description="文档文件名")
    file_size: int = Field(description="文件大小（字节）")
    upload_time: datetime = Field(description="上传时间")
    chunk_count: int = Field(description="文档分块数量")
    summary: Optional[str] = Field(description="文档摘要")


class CalculatorTool(BaseTool):
    """
    计算器工具
    
    提供数学计算功能
    """
    name = "calculator"
    description = "执行数学计算。输入数学表达式，返回计算结果。"
    
    def _run(self, expression: str) -> str:
        """
        执行数学计算
        
        Args:
            expression: 数学表达式
            
        Returns:
            str: 计算结果
        """
        try:
            # 安全的数学表达式求值
            allowed_names = {
                'abs': abs, 'round': round, 'min': min, 'max': max,
                'sin': __import__('math').sin,
                'cos': __import__('math').cos,
                'tan': __import__('math').tan,
                'sqrt': __import__('math').sqrt,
                'log': __import__('math').log,
                'pi': __import__('math').pi,
                'e': __import__('math').e
            }
            
            result = eval(expression, {"__builtins__": {}}, allowed_names)
            return f"计算结果: {result}"
            
        except Exception as e:
            return f"计算错误: {str(e)}"
    
    async def _arun(self, expression: str) -> str:
        return self._run(expression)


class DocumentSearchTool(BaseTool):
    """
    文档搜索工具
    
    在已上传的文档中搜索相关信息
    """
    name = "document_search"
    description = "在已上传的文档中搜索相关信息。输入搜索查询，返回相关文档片段。"
    
    def __init__(self, vectorstore):
        super().__init__()
        self.vectorstore = vectorstore
    
    def _run(self, query: str) -> str:
        """
        搜索文档
        
        Args:
            query: 搜索查询
            
        Returns:
            str: 搜索结果
        """
        try:
            if not self.vectorstore:
                return "没有可搜索的文档"
            
            # 执行相似性搜索
            docs = self.vectorstore.similarity_search(query, k=3)
            
            if not docs:
                return "未找到相关文档内容"
            
            results = []
            for i, doc in enumerate(docs, 1):
                content = doc.page_content[:200] + "..." if len(doc.page_content) > 200 else doc.page_content
                results.append(f"结果 {i}: {content}")
            
            return "\n\n".join(results)
            
        except Exception as e:
            return f"搜索错误: {str(e)}"
    
    async def _arun(self, query: str) -> str:
        return self._run(query)


class TimeInfoTool(BaseTool):
    """
    时间信息工具
    
    提供当前时间和日期信息
    """
    name = "time_info"
    description = "获取当前时间和日期信息。"
    
    def _run(self, query: str = "") -> str:
        """
        获取时间信息
        
        Args:
            query: 查询类型（可选）
            
        Returns:
            str: 时间信息
        """
        now = datetime.now()
        
        return f"""
当前时间信息:
- 日期: {now.strftime('%Y年%m月%d日')}
- 时间: {now.strftime('%H:%M:%S')}
- 星期: {now.strftime('%A')}
- 时间戳: {now.timestamp()}
        """.strip()
    
    async def _arun(self, query: str = "") -> str:
        return self._run(query)


class IntelligentDocumentAssistant:
    """
    智能文档助手主类
    
    整合了LangChain的多个功能，提供完整的文档处理和问答服务
    """
    
    def __init__(self, persist_directory: str = None):
        """
        初始化智能文档助手
        
        Args:
            persist_directory: 向量数据库持久化目录
        """
        self.llm = None
        self.chat_model = None
        self.embeddings = None
        self.vectorstore = None
        self.memory = None
        self.agent = None
        self.qa_chain = None
        self.conversation_chain = None
        
        # 数据存储
        self.persist_directory = persist_directory or tempfile.mkdtemp()
        self.documents: List[DocumentInfo] = []
        self.sessions: Dict[str, ChatSession] = {}
        self.current_session_id = None
        
        # 工具
        self.tools = []
        
        print(f"📁 数据目录: {self.persist_directory}")
    
    def setup_environment(self) -> bool:
        """
        设置环境和初始化组件
        
        Returns:
            bool: 是否设置成功
        """
        try:
            # 检查API密钥
            if not os.getenv("OPENAI_API_KEY"):
                print("⚠️  请设置 OPENAI_API_KEY 环境变量")
                return False
            
            # 初始化模型
            self.llm = OpenAI(
                temperature=0.7,
                callbacks=[StreamingStdOutCallbackHandler()]
            )
            self.chat_model = ChatOpenAI(
                model_name="gpt-3.5-turbo",
                temperature=0.3
            )
            self.embeddings = OpenAIEmbeddings()
            
            # 初始化内存
            self.memory = ConversationSummaryBufferMemory(
                llm=self.chat_model,
                max_token_limit=1000,
                memory_key="chat_history",
                return_messages=True
            )
            
            # 初始化工具
            self._setup_tools()
            
            # 初始化代理
            self._setup_agent()
            
            print("✅ 环境设置完成")
            return True
            
        except Exception as e:
            print(f"❌ 环境设置失败: {str(e)}")
            return False
    
    def _setup_tools(self):
        """
        设置工具
        """
        self.tools = [
            CalculatorTool(),
            TimeInfoTool()
        ]
        
        # 如果有向量存储，添加文档搜索工具
        if self.vectorstore:
            self.tools.append(DocumentSearchTool(self.vectorstore))
    
    def _setup_agent(self):
        """
        设置代理
        """
        if self.tools:
            self.agent = initialize_agent(
                tools=self.tools,
                llm=self.chat_model,
                agent=AgentType.CONVERSATIONAL_REACT_DESCRIPTION,
                memory=self.memory,
                verbose=True,
                max_iterations=3
            )
    
    def _setup_qa_chains(self):
        """
        设置问答链
        """
        if not self.vectorstore:
            return
        
        # 基础问答链
        self.qa_chain = RetrievalQA.from_chain_type(
            llm=self.chat_model,
            chain_type="stuff",
            retriever=self.vectorstore.as_retriever(search_kwargs={"k": 3}),
            return_source_documents=True
        )
        
        # 对话式问答链
        self.conversation_chain = ConversationalRetrievalChain.from_llm(
            llm=self.chat_model,
            retriever=self.vectorstore.as_retriever(search_kwargs={"k": 3}),
            memory=self.memory,
            return_source_documents=True
        )
    
    def upload_document(self, file_path: str) -> bool:
        """
        上传并处理文档
        
        Args:
            file_path: 文档文件路径
            
        Returns:
            bool: 是否上传成功
        """
        try:
            if not os.path.exists(file_path):
                print(f"❌ 文件不存在: {file_path}")
                return False
            
            print(f"📄 正在处理文档: {file_path}")
            
            # 加载文档
            if file_path.endswith('.pdf'):
                loader = PyPDFLoader(file_path)
            else:
                loader = TextLoader(file_path, encoding='utf-8')
            
            documents = loader.load()
            
            # 分割文档
            text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=1000,
                chunk_overlap=200,
                length_function=len
            )
            
            chunks = text_splitter.split_documents(documents)
            
            # 创建或更新向量存储
            if self.vectorstore is None:
                self.vectorstore = Chroma.from_documents(
                    documents=chunks,
                    embedding=self.embeddings,
                    persist_directory=self.persist_directory
                )
            else:
                self.vectorstore.add_documents(chunks)
            
            # 持久化向量存储
            self.vectorstore.persist()
            
            # 生成文档摘要
            summary = self._generate_document_summary(documents)
            
            # 记录文档信息
            doc_info = DocumentInfo(
                file_path=file_path,
                file_name=os.path.basename(file_path),
                file_size=os.path.getsize(file_path),
                upload_time=datetime.now(),
                chunk_count=len(chunks),
                summary=summary
            )
            
            self.documents.append(doc_info)
            
            # 更新工具和链
            self._setup_tools()
            self._setup_agent()
            self._setup_qa_chains()
            
            print(f"✅ 文档上传成功")
            print(f"   - 文件名: {doc_info.file_name}")
            print(f"   - 文件大小: {doc_info.file_size} 字节")
            print(f"   - 分块数量: {doc_info.chunk_count}")
            print(f"   - 摘要: {summary[:100]}...")
            
            return True
            
        except Exception as e:
            print(f"❌ 文档上传失败: {str(e)}")
            return False
    
    def _generate_document_summary(self, documents: List[Document]) -> str:
        """
        生成文档摘要
        
        Args:
            documents: 文档列表
            
        Returns:
            str: 文档摘要
        """
        try:
            # 使用摘要链生成摘要
            summarize_chain = load_summarize_chain(
                llm=self.chat_model,
                chain_type="map_reduce"
            )
            
            summary = summarize_chain.run(documents)
            return summary
            
        except Exception as e:
            print(f"⚠️  摘要生成失败: {str(e)}")
            return "摘要生成失败"
    
    def create_session(self, user_id: str = "default") -> str:
        """
        创建新的聊天会话
        
        Args:
            user_id: 用户ID
            
        Returns:
            str: 会话ID
        """
        session_id = f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{len(self.sessions)}"
        
        session = ChatSession(
            session_id=session_id,
            user_id=user_id,
            created_at=datetime.now(),
            last_activity=datetime.now()
        )
        
        self.sessions[session_id] = session
        self.current_session_id = session_id
        
        # 重置内存
        self.memory.clear()
        
        print(f"🆕 创建新会话: {session_id}")
        return session_id
    
    def switch_session(self, session_id: str) -> bool:
        """
        切换到指定会话
        
        Args:
            session_id: 会话ID
            
        Returns:
            bool: 是否切换成功
        """
        if session_id not in self.sessions:
            print(f"❌ 会话不存在: {session_id}")
            return False
        
        self.current_session_id = session_id
        self.sessions[session_id].last_activity = datetime.now()
        
        # 这里可以加载会话的历史记录
        print(f"🔄 切换到会话: {session_id}")
        return True
    
    def ask_question(self, question: str, use_agent: bool = True) -> Dict[str, Any]:
        """
        提问
        
        Args:
            question: 问题
            use_agent: 是否使用代理（包含工具调用）
            
        Returns:
            Dict[str, Any]: 回答结果
        """
        try:
            # 更新会话活动时间
            if self.current_session_id:
                session = self.sessions[self.current_session_id]
                session.last_activity = datetime.now()
                session.message_count += 1
            
            print(f"\n❓ 问题: {question}")
            print("🤔 思考中...")
            
            result = {
                "question": question,
                "answer": "",
                "source_documents": [],
                "task_type": TaskType.QUESTION_ANSWER.value,
                "timestamp": datetime.now().isoformat()
            }
            
            # 根据问题类型选择处理方式
            if use_agent and self.agent:
                # 使用代理处理（可能包含工具调用）
                answer = self.agent.run(question)
                result["answer"] = answer
                result["task_type"] = "agent_response"
                
            elif self.conversation_chain:
                # 使用对话式检索链
                response = self.conversation_chain({"question": question})
                result["answer"] = response["answer"]
                result["source_documents"] = [
                    {
                        "content": doc.page_content[:200] + "...",
                        "metadata": doc.metadata
                    }
                    for doc in response.get("source_documents", [])
                ]
                
            elif self.qa_chain:
                # 使用基础问答链
                response = self.qa_chain({"query": question})
                result["answer"] = response["result"]
                result["source_documents"] = [
                    {
                        "content": doc.page_content[:200] + "...",
                        "metadata": doc.metadata
                    }
                    for doc in response.get("source_documents", [])
                ]
                
            else:
                # 直接使用LLM
                answer = self.chat_model.predict(question)
                result["answer"] = answer
                result["task_type"] = "direct_llm"
            
            print(f"\n💡 回答: {result['answer']}")
            
            # 显示来源文档
            if result["source_documents"]:
                print("\n📚 参考文档:")
                for i, doc in enumerate(result["source_documents"], 1):
                    print(f"   {i}. {doc['content']}")
            
            return result
            
        except Exception as e:
            error_msg = f"处理问题时出错: {str(e)}"
            print(f"❌ {error_msg}")
            return {
                "question": question,
                "answer": error_msg,
                "error": True,
                "timestamp": datetime.now().isoformat()
            }
    
    def generate_document_summary(self, doc_index: int = None) -> str:
        """
        生成文档摘要
        
        Args:
            doc_index: 文档索引（None表示所有文档）
            
        Returns:
            str: 摘要
        """
        try:
            if not self.documents:
                return "没有已上传的文档"
            
            if doc_index is not None:
                if 0 <= doc_index < len(self.documents):
                    doc_info = self.documents[doc_index]
                    return f"文档 '{doc_info.file_name}' 摘要:\n{doc_info.summary}"
                else:
                    return "文档索引无效"
            else:
                # 生成所有文档的综合摘要
                summaries = []
                for i, doc_info in enumerate(self.documents):
                    summaries.append(f"{i+1}. {doc_info.file_name}: {doc_info.summary}")
                
                return "所有文档摘要:\n" + "\n\n".join(summaries)
                
        except Exception as e:
            return f"生成摘要时出错: {str(e)}"
    
    def get_session_info(self) -> Dict[str, Any]:
        """
        获取当前会话信息
        
        Returns:
            Dict[str, Any]: 会话信息
        """
        if not self.current_session_id:
            return {"error": "没有活动会话"}
        
        session = self.sessions[self.current_session_id]
        
        return {
            "session_id": session.session_id,
            "user_id": session.user_id,
            "created_at": session.created_at.isoformat(),
            "last_activity": session.last_activity.isoformat(),
            "message_count": session.message_count,
            "documents_count": len(self.documents),
            "memory_buffer_length": len(self.memory.buffer) if self.memory else 0
        }
    
    def list_documents(self) -> List[Dict[str, Any]]:
        """
        列出所有已上传的文档
        
        Returns:
            List[Dict[str, Any]]: 文档列表
        """
        return [
            {
                "index": i,
                "file_name": doc.file_name,
                "file_size": doc.file_size,
                "upload_time": doc.upload_time.isoformat(),
                "chunk_count": doc.chunk_count,
                "summary_preview": doc.summary[:100] + "..." if doc.summary else "无摘要"
            }
            for i, doc in enumerate(self.documents)
        ]
    
    def cleanup(self):
        """
        清理资源
        """
        if self.vectorstore:
            # 这里可以添加向量存储的清理逻辑
            pass
        
        print("🧹 资源清理完成")


def create_sample_documents(temp_dir: str) -> List[str]:
    """
    创建示例文档
    
    Args:
        temp_dir: 临时目录
        
    Returns:
        List[str]: 文档文件路径列表
    """
    documents = []
    
    # 创建AI技术文档
    ai_doc = os.path.join(temp_dir, "ai_technology.txt")
    with open(ai_doc, 'w', encoding='utf-8') as f:
        f.write("""
人工智能技术概述

人工智能（Artificial Intelligence，AI）是计算机科学的一个分支，
它企图了解智能的实质，并生产出一种新的能以人类智能相似的方式做出反应的智能机器。

主要技术领域包括：

1. 机器学习（Machine Learning）
   - 监督学习：使用标记数据训练模型
   - 无监督学习：从未标记数据中发现模式
   - 强化学习：通过与环境交互学习最优策略

2. 深度学习（Deep Learning）
   - 神经网络：模拟人脑神经元结构
   - 卷积神经网络（CNN）：主要用于图像处理
   - 循环神经网络（RNN）：适合处理序列数据
   - 变换器（Transformer）：现代NLP的基础架构

3. 自然语言处理（Natural Language Processing）
   - 文本分析和理解
   - 机器翻译
   - 对话系统
   - 文本生成

4. 计算机视觉（Computer Vision）
   - 图像识别和分类
   - 目标检测
   - 图像分割
   - 人脸识别

应用场景：
- 智能助手和聊天机器人
- 自动驾驶汽车
- 医疗诊断辅助
- 金融风险评估
- 推荐系统
- 智能制造

发展趋势：
- 大型语言模型（LLM）的快速发展
- 多模态AI的兴起
- 边缘AI和移动AI
- AI伦理和可解释性
- 自动化机器学习（AutoML）
        """)
    documents.append(ai_doc)
    
    # 创建Python编程文档
    python_doc = os.path.join(temp_dir, "python_programming.txt")
    with open(python_doc, 'w', encoding='utf-8') as f:
        f.write("""
Python编程语言指南

Python是一种高级、解释型、交互式和面向对象的脚本语言。
Python设计具有很强的可读性，相比其他语言经常使用英文关键字，
其他语言的一些标点符号，它具有比其他语言更有特色语法结构。

主要特点：
1. 简单易学：语法简洁明了
2. 免费开源：可以自由地发布这个软件的拷贝
3. 高级语言：无需考虑内存管理等底层细节
4. 可移植性：可以在多种平台上运行
5. 解释性：无需编译，直接运行
6. 面向对象：支持面向对象的编程
7. 可扩展性：可以调用C/C++代码
8. 丰富的库：拥有大量的第三方库

核心概念：

1. 数据类型
   - 数字：int, float, complex
   - 字符串：str
   - 列表：list
   - 元组：tuple
   - 字典：dict
   - 集合：set

2. 控制结构
   - 条件语句：if, elif, else
   - 循环语句：for, while
   - 异常处理：try, except, finally

3. 函数和类
   - 函数定义：def
   - 类定义：class
   - 继承和多态
   - 装饰器：@decorator

4. 模块和包
   - 模块导入：import
   - 包管理：pip
   - 虚拟环境：venv

应用领域：
- Web开发：Django, Flask
- 数据科学：NumPy, Pandas, Matplotlib
- 机器学习：Scikit-learn, TensorFlow, PyTorch
- 自动化脚本：系统管理、测试自动化
- 游戏开发：Pygame
- 桌面应用：Tkinter, PyQt

最佳实践：
- 遵循PEP 8编码规范
- 编写清晰的文档字符串
- 使用虚拟环境管理依赖
- 编写单元测试
- 使用版本控制系统
        """)
    documents.append(python_doc)
    
    return documents


def interactive_demo():
    """
    交互式演示
    
    提供命令行交互界面
    """
    print("🤖 智能文档助手交互式演示")
    print("=" * 50)
    
    # 创建临时目录
    temp_dir = tempfile.mkdtemp()
    
    try:
        # 初始化助手
        assistant = IntelligentDocumentAssistant(persist_directory=temp_dir)
        
        # 设置环境
        if not assistant.setup_environment():
            print("\n💡 提示：")
            print("1. 设置环境变量: export OPENAI_API_KEY='your-key'")
            print("2. 重新运行此脚本")
            return
        
        # 创建示例文档
        print("\n📄 创建示例文档...")
        sample_docs = create_sample_documents(temp_dir)
        
        # 上传示例文档
        for doc_path in sample_docs:
            assistant.upload_document(doc_path)
        
        # 创建会话
        session_id = assistant.create_session("demo_user")
        
        print("\n🎯 可用命令:")
        print("  ask <问题>     - 提问")
        print("  docs           - 列出文档")
        print("  summary [索引] - 生成摘要")
        print("  session        - 会话信息")
        print("  help           - 显示帮助")
        print("  quit           - 退出")
        
        while True:
            try:
                user_input = input("\n💬 请输入命令: ").strip()
                
                if not user_input:
                    continue
                
                if user_input.lower() in ['quit', 'exit', 'q']:
                    break
                
                elif user_input.lower() == 'help':
                    print("\n🎯 可用命令:")
                    print("  ask <问题>     - 提问")
                    print("  docs           - 列出文档")
                    print("  summary [索引] - 生成摘要")
                    print("  session        - 会话信息")
                    print("  help           - 显示帮助")
                    print("  quit           - 退出")
                
                elif user_input.lower() == 'docs':
                    docs = assistant.list_documents()
                    print("\n📚 已上传文档:")
                    for doc in docs:
                        print(f"  {doc['index']}. {doc['file_name']} ({doc['file_size']} 字节, {doc['chunk_count']} 块)")
                        print(f"     摘要: {doc['summary_preview']}")
                
                elif user_input.lower().startswith('summary'):
                    parts = user_input.split()
                    if len(parts) > 1 and parts[1].isdigit():
                        doc_index = int(parts[1])
                        summary = assistant.generate_document_summary(doc_index)
                    else:
                        summary = assistant.generate_document_summary()
                    print(f"\n📋 {summary}")
                
                elif user_input.lower() == 'session':
                    info = assistant.get_session_info()
                    print("\n📊 会话信息:")
                    for key, value in info.items():
                        print(f"  {key}: {value}")
                
                elif user_input.lower().startswith('ask '):
                    question = user_input[4:].strip()
                    if question:
                        result = assistant.ask_question(question)
                        # 结果已在ask_question中显示
                    else:
                        print("❌ 请输入问题")
                
                else:
                    # 默认当作问题处理
                    result = assistant.ask_question(user_input)
                    # 结果已在ask_question中显示
                
            except KeyboardInterrupt:
                print("\n\n👋 再见！")
                break
            except Exception as e:
                print(f"❌ 处理命令时出错: {str(e)}")
        
    finally:
        # 清理资源
        assistant.cleanup()
        shutil.rmtree(temp_dir)
        print(f"🧹 已清理临时目录: {temp_dir}")


def automated_demo():
    """
    自动化演示
    
    运行预设的演示流程
    """
    print("🤖 智能文档助手自动化演示")
    print("=" * 50)
    
    # 创建临时目录
    temp_dir = tempfile.mkdtemp()
    
    try:
        # 初始化助手
        assistant = IntelligentDocumentAssistant(persist_directory=temp_dir)
        
        # 设置环境
        if not assistant.setup_environment():
            print("\n💡 提示：")
            print("1. 设置环境变量: export OPENAI_API_KEY='your-key'")
            print("2. 重新运行此脚本")
            return
        
        # 创建示例文档
        print("\n📄 创建示例文档...")
        sample_docs = create_sample_documents(temp_dir)
        
        # 上传示例文档
        for doc_path in sample_docs:
            assistant.upload_document(doc_path)
        
        # 创建会话
        session_id = assistant.create_session("demo_user")
        
        # 演示问题列表
        demo_questions = [
            "什么是人工智能？",
            "Python有哪些主要特点？",
            "机器学习包括哪些类型？",
            "计算 2 的 10 次方",
            "现在是什么时间？",
            "深度学习的主要技术有哪些？",
            "Python在哪些领域有应用？"
        ]
        
        # 逐个处理问题
        for i, question in enumerate(demo_questions, 1):
            print(f"\n{'='*60}")
            print(f"演示 {i}/{len(demo_questions)}")
            print(f"{'='*60}")
            
            result = assistant.ask_question(question)
            
            # 添加延时以便观察
            import time
            time.sleep(2)
        
        # 显示会话信息
        print(f"\n{'='*60}")
        print("会话总结")
        print(f"{'='*60}")
        
        session_info = assistant.get_session_info()
        print("\n📊 会话信息:")
        for key, value in session_info.items():
            print(f"  {key}: {value}")
        
        # 显示文档信息
        docs = assistant.list_documents()
        print("\n📚 文档信息:")
        for doc in docs:
            print(f"  - {doc['file_name']}: {doc['chunk_count']} 块")
        
        print("\n🎉 自动化演示完成！")
        
    finally:
        # 清理资源
        assistant.cleanup()
        shutil.rmtree(temp_dir)
        print(f"🧹 已清理临时目录: {temp_dir}")


def main():
    """
    主函数
    
    提供演示选择
    """
    print("🤖 LangChain 综合项目演示")
    print("=" * 60)
    print("\n选择演示模式:")
    print("1. 自动化演示 - 运行预设的演示流程")
    print("2. 交互式演示 - 手动输入问题和命令")
    print("3. 退出")
    
    while True:
        try:
            choice = input("\n请选择 (1-3): ").strip()
            
            if choice == '1':
                automated_demo()
                break
            elif choice == '2':
                interactive_demo()
                break
            elif choice == '3':
                print("👋 再见！")
                break
            else:
                print("❌ 无效选择，请输入 1-3")
                
        except KeyboardInterrupt:
            print("\n\n👋 再见！")
            break
        except Exception as e:
            print(f"❌ 出错: {str(e)}")
    
    print("\n📚 学习要点：")
    print("- 文档上传和向量化存储")
    print("- 多种问答链的使用")
    print("- 代理系统和工具集成")
    print("- 对话内存管理")
    print("- 会话状态管理")
    print("- 文档摘要生成")
    print("- 综合应用架构设计")


if __name__ == "__main__":
    main()