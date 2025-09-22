"""API路由模块

本模块包含所有HTTP API路由的定义和配置。
提供RESTful API接口，支持用户管理、文档处理、知识库操作、对话交互等核心功能。

主要组件:
- auth: 认证和授权相关API
- users: 用户管理API
- documents: 文档管理API
- knowledge: 知识库管理API
- chat: 对话交互API
- health: 健康检查API
"""

from .auth import router as auth_router
from .users import router as users_router
from .documents import router as documents_router
from .knowledge import router as knowledge_router
from .chat import router as chat_router
from .health import router as health_router

__all__ = [
    "auth_router",
    "users_router", 
    "documents_router",
    "knowledge_router",
    "chat_router",
    "health_router"
]