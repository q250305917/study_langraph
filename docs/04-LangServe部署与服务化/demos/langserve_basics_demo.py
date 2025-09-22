#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LangServe入门演示

本模块演示LangServe的基础概念、安装配置和第一个应用的创建过程。
包括服务配置管理、API接口设计、客户端集成和认证安全等功能。

主要功能:
- LangServe基础概念和架构
- 服务配置和启动
- API接口设计和实现
- 客户端集成和调用
- 认证和安全机制
- 流式响应处理

作者: LangChain教程团队
日期: 2024年1月
"""

import asyncio
import json
import logging
import time
import uuid
from datetime import datetime
from enum import Enum
from typing import Dict, Any, Optional, List, Union, AsyncGenerator
from dataclasses import dataclass, field
from contextlib import asynccontextmanager

# FastAPI和LangServe相关导入
try:
    from fastapi import FastAPI, HTTPException, Depends, Request, Response
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
    from fastapi.responses import StreamingResponse
    from langserve import add_routes
    from langchain.schema import BaseMessage, HumanMessage, AIMessage
    from langchain.schema.runnable import Runnable
    from langchain.prompts import ChatPromptTemplate
    from langchain.schema.output_parser import StrOutputParser
except ImportError:
    print("警告: 某些依赖包未安装，部分功能可能无法使用")

# 设置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ServiceType(Enum):
    """服务类型枚举"""
    CHAIN = "chain"                    # 链式服务
    AGENT = "agent"                    # 代理服务
    RETRIEVER = "retriever"            # 检索服务
    TOOL = "tool"                      # 工具服务
    CUSTOM = "custom"                  # 自定义服务


class ResponseFormat(Enum):
    """响应格式枚举"""
    JSON = "json"                      # JSON格式
    STREAM = "stream"                  # 流式格式
    TEXT = "text"                      # 纯文本格式
    HTML = "html"                      # HTML格式


class AuthMethod(Enum):
    """认证方法枚举"""
    NONE = "none"                      # 无认证
    API_KEY = "api_key"                # API密钥
    BEARER_TOKEN = "bearer_token"      # Bearer令牌
    BASIC_AUTH = "basic_auth"          # 基础认证
    OAUTH2 = "oauth2"                  # OAuth2认证


@dataclass
class ServiceConfig:
    """服务配置数据类"""
    name: str                          # 服务名称
    version: str                       # 服务版本
    description: str                   # 服务描述
    service_type: ServiceType          # 服务类型
    host: str = "0.0.0.0"             # 监听地址
    port: int = 8000                   # 监听端口
    debug: bool = False                # 调试模式
    auth_method: AuthMethod = AuthMethod.NONE  # 认证方法
    enable_docs: bool = True           # 启用文档
    enable_cors: bool = True           # 启用CORS
    max_request_size: int = 10 * 1024 * 1024  # 最大请求大小(10MB)
    timeout: int = 300                 # 请求超时时间(秒)


@dataclass
class RequestMetadata:
    """请求元数据"""
    request_id: str                    # 请求ID
    user_id: Optional[str] = None      # 用户ID
    timestamp: datetime = field(default_factory=datetime.now)  # 时间戳
    ip_address: Optional[str] = None   # IP地址
    user_agent: Optional[str] = None   # 用户代理
    endpoint: Optional[str] = None     # 请求端点
    method: Optional[str] = None       # 请求方法


@dataclass
class ServiceMetrics:
    """服务指标数据类"""
    total_requests: int = 0            # 总请求数
    successful_requests: int = 0       # 成功请求数
    failed_requests: int = 0           # 失败请求数
    average_response_time: float = 0.0 # 平均响应时间
    active_connections: int = 0        # 活跃连接数
    uptime: float = 0.0               # 运行时间
    last_request_time: Optional[datetime] = None  # 最后请求时间


class MockLLM(Runnable):
    """模拟LLM类，用于演示"""
    
    def __init__(self, model_name: str = "mock-gpt-3.5"):
        """初始化模拟LLM"""
        self.model_name = model_name
        self.responses = {
            "翻译": "这是一个翻译服务的演示响应。",
            "总结": "这是一个文本总结服务的演示响应。",
            "问答": "这是一个问答服务的演示响应。",
            "默认": "这是LangServe演示服务的默认响应。感谢您的使用！"
        }
    
    def invoke(self, input_data: Union[str, Dict[str, Any]], config=None) -> str:
        """同步调用方法"""
        if isinstance(input_data, dict):
            text = input_data.get("text", "")
        else:
            text = str(input_data)
        
        # 模拟处理时间
        time.sleep(0.1)
        
        # 根据输入内容返回不同响应
        for key, response in self.responses.items():
            if key in text:
                return f"[{self.model_name}] {response} 输入内容: {text[:50]}..."
        
        return f"[{self.model_name}] {self.responses['默认']} 输入: {text[:50]}..."
    
    async def ainvoke(self, input_data: Union[str, Dict[str, Any]], config=None) -> str:
        """异步调用方法"""
        if isinstance(input_data, dict):
            text = input_data.get("text", "")
        else:
            text = str(input_data)
        
        # 模拟异步处理时间
        await asyncio.sleep(0.1)
        
        # 根据输入内容返回不同响应
        for key, response in self.responses.items():
            if key in text:
                return f"[{self.model_name}] {response} 输入内容: {text[:50]}..."
        
        return f"[{self.model_name}] {self.responses['默认']} 输入: {text[:50]}..."
    
    async def astream(self, input_data: Union[str, Dict[str, Any]], config=None) -> AsyncGenerator[str, None]:
        """异步流式响应方法"""
        response = await self.ainvoke(input_data, config)
        
        # 模拟流式输出
        words = response.split()
        for word in words:
            await asyncio.sleep(0.05)  # 模拟流式延迟
            yield word + " "


class AuthenticationManager:
    """认证管理器类"""
    
    def __init__(self, auth_method: AuthMethod = AuthMethod.NONE):
        """初始化认证管理器"""
        self.auth_method = auth_method
        self.valid_tokens = {
            "demo-token-123": {"user_id": "demo_user", "permissions": ["read", "write"]},
            "admin-token-456": {"user_id": "admin_user", "permissions": ["read", "write", "admin"]}
        }
        self.api_keys = {
            "sk-demo123456789": {"user_id": "api_user", "rate_limit": 1000},
            "sk-admin987654321": {"user_id": "admin_api", "rate_limit": 10000}
        }
    
    def validate_token(self, token: str) -> Optional[Dict[str, Any]]:
        """验证Bearer令牌"""
        return self.valid_tokens.get(token)
    
    def validate_api_key(self, api_key: str) -> Optional[Dict[str, Any]]:
        """验证API密钥"""
        return self.api_keys.get(api_key)
    
    def get_user_info(self, credentials: HTTPAuthorizationCredentials) -> Dict[str, Any]:
        """获取用户信息"""
        if self.auth_method == AuthMethod.BEARER_TOKEN:
            user_info = self.validate_token(credentials.credentials)
            if not user_info:
                raise HTTPException(status_code=401, detail="无效的访问令牌")
            return user_info
        elif self.auth_method == AuthMethod.API_KEY:
            user_info = self.validate_api_key(credentials.credentials)
            if not user_info:
                raise HTTPException(status_code=401, detail="无效的API密钥")
            return user_info
        else:
            return {"user_id": "anonymous", "permissions": ["read"]}


class MetricsCollector:
    """指标收集器类"""
    
    def __init__(self):
        """初始化指标收集器"""
        self.metrics = ServiceMetrics()
        self.start_time = datetime.now()
        self.request_times: List[float] = []
    
    def record_request(self, success: bool, response_time: float):
        """记录请求指标"""
        self.metrics.total_requests += 1
        self.metrics.last_request_time = datetime.now()
        
        if success:
            self.metrics.successful_requests += 1
        else:
            self.metrics.failed_requests += 1
        
        self.request_times.append(response_time)
        if len(self.request_times) > 1000:  # 保持最近1000个请求的记录
            self.request_times.pop(0)
        
        # 计算平均响应时间
        if self.request_times:
            self.metrics.average_response_time = sum(self.request_times) / len(self.request_times)
        
        # 计算运行时间
        self.metrics.uptime = (datetime.now() - self.start_time).total_seconds()
    
    def get_metrics(self) -> Dict[str, Any]:
        """获取当前指标"""
        return {
            "total_requests": self.metrics.total_requests,
            "successful_requests": self.metrics.successful_requests,
            "failed_requests": self.metrics.failed_requests,
            "success_rate": (
                self.metrics.successful_requests / self.metrics.total_requests 
                if self.metrics.total_requests > 0 else 0
            ),
            "average_response_time": round(self.metrics.average_response_time, 3),
            "uptime_seconds": round(self.metrics.uptime, 2),
            "last_request_time": (
                self.metrics.last_request_time.isoformat() 
                if self.metrics.last_request_time else None
            )
        }


class LangServeApplication:
    """LangServe应用类"""
    
    def __init__(self, config: ServiceConfig):
        """初始化LangServe应用"""
        self.config = config
        self.app = FastAPI(
            title=config.name,
            description=config.description,
            version=config.version,
            docs_url="/docs" if config.enable_docs else None,
            redoc_url="/redoc" if config.enable_docs else None
        )
        
        # 初始化组件
        self.auth_manager = AuthenticationManager(config.auth_method)
        self.metrics_collector = MetricsCollector()
        self.security = HTTPBearer(auto_error=False) if config.auth_method != AuthMethod.NONE else None
        
        # 设置中间件
        self._setup_middleware()
        
        # 设置路由
        self._setup_routes()
        
        # 创建演示链
        self._setup_chains()
    
    def _setup_middleware(self):
        """设置中间件"""
        # CORS中间件
        if self.config.enable_cors:
            self.app.add_middleware(
                CORSMiddleware,
                allow_origins=["*"],
                allow_credentials=True,
                allow_methods=["*"],
                allow_headers=["*"],
            )
        
        # 请求日志中间件
        @self.app.middleware("http")
        async def log_requests(request: Request, call_next):
            start_time = time.time()
            request_id = str(uuid.uuid4())
            
            # 记录请求信息
            logger.info(f"请求开始 [{request_id}]: {request.method} {request.url}")
            
            try:
                response = await call_next(request)
                process_time = time.time() - start_time
                
                # 记录成功请求
                self.metrics_collector.record_request(True, process_time)
                logger.info(f"请求完成 [{request_id}]: {response.status_code} ({process_time:.3f}s)")
                
                # 添加响应头
                response.headers["X-Request-ID"] = request_id
                response.headers["X-Process-Time"] = str(process_time)
                
                return response
                
            except Exception as e:
                process_time = time.time() - start_time
                
                # 记录失败请求
                self.metrics_collector.record_request(False, process_time)
                logger.error(f"请求失败 [{request_id}]: {str(e)} ({process_time:.3f}s)")
                
                raise
    
    def _setup_routes(self):
        """设置路由"""
        
        @self.app.get("/")
        async def root():
            """根路径"""
            return {
                "service": self.config.name,
                "version": self.config.version,
                "description": self.config.description,
                "status": "running",
                "timestamp": datetime.now().isoformat()
            }
        
        @self.app.get("/health")
        async def health_check():
            """健康检查"""
            return {
                "status": "healthy",
                "service": self.config.name,
                "version": self.config.version,
                "timestamp": datetime.now().isoformat(),
                "uptime": self.metrics_collector.metrics.uptime
            }
        
        @self.app.get("/metrics")
        async def get_metrics():
            """获取服务指标"""
            return self.metrics_collector.get_metrics()
        
        @self.app.get("/info")
        async def get_info():
            """获取服务信息"""
            return {
                "name": self.config.name,
                "version": self.config.version,
                "description": self.config.description,
                "service_type": self.config.service_type.value,
                "auth_method": self.config.auth_method.value,
                "features": {
                    "docs_enabled": self.config.enable_docs,
                    "cors_enabled": self.config.enable_cors,
                    "authentication": self.config.auth_method != AuthMethod.NONE,
                    "streaming": True,
                    "async_support": True
                },
                "endpoints": {
                    "translation": "/translation",
                    "summarization": "/summarization",
                    "qa": "/qa",
                    "custom": "/custom"
                }
            }
    
    def _setup_chains(self):
        """设置LangChain链"""
        # 翻译链
        translation_prompt = ChatPromptTemplate.from_template(
            "请将以下文本翻译成中文: {text}"
        )
        translation_llm = MockLLM("translation-model")
        self.translation_chain = translation_prompt | translation_llm | StrOutputParser()
        
        # 总结链
        summarization_prompt = ChatPromptTemplate.from_template(
            "请总结以下文本的主要内容: {text}"
        )
        summarization_llm = MockLLM("summarization-model")
        self.summarization_chain = summarization_prompt | summarization_llm | StrOutputParser()
        
        # 问答链
        qa_prompt = ChatPromptTemplate.from_template(
            "基于以下上下文回答问题:\n上下文: {context}\n问题: {question}"
        )
        qa_llm = MockLLM("qa-model")
        self.qa_chain = qa_prompt | qa_llm | StrOutputParser()
        
        # 自定义链
        custom_prompt = ChatPromptTemplate.from_template(
            "处理以下请求: {request}"
        )
        custom_llm = MockLLM("custom-model")
        self.custom_chain = custom_prompt | custom_llm | StrOutputParser()
        
        # 添加LangServe路由
        add_routes(self.app, self.translation_chain, path="/translation")
        add_routes(self.app, self.summarization_chain, path="/summarization")
        add_routes(self.app, self.qa_chain, path="/qa")
        add_routes(self.app, self.custom_chain, path="/custom")
    
    def get_current_user(self, credentials: HTTPAuthorizationCredentials = Depends(lambda: None)):
        """获取当前用户（依赖注入）"""
        if self.config.auth_method == AuthMethod.NONE:
            return {"user_id": "anonymous", "permissions": ["read"]}
        
        if not credentials:
            raise HTTPException(status_code=401, detail="需要认证")
        
        return self.auth_manager.get_user_info(credentials)
    
    async def start_server(self):
        """启动服务器"""
        import uvicorn
        
        logger.info(f"启动 {self.config.name} 服务...")
        logger.info(f"服务地址: http://{self.config.host}:{self.config.port}")
        logger.info(f"API文档: http://{self.config.host}:{self.config.port}/docs")
        
        config = uvicorn.Config(
            app=self.app,
            host=self.config.host,
            port=self.config.port,
            log_level="info" if self.config.debug else "warning"
        )
        
        server = uvicorn.Server(config)
        await server.serve()


class LangServeClient:
    """LangServe客户端类"""
    
    def __init__(self, base_url: str, auth_token: Optional[str] = None):
        """初始化客户端"""
        self.base_url = base_url.rstrip('/')
        self.auth_token = auth_token
        self.session = None
    
    async def __aenter__(self):
        """异步上下文管理器入口"""
        import aiohttp
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器出口"""
        if self.session:
            await self.session.close()
    
    def _get_headers(self) -> Dict[str, str]:
        """获取请求头"""
        headers = {"Content-Type": "application/json"}
        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"
        return headers
    
    async def invoke_chain(self, chain_path: str, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """调用链式服务"""
        url = f"{self.base_url}{chain_path}/invoke"
        headers = self._get_headers()
        
        payload = {
            "input": input_data,
            "config": {},
            "kwargs": {}
        }
        
        async with self.session.post(url, json=payload, headers=headers) as response:
            if response.status == 200:
                return await response.json()
            else:
                error_text = await response.text()
                raise Exception(f"请求失败 ({response.status}): {error_text}")
    
    async def stream_chain(self, chain_path: str, input_data: Dict[str, Any]) -> AsyncGenerator[str, None]:
        """流式调用链式服务"""
        url = f"{self.base_url}{chain_path}/stream"
        headers = self._get_headers()
        
        payload = {
            "input": input_data,
            "config": {},
            "kwargs": {}
        }
        
        async with self.session.post(url, json=payload, headers=headers) as response:
            if response.status == 200:
                async for line in response.content:
                    if line:
                        try:
                            data = json.loads(line.decode('utf-8'))
                            if 'output' in data:
                                yield data['output']
                        except json.JSONDecodeError:
                            continue
            else:
                error_text = await response.text()
                raise Exception(f"流式请求失败 ({response.status}): {error_text}")
    
    async def get_service_info(self) -> Dict[str, Any]:
        """获取服务信息"""
        url = f"{self.base_url}/info"
        headers = self._get_headers()
        
        async with self.session.get(url, headers=headers) as response:
            if response.status == 200:
                return await response.json()
            else:
                error_text = await response.text()
                raise Exception(f"获取服务信息失败 ({response.status}): {error_text}")
    
    async def get_health_status(self) -> Dict[str, Any]:
        """获取健康状态"""
        url = f"{self.base_url}/health"
        headers = self._get_headers()
        
        async with self.session.get(url, headers=headers) as response:
            if response.status == 200:
                return await response.json()
            else:
                error_text = await response.text()
                raise Exception(f"获取健康状态失败 ({response.status}): {error_text}")


class LangServeBasicsDemo:
    """LangServe入门演示类"""
    
    def __init__(self):
        """初始化演示"""
        self.demo_configs = self._create_demo_configs()
        self.current_app = None
        self.demo_data = self._prepare_demo_data()
    
    def _create_demo_configs(self) -> Dict[str, ServiceConfig]:
        """创建演示配置"""
        return {
            "basic": ServiceConfig(
                name="LangServe基础演示",
                version="1.0.0",
                description="演示LangServe的基本功能和API接口",
                service_type=ServiceType.CHAIN,
                port=8000,
                debug=True,
                auth_method=AuthMethod.NONE
            ),
            "auth": ServiceConfig(
                name="LangServe认证演示",
                version="1.0.0",
                description="演示LangServe的认证和安全功能",
                service_type=ServiceType.CHAIN,
                port=8001,
                debug=True,
                auth_method=AuthMethod.BEARER_TOKEN
            ),
            "production": ServiceConfig(
                name="LangServe生产演示",
                version="1.0.0",
                description="演示LangServe的生产级配置",
                service_type=ServiceType.CHAIN,
                port=8002,
                debug=False,
                auth_method=AuthMethod.API_KEY,
                enable_docs=False
            )
        }
    
    def _prepare_demo_data(self) -> Dict[str, Any]:
        """准备演示数据"""
        return {
            "translation_examples": [
                {"text": "Hello, how are you today?"},
                {"text": "The weather is beautiful today."},
                {"text": "I love programming with Python."}
            ],
            "summarization_examples": [
                {
                    "text": "人工智能（AI）是计算机科学的一个分支，它试图理解智能的实质，并生产出一种新的能以人类智能相似的方式做出反应的智能机器。该领域的研究包括机器人、语言识别、图像识别、自然语言处理和专家系统等。"
                },
                {
                    "text": "LangChain是一个用于开发由语言模型驱动的应用程序的框架。它提供了一套工具、组件和接口，简化了创建由大型语言模型（LLM）和聊天模型驱动的应用程序的过程。"
                }
            ],
            "qa_examples": [
                {
                    "context": "LangServe是LangChain生态系统中的服务化框架，专门用于将LangChain应用部署为REST API服务。",
                    "question": "什么是LangServe？"
                },
                {
                    "context": "FastAPI是一个现代、快速的Web框架，用于构建API。它基于标准Python类型提示，具有自动API文档生成功能。",
                    "question": "FastAPI有什么特点？"
                }
            ]
        }
    
    def demo_service_configuration(self):
        """演示服务配置"""
        print("\n" + "="*60)
        print("🔧 LangServe服务配置演示")
        print("="*60)
        
        for config_name, config in self.demo_configs.items():
            print(f"\n🔹 {config_name.upper()} 配置:")
            print(f"   📝 名称: {config.name}")
            print(f"   🏷️ 版本: {config.version}")
            print(f"   📄 描述: {config.description}")
            print(f"   🔗 地址: http://{config.host}:{config.port}")
            print(f"   🔒 认证: {config.auth_method.value}")
            print(f"   📚 文档: {'启用' if config.enable_docs else '禁用'}")
            print(f"   🐛 调试: {'启用' if config.debug else '禁用'}")
    
    async def demo_basic_service(self):
        """演示基础服务"""
        print("\n" + "="*60)
        print("🚀 基础服务演示")
        print("="*60)
        
        config = self.demo_configs["basic"]
        app = LangServeApplication(config)
        
        print(f"\n✅ 服务配置完成:")
        print(f"   📝 服务名称: {config.name}")
        print(f"   🔗 服务地址: http://{config.host}:{config.port}")
        print(f"   📚 API文档: http://{config.host}:{config.port}/docs")
        print(f"   🏥 健康检查: http://{config.host}:{config.port}/health")
        
        print("\n📋 可用端点:")
        endpoints = [
            ("/translation", "翻译服务"),
            ("/summarization", "文本总结服务"),
            ("/qa", "问答服务"),
            ("/custom", "自定义服务")
        ]
        
        for endpoint, description in endpoints:
            print(f"   🔹 {endpoint}: {description}")
            print(f"      POST {endpoint}/invoke - 同步调用")
            print(f"      POST {endpoint}/stream - 流式调用")
        
        print("\n💡 提示: 在生产环境中运行以下命令启动服务:")
        print(f"   python -m uvicorn app:app --host {config.host} --port {config.port}")
    
    async def demo_client_integration(self):
        """演示客户端集成"""
        print("\n" + "="*60)
        print("🔌 客户端集成演示")
        print("="*60)
        
        # 模拟客户端调用
        base_url = "http://localhost:8000"
        
        print(f"\n📡 客户端配置:")
        print(f"   🔗 服务地址: {base_url}")
        print(f"   🔒 认证方式: 无需认证")
        
        print("\n🔄 模拟API调用:")
        
        # 翻译服务调用示例
        print("\n1️⃣ 翻译服务调用:")
        for i, example in enumerate(self.demo_data["translation_examples"][:2], 1):
            print(f"\n   示例 {i}:")
            print(f"   📤 请求: POST /translation/invoke")
            print(f"   📋 数据: {json.dumps(example, ensure_ascii=False)}")
            print(f"   📥 响应: {{\"output\": \"[translation-model] 这是一个翻译服务的演示响应。 输入内容: {example['text'][:30]}...\"}}")
        
        # 总结服务调用示例
        print("\n2️⃣ 总结服务调用:")
        example = self.demo_data["summarization_examples"][0]
        print(f"   📤 请求: POST /summarization/invoke")
        print(f"   📋 数据: {json.dumps({'text': example['text'][:50] + '...'}, ensure_ascii=False)}")
        print(f"   📥 响应: {{\"output\": \"[summarization-model] 这是一个文本总结服务的演示响应。\"}}")
        
        # 问答服务调用示例
        print("\n3️⃣ 问答服务调用:")
        example = self.demo_data["qa_examples"][0]
        print(f"   📤 请求: POST /qa/invoke")
        print(f"   📋 数据: {json.dumps(example, ensure_ascii=False)}")
        print(f"   📥 响应: {{\"output\": \"[qa-model] 这是一个问答服务的演示响应。\"}}")
        
        print("\n💡 客户端代码示例:")
        client_code = '''
# Python客户端示例
import aiohttp
import asyncio

async def call_langserve_api():
    async with aiohttp.ClientSession() as session:
        # 调用翻译服务
        url = "http://localhost:8000/translation/invoke"
        data = {"input": {"text": "Hello World"}, "config": {}}
        
        async with session.post(url, json=data) as response:
            result = await response.json()
            print(f"翻译结果: {result['output']}")

# 运行客户端
asyncio.run(call_langserve_api())
        '''
        print(client_code)
    
    def demo_authentication_security(self):
        """演示认证和安全"""
        print("\n" + "="*60)
        print("🔒 认证和安全演示")
        print("="*60)
        
        auth_config = self.demo_configs["auth"]
        
        print(f"\n🔐 认证配置:")
        print(f"   🏷️ 认证方式: {auth_config.auth_method.value}")
        print(f"   🔗 服务地址: http://{auth_config.host}:{auth_config.port}")
        
        print("\n🎫 有效令牌:")
        tokens = {
            "demo-token-123": {"用户": "demo_user", "权限": ["read", "write"]},
            "admin-token-456": {"用户": "admin_user", "权限": ["read", "write", "admin"]}
        }
        
        for token, info in tokens.items():
            print(f"   🔹 {token}")
            print(f"      👤 用户: {info['用户']}")
            print(f"      🛡️ 权限: {', '.join(info['权限'])}")
        
        print("\n📡 认证请求示例:")
        print("   📤 请求头: Authorization: Bearer demo-token-123")
        print("   📤 请求: POST /translation/invoke")
        print("   📋 数据: {\"input\": {\"text\": \"Hello\"}, \"config\": {}}")
        print("   📥 响应: {\"output\": \"翻译结果...\"}")
        
        print("\n❌ 无效认证示例:")
        print("   📤 请求头: Authorization: Bearer invalid-token")
        print("   📥 响应: {\"detail\": \"无效的访问令牌\", \"status_code\": 401}")
        
        print("\n🛡️ 安全最佳实践:")
        security_practices = [
            "使用HTTPS加密传输",
            "定期轮换访问令牌",
            "实施速率限制",
            "记录访问日志",
            "验证输入数据",
            "隐藏敏感信息"
        ]
        
        for i, practice in enumerate(security_practices, 1):
            print(f"   {i}. {practice}")
    
    def demo_streaming_responses(self):
        """演示流式响应"""
        print("\n" + "="*60)
        print("🌊 流式响应演示")
        print("="*60)
        
        print("\n📡 流式API调用:")
        print("   📤 请求: POST /translation/stream")
        print("   📋 数据: {\"input\": {\"text\": \"Hello World\"}, \"config\": {}}")
        print("   📥 流式响应:")
        
        # 模拟流式响应
        response_chunks = [
            '[translation-model]',
            '这是一个',
            '翻译服务的',
            '演示响应。',
            '输入内容:',
            'Hello',
            'World...'
        ]
        
        for i, chunk in enumerate(response_chunks):
            print(f"   📦 块 {i+1}: {chunk}")
        
        print("\n💡 流式响应的优势:")
        advantages = [
            "实时反馈，提升用户体验",
            "减少首字节时间(TTFB)",
            "支持长文本生成",
            "降低内存使用",
            "支持中断和取消"
        ]
        
        for i, advantage in enumerate(advantages, 1):
            print(f"   {i}. {advantage}")
        
        print("\n🔧 客户端流式处理示例:")
        streaming_code = '''
# 流式客户端示例
async def stream_translation(text):
    url = "http://localhost:8000/translation/stream"
    data = {"input": {"text": text}, "config": {}}
    
    async with aiohttp.ClientSession() as session:
        async with session.post(url, json=data) as response:
            async for line in response.content:
                if line:
                    chunk = json.loads(line.decode('utf-8'))
                    if 'output' in chunk:
                        print(chunk['output'], end='', flush=True)
        '''
        print(streaming_code)
    
    def demo_monitoring_metrics(self):
        """演示监控和指标"""
        print("\n" + "="*60)
        print("📊 监控和指标演示")
        print("="*60)
        
        # 模拟指标数据
        metrics = {
            "total_requests": 1250,
            "successful_requests": 1198,
            "failed_requests": 52,
            "success_rate": 0.958,
            "average_response_time": 0.245,
            "uptime_seconds": 86400,
            "last_request_time": "2024-01-15T10:30:45"
        }
        
        print("\n📈 服务指标:")
        print(f"   📊 总请求数: {metrics['total_requests']}")
        print(f"   ✅ 成功请求: {metrics['successful_requests']}")
        print(f"   ❌ 失败请求: {metrics['failed_requests']}")
        print(f"   📈 成功率: {metrics['success_rate']:.1%}")
        print(f"   ⏱️ 平均响应时间: {metrics['average_response_time']}秒")
        print(f"   🕐 运行时间: {metrics['uptime_seconds']/3600:.1f}小时")
        print(f"   🕒 最后请求: {metrics['last_request_time']}")
        
        print("\n🔍 监控端点:")
        monitoring_endpoints = [
            ("/health", "健康检查"),
            ("/metrics", "服务指标"),
            ("/info", "服务信息")
        ]
        
        for endpoint, description in monitoring_endpoints:
            print(f"   🔹 GET {endpoint}: {description}")
        
        print("\n📊 指标收集示例:")
        metrics_code = '''
# 获取服务指标
async def get_service_metrics():
    async with aiohttp.ClientSession() as session:
        async with session.get("http://localhost:8000/metrics") as response:
            metrics = await response.json()
            print(f"成功率: {metrics['success_rate']:.1%}")
            print(f"平均响应时间: {metrics['average_response_time']}秒")
        '''
        print(metrics_code)
    
    def demo_deployment_best_practices(self):
        """演示部署最佳实践"""
        print("\n" + "="*60)
        print("🚀 部署最佳实践演示")
        print("="*60)
        
        print("\n🐳 Docker部署:")
        dockerfile_content = '''
# Dockerfile示例
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
EXPOSE 8000

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
        '''
        print(dockerfile_content)
        
        print("\n☸️ Kubernetes部署:")
        k8s_config = '''
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: langserve-app
spec:
  replicas: 3
  selector:
    matchLabels:
      app: langserve-app
  template:
    metadata:
      labels:
        app: langserve-app
    spec:
      containers:
      - name: langserve
        image: langserve-app:latest
        ports:
        - containerPort: 8000
        env:
        - name: PORT
          value: "8000"
        '''
        print(k8s_config)
        
        print("\n🔧 生产配置建议:")
        production_tips = [
            "使用环境变量管理配置",
            "启用日志记录和监控",
            "配置健康检查",
            "设置资源限制",
            "使用负载均衡器",
            "配置自动扩缩容",
            "实施安全策略",
            "定期备份数据"
        ]
        
        for i, tip in enumerate(production_tips, 1):
            print(f"   {i}. {tip}")
    
    async def run_comprehensive_demo(self):
        """运行完整演示"""
        print("🏗️ LangServe入门完整演示")
        print("="*80)
        
        try:
            # 1. 服务配置演示
            self.demo_service_configuration()
            
            # 2. 基础服务演示
            await self.demo_basic_service()
            
            # 3. 客户端集成演示
            await self.demo_client_integration()
            
            # 4. 认证安全演示
            self.demo_authentication_security()
            
            # 5. 流式响应演示
            self.demo_streaming_responses()
            
            # 6. 监控指标演示
            self.demo_monitoring_metrics()
            
            # 7. 部署最佳实践演示
            self.demo_deployment_best_practices()
            
            print("\n" + "="*80)
            print("🎉 LangServe入门演示完成!")
            print("="*80)
            
            print("\n📚 下一步学习建议:")
            next_steps = [
                "深入学习FastAPI框架",
                "掌握异步编程模式",
                "了解容器化部署",
                "学习监控和运维",
                "探索高级功能"
            ]
            
            for i, step in enumerate(next_steps, 1):
                print(f"   {i}. {step}")
                
        except Exception as e:
            print(f"\n❌ 演示过程中发生错误: {str(e)}")
            import traceback
            traceback.print_exc()


def interactive_demo():
    """交互式演示函数"""
    print("🏗️ LangServe入门交互式演示")
    print("="*60)
    
    demo = LangServeBasicsDemo()
    
    while True:
        print("\n📋 可用演示选项:")
        print("1. 服务配置演示")
        print("2. 基础服务演示")
        print("3. 客户端集成演示")
        print("4. 认证安全演示")
        print("5. 流式响应演示")
        print("6. 监控指标演示")
        print("7. 部署最佳实践演示")
        print("8. 运行完整演示")
        print("0. 退出")
        
        try:
            choice = input("\n请选择演示选项 (0-8): ").strip()
            
            if choice == "0":
                print("\n👋 感谢使用LangServe入门演示!")
                break
            elif choice == "1":
                demo.demo_service_configuration()
            elif choice == "2":
                asyncio.run(demo.demo_basic_service())
            elif choice == "3":
                asyncio.run(demo.demo_client_integration())
            elif choice == "4":
                demo.demo_authentication_security()
            elif choice == "5":
                demo.demo_streaming_responses()
            elif choice == "6":
                demo.demo_monitoring_metrics()
            elif choice == "7":
                demo.demo_deployment_best_practices()
            elif choice == "8":
                asyncio.run(demo.run_comprehensive_demo())
            else:
                print("\n❌ 无效选择，请重新输入")
                
        except KeyboardInterrupt:
            print("\n\n👋 演示已中断")
            break
        except Exception as e:
            print(f"\n❌ 发生错误: {str(e)}")


if __name__ == "__main__":
    # 设置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 运行交互式演示
    interactive_demo()