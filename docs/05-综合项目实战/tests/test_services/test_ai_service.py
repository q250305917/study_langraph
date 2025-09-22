"""AI服务测试

测试AI服务的核心功能，包括模型调用、对话生成、文本处理等。
"""

import pytest
import json
from unittest.mock import patch, MagicMock, AsyncMock
from typing import List, Dict, Any, AsyncGenerator

from src.services.ai_service import AIService
from src.core.exceptions import AIServiceError
from src.core.config import settings
from src.schemas.ai import ChatMessage, ChatResponse, ModelConfig


class TestAIService:
    """AI服务测试类"""
    
    @pytest.fixture
    def ai_service(self):
        """创建AI服务实例"""
        return AIService()
    
    @pytest.fixture
    def sample_messages(self):
        """创建示例对话消息"""
        return [
            ChatMessage(
                role="system",
                content="You are a helpful AI assistant specialized in document analysis."
            ),
            ChatMessage(
                role="user",
                content="What is machine learning?"
            )
        ]
    
    @pytest.fixture
    def sample_model_config(self):
        """创建示例模型配置"""
        return ModelConfig(
            model_name="gpt-3.5-turbo",
            temperature=0.7,
            max_tokens=1000,
            top_p=1.0,
            frequency_penalty=0.0,
            presence_penalty=0.0
        )
    
    @pytest.mark.asyncio
    async def test_initialize_service_success(self, ai_service: AIService):
        """测试服务初始化成功"""
        with patch('openai.AsyncOpenAI') as mock_openai:
            mock_client = MagicMock()
            mock_openai.return_value = mock_client
            
            await ai_service.initialize()
        
        assert ai_service.client is not None
        mock_openai.assert_called_once_with(
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_BASE_URL
        )
    
    @pytest.mark.asyncio
    async def test_initialize_service_failure(self, ai_service: AIService):
        """测试服务初始化失败"""
        with patch('openai.AsyncOpenAI') as mock_openai:
            mock_openai.side_effect = Exception("API key invalid")
            
            with pytest.raises(AIServiceError) as exc_info:
                await ai_service.initialize()
            
            assert "AI服务初始化失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_chat_completion_success(self, ai_service: AIService, 
                                          sample_messages: List[ChatMessage],
                                          sample_model_config: ModelConfig):
        """测试对话完成成功"""
        with patch.object(ai_service, 'client') as mock_client:
            # 模拟OpenAI响应
            mock_response = MagicMock()
            mock_response.choices = [MagicMock()]
            mock_response.choices[0].message.content = "Machine learning is a subset of artificial intelligence..."
            mock_response.choices[0].message.role = "assistant"
            mock_response.usage.total_tokens = 150
            mock_response.usage.prompt_tokens = 50
            mock_response.usage.completion_tokens = 100
            mock_response.model = "gpt-3.5-turbo"
            
            mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
            
            response = await ai_service.chat_completion(
                messages=sample_messages,
                config=sample_model_config
            )
        
        assert isinstance(response, ChatResponse)
        assert response.content == "Machine learning is a subset of artificial intelligence..."
        assert response.role == "assistant"
        assert response.model == "gpt-3.5-turbo"
        assert response.usage.total_tokens == 150
        assert response.usage.prompt_tokens == 50
        assert response.usage.completion_tokens == 100
        
        # 验证API调用
        mock_client.chat.completions.create.assert_called_once_with(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "You are a helpful AI assistant specialized in document analysis."},
                {"role": "user", "content": "What is machine learning?"}
            ],
            temperature=0.7,
            max_tokens=1000,
            top_p=1.0,
            frequency_penalty=0.0,
            presence_penalty=0.0
        )
    
    @pytest.mark.asyncio
    async def test_chat_completion_api_error(self, ai_service: AIService, 
                                            sample_messages: List[ChatMessage],
                                            sample_model_config: ModelConfig):
        """测试对话完成API错误"""
        with patch.object(ai_service, 'client') as mock_client:
            mock_client.chat.completions.create = AsyncMock(
                side_effect=Exception("API rate limit exceeded")
            )
            
            with pytest.raises(AIServiceError) as exc_info:
                await ai_service.chat_completion(
                    messages=sample_messages,
                    config=sample_model_config
                )
            
            assert "对话生成失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_chat_completion_empty_response(self, ai_service: AIService, 
                                                 sample_messages: List[ChatMessage],
                                                 sample_model_config: ModelConfig):
        """测试对话完成空响应"""
        with patch.object(ai_service, 'client') as mock_client:
            mock_response = MagicMock()
            mock_response.choices = []
            
            mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
            
            with pytest.raises(AIServiceError) as exc_info:
                await ai_service.chat_completion(
                    messages=sample_messages,
                    config=sample_model_config
                )
            
            assert "AI响应为空" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_stream_chat_completion_success(self, ai_service: AIService, 
                                                 sample_messages: List[ChatMessage],
                                                 sample_model_config: ModelConfig):
        """测试流式对话完成成功"""
        async def mock_stream():
            """模拟流式响应"""
            chunks = [
                {"choices": [{"delta": {"content": "Machine"}}]},
                {"choices": [{"delta": {"content": " learning"}}]},
                {"choices": [{"delta": {"content": " is"}}]},
                {"choices": [{"delta": {"content": " great!"}}]},
                {"choices": [{"delta": {}}]}  # 结束标记
            ]
            
            for chunk_data in chunks:
                chunk = MagicMock()
                chunk.choices = [MagicMock()]
                if chunk_data["choices"][0]["delta"].get("content"):
                    chunk.choices[0].delta.content = chunk_data["choices"][0]["delta"]["content"]
                else:
                    chunk.choices[0].delta.content = None
                yield chunk
        
        with patch.object(ai_service, 'client') as mock_client:
            mock_client.chat.completions.create = AsyncMock(return_value=mock_stream())
            
            content_chunks = []
            async for chunk in ai_service.stream_chat_completion(
                messages=sample_messages,
                config=sample_model_config
            ):
                if chunk:
                    content_chunks.append(chunk)
        
        assert content_chunks == ["Machine", " learning", " is", " great!"]
        
        # 验证API调用
        mock_client.chat.completions.create.assert_called_once_with(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "You are a helpful AI assistant specialized in document analysis."},
                {"role": "user", "content": "What is machine learning?"}
            ],
            temperature=0.7,
            max_tokens=1000,
            top_p=1.0,
            frequency_penalty=0.0,
            presence_penalty=0.0,
            stream=True
        )
    
    @pytest.mark.asyncio
    async def test_stream_chat_completion_error(self, ai_service: AIService, 
                                               sample_messages: List[ChatMessage],
                                               sample_model_config: ModelConfig):
        """测试流式对话完成错误"""
        with patch.object(ai_service, 'client') as mock_client:
            mock_client.chat.completions.create = AsyncMock(
                side_effect=Exception("Stream connection failed")
            )
            
            with pytest.raises(AIServiceError) as exc_info:
                async for chunk in ai_service.stream_chat_completion(
                    messages=sample_messages,
                    config=sample_model_config
                ):
                    pass
            
            assert "流式对话生成失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_generate_embeddings_success(self, ai_service: AIService):
        """测试生成嵌入向量成功"""
        texts = ["Hello world", "Machine learning is amazing"]
        
        with patch.object(ai_service, 'client') as mock_client:
            mock_response = MagicMock()
            mock_response.data = [
                MagicMock(embedding=[0.1, 0.2, 0.3]),
                MagicMock(embedding=[0.4, 0.5, 0.6])
            ]
            mock_response.usage.total_tokens = 10
            
            mock_client.embeddings.create = AsyncMock(return_value=mock_response)
            
            embeddings = await ai_service.generate_embeddings(texts)
        
        assert len(embeddings) == 2
        assert embeddings[0] == [0.1, 0.2, 0.3]
        assert embeddings[1] == [0.4, 0.5, 0.6]
        
        # 验证API调用
        mock_client.embeddings.create.assert_called_once_with(
            model=settings.EMBEDDING_MODEL,
            input=texts
        )
    
    @pytest.mark.asyncio
    async def test_generate_embeddings_single_text(self, ai_service: AIService):
        """测试生成单个文本的嵌入向量"""
        text = "Single text for embedding"
        
        with patch.object(ai_service, 'client') as mock_client:
            mock_response = MagicMock()
            mock_response.data = [MagicMock(embedding=[0.7, 0.8, 0.9])]
            mock_response.usage.total_tokens = 5
            
            mock_client.embeddings.create = AsyncMock(return_value=mock_response)
            
            embeddings = await ai_service.generate_embeddings(text)
        
        assert len(embeddings) == 1
        assert embeddings[0] == [0.7, 0.8, 0.9]
        
        # 验证API调用
        mock_client.embeddings.create.assert_called_once_with(
            model=settings.EMBEDDING_MODEL,
            input=[text]  # 单个文本应该被包装成列表
        )
    
    @pytest.mark.asyncio
    async def test_generate_embeddings_empty_input(self, ai_service: AIService):
        """测试生成空输入的嵌入向量"""
        with pytest.raises(AIServiceError) as exc_info:
            await ai_service.generate_embeddings([])
        
        assert "输入文本不能为空" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_generate_embeddings_api_error(self, ai_service: AIService):
        """测试生成嵌入向量API错误"""
        texts = ["Test text"]
        
        with patch.object(ai_service, 'client') as mock_client:
            mock_client.embeddings.create = AsyncMock(
                side_effect=Exception("Embedding API error")
            )
            
            with pytest.raises(AIServiceError) as exc_info:
                await ai_service.generate_embeddings(texts)
            
            assert "嵌入向量生成失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_summarize_text_success(self, ai_service: AIService):
        """测试文本摘要成功"""
        long_text = "This is a very long document that needs to be summarized. " * 100
        
        with patch.object(ai_service, 'chat_completion') as mock_chat:
            mock_response = ChatResponse(
                content="This is a concise summary of the long document.",
                role="assistant",
                model="gpt-3.5-turbo",
                usage=MagicMock(total_tokens=50)
            )
            mock_chat.return_value = mock_response
            
            summary = await ai_service.summarize_text(
                text=long_text,
                max_length=100
            )
        
        assert summary == "This is a concise summary of the long document."
        
        # 验证调用参数
        mock_chat.assert_called_once()
        call_args = mock_chat.call_args
        messages = call_args[1]['messages']
        
        assert len(messages) == 2
        assert messages[0].role == "system"
        assert "摘要" in messages[0].content
        assert messages[1].role == "user"
        assert long_text in messages[1].content
    
    @pytest.mark.asyncio
    async def test_summarize_text_short_input(self, ai_service: AIService):
        """测试摘要短文本"""
        short_text = "This is a short text."
        
        summary = await ai_service.summarize_text(
            text=short_text,
            max_length=100
        )
        
        # 短文本应该直接返回原文
        assert summary == short_text
    
    @pytest.mark.asyncio
    async def test_summarize_text_empty_input(self, ai_service: AIService):
        """测试摘要空文本"""
        with pytest.raises(AIServiceError) as exc_info:
            await ai_service.summarize_text("")
        
        assert "输入文本不能为空" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_extract_keywords_success(self, ai_service: AIService):
        """测试关键词提取成功"""
        text = "Machine learning and artificial intelligence are transforming the world."
        
        with patch.object(ai_service, 'chat_completion') as mock_chat:
            mock_response = ChatResponse(
                content='["machine learning", "artificial intelligence", "transforming", "world"]',
                role="assistant",
                model="gpt-3.5-turbo",
                usage=MagicMock(total_tokens=30)
            )
            mock_chat.return_value = mock_response
            
            keywords = await ai_service.extract_keywords(
                text=text,
                max_keywords=5
            )
        
        assert len(keywords) == 4
        assert "machine learning" in keywords
        assert "artificial intelligence" in keywords
        assert "transforming" in keywords
        assert "world" in keywords
        
        # 验证调用参数
        mock_chat.assert_called_once()
        call_args = mock_chat.call_args
        messages = call_args[1]['messages']
        
        assert len(messages) == 2
        assert messages[0].role == "system"
        assert "关键词" in messages[0].content
        assert messages[1].role == "user"
        assert text in messages[1].content
    
    @pytest.mark.asyncio
    async def test_extract_keywords_invalid_json(self, ai_service: AIService):
        """测试关键词提取返回无效JSON"""
        text = "Test text for keyword extraction."
        
        with patch.object(ai_service, 'chat_completion') as mock_chat:
            mock_response = ChatResponse(
                content="Invalid JSON response",
                role="assistant",
                model="gpt-3.5-turbo",
                usage=MagicMock(total_tokens=20)
            )
            mock_chat.return_value = mock_response
            
            with pytest.raises(AIServiceError) as exc_info:
                await ai_service.extract_keywords(text)
            
            assert "关键词提取结果解析失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_extract_keywords_empty_input(self, ai_service: AIService):
        """测试提取空文本的关键词"""
        with pytest.raises(AIServiceError) as exc_info:
            await ai_service.extract_keywords("")
        
        assert "输入文本不能为空" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_classify_text_success(self, ai_service: AIService):
        """测试文本分类成功"""
        text = "This document discusses machine learning algorithms and their applications."
        categories = ["Technology", "Science", "Business", "Sports"]
        
        with patch.object(ai_service, 'chat_completion') as mock_chat:
            mock_response = ChatResponse(
                content='{"category": "Technology", "confidence": 0.95}',
                role="assistant",
                model="gpt-3.5-turbo",
                usage=MagicMock(total_tokens=40)
            )
            mock_chat.return_value = mock_response
            
            result = await ai_service.classify_text(
                text=text,
                categories=categories
            )
        
        assert result["category"] == "Technology"
        assert result["confidence"] == 0.95
        
        # 验证调用参数
        mock_chat.assert_called_once()
        call_args = mock_chat.call_args
        messages = call_args[1]['messages']
        
        assert len(messages) == 2
        assert messages[0].role == "system"
        assert "分类" in messages[0].content
        assert str(categories) in messages[0].content
        assert messages[1].role == "user"
        assert text in messages[1].content
    
    @pytest.mark.asyncio
    async def test_classify_text_invalid_category(self, ai_service: AIService):
        """测试文本分类返回无效类别"""
        text = "Test text"
        categories = ["Category1", "Category2"]
        
        with patch.object(ai_service, 'chat_completion') as mock_chat:
            mock_response = ChatResponse(
                content='{"category": "InvalidCategory", "confidence": 0.8}',
                role="assistant",
                model="gpt-3.5-turbo",
                usage=MagicMock(total_tokens=30)
            )
            mock_chat.return_value = mock_response
            
            with pytest.raises(AIServiceError) as exc_info:
                await ai_service.classify_text(text, categories)
            
            assert "分类结果不在指定类别中" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_classify_text_empty_categories(self, ai_service: AIService):
        """测试文本分类空类别列表"""
        text = "Test text"
        
        with pytest.raises(AIServiceError) as exc_info:
            await ai_service.classify_text(text, [])
        
        assert "分类类别不能为空" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_answer_question_success(self, ai_service: AIService):
        """测试问答成功"""
        question = "What is the capital of France?"
        context = "France is a country in Europe. Its capital city is Paris."
        
        with patch.object(ai_service, 'chat_completion') as mock_chat:
            mock_response = ChatResponse(
                content="The capital of France is Paris.",
                role="assistant",
                model="gpt-3.5-turbo",
                usage=MagicMock(total_tokens=60)
            )
            mock_chat.return_value = mock_response
            
            answer = await ai_service.answer_question(
                question=question,
                context=context
            )
        
        assert answer == "The capital of France is Paris."
        
        # 验证调用参数
        mock_chat.assert_called_once()
        call_args = mock_chat.call_args
        messages = call_args[1]['messages']
        
        assert len(messages) == 2
        assert messages[0].role == "system"
        assert "问答" in messages[0].content
        assert messages[1].role == "user"
        assert question in messages[1].content
        assert context in messages[1].content
    
    @pytest.mark.asyncio
    async def test_answer_question_no_context(self, ai_service: AIService):
        """测试无上下文的问答"""
        question = "What is machine learning?"
        
        with patch.object(ai_service, 'chat_completion') as mock_chat:
            mock_response = ChatResponse(
                content="Machine learning is a subset of AI...",
                role="assistant",
                model="gpt-3.5-turbo",
                usage=MagicMock(total_tokens=50)
            )
            mock_chat.return_value = mock_response
            
            answer = await ai_service.answer_question(question)
        
        assert answer == "Machine learning is a subset of AI..."
        
        # 验证调用参数
        mock_chat.assert_called_once()
        call_args = mock_chat.call_args
        messages = call_args[1]['messages']
        
        assert len(messages) == 2
        assert messages[1].role == "user"
        assert question in messages[1].content
        assert "上下文" not in messages[1].content  # 无上下文时不应包含上下文提示
    
    @pytest.mark.asyncio
    async def test_answer_question_empty_question(self, ai_service: AIService):
        """测试空问题的问答"""
        with pytest.raises(AIServiceError) as exc_info:
            await ai_service.answer_question("")
        
        assert "问题不能为空" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_translate_text_success(self, ai_service: AIService):
        """测试文本翻译成功"""
        text = "Hello, how are you?"
        target_language = "Chinese"
        
        with patch.object(ai_service, 'chat_completion') as mock_chat:
            mock_response = ChatResponse(
                content="你好，你好吗？",
                role="assistant",
                model="gpt-3.5-turbo",
                usage=MagicMock(total_tokens=25)
            )
            mock_chat.return_value = mock_response
            
            translation = await ai_service.translate_text(
                text=text,
                target_language=target_language
            )
        
        assert translation == "你好，你好吗？"
        
        # 验证调用参数
        mock_chat.assert_called_once()
        call_args = mock_chat.call_args
        messages = call_args[1]['messages']
        
        assert len(messages) == 2
        assert messages[0].role == "system"
        assert "翻译" in messages[0].content
        assert target_language in messages[0].content
        assert messages[1].role == "user"
        assert text in messages[1].content
    
    @pytest.mark.asyncio
    async def test_translate_text_with_source_language(self, ai_service: AIService):
        """测试指定源语言的文本翻译"""
        text = "Bonjour, comment allez-vous?"
        source_language = "French"
        target_language = "English"
        
        with patch.object(ai_service, 'chat_completion') as mock_chat:
            mock_response = ChatResponse(
                content="Hello, how are you?",
                role="assistant",
                model="gpt-3.5-turbo",
                usage=MagicMock(total_tokens=30)
            )
            mock_chat.return_value = mock_response
            
            translation = await ai_service.translate_text(
                text=text,
                target_language=target_language,
                source_language=source_language
            )
        
        assert translation == "Hello, how are you?"
        
        # 验证调用参数
        mock_chat.assert_called_once()
        call_args = mock_chat.call_args
        messages = call_args[1]['messages']
        
        assert source_language in messages[0].content
        assert target_language in messages[0].content
    
    @pytest.mark.asyncio
    async def test_translate_text_empty_input(self, ai_service: AIService):
        """测试翻译空文本"""
        with pytest.raises(AIServiceError) as exc_info:
            await ai_service.translate_text("", "Chinese")
        
        assert "输入文本不能为空" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_translate_text_empty_target_language(self, ai_service: AIService):
        """测试翻译空目标语言"""
        with pytest.raises(AIServiceError) as exc_info:
            await ai_service.translate_text("Hello", "")
        
        assert "目标语言不能为空" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_detect_language_success(self, ai_service: AIService):
        """测试语言检测成功"""
        text = "Bonjour, comment allez-vous?"
        
        with patch.object(ai_service, 'chat_completion') as mock_chat:
            mock_response = ChatResponse(
                content='{"language": "French", "confidence": 0.98}',
                role="assistant",
                model="gpt-3.5-turbo",
                usage=MagicMock(total_tokens=20)
            )
            mock_chat.return_value = mock_response
            
            result = await ai_service.detect_language(text)
        
        assert result["language"] == "French"
        assert result["confidence"] == 0.98
        
        # 验证调用参数
        mock_chat.assert_called_once()
        call_args = mock_chat.call_args
        messages = call_args[1]['messages']
        
        assert len(messages) == 2
        assert messages[0].role == "system"
        assert "语言检测" in messages[0].content
        assert messages[1].role == "user"
        assert text in messages[1].content
    
    @pytest.mark.asyncio
    async def test_detect_language_invalid_json(self, ai_service: AIService):
        """测试语言检测返回无效JSON"""
        text = "Test text"
        
        with patch.object(ai_service, 'chat_completion') as mock_chat:
            mock_response = ChatResponse(
                content="Invalid JSON",
                role="assistant",
                model="gpt-3.5-turbo",
                usage=MagicMock(total_tokens=15)
            )
            mock_chat.return_value = mock_response
            
            with pytest.raises(AIServiceError) as exc_info:
                await ai_service.detect_language(text)
            
            assert "语言检测结果解析失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_detect_language_empty_input(self, ai_service: AIService):
        """测试检测空文本的语言"""
        with pytest.raises(AIServiceError) as exc_info:
            await ai_service.detect_language("")
        
        assert "输入文本不能为空" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_get_available_models_success(self, ai_service: AIService):
        """测试获取可用模型成功"""
        with patch.object(ai_service, 'client') as mock_client:
            mock_response = MagicMock()
            mock_response.data = [
                MagicMock(id="gpt-3.5-turbo", object="model"),
                MagicMock(id="gpt-4", object="model"),
                MagicMock(id="text-embedding-ada-002", object="model")
            ]
            
            mock_client.models.list = AsyncMock(return_value=mock_response)
            
            models = await ai_service.get_available_models()
        
        assert len(models) == 3
        assert "gpt-3.5-turbo" in models
        assert "gpt-4" in models
        assert "text-embedding-ada-002" in models
        
        mock_client.models.list.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_available_models_api_error(self, ai_service: AIService):
        """测试获取可用模型API错误"""
        with patch.object(ai_service, 'client') as mock_client:
            mock_client.models.list = AsyncMock(
                side_effect=Exception("API error")
            )
            
            with pytest.raises(AIServiceError) as exc_info:
                await ai_service.get_available_models()
            
            assert "获取可用模型失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_validate_model_config_success(self, ai_service: AIService, 
                                                sample_model_config: ModelConfig):
        """测试验证模型配置成功"""
        # 应该不抛出异常
        ai_service._validate_model_config(sample_model_config)
    
    def test_validate_model_config_invalid_temperature(self, ai_service: AIService):
        """测试验证无效温度的模型配置"""
        invalid_config = ModelConfig(
            model_name="gpt-3.5-turbo",
            temperature=2.5,  # 超出范围
            max_tokens=1000
        )
        
        with pytest.raises(AIServiceError) as exc_info:
            ai_service._validate_model_config(invalid_config)
        
        assert "temperature必须在0到2之间" in str(exc_info.value)
    
    def test_validate_model_config_invalid_max_tokens(self, ai_service: AIService):
        """测试验证无效最大令牌数的模型配置"""
        invalid_config = ModelConfig(
            model_name="gpt-3.5-turbo",
            temperature=0.7,
            max_tokens=0  # 无效值
        )
        
        with pytest.raises(AIServiceError) as exc_info:
            ai_service._validate_model_config(invalid_config)
        
        assert "max_tokens必须大于0" in str(exc_info.value)
    
    def test_validate_model_config_invalid_top_p(self, ai_service: AIService):
        """测试验证无效top_p的模型配置"""
        invalid_config = ModelConfig(
            model_name="gpt-3.5-turbo",
            temperature=0.7,
            max_tokens=1000,
            top_p=1.5  # 超出范围
        )
        
        with pytest.raises(AIServiceError) as exc_info:
            ai_service._validate_model_config(invalid_config)
        
        assert "top_p必须在0到1之间" in str(exc_info.value)
    
    def test_format_messages_success(self, ai_service: AIService, 
                                    sample_messages: List[ChatMessage]):
        """测试格式化消息成功"""
        formatted = ai_service._format_messages(sample_messages)
        
        assert len(formatted) == 2
        assert formatted[0] == {
            "role": "system",
            "content": "You are a helpful AI assistant specialized in document analysis."
        }
        assert formatted[1] == {
            "role": "user",
            "content": "What is machine learning?"
        }
    
    def test_format_messages_empty_list(self, ai_service: AIService):
        """测试格式化空消息列表"""
        formatted = ai_service._format_messages([])
        assert formatted == []
    
    @pytest.mark.asyncio
    async def test_health_check_success(self, ai_service: AIService):
        """测试健康检查成功"""
        with patch.object(ai_service, 'get_available_models') as mock_models:
            mock_models.return_value = ["gpt-3.5-turbo", "gpt-4"]
            
            result = await ai_service.health_check()
        
        assert result['status'] == 'healthy'
        assert result['service'] == 'ai_service'
        assert 'available_models' in result
        assert 'timestamp' in result
        
        mock_models.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_health_check_failure(self, ai_service: AIService):
        """测试健康检查失败"""
        with patch.object(ai_service, 'get_available_models') as mock_models:
            mock_models.side_effect = Exception("Service unavailable")
            
            result = await ai_service.health_check()
        
        assert result['status'] == 'unhealthy'
        assert result['service'] == 'ai_service'
        assert 'error' in result
        assert 'timestamp' in result
    
    @pytest.mark.asyncio
    async def test_cleanup_success(self, ai_service: AIService):
        """测试清理资源成功"""
        ai_service.client = MagicMock()
        
        result = await ai_service.cleanup()
        
        assert result is True
        assert ai_service.client is None
    
    @pytest.mark.asyncio
    async def test_cleanup_no_client(self, ai_service: AIService):
        """测试清理无客户端的服务"""
        ai_service.client = None
        
        result = await ai_service.cleanup()
        
        assert result is True
    
    @pytest.mark.asyncio
    async def test_concurrent_requests(self, ai_service: AIService, 
                                      sample_messages: List[ChatMessage],
                                      sample_model_config: ModelConfig):
        """测试并发请求"""
        import asyncio
        
        with patch.object(ai_service, 'client') as mock_client:
            mock_response = MagicMock()
            mock_response.choices = [MagicMock()]
            mock_response.choices[0].message.content = "Concurrent response"
            mock_response.choices[0].message.role = "assistant"
            mock_response.usage.total_tokens = 50
            mock_response.model = "gpt-3.5-turbo"
            
            mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
            
            # 并发执行多个请求
            tasks = [
                ai_service.chat_completion(sample_messages, sample_model_config)
                for _ in range(5)
            ]
            
            results = await asyncio.gather(*tasks)
        
        # 验证所有请求都成功完成
        assert len(results) == 5
        assert all(result.content == "Concurrent response" for result in results)
        
        # 验证并发调用次数
        assert mock_client.chat.completions.create.call_count == 5
    
    @pytest.mark.asyncio
    async def test_rate_limiting_simulation(self, ai_service: AIService, 
                                           sample_messages: List[ChatMessage],
                                           sample_model_config: ModelConfig):
        """测试模拟速率限制"""
        with patch.object(ai_service, 'client') as mock_client:
            # 模拟速率限制错误
            mock_client.chat.completions.create = AsyncMock(
                side_effect=Exception("Rate limit exceeded")
            )
            
            with pytest.raises(AIServiceError) as exc_info:
                await ai_service.chat_completion(sample_messages, sample_model_config)
            
            assert "对话生成失败" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_token_counting_estimation(self, ai_service: AIService):
        """测试令牌计数估算"""
        text = "This is a test message for token counting."
        
        # 简单的令牌计数估算（通常1个令牌约等于4个字符）
        estimated_tokens = ai_service._estimate_tokens(text)
        
        # 验证估算结果在合理范围内
        assert isinstance(estimated_tokens, int)
        assert estimated_tokens > 0
        assert estimated_tokens <= len(text)  # 不应超过字符数
    
    def test_estimate_tokens_empty_text(self, ai_service: AIService):
        """测试估算空文本的令牌数"""
        estimated_tokens = ai_service._estimate_tokens("")
        assert estimated_tokens == 0
    
    def test_estimate_tokens_long_text(self, ai_service: AIService):
        """测试估算长文本的令牌数"""
        long_text = "This is a very long text. " * 100
        estimated_tokens = ai_service._estimate_tokens(long_text)
        
        # 长文本应该有相应的令牌数
        assert estimated_tokens > 100
        assert estimated_tokens < len(long_text)  # 应该少于字符数