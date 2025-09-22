#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文档服务模块

本模块提供文档相关的业务逻辑：
1. 文档上传和存储
2. 文档内容提取和处理
3. 文档向量化和索引
4. 文档搜索和检索
5. 文档管理和维护

Author: Assistant
Date: 2024
"""

import os
import uuid
import hashlib
import mimetypes
from datetime import datetime
from typing import Optional, List, Dict, Any, BinaryIO
from pathlib import Path

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, desc
from fastapi import HTTPException, status, UploadFile
from fastapi.responses import FileResponse

from ..core.config import get_settings
from ..core.logging import get_logger
from ..core.cache import get_cache_manager
from ..core.exceptions import (
    ValidationError, ResourceNotFoundError, ResourceConflictError,
    FileProcessingError, StorageError
)
from ..models.database import Document, DocumentStatus, FileUpload, User
from ..models.schemas import (
    DocumentCreate, DocumentUpdate, DocumentResponse,
    DocumentSearchRequest, DocumentSearchResponse,
    FileUploadResponse, DocumentStats
)

logger = get_logger(__name__)
settings = get_settings()
cache_manager = get_cache_manager()


class DocumentProcessor:
    """
    文档处理器
    
    负责不同类型文档的内容提取
    """
    
    def __init__(self):
        """
        初始化文档处理器
        """
        self.supported_types = {
            'text/plain': self._process_text,
            'text/markdown': self._process_markdown,
            'application/pdf': self._process_pdf,
            'application/vnd.openxmlformats-officedocument.wordprocessingml.document': self._process_docx,
            'application/msword': self._process_doc,
            'text/html': self._process_html,
            'application/json': self._process_json,
            'text/csv': self._process_csv,
            'application/vnd.ms-excel': self._process_excel,
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': self._process_excel
        }
    
    async def process_document(self, file_path: str, mime_type: str) -> Dict[str, Any]:
        """
        处理文档并提取内容
        
        Args:
            file_path: 文件路径
            mime_type: MIME类型
            
        Returns:
            Dict[str, Any]: 提取的内容和元数据
            
        Raises:
            FileProcessingError: 文件处理失败
        """
        try:
            if mime_type not in self.supported_types:
                raise FileProcessingError(f"不支持的文件类型: {mime_type}")
            
            processor = self.supported_types[mime_type]
            result = await processor(file_path)
            
            # 添加通用元数据
            file_stat = os.stat(file_path)
            result.update({
                'file_size': file_stat.st_size,
                'processed_at': datetime.now().isoformat(),
                'mime_type': mime_type
            })
            
            return result
            
        except Exception as e:
            logger.error(f"文档处理失败: {str(e)}", extra={'file_path': file_path, 'mime_type': mime_type})
            raise FileProcessingError(f"文档处理失败: {str(e)}")
    
    async def _process_text(self, file_path: str) -> Dict[str, Any]:
        """处理纯文本文件"""
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        return {
            'content': content,
            'word_count': len(content.split()),
            'char_count': len(content),
            'line_count': len(content.splitlines())
        }
    
    async def _process_markdown(self, file_path: str) -> Dict[str, Any]:
        """处理Markdown文件"""
        import markdown
        from bs4 import BeautifulSoup
        
        with open(file_path, 'r', encoding='utf-8') as f:
            md_content = f.read()
        
        # 转换为HTML
        html = markdown.markdown(md_content, extensions=['meta', 'toc', 'tables'])
        
        # 提取纯文本
        soup = BeautifulSoup(html, 'html.parser')
        text_content = soup.get_text()
        
        return {
            'content': text_content,
            'markdown_content': md_content,
            'html_content': html,
            'word_count': len(text_content.split()),
            'char_count': len(text_content)
        }
    
    async def _process_pdf(self, file_path: str) -> Dict[str, Any]:
        """处理PDF文件"""
        import PyPDF2
        import fitz  # PyMuPDF
        
        try:
            # 使用PyMuPDF提取文本（更好的文本提取）
            doc = fitz.open(file_path)
            content = ""
            metadata = {}
            
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                content += page.get_text()
            
            # 获取PDF元数据
            metadata = doc.metadata
            doc.close()
            
            return {
                'content': content,
                'page_count': len(doc),
                'word_count': len(content.split()),
                'char_count': len(content),
                'metadata': metadata
            }
            
        except Exception as e:
            # 备用方案：使用PyPDF2
            with open(file_path, 'rb') as f:
                reader = PyPDF2.PdfReader(f)
                content = ""
                
                for page in reader.pages:
                    content += page.extract_text()
                
                return {
                    'content': content,
                    'page_count': len(reader.pages),
                    'word_count': len(content.split()),
                    'char_count': len(content)
                }
    
    async def _process_docx(self, file_path: str) -> Dict[str, Any]:
        """处理DOCX文件"""
        from docx import Document as DocxDocument
        
        doc = DocxDocument(file_path)
        content = ""
        
        # 提取段落文本
        for paragraph in doc.paragraphs:
            content += paragraph.text + "\n"
        
        # 提取表格文本
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    content += cell.text + " "
                content += "\n"
        
        # 获取文档属性
        core_props = doc.core_properties
        metadata = {
            'title': core_props.title,
            'author': core_props.author,
            'subject': core_props.subject,
            'created': core_props.created.isoformat() if core_props.created else None,
            'modified': core_props.modified.isoformat() if core_props.modified else None
        }
        
        return {
            'content': content.strip(),
            'word_count': len(content.split()),
            'char_count': len(content),
            'paragraph_count': len(doc.paragraphs),
            'table_count': len(doc.tables),
            'metadata': metadata
        }
    
    async def _process_doc(self, file_path: str) -> Dict[str, Any]:
        """处理DOC文件"""
        import textract
        
        # 使用textract提取文本
        content = textract.process(file_path).decode('utf-8')
        
        return {
            'content': content,
            'word_count': len(content.split()),
            'char_count': len(content)
        }
    
    async def _process_html(self, file_path: str) -> Dict[str, Any]:
        """处理HTML文件"""
        from bs4 import BeautifulSoup
        
        with open(file_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
        
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # 提取纯文本
        text_content = soup.get_text()
        
        # 提取元数据
        title = soup.find('title')
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        meta_keywords = soup.find('meta', attrs={'name': 'keywords'})
        
        metadata = {
            'title': title.text if title else None,
            'description': meta_desc.get('content') if meta_desc else None,
            'keywords': meta_keywords.get('content') if meta_keywords else None
        }
        
        return {
            'content': text_content,
            'html_content': html_content,
            'word_count': len(text_content.split()),
            'char_count': len(text_content),
            'metadata': metadata
        }
    
    async def _process_json(self, file_path: str) -> Dict[str, Any]:
        """处理JSON文件"""
        import json
        
        with open(file_path, 'r', encoding='utf-8') as f:
            json_data = json.load(f)
        
        # 将JSON转换为文本
        content = json.dumps(json_data, ensure_ascii=False, indent=2)
        
        return {
            'content': content,
            'json_data': json_data,
            'word_count': len(content.split()),
            'char_count': len(content)
        }
    
    async def _process_csv(self, file_path: str) -> Dict[str, Any]:
        """处理CSV文件"""
        import pandas as pd
        
        df = pd.read_csv(file_path)
        
        # 转换为文本
        content = df.to_string()
        
        return {
            'content': content,
            'row_count': len(df),
            'column_count': len(df.columns),
            'columns': df.columns.tolist(),
            'word_count': len(content.split()),
            'char_count': len(content)
        }
    
    async def _process_excel(self, file_path: str) -> Dict[str, Any]:
        """处理Excel文件"""
        import pandas as pd
        
        # 读取所有工作表
        excel_file = pd.ExcelFile(file_path)
        content = ""
        sheet_info = []
        
        for sheet_name in excel_file.sheet_names:
            df = pd.read_excel(file_path, sheet_name=sheet_name)
            sheet_content = df.to_string()
            content += f"工作表: {sheet_name}\n{sheet_content}\n\n"
            
            sheet_info.append({
                'name': sheet_name,
                'row_count': len(df),
                'column_count': len(df.columns),
                'columns': df.columns.tolist()
            })
        
        return {
            'content': content,
            'sheet_count': len(excel_file.sheet_names),
            'sheets': sheet_info,
            'word_count': len(content.split()),
            'char_count': len(content)
        }


class DocumentService:
    """
    文档服务类
    
    提供文档管理的所有业务逻辑
    """
    
    def __init__(self):
        """
        初始化文档服务
        """
        self.processor = DocumentProcessor()
        self.logger = logger
        self.settings = settings
        self.cache_manager = cache_manager
        
        # 确保上传目录存在
        self.upload_dir = Path(settings.file.upload_dir)
        self.upload_dir.mkdir(parents=True, exist_ok=True)
    
    async def upload_document(
        self,
        file: UploadFile,
        user_id: uuid.UUID,
        knowledge_base_id: uuid.UUID = None,
        db: Session = None
    ) -> DocumentResponse:
        """
        上传文档
        
        Args:
            file: 上传的文件
            user_id: 用户ID
            knowledge_base_id: 知识库ID
            db: 数据库会话
            
        Returns:
            DocumentResponse: 文档响应数据
            
        Raises:
            ValidationError: 文件验证失败
            StorageError: 存储失败
        """
        try:
            # 验证文件
            await self._validate_file(file)
            
            # 生成文件名和路径
            file_id = str(uuid.uuid4())
            file_extension = Path(file.filename).suffix
            stored_filename = f"{file_id}{file_extension}"
            file_path = self.upload_dir / stored_filename
            
            # 保存文件
            content = await file.read()
            with open(file_path, 'wb') as f:
                f.write(content)
            
            # 计算文件哈希
            file_hash = hashlib.sha256(content).hexdigest()
            
            # 检查是否已存在相同文件
            existing_doc = db.query(Document).filter(
                Document.file_hash == file_hash,
                Document.owner_id == user_id
            ).first()
            
            if existing_doc:
                # 删除刚上传的文件
                os.remove(file_path)
                raise ResourceConflictError("文件已存在")
            
            # 获取MIME类型
            mime_type, _ = mimetypes.guess_type(file.filename)
            if not mime_type:
                mime_type = 'application/octet-stream'
            
            # 处理文档内容
            try:
                processed_data = await self.processor.process_document(
                    str(file_path), mime_type
                )
            except FileProcessingError as e:
                # 如果处理失败，仍然保存文件记录，但标记为处理失败
                processed_data = {
                    'content': '',
                    'error': str(e),
                    'file_size': len(content)
                }
            
            # 创建文档记录
            document = Document(
                title=file.filename,
                filename=file.filename,
                file_path=str(file_path),
                file_size=len(content),
                file_hash=file_hash,
                mime_type=mime_type,
                content=processed_data.get('content', ''),
                metadata=processed_data.get('metadata', {}),
                word_count=processed_data.get('word_count', 0),
                owner_id=user_id,
                knowledge_base_id=knowledge_base_id,
                status=DocumentStatus.PROCESSED if processed_data.get('content') else DocumentStatus.FAILED
            )
            
            db.add(document)
            db.commit()
            db.refresh(document)
            
            # 记录文件上传
            file_upload = FileUpload(
                filename=file.filename,
                file_size=len(content),
                mime_type=mime_type,
                file_path=str(file_path),
                user_id=user_id,
                document_id=document.id
            )
            
            db.add(file_upload)
            db.commit()
            
            self.logger.info(
                f"文档上传成功",
                extra={
                    "document_id": str(document.id),
                    "filename": file.filename,
                    "user_id": str(user_id),
                    "file_size": len(content)
                }
            )
            
            return DocumentResponse.from_orm(document)
            
        except (ValidationError, ResourceConflictError):
            raise
        except Exception as e:
            # 清理已上传的文件
            if 'file_path' in locals() and os.path.exists(file_path):
                os.remove(file_path)
            
            db.rollback()
            self.logger.error(
                f"文档上传失败: {str(e)}",
                extra={
                    "filename": file.filename,
                    "user_id": str(user_id),
                    "error": str(e)
                }
            )
            raise StorageError(f"文档上传失败: {str(e)}")
    
    async def get_document(
        self,
        document_id: uuid.UUID,
        user_id: uuid.UUID,
        db: Session
    ) -> DocumentResponse:
        """
        获取文档信息
        
        Args:
            document_id: 文档ID
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            DocumentResponse: 文档响应数据
            
        Raises:
            ResourceNotFoundError: 文档不存在
        """
        document = db.query(Document).filter(
            Document.id == document_id,
            Document.owner_id == user_id
        ).first()
        
        if not document:
            raise ResourceNotFoundError("文档不存在")
        
        return DocumentResponse.from_orm(document)
    
    async def update_document(
        self,
        document_id: uuid.UUID,
        document_data: DocumentUpdate,
        user_id: uuid.UUID,
        db: Session
    ) -> DocumentResponse:
        """
        更新文档信息
        
        Args:
            document_id: 文档ID
            document_data: 更新数据
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            DocumentResponse: 更新后的文档数据
            
        Raises:
            ResourceNotFoundError: 文档不存在
        """
        try:
            document = db.query(Document).filter(
                Document.id == document_id,
                Document.owner_id == user_id
            ).first()
            
            if not document:
                raise ResourceNotFoundError("文档不存在")
            
            # 更新字段
            update_data = document_data.dict(exclude_unset=True)
            for field, value in update_data.items():
                setattr(document, field, value)
            
            document.updated_at = datetime.now()
            db.commit()
            db.refresh(document)
            
            # 清除缓存
            cache_key = f"document:{document_id}"
            await self.cache_manager.delete(cache_key)
            
            self.logger.info(
                f"文档更新成功",
                extra={
                    "document_id": str(document_id),
                    "user_id": str(user_id),
                    "updated_fields": list(update_data.keys())
                }
            )
            
            return DocumentResponse.from_orm(document)
            
        except ResourceNotFoundError:
            raise
        except Exception as e:
            db.rollback()
            self.logger.error(
                f"文档更新失败: {str(e)}",
                extra={
                    "document_id": str(document_id),
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="文档更新失败"
            )
    
    async def delete_document(
        self,
        document_id: uuid.UUID,
        user_id: uuid.UUID,
        db: Session
    ) -> bool:
        """
        删除文档
        
        Args:
            document_id: 文档ID
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            bool: 是否成功
            
        Raises:
            ResourceNotFoundError: 文档不存在
        """
        try:
            document = db.query(Document).filter(
                Document.id == document_id,
                Document.owner_id == user_id
            ).first()
            
            if not document:
                raise ResourceNotFoundError("文档不存在")
            
            # 删除物理文件
            if document.file_path and os.path.exists(document.file_path):
                os.remove(document.file_path)
            
            # 删除数据库记录
            db.delete(document)
            db.commit()
            
            # 清除缓存
            cache_key = f"document:{document_id}"
            await self.cache_manager.delete(cache_key)
            
            self.logger.info(
                f"文档删除成功",
                extra={
                    "document_id": str(document_id),
                    "user_id": str(user_id)
                }
            )
            
            return True
            
        except ResourceNotFoundError:
            raise
        except Exception as e:
            db.rollback()
            self.logger.error(
                f"文档删除失败: {str(e)}",
                extra={
                    "document_id": str(document_id),
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="文档删除失败"
            )
    
    async def search_documents(
        self,
        search_request: DocumentSearchRequest,
        user_id: uuid.UUID,
        db: Session
    ) -> DocumentSearchResponse:
        """
        搜索文档
        
        Args:
            search_request: 搜索请求
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            DocumentSearchResponse: 搜索结果
        """
        try:
            query = db.query(Document).filter(Document.owner_id == user_id)
            
            # 关键词搜索
            if search_request.query:
                search_pattern = f"%{search_request.query}%"
                query = query.filter(
                    or_(
                        Document.title.ilike(search_pattern),
                        Document.content.ilike(search_pattern),
                        Document.filename.ilike(search_pattern)
                    )
                )
            
            # 知识库过滤
            if search_request.knowledge_base_id:
                query = query.filter(Document.knowledge_base_id == search_request.knowledge_base_id)
            
            # 文件类型过滤
            if search_request.file_type:
                query = query.filter(Document.mime_type.like(f"{search_request.file_type}%"))
            
            # 状态过滤
            if search_request.status:
                query = query.filter(Document.status == search_request.status)
            
            # 日期范围过滤
            if search_request.date_from:
                query = query.filter(Document.created_at >= search_request.date_from)
            if search_request.date_to:
                query = query.filter(Document.created_at <= search_request.date_to)
            
            # 排序
            if search_request.sort_by == "created_at":
                query = query.order_by(desc(Document.created_at))
            elif search_request.sort_by == "updated_at":
                query = query.order_by(desc(Document.updated_at))
            elif search_request.sort_by == "title":
                query = query.order_by(Document.title)
            elif search_request.sort_by == "file_size":
                query = query.order_by(desc(Document.file_size))
            else:
                query = query.order_by(desc(Document.created_at))
            
            # 获取总数
            total = query.count()
            
            # 分页
            documents = query.offset(search_request.skip).limit(search_request.limit).all()
            
            return DocumentSearchResponse(
                documents=[DocumentResponse.from_orm(doc) for doc in documents],
                total=total,
                skip=search_request.skip,
                limit=search_request.limit
            )
            
        except Exception as e:
            self.logger.error(
                f"文档搜索失败: {str(e)}",
                extra={
                    "user_id": str(user_id),
                    "query": search_request.query,
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="文档搜索失败"
            )
    
    async def download_document(
        self,
        document_id: uuid.UUID,
        user_id: uuid.UUID,
        db: Session
    ) -> FileResponse:
        """
        下载文档
        
        Args:
            document_id: 文档ID
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            FileResponse: 文件响应
            
        Raises:
            ResourceNotFoundError: 文档不存在
        """
        document = db.query(Document).filter(
            Document.id == document_id,
            Document.owner_id == user_id
        ).first()
        
        if not document:
            raise ResourceNotFoundError("文档不存在")
        
        if not document.file_path or not os.path.exists(document.file_path):
            raise ResourceNotFoundError("文件不存在")
        
        return FileResponse(
            path=document.file_path,
            filename=document.filename,
            media_type=document.mime_type
        )
    
    async def get_document_stats(
        self,
        user_id: uuid.UUID,
        db: Session
    ) -> DocumentStats:
        """
        获取文档统计信息
        
        Args:
            user_id: 用户ID
            db: 数据库会话
            
        Returns:
            DocumentStats: 文档统计数据
        """
        try:
            # 基础统计
            total_documents = db.query(Document).filter(Document.owner_id == user_id).count()
            
            # 按状态统计
            status_stats = db.query(
                Document.status,
                func.count(Document.id)
            ).filter(Document.owner_id == user_id).group_by(Document.status).all()
            
            # 按类型统计
            type_stats = db.query(
                Document.mime_type,
                func.count(Document.id)
            ).filter(Document.owner_id == user_id).group_by(Document.mime_type).all()
            
            # 存储统计
            total_size_result = db.query(func.sum(Document.file_size)).filter(
                Document.owner_id == user_id
            ).scalar()
            total_size = total_size_result or 0
            
            # 本月统计
            now = datetime.now()
            month_start = datetime(now.year, now.month, 1)
            
            monthly_documents = db.query(Document).filter(
                Document.owner_id == user_id,
                Document.created_at >= month_start
            ).count()
            
            return DocumentStats(
                total_documents=total_documents,
                total_size=total_size,
                monthly_documents=monthly_documents,
                status_distribution={status.value: count for status, count in status_stats},
                type_distribution=dict(type_stats)
            )
            
        except Exception as e:
            self.logger.error(
                f"获取文档统计失败: {str(e)}",
                extra={
                    "user_id": str(user_id),
                    "error": str(e)
                }
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="获取文档统计失败"
            )
    
    async def _validate_file(self, file: UploadFile):
        """
        验证上传文件
        
        Args:
            file: 上传的文件
            
        Raises:
            ValidationError: 文件验证失败
        """
        # 检查文件名
        if not file.filename:
            raise ValidationError("文件名不能为空")
        
        # 检查文件大小
        content = await file.read()
        await file.seek(0)  # 重置文件指针
        
        if len(content) == 0:
            raise ValidationError("文件不能为空")
        
        if len(content) > self.settings.file.max_file_size:
            raise ValidationError(f"文件大小超过限制 ({self.settings.file.max_file_size} bytes)")
        
        # 检查文件类型
        mime_type, _ = mimetypes.guess_type(file.filename)
        if mime_type and mime_type not in self.processor.supported_types:
            raise ValidationError(f"不支持的文件类型: {mime_type}")


# 全局文档服务实例
_document_service = None


def get_document_service() -> DocumentService:
    """
    获取文档服务实例
    
    Returns:
        DocumentService: 文档服务实例
    """
    global _document_service
    if _document_service is None:
        _document_service = DocumentService()
    return _document_service


if __name__ == "__main__":
    # 测试代码
    import asyncio
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from ..models.database import Base, create_tables
    
    # 创建测试数据库
    engine = create_engine("sqlite:///:memory:", echo=True)
    create_tables(engine)
    
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    
    # 创建文档服务
    document_service = DocumentService()
    
    async def test_document_service():
        print("文档服务测试开始...")
        
        # 测试文档处理器
        processor = DocumentProcessor()
        
        # 创建测试文本文件
        test_file = "/tmp/test.txt"
        with open(test_file, 'w', encoding='utf-8') as f:
            f.write("这是一个测试文档\n包含多行文本\n用于测试文档处理功能")
        
        try:
            result = await processor.process_document(test_file, 'text/plain')
            print(f"文档处理结果: {result}")
        except Exception as e:
            print(f"文档处理失败: {e}")
        finally:
            if os.path.exists(test_file):
                os.remove(test_file)
        
        session.close()
    
    # 运行测试
    asyncio.run(test_document_service())
    print("文档服务测试完成！")