"""对话管理API路由

提供对话管理相关的HTTP API接口。
包括对话创建、消息发送、AI问答、对话历史查询等功能。
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..core.database import get_db
from ..core.security import get_current_user
from ..core.logging import get_logger, log_request, log_error
from ..core.exceptions import (
    ValidationError,
    ResourceNotFoundError,
    ExternalServiceError
)
from ..models.database import User
from ..models.schemas import (
    ConversationCreate,
    ConversationResponse,
    ConversationUpdate,
    MessageCreate,
    MessageResponse,
    QuestionRequest,
    QuestionResponse,
    BaseResponse,
    PaginationParams,
    PaginatedResponse,
    ConversationStats
)
from ..services.chat_service import get_chat_service, ChatService

# 创建路由器
router = APIRouter(
    prefix="/chat",
    tags=["对话管理"],
    responses={
        401: {"description": "认证失败"},
        403: {"description": "权限不足"},
        404: {"description": "对话不存在"},
        422: {"description": "数据验证失败"}
    }
)

# 获取日志记录器
logger = get_logger(__name__)


@router.post(
    "/conversations",
    response_model=BaseResponse[ConversationResponse],
    status_code=status.HTTP_201_CREATED,
    summary="创建对话",
    description="创建新的对话会话"
)
@log_request
async def create_conversation(
    conversation_data: ConversationCreate,
    current_user: User = Depends(get_current_user),
    chat_service: ChatService = Depends(get_chat_service)
) -> Dict[str, Any]:
    """创建对话接口
    
    Args:
        conversation_data: 对话创建数据
        current_user: 当前登录用户
        chat_service: 对话服务
        
    Returns:
        包含对话信息的响应
        
    Raises:
        ValidationError: 数据验证失败
        HTTPException: 创建失败或其他错误
    """
    try:
        # 创建对话
        conversation = await chat_service.create_conversation(
            title=conversation_data.title,
            user_id=current_user.id,
            knowledge_base_id=conversation_data.knowledge_base_id
        )
        
        logger.info(f"对话创建成功: {conversation.title} by {current_user.email}")
        
        return {
            "success": True,
            "message": "对话创建成功",
            "data": ConversationResponse.from_orm(conversation)
        }
        
    except ValidationError as e:
        log_error(logger, e, {"title": conversation_data.title, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        )
    except Exception as e:
        log_error(logger, e, {"title": conversation_data.title, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="对话创建失败"
        )


@router.get(
    "/conversations",
    response_model=BaseResponse[PaginatedResponse[ConversationResponse]],
    summary="获取对话列表",
    description="获取用户的对话列表"
)
@log_request
async def get_conversations(
    pagination: PaginationParams = Depends(),
    search: Optional[str] = Query(None, description="搜索关键词"),
    current_user: User = Depends(get_current_user),
    chat_service: ChatService = Depends(get_chat_service)
) -> Dict[str, Any]:
    """获取对话列表接口
    
    Args:
        pagination: 分页参数
        search: 搜索关键词
        current_user: 当前登录用户
        chat_service: 对话服务
        
    Returns:
        包含对话列表的分页响应
    """
    try:
        # 获取对话列表
        conversations, total = await chat_service.get_user_conversations(
            user_id=current_user.id,
            skip=pagination.skip,
            limit=pagination.limit,
            search=search
        )
        
        # 转换为响应模型
        conv_responses = [ConversationResponse.from_orm(conv) for conv in conversations]
        
        logger.info(f"获取对话列表成功: user={current_user.email}, total={total}")
        
        return {
            "success": True,
            "message": "获取对话列表成功",
            "data": PaginatedResponse(
                items=conv_responses,
                total=total,
                page=pagination.page,
                size=pagination.size,
                pages=(total + pagination.size - 1) // pagination.size
            )
        }
        
    except Exception as e:
        log_error(logger, e, {"user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取对话列表失败"
        )


@router.get(
    "/conversations/{conversation_id}",
    response_model=BaseResponse[ConversationResponse],
    summary="获取对话详情",
    description="根据对话ID获取详细信息"
)
@log_request
async def get_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    chat_service: ChatService = Depends(get_chat_service)
) -> Dict[str, Any]:
    """获取对话详情接口
    
    Args:
        conversation_id: 对话ID
        current_user: 当前登录用户
        chat_service: 对话服务
        
    Returns:
        包含对话详情的响应
        
    Raises:
        HTTPException: 对话不存在或无权限访问
    """
    try:
        # 获取对话
        conversation = await chat_service.get_conversation(
            conversation_id=conversation_id,
            user_id=current_user.id
        )
        
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="对话不存在或无权限访问"
            )
        
        logger.info(f"获取对话详情成功: conv_id={conversation_id}")
        
        return {
            "success": True,
            "message": "获取对话详情成功",
            "data": ConversationResponse.from_orm(conversation)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_error(logger, e, {"conv_id": conversation_id, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取对话详情失败"
        )


@router.put(
    "/conversations/{conversation_id}",
    response_model=BaseResponse[ConversationResponse],
    summary="更新对话信息",
    description="更新对话的标题等信息"
)
@log_request
async def update_conversation(
    conversation_id: int,
    conversation_update: ConversationUpdate,
    current_user: User = Depends(get_current_user),
    chat_service: ChatService = Depends(get_chat_service)
) -> Dict[str, Any]:
    """更新对话信息接口
    
    Args:
        conversation_id: 对话ID
        conversation_update: 对话更新数据
        current_user: 当前登录用户
        chat_service: 对话服务
        
    Returns:
        包含更新后对话信息的响应
        
    Raises:
        HTTPException: 对话不存在或无权限访问
    """
    try:
        # 更新对话
        conversation = await chat_service.update_conversation(
            conversation_id=conversation_id,
            user_id=current_user.id,
            update_data=conversation_update
        )
        
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="对话不存在或无权限访问"
            )
        
        logger.info(f"对话更新成功: conv_id={conversation_id}")
        
        return {
            "success": True,
            "message": "对话更新成功",
            "data": ConversationResponse.from_orm(conversation)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_error(logger, e, {"conv_id": conversation_id, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="对话更新失败"
        )


@router.delete(
    "/conversations/{conversation_id}",
    response_model=BaseResponse[None],
    summary="删除对话",
    description="删除指定的对话"
)
@log_request
async def delete_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    chat_service: ChatService = Depends(get_chat_service)
) -> Dict[str, Any]:
    """删除对话接口
    
    Args:
        conversation_id: 对话ID
        current_user: 当前登录用户
        chat_service: 对话服务
        
    Returns:
        对话删除成功响应
        
    Raises:
        HTTPException: 对话不存在或无权限访问
    """
    try:
        # 删除对话
        success = await chat_service.delete_conversation(
            conversation_id=conversation_id,
            user_id=current_user.id
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="对话不存在或无权限访问"
            )
        
        logger.info(f"对话删除成功: conv_id={conversation_id}")
        
        return {
            "success": True,
            "message": "对话删除成功",
            "data": None
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_error(logger, e, {"conv_id": conversation_id, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="对话删除失败"
        )


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=BaseResponse[MessageResponse],
    summary="发送消息",
    description="向指定对话发送消息"
)
@log_request
async def send_message(
    conversation_id: int,
    message_data: MessageCreate,
    current_user: User = Depends(get_current_user),
    chat_service: ChatService = Depends(get_chat_service)
) -> Dict[str, Any]:
    """发送消息接口
    
    Args:
        conversation_id: 对话ID
        message_data: 消息数据
        current_user: 当前登录用户
        chat_service: 对话服务
        
    Returns:
        包含消息信息的响应
        
    Raises:
        HTTPException: 对话不存在或发送失败
    """
    try:
        # 检查对话是否存在
        conversation = await chat_service.get_conversation(
            conversation_id=conversation_id,
            user_id=current_user.id
        )
        
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="对话不存在或无权限访问"
            )
        
        # 发送消息
        message = await chat_service.send_message(
            conversation_id=conversation_id,
            content=message_data.content,
            user_id=current_user.id
        )
        
        logger.info(f"消息发送成功: conv_id={conversation_id}, msg_id={message.id}")
        
        return {
            "success": True,
            "message": "消息发送成功",
            "data": MessageResponse.from_orm(message)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_error(logger, e, {"conv_id": conversation_id, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="消息发送失败"
        )


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=BaseResponse[PaginatedResponse[MessageResponse]],
    summary="获取对话消息",
    description="获取指定对话的消息列表"
)
@log_request
async def get_conversation_messages(
    conversation_id: int,
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_user),
    chat_service: ChatService = Depends(get_chat_service)
) -> Dict[str, Any]:
    """获取对话消息接口
    
    Args:
        conversation_id: 对话ID
        pagination: 分页参数
        current_user: 当前登录用户
        chat_service: 对话服务
        
    Returns:
        包含消息列表的分页响应
    """
    try:
        # 检查对话是否存在
        conversation = await chat_service.get_conversation(
            conversation_id=conversation_id,
            user_id=current_user.id
        )
        
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="对话不存在或无权限访问"
            )
        
        # 获取消息列表
        messages, total = await chat_service.get_conversation_messages(
            conversation_id=conversation_id,
            skip=pagination.skip,
            limit=pagination.limit
        )
        
        # 转换为响应模型
        msg_responses = [MessageResponse.from_orm(msg) for msg in messages]
        
        logger.info(f"获取对话消息成功: conv_id={conversation_id}, total={total}")
        
        return {
            "success": True,
            "message": "获取对话消息成功",
            "data": PaginatedResponse(
                items=msg_responses,
                total=total,
                page=pagination.page,
                size=pagination.size,
                pages=(total + pagination.size - 1) // pagination.size
            )
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_error(logger, e, {"conv_id": conversation_id, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取对话消息失败"
        )


@router.post(
    "/ask",
    response_model=BaseResponse[QuestionResponse],
    summary="AI问答",
    description="向AI提问并获取回答"
)
@log_request
async def ask_question(
    question_request: QuestionRequest,
    current_user: User = Depends(get_current_user),
    chat_service: ChatService = Depends(get_chat_service)
) -> Dict[str, Any]:
    """AI问答接口
    
    Args:
        question_request: 问题请求数据
        current_user: 当前登录用户
        chat_service: 对话服务
        
    Returns:
        包含AI回答的响应
        
    Raises:
        HTTPException: 问答失败或服务不可用
    """
    try:
        # 处理AI问答
        response = await chat_service.process_question(
            question=question_request.question,
            conversation_id=question_request.conversation_id,
            knowledge_base_id=question_request.knowledge_base_id,
            user_id=current_user.id,
            use_rag=question_request.use_rag,
            temperature=question_request.temperature,
            max_tokens=question_request.max_tokens
        )
        
        logger.info(f"AI问答成功: user={current_user.email}, question={question_request.question[:50]}...")
        
        return {
            "success": True,
            "message": "AI问答成功",
            "data": response
        }
        
    except ExternalServiceError as e:
        log_error(logger, e, {"question": question_request.question, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI服务暂时不可用"
        )
    except ValidationError as e:
        log_error(logger, e, {"question": question_request.question, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        )
    except Exception as e:
        log_error(logger, e, {"question": question_request.question, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="AI问答失败"
        )


@router.post(
    "/ask/stream",
    summary="流式AI问答",
    description="向AI提问并获取流式回答"
)
@log_request
async def ask_question_stream(
    question_request: QuestionRequest,
    current_user: User = Depends(get_current_user),
    chat_service: ChatService = Depends(get_chat_service)
) -> StreamingResponse:
    """流式AI问答接口
    
    Args:
        question_request: 问题请求数据
        current_user: 当前登录用户
        chat_service: 对话服务
        
    Returns:
        流式响应
        
    Raises:
        HTTPException: 问答失败或服务不可用
    """
    try:
        # 处理流式AI问答
        async def generate_response():
            async for chunk in chat_service.process_question_stream(
                question=question_request.question,
                conversation_id=question_request.conversation_id,
                knowledge_base_id=question_request.knowledge_base_id,
                user_id=current_user.id,
                use_rag=question_request.use_rag,
                temperature=question_request.temperature,
                max_tokens=question_request.max_tokens
            ):
                yield f"data: {chunk}\n\n"
            yield "data: [DONE]\n\n"
        
        logger.info(f"流式AI问答开始: user={current_user.email}, question={question_request.question[:50]}...")
        
        return StreamingResponse(
            generate_response(),
            media_type="text/plain",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "Content-Type": "text/event-stream"
            }
        )
        
    except ExternalServiceError as e:
        log_error(logger, e, {"question": question_request.question, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI服务暂时不可用"
        )
    except Exception as e:
        log_error(logger, e, {"question": question_request.question, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="流式AI问答失败"
        )


@router.get(
    "/conversations/{conversation_id}/stats",
    response_model=BaseResponse[ConversationStats],
    summary="获取对话统计信息",
    description="获取指定对话的统计数据"
)
@log_request
async def get_conversation_stats(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    chat_service: ChatService = Depends(get_chat_service)
) -> Dict[str, Any]:
    """获取对话统计信息接口
    
    Args:
        conversation_id: 对话ID
        current_user: 当前登录用户
        chat_service: 对话服务
        
    Returns:
        包含对话统计信息的响应
    """
    try:
        # 检查对话是否存在
        conversation = await chat_service.get_conversation(
            conversation_id=conversation_id,
            user_id=current_user.id
        )
        
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="对话不存在或无权限访问"
            )
        
        # 获取统计信息
        stats = await chat_service.get_conversation_stats(conversation_id)
        
        logger.info(f"获取对话统计信息成功: conv_id={conversation_id}")
        
        return {
            "success": True,
            "message": "获取对话统计信息成功",
            "data": stats
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_error(logger, e, {"conv_id": conversation_id, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取对话统计信息失败"
        )


# 测试代码
if __name__ == "__main__":
    import uvicorn
    from fastapi import FastAPI
    
    app = FastAPI()
    app.include_router(router)
    
    uvicorn.run(app, host="0.0.0.0", port=8000)