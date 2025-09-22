"""工作流API测试

测试LangGraph工作流编排相关的API接口，包括工作流创建、执行、监控等功能。
"""

import pytest
import json
from fastapi import status
from httpx import AsyncClient
from sqlalchemy.orm import Session
from unittest.mock import patch, AsyncMock, MagicMock
from datetime import datetime, timedelta

from src.models.workflow import Workflow, WorkflowExecution
from src.models.user import User
from src.models.knowledge_base import KnowledgeBase


class TestWorkflowAPI:
    """工作流API测试类"""
    
    @pytest.mark.asyncio
    async def test_create_workflow_success(self, async_client: AsyncClient, auth_headers: dict, 
                                          test_user: User):
        """测试创建工作流成功"""
        workflow_data = {
            "name": "Document Analysis Workflow",
            "description": "Analyze documents and extract insights",
            "workflow_type": "document_analysis",
            "config": {
                "steps": [
                    {
                        "id": "extract",
                        "type": "document_extractor",
                        "config": {"format": "text"}
                    },
                    {
                        "id": "analyze",
                        "type": "text_analyzer",
                        "config": {"model": "gpt-4"}
                    },
                    {
                        "id": "summarize",
                        "type": "summarizer",
                        "config": {"max_length": 500}
                    }
                ],
                "connections": [
                    {"from": "extract", "to": "analyze"},
                    {"from": "analyze", "to": "summarize"}
                ]
            },
            "is_public": False,
            "tags": ["document", "analysis", "ai"]
        }
        
        response = await async_client.post("/api/v1/workflows/", 
                                           json=workflow_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["name"] == workflow_data["name"]
        assert data["description"] == workflow_data["description"]
        assert data["workflow_type"] == workflow_data["workflow_type"]
        assert data["config"] == workflow_data["config"]
        assert data["is_public"] == workflow_data["is_public"]
        assert data["tags"] == workflow_data["tags"]
        assert data["user_id"] == str(test_user.id)
        assert data["status"] == "draft"
        assert "id" in data
        assert "created_at" in data
        assert "updated_at" in data
    
    @pytest.mark.asyncio
    async def test_create_workflow_without_auth(self, async_client: AsyncClient):
        """测试未认证创建工作流"""
        workflow_data = {
            "name": "Unauthorized Workflow",
            "workflow_type": "test"
        }
        
        response = await async_client.post("/api/v1/workflows/", json=workflow_data)
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    @pytest.mark.asyncio
    async def test_create_workflow_invalid_data(self, async_client: AsyncClient, auth_headers: dict):
        """测试创建工作流无效数据"""
        workflow_data = {
            "name": "",  # 空名称
            "workflow_type": "invalid_type",  # 无效类型
            "config": "invalid_config"  # 无效配置格式
        }
        
        response = await async_client.post("/api/v1/workflows/", 
                                           json=workflow_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    @pytest.mark.asyncio
    async def test_get_workflows_list(self, async_client: AsyncClient, auth_headers: dict, 
                                     test_workflow: Workflow):
        """测试获取工作流列表"""
        response = await async_client.get("/api/v1/workflows/", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert "page" in data
        assert "size" in data
        assert len(data["items"]) >= 1
        
        # 验证工作流数据结构
        workflow_data = data["items"][0]
        assert "id" in workflow_data
        assert "name" in workflow_data
        assert "description" in workflow_data
        assert "workflow_type" in workflow_data
        assert "status" in workflow_data
        assert "is_public" in workflow_data
        assert "tags" in workflow_data
        assert "created_at" in workflow_data
        assert "updated_at" in workflow_data
    
    @pytest.mark.asyncio
    async def test_get_workflows_list_with_filters(self, async_client: AsyncClient, 
                                                  auth_headers: dict, test_workflow: Workflow):
        """测试带过滤条件的工作流列表"""
        # 按类型过滤
        response = await async_client.get(f"/api/v1/workflows/?workflow_type={test_workflow.workflow_type}", 
                                         headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        
        # 按状态过滤
        response = await async_client.get(f"/api/v1/workflows/?status={test_workflow.status}", 
                                         headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        
        # 搜索
        response = await async_client.get(f"/api/v1/workflows/?search={test_workflow.name}", 
                                         headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data["items"]) >= 1
        
        # 按标签过滤
        if test_workflow.tags:
            tag = test_workflow.tags[0]
            response = await async_client.get(f"/api/v1/workflows/?tags={tag}", 
                                             headers=auth_headers)
            assert response.status_code == status.HTTP_200_OK
    
    @pytest.mark.asyncio
    async def test_get_workflows_list_pagination(self, async_client: AsyncClient, auth_headers: dict):
        """测试工作流列表分页"""
        response = await async_client.get("/api/v1/workflows/?page=1&size=5", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["page"] == 1
        assert data["size"] == 5
        assert len(data["items"]) <= 5
    
    @pytest.mark.asyncio
    async def test_get_public_workflows(self, async_client: AsyncClient, auth_headers: dict):
        """测试获取公开工作流"""
        response = await async_client.get("/api/v1/workflows/public", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "items" in data
        
        # 验证所有返回的工作流都是公开的
        for workflow in data["items"]:
            assert workflow["is_public"] is True
    
    @pytest.mark.asyncio
    async def test_get_workflow_detail(self, async_client: AsyncClient, auth_headers: dict, 
                                      test_workflow: Workflow):
        """测试获取工作流详情"""
        response = await async_client.get(f"/api/v1/workflows/{test_workflow.id}", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == str(test_workflow.id)
        assert data["name"] == test_workflow.name
        assert data["description"] == test_workflow.description
        assert data["workflow_type"] == test_workflow.workflow_type
        assert data["config"] == test_workflow.config
        assert data["status"] == test_workflow.status
        assert data["is_public"] == test_workflow.is_public
        assert data["tags"] == test_workflow.tags
        assert "execution_count" in data
        assert "success_rate" in data
        assert "average_duration" in data
        assert "created_at" in data
        assert "updated_at" in data
    
    @pytest.mark.asyncio
    async def test_get_workflow_detail_not_found(self, async_client: AsyncClient, auth_headers: dict):
        """测试获取不存在的工作流详情"""
        import uuid
        non_existent_id = uuid.uuid4()
        
        response = await async_client.get(f"/api/v1/workflows/{non_existent_id}", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
        data = response.json()
        assert "工作流不存在" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_get_workflow_detail_forbidden(self, async_client: AsyncClient, auth_headers: dict, 
                                                db_session: Session):
        """测试获取其他用户私有工作流详情被禁止"""
        # 创建其他用户
        other_user = User(
            username="otherworkflowuser",
            email="otherworkflow@example.com",
            hashed_password="hashedpassword",
            full_name="Other Workflow User"
        )
        db_session.add(other_user)
        db_session.commit()
        
        # 创建其他用户的私有工作流
        other_workflow = Workflow(
            name="Other User Private Workflow",
            workflow_type="test",
            config={"steps": []},
            user_id=other_user.id,
            is_public=False
        )
        db_session.add(other_workflow)
        db_session.commit()
        
        response = await async_client.get(f"/api/v1/workflows/{other_workflow.id}", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
        data = response.json()
        assert "权限不足" in data["detail"]
    
    @pytest.mark.asyncio
    async def test_update_workflow_success(self, async_client: AsyncClient, auth_headers: dict, 
                                          test_workflow: Workflow, db_session: Session):
        """测试更新工作流成功"""
        update_data = {
            "name": "Updated Workflow Name",
            "description": "Updated description",
            "config": {
                "steps": [
                    {
                        "id": "new_step",
                        "type": "new_processor",
                        "config": {"param": "value"}
                    }
                ]
            },
            "is_public": True,
            "tags": ["updated", "test"]
        }
        
        response = await async_client.put(f"/api/v1/workflows/{test_workflow.id}", 
                                         json=update_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["name"] == update_data["name"]
        assert data["description"] == update_data["description"]
        assert data["config"] == update_data["config"]
        assert data["is_public"] == update_data["is_public"]
        assert data["tags"] == update_data["tags"]
        
        # 验证数据库中的数据已更新
        db_session.refresh(test_workflow)
        assert test_workflow.name == update_data["name"]
        assert test_workflow.description == update_data["description"]
        assert test_workflow.config == update_data["config"]
        assert test_workflow.is_public == update_data["is_public"]
        assert test_workflow.tags == update_data["tags"]
    
    @pytest.mark.asyncio
    async def test_update_workflow_forbidden(self, async_client: AsyncClient, auth_headers: dict, 
                                            db_session: Session):
        """测试更新其他用户工作流被禁止"""
        # 创建其他用户的工作流
        other_user = User(
            username="otherworkflowuser2",
            email="otherworkflow2@example.com",
            hashed_password="hashedpassword",
            full_name="Other Workflow User 2"
        )
        db_session.add(other_user)
        db_session.commit()
        
        other_workflow = Workflow(
            name="Other User Workflow 2",
            workflow_type="test",
            config={"steps": []},
            user_id=other_user.id
        )
        db_session.add(other_workflow)
        db_session.commit()
        
        update_data = {"name": "Unauthorized Update"}
        
        response = await async_client.put(f"/api/v1/workflows/{other_workflow.id}", 
                                         json=update_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    @pytest.mark.asyncio
    async def test_delete_workflow_success(self, async_client: AsyncClient, auth_headers: dict, 
                                          test_workflow: Workflow, db_session: Session):
        """测试删除工作流成功"""
        response = await async_client.delete(f"/api/v1/workflows/{test_workflow.id}", 
                                            headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "工作流删除成功" in data["message"]
        
        # 验证工作流已被软删除
        db_session.refresh(test_workflow)
        assert test_workflow.is_deleted is True
        assert test_workflow.deleted_at is not None
    
    @pytest.mark.asyncio
    async def test_delete_workflow_forbidden(self, async_client: AsyncClient, auth_headers: dict, 
                                            db_session: Session):
        """测试删除其他用户工作流被禁止"""
        # 创建其他用户的工作流
        other_user = User(
            username="otherworkflowuser3",
            email="otherworkflow3@example.com",
            hashed_password="hashedpassword",
            full_name="Other Workflow User 3"
        )
        db_session.add(other_user)
        db_session.commit()
        
        other_workflow = Workflow(
            name="Other User Workflow 3",
            workflow_type="test",
            config={"steps": []},
            user_id=other_user.id
        )
        db_session.add(other_workflow)
        db_session.commit()
        
        response = await async_client.delete(f"/api/v1/workflows/{other_workflow.id}", 
                                            headers=auth_headers)
        
        assert response.status_code == status.HTTP_403_FORBIDDEN
    
    @pytest.mark.asyncio
    async def test_execute_workflow_success(self, async_client: AsyncClient, auth_headers: dict, 
                                           test_workflow: Workflow):
        """测试执行工作流成功"""
        execution_data = {
            "input_data": {
                "document_url": "https://example.com/document.pdf",
                "analysis_type": "comprehensive"
            },
            "execution_mode": "async",
            "priority": "normal",
            "timeout": 3600
        }
        
        with patch('src.services.workflow_service.WorkflowService.execute_workflow') as mock_execute:
            mock_execute.return_value = {
                "execution_id": "exec-123",
                "status": "running",
                "started_at": datetime.utcnow().isoformat(),
                "estimated_duration": 300
            }
            
            response = await async_client.post(f"/api/v1/workflows/{test_workflow.id}/execute", 
                                              json=execution_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_202_ACCEPTED
        data = response.json()
        assert "execution_id" in data
        assert data["status"] == "running"
        assert "started_at" in data
        assert "estimated_duration" in data
        assert "message" in data
        assert "工作流执行已启动" in data["message"]
    
    @pytest.mark.asyncio
    async def test_execute_workflow_sync(self, async_client: AsyncClient, auth_headers: dict, 
                                        test_workflow: Workflow):
        """测试同步执行工作流"""
        execution_data = {
            "input_data": {"text": "Hello world"},
            "execution_mode": "sync"
        }
        
        with patch('src.services.workflow_service.WorkflowService.execute_workflow_sync') as mock_execute:
            mock_execute.return_value = {
                "execution_id": "exec-sync-123",
                "status": "completed",
                "result": {
                    "output": "Processed: Hello world",
                    "metadata": {"processing_time": 1.5}
                },
                "started_at": datetime.utcnow().isoformat(),
                "completed_at": datetime.utcnow().isoformat(),
                "duration": 1.5
            }
            
            response = await async_client.post(f"/api/v1/workflows/{test_workflow.id}/execute", 
                                              json=execution_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["status"] == "completed"
        assert "result" in data
        assert "duration" in data
        assert data["result"]["output"] == "Processed: Hello world"
    
    @pytest.mark.asyncio
    async def test_execute_workflow_invalid_input(self, async_client: AsyncClient, auth_headers: dict, 
                                                  test_workflow: Workflow):
        """测试执行工作流无效输入"""
        execution_data = {
            "input_data": "invalid_format",  # 应该是字典
            "execution_mode": "invalid_mode"  # 无效模式
        }
        
        response = await async_client.post(f"/api/v1/workflows/{test_workflow.id}/execute", 
                                          json=execution_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    @pytest.mark.asyncio
    async def test_get_workflow_executions(self, async_client: AsyncClient, auth_headers: dict, 
                                          test_workflow: Workflow, test_workflow_execution: WorkflowExecution):
        """测试获取工作流执行列表"""
        response = await async_client.get(f"/api/v1/workflows/{test_workflow.id}/executions", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert "page" in data
        assert "size" in data
        
        # 验证执行记录数据结构
        if len(data["items"]) > 0:
            exec_data = data["items"][0]
            assert "id" in exec_data
            assert "status" in exec_data
            assert "started_at" in exec_data
            assert "input_data" in exec_data
            assert "execution_mode" in exec_data
    
    @pytest.mark.asyncio
    async def test_get_workflow_executions_with_filters(self, async_client: AsyncClient, 
                                                       auth_headers: dict, test_workflow: Workflow):
        """测试带过滤条件的工作流执行列表"""
        # 按状态过滤
        response = await async_client.get(f"/api/v1/workflows/{test_workflow.id}/executions?status=completed", 
                                         headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        
        # 按时间范围过滤
        start_date = (datetime.utcnow() - timedelta(days=7)).isoformat()
        end_date = datetime.utcnow().isoformat()
        response = await async_client.get(f"/api/v1/workflows/{test_workflow.id}/executions?start_date={start_date}&end_date={end_date}", 
                                         headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
    
    @pytest.mark.asyncio
    async def test_get_execution_detail(self, async_client: AsyncClient, auth_headers: dict, 
                                       test_workflow: Workflow, test_workflow_execution: WorkflowExecution):
        """测试获取执行详情"""
        response = await async_client.get(f"/api/v1/workflows/{test_workflow.id}/executions/{test_workflow_execution.id}", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == str(test_workflow_execution.id)
        assert data["workflow_id"] == str(test_workflow_execution.workflow_id)
        assert data["status"] == test_workflow_execution.status
        assert data["input_data"] == test_workflow_execution.input_data
        assert data["execution_mode"] == test_workflow_execution.execution_mode
        assert "started_at" in data
        assert "logs" in data
        assert "metrics" in data
    
    @pytest.mark.asyncio
    async def test_get_execution_logs(self, async_client: AsyncClient, auth_headers: dict, 
                                     test_workflow: Workflow, test_workflow_execution: WorkflowExecution):
        """测试获取执行日志"""
        with patch('src.services.workflow_service.WorkflowService.get_execution_logs') as mock_logs:
            mock_logs.return_value = {
                "logs": [
                    {
                        "timestamp": datetime.utcnow().isoformat(),
                        "level": "INFO",
                        "message": "Workflow execution started",
                        "step_id": "start"
                    },
                    {
                        "timestamp": datetime.utcnow().isoformat(),
                        "level": "INFO",
                        "message": "Processing step 1",
                        "step_id": "step1"
                    }
                ],
                "total": 2
            }
            
            response = await async_client.get(f"/api/v1/workflows/{test_workflow.id}/executions/{test_workflow_execution.id}/logs", 
                                              headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "logs" in data
        assert "total" in data
        assert len(data["logs"]) == 2
        assert data["logs"][0]["level"] == "INFO"
        assert "timestamp" in data["logs"][0]
        assert "message" in data["logs"][0]
    
    @pytest.mark.asyncio
    async def test_stop_execution(self, async_client: AsyncClient, auth_headers: dict, 
                                 test_workflow: Workflow, test_workflow_execution: WorkflowExecution):
        """测试停止执行"""
        with patch('src.services.workflow_service.WorkflowService.stop_execution') as mock_stop:
            mock_stop.return_value = {
                "execution_id": str(test_workflow_execution.id),
                "status": "cancelled",
                "stopped_at": datetime.utcnow().isoformat(),
                "reason": "User requested cancellation"
            }
            
            response = await async_client.post(f"/api/v1/workflows/{test_workflow.id}/executions/{test_workflow_execution.id}/stop", 
                                              headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["status"] == "cancelled"
        assert "stopped_at" in data
        assert "reason" in data
        assert "message" in data
        assert "执行已停止" in data["message"]
    
    @pytest.mark.asyncio
    async def test_clone_workflow(self, async_client: AsyncClient, auth_headers: dict, 
                                 test_workflow: Workflow):
        """测试克隆工作流"""
        clone_data = {
            "name": "Cloned Workflow",
            "description": "Cloned from original workflow",
            "is_public": False
        }
        
        response = await async_client.post(f"/api/v1/workflows/{test_workflow.id}/clone", 
                                          json=clone_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["name"] == clone_data["name"]
        assert data["description"] == clone_data["description"]
        assert data["workflow_type"] == test_workflow.workflow_type
        assert data["config"] == test_workflow.config
        assert data["is_public"] == clone_data["is_public"]
        assert data["id"] != str(test_workflow.id)  # 新的ID
        assert "message" in data
        assert "工作流克隆成功" in data["message"]
    
    @pytest.mark.asyncio
    async def test_export_workflow(self, async_client: AsyncClient, auth_headers: dict, 
                                  test_workflow: Workflow):
        """测试导出工作流"""
        export_data = {
            "format": "json",
            "include_executions": True,
            "include_logs": False
        }
        
        with patch('src.services.workflow_service.WorkflowService.export_workflow') as mock_export:
            mock_export.return_value = {
                "export_url": "https://example.com/exports/workflow-123.json",
                "expires_at": "2024-01-01T00:00:00Z",
                "file_size": 1024
            }
            
            response = await async_client.post(f"/api/v1/workflows/{test_workflow.id}/export", 
                                              json=export_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "export_url" in data
        assert "expires_at" in data
        assert "file_size" in data
        assert "message" in data
        assert "导出任务已创建" in data["message"]
    
    @pytest.mark.asyncio
    async def test_import_workflow(self, async_client: AsyncClient, auth_headers: dict):
        """测试导入工作流"""
        import_data = {
            "workflow_data": {
                "name": "Imported Workflow",
                "description": "Imported from external source",
                "workflow_type": "document_analysis",
                "config": {
                    "steps": [
                        {
                            "id": "import_step",
                            "type": "processor",
                            "config": {"param": "value"}
                        }
                    ]
                },
                "tags": ["imported"]
            },
            "overwrite_existing": False
        }
        
        response = await async_client.post("/api/v1/workflows/import", 
                                           json=import_data, headers=auth_headers)
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert data["name"] == import_data["workflow_data"]["name"]
        assert data["description"] == import_data["workflow_data"]["description"]
        assert data["workflow_type"] == import_data["workflow_data"]["workflow_type"]
        assert data["config"] == import_data["workflow_data"]["config"]
        assert data["tags"] == import_data["workflow_data"]["tags"]
        assert "message" in data
        assert "工作流导入成功" in data["message"]
    
    @pytest.mark.asyncio
    async def test_get_workflow_statistics(self, async_client: AsyncClient, auth_headers: dict, 
                                          test_workflow: Workflow):
        """测试获取工作流统计信息"""
        response = await async_client.get(f"/api/v1/workflows/{test_workflow.id}/statistics", 
                                         headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "execution_count" in data
        assert "success_rate" in data
        assert "average_duration" in data
        assert "total_runtime" in data
        assert "error_rate" in data
        assert "last_execution" in data
        assert "status_distribution" in data
        assert "performance_metrics" in data


@pytest.mark.integration
class TestWorkflowIntegration:
    """工作流集成测试类"""
    
    @pytest.mark.asyncio
    async def test_workflow_lifecycle(self, async_client: AsyncClient, auth_headers: dict):
        """测试工作流完整生命周期"""
        # 1. 创建工作流
        workflow_data = {
            "name": "Lifecycle Test Workflow",
            "description": "Test workflow lifecycle",
            "workflow_type": "test",
            "config": {
                "steps": [
                    {
                        "id": "step1",
                        "type": "processor",
                        "config": {"param": "value"}
                    }
                ]
            },
            "tags": ["test", "lifecycle"]
        }
        
        create_response = await async_client.post("/api/v1/workflows/", 
                                                  json=workflow_data, headers=auth_headers)
        assert create_response.status_code == status.HTTP_201_CREATED
        workflow_id = create_response.json()["id"]
        
        # 2. 更新工作流
        update_data = {
            "name": "Updated Lifecycle Workflow",
            "description": "Updated description"
        }
        update_response = await async_client.put(f"/api/v1/workflows/{workflow_id}", 
                                                json=update_data, headers=auth_headers)
        assert update_response.status_code == status.HTTP_200_OK
        
        # 3. 执行工作流
        execution_data = {
            "input_data": {"test": "data"},
            "execution_mode": "async"
        }
        
        with patch('src.services.workflow_service.WorkflowService.execute_workflow') as mock_execute:
            mock_execute.return_value = {
                "execution_id": "exec-lifecycle",
                "status": "running",
                "started_at": datetime.utcnow().isoformat()
            }
            
            exec_response = await async_client.post(f"/api/v1/workflows/{workflow_id}/execute", 
                                                   json=execution_data, headers=auth_headers)
        assert exec_response.status_code == status.HTTP_202_ACCEPTED
        execution_id = exec_response.json()["execution_id"]
        
        # 4. 获取执行列表
        executions_response = await async_client.get(f"/api/v1/workflows/{workflow_id}/executions", 
                                                     headers=auth_headers)
        assert executions_response.status_code == status.HTTP_200_OK
        
        # 5. 克隆工作流
        clone_data = {"name": "Cloned Lifecycle Workflow"}
        clone_response = await async_client.post(f"/api/v1/workflows/{workflow_id}/clone", 
                                                json=clone_data, headers=auth_headers)
        assert clone_response.status_code == status.HTTP_201_CREATED
        
        # 6. 获取统计信息
        stats_response = await async_client.get(f"/api/v1/workflows/{workflow_id}/statistics", 
                                               headers=auth_headers)
        assert stats_response.status_code == status.HTTP_200_OK
        
        # 7. 删除工作流
        delete_response = await async_client.delete(f"/api/v1/workflows/{workflow_id}", 
                                                   headers=auth_headers)
        assert delete_response.status_code == status.HTTP_200_OK
    
    @pytest.mark.asyncio
    async def test_workflow_execution_monitoring(self, async_client: AsyncClient, auth_headers: dict):
        """测试工作流执行监控"""
        # 创建工作流
        workflow_data = {
            "name": "Monitoring Test Workflow",
            "workflow_type": "test",
            "config": {"steps": []}
        }
        
        create_response = await async_client.post("/api/v1/workflows/", 
                                                  json=workflow_data, headers=auth_headers)
        workflow_id = create_response.json()["id"]
        
        # 模拟多次执行
        execution_results = []
        for i in range(3):
            execution_data = {
                "input_data": {"iteration": i},
                "execution_mode": "async"
            }
            
            with patch('src.services.workflow_service.WorkflowService.execute_workflow') as mock_execute:
                mock_execute.return_value = {
                    "execution_id": f"exec-monitor-{i}",
                    "status": "running",
                    "started_at": datetime.utcnow().isoformat()
                }
                
                response = await async_client.post(f"/api/v1/workflows/{workflow_id}/execute", 
                                                   json=execution_data, headers=auth_headers)
            assert response.status_code == status.HTTP_202_ACCEPTED
            execution_results.append(response.json())
        
        # 检查执行列表
        executions_response = await async_client.get(f"/api/v1/workflows/{workflow_id}/executions", 
                                                     headers=auth_headers)
        executions_data = executions_response.json()
        assert executions_data["total"] >= 3
        
        # 检查统计信息
        stats_response = await async_client.get(f"/api/v1/workflows/{workflow_id}/statistics", 
                                               headers=auth_headers)
        stats_data = stats_response.json()
        assert stats_data["execution_count"] >= 3
    
    @pytest.mark.asyncio
    async def test_workflow_permissions(self, async_client: AsyncClient, db_session: Session):
        """测试工作流权限控制"""
        # 创建两个用户
        user1 = User(
            username="workflowuser1",
            email="workflowuser1@example.com",
            hashed_password="hashedpassword",
            full_name="Workflow User One"
        )
        user2 = User(
            username="workflowuser2",
            email="workflowuser2@example.com",
            hashed_password="hashedpassword",
            full_name="Workflow User Two"
        )
        db_session.add_all([user1, user2])
        db_session.commit()
        
        # 创建认证令牌
        from src.core.security import create_access_token
        from datetime import timedelta
        
        user1_token = create_access_token(
            data={"sub": str(user1.id)},
            expires_delta=timedelta(hours=1)
        )
        user1_headers = {"Authorization": f"Bearer {user1_token}"}
        
        user2_token = create_access_token(
            data={"sub": str(user2.id)},
            expires_delta=timedelta(hours=1)
        )
        user2_headers = {"Authorization": f"Bearer {user2_token}"}
        
        # 用户1创建私有工作流
        workflow_data = {
            "name": "User1 Private Workflow",
            "workflow_type": "test",
            "config": {"steps": []},
            "is_public": False
        }
        
        create_response = await async_client.post("/api/v1/workflows/", 
                                                  json=workflow_data, headers=user1_headers)
        workflow_id = create_response.json()["id"]
        
        # 用户2不能访问用户1的私有工作流
        access_response = await async_client.get(f"/api/v1/workflows/{workflow_id}", 
                                                headers=user2_headers)
        assert access_response.status_code == status.HTTP_403_FORBIDDEN
        
        # 用户2不能执行用户1的私有工作流
        execution_data = {"input_data": {}, "execution_mode": "sync"}
        exec_response = await async_client.post(f"/api/v1/workflows/{workflow_id}/execute", 
                                               json=execution_data, headers=user2_headers)
        assert exec_response.status_code == status.HTTP_403_FORBIDDEN
        
        # 用户1将工作流设为公开
        update_data = {"is_public": True}
        update_response = await async_client.put(f"/api/v1/workflows/{workflow_id}", 
                                                json=update_data, headers=user1_headers)
        assert update_response.status_code == status.HTTP_200_OK
        
        # 现在用户2可以访问公开工作流
        access_response = await async_client.get(f"/api/v1/workflows/{workflow_id}", 
                                                headers=user2_headers)
        assert access_response.status_code == status.HTTP_200_OK
        
        # 但用户2仍不能修改用户1的工作流
        modify_data = {"name": "Unauthorized modification"}
        modify_response = await async_client.put(f"/api/v1/workflows/{workflow_id}", 
                                                json=modify_data, headers=user2_headers)
        assert modify_response.status_code == status.HTTP_403_FORBIDDEN