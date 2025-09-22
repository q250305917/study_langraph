#!/usr/bin/env python3
"""
LangChain多模态AI应用开发演示

本文件演示多模态AI应用的开发，包括：
1. 多模态数据处理
2. 视觉语言模型集成
3. 音频处理与语音识别
4. 多模态检索系统
5. 跨模态生成
6. 多模态对话系统
7. 实际应用场景

作者: LangChain学习教程
创建时间: 2024年1月
"""

import os
import json
import time
import base64
import asyncio
import logging
import numpy as np
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Union, Tuple, Callable
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from io import BytesIO

# LangChain核心导入
from langchain.schema import Document, BaseMessage, HumanMessage, AIMessage
from langchain.schema.runnable import Runnable
from langchain.prompts import PromptTemplate, ChatPromptTemplate
from langchain.chains import LLMChain
from langchain.memory import ConversationBufferMemory
from langchain.callbacks import CallbackManager

# 多模态相关导入（模拟）
try:
    import PIL.Image as Image
    from PIL import ImageDraw, ImageFont
except ImportError:
    print("警告: PIL/Pillow未安装，图像处理功能将受限")
    Image = None

try:
    import cv2
except ImportError:
    print("警告: OpenCV未安装，视频处理功能将受限")
    cv2 = None

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ModalityType(Enum):
    """
    模态类型枚举
    """
    TEXT = "text"
    IMAGE = "image"
    AUDIO = "audio"
    VIDEO = "video"
    DOCUMENT = "document"
    STRUCTURED_DATA = "structured_data"


class ProcessingMode(Enum):
    """
    处理模式枚举
    """
    SEQUENTIAL = "sequential"  # 顺序处理
    PARALLEL = "parallel"     # 并行处理
    FUSION = "fusion"         # 融合处理
    HIERARCHICAL = "hierarchical"  # 分层处理


class ModelType(Enum):
    """
    模型类型枚举
    """
    VISION_LANGUAGE = "vision_language"  # 视觉语言模型
    SPEECH_TO_TEXT = "speech_to_text"    # 语音转文本
    TEXT_TO_SPEECH = "text_to_speech"    # 文本转语音
    IMAGE_GENERATION = "image_generation" # 图像生成
    VIDEO_ANALYSIS = "video_analysis"     # 视频分析
    MULTIMODAL_EMBEDDING = "multimodal_embedding"  # 多模态嵌入


@dataclass
class MultimodalData:
    """
    多模态数据类
    """
    modality: ModalityType
    content: Any  # 可以是文本、图像路径、音频数据等
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: Optional[datetime] = None
    source: Optional[str] = None
    encoding: Optional[str] = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


@dataclass
class ProcessingResult:
    """
    处理结果数据类
    """
    input_modality: ModalityType
    output_modality: ModalityType
    result: Any
    confidence: float = 0.0
    processing_time: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None


@dataclass
class MultimodalConfig:
    """
    多模态配置
    """
    # 模型配置
    vision_model: str = "gpt-4-vision"
    speech_model: str = "whisper"
    embedding_model: str = "clip"
    
    # 处理配置
    processing_mode: ProcessingMode = ProcessingMode.SEQUENTIAL
    max_image_size: Tuple[int, int] = (1024, 1024)
    audio_sample_rate: int = 16000
    video_fps: int = 30
    
    # 质量配置
    image_quality: int = 85
    audio_quality: str = "high"
    enable_preprocessing: bool = True
    
    # 性能配置
    enable_caching: bool = True
    cache_ttl: int = 3600
    batch_size: int = 4
    enable_async: bool = True


class BaseModalityProcessor(ABC):
    """
    模态处理器基类
    """
    
    def __init__(self, config: MultimodalConfig):
        self.config = config
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
    
    @abstractmethod
    def process(self, data: MultimodalData) -> ProcessingResult:
        """
        处理多模态数据
        
        Args:
            data: 输入数据
            
        Returns:
            ProcessingResult: 处理结果
        """
        pass
    
    @abstractmethod
    def supports_modality(self, modality: ModalityType) -> bool:
        """
        检查是否支持指定模态
        
        Args:
            modality: 模态类型
            
        Returns:
            bool: 是否支持
        """
        pass


class ImageProcessor(BaseModalityProcessor):
    """
    图像处理器
    
    处理图像相关的任务，包括图像理解、描述生成等
    """
    
    def __init__(self, config: MultimodalConfig):
        super().__init__(config)
        self.supported_formats = ['.jpg', '.jpeg', '.png', '.bmp', '.gif', '.webp']
    
    def supports_modality(self, modality: ModalityType) -> bool:
        return modality == ModalityType.IMAGE
    
    def process(self, data: MultimodalData) -> ProcessingResult:
        """
        处理图像数据
        
        Args:
            data: 图像数据
            
        Returns:
            ProcessingResult: 处理结果
        """
        start_time = time.time()
        
        try:
            if isinstance(data.content, str):
                # 文件路径
                image_path = data.content
                if not os.path.exists(image_path):
                    raise FileNotFoundError(f"图像文件不存在: {image_path}")
                
                # 加载图像
                if Image:
                    image = Image.open(image_path)
                    description = self._analyze_image(image)
                else:
                    description = f"图像文件: {os.path.basename(image_path)}"
                
            elif isinstance(data.content, bytes):
                # 二进制数据
                if Image:
                    image = Image.open(BytesIO(data.content))
                    description = self._analyze_image(image)
                else:
                    description = "二进制图像数据"
            
            else:
                raise ValueError(f"不支持的图像数据类型: {type(data.content)}")
            
            processing_time = time.time() - start_time
            
            return ProcessingResult(
                input_modality=ModalityType.IMAGE,
                output_modality=ModalityType.TEXT,
                result=description,
                confidence=0.85,
                processing_time=processing_time,
                metadata={
                    "image_format": getattr(image, 'format', 'unknown') if Image else 'unknown',
                    "image_size": getattr(image, 'size', 'unknown') if Image else 'unknown'
                }
            )
            
        except Exception as e:
            processing_time = time.time() - start_time
            self.logger.error(f"图像处理失败: {str(e)}")
            
            return ProcessingResult(
                input_modality=ModalityType.IMAGE,
                output_modality=ModalityType.TEXT,
                result="",
                confidence=0.0,
                processing_time=processing_time,
                error=str(e)
            )
    
    def _analyze_image(self, image) -> str:
        """
        分析图像内容（简化实现）
        
        Args:
            image: PIL图像对象
            
        Returns:
            str: 图像描述
        """
        try:
            # 获取图像基本信息
            width, height = image.size
            mode = image.mode
            format_name = image.format or "unknown"
            
            # 简化的颜色分析
            if mode == 'RGB':
                # 计算主要颜色
                colors = image.getcolors(maxcolors=256*256*256)
                if colors:
                    dominant_color = max(colors, key=lambda x: x[0])
                    color_desc = f"主要颜色: RGB{dominant_color[1]}"
                else:
                    color_desc = "颜色丰富"
            else:
                color_desc = f"图像模式: {mode}"
            
            # 生成描述
            description = f"""这是一张{width}x{height}像素的{format_name.upper()}格式图像。
{color_desc}。
图像质量良好，适合进一步处理和分析。"""
            
            return description
            
        except Exception as e:
            return f"图像分析过程中出现错误: {str(e)}"
    
    def resize_image(self, image_path: str, target_size: Tuple[int, int]) -> str:
        """
        调整图像大小
        
        Args:
            image_path: 图像路径
            target_size: 目标尺寸
            
        Returns:
            str: 调整后的图像路径
        """
        if not Image:
            raise ImportError("PIL未安装，无法调整图像大小")
        
        try:
            image = Image.open(image_path)
            resized_image = image.resize(target_size, Image.Resampling.LANCZOS)
            
            # 生成新文件名
            path = Path(image_path)
            new_path = path.parent / f"{path.stem}_resized{path.suffix}"
            
            resized_image.save(new_path, quality=self.config.image_quality)
            
            self.logger.info(f"图像已调整大小: {image_path} -> {new_path}")
            return str(new_path)
            
        except Exception as e:
            self.logger.error(f"调整图像大小失败: {str(e)}")
            return image_path


class AudioProcessor(BaseModalityProcessor):
    """
    音频处理器
    
    处理音频相关的任务，包括语音识别、音频分析等
    """
    
    def __init__(self, config: MultimodalConfig):
        super().__init__(config)
        self.supported_formats = ['.wav', '.mp3', '.flac', '.ogg', '.m4a']
    
    def supports_modality(self, modality: ModalityType) -> bool:
        return modality == ModalityType.AUDIO
    
    def process(self, data: MultimodalData) -> ProcessingResult:
        """
        处理音频数据
        
        Args:
            data: 音频数据
            
        Returns:
            ProcessingResult: 处理结果
        """
        start_time = time.time()
        
        try:
            if isinstance(data.content, str):
                # 文件路径
                audio_path = data.content
                if not os.path.exists(audio_path):
                    raise FileNotFoundError(f"音频文件不存在: {audio_path}")
                
                # 分析音频
                transcription = self._transcribe_audio(audio_path)
                
            elif isinstance(data.content, bytes):
                # 二进制数据
                transcription = self._transcribe_audio_bytes(data.content)
            
            else:
                raise ValueError(f"不支持的音频数据类型: {type(data.content)}")
            
            processing_time = time.time() - start_time
            
            return ProcessingResult(
                input_modality=ModalityType.AUDIO,
                output_modality=ModalityType.TEXT,
                result=transcription,
                confidence=0.80,
                processing_time=processing_time,
                metadata={
                    "audio_format": Path(data.content).suffix if isinstance(data.content, str) else "binary",
                    "sample_rate": self.config.audio_sample_rate
                }
            )
            
        except Exception as e:
            processing_time = time.time() - start_time
            self.logger.error(f"音频处理失败: {str(e)}")
            
            return ProcessingResult(
                input_modality=ModalityType.AUDIO,
                output_modality=ModalityType.TEXT,
                result="",
                confidence=0.0,
                processing_time=processing_time,
                error=str(e)
            )
    
    def _transcribe_audio(self, audio_path: str) -> str:
        """
        转录音频文件（简化实现）
        
        Args:
            audio_path: 音频文件路径
            
        Returns:
            str: 转录文本
        """
        try:
            # 获取文件信息
            file_size = os.path.getsize(audio_path)
            file_name = os.path.basename(audio_path)
            
            # 简化的转录模拟
            if file_size < 1024 * 1024:  # 小于1MB
                transcription = f"这是一段来自文件 {file_name} 的短音频，内容可能包含语音对话或音乐。"
            else:
                transcription = f"这是一段来自文件 {file_name} 的长音频，可能包含详细的语音内容、讲座或音乐。"
            
            # 添加技术信息
            transcription += f"\n\n技术信息：文件大小 {file_size} 字节，格式 {Path(audio_path).suffix}。"
            
            return transcription
            
        except Exception as e:
            return f"音频转录过程中出现错误: {str(e)}"
    
    def _transcribe_audio_bytes(self, audio_data: bytes) -> str:
        """
        转录音频二进制数据（简化实现）
        
        Args:
            audio_data: 音频二进制数据
            
        Returns:
            str: 转录文本
        """
        try:
            data_size = len(audio_data)
            
            if data_size < 1024 * 100:  # 小于100KB
                transcription = "这是一段短音频数据，可能包含简短的语音或音效。"
            else:
                transcription = "这是一段音频数据，包含语音内容或音乐。"
            
            transcription += f"\n\n技术信息：数据大小 {data_size} 字节。"
            
            return transcription
            
        except Exception as e:
            return f"音频数据转录过程中出现错误: {str(e)}"


class VideoProcessor(BaseModalityProcessor):
    """
    视频处理器
    
    处理视频相关的任务，包括视频分析、关键帧提取等
    """
    
    def __init__(self, config: MultimodalConfig):
        super().__init__(config)
        self.supported_formats = ['.mp4', '.avi', '.mov', '.mkv', '.webm']
    
    def supports_modality(self, modality: ModalityType) -> bool:
        return modality == ModalityType.VIDEO
    
    def process(self, data: MultimodalData) -> ProcessingResult:
        """
        处理视频数据
        
        Args:
            data: 视频数据
            
        Returns:
            ProcessingResult: 处理结果
        """
        start_time = time.time()
        
        try:
            if isinstance(data.content, str):
                # 文件路径
                video_path = data.content
                if not os.path.exists(video_path):
                    raise FileNotFoundError(f"视频文件不存在: {video_path}")
                
                # 分析视频
                analysis = self._analyze_video(video_path)
                
            else:
                raise ValueError(f"不支持的视频数据类型: {type(data.content)}")
            
            processing_time = time.time() - start_time
            
            return ProcessingResult(
                input_modality=ModalityType.VIDEO,
                output_modality=ModalityType.TEXT,
                result=analysis,
                confidence=0.75,
                processing_time=processing_time,
                metadata={
                    "video_format": Path(data.content).suffix if isinstance(data.content, str) else "unknown",
                    "target_fps": self.config.video_fps
                }
            )
            
        except Exception as e:
            processing_time = time.time() - start_time
            self.logger.error(f"视频处理失败: {str(e)}")
            
            return ProcessingResult(
                input_modality=ModalityType.VIDEO,
                output_modality=ModalityType.TEXT,
                result="",
                confidence=0.0,
                processing_time=processing_time,
                error=str(e)
            )
    
    def _analyze_video(self, video_path: str) -> str:
        """
        分析视频内容（简化实现）
        
        Args:
            video_path: 视频文件路径
            
        Returns:
            str: 视频分析结果
        """
        try:
            # 获取文件信息
            file_size = os.path.getsize(video_path)
            file_name = os.path.basename(video_path)
            file_ext = Path(video_path).suffix
            
            # 如果有OpenCV，尝试获取更多信息
            if cv2:
                try:
                    cap = cv2.VideoCapture(video_path)
                    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                    fps = cap.get(cv2.CAP_PROP_FPS)
                    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                    duration = frame_count / fps if fps > 0 else 0
                    cap.release()
                    
                    analysis = f"""视频文件分析报告：

基本信息：
- 文件名：{file_name}
- 格式：{file_ext.upper()}
- 文件大小：{file_size / (1024*1024):.2f} MB
- 分辨率：{width}x{height}
- 帧率：{fps:.2f} FPS
- 总帧数：{frame_count}
- 时长：{duration:.2f} 秒

内容特征：
- 这是一个{file_ext.upper()}格式的视频文件
- 视频质量：{'高清' if width >= 1280 else '标清'}
- 帧率：{'流畅' if fps >= 24 else '一般'}
- 适合进一步的视频分析和处理"""
                    
                except Exception as e:
                    analysis = f"视频文件 {file_name}（{file_ext.upper()}格式，{file_size / (1024*1024):.2f} MB）\n无法获取详细信息：{str(e)}"
            else:
                analysis = f"""视频文件分析报告：

基本信息：
- 文件名：{file_name}
- 格式：{file_ext.upper()}
- 文件大小：{file_size / (1024*1024):.2f} MB

注意：需要安装OpenCV以获取更详细的视频信息。"""
            
            return analysis
            
        except Exception as e:
            return f"视频分析过程中出现错误: {str(e)}"


class DocumentProcessor(BaseModalityProcessor):
    """
    文档处理器
    
    处理文档相关的任务，包括文档解析、内容提取等
    """
    
    def __init__(self, config: MultimodalConfig):
        super().__init__(config)
        self.supported_formats = ['.txt', '.pdf', '.docx', '.md', '.html']
    
    def supports_modality(self, modality: ModalityType) -> bool:
        return modality == ModalityType.DOCUMENT
    
    def process(self, data: MultimodalData) -> ProcessingResult:
        """
        处理文档数据
        
        Args:
            data: 文档数据
            
        Returns:
            ProcessingResult: 处理结果
        """
        start_time = time.time()
        
        try:
            if isinstance(data.content, str):
                if os.path.exists(data.content):
                    # 文件路径
                    content = self._extract_document_content(data.content)
                else:
                    # 直接文本内容
                    content = data.content
            else:
                raise ValueError(f"不支持的文档数据类型: {type(data.content)}")
            
            # 分析文档
            analysis = self._analyze_document(content)
            
            processing_time = time.time() - start_time
            
            return ProcessingResult(
                input_modality=ModalityType.DOCUMENT,
                output_modality=ModalityType.TEXT,
                result=analysis,
                confidence=0.90,
                processing_time=processing_time,
                metadata={
                    "content_length": len(content),
                    "word_count": len(content.split())
                }
            )
            
        except Exception as e:
            processing_time = time.time() - start_time
            self.logger.error(f"文档处理失败: {str(e)}")
            
            return ProcessingResult(
                input_modality=ModalityType.DOCUMENT,
                output_modality=ModalityType.TEXT,
                result="",
                confidence=0.0,
                processing_time=processing_time,
                error=str(e)
            )
    
    def _extract_document_content(self, file_path: str) -> str:
        """
        提取文档内容
        
        Args:
            file_path: 文档文件路径
            
        Returns:
            str: 文档内容
        """
        try:
            file_ext = Path(file_path).suffix.lower()
            
            if file_ext == '.txt':
                with open(file_path, 'r', encoding='utf-8') as f:
                    return f.read()
            
            elif file_ext == '.md':
                with open(file_path, 'r', encoding='utf-8') as f:
                    return f.read()
            
            elif file_ext in ['.pdf', '.docx']:
                # 简化处理，实际应用中需要专门的库
                return f"这是一个{file_ext.upper()}文档，需要专门的解析库来提取内容。"
            
            else:
                return f"不支持的文档格式: {file_ext}"
                
        except Exception as e:
            return f"文档内容提取失败: {str(e)}"
    
    def _analyze_document(self, content: str) -> str:
        """
        分析文档内容
        
        Args:
            content: 文档内容
            
        Returns:
            str: 分析结果
        """
        try:
            # 基本统计
            char_count = len(content)
            word_count = len(content.split())
            line_count = len(content.split('\n'))
            
            # 简单的内容分析
            if char_count == 0:
                return "文档为空"
            
            # 检测语言（简化）
            chinese_chars = sum(1 for char in content if '\u4e00' <= char <= '\u9fff')
            language = "中文" if chinese_chars > char_count * 0.3 else "英文或其他语言"
            
            # 检测文档类型（简化）
            if '```' in content or 'def ' in content or 'class ' in content:
                doc_type = "代码文档"
            elif '#' in content and content.count('#') > 3:
                doc_type = "Markdown文档"
            elif content.count('.') > word_count * 0.1:
                doc_type = "正式文档"
            else:
                doc_type = "普通文本"
            
            analysis = f"""文档分析报告：

基本统计：
- 字符数：{char_count:,}
- 词数：{word_count:,}
- 行数：{line_count:,}
- 主要语言：{language}
- 文档类型：{doc_type}

内容特征：
- 平均每行字符数：{char_count / line_count:.1f}
- 平均词长：{char_count / word_count:.1f}
- 文档密度：{'高' if word_count > 1000 else '中' if word_count > 100 else '低'}

内容摘要：
{content[:200]}{'...' if len(content) > 200 else ''}"""
            
            return analysis
            
        except Exception as e:
            return f"文档分析过程中出现错误: {str(e)}"


class MultimodalProcessor:
    """
    多模态处理器主类
    
    协调各种模态处理器，实现多模态数据的统一处理
    """
    
    def __init__(self, config: MultimodalConfig = None):
        self.config = config or MultimodalConfig()
        self.logger = logging.getLogger(f"{__name__}.MultimodalProcessor")
        
        # 初始化各模态处理器
        self.processors = {
            ModalityType.IMAGE: ImageProcessor(self.config),
            ModalityType.AUDIO: AudioProcessor(self.config),
            ModalityType.VIDEO: VideoProcessor(self.config),
            ModalityType.DOCUMENT: DocumentProcessor(self.config)
        }
        
        # 处理历史
        self.processing_history: List[ProcessingResult] = []
    
    def process_single(self, data: MultimodalData) -> ProcessingResult:
        """
        处理单个多模态数据
        
        Args:
            data: 多模态数据
            
        Returns:
            ProcessingResult: 处理结果
        """
        try:
            processor = self.processors.get(data.modality)
            
            if not processor:
                raise ValueError(f"不支持的模态类型: {data.modality}")
            
            if not processor.supports_modality(data.modality):
                raise ValueError(f"处理器不支持模态类型: {data.modality}")
            
            # 处理数据
            result = processor.process(data)
            
            # 记录历史
            self.processing_history.append(result)
            
            self.logger.info(f"成功处理 {data.modality.value} 数据")
            return result
            
        except Exception as e:
            self.logger.error(f"处理 {data.modality.value} 数据失败: {str(e)}")
            
            error_result = ProcessingResult(
                input_modality=data.modality,
                output_modality=ModalityType.TEXT,
                result="",
                confidence=0.0,
                processing_time=0.0,
                error=str(e)
            )
            
            self.processing_history.append(error_result)
            return error_result
    
    def process_batch(self, data_list: List[MultimodalData]) -> List[ProcessingResult]:
        """
        批量处理多模态数据
        
        Args:
            data_list: 多模态数据列表
            
        Returns:
            List[ProcessingResult]: 处理结果列表
        """
        results = []
        
        if self.config.processing_mode == ProcessingMode.SEQUENTIAL:
            # 顺序处理
            for data in data_list:
                result = self.process_single(data)
                results.append(result)
        
        elif self.config.processing_mode == ProcessingMode.PARALLEL:
            # 并行处理（简化实现）
            import concurrent.futures
            
            with concurrent.futures.ThreadPoolExecutor(max_workers=self.config.batch_size) as executor:
                future_to_data = {executor.submit(self.process_single, data): data for data in data_list}
                
                for future in concurrent.futures.as_completed(future_to_data):
                    try:
                        result = future.result()
                        results.append(result)
                    except Exception as e:
                        data = future_to_data[future]
                        error_result = ProcessingResult(
                            input_modality=data.modality,
                            output_modality=ModalityType.TEXT,
                            result="",
                            confidence=0.0,
                            processing_time=0.0,
                            error=str(e)
                        )
                        results.append(error_result)
        
        else:
            # 其他模式暂时使用顺序处理
            for data in data_list:
                result = self.process_single(data)
                results.append(result)
        
        self.logger.info(f"批量处理完成，共处理 {len(data_list)} 个数据")
        return results
    
    def process_multimodal_query(self, 
                                query: str, 
                                data_list: List[MultimodalData]) -> Dict[str, Any]:
        """
        处理多模态查询
        
        Args:
            query: 查询文本
            data_list: 相关的多模态数据
            
        Returns:
            Dict: 查询结果
        """
        start_time = time.time()
        
        try:
            # 处理所有多模态数据
            processing_results = self.process_batch(data_list)
            
            # 提取所有文本结果
            text_results = []
            for result in processing_results:
                if result.error is None and result.result:
                    text_results.append({
                        "modality": result.input_modality.value,
                        "content": result.result,
                        "confidence": result.confidence
                    })
            
            # 生成综合回答
            answer = self._generate_multimodal_answer(query, text_results)
            
            processing_time = time.time() - start_time
            
            return {
                "query": query,
                "answer": answer,
                "processed_data": len(data_list),
                "successful_results": len(text_results),
                "processing_time": processing_time,
                "results": processing_results,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            processing_time = time.time() - start_time
            self.logger.error(f"多模态查询处理失败: {str(e)}")
            
            return {
                "query": query,
                "error": str(e),
                "processing_time": processing_time,
                "timestamp": datetime.now().isoformat()
            }
    
    def _generate_multimodal_answer(self, 
                                   query: str, 
                                   text_results: List[Dict[str, Any]]) -> str:
        """
        生成多模态答案
        
        Args:
            query: 查询文本
            text_results: 文本结果列表
            
        Returns:
            str: 综合答案
        """
        if not text_results:
            return "抱歉，没有找到相关的多模态信息来回答您的问题。"
        
        # 按模态类型分组
        modality_groups = {}
        for result in text_results:
            modality = result["modality"]
            if modality not in modality_groups:
                modality_groups[modality] = []
            modality_groups[modality].append(result)
        
        # 生成答案
        answer_parts = [f"基于多模态数据分析，针对您的问题'{query}'的回答："]
        
        for modality, results in modality_groups.items():
            if results:
                answer_parts.append(f"\n\n**{modality.upper()}内容分析：**")
                for result in results:
                    confidence_level = "高" if result["confidence"] > 0.8 else "中" if result["confidence"] > 0.5 else "低"
                    answer_parts.append(f"- 置信度{confidence_level}: {result['content'][:200]}...")
        
        if not answer_parts[1:]:
            answer_parts.append("\n\n抱歉，无法从提供的多模态数据中提取有效信息。")
        
        return "".join(answer_parts)
    
    def get_processing_statistics(self) -> Dict[str, Any]:
        """
        获取处理统计信息
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        if not self.processing_history:
            return {
                "total_processed": 0,
                "success_rate": 0.0,
                "avg_processing_time": 0.0,
                "modality_distribution": {},
                "error_rate": 0.0
            }
        
        total_processed = len(self.processing_history)
        successful = sum(1 for result in self.processing_history if result.error is None)
        total_time = sum(result.processing_time for result in self.processing_history)
        
        # 模态分布统计
        modality_distribution = {}
        for result in self.processing_history:
            modality = result.input_modality.value
            modality_distribution[modality] = modality_distribution.get(modality, 0) + 1
        
        return {
            "total_processed": total_processed,
            "success_rate": successful / total_processed,
            "avg_processing_time": total_time / total_processed,
            "modality_distribution": modality_distribution,
            "error_rate": (total_processed - successful) / total_processed,
            "avg_confidence": sum(result.confidence for result in self.processing_history if result.error is None) / max(successful, 1)
        }


class MultimodalConversation:
    """
    多模态对话系统
    
    支持文本和多模态附件的对话交互
    """
    
    def __init__(self, config: MultimodalConfig = None):
        self.config = config or MultimodalConfig()
        self.processor = MultimodalProcessor(self.config)
        self.conversation_history: List[Dict[str, Any]] = []
        self.logger = logging.getLogger(f"{__name__}.MultimodalConversation")
    
    def chat(self, 
             message: str, 
             attachments: List[MultimodalData] = None) -> Dict[str, Any]:
        """
        进行多模态对话
        
        Args:
            message: 用户消息
            attachments: 多模态附件
            
        Returns:
            Dict[str, Any]: 对话结果
        """
        start_time = time.time()
        attachments = attachments or []
        
        try:
            # 处理附件
            attachment_results = []
            if attachments:
                attachment_results = self.processor.process_batch(attachments)
            
            # 生成回复
            response = self._generate_response(message, attachment_results)
            
            processing_time = time.time() - start_time
            
            # 记录对话历史
            conversation_entry = {
                "timestamp": datetime.now().isoformat(),
                "user_message": message,
                "attachments_count": len(attachments),
                "response": response,
                "processing_time": processing_time,
                "attachment_results": [{
                    "modality": result.input_modality.value,
                    "success": result.error is None,
                    "confidence": result.confidence
                } for result in attachment_results]
            }
            
            self.conversation_history.append(conversation_entry)
            
            return {
                "response": response,
                "processing_time": processing_time,
                "attachments_processed": len(attachments),
                "timestamp": conversation_entry["timestamp"]
            }
            
        except Exception as e:
            processing_time = time.time() - start_time
            self.logger.error(f"对话处理失败: {str(e)}")
            
            return {
                "error": str(e),
                "processing_time": processing_time,
                "timestamp": datetime.now().isoformat()
            }
    
    def _generate_response(self, 
                          message: str, 
                          attachment_results: List[ProcessingResult]) -> str:
        """
        生成对话回复
        
        Args:
            message: 用户消息
            attachment_results: 附件处理结果
            
        Returns:
            str: 回复内容
        """
        try:
            # 基础回复
            if not attachment_results:
                # 纯文本对话
                if "你好" in message or "hello" in message.lower():
                    return "您好！我是多模态AI助手，可以帮您处理文本、图像、音频、视频等多种类型的数据。请告诉我您需要什么帮助？"
                elif "功能" in message or "能力" in message:
                    return "我具备以下多模态处理能力：\n1. 图像分析和理解\n2. 音频转录和分析\n3. 视频内容分析\n4. 文档解析和摘要\n5. 跨模态信息融合\n6. 多模态对话交互"
                elif "谢谢" in message or "thank" in message.lower():
                    return "不客气！如果您还有其他问题或需要处理更多多模态数据，随时告诉我。"
                else:
                    return f"我理解您说的是：{message}。如果您有多模态数据需要分析，请随时上传附件，我会为您详细分析。"
            
            # 有附件的回复
            successful_results = [r for r in attachment_results if r.error is None]
            failed_results = [r for r in attachment_results if r.error is not None]
            
            response_parts = []
            
            if successful_results:
                response_parts.append(f"我已成功分析了您上传的{len(successful_results)}个文件：")
                
                for i, result in enumerate(successful_results, 1):
                    modality_name = {
                        ModalityType.IMAGE: "图像",
                        ModalityType.AUDIO: "音频",
                        ModalityType.VIDEO: "视频",
                        ModalityType.DOCUMENT: "文档"
                    }.get(result.input_modality, result.input_modality.value)
                    
                    response_parts.append(f"\n{i}. {modality_name}分析结果：")
                    response_parts.append(f"   {result.result[:300]}...")
                    response_parts.append(f"   (置信度: {result.confidence:.2%})")
            
            if failed_results:
                response_parts.append(f"\n\n⚠️ 有{len(failed_results)}个文件处理失败，可能是格式不支持或文件损坏。")
            
            # 根据用户消息添加针对性回复
            if "总结" in message or "摘要" in message:
                response_parts.append("\n\n📋 总结：基于上述分析，这些多模态数据展现了丰富的信息内容，涵盖了不同的媒体形式和表达方式。")
            elif "分析" in message:
                response_parts.append("\n\n🔍 深度分析：通过多模态融合分析，我们可以从不同维度理解数据的内在含义和关联性。")
            
            return "".join(response_parts)
            
        except Exception as e:
            return f"生成回复时出现错误: {str(e)}"
    
    def get_conversation_summary(self) -> Dict[str, Any]:
        """
        获取对话摘要
        
        Returns:
            Dict[str, Any]: 对话摘要
        """
        if not self.conversation_history:
            return {
                "message": "暂无对话历史"
            }
        
        total_conversations = len(self.conversation_history)
        total_attachments = sum(entry.get("attachments_count", 0) for entry in self.conversation_history)
        avg_processing_time = sum(entry.get("processing_time", 0) for entry in self.conversation_history) / total_conversations
        
        return {
            "total_conversations": total_conversations,
            "total_attachments_processed": total_attachments,
            "avg_processing_time": avg_processing_time,
            "recent_conversations": self.conversation_history[-5:],
            "processor_stats": self.processor.get_processing_statistics()
        }


class MultimodalDemo:
    """
    多模态AI应用演示类
    
    提供完整的多模态AI应用演示功能
    """
    
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.MultimodalDemo")
        
        # 创建演示配置
        self.config = MultimodalConfig(
            processing_mode=ProcessingMode.PARALLEL,
            enable_caching=True,
            enable_async=True
        )
        
        # 初始化组件
        self.processor = MultimodalProcessor(self.config)
        self.conversation = MultimodalConversation(self.config)
        
        # 演示数据
        self.demo_data = self._prepare_demo_data()
    
    def _prepare_demo_data(self) -> List[MultimodalData]:
        """
        准备演示数据
        
        Returns:
            List[MultimodalData]: 演示数据列表
        """
        demo_data = []
        
        # 文本数据
        demo_data.append(MultimodalData(
            modality=ModalityType.TEXT,
            content="这是一段示例文本，用于演示多模态AI的文本处理能力。",
            metadata={"source": "demo", "type": "sample_text"}
        ))
        
        # 文档数据
        demo_data.append(MultimodalData(
            modality=ModalityType.DOCUMENT,
            content="# 多模态AI演示文档\n\n这是一个Markdown格式的演示文档。\n\n## 功能特性\n\n1. 文本处理\n2. 图像分析\n3. 音频识别\n4. 视频理解\n\n## 技术栈\n\n- LangChain\n- Python\n- 多模态模型",
            metadata={"source": "demo", "type": "markdown_doc"}
        ))
        
        return demo_data
    
    def demo_basic_processing(self):
        """
        演示基础多模态处理
        """
        print("\n" + "="*60)
        print("🔄 基础多模态处理演示")
        print("="*60)
        
        try:
            # 处理演示数据
            results = self.processor.process_batch(self.demo_data)
            
            print(f"\n📊 处理结果:")
            for i, result in enumerate(results, 1):
                print(f"\n{i}. {result.input_modality.value} -> {result.output_modality.value}")
                print(f"   置信度: {result.confidence:.2f}")
                print(f"   处理时间: {result.processing_time:.3f}秒")
                
                if result.error:
                    print(f"   ❌ 错误: {result.error}")
                else:
                    print(f"   ✅ 结果: {result.result[:100]}...")
            
            # 显示统计信息
            stats = self.processor.get_processing_statistics()
            print(f"\n📈 处理统计:")
            print(f"   总处理数: {stats['total_processed']}")
            print(f"   成功率: {stats['success_rate']:.2%}")
            print(f"   平均处理时间: {stats['avg_processing_time']:.3f}秒")
            
        except Exception as e:
            print(f"❌ 演示失败: {str(e)}")
    
    def demo_multimodal_query(self):
        """
        演示多模态查询
        """
        print("\n" + "="*60)
        print("🔍 多模态查询演示")
        print("="*60)
        
        queries = [
            "请分析这些数据的主要内容",
            "这些文档讲述了什么主题？",
            "能否总结一下关键信息？"
        ]
        
        try:
            for i, query in enumerate(queries, 1):
                print(f"\n🔍 查询 {i}: {query}")
                print("-" * 40)
                
                result = self.processor.process_multimodal_query(query, self.demo_data)
                
                if "error" in result:
                    print(f"❌ 查询失败: {result['error']}")
                else:
                    print(f"✅ 回答: {result['answer'][:300]}...")
                    print(f"📊 处理数据: {result['processed_data']}个")
                    print(f"⏱️ 处理时间: {result['processing_time']:.3f}秒")
                
                time.sleep(1)  # 避免过快处理
                
        except Exception as e:
            print(f"❌ 演示失败: {str(e)}")
    
    def demo_conversation(self):
        """
        演示多模态对话
        """
        print("\n" + "="*60)
        print("💬 多模态对话演示")
        print("="*60)
        
        conversations = [
            {
                "message": "你好，我想了解多模态AI的能力",
                "attachments": []
            },
            {
                "message": "请分析这些文档内容",
                "attachments": self.demo_data[:1]
            },
            {
                "message": "能否总结一下刚才分析的结果？",
                "attachments": []
            }
        ]
        
        try:
            for i, conv in enumerate(conversations, 1):
                print(f"\n👤 用户 {i}: {conv['message']}")
                if conv['attachments']:
                    print(f"📎 附件: {len(conv['attachments'])}个")
                
                result = self.conversation.chat(
                    message=conv['message'],
                    attachments=conv['attachments']
                )
                
                if "error" in result:
                    print(f"❌ 对话失败: {result['error']}")
                else:
                    print(f"🤖 助手: {result['response'][:200]}...")
                    print(f"⏱️ 处理时间: {result['processing_time']:.3f}秒")
                
                print("-" * 40)
                time.sleep(1)
            
            # 显示对话摘要
            summary = self.conversation.get_conversation_summary()
            print(f"\n📊 对话摘要:")
            print(f"   总对话数: {summary.get('total_conversations', 0)}")
            print(f"   处理附件数: {summary.get('total_attachments_processed', 0)}")
            print(f"   平均处理时间: {summary.get('avg_processing_time', 0):.3f}秒")
            
        except Exception as e:
            print(f"❌ 演示失败: {str(e)}")
    
    def demo_file_processing(self):
        """
        演示文件处理功能
        """
        print("\n" + "="*60)
        print("📁 文件处理演示")
        print("="*60)
        
        # 创建临时演示文件
        demo_files = self._create_demo_files()
        
        try:
            for file_path, modality in demo_files:
                if os.path.exists(file_path):
                    print(f"\n📄 处理文件: {os.path.basename(file_path)}")
                    print(f"   模态类型: {modality.value}")
                    
                    data = MultimodalData(
                        modality=modality,
                        content=file_path,
                        metadata={"source": "demo_file"}
                    )
                    
                    result = self.processor.process_single(data)
                    
                    if result.error:
                        print(f"   ❌ 处理失败: {result.error}")
                    else:
                        print(f"   ✅ 处理成功")
                        print(f"   📊 置信度: {result.confidence:.2f}")
                        print(f"   ⏱️ 处理时间: {result.processing_time:.3f}秒")
                        print(f"   📝 结果预览: {result.result[:150]}...")
                else:
                    print(f"\n⚠️ 文件不存在: {file_path}")
            
            # 清理临时文件
            self._cleanup_demo_files(demo_files)
            
        except Exception as e:
            print(f"❌ 演示失败: {str(e)}")
    
    def _create_demo_files(self) -> List[Tuple[str, ModalityType]]:
        """
        创建演示文件
        
        Returns:
            List[Tuple[str, ModalityType]]: 文件路径和模态类型列表
        """
        demo_files = []
        
        try:
            # 创建文本文件
            text_file = "/tmp/demo_text.txt"
            with open(text_file, 'w', encoding='utf-8') as f:
                f.write("这是一个演示文本文件。\n包含多行内容用于测试文档处理功能。\n支持中文和英文混合内容。")
            demo_files.append((text_file, ModalityType.DOCUMENT))
            
            # 创建Markdown文件
            md_file = "/tmp/demo_document.md"
            with open(md_file, 'w', encoding='utf-8') as f:
                f.write("""# 演示文档

这是一个Markdown格式的演示文档。

## 功能特性

- 支持多种文档格式
- 自动内容分析
- 智能摘要生成

## 技术细节

使用LangChain框架实现多模态处理。
""")
            demo_files.append((md_file, ModalityType.DOCUMENT))
            
        except Exception as e:
            self.logger.error(f"创建演示文件失败: {str(e)}")
        
        return demo_files
    
    def _cleanup_demo_files(self, demo_files: List[Tuple[str, ModalityType]]):
        """
        清理演示文件
        
        Args:
            demo_files: 文件列表
        """
        for file_path, _ in demo_files:
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
                    self.logger.info(f"已删除演示文件: {file_path}")
            except Exception as e:
                self.logger.error(f"删除演示文件失败: {file_path}, {str(e)}")
    
    def run_all_demos(self):
        """
        运行所有演示
        """
        print("\n" + "="*80)
        print("🚀 LangChain多模态AI应用开发演示")
        print("="*80)
        print("\n本演示将展示多模态AI应用的各种功能:")
        print("1. 基础多模态处理")
        print("2. 多模态查询")
        print("3. 多模态对话")
        print("4. 文件处理")
        
        try:
            # 运行各个演示
            self.demo_basic_processing()
            self.demo_multimodal_query()
            self.demo_conversation()
            self.demo_file_processing()
            
            print("\n" + "="*80)
            print("✅ 所有演示完成！")
            print("="*80)
            
        except KeyboardInterrupt:
            print("\n\n⚠️ 演示被用户中断")
        except Exception as e:
            print(f"\n\n❌ 演示过程中出现错误: {str(e)}")


def interactive_demo():
    """
    交互式演示函数
    """
    demo = MultimodalDemo()
    
    while True:
        print("\n" + "="*50)
        print("🎯 LangChain多模态AI演示菜单")
        print("="*50)
        print("1. 基础多模态处理演示")
        print("2. 多模态查询演示")
        print("3. 多模态对话演示")
        print("4. 文件处理演示")
        print("5. 运行所有演示")
        print("6. 查看处理统计")
        print("0. 退出")
        
        try:
            choice = input("\n请选择演示项目 (0-6): ").strip()
            
            if choice == "0":
                print("\n👋 感谢使用多模态AI演示！")
                break
            elif choice == "1":
                demo.demo_basic_processing()
            elif choice == "2":
                demo.demo_multimodal_query()
            elif choice == "3":
                demo.demo_conversation()
            elif choice == "4":
                demo.demo_file_processing()
            elif choice == "5":
                demo.run_all_demos()
            elif choice == "6":
                stats = demo.processor.get_processing_statistics()
                print("\n📊 处理统计信息:")
                print(json.dumps(stats, indent=2, ensure_ascii=False))
            else:
                print("\n⚠️ 无效选择，请重新输入")
                
        except KeyboardInterrupt:
            print("\n\n👋 演示结束")
            break
        except Exception as e:
            print(f"\n❌ 操作失败: {str(e)}")


if __name__ == "__main__":
    # 设置日志级别
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    print("启动多模态AI应用演示...")
    
    # 检查是否为交互模式
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--interactive":
        interactive_demo()
    else:
        # 自动演示模式
        demo = MultimodalDemo()
        demo.run_all_demos()