#!/usr/bin/env python3
"""
LangChain自定义组件开发演示

本文件演示如何开发各种自定义LangChain组件，包括：
1. 自定义LLM实现
2. 自定义Chain开发
3. 自定义Tool创建
4. 组件注册与管理
5. 组件测试与验证

作者: LangChain学习教程
创建时间: 2024年1月
"""

import os
import json
import time
import asyncio
import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Union, AsyncIterator, Callable
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum

# LangChain核心导入
from langchain.schema import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain.llms.base import LLM
from langchain.chains.base import Chain
from langchain.tools.base import BaseTool
from langchain.callbacks.manager import CallbackManagerForLLMRun, CallbackManagerForChainRun
from langchain.schema.runnable import Runnable
from langchain.prompts import PromptTemplate
from langchain.schema.output_parser import BaseOutputParser
from pydantic import BaseModel, Field, validator

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ComponentType(Enum):
    """
    组件类型枚举
    """
    LLM = "llm"
    CHAIN = "chain"
    TOOL = "tool"
    PARSER = "parser"
    RETRIEVER = "retriever"
    MEMORY = "memory"


class ComponentStatus(Enum):
    """
    组件状态枚举
    """
    ACTIVE = "active"
    INACTIVE = "inactive"
    DEPRECATED = "deprecated"
    TESTING = "testing"


@dataclass
class ComponentMetadata:
    """
    组件元数据类
    """
    name: str
    version: str
    author: str
    description: str
    component_type: ComponentType
    tags: List[str] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)
    status: ComponentStatus = ComponentStatus.TESTING
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    documentation_url: Optional[str] = None
    source_url: Optional[str] = None


class BaseCustomComponent(ABC):
    """
    自定义组件基类
    
    所有自定义组件都应该继承此基类
    """
    
    def __init__(self, metadata: ComponentMetadata):
        """
        初始化自定义组件
        
        Args:
            metadata: 组件元数据
        """
        self.metadata = metadata
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        self._validate_metadata()
    
    def _validate_metadata(self):
        """
        验证组件元数据
        """
        required_fields = ['name', 'version', 'author', 'description']
        for field in required_fields:
            if not getattr(self.metadata, field):
                raise ValueError(f"组件元数据缺少必需字段: {field}")
    
    @abstractmethod
    def validate_config(self) -> bool:
        """
        验证组件配置
        
        Returns:
            bool: 配置是否有效
        """
        pass
    
    def get_info(self) -> Dict[str, Any]:
        """
        获取组件信息
        
        Returns:
            Dict: 组件信息字典
        """
        return {
            "name": self.metadata.name,
            "version": self.metadata.version,
            "author": self.metadata.author,
            "description": self.metadata.description,
            "type": self.metadata.component_type.value,
            "status": self.metadata.status.value,
            "tags": self.metadata.tags,
            "dependencies": self.metadata.dependencies,
            "created_at": self.metadata.created_at.isoformat(),
            "updated_at": self.metadata.updated_at.isoformat(),
            "documentation_url": self.metadata.documentation_url,
            "source_url": self.metadata.source_url
        }
    
    def update_status(self, status: ComponentStatus):
        """
        更新组件状态
        
        Args:
            status: 新状态
        """
        self.metadata.status = status
        self.metadata.updated_at = datetime.now()
        self.logger.info(f"组件 {self.metadata.name} 状态更新为: {status.value}")


# ==================== 自定义LLM实现 ====================

class CustomLLM(LLM, BaseCustomComponent):
    """
    自定义LLM实现
    
    演示如何创建自定义的语言模型包装器
    """
    
    model_name: str = Field(description="模型名称")
    api_key: str = Field(description="API密钥")
    base_url: str = Field(description="API基础URL")
    max_tokens: int = Field(default=1000, description="最大token数")
    temperature: float = Field(default=0.7, description="温度参数")
    timeout: int = Field(default=30, description="请求超时时间")
    
    def __init__(self, **kwargs):
        # 提取元数据
        metadata = ComponentMetadata(
            name=kwargs.pop('name', 'CustomLLM'),
            version=kwargs.pop('version', '1.0.0'),
            author=kwargs.pop('author', 'Unknown'),
            description=kwargs.pop('description', '自定义LLM实现'),
            component_type=ComponentType.LLM
        )
        
        # 初始化基类
        BaseCustomComponent.__init__(self, metadata)
        LLM.__init__(self, **kwargs)
    
    @property
    def _llm_type(self) -> str:
        """
        返回LLM类型标识
        """
        return "custom_llm"
    
    def validate_config(self) -> bool:
        """
        验证LLM配置
        
        Returns:
            bool: 配置是否有效
        """
        try:
            # 检查必需参数
            if not self.model_name:
                self.logger.error("模型名称不能为空")
                return False
            
            if not self.api_key:
                self.logger.error("API密钥不能为空")
                return False
            
            if not self.base_url:
                self.logger.error("API基础URL不能为空")
                return False
            
            # 检查参数范围
            if self.max_tokens <= 0:
                self.logger.error("最大token数必须大于0")
                return False
            
            if not 0 <= self.temperature <= 2:
                self.logger.error("温度参数必须在0-2之间")
                return False
            
            if self.timeout <= 0:
                self.logger.error("超时时间必须大于0")
                return False
            
            self.logger.info("LLM配置验证通过")
            return True
            
        except Exception as e:
            self.logger.error(f"配置验证失败: {str(e)}")
            return False
    
    def _call(
        self,
        prompt: str,
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> str:
        """
        调用LLM生成响应
        
        Args:
            prompt: 输入提示
            stop: 停止词列表
            run_manager: 回调管理器
            **kwargs: 其他参数
            
        Returns:
            str: 生成的响应
        """
        if not self.validate_config():
            raise ValueError("LLM配置无效")
        
        self.logger.info(f"处理提示: {prompt[:50]}...")
        
        try:
            # 模拟API调用
            response = self._simulate_api_call(prompt, stop, **kwargs)
            
            if run_manager:
                run_manager.on_text(response)
            
            self.logger.info(f"生成响应: {response[:50]}...")
            return response
            
        except Exception as e:
            self.logger.error(f"LLM调用失败: {str(e)}")
            raise
    
    async def _acall(
        self,
        prompt: str,
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> str:
        """
        异步调用LLM生成响应
        
        Args:
            prompt: 输入提示
            stop: 停止词列表
            run_manager: 回调管理器
            **kwargs: 其他参数
            
        Returns:
            str: 生成的响应
        """
        if not self.validate_config():
            raise ValueError("LLM配置无效")
        
        self.logger.info(f"异步处理提示: {prompt[:50]}...")
        
        try:
            # 模拟异步API调用
            response = await self._simulate_async_api_call(prompt, stop, **kwargs)
            
            if run_manager:
                await run_manager.on_text(response)
            
            self.logger.info(f"异步生成响应: {response[:50]}...")
            return response
            
        except Exception as e:
            self.logger.error(f"异步LLM调用失败: {str(e)}")
            raise
    
    def _simulate_api_call(self, prompt: str, stop: Optional[List[str]] = None, **kwargs) -> str:
        """
        模拟API调用
        
        Args:
            prompt: 输入提示
            stop: 停止词列表
            **kwargs: 其他参数
            
        Returns:
            str: 模拟响应
        """
        # 模拟网络延迟
        time.sleep(0.5)
        
        # 生成模拟响应
        responses = [
            f"基于您的问题'{prompt[:30]}...'，我认为这是一个很有趣的话题。",
            f"关于'{prompt[:30]}...'这个问题，让我为您详细分析一下。",
            f"您提到的'{prompt[:30]}...'确实值得深入探讨。",
            f"针对'{prompt[:30]}...'，我可以从以下几个方面来回答。"
        ]
        
        import random
        response = random.choice(responses)
        
        # 应用停止词
        if stop:
            for stop_word in stop:
                if stop_word in response:
                    response = response.split(stop_word)[0]
                    break
        
        return response
    
    async def _simulate_async_api_call(self, prompt: str, stop: Optional[List[str]] = None, **kwargs) -> str:
        """
        模拟异步API调用
        
        Args:
            prompt: 输入提示
            stop: 停止词列表
            **kwargs: 其他参数
            
        Returns:
            str: 模拟响应
        """
        # 模拟异步网络延迟
        await asyncio.sleep(0.3)
        
        return self._simulate_api_call(prompt, stop, **kwargs)
    
    def get_num_tokens(self, text: str) -> int:
        """
        获取文本的token数量
        
        Args:
            text: 输入文本
            
        Returns:
            int: token数量
        """
        # 简单的token计算（实际应用中应使用正确的tokenizer）
        return len(text.split())


# ==================== 自定义Chain开发 ====================

class CustomChain(Chain, BaseCustomComponent):
    """
    自定义Chain实现
    
    演示如何创建自定义的处理链
    """
    
    llm: LLM = Field(description="使用的语言模型")
    prompt_template: PromptTemplate = Field(description="提示模板")
    output_parser: Optional[BaseOutputParser] = Field(default=None, description="输出解析器")
    
    def __init__(self, **kwargs):
        # 提取元数据
        metadata = ComponentMetadata(
            name=kwargs.pop('name', 'CustomChain'),
            version=kwargs.pop('version', '1.0.0'),
            author=kwargs.pop('author', 'Unknown'),
            description=kwargs.pop('description', '自定义Chain实现'),
            component_type=ComponentType.CHAIN
        )
        
        # 初始化基类
        BaseCustomComponent.__init__(self, metadata)
        Chain.__init__(self, **kwargs)
    
    @property
    def input_keys(self) -> List[str]:
        """
        返回输入键列表
        """
        return self.prompt_template.input_variables
    
    @property
    def output_keys(self) -> List[str]:
        """
        返回输出键列表
        """
        return ["result"]
    
    def validate_config(self) -> bool:
        """
        验证Chain配置
        
        Returns:
            bool: 配置是否有效
        """
        try:
            # 检查LLM
            if not self.llm:
                self.logger.error("LLM不能为空")
                return False
            
            # 检查提示模板
            if not self.prompt_template:
                self.logger.error("提示模板不能为空")
                return False
            
            # 验证提示模板
            try:
                test_inputs = {var: "test" for var in self.prompt_template.input_variables}
                self.prompt_template.format(**test_inputs)
            except Exception as e:
                self.logger.error(f"提示模板验证失败: {str(e)}")
                return False
            
            self.logger.info("Chain配置验证通过")
            return True
            
        except Exception as e:
            self.logger.error(f"配置验证失败: {str(e)}")
            return False
    
    def _call(
        self,
        inputs: Dict[str, Any],
        run_manager: Optional[CallbackManagerForChainRun] = None,
    ) -> Dict[str, Any]:
        """
        执行Chain处理
        
        Args:
            inputs: 输入参数字典
            run_manager: 回调管理器
            
        Returns:
            Dict: 处理结果
        """
        if not self.validate_config():
            raise ValueError("Chain配置无效")
        
        self.logger.info(f"执行Chain处理: {list(inputs.keys())}")
        
        try:
            # 格式化提示
            prompt = self.prompt_template.format(**inputs)
            
            if run_manager:
                run_manager.on_text(f"生成的提示: {prompt}\n", color="green")
            
            # 调用LLM
            response = self.llm(prompt)
            
            # 解析输出
            if self.output_parser:
                try:
                    parsed_response = self.output_parser.parse(response)
                    result = parsed_response
                except Exception as e:
                    self.logger.warning(f"输出解析失败: {str(e)}，使用原始响应")
                    result = response
            else:
                result = response
            
            if run_manager:
                run_manager.on_text(f"处理结果: {str(result)[:100]}...\n", color="blue")
            
            self.logger.info("Chain处理完成")
            return {"result": result}
            
        except Exception as e:
            self.logger.error(f"Chain处理失败: {str(e)}")
            raise
    
    async def _acall(
        self,
        inputs: Dict[str, Any],
        run_manager: Optional[CallbackManagerForChainRun] = None,
    ) -> Dict[str, Any]:
        """
        异步执行Chain处理
        
        Args:
            inputs: 输入参数字典
            run_manager: 回调管理器
            
        Returns:
            Dict: 处理结果
        """
        if not self.validate_config():
            raise ValueError("Chain配置无效")
        
        self.logger.info(f"异步执行Chain处理: {list(inputs.keys())}")
        
        try:
            # 格式化提示
            prompt = self.prompt_template.format(**inputs)
            
            if run_manager:
                await run_manager.on_text(f"生成的提示: {prompt}\n", color="green")
            
            # 异步调用LLM
            if hasattr(self.llm, 'acall'):
                response = await self.llm.acall(prompt)
            else:
                response = await asyncio.get_event_loop().run_in_executor(
                    None, self.llm, prompt
                )
            
            # 解析输出
            if self.output_parser:
                try:
                    if hasattr(self.output_parser, 'aparse'):
                        parsed_response = await self.output_parser.aparse(response)
                    else:
                        parsed_response = self.output_parser.parse(response)
                    result = parsed_response
                except Exception as e:
                    self.logger.warning(f"输出解析失败: {str(e)}，使用原始响应")
                    result = response
            else:
                result = response
            
            if run_manager:
                await run_manager.on_text(f"处理结果: {str(result)[:100]}...\n", color="blue")
            
            self.logger.info("异步Chain处理完成")
            return {"result": result}
            
        except Exception as e:
            self.logger.error(f"异步Chain处理失败: {str(e)}")
            raise


# ==================== 自定义Tool创建 ====================

class CustomTool(BaseTool, BaseCustomComponent):
    """
    自定义Tool实现
    
    演示如何创建自定义工具
    """
    
    name: str = Field(description="工具名称")
    description: str = Field(description="工具描述")
    func: Callable = Field(description="工具函数")
    return_direct: bool = Field(default=False, description="是否直接返回结果")
    
    def __init__(self, **kwargs):
        # 提取元数据
        metadata = ComponentMetadata(
            name=kwargs.get('name', 'CustomTool'),
            version=kwargs.pop('version', '1.0.0'),
            author=kwargs.pop('author', 'Unknown'),
            description=kwargs.get('description', '自定义Tool实现'),
            component_type=ComponentType.TOOL
        )
        
        # 初始化基类
        BaseCustomComponent.__init__(self, metadata)
        BaseTool.__init__(self, **kwargs)
    
    def validate_config(self) -> bool:
        """
        验证Tool配置
        
        Returns:
            bool: 配置是否有效
        """
        try:
            # 检查必需参数
            if not self.name:
                self.logger.error("工具名称不能为空")
                return False
            
            if not self.description:
                self.logger.error("工具描述不能为空")
                return False
            
            if not self.func:
                self.logger.error("工具函数不能为空")
                return False
            
            # 检查函数是否可调用
            if not callable(self.func):
                self.logger.error("工具函数必须是可调用的")
                return False
            
            self.logger.info("Tool配置验证通过")
            return True
            
        except Exception as e:
            self.logger.error(f"配置验证失败: {str(e)}")
            return False
    
    def _run(self, query: str) -> str:
        """
        运行工具
        
        Args:
            query: 查询字符串
            
        Returns:
            str: 工具执行结果
        """
        if not self.validate_config():
            raise ValueError("Tool配置无效")
        
        self.logger.info(f"运行工具 {self.name}: {query}")
        
        try:
            result = self.func(query)
            self.logger.info(f"工具执行完成: {str(result)[:100]}...")
            return str(result)
            
        except Exception as e:
            self.logger.error(f"工具执行失败: {str(e)}")
            raise
    
    async def _arun(self, query: str) -> str:
        """
        异步运行工具
        
        Args:
            query: 查询字符串
            
        Returns:
            str: 工具执行结果
        """
        if not self.validate_config():
            raise ValueError("Tool配置无效")
        
        self.logger.info(f"异步运行工具 {self.name}: {query}")
        
        try:
            # 如果函数支持异步
            if asyncio.iscoroutinefunction(self.func):
                result = await self.func(query)
            else:
                # 在线程池中运行同步函数
                result = await asyncio.get_event_loop().run_in_executor(
                    None, self.func, query
                )
            
            self.logger.info(f"异步工具执行完成: {str(result)[:100]}...")
            return str(result)
            
        except Exception as e:
            self.logger.error(f"异步工具执行失败: {str(e)}")
            raise


# ==================== 组件注册与管理 ====================

class ComponentRegistry:
    """
    组件注册表
    
    管理所有自定义组件的注册、发现和生命周期
    """
    
    def __init__(self):
        """
        初始化组件注册表
        """
        self.components: Dict[str, BaseCustomComponent] = {}
        self.logger = logging.getLogger(f"{__name__}.ComponentRegistry")
        self.logger.info("组件注册表初始化完成")
    
    def register(self, component: BaseCustomComponent) -> bool:
        """
        注册组件
        
        Args:
            component: 要注册的组件
            
        Returns:
            bool: 注册是否成功
        """
        try:
            # 验证组件
            if not isinstance(component, BaseCustomComponent):
                self.logger.error("组件必须继承自BaseCustomComponent")
                return False
            
            if not component.validate_config():
                self.logger.error("组件配置验证失败")
                return False
            
            # 检查名称冲突
            component_name = component.metadata.name
            if component_name in self.components:
                self.logger.warning(f"组件 {component_name} 已存在，将被覆盖")
            
            # 注册组件
            self.components[component_name] = component
            component.update_status(ComponentStatus.ACTIVE)
            
            self.logger.info(f"组件 {component_name} 注册成功")
            return True
            
        except Exception as e:
            self.logger.error(f"组件注册失败: {str(e)}")
            return False
    
    def unregister(self, component_name: str) -> bool:
        """
        注销组件
        
        Args:
            component_name: 组件名称
            
        Returns:
            bool: 注销是否成功
        """
        try:
            if component_name not in self.components:
                self.logger.warning(f"组件 {component_name} 不存在")
                return False
            
            component = self.components[component_name]
            component.update_status(ComponentStatus.INACTIVE)
            del self.components[component_name]
            
            self.logger.info(f"组件 {component_name} 注销成功")
            return True
            
        except Exception as e:
            self.logger.error(f"组件注销失败: {str(e)}")
            return False
    
    def get_component(self, component_name: str) -> Optional[BaseCustomComponent]:
        """
        获取组件
        
        Args:
            component_name: 组件名称
            
        Returns:
            Optional[BaseCustomComponent]: 组件实例或None
        """
        return self.components.get(component_name)
    
    def list_components(self, component_type: Optional[ComponentType] = None) -> List[Dict[str, Any]]:
        """
        列出组件
        
        Args:
            component_type: 组件类型过滤器
            
        Returns:
            List[Dict]: 组件信息列表
        """
        components_info = []
        
        for component in self.components.values():
            if component_type is None or component.metadata.component_type == component_type:
                components_info.append(component.get_info())
        
        return components_info
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取注册表统计信息
        
        Returns:
            Dict: 统计信息
        """
        stats = {
            "total_components": len(self.components),
            "by_type": {},
            "by_status": {},
            "by_author": {}
        }
        
        for component in self.components.values():
            # 按类型统计
            comp_type = component.metadata.component_type.value
            stats["by_type"][comp_type] = stats["by_type"].get(comp_type, 0) + 1
            
            # 按状态统计
            status = component.metadata.status.value
            stats["by_status"][status] = stats["by_status"].get(status, 0) + 1
            
            # 按作者统计
            author = component.metadata.author
            stats["by_author"][author] = stats["by_author"].get(author, 0) + 1
        
        return stats


# ==================== 演示类 ====================

class CustomLLMDemo:
    """
    自定义LLM演示类
    """
    
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.CustomLLMDemo")
    
    def demo_basic_llm(self):
        """
        演示基础自定义LLM
        """
        print("\n🤖 自定义LLM基础演示")
        print("=" * 50)
        
        try:
            # 创建自定义LLM
            llm = CustomLLM(
                name="DemoLLM",
                version="1.0.0",
                author="演示作者",
                description="演示用的自定义LLM",
                model_name="demo-model",
                api_key="demo-key",
                base_url="https://api.demo.com",
                max_tokens=500,
                temperature=0.7
            )
            
            # 显示组件信息
            print("📋 LLM信息:")
            info = llm.get_info()
            for key, value in info.items():
                print(f"   {key}: {value}")
            
            # 测试调用
            print("\n🔄 测试LLM调用:")
            test_prompts = [
                "什么是人工智能？",
                "请解释机器学习的基本概念",
                "如何开始学习编程？"
            ]
            
            for prompt in test_prompts:
                print(f"\n输入: {prompt}")
                response = llm(prompt)
                print(f"输出: {response}")
            
        except Exception as e:
            print(f"❌ 演示失败: {str(e)}")
    
    async def demo_async_llm(self):
        """
        演示异步自定义LLM
        """
        print("\n🚀 自定义LLM异步演示")
        print("=" * 50)
        
        try:
            # 创建自定义LLM
            llm = CustomLLM(
                name="AsyncDemoLLM",
                version="1.0.0",
                author="演示作者",
                description="异步演示用的自定义LLM",
                model_name="async-demo-model",
                api_key="demo-key",
                base_url="https://api.demo.com",
                max_tokens=500,
                temperature=0.7
            )
            
            # 并发测试
            print("🔄 并发测试LLM调用:")
            test_prompts = [
                "什么是深度学习？",
                "解释神经网络的工作原理",
                "自然语言处理的应用有哪些？",
                "计算机视觉技术如何工作？"
            ]
            
            # 创建异步任务
            tasks = [llm.acall(prompt) for prompt in test_prompts]
            
            # 等待所有任务完成
            start_time = time.time()
            responses = await asyncio.gather(*tasks)
            end_time = time.time()
            
            # 显示结果
            for prompt, response in zip(test_prompts, responses):
                print(f"\n输入: {prompt}")
                print(f"输出: {response}")
            
            print(f"\n⏱️ 总耗时: {end_time - start_time:.2f}秒")
            
        except Exception as e:
            print(f"❌ 异步演示失败: {str(e)}")


class CustomChainDemo:
    """
    自定义Chain演示类
    """
    
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.CustomChainDemo")
    
    def demo_basic_chain(self):
        """
        演示基础自定义Chain
        """
        print("\n⛓️ 自定义Chain基础演示")
        print("=" * 50)
        
        try:
            # 创建LLM
            llm = CustomLLM(
                name="ChainDemoLLM",
                version="1.0.0",
                author="演示作者",
                description="Chain演示用的LLM",
                model_name="chain-demo-model",
                api_key="demo-key",
                base_url="https://api.demo.com"
            )
            
            # 创建提示模板
            prompt_template = PromptTemplate(
                input_variables=["topic", "style"],
                template="请以{style}的风格，详细介绍{topic}这个主题。"
            )
            
            # 创建自定义Chain
            chain = CustomChain(
                name="DemoChain",
                version="1.0.0",
                author="演示作者",
                description="演示用的自定义Chain",
                llm=llm,
                prompt_template=prompt_template
            )
            
            # 显示组件信息
            print("📋 Chain信息:")
            info = chain.get_info()
            for key, value in info.items():
                print(f"   {key}: {value}")
            
            # 测试调用
            print("\n🔄 测试Chain调用:")
            test_inputs = [
                {"topic": "人工智能", "style": "学术"},
                {"topic": "机器学习", "style": "通俗易懂"},
                {"topic": "深度学习", "style": "技术详细"}
            ]
            
            for inputs in test_inputs:
                print(f"\n输入: {inputs}")
                result = chain(inputs)
                print(f"输出: {result['result']}")
            
        except Exception as e:
            print(f"❌ 演示失败: {str(e)}")


class CustomToolDemo:
    """
    自定义Tool演示类
    """
    
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.CustomToolDemo")
    
    def demo_basic_tool(self):
        """
        演示基础自定义Tool
        """
        print("\n🔧 自定义Tool基础演示")
        print("=" * 50)
        
        try:
            # 定义工具函数
            def calculator(expression: str) -> str:
                """计算数学表达式"""
                try:
                    # 安全的数学表达式计算
                    allowed_chars = set('0123456789+-*/().')
                    if not all(c in allowed_chars or c.isspace() for c in expression):
                        return "错误: 表达式包含不允许的字符"
                    
                    result = eval(expression)
                    return f"计算结果: {result}"
                except Exception as e:
                    return f"计算错误: {str(e)}"
            
            def text_analyzer(text: str) -> str:
                """分析文本统计信息"""
                try:
                    words = text.split()
                    chars = len(text)
                    lines = len(text.split('\n'))
                    
                    return f"文本分析结果:\n字符数: {chars}\n单词数: {len(words)}\n行数: {lines}"
                except Exception as e:
                    return f"分析错误: {str(e)}"
            
            # 创建自定义工具
            calc_tool = CustomTool(
                name="calculator",
                description="计算数学表达式的工具",
                func=calculator,
                version="1.0.0",
                author="演示作者"
            )
            
            analyzer_tool = CustomTool(
                name="text_analyzer",
                description="分析文本统计信息的工具",
                func=text_analyzer,
                version="1.0.0",
                author="演示作者"
            )
            
            # 测试工具
            tools = [calc_tool, analyzer_tool]
            
            for tool in tools:
                print(f"\n🔧 测试工具: {tool.name}")
                print(f"描述: {tool.description}")
                
                if tool.name == "calculator":
                    test_queries = ["2 + 3 * 4", "(10 + 5) / 3", "2 ** 8"]
                else:
                    test_queries = [
                        "这是一个测试文本",
                        "Hello World!\nThis is a multi-line text.\nWith three lines.",
                        "人工智能是计算机科学的一个分支"
                    ]
                
                for query in test_queries:
                    print(f"\n输入: {query}")
                    result = tool.run(query)
                    print(f"输出: {result}")
            
        except Exception as e:
            print(f"❌ 演示失败: {str(e)}")


class ComponentRegistryDemo:
    """
    组件注册表演示类
    """
    
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.ComponentRegistryDemo")
        self.registry = ComponentRegistry()
    
    def demo_registry_management(self):
        """
        演示组件注册表管理
        """
        print("\n📚 组件注册表管理演示")
        print("=" * 50)
        
        try:
            # 创建多个组件
            components = []
            
            # LLM组件
            llm = CustomLLM(
                name="RegistryDemoLLM",
                version="1.0.0",
                author="注册表演示",
                description="注册表演示用的LLM",
                model_name="registry-demo-model",
                api_key="demo-key",
                base_url="https://api.demo.com"
            )
            components.append(llm)
            
            # Chain组件
            prompt_template = PromptTemplate(
                input_variables=["question"],
                template="请回答以下问题: {question}"
            )
            
            chain = CustomChain(
                name="RegistryDemoChain",
                version="1.0.0",
                author="注册表演示",
                description="注册表演示用的Chain",
                llm=llm,
                prompt_template=prompt_template
            )
            components.append(chain)
            
            # Tool组件
            def simple_func(query: str) -> str:
                return f"处理查询: {query}"
            
            tool = CustomTool(
                name="RegistryDemoTool",
                description="注册表演示用的Tool",
                func=simple_func,
                version="1.0.0",
                author="注册表演示"
            )
            components.append(tool)
            
            # 注册所有组件
            print("📝 注册组件:")
            for component in components:
                success = self.registry.register(component)
                print(f"   {component.metadata.name}: {'✅ 成功' if success else '❌ 失败'}")
            
            # 显示注册表统计
            print("\n📊 注册表统计:")
            stats = self.registry.get_statistics()
            for key, value in stats.items():
                print(f"   {key}: {value}")
            
            # 列出所有组件
            print("\n📋 已注册组件:")
            all_components = self.registry.list_components()
            for comp_info in all_components:
                print(f"   - {comp_info['name']} ({comp_info['type']}) - {comp_info['status']}")
            
            # 按类型列出组件
            print("\n🔍 按类型列出组件:")
            for comp_type in ComponentType:
                type_components = self.registry.list_components(comp_type)
                if type_components:
                    print(f"   {comp_type.value}:")
                    for comp_info in type_components:
                        print(f"     - {comp_info['name']}")
            
            # 获取特定组件
            print("\n🎯 获取特定组件:")
            retrieved_llm = self.registry.get_component("RegistryDemoLLM")
            if retrieved_llm:
                print(f"   获取到LLM: {retrieved_llm.metadata.name}")
                print(f"   类型: {retrieved_llm.metadata.component_type.value}")
                print(f"   状态: {retrieved_llm.metadata.status.value}")
            
            # 注销组件
            print("\n🗑️ 注销组件:")
            success = self.registry.unregister("RegistryDemoTool")
            print(f"   注销Tool: {'✅ 成功' if success else '❌ 失败'}")
            
            # 显示最终统计
            print("\n📊 最终统计:")
            final_stats = self.registry.get_statistics()
            for key, value in final_stats.items():
                print(f"   {key}: {value}")
            
        except Exception as e:
            print(f"❌ 演示失败: {str(e)}")


# ==================== 主演示函数 ====================

def demo_custom_llm():
    """
    演示自定义LLM
    """
    demo = CustomLLMDemo()
    demo.demo_basic_llm()


async def demo_async_custom_llm():
    """
    演示异步自定义LLM
    """
    demo = CustomLLMDemo()
    await demo.demo_async_llm()


def demo_custom_chain():
    """
    演示自定义Chain
    """
    demo = CustomChainDemo()
    demo.demo_basic_chain()


def demo_custom_tool():
    """
    演示自定义Tool
    """
    demo = CustomToolDemo()
    demo.demo_basic_tool()


def demo_component_registry():
    """
    演示组件注册表
    """
    demo = ComponentRegistryDemo()
    demo.demo_registry_management()


def interactive_demo():
    """
    交互式演示
    """
    print("\n🎯 LangChain自定义组件开发交互式演示")
    print("=" * 50)
    
    demos = {
        "1": ("自定义LLM演示", demo_custom_llm),
        "2": ("异步自定义LLM演示", lambda: asyncio.run(demo_async_custom_llm())),
        "3": ("自定义Chain演示", demo_custom_chain),
        "4": ("自定义Tool演示", demo_custom_tool),
        "5": ("组件注册表演示", demo_component_registry)
    }
    
    while True:
        print("\n请选择要演示的功能:")
        for key, (name, _) in demos.items():
            print(f"{key}. {name}")
        print("q. 退出")
        
        choice = input("\n请输入选择: ").strip().lower()
        
        if choice in ['q', 'quit', 'exit', '退出']:
            print("👋 感谢使用LangChain自定义组件开发演示！")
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
    print("LangChain自定义组件开发演示")
    print("=" * 50)
    print("本演示包含以下功能:")
    print("1. 自定义LLM实现 - 创建自定义语言模型包装器")
    print("2. 自定义Chain开发 - 构建自定义处理链")
    print("3. 自定义Tool创建 - 开发自定义工具")
    print("4. 组件注册与管理 - 管理组件生命周期")
    print("5. 异步支持 - 异步组件实现")
    
    interactive_demo()