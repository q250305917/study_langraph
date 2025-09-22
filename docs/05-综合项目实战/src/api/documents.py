"""文档管理API路由

提供文档管理相关的HTTP API接口。
包括文档上传、下载、查询、更新、删除、搜索等功能。
"""

import os
from typing import Any, Dict, List, Optional
from pathlib import Path

from fastapi import (
    APIRouter, 
    Depends, 
    HTTPException, 
    status, 
    Query, 
    UploadFile, 
    File,
    BackgroundTasks
)
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..core.database import get_db
from ..core.security import get_current_user
from ..core.logging import get_logger, log_request, log_error
from ..core.exceptions import (
    ValidationError,
    ResourceNotFoundError,
    FileOperationError
)
from ..models.database import User
from ..models.schemas import (
    DocumentResponse,
    DocumentUpdate,
    DocumentSearch,
    BaseResponse,
    PaginationParams,
    PaginatedResponse,
    DocumentStats,
    FileUploadResponse
)
from ..services.document_service import get_document_service, DocumentService

# 创建路由器
router = APIRouter(
    prefix="/documents",
    tags=["文档管理"],
    responses={
        401: {"description": "认证失败"},
        403: {"description": "权限不足"},
        404: {"description": "文档不存在"},
        422: {"description": "数据验证失败"}
    }
)

# 获取日志记录器
logger = get_logger(__name__)

# 支持的文件类型
ALLOWED_FILE_TYPES = {
    "application/pdf",
    "text/plain",
    "text/markdown",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/msword",
    "text/html",
    "application/json"
}

# 最大文件大小 (50MB)
MAX_FILE_SIZE = 50 * 1024 * 1024


def validate_file(file: UploadFile) -> None:
    """验证上传文件
    
    Args:
        file: 上传的文件
        
    Raises:
        HTTPException: 文件验证失败
    """
    # 检查文件类型
    if file.content_type not in ALLOWED_FILE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的文件类型: {file.content_type}"
        )
    
    # 检查文件大小
    if file.size and file.size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"文件大小超过限制: {file.size} > {MAX_FILE_SIZE}"
        )


@router.post(
    "/upload",
    response_model=BaseResponse[DocumentResponse],
    status_code=status.HTTP_201_CREATED,
    summary="上传文档",
    description="上传新文档到系统"
)
@log_request
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: Optional[str] = Query(None, description="文档标题"),
    description: Optional[str] = Query(None, description="文档描述"),
    tags: Optional[str] = Query(None, description="文档标签，逗号分隔"),
    current_user: User = Depends(get_current_user),
    document_service: DocumentService = Depends(get_document_service)
) -> Dict[str, Any]:
    """上传文档接口
    
    Args:
        background_tasks: 后台任务
        file: 上传的文件
        title: 文档标题
        description: 文档描述
        tags: 文档标签
        current_user: 当前登录用户
        document_service: 文档服务
        
    Returns:
        包含文档信息的响应
        
    Raises:
        HTTPException: 文件验证失败或上传失败
    """
    try:
        # 验证文件
        validate_file(file)
        
        # 处理标签
        tag_list = [tag.strip() for tag in tags.split(",")] if tags else []
        
        # 上传文档
        document = await document_service.upload_document(
            file=file,
            title=title or file.filename,
            description=description,
            tags=tag_list,
            user_id=current_user.id
        )
        
        logger.info(f"文档上传成功: {document.title} by {current_user.email}")
        
        return {
            "success": True,
            "message": "文档上传成功",
            "data": DocumentResponse.from_orm(document)
        }
        
    except HTTPException:
        raise
    except FileOperationError as e:
        log_error(logger, e, {"filename": file.filename, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )
    except Exception as e:
        log_error(logger, e, {"filename": file.filename, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="文档上传失败"
        )


@router.get(
    "/",
    response_model=BaseResponse[PaginatedResponse[DocumentResponse]],
    summary="获取文档列表",
    description="获取用户的文档列表"
)
@log_request
async def get_documents(
    pagination: PaginationParams = Depends(),
    search: Optional[str] = Query(None, description="搜索关键词"),
    tags: Optional[str] = Query(None, description="标签过滤，逗号分隔"),
    file_type: Optional[str] = Query(None, description="文件类型过滤"),
    current_user: User = Depends(get_current_user),
    document_service: DocumentService = Depends(get_document_service)
) -> Dict[str, Any]:
    """获取文档列表接口
    
    Args:
        pagination: 分页参数
        search: 搜索关键词
        tags: 标签过滤
        file_type: 文件类型过滤
        current_user: 当前登录用户
        document_service: 文档服务
        
    Returns:
        包含文档列表的分页响应
    """
    try:
        # 处理标签过滤
        tag_list = [tag.strip() for tag in tags.split(",")] if tags else None
        
        # 获取文档列表
        documents, total = await document_service.get_user_documents(
            user_id=current_user.id,
            skip=pagination.skip,
            limit=pagination.limit,
            search=search,
            tags=tag_list,
            file_type=file_type
        )
        
        # 转换为响应模型
        document_responses = [DocumentResponse.from_orm(doc) for doc in documents]
        
        logger.info(f"获取文档列表成功: user={current_user.email}, total={total}")
        
        return {
            "success": True,
            "message": "获取文档列表成功",
            "data": PaginatedResponse(
                items=document_responses,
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
            detail="获取文档列表失败"
        )


@router.get(
    "/{document_id}",
    response_model=BaseResponse[DocumentResponse],
    summary="获取文档详情",
    description="根据文档ID获取文档详细信息"
)
@log_request
async def get_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    document_service: DocumentService = Depends(get_document_service)
) -> Dict[str, Any]:
    """获取文档详情接口
    
    Args:
        document_id: 文档ID
        current_user: 当前登录用户
        document_service: 文档服务
        
    Returns:
        包含文档详情的响应
        
    Raises:
        HTTPException: 文档不存在或无权限访问
    """
    try:
        # 获取文档
        document = await document_service.get_document(
            document_id=document_id,
            user_id=current_user.id
        )
        
        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文档不存在或无权限访问"
            )
        
        logger.info(f"获取文档详情成功: document_id={document_id}")
        
        return {
            "success": True,
            "message": "获取文档详情成功",
            "data": DocumentResponse.from_orm(document)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_error(logger, e, {"document_id": document_id, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取文档详情失败"
        )


@router.put(
    "/{document_id}",
    response_model=BaseResponse[DocumentResponse],
    summary="更新文档信息",
    description="更新文档的标题、描述、标签等信息"
)
@log_request
async def update_document(
    document_id: int,
    document_update: DocumentUpdate,
    current_user: User = Depends(get_current_user),
    document_service: DocumentService = Depends(get_document_service)
) -> Dict[str, Any]:
    """更新文档信息接口
    
    Args:
        document_id: 文档ID
        document_update: 文档更新数据
        current_user: 当前登录用户
        document_service: 文档服务
        
    Returns:
        包含更新后文档信息的响应
        
    Raises:
        HTTPException: 文档不存在或无权限访问
    """
    try:
        # 更新文档
        document = await document_service.update_document(
            document_id=document_id,
            user_id=current_user.id,
            update_data=document_update
        )
        
        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文档不存在或无权限访问"
            )
        
        logger.info(f"文档更新成功: document_id={document_id}")
        
        return {
            "success": True,
            "message": "文档更新成功",
            "data": DocumentResponse.from_orm(document)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_error(logger, e, {"document_id": document_id, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="文档更新失败"
        )


@router.delete(
    "/{document_id}",
    response_model=BaseResponse[None],
    summary="删除文档",
    description="删除指定的文档"
)
@log_request
async def delete_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    document_service: DocumentService = Depends(get_document_service)
) -> Dict[str, Any]:
    """删除文档接口
    
    Args:
        document_id: 文档ID
        current_user: 当前登录用户
        document_service: 文档服务
        
    Returns:
        文档删除成功响应
        
    Raises:
        HTTPException: 文档不存在或无权限访问
    """
    try:
        # 删除文档
        success = await document_service.delete_document(
            document_id=document_id,
            user_id=current_user.id
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文档不存在或无权限访问"
            )
        
        logger.info(f"文档删除成功: document_id={document_id}")
        
        return {
            "success": True,
            "message": "文档删除成功",
            "data": None
        }
        
    except HTTPException:
        raise
    except Exception as e:
        log_error(logger, e, {"document_id": document_id, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="文档删除失败"
        )


@router.get(
    "/{document_id}/download",
    summary="下载文档",
    description="下载指定的文档文件"
)
@log_request
async def download_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    document_service: DocumentService = Depends(get_document_service)
) -> FileResponse:
    """下载文档接口
    
    Args:
        document_id: 文档ID
        current_user: 当前登录用户
        document_service: 文档服务
        
    Returns:
        文件响应
        
    Raises:
        HTTPException: 文档不存在或文件不存在
    """
    try:
        # 获取文档
        document = await document_service.get_document(
            document_id=document_id,
            user_id=current_user.id
        )
        
        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文档不存在或无权限访问"
            )
        
        # 检查文件是否存在
        file_path = Path(document.file_path)
        if not file_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文档文件不存在"
            )
        
        logger.info(f"文档下载: document_id={document_id}, user={current_user.email}")
        
        return FileResponse(
            path=str(file_path),
            filename=document.filename,
            media_type=document.file_type
        )
        
    except HTTPException:
        raise
    except Exception as e:
        log_error(logger, e, {"document_id": document_id, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="文档下载失败"
        )


@router.post(
    "/search",
    response_model=BaseResponse[PaginatedResponse[DocumentResponse]],
    summary="搜索文档",
    description="根据关键词搜索文档内容"
)
@log_request
async def search_documents(
    search_params: DocumentSearch,
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_user),
    document_service: DocumentService = Depends(get_document_service)
) -> Dict[str, Any]:
    """搜索文档接口
    
    Args:
        search_params: 搜索参数
        pagination: 分页参数
        current_user: 当前登录用户
        document_service: 文档服务
        
    Returns:
        包含搜索结果的分页响应
    """
    try:
        # 搜索文档
        documents, total = await document_service.search_documents(
            user_id=current_user.id,
            query=search_params.query,
            skip=pagination.skip,
            limit=pagination.limit,
            tags=search_params.tags,
            file_type=search_params.file_type,
            date_from=search_params.date_from,
            date_to=search_params.date_to
        )
        
        # 转换为响应模型
        document_responses = [DocumentResponse.from_orm(doc) for doc in documents]
        
        logger.info(f"文档搜索成功: query={search_params.query}, total={total}")
        
        return {
            "success": True,
            "message": "文档搜索成功",
            "data": PaginatedResponse(
                items=document_responses,
                total=total,
                page=pagination.page,
                size=pagination.size,
                pages=(total + pagination.size - 1) // pagination.size
            )
        }
        
    except Exception as e:
        log_error(logger, e, {"query": search_params.query, "user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="文档搜索失败"
        )


@router.get(
    "/stats/overview",
    response_model=BaseResponse[DocumentStats],
    summary="获取文档统计信息",
    description="获取用户文档相关的统计数据"
)
@log_request
async def get_document_stats(
    current_user: User = Depends(get_current_user),
    document_service: DocumentService = Depends(get_document_service)
) -> Dict[str, Any]:
    """获取文档统计信息接口
    
    Args:
        current_user: 当前登录用户
        document_service: 文档服务
        
    Returns:
        包含文档统计信息的响应
    """
    try:
        # 获取文档统计信息
        stats = await document_service.get_document_stats(current_user.id)
        
        logger.info(f"获取文档统计信息成功: user={current_user.email}")
        
        return {
            "success": True,
            "message": "获取文档统计信息成功",
            "data": stats
        }
        
    except Exception as e:
        log_error(logger, e, {"user_id": current_user.id})
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取文档统计信息失败"
        )


# 测试代码
if __name__ == "__main__":
    import uvicorn
    from fastapi import FastAPI
    
    app = FastAPI()
    app.include_router(router)
    
    uvicorn.run(app, host="0.0.0.0", port=8000)