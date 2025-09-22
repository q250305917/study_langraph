#!/usr/bin/env python3
"""
LangChain RAG应用演示

展示如何构建检索增强生成(RAG)应用
"""

import os
import tempfile
from typing import List
from langchain.llms import OpenAI
from langchain.chat_models import ChatOpenAI
from langchain.embeddings import OpenAIEmbeddings
from langchain.vectorstores import Chroma, FAISS
from langchain.document_loaders import TextLoader, PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter, CharacterTextSplitter
from langchain.chains import RetrievalQA, ConversationalRetrievalChain
from langchain.memory import ConversationBufferMemory
from langchain.prompts import PromptTemplate
from langchain.schema import Document


class RAGDemo:
    """
    RAG应用演示类
    
    提供完整的RAG应用构建和使用示例
    """
    
    def __init__(self):
        """
        初始化RAG演示
        """
        self.embeddings = None
        self.vectorstore = None
        self.llm = None
        self.qa_chain = None
        self.conversational_chain = None
        self.memory = None
    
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
            
            # 初始化组件
            self.embeddings = OpenAIEmbeddings()
            self.llm = ChatOpenAI(model_name="gpt-3.5-turbo", temperature=0.3)
            self.memory = ConversationBufferMemory(
                memory_key="chat_history",
                return_messages=True
            )
            
            print("✅ 环境设置完成")
            return True
            
        except Exception as e:
            print(f"❌ 环境设置失败: {str(e)}")
            return False
    
    def create_sample_documents(self) -> List[Document]:
        """
        创建示例文档
        
        Returns:
            List[Document]: 示例文档列表
        """
        documents = [
            Document(
                page_content="""
                Python是一种高级编程语言，由Guido van Rossum于1991年首次发布。
                Python的设计哲学强调代码的可读性和简洁的语法。
                Python支持多种编程范式，包括面向对象、命令式、函数式和过程式编程。
                Python拥有丰富的标准库，被称为"内置电池"。
                """,
                metadata={"source": "python_intro.txt", "topic": "Python基础"}
            ),
            Document(
                page_content="""
                机器学习是人工智能的一个分支，它使计算机能够在没有明确编程的情况下学习。
                机器学习算法通过训练数据构建数学模型，以便对新数据进行预测或决策。
                常见的机器学习类型包括监督学习、无监督学习和强化学习。
                Python是机器学习领域最受欢迎的编程语言之一。
                """,
                metadata={"source": "ml_intro.txt", "topic": "机器学习"}
            ),
            Document(
                page_content="""
                深度学习是机器学习的一个子集，它模仿人脑神经网络的工作方式。
                深度学习使用多层神经网络来学习数据的复杂模式。
                深度学习在图像识别、自然语言处理、语音识别等领域取得了突破性进展。
                TensorFlow和PyTorch是最流行的深度学习框架。
                """,
                metadata={"source": "dl_intro.txt", "topic": "深度学习"}
            ),
            Document(
                page_content="""
                自然语言处理(NLP)是人工智能的一个重要分支，专注于计算机与人类语言的交互。
                NLP的目标是让计算机能够理解、解释和生成人类语言。
                常见的NLP任务包括文本分类、情感分析、机器翻译、问答系统等。
                近年来，基于Transformer的大型语言模型在NLP领域取得了巨大成功。
                """,
                metadata={"source": "nlp_intro.txt", "topic": "自然语言处理"}
            ),
            Document(
                page_content="""
                LangChain是一个用于构建基于大型语言模型应用的框架。
                LangChain提供了模块化的组件，包括LLM、提示模板、链、代理等。
                LangChain支持多种LLM提供商，如OpenAI、Anthropic、Hugging Face等。
                使用LangChain可以快速构建聊天机器人、问答系统、文档分析等应用。
                """,
                metadata={"source": "langchain_intro.txt", "topic": "LangChain"}
            )
        ]
        
        print(f"📄 创建了 {len(documents)} 个示例文档")
        return documents
    
    def split_documents(self, documents: List[Document]) -> List[Document]:
        """
        分割文档为更小的块
        
        Args:
            documents: 原始文档列表
            
        Returns:
            List[Document]: 分割后的文档块
        """
        # 使用递归字符文本分割器
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=500,
            chunk_overlap=50,
            length_function=len,
            separators=["\n\n", "\n", "。", "！", "？", ";", ",", " ", ""]
        )
        
        split_docs = text_splitter.split_documents(documents)
        
        print(f"📝 文档分割完成，共 {len(split_docs)} 个文档块")
        return split_docs
    
    def create_vectorstore(self, documents: List[Document], store_type: str = "chroma"):
        """
        创建向量存储
        
        Args:
            documents: 文档列表
            store_type: 存储类型 ("chroma" 或 "faiss")
        """
        try:
            if store_type == "chroma":
                # 使用Chroma向量存储
                self.vectorstore = Chroma.from_documents(
                    documents=documents,
                    embedding=self.embeddings,
                    persist_directory="./chroma_db"
                )
                print("✅ Chroma向量存储创建完成")
                
            elif store_type == "faiss":
                # 使用FAISS向量存储
                self.vectorstore = FAISS.from_documents(
                    documents=documents,
                    embedding=self.embeddings
                )
                print("✅ FAISS向量存储创建完成")
                
            else:
                raise ValueError(f"不支持的存储类型: {store_type}")
                
        except Exception as e:
            print(f"❌ 向量存储创建失败: {str(e)}")
    
    def create_qa_chain(self):
        """
        创建问答链
        """
        if not self.vectorstore:
            print("❌ 请先创建向量存储")
            return
        
        try:
            # 创建自定义提示模板
            prompt_template = """
            使用以下上下文信息来回答问题。如果你不知道答案，就说你不知道，不要编造答案。
            
            上下文信息:
            {context}
            
            问题: {question}
            
            请提供详细且准确的答案:
            """
            
            PROMPT = PromptTemplate(
                template=prompt_template,
                input_variables=["context", "question"]
            )
            
            # 创建检索QA链
            self.qa_chain = RetrievalQA.from_chain_type(
                llm=self.llm,
                chain_type="stuff",
                retriever=self.vectorstore.as_retriever(
                    search_type="similarity",
                    search_kwargs={"k": 3}
                ),
                chain_type_kwargs={"prompt": PROMPT},
                return_source_documents=True
            )
            
            print("✅ 问答链创建完成")
            
        except Exception as e:
            print(f"❌ 问答链创建失败: {str(e)}")
    
    def create_conversational_chain(self):
        """
        创建对话式检索链
        """
        if not self.vectorstore:
            print("❌ 请先创建向量存储")
            return
        
        try:
            # 创建对话式检索链
            self.conversational_chain = ConversationalRetrievalChain.from_llm(
                llm=self.llm,
                retriever=self.vectorstore.as_retriever(
                    search_type="similarity",
                    search_kwargs={"k": 3}
                ),
                memory=self.memory,
                return_source_documents=True
            )
            
            print("✅ 对话式检索链创建完成")
            
        except Exception as e:
            print(f"❌ 对话式检索链创建失败: {str(e)}")
    
    def ask_question(self, question: str, use_conversational: bool = False):
        """
        提问并获取答案
        
        Args:
            question: 问题
            use_conversational: 是否使用对话式链
        """
        try:
            if use_conversational and self.conversational_chain:
                print(f"\n🤖 对话式问答: {question}")
                print("-" * 50)
                
                result = self.conversational_chain({"question": question})
                
                print(f"答案: {result['answer']}")
                
                if result.get('source_documents'):
                    print("\n📚 参考来源:")
                    for i, doc in enumerate(result['source_documents'], 1):
                        print(f"{i}. {doc.metadata.get('source', '未知来源')} - {doc.metadata.get('topic', '未知主题')}")
                        print(f"   内容片段: {doc.page_content[:100]}...")
                
            elif self.qa_chain:
                print(f"\n🤖 单次问答: {question}")
                print("-" * 50)
                
                result = self.qa_chain({"query": question})
                
                print(f"答案: {result['result']}")
                
                if result.get('source_documents'):
                    print("\n📚 参考来源:")
                    for i, doc in enumerate(result['source_documents'], 1):
                        print(f"{i}. {doc.metadata.get('source', '未知来源')} - {doc.metadata.get('topic', '未知主题')}")
                        print(f"   内容片段: {doc.page_content[:100]}...")
            else:
                print("❌ 请先创建问答链")
                
        except Exception as e:
            print(f"❌ 问答失败: {str(e)}")
    
    def similarity_search_demo(self, query: str, k: int = 3):
        """
        相似性搜索演示
        
        Args:
            query: 搜索查询
            k: 返回结果数量
        """
        if not self.vectorstore:
            print("❌ 请先创建向量存储")
            return
        
        try:
            print(f"\n🔍 相似性搜索: {query}")
            print("-" * 50)
            
            # 执行相似性搜索
            docs = self.vectorstore.similarity_search(query, k=k)
            
            for i, doc in enumerate(docs, 1):
                print(f"\n结果 {i}:")
                print(f"来源: {doc.metadata.get('source', '未知')}")
                print(f"主题: {doc.metadata.get('topic', '未知')}")
                print(f"内容: {doc.page_content}")
            
            # 带分数的搜索
            print("\n📊 带相似度分数的搜索:")
            docs_with_scores = self.vectorstore.similarity_search_with_score(query, k=k)
            
            for i, (doc, score) in enumerate(docs_with_scores, 1):
                print(f"\n结果 {i} (相似度: {score:.4f}):")
                print(f"主题: {doc.metadata.get('topic', '未知')}")
                print(f"内容: {doc.page_content[:100]}...")
                
        except Exception as e:
            print(f"❌ 搜索失败: {str(e)}")
    
    def load_external_document(self, file_path: str) -> List[Document]:
        """
        加载外部文档
        
        Args:
            file_path: 文件路径
            
        Returns:
            List[Document]: 加载的文档
        """
        try:
            if file_path.endswith('.txt'):
                loader = TextLoader(file_path, encoding='utf-8')
            elif file_path.endswith('.pdf'):
                loader = PyPDFLoader(file_path)
            else:
                raise ValueError(f"不支持的文件类型: {file_path}")
            
            documents = loader.load()
            print(f"✅ 成功加载文档: {file_path}")
            return documents
            
        except Exception as e:
            print(f"❌ 文档加载失败: {str(e)}")
            return []
    
    def create_sample_file(self) -> str:
        """
        创建示例文件用于演示
        
        Returns:
            str: 创建的文件路径
        """
        try:
            # 创建临时文件
            with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
                content = """
                人工智能发展历史
                
                人工智能(Artificial Intelligence, AI)的概念最早可以追溯到1950年代。
                
                1950年：阿兰·图灵发表了著名的论文《计算机器与智能》，提出了"图灵测试"的概念。
                
                1956年：达特茅斯会议标志着人工智能作为一个学科的正式诞生。约翰·麦卡锡首次提出了"人工智能"这个术语。
                
                1960-1970年代：早期的AI研究主要集中在符号推理和专家系统上。
                
                1980年代：专家系统开始商业化应用，但随后遇到了"AI冬天"。
                
                1990年代：机器学习开始兴起，统计方法逐渐取代符号方法。
                
                2000年代：大数据和计算能力的提升推动了机器学习的快速发展。
                
                2010年代：深度学习革命开始，在图像识别、语音识别等领域取得突破。
                
                2020年代：大型语言模型如GPT系列的出现，标志着AI进入新的发展阶段。
                
                当前，人工智能正在各个领域发挥越来越重要的作用，从自动驾驶到医疗诊断，从金融分析到创意设计。
                """
                f.write(content)
                file_path = f.name
            
            print(f"✅ 创建示例文件: {file_path}")
            return file_path
            
        except Exception as e:
            print(f"❌ 文件创建失败: {str(e)}")
            return ""


def main():
    """
    主函数
    
    运行RAG应用演示
    """
    print("🚀 LangChain RAG应用演示")
    print("=" * 60)
    
    # 创建RAG演示实例
    rag_demo = RAGDemo()
    
    # 设置环境
    if not rag_demo.setup_environment():
        print("\n💡 提示：")
        print("1. 设置环境变量: export OPENAI_API_KEY='your-key'")
        print("2. 重新运行此脚本")
        return
    
    print("\n📚 第一部分：基础RAG演示")
    print("=" * 40)
    
    # 创建示例文档
    documents = rag_demo.create_sample_documents()
    
    # 分割文档
    split_docs = rag_demo.split_documents(documents)
    
    # 创建向量存储
    rag_demo.create_vectorstore(split_docs, "chroma")
    
    # 相似性搜索演示
    rag_demo.similarity_search_demo("什么是Python？")
    rag_demo.similarity_search_demo("深度学习的应用")
    
    print("\n🤖 第二部分：问答系统演示")
    print("=" * 40)
    
    # 创建问答链
    rag_demo.create_qa_chain()
    
    # 测试问题
    questions = [
        "Python有什么特点？",
        "机器学习和深度学习有什么区别？",
        "LangChain可以用来做什么？",
        "自然语言处理的主要任务有哪些？"
    ]
    
    for question in questions:
        rag_demo.ask_question(question)
    
    print("\n💬 第三部分：对话式RAG演示")
    print("=" * 40)
    
    # 创建对话式链
    rag_demo.create_conversational_chain()
    
    # 对话式问答
    conversation_questions = [
        "什么是机器学习？",
        "它和深度学习有什么关系？",
        "Python在这个领域有什么优势？"
    ]
    
    for question in conversation_questions:
        rag_demo.ask_question(question, use_conversational=True)
    
    print("\n📄 第四部分：外部文档加载演示")
    print("=" * 40)
    
    # 创建示例文件
    sample_file = rag_demo.create_sample_file()
    
    if sample_file:
        # 加载外部文档
        external_docs = rag_demo.load_external_document(sample_file)
        
        if external_docs:
            # 分割并添加到向量存储
            split_external = rag_demo.split_documents(external_docs)
            
            # 创建新的向量存储包含所有文档
            all_docs = split_docs + split_external
            rag_demo.create_vectorstore(all_docs, "faiss")
            
            # 重新创建问答链
            rag_demo.create_qa_chain()
            
            # 测试新问题
            rag_demo.ask_question("人工智能是什么时候开始发展的？")
            rag_demo.ask_question("图灵测试是什么？")
        
        # 清理临时文件
        try:
            os.unlink(sample_file)
            print(f"🗑️ 清理临时文件: {sample_file}")
        except:
            pass
    
    print("\n🎉 RAG应用演示完成！")
    print("\n📚 学习要点：")
    print("- RAG结合了检索和生成，提供更准确的答案")
    print("- 文档分割和向量化是RAG的关键步骤")
    print("- 相似性搜索帮助找到相关的文档片段")
    print("- 对话式RAG可以维护上下文进行多轮对话")
    print("- 可以动态加载新文档扩展知识库")


if __name__ == "__main__":
    main()