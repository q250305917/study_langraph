#!/usr/bin/env python3
"""
LangChain Hello World 演示

这是一个简单的LangChain入门示例，展示如何使用不同的LLM提供商
"""

import os
from langchain.llms import OpenAI
from langchain.chat_models import ChatOpenAI
from langchain.schema import HumanMessage


def setup_environment():
    """
    设置环境变量
    
    请在运行前设置你的API密钥
    """
    # 检查环境变量
    if not os.getenv("OPENAI_API_KEY"):
        print("⚠️  请设置 OPENAI_API_KEY 环境变量")
        print("   export OPENAI_API_KEY='your-api-key-here'")
        return False
    return True


def basic_llm_example():
    """
    基础LLM示例
    
    使用OpenAI的文本生成模型
    """
    print("🤖 基础LLM示例")
    print("=" * 30)
    
    try:
        # 创建LLM实例
        llm = OpenAI(
            temperature=0.7,  # 控制输出的随机性
            max_tokens=100    # 限制输出长度
        )
        
        # 发送提示
        prompt = "什么是LangChain？请用一句话简单介绍。"
        print(f"提示: {prompt}")
        
        # 获取响应
        response = llm(prompt)
        print(f"响应: {response.strip()}")
        
    except Exception as e:
        print(f"❌ 错误: {str(e)}")
        print("请检查你的API密钥是否正确设置")


def chat_model_example():
    """
    聊天模型示例
    
    使用OpenAI的聊天模型
    """
    print("\n💬 聊天模型示例")
    print("=" * 30)
    
    try:
        # 创建聊天模型实例
        chat = ChatOpenAI(
            model_name="gpt-3.5-turbo",
            temperature=0.3
        )
        
        # 创建消息
        message = HumanMessage(content="请解释一下什么是人工智能代理（AI Agent）？")
        print(f"消息: {message.content}")
        
        # 获取响应
        response = chat([message])
        print(f"响应: {response.content}")
        
    except Exception as e:
        print(f"❌ 错误: {str(e)}")
        print("请检查你的API密钥是否正确设置")


def multiple_interactions_example():
    """
    多轮对话示例
    
    展示如何进行多轮对话
    """
    print("\n🔄 多轮对话示例")
    print("=" * 30)
    
    try:
        chat = ChatOpenAI(
            model_name="gpt-3.5-turbo",
            temperature=0.5
        )
        
        # 对话历史
        conversation = [
            HumanMessage(content="你好，我想学习Python编程"),
        ]
        
        # 第一轮对话
        print(f"用户: {conversation[0].content}")
        response1 = chat(conversation)
        print(f"AI: {response1.content}")
        
        # 添加AI响应到对话历史
        conversation.append(response1)
        
        # 第二轮对话
        conversation.append(HumanMessage(content="我应该从哪里开始？"))
        print(f"\n用户: {conversation[-1].content}")
        response2 = chat(conversation)
        print(f"AI: {response2.content}")
        
    except Exception as e:
        print(f"❌ 错误: {str(e)}")
        print("请检查你的API密钥是否正确设置")


def error_handling_example():
    """
    错误处理示例
    
    展示如何处理常见错误
    """
    print("\n🛠️ 错误处理示例")
    print("=" * 30)
    
    try:
        # 故意使用错误的配置来演示错误处理
        llm = OpenAI(
            temperature=0.7,
            max_tokens=10,  # 设置很小的token限制
            request_timeout=5  # 设置较短的超时时间
        )
        
        prompt = "请详细解释机器学习的基本概念，包括监督学习、无监督学习和强化学习的区别。"
        print(f"提示: {prompt}")
        
        response = llm(prompt)
        print(f"响应: {response.strip()}")
        print("⚠️  注意：由于token限制，响应可能被截断")
        
    except Exception as e:
        print(f"❌ 捕获到错误: {str(e)}")
        print("这是一个演示错误处理的例子")


def main():
    """
    主函数
    
    运行所有示例
    """
    print("🚀 LangChain Hello World 演示")
    print("=" * 50)
    
    # 检查环境设置
    if not setup_environment():
        print("\n💡 提示：")
        print("1. 注册OpenAI账户并获取API密钥")
        print("2. 设置环境变量: export OPENAI_API_KEY='your-key'")
        print("3. 重新运行此脚本")
        return
    
    print("✅ 环境检查通过")
    
    # 运行示例
    basic_llm_example()
    chat_model_example()
    multiple_interactions_example()
    error_handling_example()
    
    print("\n🎉 演示完成！")
    print("\n📚 下一步：")
    print("- 尝试修改temperature参数，观察输出变化")
    print("- 尝试不同的提示词")
    print("- 查看LangChain官方文档了解更多功能")


if __name__ == "__main__":
    main()