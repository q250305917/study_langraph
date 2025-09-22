"""知识库管理API路由

提供知识库管理相关的HTTP API接口。
包括知识库创建、文档添加、向量搜索、更新、删除等功能。
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status, Query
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
    KnowledgeBaseCreate,
    KnowledgeBaseResponse,
    KnowledgeBaseUpdate,
    DocumentAddToKnowledge,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    BaseResponse,
    PaginationParams,
    PaginatedResponse,
    KnowledgeBaseStats
)
from ..services.knowledge_service import get_knowledge_service, KnowledgeService

# 创建路由器
router = APIRouter(
    prefix="/knowledge",
    tags=["知识库管理"],
    responses={
        401: {"description": "认证失败"},
        403: {"description": "权限不足"},
        404: {"description": "知识库不存在"},
        422: {"description": "数据验证失败"}
    }
)

# 获取日志记录器
logger = get_logger(__name__)


@router.post(
    "/",
    response_model=BaseResponse[KnowledgeBaseResponse],
    status_code=status.HTTP_201_CREATED,
    summary="创建知识库",
    description="创建新的知识库"
)
@log_request
async def create_knowledge_base(
    knowledge_data: KnowledgeBaseCreate,
    current_user: User = Depends(get_current_user),
    knowledge_service: KnowledgeService = Depends(get_knowledge_service)
) -> Dict[str, Any]:
    """创建知识库接口
    
    Args:
        knowledge_data: 知识库创建数据
        current_user: 当前登录用户
        knowledge_service: 知识库服务
        
    Returns:
        包含知识库信息的响应
        
    Raises:
        ValidationError: 数据验证失败
        HTTPException: 创建失败或其他错误
    """
    try:
        # 创建知识库
        knowledge_base = await knowledge_service.create_knowledge_base(
            name=knowledge_data.name,
            description=knowledge_data.description,
            user_id=current_user.id
        )
        
        logger.info(f"知识库创建成功: {knowledge_base.name} by {current_user.email}")
        
        return {
            "success": True,
            "message": "知识库创建成功",
            "data": KnowledgeBaseResponse.from_orm(knowledge_base)
        }
        
    except ValidationError as e:
        log_error(logger, e, {"name": knowledge_data.name, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        )
    except Exception as e:
        log_error(logger, e, {"name": knowledge_data.name, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="知识库创建失败"
        )


@router.get(
    "/",
    response_model=BaseResponse[PaginatedResponse[KnowledgeBaseResponse]],
    summary="获取知识库列表",
    description="获取用户的知识库列表"
)
@log_request
async def get_knowledge_bases(
    pagination: PaginationParams = Depends(),
    search: Optional[str] = Query(None, description="搜索关键词"),
    current_user: User = Depends(get_current_user),
    knowledge_service: KnowledgeService = Depends(get_knowledge_service)
) -> Dict[str, Any]:
    """获取知识库列表接口
    
    Args:
        pagination: 分页参数
        search: 搜索关键词
        current_user: 当前登录用户
        knowledge_service: 知识库服务
        
    Returns:
        包含知识库列表的分页响应
    """
    try:
        # 获取知识库列表
        knowledge_bases, total = await knowledge_service.get_user_knowledge_bases(
            user_id=current_user.id,
            skip=pagination.skip,
            limit=pagination.limit,
            search=search
        )
        
        # 转换为响应模型
        kb_responses = [KnowledgeBaseResponse.from_orm(kb) for kb in knowledge_bases]
        
        logger.info(f"获取知识库列表成功: user={current_user.email}, total={total}")
        
        return {
            "success": True,
            "message": "获取知识库列表成功",
            "data": PaginatedResponse(
                items=kb_responses,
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
            detail="获取知识库列表失败"
        )


@router.get(
    "/{knowledge_base_id}",
    response_model=BaseResponse[KnowledgeBaseResponse],
    summary="获取知识库详情",
    description="根据知识库ID获取详细信息"
)
@log_request
async def get_knowledge_base(
    knowledge_base_id: int,
    current_user: User = Depends(get_current_user),
    knowledge_service: KnowledgeService = Depends(get_knowledge_service)
) -> Dict[str, Any]:
    """获取知识库详情接口
    
    Args:
        knowledge_base_id: 知识库ID
        current_user: 当前登录用户
        knowledge_service: 知识库服务
        
    Returns:
        包含知识库详情的响应
        
    Raises:
        HTTPException: 知识库不存在或无权限访问
    """
    try:
        # 获取知识库
        knowledge_base = await knowledge_service.get_knowledge_base(
            knowledge_base_id=knowledge_base_id,
            user_id=current_user.id
        )
        
        if not knowledge_base:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="知识库不存在或无权限访问"
            )
        
        logger.info(f"获取知识库详情成功: kb_id={knowledge_base_id}")
        
        return {
            "success": True,
            "message": "获取知识库详情成功",
            "data": KnowledgeBaseResponse.from_orm(knowledge_base)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_error(logger, e, {"kb_id": knowledge_base_id, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取知识库详情失败"
        )


@router.put(
    "/{knowledge_base_id}",
    response_model=BaseResponse[KnowledgeBaseResponse],
    summary="更新知识库信息",
    description="更新知识库的名称、描述等信息"
)
@log_request
async def update_knowledge_base(
    knowledge_base_id: int,
    knowledge_update: KnowledgeBaseUpdate,
    current_user: User = Depends(get_current_user),
    knowledge_service: KnowledgeService = Depends(get_knowledge_service)
) -> Dict[str, Any]:
    """更新知识库信息接口
    
    Args:
        knowledge_base_id: 知识库ID
        knowledge_update: 知识库更新数据
        current_user: 当前登录用户
        knowledge_service: 知识库服务
        
    Returns:
        包含更新后知识库信息的响应
        
    Raises:
        HTTPException: 知识库不存在或无权限访问
    """
    try:
        # 更新知识库
        knowledge_base = await knowledge_service.update_knowledge_base(
            knowledge_base_id=knowledge_base_id,
            user_id=current_user.id,
            update_data=knowledge_update
        )
        
        if not knowledge_base:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="知识库不存在或无权限访问"
            )
        
        logger.info(f"知识库更新成功: kb_id={knowledge_base_id}")
        
        return {
            "success": True,
            "message": "知识库更新成功",
            "data": KnowledgeBaseResponse.from_orm(knowledge_base)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_error(logger, e, {"kb_id": knowledge_base_id, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="知识库更新失败"
        )


@router.delete(
    "/{knowledge_base_id}",
    response_model=BaseResponse[None],
    summary="删除知识库",
    description="删除指定的知识库"
)
@log_request
async def delete_knowledge_base(
    knowledge_base_id: int,
    current_user: User = Depends(get_current_user),
    knowledge_service: KnowledgeService = Depends(get_knowledge_service)
) -> Dict[str, Any]:
    """删除知识库接口
    
    Args:
        knowledge_base_id: 知识库ID
        current_user: 当前登录用户
        knowledge_service: 知识库服务
        
    Returns:
        知识库删除成功响应
        
    Raises:
        HTTPException: 知识库不存在或无权限访问
    """
    try:
        # 删除知识库
        success = await knowledge_service.delete_knowledge_base(
            knowledge_base_id=knowledge_base_id,
            user_id=current_user.id
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="知识库不存在或无权限访问"
            )
        
        logger.info(f"知识库删除成功: kb_id={knowledge_base_id}")
        
        return {
            "success": True,
            "message": "知识库删除成功",
            "data": None
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_error(logger, e, {"kb_id": knowledge_base_id, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="知识库删除失败"
        )


@router.post(
    "/{knowledge_base_id}/documents",
    response_model=BaseResponse[None],
    summary="添加文档到知识库",
    description="将文档添加到指定知识库并进行向量化"
)
@log_request
async def add_document_to_knowledge_base(
    knowledge_base_id: int,
    document_data: DocumentAddToKnowledge,
    current_user: User = Depends(get_current_user),
    knowledge_service: KnowledgeService = Depends(get_knowledge_service)
) -> Dict[str, Any]:
    """添加文档到知识库接口
    
    Args:
        knowledge_base_id: 知识库ID
        document_data: 文档添加数据
        current_user: 当前登录用户
        knowledge_service: 知识库服务
        
    Returns:
        文档添加成功响应
        
    Raises:
        HTTPException: 知识库或文档不存在或无权限访问
    """
    try:
        # 添加文档到知识库
        success = await knowledge_service.add_document_to_knowledge_base(
            knowledge_base_id=knowledge_base_id,
            document_id=document_data.document_id,
            user_id=current_user.id
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="知识库或文档不存在或无权限访问"
            )
        
        logger.info(f"文档添加到知识库成功: kb_id={knowledge_base_id}, doc_id={document_data.document_id}")
        
        return {
            "success": True,
            "message": "文档添加到知识库成功",
            "data": None
        }
        
    except HTTPException:
        raise
    except ExternalServiceError as e:
        log_error(logger, e, {"kb_id": knowledge_base_id, "doc_id": document_data.document_id})
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="向量化服务暂时不可用"
        )
    except Exception as e:
        log_error(logger, e, {"kb_id": knowledge_base_id, "doc_id": document_data.document_id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="文档添加到知识库失败"
        )


@router.delete(
    "/{knowledge_base_id}/documents/{document_id}",
    response_model=BaseResponse[None],
    summary="从知识库移除文档",
    description="从指定知识库中移除文档"
)
@log_request
async def remove_document_from_knowledge_base(
    knowledge_base_id: int,
    document_id: int,
    current_user: User = Depends(get_current_user),
    knowledge_service: KnowledgeService = Depends(get_knowledge_service)
) -> Dict[str, Any]:
    """从知识库移除文档接口
    
    Args:
        knowledge_base_id: 知识库ID
        document_id: 文档ID
        current_user: 当前登录用户
        knowledge_service: 知识库服务
        
    Returns:
        文档移除成功响应
    """
    try:
        # 从知识库移除文档
        success = await knowledge_service.remove_document_from_knowledge_base(
            knowledge_base_id=knowledge_base_id,
            document_id=document_id,
            user_id=current_user.id
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="知识库或文档不存在或无权限访问"
            )
        
        logger.info(f"文档从知识库移除成功: kb_id={knowledge_base_id}, doc_id={document_id}")
        
        return {
            "success": True,
            "message": "文档从知识库移除成功",
            "data": None
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_error(logger, e, {"kb_id": knowledge_base_id, "doc_id": document_id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="文档从知识库移除失败"
        )


@router.post(
    "/{knowledge_base_id}/search",
    response_model=BaseResponse[KnowledgeSearchResponse],
    summary="搜索知识库",
    description="在指定知识库中进行向量相似性搜索"
)
@log_request
async def search_knowledge_base(
    knowledge_base_id: int,
    search_request: KnowledgeSearchRequest,
    current_user: User = Depends(get_current_user),
    knowledge_service: KnowledgeService = Depends(get_knowledge_service)
) -> Dict[str, Any]:
    """搜索知识库接口
    
    Args:
        knowledge_base_id: 知识库ID
        search_request: 搜索请求数据
        current_user: 当前登录用户
        knowledge_service: 知识库服务
        
    Returns:
        包含搜索结果的响应
        
    Raises:
        HTTPException: 知识库不存在或搜索失败
    """
    try:
        # 检查知识库是否存在
        knowledge_base = await knowledge_service.get_knowledge_base(
            knowledge_base_id=knowledge_base_id,
            user_id=current_user.id
        )
        
        if not knowledge_base:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="知识库不存在或无权限访问"
            )
        
        # 执行搜索
        search_results = await knowledge_service.search_knowledge_base(
            knowledge_base_id=knowledge_base_id,
            query=search_request.query,
            top_k=search_request.top_k,
            score_threshold=search_request.score_threshold
        )
        
        logger.info(f"知识库搜索成功: kb_id={knowledge_base_id}, query={search_request.query}")
        
        return {
            "success": True,
            "message": "知识库搜索成功",
            "data": KnowledgeSearchResponse(
                query=search_request.query,
                results=search_results,
                total=len(search_results)
            )
        }
        
    except HTTPException:
        raise
    except ExternalServiceError as e:
        log_error(logger, e, {"kb_id": knowledge_base_id, "query": search_request.query})
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="搜索服务暂时不可用"
        )
    except Exception as e:
        log_error(logger, e, {"kb_id": knowledge_base_id, "query": search_request.query})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="知识库搜索失败"
        )


@router.get(
    "/{knowledge_base_id}/documents",
    response_model=BaseResponse[PaginatedResponse[Dict[str, Any]]],
    summary="获取知识库文档列表",
    description="获取指定知识库中的文档列表"
)
@log_request
async def get_knowledge_base_documents(
    knowledge_base_id: int,
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_user),
    knowledge_service: KnowledgeService = Depends(get_knowledge_service)
) -> Dict[str, Any]:
    """获取知识库文档列表接口
    
    Args:
        knowledge_base_id: 知识库ID
        pagination: 分页参数
        current_user: 当前登录用户
        knowledge_service: 知识库服务
        
    Returns:
        包含文档列表的分页响应
    """
    try:
        # 检查知识库是否存在
        knowledge_base = await knowledge_service.get_knowledge_base(
            knowledge_base_id=knowledge_base_id,
            user_id=current_user.id
        )
        
        if not knowledge_base:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="知识库不存在或无权限访问"
            )
        
        # 获取文档列表
        documents, total = await knowledge_service.get_knowledge_base_documents(
            knowledge_base_id=knowledge_base_id,
            skip=pagination.skip,
            limit=pagination.limit
        )
        
        logger.info(f"获取知识库文档列表成功: kb_id={knowledge_base_id}, total={total}")
        
        return {
            "success": True,
            "message": "获取知识库文档列表成功",
            "data": PaginatedResponse(
                items=documents,
                total=total,
                page=pagination.page,
                size=pagination.size,
                pages=(total + pagination.size - 1) // pagination.size
            )
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_error(logger, e, {"kb_id": knowledge_base_id, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取知识库文档列表失败"
        )


@router.get(
    "/{knowledge_base_id}/stats",
    response_model=BaseResponse[KnowledgeBaseStats],
    summary="获取知识库统计信息",
    description="获取指定知识库的统计数据"
)
@log_request
async def get_knowledge_base_stats(
    knowledge_base_id: int,
    current_user: User = Depends(get_current_user),
    knowledge_service: KnowledgeService = Depends(get_knowledge_service)
) -> Dict[str, Any]:
    """获取知识库统计信息接口
    
    Args:
        knowledge_base_id: 知识库ID
        current_user: 当前登录用户
        knowledge_service: 知识库服务
        
    Returns:
        包含知识库统计信息的响应
    """
    try:
        # 检查知识库是否存在
        knowledge_base = await knowledge_service.get_knowledge_base(
            knowledge_base_id=knowledge_base_id,
            user_id=current_user.id
        )
        
        if not knowledge_base:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="知识库不存在或无权限访问"
            )
        
        # 获取统计信息
        stats = await knowledge_service.get_knowledge_base_stats(knowledge_base_id)
        
        logger.info(f"获取知识库统计信息成功: kb_id={knowledge_base_id}")
        
        return {
            "success": True,
            "message": "获取知识库统计信息成功",
            "data": stats
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_error(logger, e, {"kb_id": knowledge_base_id, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取知识库统计信息失败"
        )


# 测试代码
if __name__ == "__main__":
    import uvicorn
    from fastapi import FastAPI
    
    app = FastAPI()
    app.include_router(router)
    
    uvicorn.run(app, host="0.0.0.0", port=8000)