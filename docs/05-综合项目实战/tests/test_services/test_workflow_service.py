"""工作流服务测试

测试工作流服务的核心功能，包括工作流创建、执行、监控等。
"""

import pytest
import json
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock
from typing import Any, Dict, List, Optional
from datetime import datetime, timedelta
from enum import Enum

from src.services.workflow_service import WorkflowService
from src.models.workflow import Workflow, WorkflowExecution, WorkflowStep, StepStatus, ExecutionStatus
from src.core.exceptions import WorkflowServiceError, ValidationError
from src.core.config import settings


class TestWorkflowService:
    """工作流服务测试类"""
    
    @pytest.fixture
    def workflow_service(self):
        """创建工作流服务实例"""
        return WorkflowService()
    
    @pytest.fixture
    def sample_workflow_data(self):
        """创建示例工作流数据"""
        return {
            "name": "文档处理工作流",
            "description": "自动处理上传的文档",
            "version": "1.0.0",
            "steps": [
                {
                    "id": "step_1",
                    "name": "文档解析",
                    "type": "document_parser",
                    "config": {
                        "parser_type": "auto",
                        "extract_metadata": True
                    },
                    "dependencies": [],
                    "timeout": 300
                },
                {
                    "id": "step_2",
                    "name": "内容提取",
                    "type": "content_extractor",
                    "config": {
                        "extract_text": True,
                        "extract_images": False
                    },
                    "dependencies": ["step_1"],
                    "timeout": 180
                },
                {
                    "id": "step_3",
                    "name": "向量化",
                    "type": "vectorizer",
                    "config": {
                        "model": "text-embedding-ada-002",
                        "chunk_size": 1000
                    },
                    "dependencies": ["step_2"],
                    "timeout": 600
                }
            ],
            "triggers": [
                {
                    "type": "document_upload",
                    "config": {
                        "file_types": ["pdf", "docx", "txt"]
                    }
                }
            ],
            "settings": {
                "max_concurrent_executions": 5,
                "retry_policy": {
                    "max_retries": 3,
                    "retry_delay": 60
                },
                "notification": {
                    "on_success": True,
                    "on_failure": True,
                    "channels": ["email", "webhook"]
                }
            }
        }
    
    @pytest.fixture
    def sample_execution_data(self):
        """创建示例执行数据"""
        return {
            "workflow_id": "workflow_123",
            "trigger_data": {
                "document_id": "doc_456",
                "file_path": "/uploads/document.pdf",
                "user_id": 789
            },
            "context": {
                "request_id": "req_abc123",
                "source": "api",
                "priority": "normal"
            }
        }
    
    @pytest.fixture
    def mock_db_session(self):
        """创建模拟数据库会话"""
        session = MagicMock()
        session.add = MagicMock()
        session.commit = AsyncMock()
        session.rollback = AsyncMock()
        session.refresh = AsyncMock()
        session.query = MagicMock()
        session.execute = AsyncMock()
        session.close = AsyncMock()
        return session
    
    @pytest.fixture
    def mock_workflow(self, sample_workflow_data):
        """创建模拟工作流对象"""
        workflow = MagicMock(spec=Workflow)
        workflow.id = "workflow_123"
        workflow.name = sample_workflow_data["name"]
        workflow.description = sample_workflow_data["description"]
        workflow.version = sample_workflow_data["version"]
        workflow.steps = sample_workflow_data["steps"]
        workflow.triggers = sample_workflow_data["triggers"]
        workflow.settings = sample_workflow_data["settings"]
        workflow.is_active = True
        workflow.created_at = datetime.utcnow()
        workflow.updated_at = datetime.utcnow()
        return workflow
    
    @pytest.fixture
    def mock_execution(self, sample_execution_data):
        """创建模拟执行对象"""
        execution = MagicMock(spec=WorkflowExecution)
        execution.id = "execution_456"
        execution.workflow_id = sample_execution_data["workflow_id"]
        execution.status = ExecutionStatus.PENDING
        execution.trigger_data = sample_execution_data["trigger_data"]
        execution.context = sample_execution_data["context"]
        execution.started_at = None
        execution.completed_at = None
        execution.error_message = None
        execution.steps = []
        return execution
    
    @pytest.mark.asyncio
    async def test_create_workflow_success(self, workflow_service: WorkflowService, 
                                         mock_db_session, sample_workflow_data):
        """测试创建工作流成功"""
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            with patch('src.models.workflow.Workflow') as mock_workflow_class:
                mock_workflow = MagicMock()
                mock_workflow.id = "workflow_123"
                mock_workflow_class.return_value = mock_workflow
                
                result = await workflow_service.create_workflow(
                    name=sample_workflow_data["name"],
                    description=sample_workflow_data["description"],
                    steps=sample_workflow_data["steps"],
                    triggers=sample_workflow_data["triggers"],
                    settings=sample_workflow_data["settings"]
                )
                
                assert result.id == "workflow_123"
                mock_db_session.add.assert_called_once_with(mock_workflow)
                mock_db_session.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_create_workflow_validation_error(self, workflow_service: WorkflowService):
        """测试创建工作流验证错误"""
        # 测试空名称
        with pytest.raises(ValidationError) as exc_info:
            await workflow_service.create_workflow(
                name="",
                description="描述",
                steps=[],
                triggers=[],
                settings={}
            )
        assert "工作流名称不能为空" in str(exc_info.value)
        
        # 测试空步骤
        with pytest.raises(ValidationError) as exc_info:
            await workflow_service.create_workflow(
                name="测试工作流",
                description="描述",
                steps=[],
                triggers=[],
                settings={}
            )
        assert "工作流必须包含至少一个步骤" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_create_workflow_circular_dependency(self, workflow_service: WorkflowService):
        """测试创建工作流循环依赖错误"""
        steps = [
            {
                "id": "step_1",
                "name": "步骤1",
                "type": "test",
                "dependencies": ["step_2"]
            },
            {
                "id": "step_2",
                "name": "步骤2",
                "type": "test",
                "dependencies": ["step_1"]
            }
        ]
        
        with pytest.raises(ValidationError) as exc_info:
            await workflow_service.create_workflow(
                name="测试工作流",
                description="描述",
                steps=steps,
                triggers=[],
                settings={}
            )
        assert "工作流步骤存在循环依赖" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_create_workflow_database_error(self, workflow_service: WorkflowService, 
                                                 mock_db_session, sample_workflow_data):
        """测试创建工作流数据库错误"""
        mock_db_session.commit = AsyncMock(side_effect=Exception("Database error"))
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            with patch('src.models.workflow.Workflow'):
                with pytest.raises(WorkflowServiceError) as exc_info:
                    await workflow_service.create_workflow(
                        name=sample_workflow_data["name"],
                        description=sample_workflow_data["description"],
                        steps=sample_workflow_data["steps"],
                        triggers=sample_workflow_data["triggers"],
                        settings=sample_workflow_data["settings"]
                    )
                
                assert "工作流创建失败" in str(exc_info.value)
                mock_db_session.rollback.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_workflow_success(self, workflow_service: WorkflowService, 
                                      mock_db_session, mock_workflow):
        """测试获取工作流成功"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=mock_workflow)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            result = await workflow_service.get_workflow("workflow_123")
            
            assert result == mock_workflow
            mock_db_session.query.assert_called_once_with(Workflow)
    
    @pytest.mark.asyncio
    async def test_get_workflow_not_found(self, workflow_service: WorkflowService, mock_db_session):
        """测试获取不存在的工作流"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=None)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            result = await workflow_service.get_workflow("nonexistent")
            
            assert result is None
    
    @pytest.mark.asyncio
    async def test_update_workflow_success(self, workflow_service: WorkflowService, 
                                         mock_db_session, mock_workflow):
        """测试更新工作流成功"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=mock_workflow)
        mock_db_session.query.return_value = mock_query
        
        update_data = {
            "name": "更新的工作流",
            "description": "更新的描述"
        }
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            result = await workflow_service.update_workflow("workflow_123", **update_data)
            
            assert result == mock_workflow
            assert mock_workflow.name == update_data["name"]
            assert mock_workflow.description == update_data["description"]
            mock_db_session.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_update_workflow_not_found(self, workflow_service: WorkflowService, mock_db_session):
        """测试更新不存在的工作流"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=None)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            with pytest.raises(WorkflowServiceError) as exc_info:
                await workflow_service.update_workflow("nonexistent", name="新名称")
            
            assert "工作流不存在" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_delete_workflow_success(self, workflow_service: WorkflowService, 
                                         mock_db_session, mock_workflow):
        """测试删除工作流成功"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=mock_workflow)
        mock_db_session.query.return_value = mock_query
        mock_db_session.delete = MagicMock()
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            result = await workflow_service.delete_workflow("workflow_123")
            
            assert result is True
            mock_db_session.delete.assert_called_once_with(mock_workflow)
            mock_db_session.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_delete_workflow_not_found(self, workflow_service: WorkflowService, mock_db_session):
        """测试删除不存在的工作流"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=None)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            result = await workflow_service.delete_workflow("nonexistent")
            
            assert result is False
    
    @pytest.mark.asyncio
    async def test_execute_workflow_success(self, workflow_service: WorkflowService, 
                                          mock_db_session, mock_workflow, sample_execution_data):
        """测试执行工作流成功"""
        # 模拟获取工作流
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=mock_workflow)
        mock_db_session.query.return_value = mock_query
        
        # 模拟创建执行记录
        mock_execution = MagicMock()
        mock_execution.id = "execution_456"
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            with patch('src.models.workflow.WorkflowExecution', return_value=mock_execution):
                with patch.object(workflow_service, '_execute_workflow_async') as mock_execute:
                    result = await workflow_service.execute_workflow(
                        workflow_id="workflow_123",
                        trigger_data=sample_execution_data["trigger_data"],
                        context=sample_execution_data["context"]
                    )
                    
                    assert result.id == "execution_456"
                    mock_db_session.add.assert_called_with(mock_execution)
                    mock_db_session.commit.assert_called()
                    mock_execute.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_execute_workflow_not_found(self, workflow_service: WorkflowService, 
                                            mock_db_session, sample_execution_data):
        """测试执行不存在的工作流"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=None)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            with pytest.raises(WorkflowServiceError) as exc_info:
                await workflow_service.execute_workflow(
                    workflow_id="nonexistent",
                    trigger_data=sample_execution_data["trigger_data"]
                )
            
            assert "工作流不存在" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_execute_workflow_inactive(self, workflow_service: WorkflowService, 
                                           mock_db_session, mock_workflow, sample_execution_data):
        """测试执行非活跃工作流"""
        mock_workflow.is_active = False
        
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=mock_workflow)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            with pytest.raises(WorkflowServiceError) as exc_info:
                await workflow_service.execute_workflow(
                    workflow_id="workflow_123",
                    trigger_data=sample_execution_data["trigger_data"]
                )
            
            assert "工作流未激活" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_get_execution_success(self, workflow_service: WorkflowService, 
                                       mock_db_session, mock_execution):
        """测试获取执行记录成功"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=mock_execution)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            result = await workflow_service.get_execution("execution_456")
            
            assert result == mock_execution
            mock_db_session.query.assert_called_once_with(WorkflowExecution)
    
    @pytest.mark.asyncio
    async def test_get_execution_not_found(self, workflow_service: WorkflowService, mock_db_session):
        """测试获取不存在的执行记录"""
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=None)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            result = await workflow_service.get_execution("nonexistent")
            
            assert result is None
    
    @pytest.mark.asyncio
    async def test_cancel_execution_success(self, workflow_service: WorkflowService, 
                                          mock_db_session, mock_execution):
        """测试取消执行成功"""
        mock_execution.status = ExecutionStatus.RUNNING
        
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=mock_execution)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            with patch.object(workflow_service, '_cancel_execution_async') as mock_cancel:
                result = await workflow_service.cancel_execution("execution_456")
                
                assert result is True
                assert mock_execution.status == ExecutionStatus.CANCELLED
                mock_db_session.commit.assert_called_once()
                mock_cancel.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_cancel_execution_not_running(self, workflow_service: WorkflowService, 
                                               mock_db_session, mock_execution):
        """测试取消非运行状态的执行"""
        mock_execution.status = ExecutionStatus.COMPLETED
        
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=mock_execution)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            with pytest.raises(WorkflowServiceError) as exc_info:
                await workflow_service.cancel_execution("execution_456")
            
            assert "执行不在运行状态" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_get_workflow_executions_success(self, workflow_service: WorkflowService, 
                                                 mock_db_session):
        """测试获取工作流执行列表成功"""
        mock_executions = [MagicMock(), MagicMock(), MagicMock()]
        
        mock_query = MagicMock()
        mock_query.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all = AsyncMock(
            return_value=mock_executions
        )
        mock_db_session.query.return_value = mock_query
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            result = await workflow_service.get_workflow_executions(
                workflow_id="workflow_123",
                status=ExecutionStatus.COMPLETED,
                limit=10,
                offset=0
            )
            
            assert result == mock_executions
            mock_db_session.query.assert_called_once_with(WorkflowExecution)
    
    @pytest.mark.asyncio
    async def test_get_execution_stats_success(self, workflow_service: WorkflowService, mock_db_session):
        """测试获取执行统计成功"""
        mock_stats = {
            "total_executions": 100,
            "successful_executions": 85,
            "failed_executions": 10,
            "cancelled_executions": 5,
            "average_duration": 120.5,
            "success_rate": 0.85
        }
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            with patch.object(workflow_service, '_calculate_execution_stats', return_value=mock_stats):
                result = await workflow_service.get_execution_stats("workflow_123")
                
                assert result == mock_stats
    
    @pytest.mark.asyncio
    async def test_validate_workflow_steps_success(self, workflow_service: WorkflowService):
        """测试验证工作流步骤成功"""
        steps = [
            {
                "id": "step_1",
                "name": "步骤1",
                "type": "test",
                "dependencies": []
            },
            {
                "id": "step_2",
                "name": "步骤2",
                "type": "test",
                "dependencies": ["step_1"]
            }
        ]
        
        # 应该不抛出异常
        workflow_service._validate_workflow_steps(steps)
    
    def test_validate_workflow_steps_duplicate_ids(self, workflow_service: WorkflowService):
        """测试验证工作流步骤重复ID"""
        steps = [
            {
                "id": "step_1",
                "name": "步骤1",
                "type": "test",
                "dependencies": []
            },
            {
                "id": "step_1",  # 重复ID
                "name": "步骤2",
                "type": "test",
                "dependencies": []
            }
        ]
        
        with pytest.raises(ValidationError) as exc_info:
            workflow_service._validate_workflow_steps(steps)
        
        assert "步骤ID重复" in str(exc_info.value)
    
    def test_validate_workflow_steps_invalid_dependency(self, workflow_service: WorkflowService):
        """测试验证工作流步骤无效依赖"""
        steps = [
            {
                "id": "step_1",
                "name": "步骤1",
                "type": "test",
                "dependencies": ["nonexistent_step"]
            }
        ]
        
        with pytest.raises(ValidationError) as exc_info:
            workflow_service._validate_workflow_steps(steps)
        
        assert "依赖的步骤不存在" in str(exc_info.value)
    
    def test_detect_circular_dependencies_success(self, workflow_service: WorkflowService):
        """测试检测循环依赖成功"""
        steps = [
            {
                "id": "step_1",
                "dependencies": []
            },
            {
                "id": "step_2",
                "dependencies": ["step_1"]
            },
            {
                "id": "step_3",
                "dependencies": ["step_2"]
            }
        ]
        
        # 应该不抛出异常
        workflow_service._detect_circular_dependencies(steps)
    
    def test_detect_circular_dependencies_failure(self, workflow_service: WorkflowService):
        """测试检测循环依赖失败"""
        steps = [
            {
                "id": "step_1",
                "dependencies": ["step_3"]
            },
            {
                "id": "step_2",
                "dependencies": ["step_1"]
            },
            {
                "id": "step_3",
                "dependencies": ["step_2"]
            }
        ]
        
        with pytest.raises(ValidationError) as exc_info:
            workflow_service._detect_circular_dependencies(steps)
        
        assert "工作流步骤存在循环依赖" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_execute_step_success(self, workflow_service: WorkflowService):
        """测试执行步骤成功"""
        step_config = {
            "id": "test_step",
            "name": "测试步骤",
            "type": "test_processor",
            "config": {"param1": "value1"},
            "timeout": 300
        }
        
        execution_context = {
            "execution_id": "execution_123",
            "workflow_id": "workflow_456",
            "data": {"input": "test_data"}
        }
        
        expected_result = {"output": "processed_data", "status": "success"}
        
        with patch.object(workflow_service, '_get_step_processor') as mock_get_processor:
            mock_processor = MagicMock()
            mock_processor.process = AsyncMock(return_value=expected_result)
            mock_get_processor.return_value = mock_processor
            
            result = await workflow_service._execute_step(step_config, execution_context)
            
            assert result == expected_result
            mock_get_processor.assert_called_once_with(step_config["type"])
            mock_processor.process.assert_called_once_with(
                step_config["config"],
                execution_context["data"]
            )
    
    @pytest.mark.asyncio
    async def test_execute_step_timeout(self, workflow_service: WorkflowService):
        """测试执行步骤超时"""
        step_config = {
            "id": "timeout_step",
            "name": "超时步骤",
            "type": "slow_processor",
            "config": {},
            "timeout": 1  # 1秒超时
        }
        
        execution_context = {
            "execution_id": "execution_123",
            "data": {}
        }
        
        with patch.object(workflow_service, '_get_step_processor') as mock_get_processor:
            mock_processor = MagicMock()
            # 模拟长时间运行的处理器
            mock_processor.process = AsyncMock(side_effect=lambda *args: asyncio.sleep(10))
            mock_get_processor.return_value = mock_processor
            
            with pytest.raises(WorkflowServiceError) as exc_info:
                await workflow_service._execute_step(step_config, execution_context)
            
            assert "步骤执行超时" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_execute_step_processor_error(self, workflow_service: WorkflowService):
        """测试执行步骤处理器错误"""
        step_config = {
            "id": "error_step",
            "name": "错误步骤",
            "type": "error_processor",
            "config": {},
            "timeout": 300
        }
        
        execution_context = {
            "execution_id": "execution_123",
            "data": {}
        }
        
        with patch.object(workflow_service, '_get_step_processor') as mock_get_processor:
            mock_processor = MagicMock()
            mock_processor.process = AsyncMock(side_effect=Exception("处理器错误"))
            mock_get_processor.return_value = mock_processor
            
            with pytest.raises(WorkflowServiceError) as exc_info:
                await workflow_service._execute_step(step_config, execution_context)
            
            assert "步骤执行失败" in str(exc_info.value)
    
    def test_get_step_processor_success(self, workflow_service: WorkflowService):
        """测试获取步骤处理器成功"""
        processor_type = "document_parser"
        
        with patch.dict(workflow_service._step_processors, 
                       {processor_type: MagicMock()}) as mock_processors:
            result = workflow_service._get_step_processor(processor_type)
            
            assert result == mock_processors[processor_type]
    
    def test_get_step_processor_not_found(self, workflow_service: WorkflowService):
        """测试获取不存在的步骤处理器"""
        processor_type = "nonexistent_processor"
        
        with pytest.raises(WorkflowServiceError) as exc_info:
            workflow_service._get_step_processor(processor_type)
        
        assert "未知的步骤处理器类型" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_retry_failed_step_success(self, workflow_service: WorkflowService, 
                                           mock_db_session, mock_execution):
        """测试重试失败步骤成功"""
        failed_step = MagicMock()
        failed_step.id = "step_1"
        failed_step.status = StepStatus.FAILED
        failed_step.retry_count = 1
        failed_step.max_retries = 3
        
        mock_execution.steps = [failed_step]
        
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=mock_execution)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            with patch.object(workflow_service, '_execute_step') as mock_execute_step:
                mock_execute_step.return_value = {"status": "success"}
                
                result = await workflow_service.retry_failed_step("execution_123", "step_1")
                
                assert result is True
                assert failed_step.status == StepStatus.RUNNING
                assert failed_step.retry_count == 2
                mock_db_session.commit.assert_called()
    
    @pytest.mark.asyncio
    async def test_retry_failed_step_max_retries_exceeded(self, workflow_service: WorkflowService, 
                                                        mock_db_session, mock_execution):
        """测试重试失败步骤超过最大重试次数"""
        failed_step = MagicMock()
        failed_step.id = "step_1"
        failed_step.status = StepStatus.FAILED
        failed_step.retry_count = 3
        failed_step.max_retries = 3
        
        mock_execution.steps = [failed_step]
        
        mock_query = MagicMock()
        mock_query.filter.return_value.first = AsyncMock(return_value=mock_execution)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            with pytest.raises(WorkflowServiceError) as exc_info:
                await workflow_service.retry_failed_step("execution_123", "step_1")
            
            assert "步骤重试次数已达上限" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_get_workflow_templates_success(self, workflow_service: WorkflowService):
        """测试获取工作流模板成功"""
        expected_templates = [
            {
                "id": "document_processing",
                "name": "文档处理模板",
                "description": "自动处理上传的文档",
                "category": "document",
                "steps": []
            },
            {
                "id": "data_analysis",
                "name": "数据分析模板",
                "description": "自动分析数据并生成报告",
                "category": "analysis",
                "steps": []
            }
        ]
        
        with patch.object(workflow_service, '_load_workflow_templates', 
                         return_value=expected_templates):
            result = await workflow_service.get_workflow_templates()
            
            assert result == expected_templates
    
    @pytest.mark.asyncio
    async def test_create_workflow_from_template_success(self, workflow_service: WorkflowService, 
                                                       mock_db_session):
        """测试从模板创建工作流成功"""
        template = {
            "id": "document_processing",
            "name": "文档处理模板",
            "description": "自动处理上传的文档",
            "steps": [
                {
                    "id": "parse",
                    "name": "解析文档",
                    "type": "document_parser",
                    "config": {}
                }
            ],
            "triggers": [],
            "settings": {}
        }
        
        customizations = {
            "name": "我的文档处理工作流",
            "description": "自定义描述"
        }
        
        with patch.object(workflow_service, '_get_workflow_template', return_value=template):
            with patch.object(workflow_service, 'create_workflow') as mock_create:
                mock_workflow = MagicMock()
                mock_create.return_value = mock_workflow
                
                result = await workflow_service.create_workflow_from_template(
                    template_id="document_processing",
                    customizations=customizations
                )
                
                assert result == mock_workflow
                mock_create.assert_called_once()
                
                # 验证调用参数
                call_args = mock_create.call_args[1]
                assert call_args["name"] == customizations["name"]
                assert call_args["description"] == customizations["description"]
    
    @pytest.mark.asyncio
    async def test_create_workflow_from_template_not_found(self, workflow_service: WorkflowService):
        """测试从不存在的模板创建工作流"""
        with patch.object(workflow_service, '_get_workflow_template', return_value=None):
            with pytest.raises(WorkflowServiceError) as exc_info:
                await workflow_service.create_workflow_from_template(
                    template_id="nonexistent",
                    customizations={}
                )
            
            assert "工作流模板不存在" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_health_check_success(self, workflow_service: WorkflowService, mock_db_session):
        """测试健康检查成功"""
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            with patch.object(workflow_service, '_check_step_processors', return_value=True):
                result = await workflow_service.health_check()
                
                assert result['status'] == 'healthy'
                assert result['service'] == 'workflow_service'
                assert 'database_connection' in result
                assert 'step_processors' in result
                assert 'timestamp' in result
    
    @pytest.mark.asyncio
    async def test_health_check_database_failure(self, workflow_service: WorkflowService):
        """测试健康检查数据库失败"""
        with patch.object(workflow_service, 'get_db_session', 
                         side_effect=Exception("Database connection failed")):
            result = await workflow_service.health_check()
            
            assert result['status'] == 'unhealthy'
            assert result['service'] == 'workflow_service'
            assert 'error' in result
    
    @pytest.mark.asyncio
    async def test_cleanup_success(self, workflow_service: WorkflowService):
        """测试清理资源成功"""
        with patch.object(workflow_service, '_cleanup_running_executions') as mock_cleanup:
            result = await workflow_service.cleanup()
            
            assert result is True
            mock_cleanup.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_workflow_metrics_success(self, workflow_service: WorkflowService, mock_db_session):
        """测试获取工作流指标成功"""
        expected_metrics = {
            "total_workflows": 10,
            "active_workflows": 8,
            "total_executions_today": 50,
            "successful_executions_today": 45,
            "failed_executions_today": 5,
            "average_execution_time": 120.5,
            "most_used_workflows": [
                {"workflow_id": "wf_1", "name": "工作流1", "execution_count": 20},
                {"workflow_id": "wf_2", "name": "工作流2", "execution_count": 15}
            ]
        }
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            with patch.object(workflow_service, '_calculate_workflow_metrics', 
                             return_value=expected_metrics):
                result = await workflow_service.get_workflow_metrics()
                
                assert result == expected_metrics
    
    @pytest.mark.asyncio
    async def test_concurrent_executions_limit(self, workflow_service: WorkflowService, 
                                             mock_db_session, mock_workflow):
        """测试并发执行限制"""
        # 设置最大并发执行数为2
        mock_workflow.settings = {"max_concurrent_executions": 2}
        
        # 模拟已有2个正在运行的执行
        mock_query = MagicMock()
        mock_query.filter.return_value.count = AsyncMock(return_value=2)
        mock_db_session.query.return_value = mock_query
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            with patch.object(workflow_service, 'get_workflow', return_value=mock_workflow):
                with pytest.raises(WorkflowServiceError) as exc_info:
                    await workflow_service.execute_workflow(
                        workflow_id="workflow_123",
                        trigger_data={}
                    )
                
                assert "工作流并发执行数已达上限" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_workflow_execution_with_conditions(self, workflow_service: WorkflowService):
        """测试带条件的工作流执行"""
        steps = [
            {
                "id": "step_1",
                "name": "条件检查",
                "type": "condition_checker",
                "config": {
                    "condition": "data.value > 10"
                },
                "dependencies": []
            },
            {
                "id": "step_2",
                "name": "处理A",
                "type": "processor_a",
                "config": {},
                "dependencies": ["step_1"],
                "condition": "step_1.result.condition_met == true"
            },
            {
                "id": "step_3",
                "name": "处理B",
                "type": "processor_b",
                "config": {},
                "dependencies": ["step_1"],
                "condition": "step_1.result.condition_met == false"
            }
        ]
        
        execution_context = {
            "execution_id": "execution_123",
            "data": {"value": 15}
        }
        
        with patch.object(workflow_service, '_evaluate_step_condition') as mock_evaluate:
            # 模拟条件评估结果
            mock_evaluate.side_effect = [True, True, False]  # step_1通过，step_2执行，step_3跳过
            
            with patch.object(workflow_service, '_execute_step') as mock_execute:
                mock_execute.side_effect = [
                    {"condition_met": True},  # step_1结果
                    {"processed": True},      # step_2结果
                ]
                
                result = await workflow_service._execute_workflow_steps(steps, execution_context)
                
                # 验证只执行了step_1和step_2
                assert mock_execute.call_count == 2
                assert mock_evaluate.call_count == 3
    
    def test_evaluate_step_condition_success(self, workflow_service: WorkflowService):
        """测试评估步骤条件成功"""
        condition = "data.value > 10 and previous_steps.step_1.result.success == true"
        context = {
            "data": {"value": 15},
            "previous_steps": {
                "step_1": {
                    "result": {"success": True}
                }
            }
        }
        
        result = workflow_service._evaluate_step_condition(condition, context)
        
        assert result is True
    
    def test_evaluate_step_condition_failure(self, workflow_service: WorkflowService):
        """测试评估步骤条件失败"""
        condition = "data.value > 20"
        context = {
            "data": {"value": 15}
        }
        
        result = workflow_service._evaluate_step_condition(condition, context)
        
        assert result is False
    
    def test_evaluate_step_condition_invalid_syntax(self, workflow_service: WorkflowService):
        """测试评估无效语法的步骤条件"""
        condition = "invalid syntax !!!"
        context = {"data": {}}
        
        with pytest.raises(WorkflowServiceError) as exc_info:
            workflow_service._evaluate_step_condition(condition, context)
        
        assert "条件表达式语法错误" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_workflow_execution_rollback(self, workflow_service: WorkflowService, 
                                             mock_db_session, mock_execution):
        """测试工作流执行回滚"""
        # 模拟执行失败需要回滚
        mock_execution.status = ExecutionStatus.FAILED
        
        completed_steps = [
            MagicMock(id="step_1", status=StepStatus.COMPLETED),
            MagicMock(id="step_2", status=StepStatus.COMPLETED),
            MagicMock(id="step_3", status=StepStatus.FAILED)
        ]
        mock_execution.steps = completed_steps
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            with patch.object(workflow_service, '_rollback_step') as mock_rollback:
                await workflow_service._rollback_execution(mock_execution)
                
                # 验证只回滚已完成的步骤（按逆序）
                assert mock_rollback.call_count == 2
                mock_rollback.assert_any_call(completed_steps[1])  # step_2
                mock_rollback.assert_any_call(completed_steps[0])  # step_1
    
    @pytest.mark.asyncio
    async def test_workflow_scheduling_success(self, workflow_service: WorkflowService, 
                                             mock_db_session, mock_workflow):
        """测试工作流调度成功"""
        # 添加调度配置
        mock_workflow.settings["schedule"] = {
            "type": "cron",
            "expression": "0 9 * * *",  # 每天9点执行
            "timezone": "UTC"
        }
        
        with patch.object(workflow_service, 'get_db_session', return_value=mock_db_session):
            with patch.object(workflow_service, '_schedule_workflow') as mock_schedule:
                await workflow_service.enable_workflow_schedule("workflow_123")
                
                mock_schedule.assert_called_once_with(mock_workflow)
    
    @pytest.mark.asyncio
    async def test_workflow_webhook_trigger(self, workflow_service: WorkflowService, 
                                          mock_db_session, mock_workflow):
        """测试工作流Webhook触发"""
        webhook_data = {
            "event": "document.uploaded",
            "data": {
                "document_id": "doc_123",
                "user_id": 456
            },
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # 配置Webhook触发器
        mock_workflow.triggers = [
            {
                "type": "webhook",
                "config": {
                    "events": ["document.uploaded"],
                    "authentication": "api_key"
                }
            }
        ]
        
        with patch.object(workflow_service, 'get_workflows_by_trigger') as mock_get_workflows:
            mock_get_workflows.return_value = [mock_workflow]
            
            with patch.object(workflow_service, 'execute_workflow') as mock_execute:
                mock_execution = MagicMock()
                mock_execute.return_value = mock_execution
                
                result = await workflow_service.handle_webhook_trigger(
                    event="document.uploaded",
                    data=webhook_data
                )
                
                assert result == [mock_execution]
                mock_execute.assert_called_once_with(
                    workflow_id=mock_workflow.id,
                    trigger_data=webhook_data["data"],
                    context={
                        "trigger_type": "webhook",
                        "event": "document.uploaded",
                        "timestamp": webhook_data["timestamp"]
                    }
                )