"""工作流模型测试模块

本模块包含工作流模型的单元测试，测试工作流的创建、验证、执行、
状态管理、步骤管理、条件判断等功能。
"""

import pytest
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from unittest.mock import Mock, patch, AsyncMock
import asyncio
import json

from src.models.workflow import (
    Workflow, WorkflowStatus, WorkflowStep, StepType, StepStatus,
    WorkflowExecution, ExecutionStatus, WorkflowTemplate
)
from src.models.user import User
from src.models.knowledge_base import KnowledgeBase
from src.core.exceptions import ValidationError, WorkflowError


class TestWorkflowModel:
    """工作流模型测试类
    
    测试工作流模型的基本功能，包括创建、验证、状态管理等。
    """
    
    def test_workflow_creation(self, db_session: Session, test_user: User):
        """测试工作流创建"""
        workflow = Workflow(
            name="文档处理工作流",
            description="自动处理上传的文档",
            user_id=test_user.id
        )
        
        db_session.add(workflow)
        db_session.commit()
        
        assert workflow.id is not None
        assert workflow.name == "文档处理工作流"
        assert workflow.status == WorkflowStatus.DRAFT
        assert workflow.created_at is not None
        assert workflow.updated_at is not None
        assert workflow.version == 1
        assert workflow.execution_count == 0
    
    def test_workflow_validation(self, db_session: Session, test_user: User):
        """测试工作流验证"""
        # 测试名称为空
        with pytest.raises(ValidationError):
            workflow = Workflow(
                name="",
                description="测试工作流",
                user_id=test_user.id
            )
            workflow.validate()
        
        # 测试名称过长
        with pytest.raises(ValidationError):
            workflow = Workflow(
                name="a" * 256,  # 超过255字符
                description="测试工作流",
                user_id=test_user.id
            )
            workflow.validate()
        
        # 测试用户ID为空
        with pytest.raises(ValidationError):
            workflow = Workflow(
                name="测试工作流",
                description="测试描述",
                user_id=None
            )
            workflow.validate()
    
    def test_workflow_status_management(self, db_session: Session, test_user: User):
        """测试工作流状态管理"""
        workflow = Workflow(
            name="测试工作流",
            description="测试描述",
            user_id=test_user.id
        )
        
        # 测试草稿状态
        assert workflow.is_draft()
        assert not workflow.is_active()
        assert not workflow.is_archived()
        
        # 测试发布
        workflow.publish()
        assert workflow.status == WorkflowStatus.ACTIVE
        assert workflow.is_active()
        assert workflow.published_at is not None
        
        # 测试暂停
        workflow.pause()
        assert workflow.status == WorkflowStatus.PAUSED
        assert workflow.is_paused()
        
        # 测试恢复
        workflow.resume()
        assert workflow.status == WorkflowStatus.ACTIVE
        assert workflow.is_active()
        
        # 测试归档
        workflow.archive()
        assert workflow.status == WorkflowStatus.ARCHIVED
        assert workflow.is_archived()
        assert workflow.archived_at is not None
    
    def test_workflow_step_management(self, db_session: Session, test_user: User):
        """测试工作流步骤管理"""
        workflow = Workflow(
            name="测试工作流",
            description="测试描述",
            user_id=test_user.id
        )
        
        db_session.add(workflow)
        db_session.commit()
        
        # 添加步骤
        step1 = workflow.add_step(
            name="文档上传",
            step_type=StepType.TRIGGER,
            config={"event": "document_uploaded"}
        )
        
        step2 = workflow.add_step(
            name="文档解析",
            step_type=StepType.ACTION,
            config={"action": "parse_document"},
            depends_on=[step1.id]
        )
        
        step3 = workflow.add_step(
            name="条件判断",
            step_type=StepType.CONDITION,
            config={"condition": "document.type == 'pdf'"},
            depends_on=[step2.id]
        )
        
        assert len(workflow.steps) == 3
        assert step1.order == 1
        assert step2.order == 2
        assert step3.order == 3
        
        # 测试步骤依赖
        assert step2.depends_on == [step1.id]
        assert step3.depends_on == [step2.id]
        
        # 测试步骤查询
        trigger_steps = workflow.get_steps_by_type(StepType.TRIGGER)
        assert len(trigger_steps) == 1
        assert trigger_steps[0] == step1
        
        # 测试步骤排序
        ordered_steps = workflow.get_ordered_steps()
        assert ordered_steps[0] == step1
        assert ordered_steps[1] == step2
        assert ordered_steps[2] == step3
    
    def test_workflow_configuration(self, db_session: Session, test_user: User):
        """测试工作流配置"""
        workflow = Workflow(
            name="测试工作流",
            description="测试描述",
            user_id=test_user.id
        )
        
        # 设置配置
        config = {
            "timeout": 3600,
            "retry_count": 3,
            "notification": {
                "on_success": True,
                "on_failure": True,
                "email": "user@example.com"
            },
            "variables": {
                "api_key": "${API_KEY}",
                "base_url": "https://api.example.com"
            }
        }
        
        workflow.set_config(config)
        
        assert workflow.get_config("timeout") == 3600
        assert workflow.get_config("retry_count") == 3
        assert workflow.get_config("notification.on_success") is True
        assert workflow.get_config("variables.api_key") == "${API_KEY}"
        
        # 更新配置
        workflow.update_config({"timeout": 7200})
        assert workflow.get_config("timeout") == 7200
        assert workflow.get_config("retry_count") == 3  # 保持原值
    
    def test_workflow_validation_rules(self, db_session: Session, test_user: User):
        """测试工作流验证规则"""
        workflow = Workflow(
            name="测试工作流",
            description="测试描述",
            user_id=test_user.id
        )
        
        db_session.add(workflow)
        db_session.commit()
        
        # 添加步骤
        step1 = workflow.add_step(
            name="触发器",
            step_type=StepType.TRIGGER,
            config={"event": "test_event"}
        )
        
        step2 = workflow.add_step(
            name="动作",
            step_type=StepType.ACTION,
            config={"action": "test_action"},
            depends_on=[step1.id]
        )
        
        # 测试有效工作流
        validation_result = workflow.validate_workflow()
        assert validation_result["valid"] is True
        assert len(validation_result["errors"]) == 0
        
        # 测试循环依赖
        step1.depends_on = [step2.id]  # 创建循环依赖
        validation_result = workflow.validate_workflow()
        assert validation_result["valid"] is False
        assert "circular dependency" in validation_result["errors"][0].lower()
        
        # 修复循环依赖
        step1.depends_on = []
        
        # 测试无触发器
        step1.step_type = StepType.ACTION
        validation_result = workflow.validate_workflow()
        assert validation_result["valid"] is False
        assert "trigger" in validation_result["errors"][0].lower()


class TestWorkflowStepModel:
    """工作流步骤模型测试类
    
    测试工作流步骤模型的基本功能。
    """
    
    def test_step_creation(self, db_session: Session, test_user: User):
        """测试步骤创建"""
        workflow = Workflow(
            name="测试工作流",
            description="测试描述",
            user_id=test_user.id
        )
        
        db_session.add(workflow)
        db_session.commit()
        
        step = WorkflowStep(
            name="测试步骤",
            step_type=StepType.ACTION,
            workflow_id=workflow.id,
            config={"action": "test_action"}
        )
        
        db_session.add(step)
        db_session.commit()
        
        assert step.id is not None
        assert step.name == "测试步骤"
        assert step.step_type == StepType.ACTION
        assert step.status == StepStatus.INACTIVE
        assert step.created_at is not None
    
    def test_step_validation(self, db_session: Session, test_user: User):
        """测试步骤验证"""
        workflow = Workflow(
            name="测试工作流",
            description="测试描述",
            user_id=test_user.id
        )
        
        db_session.add(workflow)
        db_session.commit()
        
        # 测试名称为空
        with pytest.raises(ValidationError):
            step = WorkflowStep(
                name="",
                step_type=StepType.ACTION,
                workflow_id=workflow.id
            )
            step.validate()
        
        # 测试配置为空（对于ACTION类型）
        with pytest.raises(ValidationError):
            step = WorkflowStep(
                name="测试步骤",
                step_type=StepType.ACTION,
                workflow_id=workflow.id,
                config={}
            )
            step.validate()
    
    def test_step_execution(self, db_session: Session, test_user: User):
        """测试步骤执行"""
        workflow = Workflow(
            name="测试工作流",
            description="测试描述",
            user_id=test_user.id
        )
        
        db_session.add(workflow)
        db_session.commit()
        
        step = WorkflowStep(
            name="测试步骤",
            step_type=StepType.ACTION,
            workflow_id=workflow.id,
            config={"action": "test_action"}
        )
        
        db_session.add(step)
        db_session.commit()
        
        # 模拟执行
        execution_context = {"input_data": "test"}
        
        with patch.object(step, '_execute_action') as mock_execute:
            mock_execute.return_value = {"output_data": "processed"}
            
            result = step.execute(execution_context)
            
            assert result["success"] is True
            assert result["output"]["output_data"] == "processed"
            assert step.status == StepStatus.COMPLETED
            assert step.executed_at is not None
    
    def test_step_condition_evaluation(self, db_session: Session, test_user: User):
        """测试步骤条件评估"""
        workflow = Workflow(
            name="测试工作流",
            description="测试描述",
            user_id=test_user.id
        )
        
        db_session.add(workflow)
        db_session.commit()
        
        step = WorkflowStep(
            name="条件步骤",
            step_type=StepType.CONDITION,
            workflow_id=workflow.id,
            config={
                "condition": "data.value > 10",
                "true_path": "next_step",
                "false_path": "end"
            }
        )
        
        # 测试条件为真
        context = {"data": {"value": 15}}
        result = step.evaluate_condition(context)
        assert result["result"] is True
        assert result["next_step"] == "next_step"
        
        # 测试条件为假
        context = {"data": {"value": 5}}
        result = step.evaluate_condition(context)
        assert result["result"] is False
        assert result["next_step"] == "end"
    
    def test_step_retry_mechanism(self, db_session: Session, test_user: User):
        """测试步骤重试机制"""
        workflow = Workflow(
            name="测试工作流",
            description="测试描述",
            user_id=test_user.id
        )
        
        db_session.add(workflow)
        db_session.commit()
        
        step = WorkflowStep(
            name="重试步骤",
            step_type=StepType.ACTION,
            workflow_id=workflow.id,
            config={
                "action": "test_action",
                "retry_count": 3,
                "retry_delay": 1
            }
        )
        
        db_session.add(step)
        db_session.commit()
        
        # 模拟失败后重试
        with patch.object(step, '_execute_action') as mock_execute:
            # 前两次失败，第三次成功
            mock_execute.side_effect = [
                Exception("第一次失败"),
                Exception("第二次失败"),
                {"output_data": "成功"}
            ]
            
            result = step.execute_with_retry({})
            
            assert result["success"] is True
            assert result["retry_count"] == 2
            assert mock_execute.call_count == 3


class TestWorkflowExecutionModel:
    """工作流执行模型测试类
    
    测试工作流执行模型的基本功能。
    """
    
    def test_execution_creation(self, db_session: Session, test_user: User):
        """测试执行创建"""
        workflow = Workflow(
            name="测试工作流",
            description="测试描述",
            user_id=test_user.id
        )
        
        db_session.add(workflow)
        db_session.commit()
        
        execution = WorkflowExecution(
            workflow_id=workflow.id,
            triggered_by=test_user.id,
            input_data={"test": "data"}
        )
        
        db_session.add(execution)
        db_session.commit()
        
        assert execution.id is not None
        assert execution.status == ExecutionStatus.PENDING
        assert execution.started_at is not None
        assert execution.input_data == {"test": "data"}
    
    def test_execution_lifecycle(self, db_session: Session, test_user: User):
        """测试执行生命周期"""
        workflow = Workflow(
            name="测试工作流",
            description="测试描述",
            user_id=test_user.id
        )
        
        db_session.add(workflow)
        db_session.commit()
        
        execution = WorkflowExecution(
            workflow_id=workflow.id,
            triggered_by=test_user.id
        )
        
        db_session.add(execution)
        db_session.commit()
        
        # 测试开始执行
        execution.start()
        assert execution.status == ExecutionStatus.RUNNING
        assert execution.started_at is not None
        
        # 测试完成执行
        execution.complete({"result": "success"})
        assert execution.status == ExecutionStatus.COMPLETED
        assert execution.completed_at is not None
        assert execution.output_data == {"result": "success"}
        
        # 计算执行时间
        duration = execution.get_duration()
        assert duration > 0
    
    def test_execution_failure_handling(self, db_session: Session, test_user: User):
        """测试执行失败处理"""
        workflow = Workflow(
            name="测试工作流",
            description="测试描述",
            user_id=test_user.id
        )
        
        db_session.add(workflow)
        db_session.commit()
        
        execution = WorkflowExecution(
            workflow_id=workflow.id,
            triggered_by=test_user.id
        )
        
        db_session.add(execution)
        db_session.commit()
        
        # 测试执行失败
        error_message = "步骤执行失败"
        execution.fail(error_message)
        
        assert execution.status == ExecutionStatus.FAILED
        assert execution.error_message == error_message
        assert execution.completed_at is not None
    
    def test_execution_pause_resume(self, db_session: Session, test_user: User):
        """测试执行暂停和恢复"""
        workflow = Workflow(
            name="测试工作流",
            description="测试描述",
            user_id=test_user.id
        )
        
        db_session.add(workflow)
        db_session.commit()
        
        execution = WorkflowExecution(
            workflow_id=workflow.id,
            triggered_by=test_user.id
        )
        
        db_session.add(execution)
        db_session.commit()
        
        execution.start()
        
        # 测试暂停
        execution.pause()
        assert execution.status == ExecutionStatus.PAUSED
        
        # 测试恢复
        execution.resume()
        assert execution.status == ExecutionStatus.RUNNING
    
    def test_execution_step_tracking(self, db_session: Session, test_user: User):
        """测试执行步骤跟踪"""
        workflow = Workflow(
            name="测试工作流",
            description="测试描述",
            user_id=test_user.id
        )
        
        db_session.add(workflow)
        db_session.commit()
        
        # 添加步骤
        step1 = workflow.add_step(
            name="步骤1",
            step_type=StepType.ACTION,
            config={"action": "action1"}
        )
        
        step2 = workflow.add_step(
            name="步骤2",
            step_type=StepType.ACTION,
            config={"action": "action2"}
        )
        
        execution = WorkflowExecution(
            workflow_id=workflow.id,
            triggered_by=test_user.id
        )
        
        db_session.add(execution)
        db_session.commit()
        
        # 记录步骤执行
        execution.record_step_start(step1.id)
        execution.record_step_completion(step1.id, {"output": "result1"})
        
        execution.record_step_start(step2.id)
        execution.record_step_failure(step2.id, "步骤2失败")
        
        # 检查步骤状态
        step_logs = execution.get_step_logs()
        assert len(step_logs) == 2
        
        step1_log = next(log for log in step_logs if log["step_id"] == step1.id)
        assert step1_log["status"] == "completed"
        assert step1_log["output"] == {"output": "result1"}
        
        step2_log = next(log for log in step_logs if log["step_id"] == step2.id)
        assert step2_log["status"] == "failed"
        assert step2_log["error"] == "步骤2失败"


class TestWorkflowTemplateModel:
    """工作流模板模型测试类
    
    测试工作流模板模型的基本功能。
    """
    
    def test_template_creation(self, db_session: Session, test_user: User):
        """测试模板创建"""
        template = WorkflowTemplate(
            name="文档处理模板",
            description="用于处理文档的标准工作流模板",
            category="document_processing",
            created_by=test_user.id
        )
        
        db_session.add(template)
        db_session.commit()
        
        assert template.id is not None
        assert template.name == "文档处理模板"
        assert template.category == "document_processing"
        assert template.is_public is False
        assert template.usage_count == 0
    
    def test_template_workflow_definition(self, db_session: Session, test_user: User):
        """测试模板工作流定义"""
        template = WorkflowTemplate(
            name="文档处理模板",
            description="用于处理文档的标准工作流模板",
            category="document_processing",
            created_by=test_user.id
        )
        
        # 设置工作流定义
        workflow_definition = {
            "steps": [
                {
                    "name": "文档上传触发器",
                    "type": "trigger",
                    "config": {"event": "document_uploaded"}
                },
                {
                    "name": "文档解析",
                    "type": "action",
                    "config": {"action": "parse_document"},
                    "depends_on": [0]
                },
                {
                    "name": "内容提取",
                    "type": "action",
                    "config": {"action": "extract_content"},
                    "depends_on": [1]
                }
            ],
            "variables": {
                "max_file_size": "10MB",
                "supported_formats": ["pdf", "docx", "txt"]
            }
        }
        
        template.set_workflow_definition(workflow_definition)
        
        db_session.add(template)
        db_session.commit()
        
        # 验证定义
        definition = template.get_workflow_definition()
        assert len(definition["steps"]) == 3
        assert definition["variables"]["max_file_size"] == "10MB"
    
    def test_template_instantiation(self, db_session: Session, test_user: User):
        """测试模板实例化"""
        template = WorkflowTemplate(
            name="文档处理模板",
            description="用于处理文档的标准工作流模板",
            category="document_processing",
            created_by=test_user.id
        )
        
        workflow_definition = {
            "steps": [
                {
                    "name": "触发器",
                    "type": "trigger",
                    "config": {"event": "test_event"}
                },
                {
                    "name": "处理",
                    "type": "action",
                    "config": {"action": "process_data"}
                }
            ]
        }
        
        template.set_workflow_definition(workflow_definition)
        db_session.add(template)
        db_session.commit()
        
        # 从模板创建工作流
        workflow = template.create_workflow(
            name="我的文档处理工作流",
            user_id=test_user.id
        )
        
        assert workflow.name == "我的文档处理工作流"
        assert workflow.user_id == test_user.id
        assert len(workflow.steps) == 2
        assert workflow.steps[0].name == "触发器"
        assert workflow.steps[1].name == "处理"
        
        # 更新使用计数
        template.increment_usage()
        assert template.usage_count == 1
    
    def test_template_validation(self, db_session: Session, test_user: User):
        """测试模板验证"""
        template = WorkflowTemplate(
            name="测试模板",
            description="测试描述",
            category="test",
            created_by=test_user.id
        )
        
        # 测试有效定义
        valid_definition = {
            "steps": [
                {
                    "name": "触发器",
                    "type": "trigger",
                    "config": {"event": "test_event"}
                }
            ]
        }
        
        template.set_workflow_definition(valid_definition)
        validation_result = template.validate_definition()
        assert validation_result["valid"] is True
        
        # 测试无效定义（缺少触发器）
        invalid_definition = {
            "steps": [
                {
                    "name": "处理",
                    "type": "action",
                    "config": {"action": "process"}
                }
            ]
        }
        
        template.set_workflow_definition(invalid_definition)
        validation_result = template.validate_definition()
        assert validation_result["valid"] is False
        assert "trigger" in validation_result["errors"][0].lower()


class TestWorkflowIntegration:
    """工作流模型集成测试类
    
    测试工作流模型与其他组件的集成功能。
    """
    
    @patch('src.services.workflow_service.WorkflowService')
    def test_workflow_service_integration(self, mock_workflow_service, db_session: Session, test_user: User):
        """测试工作流服务集成"""
        workflow = Workflow(
            name="测试工作流",
            description="测试描述",
            user_id=test_user.id
        )
        
        db_session.add(workflow)
        db_session.commit()
        
        # 模拟工作流执行
        mock_workflow_service.execute_workflow.return_value = {
            "execution_id": "exec_123",
            "status": "running"
        }
        
        result = workflow.execute({"input": "test"})
        
        assert result["execution_id"] == "exec_123"
        assert result["status"] == "running"
        
        mock_workflow_service.execute_workflow.assert_called_once_with(
            workflow.id, {"input": "test"}
        )
    
    @patch('src.services.notification_service.NotificationService')
    def test_workflow_notification_integration(self, mock_notification_service, db_session: Session, test_user: User):
        """测试工作流通知集成"""
        workflow = Workflow(
            name="测试工作流",
            description="测试描述",
            user_id=test_user.id
        )
        
        db_session.add(workflow)
        db_session.commit()
        
        execution = WorkflowExecution(
            workflow_id=workflow.id,
            triggered_by=test_user.id
        )
        
        db_session.add(execution)
        db_session.commit()
        
        # 测试完成通知
        execution.complete({"result": "success"})
        
        mock_notification_service.send_notification.assert_called_with(
            user_id=test_user.id,
            type="workflow_completed",
            title="工作流执行完成",
            message=f"工作流 '{workflow.name}' 执行完成",
            data={"workflow_id": workflow.id, "execution_id": execution.id}
        )
        
        # 测试失败通知
        execution2 = WorkflowExecution(
            workflow_id=workflow.id,
            triggered_by=test_user.id
        )
        
        db_session.add(execution2)
        db_session.commit()
        
        execution2.fail("执行失败")
        
        mock_notification_service.send_notification.assert_called_with(
            user_id=test_user.id,
            type="workflow_failed",
            title="工作流执行失败",
            message=f"工作流 '{workflow.name}' 执行失败: 执行失败",
            data={"workflow_id": workflow.id, "execution_id": execution2.id}
        )
    
    def test_workflow_audit_logging(self, db_session: Session, test_user: User):
        """测试工作流审计日志"""
        workflow = Workflow(
            name="测试工作流",
            description="测试描述",
            user_id=test_user.id
        )
        
        # 测试创建日志
        with patch('src.services.audit_service.AuditService.log_action') as mock_log:
            db_session.add(workflow)
            db_session.commit()
            
            mock_log.assert_called_with(
                action="workflow_created",
                user_id=test_user.id,
                resource_type="workflow",
                resource_id=workflow.id
            )
        
        # 测试发布日志
        with patch('src.services.audit_service.AuditService.log_action') as mock_log:
            workflow.publish()
            
            mock_log.assert_called_with(
                action="workflow_published",
                user_id=test_user.id,
                resource_type="workflow",
                resource_id=workflow.id
            )
        
        # 测试执行日志
        execution = WorkflowExecution(
            workflow_id=workflow.id,
            triggered_by=test_user.id
        )
        
        with patch('src.services.audit_service.AuditService.log_action') as mock_log:
            db_session.add(execution)
            db_session.commit()
            
            mock_log.assert_called_with(
                action="workflow_execution_started",
                user_id=test_user.id,
                resource_type="workflow",
                resource_id=workflow.id,
                details={"execution_id": execution.id}
            )


class TestWorkflowPerformance:
    """工作流模型性能测试类
    
    测试工作流模型在大数据量和高并发场景下的性能。
    """
    
    def test_large_workflow_performance(self, db_session: Session, test_user: User):
        """测试大型工作流性能"""
        workflow = Workflow(
            name="大型工作流",
            description="包含大量步骤的工作流",
            user_id=test_user.id
        )
        
        db_session.add(workflow)
        db_session.commit()
        
        # 创建大量步骤
        import time
        start_time = time.time()
        
        steps = []
        for i in range(100):
            step = WorkflowStep(
                name=f"步骤{i}",
                step_type=StepType.ACTION,
                workflow_id=workflow.id,
                config={"action": f"action_{i}"},
                order=i + 1
            )
            steps.append(step)
        
        db_session.add_all(steps)
        db_session.commit()
        
        end_time = time.time()
        creation_time = end_time - start_time
        
        # 创建100个步骤应该在2秒内完成
        assert creation_time < 2.0
        
        # 测试步骤查询性能
        start_time = time.time()
        ordered_steps = workflow.get_ordered_steps()
        end_time = time.time()
        query_time = end_time - start_time
        
        # 查询步骤应该在0.1秒内完成
        assert query_time < 0.1
        assert len(ordered_steps) == 100
    
    def test_concurrent_workflow_execution(self, db_session: Session, test_user: User):
        """测试并发工作流执行"""
        workflow = Workflow(
            name="并发测试工作流",
            description="用于测试并发执行的工作流",
            user_id=test_user.id
        )
        
        db_session.add(workflow)
        db_session.commit()
        
        import threading
        import time
        
        executions = []
        errors = []
        
        def create_execution():
            try:
                execution = WorkflowExecution(
                    workflow_id=workflow.id,
                    triggered_by=test_user.id,
                    input_data={"thread_id": threading.current_thread().ident}
                )
                db_session.add(execution)
                db_session.commit()
                executions.append(execution)
            except Exception as e:
                errors.append(e)
        
        # 创建10个并发线程
        threads = []
        for i in range(10):
            thread = threading.Thread(target=create_execution)
            threads.append(thread)
        
        start_time = time.time()
        
        # 启动所有线程
        for thread in threads:
            thread.start()
        
        # 等待所有线程完成
        for thread in threads:
            thread.join()
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # 并发创建执行应该在3秒内完成
        assert total_time < 3.0
        assert len(executions) == 10
        assert len(errors) == 0
        
        # 更新工作流执行计数
        workflow.update_execution_count()
        assert workflow.execution_count == 10
    
    def test_workflow_execution_history_performance(self, db_session: Session, test_user: User):
        """测试工作流执行历史性能"""
        workflow = Workflow(
            name="历史测试工作流",
            description="用于测试执行历史的工作流",
            user_id=test_user.id
        )
        
        db_session.add(workflow)
        db_session.commit()
        
        # 创建大量执行记录
        executions = []
        for i in range(1000):
            execution = WorkflowExecution(
                workflow_id=workflow.id,
                triggered_by=test_user.id,
                input_data={"batch": i // 100},
                status=ExecutionStatus.COMPLETED if i % 2 == 0 else ExecutionStatus.FAILED
            )
            executions.append(execution)
        
        db_session.add_all(executions)
        db_session.commit()
        
        # 测试历史查询性能
        import time
        start_time = time.time()
        
        # 查询最近的执行记录
        recent_executions = workflow.get_recent_executions(limit=50)
        
        end_time = time.time()
        query_time = end_time - start_time
        
        # 查询应该在0.2秒内完成
        assert query_time < 0.2
        assert len(recent_executions) == 50
        
        # 测试统计查询性能
        start_time = time.time()
        
        stats = workflow.get_execution_statistics()
        
        end_time = time.time()
        stats_time = end_time - start_time
        
        # 统计查询应该在0.3秒内完成
        assert stats_time < 0.3
        assert stats["total_executions"] == 1000
        assert stats["success_rate"] == 0.5  # 50%成功率