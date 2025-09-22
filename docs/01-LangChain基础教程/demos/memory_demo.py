#!/usr/bin/env python3
"""
LangChain 内存管理演示

展示如何使用LangChain的各种内存类型来管理对话历史
"""

import os
from typing import Dict, Any, List
from langchain.llms import OpenAI
from langchain.chat_models import ChatOpenAI
from langchain.prompts import PromptTemplate, ChatPromptTemplate, MessagesPlaceholder
from langchain.chains import ConversationChain, LLMChain
from langchain.memory import (
    ConversationBufferMemory,
    ConversationBufferWindowMemory,
    ConversationSummaryMemory,
    ConversationSummaryBufferMemory,
    ConversationTokenBufferMemory,
    ConversationKGMemory
)
from langchain.schema import BaseMessage, HumanMessage, AIMessage
from langchain.callbacks import get_openai_callback


class MemoryDemo:
    """
    内存管理演示类
    
    提供各种内存类型的使用示例和对比
    """
    
    def __init__(self):
        """
        初始化内存演示
        """
        self.llm = None
        self.chat_model = None
    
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
            self.llm = OpenAI(temperature=0.7)
            self.chat_model = ChatOpenAI(model_name="gpt-3.5-turbo", temperature=0.3)
            
            print("✅ 环境设置完成")
            return True
            
        except Exception as e:
            print(f"❌ 环境设置失败: {str(e)}")
            return False
    
    def buffer_memory_demo(self):
        """
        缓冲内存演示
        
        展示ConversationBufferMemory的使用
        """
        print("\n💾 缓冲内存演示")
        print("=" * 40)
        
        try:
            # 创建缓冲内存
            memory = ConversationBufferMemory()
            
            # 创建对话链
            conversation = ConversationChain(
                llm=self.llm,
                memory=memory,
                verbose=True
            )
            
            # 模拟多轮对话
            conversations = [
                "你好，我叫张三，是一名软件工程师。",
                "我正在学习LangChain，你能介绍一下它的主要功能吗？",
                "我刚才说我的职业是什么？",
                "LangChain中的内存管理有哪些类型？",
                "你还记得我的名字吗？"
            ]
            
            print("\n🗣️ 开始对话:")
            for i, user_input in enumerate(conversations, 1):
                print(f"\n--- 轮次 {i} ---")
                print(f"用户: {user_input}")
                
                response = conversation.predict(input=user_input)
                print(f"助手: {response.strip()}")
                
                # 显示当前内存内容
                print(f"\n📝 当前内存内容:")
                print(memory.buffer)
                print("-" * 50)
            
            # 显示内存统计
            print(f"\n📊 内存统计:")
            print(f"对话轮数: {len(conversations)}")
            print(f"内存大小: {len(memory.buffer)} 字符")
            
        except Exception as e:
            print(f"❌ 缓冲内存演示失败: {str(e)}")
    
    def window_memory_demo(self):
        """
        窗口内存演示
        
        展示ConversationBufferWindowMemory的使用
        """
        print("\n🪟 窗口内存演示")
        print("=" * 40)
        
        try:
            # 创建窗口内存（只保留最近3轮对话）
            memory = ConversationBufferWindowMemory(k=3)
            
            # 创建对话链
            conversation = ConversationChain(
                llm=self.llm,
                memory=memory,
                verbose=True
            )
            
            # 模拟长对话
            conversations = [
                "我叫李四，今年25岁。",
                "我喜欢编程和阅读。",
                "我最近在学习人工智能。",
                "你能推荐一些AI学习资源吗？",
                "我刚才说我的年龄是多少？",  # 这个信息可能已经被遗忘
                "我的兴趣爱好是什么？",
                "我正在学习什么领域？"
            ]
            
            print(f"\n🗣️ 开始对话 (窗口大小: {memory.k}):")
            for i, user_input in enumerate(conversations, 1):
                print(f"\n--- 轮次 {i} ---")
                print(f"用户: {user_input}")
                
                response = conversation.predict(input=user_input)
                print(f"助手: {response.strip()}")
                
                # 显示当前窗口内容
                print(f"\n🪟 当前窗口内容:")
                messages = memory.chat_memory.messages
                print(f"窗口中的消息数: {len(messages)}")
                for j, msg in enumerate(messages[-6:], 1):  # 显示最近6条消息
                    msg_type = "用户" if isinstance(msg, HumanMessage) else "助手"
                    print(f"  {j}. {msg_type}: {msg.content[:50]}...")
                print("-" * 50)
            
        except Exception as e:
            print(f"❌ 窗口内存演示失败: {str(e)}")
    
    def summary_memory_demo(self):
        """
        摘要内存演示
        
        展示ConversationSummaryMemory的使用
        """
        print("\n📄 摘要内存演示")
        print("=" * 40)
        
        try:
            # 创建摘要内存
            memory = ConversationSummaryMemory(llm=self.llm)
            
            # 创建对话链
            conversation = ConversationChain(
                llm=self.llm,
                memory=memory,
                verbose=True
            )
            
            # 模拟信息丰富的对话
            conversations = [
                "我是王五，是一名数据科学家，在北京工作。",
                "我有5年的机器学习经验，专长是自然语言处理。",
                "我目前在一家金融科技公司负责风控模型开发。",
                "我们公司最近在探索大语言模型在金融领域的应用。",
                "你能介绍一下LangChain在金融科技中的应用场景吗？",
                "我刚才提到我的专业背景是什么？"
            ]
            
            print("\n🗣️ 开始对话 (使用摘要内存):")
            for i, user_input in enumerate(conversations, 1):
                print(f"\n--- 轮次 {i} ---")
                print(f"用户: {user_input}")
                
                response = conversation.predict(input=user_input)
                print(f"助手: {response.strip()}")
                
                # 显示当前摘要
                print(f"\n📄 当前对话摘要:")
                print(memory.buffer)
                print("-" * 50)
            
        except Exception as e:
            print(f"❌ 摘要内存演示失败: {str(e)}")
    
    def summary_buffer_memory_demo(self):
        """
        摘要缓冲内存演示
        
        展示ConversationSummaryBufferMemory的使用
        """
        print("\n📄💾 摘要缓冲内存演示")
        print("=" * 40)
        
        try:
            # 创建摘要缓冲内存（最大token数为500）
            memory = ConversationSummaryBufferMemory(
                llm=self.llm,
                max_token_limit=500,
                return_messages=True
            )
            
            # 创建聊天提示模板
            prompt = ChatPromptTemplate.from_messages([
                ("system", "你是一个有用的AI助手。"),
                MessagesPlaceholder(variable_name="history"),
                ("human", "{input}")
            ])
            
            # 创建对话链
            conversation = LLMChain(
                llm=self.chat_model,
                prompt=prompt,
                memory=memory,
                verbose=True
            )
            
            # 模拟长对话
            conversations = [
                "我是赵六，是一名产品经理，负责AI产品的规划和设计。",
                "我们公司正在开发一个智能客服系统，需要集成多种AI能力。",
                "系统需要支持文本对话、语音识别、情感分析和知识问答。",
                "我们希望系统能够记住用户的历史对话，提供个性化服务。",
                "在技术选型上，我们考虑使用LangChain作为核心框架。",
                "你能分析一下LangChain在我们项目中的优势吗？",
                "我之前提到的系统需要哪些AI能力？",
                "关于个性化服务，你有什么建议？"
            ]
            
            print(f"\n🗣️ 开始对话 (摘要缓冲内存, max_tokens={memory.max_token_limit}):")
            
            with get_openai_callback() as cb:
                for i, user_input in enumerate(conversations, 1):
                    print(f"\n--- 轮次 {i} ---")
                    print(f"用户: {user_input}")
                    
                    response = conversation.predict(input=user_input)
                    print(f"助手: {response.strip()}")
                    
                    # 显示内存状态
                    print(f"\n📊 内存状态:")
                    print(f"消息数量: {len(memory.chat_memory.messages)}")
                    
                    # 检查是否有摘要
                    if hasattr(memory, 'moving_summary_buffer') and memory.moving_summary_buffer:
                        print(f"摘要内容: {memory.moving_summary_buffer}")
                    
                    print("-" * 50)
            
            print(f"\n💰 Token使用统计:")
            print(f"总Token数: {cb.total_tokens}")
            print(f"提示Token数: {cb.prompt_tokens}")
            print(f"完成Token数: {cb.completion_tokens}")
            print(f"总成本: ${cb.total_cost:.4f}")
            
        except Exception as e:
            print(f"❌ 摘要缓冲内存演示失败: {str(e)}")
    
    def token_buffer_memory_demo(self):
        """
        Token缓冲内存演示
        
        展示ConversationTokenBufferMemory的使用
        """
        print("\n🎯 Token缓冲内存演示")
        print("=" * 40)
        
        try:
            # 创建Token缓冲内存（最大token数为200）
            memory = ConversationTokenBufferMemory(
                llm=self.llm,
                max_token_limit=200,
                return_messages=True
            )
            
            # 创建对话链
            conversation = ConversationChain(
                llm=self.llm,
                memory=memory,
                verbose=True
            )
            
            # 模拟对话
            conversations = [
                "我正在研究大语言模型的应用。",
                "特别关注模型在代码生成方面的能力。",
                "我想了解如何优化模型的推理速度。",
                "同时也关心模型输出的准确性和可靠性。",
                "你能介绍一些模型优化的技术吗？",
                "我刚才提到我在研究什么？"
            ]
            
            print(f"\n🗣️ 开始对话 (Token缓冲内存, max_tokens={memory.max_token_limit}):")
            
            for i, user_input in enumerate(conversations, 1):
                print(f"\n--- 轮次 {i} ---")
                print(f"用户: {user_input}")
                
                # 显示当前token使用情况
                current_tokens = memory.llm.get_num_tokens(memory.buffer)
                print(f"当前内存Token数: {current_tokens}/{memory.max_token_limit}")
                
                response = conversation.predict(input=user_input)
                print(f"助手: {response.strip()}")
                
                # 显示更新后的token使用情况
                updated_tokens = memory.llm.get_num_tokens(memory.buffer)
                print(f"更新后Token数: {updated_tokens}/{memory.max_token_limit}")
                
                print("-" * 50)
            
        except Exception as e:
            print(f"❌ Token缓冲内存演示失败: {str(e)}")
    
    def memory_comparison_demo(self):
        """
        内存类型对比演示
        
        对比不同内存类型的特点和适用场景
        """
        print("\n⚖️ 内存类型对比演示")
        print("=" * 40)
        
        try:
            # 创建不同类型的内存
            memories = {
                "缓冲内存": ConversationBufferMemory(),
                "窗口内存(k=2)": ConversationBufferWindowMemory(k=2),
                "摘要内存": ConversationSummaryMemory(llm=self.llm),
                "Token缓冲内存(100)": ConversationTokenBufferMemory(
                    llm=self.llm, max_token_limit=100
                )
            }
            
            # 测试对话
            test_conversations = [
                ("用户", "我叫小明，是一名学生。"),
                ("助手", "你好小明！很高兴认识你。你在学习什么专业呢？"),
                ("用户", "我学习计算机科学，特别喜欢人工智能。"),
                ("助手", "计算机科学是个很有前景的专业！AI确实很有趣。"),
                ("用户", "我想了解LangChain的应用。"),
                ("助手", "LangChain是一个很棒的框架，可以帮助构建AI应用。")
            ]
            
            # 为每种内存类型添加对话历史
            for memory_name, memory in memories.items():
                print(f"\n📝 {memory_name}:")
                
                for speaker, message in test_conversations:
                    if speaker == "用户":
                        memory.chat_memory.add_user_message(message)
                    else:
                        memory.chat_memory.add_ai_message(message)
                
                # 显示内存内容
                try:
                    if hasattr(memory, 'buffer'):
                        content = memory.buffer
                        print(f"内容: {content[:200]}..." if len(content) > 200 else f"内容: {content}")
                    elif hasattr(memory, 'chat_memory'):
                        messages = memory.chat_memory.messages
                        print(f"消息数: {len(messages)}")
                        for msg in messages[-2:]:  # 显示最后2条消息
                            msg_type = "用户" if isinstance(msg, HumanMessage) else "助手"
                            print(f"  {msg_type}: {msg.content[:50]}...")
                    
                    # 显示内存大小（如果适用）
                    if hasattr(memory, 'max_token_limit'):
                        current_tokens = memory.llm.get_num_tokens(memory.buffer)
                        print(f"Token使用: {current_tokens}/{memory.max_token_limit}")
                    elif hasattr(memory, 'k'):
                        print(f"窗口大小: {memory.k}")
                        
                except Exception as e:
                    print(f"获取内存信息失败: {str(e)}")
                
                print("-" * 30)
            
            # 总结对比
            print("\n📊 内存类型特点对比:")
            print("\n1. 缓冲内存 (ConversationBufferMemory):")
            print("   ✅ 保留完整对话历史")
            print("   ❌ 内存使用量随对话增长")
            print("   🎯 适用: 短对话或内存充足场景")
            
            print("\n2. 窗口内存 (ConversationBufferWindowMemory):")
            print("   ✅ 固定内存使用量")
            print("   ❌ 可能丢失早期重要信息")
            print("   🎯 适用: 长对话但只需要近期上下文")
            
            print("\n3. 摘要内存 (ConversationSummaryMemory):")
            print("   ✅ 保留关键信息，节省空间")
            print("   ❌ 摘要可能丢失细节")
            print("   🎯 适用: 长对话且需要保留历史信息")
            
            print("\n4. Token缓冲内存 (ConversationTokenBufferMemory):")
            print("   ✅ 精确控制token使用量")
            print("   ❌ 需要了解token计算")
            print("   🎯 适用: 对成本敏感的应用")
            
        except Exception as e:
            print(f"❌ 内存对比演示失败: {str(e)}")
    
    def custom_memory_demo(self):
        """
        自定义内存演示
        
        展示如何创建和使用自定义内存类型
        """
        print("\n🛠️ 自定义内存演示")
        print("=" * 40)
        
        try:
            from langchain.memory.chat_memory import BaseChatMemory
            from langchain.schema import BaseMessage
            
            class SelectiveMemory(BaseChatMemory):
                """
                选择性内存类
                
                只保存包含特定关键词的消息
                """
                
                def __init__(self, keywords: List[str], **kwargs):
                    super().__init__(**kwargs)
                    self.keywords = [kw.lower() for kw in keywords]
                    self.selected_messages = []
                
                def save_context(self, inputs: Dict[str, Any], outputs: Dict[str, str]) -> None:
                    """保存上下文，只保留包含关键词的消息"""
                    input_str = inputs.get(self.input_key, "")
                    output_str = outputs.get(self.output_key, "")
                    
                    # 检查输入是否包含关键词
                    if any(keyword in input_str.lower() for keyword in self.keywords):
                        self.chat_memory.add_user_message(input_str)
                        self.chat_memory.add_ai_message(output_str)
                        self.selected_messages.append(("用户", input_str))
                        self.selected_messages.append(("助手", output_str))
                
                @property
                def buffer(self) -> str:
                    """返回选择性保存的消息"""
                    if not self.selected_messages:
                        return ""
                    
                    messages = []
                    for speaker, message in self.selected_messages:
                        messages.append(f"{speaker}: {message}")
                    
                    return "\n".join(messages)
                
                def clear(self) -> None:
                    """清空内存"""
                    super().clear()
                    self.selected_messages = []
            
            # 创建选择性内存（只保存包含"AI"、"技术"、"学习"的消息）
            selective_memory = SelectiveMemory(
                keywords=["AI", "技术", "学习", "编程"]
            )
            
            # 创建对话链
            conversation = ConversationChain(
                llm=self.llm,
                memory=selective_memory,
                verbose=True
            )
            
            # 测试对话
            conversations = [
                "今天天气真好。",  # 不包含关键词
                "我正在学习AI技术。",  # 包含关键词
                "午饭吃了什么？",  # 不包含关键词
                "编程是我的兴趣。",  # 包含关键词
                "你能介绍一下机器学习吗？",  # 包含关键词
                "我刚才说了什么关于学习的内容？"  # 测试记忆
            ]
            
            print(f"\n🗣️ 开始对话 (选择性内存, 关键词: {selective_memory.keywords}):")
            
            for i, user_input in enumerate(conversations, 1):
                print(f"\n--- 轮次 {i} ---")
                print(f"用户: {user_input}")
                
                # 检查是否包含关键词
                contains_keyword = any(kw in user_input.lower() for kw in selective_memory.keywords)
                print(f"包含关键词: {'是' if contains_keyword else '否'}")
                
                response = conversation.predict(input=user_input)
                print(f"助手: {response.strip()}")
                
                # 显示选择性内存内容
                print(f"\n🧠 选择性内存内容:")
                if selective_memory.selected_messages:
                    for speaker, message in selective_memory.selected_messages[-4:]:  # 显示最近4条
                        print(f"  {speaker}: {message[:50]}...")
                else:
                    print("  (暂无保存的消息)")
                
                print("-" * 50)
            
        except Exception as e:
            print(f"❌ 自定义内存演示失败: {str(e)}")


def main():
    """
    主函数
    
    运行内存管理演示
    """
    print("🧠 LangChain 内存管理演示")
    print("=" * 60)
    
    # 创建内存演示实例
    memory_demo = MemoryDemo()
    
    # 设置环境
    if not memory_demo.setup_environment():
        print("\n💡 提示：")
        print("1. 设置环境变量: export OPENAI_API_KEY='your-key'")
        print("2. 重新运行此脚本")
        return
    
    # 运行各种内存演示
    memory_demo.buffer_memory_demo()
    memory_demo.window_memory_demo()
    memory_demo.summary_memory_demo()
    memory_demo.summary_buffer_memory_demo()
    memory_demo.token_buffer_memory_demo()
    memory_demo.memory_comparison_demo()
    memory_demo.custom_memory_demo()
    
    print("\n🎉 内存管理演示完成！")
    print("\n📚 学习要点：")
    print("- 缓冲内存保留完整历史，适合短对话")
    print("- 窗口内存限制消息数量，适合长对话")
    print("- 摘要内存压缩历史信息，节省空间")
    print("- Token缓冲内存精确控制成本")
    print("- 可以根据需求创建自定义内存类型")
    print("- 选择合适的内存类型对应用性能很重要")


if __name__ == "__main__":
    main()