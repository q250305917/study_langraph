#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
对话服务模块

本模块提供对话相关的业务逻辑：
1. 对话会话管理
2. 消息发送和接收
3. AI问答处理
4. 上下文管理
5. 对话历史记录

Author: Assistant
Date: 2024
"""

import uuid
import json
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any, AsyncGenerator

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, desc
from fastapi import HTTPException, status
import openai

from ..core.config import get_settings
from ..core.logging import get_logger
from ..core.cache import get_cache_manager
from ..core.exceptions import (
    ValidationError, ResourceNotFoundError, ResourceConflictError,
    ExternalServiceError, ProcessingError, RateLimitError
)
from ..models.database import Conversation, Message, MessageType, User, Knowledge
from ..models.schemas import (
    ConversationCreate, ConversationResponse, ConversationUpdate,
    MessageCreate, MessageResponse, ChatRequest, ChatResponse,
    ChatStreamResponse, ConversationStats
)
from .knowledge_service import get_knowledge_service

logger = get_logger(__name__)
settings = get_settings()
cache_manager = get_cache_manager()


class AIProvider:
    """
    AI服务提供商基类
    
    定义AI服务的通用接口
    """
    
    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        model: str = None,
        temperature: float = 0.7,
        max_tokens: int = None,
        stream: bool = False
    ) -> Any:
        """
        聊天完成接口
        
        Args:
            messages: 消息列表
            model: 模型名称
            temperature: 温度参数
            max_tokens: 最大令牌数
            stream: 是否流式输出
            
        Returns:
            Any: 响应结果
        """
        raise NotImplementedError
    
    async def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        获取文本嵌入向量
        
        Args:
            texts: 文本列表
            
        Returns:
            List[List[float]]: 嵌入向量列表
        """
        raise NotImplementedError


class OpenAIProvider(AIProvider):
    """
    OpenAI服务提供商
    
    实现OpenAI API的调用
    """
    
    def __init__(self):
        """
        初始化OpenAI客户端
        """
        self.client = openai.AsyncOpenAI(
            api_key=settings.ai.openai_api_key,
            base_url=settings.ai.openai_base_url
        )
        self.logger = logger
    
    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        model: str = None,
        temperature: float = 0.7,
        max_tokens: int = None,
        stream: bool = False
    ) -> Any:
        """
        OpenAI聊天完成
        
        Args:
            messages: 消息列表
            model: 模型名称
            temperature: 温度参数
            max_tokens: 最大令牌数
            stream: 是否流式输出
            
        Returns:
            Any: OpenAI响应
        """
        try:
            response = await self.client.chat.completions.create(
                model=model or settings.ai.chat_model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=stream
            )
            return response
            
        except openai.RateLimitError as e:
            self.logger.warning(f"OpenAI API限流: {str(e)}")
            raise RateLimitError("AI服务请求过于频繁，请稍后再试")
        except openai.APIError as e:
            self.logger.error(f"OpenAI API错误: {str(e)}")
            raise ExternalServiceError(f"AI服务错误: {str(e)}")
        except Exception as e:
            self.logger.error(f"OpenAI调用失败: {str(e)}")
            raise ExternalServiceError(f"AI服务调用失败: {str(e)}")
    
    async def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        获取OpenAI嵌入向量
        
        Args:
            texts: 文本列表
            
        Returns:
            List[List[float]]: 嵌入向量列表
        """
        try:
            response = await self.client.embeddings.create(
                model=settings.ai.embedding_model,
                input=texts
            )
            return [embedding.embedding for embedding in response.data]
            
        except Exception as e:
            self.logger.error(f"获取嵌入向量失败: {str(e)}")
            raise ExternalServiceError(f"获取嵌入向量失败: {str(e)}")


class ContextManager:
    """
    上下文管理器
    
    管理对话上下文和记忆
    """
    
    def __init__(self, max_context_length: int = 4000):
        """
        初始化上下文管理器
        
        Args:
            max_context_length: 最大上下文长度
        """
        self.max_context_length = max_context_length
        self.cache_manager = cache_manager
    
    async def get_conversation_context(
        self,
        conversation_id: uuid.UUID,
        db: Session,
        max_messages: int = 10
    ) -> List[Dict[str, str]]:
        """
        获取对话上下文
        
        Args:
            conversation_id: 对话ID
            db: 数据库会话
            max_messages: 最大消息数量
            
        Returns:
            List[Dict[str, str]]: 上下文消息列表
        """
        try:
            # 尝试从缓存获取
            cache_key = f"conversation_context:{conversation_id}"
            cached_context = await self.cache_manager.get(cache_key)
            
            if cached_context:
                return json.loads(cached_context)
            
            # 从数据库获取最近的消息
            messages = db.query(Message).filter(
                Message.conversation_id == conversation_id
            ).order_by(desc(Message.created_at)).limit(max_messages).all()
            
            # 构建上下文
            context = []
            total_length = 0
            
            for message in reversed(messages):
                role = "user" if message.type == MessageType.USER else "assistant"
                content = message.content
                
                # 检查长度限制
                if total_length + len(content) > self.max_context_length:
                    break
                
                context.append({
                    "role": role,
                    "content": content
                })
                total_length += len(content)
            
            # 缓存上下文
            await self.cache_manager.set(
                cache_key,
                json.dumps(context),
                expire=300  # 5分钟过期
            )
            
            return context
            
        except Exception as e:
            logger.error(f"获取对话上下文失败: {str(e)}")
            return []
    
    async def add_message_to_context(
        self,
        conversation_id: uuid.UUID,
        role: str,
        content: str
    ):
        """
        添加消息到上下文缓存
        
        Args:
            conversation_id: 对话ID
            role: 角色（user/assistant）
            content: 消息内容
        """
        try:
            cache_key = f"conversation_context:{conversation_id}"
            
            # 获取当前上下文
            cached_context = await self.cache_manager.get(cache_key)
            context = json.loads(cached_context) if cached_context else []
            
            # 添加新消息
            context.append({
                "role": role,
                "content": content
            })
            
            # 检查长度限制
            total_length = sum(len(msg["content"]) for msg in context)
            while total_length > self.max_context_length and len(context) > 1:
                removed = context.pop(0)
                total_length -= len(removed["content"])
            
            # 更新缓存
            await self.cache_manager.set(
                cache_key,
                json.dumps(context),
                expire=300
            )
            
        except Exception as e:
            logger.error(f"添加消息到上下文失败: {str(e)}")
    
    async def clear_conversation_context(self, conversation_id: uuid.UUID):
        """
        清除对话上下文缓存
        
        Args:
            conversation_id: 对话ID
        """
        cache_key = f"conversation_context:{conversation_id}"
        await self.cache_manager.delete(cache_key)


class RAGProcessor:
    """
    RAG（检索增强生成）处理器
    
    结合知识库检索和AI生成
    """
    
    def __init__(self):
        """
        初始化RAG处理器
        """
        self.knowledge_service = get_knowledge_service()
        self.logger = logger
    
    async def retrieve_relevant_documents(
        self,
        query: str,
        knowledge_base_id: uuid.UUID,
        user_id: uuid.UUID,
        db: Session,
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """
        检索相关文档
        
        Args:
            query: 查询文本
            knowledge_base_id: 知识库ID
            user_id: 用户ID
            db: 数据库会话
            top_k: 返回文档数量
            
        Returns:
            List[Dict[str, Any]]: 相关文档列表
        """
        try:
            from ..models.schemas import VectorSearchRequest
            
            search_request = VectorSearchRequest(
                knowledge_base_id=knowledge_base_id,
                query=query,
                top_k=top_k,
                score_threshold=0.7
            )
            
            search_result = await self.knowledge_service.search_knowledge_base(
                search_request=search_request,
                user_id=user_id,
                db=db
            )
            
            return search_result.results
            
        except Exception as e:
            self.logger.error(f"检索相关文档失败: {str(e)}")
            return []
    
    def build_rag_prompt(
        self,
        query: str,
        relevant_docs: List[Dict[str, Any]],
        conversation_context: List[Dict[str, str]] = None
    ) -> List[Dict[str, str]]:
        """
        构建RAG提示词
        
        Args:
            query: 用户查询
            relevant_docs: 相关文档
            conversation_context: 对话上下文
            
        Returns:
            List[Dict[str, str]]: 构建的消息列表
        """
        # 构建系统提示
        system_prompt = """你是一个智能助手，能够基于提供的文档内容回答用户问题。

请遵循以下规则：
1. 优先使用提供的文档内容来回答问题
2. 如果文档中没有相关信息，请明确说明
3. 回答要准确、简洁、有帮助
4. 可以引用文档中的具体内容
5. 保持友好和专业的语调
"""
        
        # 构建文档上下文
        if relevant_docs:
            doc_context = "\n\n参考文档：\n"
            for i, doc in enumerate(relevant_docs, 1):
                doc_context += f"\n文档{i}（来源：{doc.get('document_title', '未知')}）：\n"
                doc_context += doc.get('content', '')[:500] + "\n"
            
            system_prompt += doc_context
        
        # 构建消息列表
        messages = [{"role": "system", "content": system_prompt}]
        
        # 添加对话历史
        if conversation_context:
            messages.extend(conversation_context[-5:])  # 最近5轮对话
        
        # 添加当前查询
        messages.append({"role": "user", "content": query})
        
        return messages


class ChatService:
    """
    对话服务类
    
    提供对话管理的所有业务逻辑
    """
    
    def __init__(self):
        """
        初始化对话服务
        """
        self.ai_provider = OpenAIProvider()
        self.context_manager = ContextManager()
        self.rag_processor = RAGProcessor()
        self.logger = logger
        self.settings = settings
        self.cache_manager = cache_manager
    
    async def create_conversation(
        self,
        conversation_data: ConversationCreate,
        user_id: uuid.UUID,
        db: Session
    ) -> ConversationResponse:
        """
        创建对话
        
        Args:
            conversation_data: 对话创建数据
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            ConversationResponse: 对话响应数据
        """
        try:
            # 检查知识库是否存在（如果指定）
            if conversation_data.knowledge_base_id:
                knowledge_base = db.query(Knowledge).filter(
                    Knowledge.id == conversation_data.knowledge_base_id,
                    or_(
                        Knowledge.owner_id == user_id,
                        Knowledge.is_public == True
                    )
                ).first()
                
                if not knowledge_base:
                    raise ResourceNotFoundError("指定的知识库不存在")
            
            # 创建对话
            conversation = Conversation(
                title=conversation_data.title,
                user_id=user_id,
                knowledge_base_id=conversation_data.knowledge_base_id,
                settings=conversation_data.settings or {}
            )
            
            db.add(conversation)
            db.commit()
            db.refresh(conversation)
            
            self.logger.info(
                f"对话创建成功",
                extra={
                    "conversation_id": str(conversation.id),
                    "title": conversation_data.title,
                    "user_id": str(user_id)
                }
            )
            
            return ConversationResponse.from_orm(conversation)
            
        except ResourceNotFoundError:
            raise
        except Exception as e:
            db.rollback()
            self.logger.error(
                f"对话创建失败: {str(e)}",
                extra={
                    "title": conversation_data.title,
                    "user_id": str(user_id),
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="对话创建失败"
            )
    
    async def send_message(
        self,
        conversation_id: uuid.UUID,
        message_data: MessageCreate,
        user_id: uuid.UUID,
        db: Session
    ) -> MessageResponse:
        """
        发送消息
        
        Args:
            conversation_id: 对话ID
            message_data: 消息数据
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            MessageResponse: 消息响应数据
        """
        try:
            # 检查对话是否存在
            conversation = db.query(Conversation).filter(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id
            ).first()
            
            if not conversation:
                raise ResourceNotFoundError("对话不存在")
            
            # 创建用户消息
            user_message = Message(
                conversation_id=conversation_id,
                type=MessageType.USER,
                content=message_data.content,
                metadata=message_data.metadata or {}
            )
            
            db.add(user_message)
            db.commit()
            db.refresh(user_message)
            
            # 更新对话上下文
            await self.context_manager.add_message_to_context(
                conversation_id=conversation_id,
                role="user",
                content=message_data.content
            )
            
            # 更新对话最后活动时间
            conversation.updated_at = datetime.now()
            conversation.message_count += 1
            db.commit()
            
            self.logger.info(
                f"用户消息发送成功",
                extra={
                    "conversation_id": str(conversation_id),
                    "message_id": str(user_message.id),
                    "user_id": str(user_id)
                }
            )
            
            return MessageResponse.from_orm(user_message)
            
        except ResourceNotFoundError:
            raise
        except Exception as e:
            db.rollback()
            self.logger.error(
                f"发送消息失败: {str(e)}",
                extra={
                    "conversation_id": str(conversation_id),
                    "user_id": str(user_id),
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="发送消息失败"
            )
    
    async def chat(
        self,
        chat_request: ChatRequest,
        user_id: uuid.UUID,
        db: Session
    ) -> ChatResponse:
        """
        处理聊天请求
        
        Args:
            chat_request: 聊天请求
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            ChatResponse: 聊天响应
        """
        try:
            # 检查对话是否存在
            conversation = db.query(Conversation).filter(
                Conversation.id == chat_request.conversation_id,
                Conversation.user_id == user_id
            ).first()
            
            if not conversation:
                raise ResourceNotFoundError("对话不存在")
            
            # 保存用户消息
            user_message = Message(
                conversation_id=chat_request.conversation_id,
                type=MessageType.USER,
                content=chat_request.message
            )
            db.add(user_message)
            
            # 获取对话上下文
            conversation_context = await self.context_manager.get_conversation_context(
                conversation_id=chat_request.conversation_id,
                db=db
            )
            
            # 如果有知识库，进行RAG检索
            relevant_docs = []
            if conversation.knowledge_base_id:
                relevant_docs = await self.rag_processor.retrieve_relevant_documents(
                    query=chat_request.message,
                    knowledge_base_id=conversation.knowledge_base_id,
                    user_id=user_id,
                    db=db
                )
            
            # 构建AI请求消息
            if relevant_docs:
                # RAG模式
                messages = self.rag_processor.build_rag_prompt(
                    query=chat_request.message,
                    relevant_docs=relevant_docs,
                    conversation_context=conversation_context
                )
            else:
                # 普通对话模式
                messages = conversation_context + [{
                    "role": "user",
                    "content": chat_request.message
                }]
            
            # 调用AI服务
            ai_response = await self.ai_provider.chat_completion(
                messages=messages,
                temperature=chat_request.temperature,
                max_tokens=chat_request.max_tokens
            )
            
            # 提取AI回复内容
            ai_content = ai_response.choices[0].message.content
            
            # 保存AI消息
            ai_message = Message(
                conversation_id=chat_request.conversation_id,
                type=MessageType.ASSISTANT,
                content=ai_content,
                metadata={
                    "model": ai_response.model,
                    "usage": ai_response.usage.dict() if ai_response.usage else {},
                    "relevant_docs_count": len(relevant_docs)
                }
            )
            db.add(ai_message)
            
            # 更新对话统计
            conversation.message_count += 2  # 用户消息 + AI消息
            conversation.updated_at = datetime.now()
            
            db.commit()
            db.refresh(user_message)
            db.refresh(ai_message)
            
            # 更新上下文缓存
            await self.context_manager.add_message_to_context(
                conversation_id=chat_request.conversation_id,
                role="user",
                content=chat_request.message
            )
            await self.context_manager.add_message_to_context(
                conversation_id=chat_request.conversation_id,
                role="assistant",
                content=ai_content
            )
            
            self.logger.info(
                f"聊天处理成功",
                extra={
                    "conversation_id": str(chat_request.conversation_id),
                    "user_message_id": str(user_message.id),
                    "ai_message_id": str(ai_message.id),
                    "user_id": str(user_id)
                }
            )
            
            return ChatResponse(
                conversation_id=chat_request.conversation_id,
                user_message=MessageResponse.from_orm(user_message),
                assistant_message=MessageResponse.from_orm(ai_message),
                relevant_documents=relevant_docs
            )
            
        except (ResourceNotFoundError, RateLimitError, ExternalServiceError):
            raise
        except Exception as e:
            db.rollback()
            self.logger.error(
                f"聊天处理失败: {str(e)}",
                extra={
                    "conversation_id": str(chat_request.conversation_id),
                    "user_id": str(user_id),
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="聊天处理失败"
            )
    
    async def chat_stream(
        self,
        chat_request: ChatRequest,
        user_id: uuid.UUID,
        db: Session
    ) -> AsyncGenerator[ChatStreamResponse, None]:
        """
        流式聊天处理
        
        Args:
            chat_request: 聊天请求
            user_id: 用户ID
            db: 数据库会话
            
        Yields:
            ChatStreamResponse: 流式响应数据
        """
        try:
            # 检查对话是否存在
            conversation = db.query(Conversation).filter(
                Conversation.id == chat_request.conversation_id,
                Conversation.user_id == user_id
            ).first()
            
            if not conversation:
                raise ResourceNotFoundError("对话不存在")
            
            # 保存用户消息
            user_message = Message(
                conversation_id=chat_request.conversation_id,
                type=MessageType.USER,
                content=chat_request.message
            )
            db.add(user_message)
            db.commit()
            db.refresh(user_message)
            
            # 发送用户消息确认
            yield ChatStreamResponse(
                type="user_message",
                conversation_id=chat_request.conversation_id,
                message=MessageResponse.from_orm(user_message)
            )
            
            # 获取对话上下文和相关文档
            conversation_context = await self.context_manager.get_conversation_context(
                conversation_id=chat_request.conversation_id,
                db=db
            )
            
            relevant_docs = []
            if conversation.knowledge_base_id:
                relevant_docs = await self.rag_processor.retrieve_relevant_documents(
                    query=chat_request.message,
                    knowledge_base_id=conversation.knowledge_base_id,
                    user_id=user_id,
                    db=db
                )
                
                # 发送相关文档
                if relevant_docs:
                    yield ChatStreamResponse(
                        type="relevant_documents",
                        conversation_id=chat_request.conversation_id,
                        relevant_documents=relevant_docs
                    )
            
            # 构建AI请求消息
            if relevant_docs:
                messages = self.rag_processor.build_rag_prompt(
                    query=chat_request.message,
                    relevant_docs=relevant_docs,
                    conversation_context=conversation_context
                )
            else:
                messages = conversation_context + [{
                    "role": "user",
                    "content": chat_request.message
                }]
            
            # 流式调用AI服务
            ai_response_stream = await self.ai_provider.chat_completion(
                messages=messages,
                temperature=chat_request.temperature,
                max_tokens=chat_request.max_tokens,
                stream=True
            )
            
            # 收集完整的AI回复
            ai_content_parts = []
            
            # 流式发送AI回复
            async for chunk in ai_response_stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    content = chunk.choices[0].delta.content
                    ai_content_parts.append(content)
                    
                    yield ChatStreamResponse(
                        type="assistant_message_chunk",
                        conversation_id=chat_request.conversation_id,
                        content=content
                    )
            
            # 保存完整的AI消息
            ai_content = "".join(ai_content_parts)
            ai_message = Message(
                conversation_id=chat_request.conversation_id,
                type=MessageType.ASSISTANT,
                content=ai_content,
                metadata={
                    "relevant_docs_count": len(relevant_docs)
                }
            )
            db.add(ai_message)
            
            # 更新对话统计
            conversation.message_count += 2
            conversation.updated_at = datetime.now()
            
            db.commit()
            db.refresh(ai_message)
            
            # 发送完整的AI消息
            yield ChatStreamResponse(
                type="assistant_message_complete",
                conversation_id=chat_request.conversation_id,
                message=MessageResponse.from_orm(ai_message)
            )
            
            # 更新上下文缓存
            await self.context_manager.add_message_to_context(
                conversation_id=chat_request.conversation_id,
                role="user",
                content=chat_request.message
            )
            await self.context_manager.add_message_to_context(
                conversation_id=chat_request.conversation_id,
                role="assistant",
                content=ai_content
            )
            
        except Exception as e:
            self.logger.error(
                f"流式聊天处理失败: {str(e)}",
                extra={
                    "conversation_id": str(chat_request.conversation_id),
                    "user_id": str(user_id),
                    "error": str(e)
                }
            )
            yield ChatStreamResponse(
                type="error",
                conversation_id=chat_request.conversation_id,
                error=str(e)
            )
    
    async def get_conversation(
        self,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        db: Session
    ) -> ConversationResponse:
        """
        获取对话信息
        
        Args:
            conversation_id: 对话ID
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            ConversationResponse: 对话响应数据
        """
        conversation = db.query(Conversation).filter(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id
        ).first()
        
        if not conversation:
            raise ResourceNotFoundError("对话不存在")
        
        return ConversationResponse.from_orm(conversation)
    
    async def list_conversations(
        self,
        user_id: uuid.UUID,
        db: Session,
        skip: int = 0,
        limit: int = 20,
        search: str = None
    ) -> List[ConversationResponse]:
        """
        获取对话列表
        
        Args:
            user_id: 用户ID
            db: 数据库会话
            skip: 跳过数量
            limit: 限制数量
            search: 搜索关键词
            
        Returns:
            List[ConversationResponse]: 对话列表
        """
        try:
            query = db.query(Conversation).filter(
                Conversation.user_id == user_id
            )
            
            # 搜索过滤
            if search:
                search_pattern = f"%{search}%"
                query = query.filter(
                    Conversation.title.ilike(search_pattern)
                )
            
            # 排序和分页
            conversations = query.order_by(
                desc(Conversation.updated_at)
            ).offset(skip).limit(limit).all()
            
            return [ConversationResponse.from_orm(conv) for conv in conversations]
            
        except Exception as e:
            self.logger.error(
                f"获取对话列表失败: {str(e)}",
                extra={"user_id": str(user_id), "error": str(e)}
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="获取对话列表失败"
            )
    
    async def get_conversation_messages(
        self,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        db: Session,
        skip: int = 0,
        limit: int = 50
    ) -> List[MessageResponse]:
        """
        获取对话消息列表
        
        Args:
            conversation_id: 对话ID
            user_id: 用户ID
            db: 数据库会话
            skip: 跳过数量
            limit: 限制数量
            
        Returns:
            List[MessageResponse]: 消息列表
        """
        try:
            # 检查对话是否存在
            conversation = db.query(Conversation).filter(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id
            ).first()
            
            if not conversation:
                raise ResourceNotFoundError("对话不存在")
            
            # 获取消息列表
            messages = db.query(Message).filter(
                Message.conversation_id == conversation_id
            ).order_by(Message.created_at).offset(skip).limit(limit).all()
            
            return [MessageResponse.from_orm(msg) for msg in messages]
            
        except ResourceNotFoundError:
            raise
        except Exception as e:
            self.logger.error(
                f"获取对话消息失败: {str(e)}",
                extra={
                    "conversation_id": str(conversation_id),
                    "user_id": str(user_id),
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="获取对话消息失败"
            )
    
    async def update_conversation(
        self,
        conversation_id: uuid.UUID,
        conversation_data: ConversationUpdate,
        user_id: uuid.UUID,
        db: Session
    ) -> ConversationResponse:
        """
        更新对话信息
        
        Args:
            conversation_id: 对话ID
            conversation_data: 更新数据
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            ConversationResponse: 更新后的对话数据
        """
        try:
            conversation = db.query(Conversation).filter(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id
            ).first()
            
            if not conversation:
                raise ResourceNotFoundError("对话不存在")
            
            # 更新字段
            update_data = conversation_data.dict(exclude_unset=True)
            for field, value in update_data.items():
                setattr(conversation, field, value)
            
            conversation.updated_at = datetime.now()
            db.commit()
            db.refresh(conversation)
            
            # 清除上下文缓存
            await self.context_manager.clear_conversation_context(conversation_id)
            
            self.logger.info(
                f"对话更新成功",
                extra={
                    "conversation_id": str(conversation_id),
                    "user_id": str(user_id),
                    "updated_fields": list(update_data.keys())
                }
            )
            
            return ConversationResponse.from_orm(conversation)
            
        except ResourceNotFoundError:
            raise
        except Exception as e:
            db.rollback()
            self.logger.error(
                f"对话更新失败: {str(e)}",
                extra={
                    "conversation_id": str(conversation_id),
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="对话更新失败"
            )
    
    async def delete_conversation(
        self,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
        db: Session
    ) -> bool:
        """
        删除对话
        
        Args:
            conversation_id: 对话ID
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            bool: 是否成功
        """
        try:
            conversation = db.query(Conversation).filter(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id
            ).first()
            
            if not conversation:
                raise ResourceNotFoundError("对话不存在")
            
            # 删除相关消息
            db.query(Message).filter(
                Message.conversation_id == conversation_id
            ).delete()
            
            # 删除对话
            db.delete(conversation)
            db.commit()
            
            # 清除上下文缓存
            await self.context_manager.clear_conversation_context(conversation_id)
            
            self.logger.info(
                f"对话删除成功",
                extra={
                    "conversation_id": str(conversation_id),
                    "user_id": str(user_id)
                }
            )
            
            return True
            
        except ResourceNotFoundError:
            raise
        except Exception as e:
            db.rollback()
            self.logger.error(
                f"对话删除失败: {str(e)}",
                extra={
                    "conversation_id": str(conversation_id),
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="对话删除失败"
            )
    
    async def get_conversation_stats(
        self,
        user_id: uuid.UUID,
        db: Session,
        days: int = 30
    ) -> ConversationStats:
        """
        获取对话统计信息
        
        Args:
            user_id: 用户ID
            db: 数据库会话
            days: 统计天数
            
        Returns:
            ConversationStats: 对话统计数据
        """
        try:
            # 计算时间范围
            start_date = datetime.now() - timedelta(days=days)
            
            # 总对话数
            total_conversations = db.query(Conversation).filter(
                Conversation.user_id == user_id
            ).count()
            
            # 活跃对话数（最近有消息）
            active_conversations = db.query(Conversation).filter(
                Conversation.user_id == user_id,
                Conversation.updated_at >= start_date
            ).count()
            
            # 总消息数
            total_messages = db.query(Message).join(Conversation).filter(
                Conversation.user_id == user_id
            ).count()
            
            # 最近消息数
            recent_messages = db.query(Message).join(Conversation).filter(
                Conversation.user_id == user_id,
                Message.created_at >= start_date
            ).count()
            
            # 平均每对话消息数
            avg_messages_per_conversation = (
                total_messages / total_conversations if total_conversations > 0 else 0
            )
            
            return ConversationStats(
                total_conversations=total_conversations,
                active_conversations=active_conversations,
                total_messages=total_messages,
                recent_messages=recent_messages,
                avg_messages_per_conversation=avg_messages_per_conversation,
                period_days=days
            )
            
        except Exception as e:
            self.logger.error(
                f"获取对话统计失败: {str(e)}",
                extra={"user_id": str(user_id), "error": str(e)}
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="获取对话统计失败"
            )


# 全局对话服务实例
_chat_service = None


def get_chat_service() -> ChatService:
    """
    获取对话服务实例
    
    Returns:
        ChatService: 对话服务实例
    """
    global _chat_service
    if _chat_service is None:
        _chat_service = ChatService()
    return _chat_service


if __name__ == "__main__":
    # 测试代码
    import asyncio
    
    async def test_chat_service():
        print("对话服务测试开始...")
        
        # 测试上下文管理器
        context_manager = ContextManager(max_context_length=1000)
        
        # 测试RAG处理器
        rag_processor = RAGProcessor()
        
        # 构建测试提示
        test_docs = [
            {
                "content": "这是一个测试文档内容",
                "document_title": "测试文档",
                "score": 0.9
            }
        ]
        
        messages = rag_processor.build_rag_prompt(
            query="什么是测试？",
            relevant_docs=test_docs
        )
        
        print(f"RAG提示构建成功，消息数量: {len(messages)}")
        print(f"系统提示: {messages[0]['content'][:100]}...")
        
        print("对话服务测试完成！")
    
    # 运行测试
    asyncio.run(test_chat_service())