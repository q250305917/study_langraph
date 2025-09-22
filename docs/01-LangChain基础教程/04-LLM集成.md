# 1.4 LLM集成

## 🎯 学习目标

通过本章学习，您将：
- 掌握不同LLM提供商的集成方法
- 了解各种模型的特点和适用场景
- 学会配置和优化模型参数
- 实现模型切换和负载均衡

## 🌐 主流LLM提供商

### 1. OpenAI集成

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件名: openai_integration.py
描述: OpenAI模型集成示例
作者: AI Assistant
创建时间: 2024
"""

import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI, OpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate

class OpenAIIntegration:
    """
    OpenAI集成演示类
    """
    
    def __init__(self):
        """
        初始化OpenAI配置
        """
        load_dotenv()
        
        # 检查API密钥
        if not os.getenv('OPENAI_API_KEY'):
            raise ValueError("请设置OPENAI_API_KEY环境变量")
    
    def chat_models_comparison(self):
        """
        不同Chat模型对比
        """
        print("=== OpenAI Chat模型对比 ===")
        
        # 不同模型配置
        models = {
            "GPT-3.5 Turbo": ChatOpenAI(
                model="gpt-3.5-turbo",
                temperature=0.7,
                max_tokens=150
            ),
            "GPT-4": ChatOpenAI(
                model="gpt-4",
                temperature=0.7,
                max_tokens=150
            ),
            "GPT-4 Turbo": ChatOpenAI(
                model="gpt-4-turbo-preview",
                temperature=0.7,
                max_tokens=150
            )
        }
        
        # 测试问题
        question = "请解释什么是递归，并给出一个Python例子。"
        messages = [HumanMessage(content=question)]
        
        print(f"❓ 测试问题: {question}\n")
        
        for model_name, model in models.items():
            try:
                print(f"🤖 {model_name}:")
                response = model.invoke(messages)
                print(f"   {response.content[:200]}...\n")
            except Exception as e:
                print(f"   ❌ 错误: {e}\n")
    
    def parameter_tuning_examples(self):
        """
        参数调优示例
        """
        print("=== 参数调优示例 ===")
        
        # 不同temperature设置
        temperatures = [0.1, 0.5, 0.9]
        prompt = "写一个关于未来城市的创意描述。"
        
        for temp in temperatures:
            print(f"\n🌡️ Temperature = {temp}:")
            
            model = ChatOpenAI(
                model="gpt-3.5-turbo",
                temperature=temp,
                max_tokens=100
            )
            
            response = model.invoke([HumanMessage(content=prompt)])
            print(f"   {response.content}")
    
    def advanced_configuration(self):
        """
        高级配置示例
        """
        print("\n=== 高级配置示例 ===")
        
        # 详细配置
        model = ChatOpenAI(
            model="gpt-3.5-turbo",
            temperature=0.7,
            max_tokens=200,
            top_p=0.9,                    # 核采样
            frequency_penalty=0.1,        # 频率惩罚
            presence_penalty=0.1,         # 存在惩罚
            request_timeout=30,           # 请求超时
            max_retries=3,               # 最大重试次数
            streaming=False,             # 是否流式输出
            model_kwargs={
                "stop": ["\n\n"],         # 停止词
                "logit_bias": {"50256": -100}  # 词汇偏置
            }
        )
        
        prompt = "请写一个关于AI伦理的段落，不要使用换行。"
        response = model.invoke([HumanMessage(content=prompt)])
        
        print(f"📝 提示: {prompt}")
        print(f"🤖 回答: {response.content}")
    
    def function_calling_example(self):
        """
        函数调用示例
        """
        print("\n=== 函数调用示例 ===")
        
        # 定义函数
        functions = [
            {
                "name": "get_weather",
                "description": "获取指定城市的天气信息",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "city": {
                            "type": "string",
                            "description": "城市名称"
                        },
                        "unit": {
                            "type": "string",
                            "enum": ["celsius", "fahrenheit"],
                            "description": "温度单位"
                        }
                    },
                    "required": ["city"]
                }
            }
        ]
        
        # 创建支持函数调用的模型
        model = ChatOpenAI(
            model="gpt-3.5-turbo",
            temperature=0
        ).bind(functions=functions)
        
        # 测试函数调用
        response = model.invoke([
            HumanMessage(content="北京今天的天气怎么样？")
        ])
        
        print(f"🤖 模型响应: {response}")
        
        # 检查是否有函数调用
        if hasattr(response, 'additional_kwargs') and 'function_call' in response.additional_kwargs:
            function_call = response.additional_kwargs['function_call']
            print(f"📞 函数调用: {function_call}")
```

### 2. Anthropic Claude集成

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件名: anthropic_integration.py
描述: Anthropic Claude集成示例
作者: AI Assistant
创建时间: 2024
"""

import os
from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage

class AnthropicIntegration:
    """
    Anthropic集成演示类
    """
    
    def __init__(self):
        """
        初始化Anthropic配置
        """
        load_dotenv()
        
        # 检查API密钥
        if not os.getenv('ANTHROPIC_API_KEY'):
            print("⚠️ 未设置ANTHROPIC_API_KEY，将跳过Claude示例")
            self.available = False
        else:
            self.available = True
    
    def claude_models_comparison(self):
        """
        不同Claude模型对比
        """
        if not self.available:
            print("❌ Claude API不可用")
            return
        
        print("=== Claude模型对比 ===")
        
        # 不同Claude模型
        models = {
            "Claude-3 Haiku": ChatAnthropic(
                model="claude-3-haiku-20240307",
                temperature=0.7,
                max_tokens=200
            ),
            "Claude-3 Sonnet": ChatAnthropic(
                model="claude-3-sonnet-20240229",
                temperature=0.7,
                max_tokens=200
            ),
            "Claude-3 Opus": ChatAnthropic(
                model="claude-3-opus-20240229",
                temperature=0.7,
                max_tokens=200
            )
        }
        
        question = "请分析一下量子计算的发展前景。"
        
        print(f"❓ 测试问题: {question}\n")
        
        for model_name, model in models.items():
            try:
                print(f"🤖 {model_name}:")
                response = model.invoke([HumanMessage(content=question)])
                print(f"   {response.content[:150]}...\n")
            except Exception as e:
                print(f"   ❌ 错误: {e}\n")
    
    def claude_specific_features(self):
        """
        Claude特有功能示例
        """
        if not self.available:
            return
        
        print("=== Claude特有功能 ===")
        
        # Claude擅长长文本分析
        model = ChatAnthropic(
            model="claude-3-sonnet-20240229",
            temperature=0.3,
            max_tokens=500
        )
        
        # 长文本分析示例
        long_text = """
        人工智能技术的快速发展正在改变我们的世界。从自然语言处理到计算机视觉，
        从机器学习到深度学习，AI技术在各个领域都展现出了巨大的潜力。
        然而，随着AI技术的普及，我们也面临着诸多挑战，包括数据隐私、
        算法偏见、就业影响等问题。如何在推动技术发展的同时，
        确保AI技术的安全、公平和可持续发展，是我们需要深入思考的问题。
        """
        
        messages = [
            SystemMessage(content="你是一个专业的技术分析师，擅长深度分析和批判性思维。"),
            HumanMessage(content=f"请深入分析以下文本，提供你的见解：\n\n{long_text}")
        ]
        
        response = model.invoke(messages)
        print(f"📊 Claude分析: {response.content}")
```

### 3. 本地模型集成（Ollama）

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件名: local_model_integration.py
描述: 本地模型集成示例
作者: AI Assistant
创建时间: 2024
"""

from langchain_community.llms import Ollama
from langchain_community.chat_models import ChatOllama
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate
import requests

class LocalModelIntegration:
    """
    本地模型集成演示类
    """
    
    def __init__(self):
        """
        初始化本地模型配置
        """
        self.ollama_available = self.check_ollama_availability()
    
    def check_ollama_availability(self):
        """
        检查Ollama是否可用
        
        Returns:
            bool: Ollama是否可用
        """
        try:
            response = requests.get("http://localhost:11434/api/tags", timeout=5)
            return response.status_code == 200
        except:
            return False
    
    def list_available_models(self):
        """
        列出可用的本地模型
        """
        if not self.ollama_available:
            print("❌ Ollama不可用，请确保已安装并运行Ollama")
            return []
        
        try:
            response = requests.get("http://localhost:11434/api/tags")
            models = response.json().get('models', [])
            
            print("📋 可用的本地模型:")
            for model in models:
                print(f"  - {model['name']} (大小: {model.get('size', 'Unknown')})")
            
            return [model['name'] for model in models]
        except Exception as e:
            print(f"❌ 获取模型列表失败: {e}")
            return []
    
    def local_model_examples(self):
        """
        本地模型使用示例
        """
        if not self.ollama_available:
            print("❌ Ollama不可用")
            return
        
        print("=== 本地模型示例 ===")
        
        # 常见的本地模型
        models_to_try = [
            "llama2",
            "llama2:7b",
            "codellama",
            "mistral",
            "qwen:7b"
        ]
        
        question = "请用中文解释什么是机器学习。"
        
        for model_name in models_to_try:
            try:
                print(f"\n🤖 测试模型: {model_name}")
                
                # 创建模型实例
                llm = Ollama(
                    model=model_name,
                    temperature=0.7,
                    num_predict=200  # 限制输出长度
                )
                
                # 调用模型
                response = llm.invoke(question)
                print(f"   回答: {response[:150]}...")
                
            except Exception as e:
                print(f"   ❌ 模型 {model_name} 不可用: {e}")
    
    def chat_model_example(self):
        """
        聊天模型示例
        """
        if not self.ollama_available:
            return
        
        print("\n=== 本地聊天模型示例 ===")
        
        try:
            # 创建聊天模型
            chat_model = ChatOllama(
                model="llama2",
                temperature=0.7
            )
            
            # 创建对话
            messages = [
                SystemMessage(content="你是一个有用的AI助手，请用中文回答问题。"),
                HumanMessage(content="请介绍一下Python编程语言的特点。")
            ]
            
            response = chat_model.invoke(messages)
            print(f"🤖 回答: {response.content}")
            
        except Exception as e:
            print(f"❌ 聊天模型调用失败: {e}")
    
    def performance_comparison(self):
        """
        性能对比
        """
        if not self.ollama_available:
            return
        
        print("\n=== 本地模型性能对比 ===")
        
        import time
        
        models = ["llama2:7b", "mistral"]
        question = "什么是深度学习？"
        
        for model_name in models:
            try:
                print(f"\n⏱️ 测试 {model_name} 性能:")
                
                llm = Ollama(
                    model=model_name,
                    temperature=0.5,
                    num_predict=100
                )
                
                # 测量响应时间
                start_time = time.time()
                response = llm.invoke(question)
                end_time = time.time()
                
                response_time = end_time - start_time
                
                print(f"   响应时间: {response_time:.2f}秒")
                print(f"   回答长度: {len(response)}字符")
                print(f"   回答: {response[:100]}...")
                
            except Exception as e:
                print(f"   ❌ 测试失败: {e}")
```

### 4. 其他提供商集成

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件名: other_providers.py
描述: 其他LLM提供商集成示例
作者: AI Assistant
创建时间: 2024
"""

import os
from dotenv import load_dotenv

# Google PaLM
try:
    from langchain_google_genai import ChatGoogleGenerativeAI
    GOOGLE_AVAILABLE = True
except ImportError:
    GOOGLE_AVAILABLE = False
    print("⚠️ Google GenerativeAI包未安装")

# Cohere
try:
    from langchain_cohere import ChatCohere
    COHERE_AVAILABLE = True
except ImportError:
    COHERE_AVAILABLE = False
    print("⚠️ Cohere包未安装")

# Hugging Face
try:
    from langchain_huggingface import HuggingFacePipeline
    HUGGINGFACE_AVAILABLE = True
except ImportError:
    HUGGINGFACE_AVAILABLE = False
    print("⚠️ HuggingFace包未安装")

class OtherProvidersIntegration:
    """
    其他提供商集成演示类
    """
    
    def __init__(self):
        """
        初始化配置
        """
        load_dotenv()
    
    def google_gemini_example(self):
        """
        Google Gemini示例
        """
        if not GOOGLE_AVAILABLE or not os.getenv('GOOGLE_API_KEY'):
            print("❌ Google Gemini不可用")
            return
        
        print("=== Google Gemini示例 ===")
        
        try:
            # 创建Gemini模型
            model = ChatGoogleGenerativeAI(
                model="gemini-pro",
                temperature=0.7,
                max_tokens=200
            )
            
            question = "请解释什么是大语言模型。"
            response = model.invoke(question)
            
            print(f"❓ 问题: {question}")
            print(f"🤖 Gemini回答: {response.content}")
            
        except Exception as e:
            print(f"❌ Gemini调用失败: {e}")
    
    def cohere_example(self):
        """
        Cohere示例
        """
        if not COHERE_AVAILABLE or not os.getenv('COHERE_API_KEY'):
            print("❌ Cohere不可用")
            return
        
        print("\n=== Cohere示例 ===")
        
        try:
            # 创建Cohere模型
            model = ChatCohere(
                model="command",
                temperature=0.7,
                max_tokens=200
            )
            
            question = "What are the benefits of using LangChain?"
            response = model.invoke(question)
            
            print(f"❓ 问题: {question}")
            print(f"🤖 Cohere回答: {response.content}")
            
        except Exception as e:
            print(f"❌ Cohere调用失败: {e}")
    
    def huggingface_example(self):
        """
        Hugging Face示例
        """
        if not HUGGINGFACE_AVAILABLE:
            print("❌ Hugging Face不可用")
            return
        
        print("\n=== Hugging Face示例 ===")
        
        try:
            # 创建Hugging Face Pipeline
            model = HuggingFacePipeline.from_model_id(
                model_id="microsoft/DialoGPT-medium",
                task="text-generation",
                model_kwargs={"temperature": 0.7, "max_length": 200}
            )
            
            question = "Hello, how are you?"
            response = model.invoke(question)
            
            print(f"❓ 问题: {question}")
            print(f"🤖 HuggingFace回答: {response}")
            
        except Exception as e:
            print(f"❌ HuggingFace调用失败: {e}")
```

## 🔄 模型管理和切换

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件名: model_management.py
描述: 模型管理和切换示例
作者: AI Assistant
创建时间: 2024
"""

import os
from typing import Dict, Any, Optional
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from langchain_community.llms import Ollama
from langchain_core.messages import HumanMessage
from langchain_core.language_models.base import BaseLanguageModel

class ModelManager:
    """
    模型管理器类
    """
    
    def __init__(self):
        """
        初始化模型管理器
        """
        self.models: Dict[str, BaseLanguageModel] = {}
        self.current_model: Optional[str] = None
        self.model_configs = {
            "gpt-3.5-turbo": {
                "provider": "openai",
                "model": "gpt-3.5-turbo",
                "temperature": 0.7,
                "max_tokens": 200
            },
            "gpt-4": {
                "provider": "openai",
                "model": "gpt-4",
                "temperature": 0.7,
                "max_tokens": 200
            },
            "claude-3-sonnet": {
                "provider": "anthropic",
                "model": "claude-3-sonnet-20240229",
                "temperature": 0.7,
                "max_tokens": 200
            },
            "llama2": {
                "provider": "ollama",
                "model": "llama2",
                "temperature": 0.7
            }
        }
    
    def initialize_model(self, model_name: str) -> bool:
        """
        初始化指定模型
        
        Args:
            model_name (str): 模型名称
        
        Returns:
            bool: 是否成功初始化
        """
        if model_name not in self.model_configs:
            print(f"❌ 未知模型: {model_name}")
            return False
        
        config = self.model_configs[model_name]
        
        try:
            if config["provider"] == "openai":
                if not os.getenv('OPENAI_API_KEY'):
                    print(f"❌ 缺少OPENAI_API_KEY")
                    return False
                
                self.models[model_name] = ChatOpenAI(
                    model=config["model"],
                    temperature=config["temperature"],
                    max_tokens=config["max_tokens"]
                )
            
            elif config["provider"] == "anthropic":
                if not os.getenv('ANTHROPIC_API_KEY'):
                    print(f"❌ 缺少ANTHROPIC_API_KEY")
                    return False
                
                self.models[model_name] = ChatAnthropic(
                    model=config["model"],
                    temperature=config["temperature"],
                    max_tokens=config["max_tokens"]
                )
            
            elif config["provider"] == "ollama":
                self.models[model_name] = Ollama(
                    model=config["model"],
                    temperature=config["temperature"]
                )
            
            print(f"✅ 模型 {model_name} 初始化成功")
            return True
            
        except Exception as e:
            print(f"❌ 模型 {model_name} 初始化失败: {e}")
            return False
    
    def switch_model(self, model_name: str) -> bool:
        """
        切换到指定模型
        
        Args:
            model_name (str): 模型名称
        
        Returns:
            bool: 是否成功切换
        """
        if model_name not in self.models:
            if not self.initialize_model(model_name):
                return False
        
        self.current_model = model_name
        print(f"🔄 已切换到模型: {model_name}")
        return True
    
    def invoke_current_model(self, message: str) -> str:
        """
        使用当前模型生成回答
        
        Args:
            message (str): 输入消息
        
        Returns:
            str: 模型回答
        """
        if not self.current_model or self.current_model not in self.models:
            return "❌ 没有可用的模型"
        
        try:
            model = self.models[self.current_model]
            
            # 根据模型类型调用
            if hasattr(model, 'invoke'):
                if isinstance(model, (ChatOpenAI, ChatAnthropic)):
                    response = model.invoke([HumanMessage(content=message)])
                    return response.content
                else:
                    response = model.invoke(message)
                    return response
            else:
                return "❌ 模型不支持invoke方法"
                
        except Exception as e:
            return f"❌ 模型调用失败: {e}"
    
    def compare_models(self, message: str, model_names: list = None) -> Dict[str, str]:
        """
        比较多个模型的回答
        
        Args:
            message (str): 输入消息
            model_names (list): 要比较的模型列表
        
        Returns:
            Dict[str, str]: 各模型的回答
        """
        if model_names is None:
            model_names = list(self.model_configs.keys())
        
        results = {}
        
        for model_name in model_names:
            if self.switch_model(model_name):
                response = self.invoke_current_model(message)
                results[model_name] = response
            else:
                results[model_name] = "❌ 模型不可用"
        
        return results
    
    def get_model_info(self) -> Dict[str, Any]:
        """
        获取模型信息
        
        Returns:
            Dict[str, Any]: 模型信息
        """
        return {
            "available_models": list(self.model_configs.keys()),
            "initialized_models": list(self.models.keys()),
            "current_model": self.current_model,
            "model_configs": self.model_configs
        }

class LoadBalancer:
    """
    负载均衡器类
    """
    
    def __init__(self, model_manager: ModelManager):
        """
        初始化负载均衡器
        
        Args:
            model_manager (ModelManager): 模型管理器实例
        """
        self.model_manager = model_manager
        self.request_count = {}
        self.error_count = {}
    
    def select_best_model(self, available_models: list) -> str:
        """
        选择最佳模型
        
        Args:
            available_models (list): 可用模型列表
        
        Returns:
            str: 选择的模型名称
        """
        # 简单的轮询策略
        if not available_models:
            return None
        
        # 选择请求次数最少的模型
        min_requests = float('inf')
        selected_model = available_models[0]
        
        for model in available_models:
            requests = self.request_count.get(model, 0)
            errors = self.error_count.get(model, 0)
            
            # 考虑错误率
            if requests > 0:
                error_rate = errors / requests
                if error_rate > 0.5:  # 错误率超过50%则跳过
                    continue
            
            if requests < min_requests:
                min_requests = requests
                selected_model = model
        
        return selected_model
    
    def invoke_with_fallback(self, message: str, preferred_models: list = None) -> Dict[str, Any]:
        """
        带故障转移的调用
        
        Args:
            message (str): 输入消息
            preferred_models (list): 首选模型列表
        
        Returns:
            Dict[str, Any]: 调用结果
        """
        if preferred_models is None:
            preferred_models = ["gpt-3.5-turbo", "claude-3-sonnet", "llama2"]
        
        for model_name in preferred_models:
            try:
                # 更新请求计数
                self.request_count[model_name] = self.request_count.get(model_name, 0) + 1
                
                # 尝试调用模型
                if self.model_manager.switch_model(model_name):
                    response = self.model_manager.invoke_current_model(message)
                    
                    if not response.startswith("❌"):
                        return {
                            "success": True,
                            "model": model_name,
                            "response": response,
                            "attempts": preferred_models.index(model_name) + 1
                        }
                
                # 更新错误计数
                self.error_count[model_name] = self.error_count.get(model_name, 0) + 1
                
            except Exception as e:
                self.error_count[model_name] = self.error_count.get(model_name, 0) + 1
                print(f"⚠️ 模型 {model_name} 调用失败，尝试下一个: {e}")
        
        return {
            "success": False,
            "model": None,
            "response": "❌ 所有模型都不可用",
            "attempts": len(preferred_models)
        }
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取统计信息
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        stats = {}
        
        for model in set(list(self.request_count.keys()) + list(self.error_count.keys())):
            requests = self.request_count.get(model, 0)
            errors = self.error_count.get(model, 0)
            success_rate = (requests - errors) / requests if requests > 0 else 0
            
            stats[model] = {
                "requests": requests,
                "errors": errors,
                "success_rate": success_rate
            }
        
        return stats

# 使用示例
def model_management_demo():
    """
    模型管理演示
    """
    print("🚀 模型管理演示")
    
    # 创建模型管理器
    manager = ModelManager()
    
    # 创建负载均衡器
    balancer = LoadBalancer(manager)
    
    # 测试消息
    test_message = "请简要介绍一下人工智能的发展历史。"
    
    print(f"\n📝 测试消息: {test_message}")
    
    # 使用负载均衡器调用
    result = balancer.invoke_with_fallback(test_message)
    
    print(f"\n📊 调用结果:")
    print(f"  成功: {result['success']}")
    print(f"  使用模型: {result['model']}")
    print(f"  尝试次数: {result['attempts']}")
    print(f"  回答: {result['response'][:100]}...")
    
    # 显示统计信息
    print(f"\n📈 统计信息:")
    stats = balancer.get_statistics()
    for model, stat in stats.items():
        print(f"  {model}: 请求{stat['requests']}次, 错误{stat['errors']}次, 成功率{stat['success_rate']:.2%}")

if __name__ == "__main__":
    model_management_demo()
```

## 🎯 实践练习

### 练习1：模型性能测试

```python
def model_performance_test():
    """
    模型性能测试练习
    """
    # TODO: 实现以下功能：
    # 1. 测试不同模型的响应时间
    # 2. 比较回答质量
    # 3. 分析成本效益
    # 4. 生成性能报告
    pass
```

### 练习2：智能模型选择

```python
def intelligent_model_selection():
    """
    智能模型选择练习
    """
    # TODO: 实现以下功能：
    # 1. 根据问题类型选择最适合的模型
    # 2. 考虑成本和性能平衡
    # 3. 实现动态模型切换
    # 4. 添加模型健康检查
    pass
```

## ✅ 检查清单

完成本章学习后，您应该能够：

- [ ] 集成多种LLM提供商
- [ ] 配置和优化模型参数
- [ ] 实现模型切换和管理
- [ ] 设计负载均衡策略
- [ ] 处理模型调用错误
- [ ] 比较不同模型的性能

## 🚀 下一步

现在您已经掌握了LLM集成的核心技能！接下来可以：

1. [学习提示工程技巧](./05-提示工程.md)
2. [探索RAG应用开发](./06-RAG应用.md)
3. 尝试构建多模型应用

---

**掌握多种LLM的集成和管理是构建强大AI应用的关键技能！**