# 第1章：LangServe入门

## 学习目标

- 理解LangServe的核心概念和架构
- 掌握LangServe的安装和配置
- 学会创建第一个LangServe应用
- 了解API接口的基本使用方法

## 1. LangServe概述

### 1.1 什么是LangServe

LangServe是LangChain生态系统中的服务化框架，专门用于将LangChain应用部署为REST API服务。它基于FastAPI构建，提供了高性能、易用的服务化解决方案。

### 1.2 核心特性

- **快速部署**: 几行代码即可将LangChain链部署为API
- **自动文档**: 自动生成OpenAPI文档和交互式API界面
- **流式响应**: 支持实时流式输出
- **异步处理**: 基于FastAPI的异步处理能力
- **类型安全**: 完整的类型提示和验证
- **可扩展性**: 支持中间件、认证、监控等扩展

### 1.3 架构组件

```python
"""
LangServe核心架构组件
提供服务化框架的基础类型定义和枚举
"""

from enum import Enum
from typing import Dict, Any, Optional, List, Union
from dataclasses import dataclass
from datetime import datetime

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
    timestamp: datetime                # 请求时间戳
    client_ip: str                     # 客户端IP
    user_agent: str                    # 用户代理
    auth_user: Optional[str] = None    # 认证用户
    session_id: Optional[str] = None   # 会话ID

@dataclass
class ServiceMetrics:
    """服务指标数据类"""
    total_requests: int = 0            # 总请求数
    successful_requests: int = 0       # 成功请求数
    failed_requests: int = 0           # 失败请求数
    average_response_time: float = 0.0 # 平均响应时间
    active_connections: int = 0        # 活跃连接数
    uptime: float = 0.0               # 运行时间
    memory_usage: float = 0.0         # 内存使用量
    cpu_usage: float = 0.0            # CPU使用率
```

## 2. 环境搭建

### 2.1 安装LangServe

```bash
# 基础安装
pip install langserve

# 完整安装（包含所有可选依赖）
pip install "langserve[all]"

# 开发环境安装
pip install "langserve[dev]"
```

### 2.2 依赖管理

```python
# requirements.txt
langserve>=0.0.30
langchain>=0.1.0
fastapi>=0.104.0
uvicorn[standard]>=0.24.0
pydantic>=2.0.0
python-multipart>=0.0.6
sse-starlette>=1.6.5
```

### 2.3 基础服务类

```python
"""
LangServe基础服务类
提供服务创建、配置和管理的核心功能
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Callable
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from langchain.schema.runnable import Runnable
from langserve import add_routes
import uvicorn
import logging
import time
import uuid
from datetime import datetime

class BaseService(ABC):
    """LangServe基础服务抽象类"""
    
    def __init__(self, config: ServiceConfig):
        """
        初始化基础服务
        
        Args:
            config: 服务配置
        """
        self.config = config
        self.app = FastAPI(
            title=config.name,
            version=config.version,
            description=config.description,
            docs_url="/docs" if config.enable_docs else None,
            redoc_url="/redoc" if config.enable_docs else None
        )
        self.metrics = ServiceMetrics()
        self.start_time = time.time()
        
        # 配置CORS
        if config.enable_cors:
            self.app.add_middleware(
                CORSMiddleware,
                allow_origins=["*"],
                allow_credentials=True,
                allow_methods=["*"],
                allow_headers=["*"],
            )
        
        # 添加中间件
        self._setup_middleware()
        
        # 添加基础路由
        self._setup_routes()
        
        # 设置日志
        self._setup_logging()
    
    def _setup_middleware(self):
        """设置中间件"""
        @self.app.middleware("http")
        async def metrics_middleware(request: Request, call_next):
            start_time = time.time()
            
            # 更新指标
            self.metrics.total_requests += 1
            self.metrics.active_connections += 1
            
            try:
                response = await call_next(request)
                self.metrics.successful_requests += 1
                return response
            except Exception as e:
                self.metrics.failed_requests += 1
                raise e
            finally:
                # 更新响应时间
                response_time = time.time() - start_time
                self.metrics.average_response_time = (
                    (self.metrics.average_response_time * (self.metrics.total_requests - 1) + response_time)
                    / self.metrics.total_requests
                )
                self.metrics.active_connections -= 1
    
    def _setup_routes(self):
        """设置基础路由"""
        @self.app.get("/health")
        async def health_check():
            """健康检查接口"""
            return {
                "status": "healthy",
                "service": self.config.name,
                "version": self.config.version,
                "timestamp": datetime.now().isoformat()
            }
        
        @self.app.get("/metrics")
        async def get_metrics():
            """获取服务指标"""
            self.metrics.uptime = time.time() - self.start_time
            return {
                "total_requests": self.metrics.total_requests,
                "successful_requests": self.metrics.successful_requests,
                "failed_requests": self.metrics.failed_requests,
                "success_rate": (
                    self.metrics.successful_requests / self.metrics.total_requests
                    if self.metrics.total_requests > 0 else 0
                ),
                "average_response_time": self.metrics.average_response_time,
                "active_connections": self.metrics.active_connections,
                "uptime": self.metrics.uptime
            }
        
        @self.app.get("/info")
        async def get_service_info():
            """获取服务信息"""
            return {
                "name": self.config.name,
                "version": self.config.version,
                "description": self.config.description,
                "service_type": self.config.service_type.value,
                "auth_method": self.config.auth_method.value,
                "docs_enabled": self.config.enable_docs,
                "cors_enabled": self.config.enable_cors
            }
    
    def _setup_logging(self):
        """设置日志"""
        logging.basicConfig(
            level=logging.DEBUG if self.config.debug else logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(self.config.name)
    
    @abstractmethod
    def setup_service(self):
        """设置具体服务逻辑（子类实现）"""
        pass
    
    def add_chain_route(self, 
                       chain: Runnable, 
                       path: str = "/chain",
                       **kwargs):
        """添加链式路由"""
        add_routes(self.app, chain, path=path, **kwargs)
        self.logger.info(f"Added chain route: {path}")
    
    def run(self):
        """运行服务"""
        self.setup_service()
        self.logger.info(f"Starting {self.config.name} on {self.config.host}:{self.config.port}")
        
        uvicorn.run(
            self.app,
            host=self.config.host,
            port=self.config.port,
            log_level="debug" if self.config.debug else "info"
        )

class SimpleChainService(BaseService):
    """简单链式服务实现"""
    
    def __init__(self, config: ServiceConfig, chain: Runnable):
        """
        初始化简单链式服务
        
        Args:
            config: 服务配置
            chain: LangChain链对象
        """
        super().__init__(config)
        self.chain = chain
    
    def setup_service(self):
        """设置链式服务"""
        # 添加主要的链式路由
        self.add_chain_route(
            self.chain,
            path="/chain",
            enable_feedback_endpoint=True,
            enable_public_trace_link_endpoint=True
        )
        
        # 添加自定义路由
        @self.app.post("/invoke")
        async def invoke_chain(request: Dict[str, Any]):
            """调用链式处理"""
            try:
                result = await self.chain.ainvoke(request)
                return {"result": result, "status": "success"}
            except Exception as e:
                self.logger.error(f"Chain invocation failed: {str(e)}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.app.post("/stream")
        async def stream_chain(request: Dict[str, Any]):
            """流式调用链式处理"""
            async def generate():
                try:
                    async for chunk in self.chain.astream(request):
                        yield f"data: {chunk}\n\n"
                except Exception as e:
                    self.logger.error(f"Chain streaming failed: {str(e)}")
                    yield f"data: {{\"error\": \"{str(e)}\"}}\n\n"
            
            return StreamingResponse(
                generate(),
                media_type="text/plain",
                headers={"Cache-Control": "no-cache"}
            )
```

## 3. 第一个LangServe应用

### 3.1 创建简单的聊天服务

```python
"""
第一个LangServe应用示例
创建一个简单的聊天服务
"""

from langchain.llms import OpenAI
from langchain.prompts import ChatPromptTemplate
from langchain.schema.runnable import RunnablePassthrough
from langchain.schema.output_parser import StrOutputParser

def create_chat_service():
    """创建聊天服务"""
    
    # 创建提示模板
    prompt = ChatPromptTemplate.from_template(
        "你是一个友好的AI助手。请回答用户的问题：{question}"
    )
    
    # 创建LLM
    llm = OpenAI(temperature=0.7)
    
    # 创建链
    chain = (
        {"question": RunnablePassthrough()}
        | prompt
        | llm
        | StrOutputParser()
    )
    
    # 创建服务配置
    config = ServiceConfig(
        name="ChatService",
        version="1.0.0",
        description="简单的AI聊天服务",
        service_type=ServiceType.CHAIN,
        port=8000,
        debug=True
    )
    
    # 创建服务
    service = SimpleChainService(config, chain)
    
    return service

if __name__ == "__main__":
    # 创建并运行服务
    service = create_chat_service()
    service.run()
```

### 3.2 使用FastAPI原生方式

```python
"""
使用FastAPI原生方式创建LangServe应用
提供更多的自定义控制
"""

from fastapi import FastAPI
from langserve import add_routes
from langchain.llms import OpenAI
from langchain.prompts import PromptTemplate

# 创建FastAPI应用
app = FastAPI(
    title="My LangServe App",
    version="1.0.0",
    description="使用FastAPI原生方式的LangServe应用"
)

# 创建链
template = "告诉我关于{topic}的有趣事实"
prompt = PromptTemplate.from_template(template)
llm = OpenAI()
chain = prompt | llm

# 添加路由
add_routes(
    app,
    chain,
    path="/facts",
    enable_feedback_endpoint=True,
    enable_public_trace_link_endpoint=True,
)

# 添加自定义路由
@app.get("/")
async def root():
    return {"message": "欢迎使用LangServe应用！"}

@app.get("/health")
async def health():
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

## 4. API使用方法

### 4.1 REST API调用

```python
"""
LangServe API客户端示例
演示如何调用LangServe API
"""

import requests
import json
from typing import Dict, Any, Iterator

class LangServeClient:
    """LangServe API客户端"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        """
        初始化客户端
        
        Args:
            base_url: 服务基础URL
        """
        self.base_url = base_url.rstrip('/')
        self.session = requests.Session()
    
    def invoke(self, input_data: Dict[str, Any], path: str = "/chain") -> Dict[str, Any]:
        """同步调用API"""
        url = f"{self.base_url}{path}/invoke"
        response = self.session.post(
            url,
            json={"input": input_data}
        )
        response.raise_for_status()
        return response.json()
    
    def stream(self, input_data: Dict[str, Any], path: str = "/chain") -> Iterator[str]:
        """流式调用API"""
        url = f"{self.base_url}{path}/stream"
        response = self.session.post(
            url,
            json={"input": input_data},
            stream=True
        )
        response.raise_for_status()
        
        for line in response.iter_lines():
            if line:
                decoded_line = line.decode('utf-8')
                if decoded_line.startswith('data: '):
                    yield decoded_line[6:]  # 移除'data: '前缀
    
    def batch(self, inputs: list, path: str = "/chain") -> list:
        """批量调用API"""
        url = f"{self.base_url}{path}/batch"
        response = self.session.post(
            url,
            json={"inputs": inputs}
        )
        response.raise_for_status()
        return response.json()
    
    def get_health(self) -> Dict[str, Any]:
        """获取健康状态"""
        url = f"{self.base_url}/health"
        response = self.session.get(url)
        response.raise_for_status()
        return response.json()
    
    def get_metrics(self) -> Dict[str, Any]:
        """获取服务指标"""
        url = f"{self.base_url}/metrics"
        response = self.session.get(url)
        response.raise_for_status()
        return response.json()

# 使用示例
if __name__ == "__main__":
    client = LangServeClient()
    
    # 检查服务健康状态
    health = client.get_health()
    print(f"服务状态: {health}")
    
    # 同步调用
    result = client.invoke({"question": "什么是人工智能？"})
    print(f"同步调用结果: {result}")
    
    # 流式调用
    print("流式调用结果:")
    for chunk in client.stream({"question": "解释机器学习的基本概念"}):
        print(chunk, end="")
    
    # 批量调用
    batch_inputs = [
        {"question": "什么是深度学习？"},
        {"question": "什么是神经网络？"}
    ]
    batch_results = client.batch(batch_inputs)
    print(f"\n批量调用结果: {batch_results}")
```

### 4.2 使用LangChain客户端

```python
"""
使用LangChain RemoteRunnable客户端
提供更原生的LangChain集成
"""

from langserve import RemoteRunnable

# 创建远程可运行对象
remote_chain = RemoteRunnable("http://localhost:8000/chain/")

# 同步调用
result = remote_chain.invoke({"question": "什么是LangServe？"})
print(f"结果: {result}")

# 异步调用
import asyncio

async def async_example():
    result = await remote_chain.ainvoke({"question": "LangServe有什么优势？"})
    print(f"异步结果: {result}")
    
    # 流式调用
    async for chunk in remote_chain.astream({"question": "如何部署LangServe？"}):
        print(chunk, end="")

# 运行异步示例
asyncio.run(async_example())
```

## 5. 实践练习

### 5.1 创建翻译服务

```python
"""
练习：创建一个翻译服务
"""

from langchain.llms import OpenAI
from langchain.prompts import PromptTemplate
from langchain.schema.runnable import RunnablePassthrough

def create_translation_service():
    """创建翻译服务"""
    
    # 创建翻译提示模板
    prompt = PromptTemplate.from_template(
        "请将以下{source_lang}文本翻译成{target_lang}：\n\n{text}\n\n翻译结果："
    )
    
    # 创建LLM
    llm = OpenAI(temperature=0.3)
    
    # 创建翻译链
    translation_chain = prompt | llm
    
    # 创建服务配置
    config = ServiceConfig(
        name="TranslationService",
        version="1.0.0",
        description="AI翻译服务",
        service_type=ServiceType.CHAIN,
        port=8001
    )
    
    # 创建服务
    service = SimpleChainService(config, translation_chain)
    
    return service

if __name__ == "__main__":
    service = create_translation_service()
    service.run()
```

### 5.2 测试翻译服务

```python
"""
测试翻译服务
"""

client = LangServeClient("http://localhost:8001")

# 测试中英翻译
result = client.invoke({
    "source_lang": "中文",
    "target_lang": "英文",
    "text": "你好，世界！"
})
print(f"翻译结果: {result}")
```

## 6. 总结

### 6.1 核心要点

1. **LangServe基础**
   - LangServe是基于FastAPI的服务化框架
   - 提供自动API文档和类型验证
   - 支持同步、异步和流式调用

2. **服务创建**
   - 使用`add_routes`快速添加链式路由
   - 支持自定义FastAPI应用
   - 提供丰富的配置选项

3. **API调用**
   - REST API调用方式
   - LangChain RemoteRunnable集成
   - 支持批量和流式处理

### 6.2 最佳实践

1. **服务设计**
   - 合理设计API接口
   - 添加健康检查和指标监控
   - 实现适当的错误处理

2. **性能优化**
   - 使用异步处理提高并发性能
   - 实现请求缓存机制
   - 合理设置超时时间

3. **安全考虑**
   - 添加认证和授权机制
   - 实现请求限流
   - 验证输入数据

### 6.3 下一步学习

- 学习服务架构设计
- 掌握异步处理和流式响应
- 了解认证和安全机制
- 学习监控和日志管理