# 1.2 第一个LangChain程序

## 🎯 学习目标

通过本章学习，您将：
- 编写并运行第一个LangChain程序
- 理解LangChain的基本工作流程
- 掌握基础的LLM调用方法
- 学会处理简单的文本生成任务

## 🚀 Hello World 示例

### 1. 最简单的LangChain程序

创建文件 `hello_world.py`：

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件名: hello_world.py
描述: 第一个LangChain程序 - Hello World
作者: AI Assistant
创建时间: 2024
"""

import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage

def setup_environment():
    """
    设置环境变量
    """
    load_dotenv()
    
    # 检查API密钥
    if not os.getenv('OPENAI_API_KEY'):
        print("❌ 请在.env文件中设置OPENAI_API_KEY")
        return False
    
    print("✅ 环境配置成功")
    return True

def create_llm():
    """
    创建LLM实例
    
    Returns:
        ChatOpenAI: OpenAI聊天模型实例
    """
    llm = ChatOpenAI(
        model="gpt-3.5-turbo",  # 使用GPT-3.5模型
        temperature=0.7,        # 设置创造性参数
        max_tokens=100         # 限制输出长度
    )
    
    print("🤖 LLM模型创建成功")
    return llm

def simple_chat_example(llm):
    """
    简单聊天示例
    
    Args:
        llm: LLM模型实例
    """
    print("\n=== 简单聊天示例 ===")
    
    # 创建消息
    message = HumanMessage(content="你好！请用中文介绍一下LangChain。")
    
    # 调用LLM
    response = llm.invoke([message])
    
    print(f"🧑 用户: {message.content}")
    print(f"🤖 AI: {response.content}")

def batch_processing_example(llm):
    """
    批量处理示例
    
    Args:
        llm: LLM模型实例
    """
    print("\n=== 批量处理示例 ===")
    
    # 准备多个问题
    questions = [
        "什么是人工智能？",
        "Python有什么优势？",
        "如何学习编程？"
    ]
    
    # 转换为消息格式
    messages_batch = [[HumanMessage(content=q)] for q in questions]
    
    # 批量调用
    responses = llm.batch(messages_batch)
    
    # 显示结果
    for i, (question, response) in enumerate(zip(questions, responses), 1):
        print(f"\n问题{i}: {question}")
        print(f"回答{i}: {response.content[:100]}...")

def streaming_example(llm):
    """
    流式输出示例
    
    Args:
        llm: LLM模型实例
    """
    print("\n=== 流式输出示例 ===")
    
    message = HumanMessage(content="请写一首关于春天的短诗。")
    
    print("🧑 用户: 请写一首关于春天的短诗。")
    print("🤖 AI: ", end="", flush=True)
    
    # 流式调用
    for chunk in llm.stream([message]):
        print(chunk.content, end="", flush=True)
    
    print()  # 换行

def main():
    """
    主函数
    """
    print("🌟 欢迎使用LangChain Hello World程序！\n")
    
    # 1. 设置环境
    if not setup_environment():
        return
    
    try:
        # 2. 创建LLM
        llm = create_llm()
        
        # 3. 运行示例
        simple_chat_example(llm)
        batch_processing_example(llm)
        streaming_example(llm)
        
        print("\n🎉 所有示例运行完成！")
        
    except Exception as e:
        print(f"❌ 程序运行出错: {e}")
        print("💡 请检查API密钥配置和网络连接")

if __name__ == "__main__":
    main()
```

### 2. 运行程序

```bash
# 确保虚拟环境已激活
source langchain_env/bin/activate

# 运行程序
python hello_world.py
```

预期输出：
```
🌟 欢迎使用LangChain Hello World程序！

✅ 环境配置成功
🤖 LLM模型创建成功

=== 简单聊天示例 ===
🧑 用户: 你好！请用中文介绍一下LangChain。
🤖 AI: LangChain是一个用于构建基于大语言模型应用的框架...

=== 批量处理示例 ===

问题1: 什么是人工智能？
回答1: 人工智能（AI）是计算机科学的一个分支...

问题2: Python有什么优势？
回答2: Python是一种高级编程语言，具有以下优势...

问题3: 如何学习编程？
回答3: 学习编程是一个循序渐进的过程...

=== 流式输出示例 ===
🧑 用户: 请写一首关于春天的短诗。
🤖 AI: 春风轻拂绿柳梢，
花开满园香气飘。
燕子归来筑新巢，
万物复苏春意闹。

🎉 所有示例运行完成！
```

## 🔧 不同LLM提供商示例

### 1. 使用Anthropic Claude

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件名: claude_example.py
描述: 使用Anthropic Claude的示例
作者: AI Assistant
创建时间: 2024
"""

import os
from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage

def claude_example():
    """
    Claude使用示例
    """
    load_dotenv()
    
    # 检查API密钥
    if not os.getenv('ANTHROPIC_API_KEY'):
        print("❌ 请在.env文件中设置ANTHROPIC_API_KEY")
        return
    
    # 创建Claude模型
    llm = ChatAnthropic(
        model="claude-3-sonnet-20240229",
        temperature=0.7,
        max_tokens=200
    )
    
    # 发送消息
    message = HumanMessage(content="请解释什么是LangChain，并给出一个简单的使用场景。")
    response = llm.invoke([message])
    
    print("🤖 Claude回答:")
    print(response.content)

if __name__ == "__main__":
    claude_example()
```

### 2. 使用本地模型（Ollama）

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件名: local_model_example.py
描述: 使用本地模型的示例
作者: AI Assistant
创建时间: 2024
"""

from langchain_community.llms import Ollama
from langchain_core.messages import HumanMessage

def local_model_example():
    """
    本地模型使用示例
    注意：需要先安装并运行Ollama
    """
    try:
        # 创建本地模型实例
        llm = Ollama(
            model="llama2",  # 或其他已安装的模型
            temperature=0.7
        )
        
        # 简单调用
        response = llm.invoke("请用中文介绍一下LangChain的主要特点。")
        
        print("🤖 本地模型回答:")
        print(response)
        
    except Exception as e:
        print(f"❌ 本地模型调用失败: {e}")
        print("💡 请确保Ollama已安装并运行")

if __name__ == "__main__":
    local_model_example()
```

## 📊 代码解析

### 1. 核心组件说明

```python
# 1. LLM模型创建
llm = ChatOpenAI(
    model="gpt-3.5-turbo",  # 指定模型
    temperature=0.7,        # 控制随机性
    max_tokens=100         # 限制输出长度
)

# 2. 消息创建
message = HumanMessage(content="你的问题")

# 3. 模型调用
response = llm.invoke([message])
```

### 2. 调用方式对比

| 调用方式 | 方法 | 适用场景 | 特点 |
|---------|------|----------|------|
| 单次调用 | `invoke()` | 简单问答 | 等待完整响应 |
| 批量调用 | `batch()` | 多个问题 | 并行处理，提高效率 |
| 流式调用 | `stream()` | 实时交互 | 逐步返回，用户体验好 |

### 3. 参数说明

```python
class LLMParameters:
    """
    LLM参数说明类
    """
    
    def __init__(self):
        # 模型参数
        self.model = "gpt-3.5-turbo"     # 模型名称
        self.temperature = 0.7           # 创造性 (0-1)
        self.max_tokens = 100           # 最大输出长度
        self.top_p = 1.0               # 核采样参数
        self.frequency_penalty = 0.0    # 频率惩罚
        self.presence_penalty = 0.0     # 存在惩罚
    
    def explain_parameters(self):
        """
        解释各参数的作用
        """
        explanations = {
            "temperature": "控制输出的随机性，0=确定性，1=最大随机性",
            "max_tokens": "限制输出的最大token数量",
            "top_p": "核采样，控制候选词的范围",
            "frequency_penalty": "降低重复词汇的概率",
            "presence_penalty": "鼓励谈论新话题"
        }
        
        for param, explanation in explanations.items():
            print(f"{param}: {explanation}")
```

## 🛠️ 实践练习

### 练习1：修改参数实验

尝试修改以下参数，观察输出变化：

```python
# 练习：创建不同配置的LLM
def parameter_experiment():
    """
    参数实验函数
    """
    configs = [
        {"temperature": 0.1, "name": "保守型"},
        {"temperature": 0.7, "name": "平衡型"},
        {"temperature": 1.0, "name": "创造型"}
    ]
    
    question = "请写一个关于AI的创意故事开头。"
    
    for config in configs:
        print(f"\n=== {config['name']}配置 ===")
        llm = ChatOpenAI(
            model="gpt-3.5-turbo",
            temperature=config['temperature']
        )
        
        response = llm.invoke([HumanMessage(content=question)])
        print(f"回答: {response.content}")
```

### 练习2：错误处理

```python
def error_handling_example():
    """
    错误处理示例
    """
    try:
        # 故意使用错误的API密钥
        llm = ChatOpenAI(
            model="gpt-3.5-turbo",
            openai_api_key="invalid_key"
        )
        
        response = llm.invoke([HumanMessage(content="测试")])
        print(response.content)
        
    except Exception as e:
        print(f"❌ 捕获到错误: {type(e).__name__}")
        print(f"错误信息: {e}")
        print("💡 请检查API密钥是否正确")
```

### 练习3：自定义聊天机器人

```python
def simple_chatbot():
    """
    简单聊天机器人
    """
    load_dotenv()
    llm = ChatOpenAI(model="gpt-3.5-turbo", temperature=0.7)
    
    print("🤖 简单聊天机器人启动！输入'quit'退出。\n")
    
    while True:
        user_input = input("🧑 您: ")
        
        if user_input.lower() in ['quit', 'exit', '退出']:
            print("👋 再见！")
            break
        
        try:
            response = llm.invoke([HumanMessage(content=user_input)])
            print(f"🤖 AI: {response.content}\n")
        except Exception as e:
            print(f"❌ 出错了: {e}\n")
```

## 🔍 常见问题

### 1. API密钥错误

**问题**: `AuthenticationError: Incorrect API key`

**解决方案**:
- 检查`.env`文件中的API密钥是否正确
- 确认API密钥有足够的权限
- 验证账户余额是否充足

### 2. 网络连接问题

**问题**: `ConnectionError` 或超时

**解决方案**:
```python
# 设置代理（如果需要）
import os
os.environ['HTTP_PROXY'] = 'http://your-proxy:port'
os.environ['HTTPS_PROXY'] = 'http://your-proxy:port'

# 或者在LLM初始化时设置
llm = ChatOpenAI(
    model="gpt-3.5-turbo",
    request_timeout=60,  # 增加超时时间
    max_retries=3       # 设置重试次数
)
```

### 3. 模型不存在

**问题**: `InvalidRequestError: The model 'xxx' does not exist`

**解决方案**:
- 检查模型名称是否正确
- 确认账户是否有权限访问该模型
- 使用`gpt-3.5-turbo`作为默认选择

## ✅ 检查清单

完成本章学习后，您应该能够：

- [ ] 成功运行Hello World程序
- [ ] 理解LLM的基本调用方式
- [ ] 掌握不同的调用模式（单次、批量、流式）
- [ ] 了解主要参数的作用
- [ ] 处理基本的错误情况
- [ ] 创建简单的聊天应用

## 🚀 下一步

现在您已经成功运行了第一个LangChain程序！接下来可以：

1. [学习LangChain核心概念](./03-核心概念.md)
2. [深入了解LLM集成](./04-LLM集成.md)
3. 尝试修改示例代码，实验不同的参数

---

**恭喜！您已经迈出了LangChain学习的第一步。继续保持这种动手实践的学习方式！**