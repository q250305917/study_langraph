#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
链式服务部署演示

本模块演示LangServe的链式服务部署、容器化部署、编排管理和自动化部署。
包括Docker容器化、Kubernetes编排、CI/CD流水线和部署策略等功能。

主要功能:
- 链式服务构建
- 容器化部署
- Kubernetes编排
- 自动化部署
- 部署策略
- 环境管理

作者: LangChain教程团队
日期: 2024年1月
"""

import asyncio
import json
import logging
import os
import subprocess
import tempfile
import time
import yaml
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, Any, Optional, List, Union
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
import threading
from pathlib import Path

# 设置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DeploymentStrategy(Enum):
    """部署策略枚举"""
    BLUE_GREEN = "blue_green"          # 蓝绿部署
    ROLLING = "rolling"                # 滚动部署
    CANARY = "canary"                  # 金丝雀部署
    RECREATE = "recreate"              # 重建部署
    A_B_TESTING = "a_b_testing"        # A/B测试部署


class ContainerRuntime(Enum):
    """容器运行时枚举"""
    DOCKER = "docker"                  # Docker
    CONTAINERD = "containerd"          # containerd
    PODMAN = "podman"                  # Podman
    CRI_O = "cri_o"                    # CRI-O


class OrchestrationPlatform(Enum):
    """编排平台枚举"""
    KUBERNETES = "kubernetes"          # Kubernetes
    DOCKER_SWARM = "docker_swarm"      # Docker Swarm
    NOMAD = "nomad"                    # HashiCorp Nomad
    ECS = "ecs"                        # AWS ECS
    CLOUD_RUN = "cloud_run"            # Google Cloud Run


class EnvironmentType(Enum):
    """环境类型枚举"""
    DEVELOPMENT = "development"        # 开发环境
    TESTING = "testing"                # 测试环境
    STAGING = "staging"                # 预发布环境
    PRODUCTION = "production"          # 生产环境
    DISASTER_RECOVERY = "disaster_recovery"  # 灾备环境


class DeploymentStatus(Enum):
    """部署状态枚举"""
    PENDING = "pending"                # 等待中
    IN_PROGRESS = "in_progress"        # 进行中
    SUCCESS = "success"                # 成功
    FAILED = "failed"                  # 失败
    ROLLED_BACK = "rolled_back"        # 已回滚
    CANCELLED = "cancelled"            # 已取消


@dataclass
class ContainerConfig:
    """容器配置数据类"""
    image: str                         # 镜像名称
    tag: str                           # 镜像标签
    ports: List[int]                   # 端口列表
    environment: Dict[str, str]        # 环境变量
    volumes: List[str] = field(default_factory=list)  # 挂载卷
    resources: Dict[str, Any] = field(default_factory=dict)  # 资源限制
    health_check: Dict[str, Any] = field(default_factory=dict)  # 健康检查


@dataclass
class ServiceConfig:
    """服务配置数据类"""
    name: str                          # 服务名称
    version: str                       # 版本
    replicas: int                      # 副本数
    container: ContainerConfig         # 容器配置
    dependencies: List[str] = field(default_factory=list)  # 依赖服务
    labels: Dict[str, str] = field(default_factory=dict)  # 标签
    annotations: Dict[str, str] = field(default_factory=dict)  # 注解


@dataclass
class DeploymentConfig:
    """部署配置数据类"""
    name: str                          # 部署名称
    environment: EnvironmentType       # 环境类型
    strategy: DeploymentStrategy       # 部署策略
    services: List[ServiceConfig]      # 服务列表
    namespace: str = "default"         # 命名空间
    timeout: int = 600                 # 超时时间(秒)
    rollback_on_failure: bool = True   # 失败时回滚


@dataclass
class DeploymentResult:
    """部署结果数据类"""
    deployment_id: str                 # 部署ID
    status: DeploymentStatus           # 部署状态
    start_time: datetime               # 开始时间
    end_time: Optional[datetime] = None  # 结束时间
    message: str = ""                  # 消息
    logs: List[str] = field(default_factory=list)  # 日志
    rollback_version: Optional[str] = None  # 回滚版本


class ContainerBuilder(ABC):
    """容器构建器抽象基类"""
    
    @abstractmethod
    def build_image(self, config: ContainerConfig, dockerfile_path: str) -> bool:
        """构建镜像"""
        pass
    
    @abstractmethod
    def push_image(self, image: str, tag: str, registry: str) -> bool:
        """推送镜像"""
        pass
    
    @abstractmethod
    def pull_image(self, image: str, tag: str) -> bool:
        """拉取镜像"""
        pass


class DockerBuilder(ContainerBuilder):
    """Docker构建器实现"""
    
    def __init__(self):
        """初始化Docker构建器"""
        self.runtime = ContainerRuntime.DOCKER
    
    def build_image(self, config: ContainerConfig, dockerfile_path: str) -> bool:
        """构建Docker镜像"""
        try:
            image_name = f"{config.image}:{config.tag}"
            build_context = os.path.dirname(dockerfile_path)
            
            cmd = [
                "docker", "build",
                "-t", image_name,
                "-f", dockerfile_path,
                build_context
            ]
            
            logger.info(f"构建Docker镜像: {image_name}")
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0:
                logger.info(f"镜像构建成功: {image_name}")
                return True
            else:
                logger.error(f"镜像构建失败: {result.stderr}")
                return False
                
        except Exception as e:
            logger.error(f"构建镜像时发生错误: {str(e)}")
            return False
    
    def push_image(self, image: str, tag: str, registry: str) -> bool:
        """推送Docker镜像"""
        try:
            full_image = f"{registry}/{image}:{tag}"
            
            # 标记镜像
            tag_cmd = ["docker", "tag", f"{image}:{tag}", full_image]
            tag_result = subprocess.run(tag_cmd, capture_output=True, text=True)
            
            if tag_result.returncode != 0:
                logger.error(f"镜像标记失败: {tag_result.stderr}")
                return False
            
            # 推送镜像
            push_cmd = ["docker", "push", full_image]
            push_result = subprocess.run(push_cmd, capture_output=True, text=True)
            
            if push_result.returncode == 0:
                logger.info(f"镜像推送成功: {full_image}")
                return True
            else:
                logger.error(f"镜像推送失败: {push_result.stderr}")
                return False
                
        except Exception as e:
            logger.error(f"推送镜像时发生错误: {str(e)}")
            return False
    
    def pull_image(self, image: str, tag: str) -> bool:
        """拉取Docker镜像"""
        try:
            image_name = f"{image}:{tag}"
            cmd = ["docker", "pull", image_name]
            
            logger.info(f"拉取Docker镜像: {image_name}")
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0:
                logger.info(f"镜像拉取成功: {image_name}")
                return True
            else:
                logger.error(f"镜像拉取失败: {result.stderr}")
                return False
                
        except Exception as e:
            logger.error(f"拉取镜像时发生错误: {str(e)}")
            return False


class KubernetesDeployer:
    """Kubernetes部署器类"""
    
    def __init__(self, kubeconfig_path: Optional[str] = None):
        """初始化Kubernetes部署器"""
        self.kubeconfig_path = kubeconfig_path
        self.platform = OrchestrationPlatform.KUBERNETES
    
    def generate_deployment_yaml(self, config: ServiceConfig) -> str:
        """生成Deployment YAML"""
        deployment = {
            "apiVersion": "apps/v1",
            "kind": "Deployment",
            "metadata": {
                "name": config.name,
                "labels": {
                    "app": config.name,
                    "version": config.version,
                    **config.labels
                },
                "annotations": config.annotations
            },
            "spec": {
                "replicas": config.replicas,
                "selector": {
                    "matchLabels": {
                        "app": config.name
                    }
                },
                "template": {
                    "metadata": {
                        "labels": {
                            "app": config.name,
                            "version": config.version
                        }
                    },
                    "spec": {
                        "containers": [{
                            "name": config.name,
                            "image": f"{config.container.image}:{config.container.tag}",
                            "ports": [
                                {"containerPort": port} for port in config.container.ports
                            ],
                            "env": [
                                {"name": k, "value": v} 
                                for k, v in config.container.environment.items()
                            ]
                        }]
                    }
                }
            }
        }
        
        # 添加资源限制
        if config.container.resources:
            deployment["spec"]["template"]["spec"]["containers"][0]["resources"] = config.container.resources
        
        # 添加健康检查
        if config.container.health_check:
            container = deployment["spec"]["template"]["spec"]["containers"][0]
            if "readinessProbe" in config.container.health_check:
                container["readinessProbe"] = config.container.health_check["readinessProbe"]
            if "livenessProbe" in config.container.health_check:
                container["livenessProbe"] = config.container.health_check["livenessProbe"]
        
        return yaml.dump(deployment, default_flow_style=False)
    
    def generate_service_yaml(self, config: ServiceConfig) -> str:
        """生成Service YAML"""
        service = {
            "apiVersion": "v1",
            "kind": "Service",
            "metadata": {
                "name": f"{config.name}-service",
                "labels": {
                    "app": config.name
                }
            },
            "spec": {
                "selector": {
                    "app": config.name
                },
                "ports": [
                    {
                        "port": port,
                        "targetPort": port,
                        "protocol": "TCP"
                    } for port in config.container.ports
                ],
                "type": "ClusterIP"
            }
        }
        
        return yaml.dump(service, default_flow_style=False)
    
    def apply_yaml(self, yaml_content: str, namespace: str = "default") -> bool:
        """应用YAML配置"""
        try:
            with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
                f.write(yaml_content)
                yaml_file = f.name
            
            cmd = ["kubectl", "apply", "-f", yaml_file, "-n", namespace]
            if self.kubeconfig_path:
                cmd.extend(["--kubeconfig", self.kubeconfig_path])
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            # 清理临时文件
            os.unlink(yaml_file)
            
            if result.returncode == 0:
                logger.info(f"YAML应用成功: {result.stdout.strip()}")
                return True
            else:
                logger.error(f"YAML应用失败: {result.stderr}")
                return False
                
        except Exception as e:
            logger.error(f"应用YAML时发生错误: {str(e)}")
            return False
    
    def deploy_service(self, config: ServiceConfig, namespace: str = "default") -> bool:
        """部署服务"""
        try:
            # 生成并应用Deployment
            deployment_yaml = self.generate_deployment_yaml(config)
            if not self.apply_yaml(deployment_yaml, namespace):
                return False
            
            # 生成并应用Service
            service_yaml = self.generate_service_yaml(config)
            if not self.apply_yaml(service_yaml, namespace):
                return False
            
            logger.info(f"服务部署成功: {config.name}")
            return True
            
        except Exception as e:
            logger.error(f"部署服务时发生错误: {str(e)}")
            return False
    
    def get_deployment_status(self, name: str, namespace: str = "default") -> Dict[str, Any]:
        """获取部署状态"""
        try:
            cmd = ["kubectl", "get", "deployment", name, "-n", namespace, "-o", "json"]
            if self.kubeconfig_path:
                cmd.extend(["--kubeconfig", self.kubeconfig_path])
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0:
                return json.loads(result.stdout)
            else:
                logger.error(f"获取部署状态失败: {result.stderr}")
                return {}
                
        except Exception as e:
            logger.error(f"获取部署状态时发生错误: {str(e)}")
            return {}
    
    def scale_deployment(self, name: str, replicas: int, namespace: str = "default") -> bool:
        """扩缩容部署"""
        try:
            cmd = ["kubectl", "scale", "deployment", name, f"--replicas={replicas}", "-n", namespace]
            if self.kubeconfig_path:
                cmd.extend(["--kubeconfig", self.kubeconfig_path])
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0:
                logger.info(f"扩缩容成功: {name} -> {replicas} 副本")
                return True
            else:
                logger.error(f"扩缩容失败: {result.stderr}")
                return False
                
        except Exception as e:
            logger.error(f"扩缩容时发生错误: {str(e)}")
            return False


class DeploymentManager:
    """部署管理器类"""
    
    def __init__(self):
        """初始化部署管理器"""
        self.container_builder = DockerBuilder()
        self.k8s_deployer = KubernetesDeployer()
        self.deployments: Dict[str, DeploymentResult] = {}
        self.deployment_history: List[DeploymentResult] = []
    
    def create_dockerfile(self, service_name: str, base_image: str = "python:3.9-slim") -> str:
        """创建Dockerfile"""
        dockerfile_content = f"""
# {service_name} Dockerfile
FROM {base_image}

# 设置工作目录
WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt .

# 安装Python依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY . .

# 暴露端口
EXPOSE 8000

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# 启动命令
CMD ["python", "main.py"]
"""
        return dockerfile_content
    
    def create_requirements_txt(self) -> str:
        """创建requirements.txt"""
        requirements = """
langchain>=0.1.0
langserve>=0.0.30
fastapi>=0.104.0
uvicorn>=0.24.0
pydantic>=2.0.0
aiohttp>=3.9.0
requests>=2.31.0
pytest>=7.4.0
pytest-asyncio>=0.21.0
"""
        return requirements.strip()
    
    def create_demo_service_code(self, service_name: str) -> str:
        """创建演示服务代码"""
        service_code = f'''
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
{service_name} 演示服务
"""

import asyncio
import logging
from datetime import datetime
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn

# 设置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="{service_name}", version="1.0.0")

class HealthResponse(BaseModel):
    status: str
    timestamp: str
    service: str

class ProcessRequest(BaseModel):
    data: str
    user_id: str = "anonymous"

class ProcessResponse(BaseModel):
    result: str
    processed_at: str
    service: str

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """健康检查端点"""
    return HealthResponse(
        status="healthy",
        timestamp=datetime.now().isoformat(),
        service="{service_name}"
    )

@app.post("/process", response_model=ProcessResponse)
async def process_data(request: ProcessRequest):
    """数据处理端点"""
    try:
        # 模拟处理逻辑
        await asyncio.sleep(0.1)  # 模拟处理时间
        
        result = f"Processed by {service_name}: {{request.data}}"
        
        return ProcessResponse(
            result=result,
            processed_at=datetime.now().isoformat(),
            service="{service_name}"
        )
    except Exception as e:
        logger.error(f"处理请求时发生错误: {{str(e)}}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/")
async def root():
    """根端点"""
    return {{
        "service": "{service_name}",
        "version": "1.0.0",
        "status": "running",
        "timestamp": datetime.now().isoformat()
    }}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
'''
        return service_code
    
    def prepare_deployment_files(self, config: ServiceConfig, work_dir: str) -> bool:
        """准备部署文件"""
        try:
            work_path = Path(work_dir)
            work_path.mkdir(parents=True, exist_ok=True)
            
            # 创建Dockerfile
            dockerfile_content = self.create_dockerfile(config.name)
            dockerfile_path = work_path / "Dockerfile"
            dockerfile_path.write_text(dockerfile_content)
            
            # 创建requirements.txt
            requirements_content = self.create_requirements_txt()
            requirements_path = work_path / "requirements.txt"
            requirements_path.write_text(requirements_content)
            
            # 创建服务代码
            service_code = self.create_demo_service_code(config.name)
            main_path = work_path / "main.py"
            main_path.write_text(service_code)
            
            logger.info(f"部署文件准备完成: {work_dir}")
            return True
            
        except Exception as e:
            logger.error(f"准备部署文件时发生错误: {str(e)}")
            return False
    
    def deploy(self, config: DeploymentConfig) -> DeploymentResult:
        """执行部署"""
        deployment_id = f"{config.name}-{int(time.time())}"
        
        result = DeploymentResult(
            deployment_id=deployment_id,
            status=DeploymentStatus.PENDING,
            start_time=datetime.now()
        )
        
        try:
            result.status = DeploymentStatus.IN_PROGRESS
            result.logs.append(f"开始部署: {config.name}")
            
            # 创建临时工作目录
            with tempfile.TemporaryDirectory() as temp_dir:
                
                # 为每个服务准备文件和部署
                for service_config in config.services:
                    service_dir = os.path.join(temp_dir, service_config.name)
                    
                    # 准备部署文件
                    if not self.prepare_deployment_files(service_config, service_dir):
                        raise Exception(f"准备服务文件失败: {service_config.name}")
                    
                    result.logs.append(f"准备服务文件: {service_config.name}")
                    
                    # 构建容器镜像
                    dockerfile_path = os.path.join(service_dir, "Dockerfile")
                    if not self.container_builder.build_image(service_config.container, dockerfile_path):
                        raise Exception(f"构建镜像失败: {service_config.name}")
                    
                    result.logs.append(f"构建镜像: {service_config.name}")
                    
                    # 部署到Kubernetes
                    if not self.k8s_deployer.deploy_service(service_config, config.namespace):
                        raise Exception(f"部署服务失败: {service_config.name}")
                    
                    result.logs.append(f"部署服务: {service_config.name}")
            
            result.status = DeploymentStatus.SUCCESS
            result.end_time = datetime.now()
            result.message = "部署成功完成"
            
        except Exception as e:
            result.status = DeploymentStatus.FAILED
            result.end_time = datetime.now()
            result.message = f"部署失败: {str(e)}"
            result.logs.append(f"错误: {str(e)}")
            
            # 如果配置了失败回滚
            if config.rollback_on_failure and result.rollback_version:
                try:
                    self.rollback(deployment_id, result.rollback_version)
                    result.status = DeploymentStatus.ROLLED_BACK
                    result.message = f"部署失败，已回滚到版本: {result.rollback_version}"
                except Exception as rollback_error:
                    result.logs.append(f"回滚失败: {str(rollback_error)}")
        
        # 保存部署结果
        self.deployments[deployment_id] = result
        self.deployment_history.append(result)
        
        return result
    
    def rollback(self, deployment_id: str, target_version: str) -> bool:
        """回滚部署"""
        try:
            if deployment_id not in self.deployments:
                logger.error(f"未找到部署: {deployment_id}")
                return False
            
            deployment = self.deployments[deployment_id]
            
            logger.info(f"开始回滚部署: {deployment_id} -> {target_version}")
            
            # 这里应该实现实际的回滚逻辑
            # 例如：恢复到之前的镜像版本、配置等
            
            deployment.status = DeploymentStatus.ROLLED_BACK
            deployment.rollback_version = target_version
            deployment.logs.append(f"回滚到版本: {target_version}")
            
            logger.info(f"回滚完成: {deployment_id}")
            return True
            
        except Exception as e:
            logger.error(f"回滚时发生错误: {str(e)}")
            return False
    
    def get_deployment_status(self, deployment_id: str) -> Optional[DeploymentResult]:
        """获取部署状态"""
        return self.deployments.get(deployment_id)
    
    def list_deployments(self) -> List[DeploymentResult]:
        """列出所有部署"""
        return self.deployment_history.copy()
    
    def cancel_deployment(self, deployment_id: str) -> bool:
        """取消部署"""
        try:
            if deployment_id not in self.deployments:
                return False
            
            deployment = self.deployments[deployment_id]
            
            if deployment.status == DeploymentStatus.IN_PROGRESS:
                deployment.status = DeploymentStatus.CANCELLED
                deployment.end_time = datetime.now()
                deployment.message = "部署已取消"
                deployment.logs.append("部署已取消")
                
                logger.info(f"部署已取消: {deployment_id}")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"取消部署时发生错误: {str(e)}")
            return False


class ChainDeploymentDemo:
    """链式服务部署演示类"""
    
    def __init__(self):
        """初始化演示"""
        self.deployment_manager = DeploymentManager()
        self.demo_configs = self._create_demo_configs()
    
    def _create_demo_configs(self) -> List[DeploymentConfig]:
        """创建演示配置"""
        configs = []
        
        # 单服务部署配置
        single_service_config = DeploymentConfig(
            name="single-service-deployment",
            environment=EnvironmentType.DEVELOPMENT,
            strategy=DeploymentStrategy.RECREATE,
            services=[
                ServiceConfig(
                    name="api-gateway",
                    version="1.0.0",
                    replicas=1,
                    container=ContainerConfig(
                        image="api-gateway",
                        tag="1.0.0",
                        ports=[8000],
                        environment={
                            "ENV": "development",
                            "LOG_LEVEL": "INFO",
                            "PORT": "8000"
                        },
                        resources={
                            "requests": {"cpu": "100m", "memory": "128Mi"},
                            "limits": {"cpu": "500m", "memory": "512Mi"}
                        },
                        health_check={
                            "readinessProbe": {
                                "httpGet": {"path": "/health", "port": 8000},
                                "initialDelaySeconds": 10,
                                "periodSeconds": 5
                            },
                            "livenessProbe": {
                                "httpGet": {"path": "/health", "port": 8000},
                                "initialDelaySeconds": 30,
                                "periodSeconds": 10
                            }
                        }
                    ),
                    labels={"tier": "gateway", "component": "api"}
                )
            ],
            namespace="development"
        )
        configs.append(single_service_config)
        
        # 微服务链部署配置
        microservice_chain_config = DeploymentConfig(
            name="microservice-chain-deployment",
            environment=EnvironmentType.STAGING,
            strategy=DeploymentStrategy.ROLLING,
            services=[
                # 用户服务
                ServiceConfig(
                    name="user-service",
                    version="1.1.0",
                    replicas=2,
                    container=ContainerConfig(
                        image="user-service",
                        tag="1.1.0",
                        ports=[8001],
                        environment={
                            "ENV": "staging",
                            "DATABASE_URL": "postgresql://localhost:5432/users",
                            "REDIS_URL": "redis://localhost:6379"
                        },
                        resources={
                            "requests": {"cpu": "200m", "memory": "256Mi"},
                            "limits": {"cpu": "1000m", "memory": "1Gi"}
                        }
                    ),
                    dependencies=["database", "redis"],
                    labels={"tier": "backend", "component": "user"}
                ),
                # 订单服务
                ServiceConfig(
                    name="order-service",
                    version="1.2.0",
                    replicas=3,
                    container=ContainerConfig(
                        image="order-service",
                        tag="1.2.0",
                        ports=[8002],
                        environment={
                            "ENV": "staging",
                            "USER_SERVICE_URL": "http://user-service:8001",
                            "PAYMENT_SERVICE_URL": "http://payment-service:8003"
                        },
                        resources={
                            "requests": {"cpu": "300m", "memory": "512Mi"},
                            "limits": {"cpu": "1500m", "memory": "2Gi"}
                        }
                    ),
                    dependencies=["user-service", "payment-service"],
                    labels={"tier": "backend", "component": "order"}
                ),
                # 支付服务
                ServiceConfig(
                    name="payment-service",
                    version="2.0.0",
                    replicas=2,
                    container=ContainerConfig(
                        image="payment-service",
                        tag="2.0.0",
                        ports=[8003],
                        environment={
                            "ENV": "staging",
                            "PAYMENT_GATEWAY_URL": "https://api.payment.com",
                            "ENCRYPTION_KEY": "staging-key"
                        },
                        resources={
                            "requests": {"cpu": "250m", "memory": "512Mi"},
                            "limits": {"cpu": "1000m", "memory": "1Gi"}
                        }
                    ),
                    labels={"tier": "backend", "component": "payment"}
                )
            ],
            namespace="staging",
            timeout=900
        )
        configs.append(microservice_chain_config)
        
        return configs
    
    def demo_dockerfile_generation(self):
        """演示Dockerfile生成"""
        print("\n" + "="*60)
        print("🐳 Dockerfile生成演示")
        print("="*60)
        
        service_names = ["api-gateway", "user-service", "order-service"]
        
        for service_name in service_names:
            print(f"\n📝 {service_name} Dockerfile:")
            dockerfile_content = self.deployment_manager.create_dockerfile(service_name)
            
            # 显示前20行
            lines = dockerfile_content.split('\n')[:20]
            for i, line in enumerate(lines, 1):
                print(f"   {i:2d}: {line}")
            
            if len(dockerfile_content.split('\n')) > 20:
                print("   ... (更多内容)")
    
    def demo_kubernetes_yaml_generation(self):
        """演示Kubernetes YAML生成"""
        print("\n" + "="*60)
        print("☸️ Kubernetes YAML生成演示")
        print("="*60)
        
        # 使用第一个服务配置作为示例
        service_config = self.demo_configs[0].services[0]
        
        print(f"\n📋 {service_config.name} Deployment YAML:")
        deployment_yaml = self.deployment_manager.k8s_deployer.generate_deployment_yaml(service_config)
        
        # 显示YAML内容
        lines = deployment_yaml.split('\n')[:30]
        for i, line in enumerate(lines, 1):
            print(f"   {i:2d}: {line}")
        
        if len(deployment_yaml.split('\n')) > 30:
            print("   ... (更多内容)")
        
        print(f"\n🌐 {service_config.name} Service YAML:")
        service_yaml = self.deployment_manager.k8s_deployer.generate_service_yaml(service_config)
        
        # 显示YAML内容
        lines = service_yaml.split('\n')[:20]
        for i, line in enumerate(lines, 1):
            print(f"   {i:2d}: {line}")
    
    def demo_deployment_strategies(self):
        """演示部署策略"""
        print("\n" + "="*60)
        print("🚀 部署策略演示")
        print("="*60)
        
        strategies = {
            DeploymentStrategy.BLUE_GREEN: {
                "描述": "蓝绿部署 - 两套环境切换",
                "优点": ["零停机时间", "快速回滚", "风险低"],
                "缺点": ["资源消耗大", "成本高", "数据同步复杂"],
                "适用场景": "生产环境、关键业务系统"
            },
            DeploymentStrategy.ROLLING: {
                "描述": "滚动部署 - 逐步替换实例",
                "优点": ["资源利用率高", "渐进式更新", "可控风险"],
                "缺点": ["部署时间长", "版本混合", "回滚复杂"],
                "适用场景": "大多数应用、微服务架构"
            },
            DeploymentStrategy.CANARY: {
                "描述": "金丝雀部署 - 小流量验证",
                "优点": ["风险可控", "渐进式验证", "快速发现问题"],
                "缺点": ["复杂度高", "监控要求高", "流量分配复杂"],
                "适用场景": "高风险更新、新功能验证"
            },
            DeploymentStrategy.RECREATE: {
                "描述": "重建部署 - 停止后重新创建",
                "优点": ["简单直接", "资源占用少", "状态清理彻底"],
                "缺点": ["有停机时间", "用户体验差", "不适合生产"],
                "适用场景": "开发环境、测试环境"
            },
            DeploymentStrategy.A_B_TESTING: {
                "描述": "A/B测试部署 - 并行版本对比",
                "优点": ["数据驱动决策", "用户体验对比", "风险分散"],
                "缺点": ["复杂度极高", "数据分析要求高", "成本高"],
                "适用场景": "产品功能验证、用户体验优化"
            }
        }
        
        for strategy, info in strategies.items():
            print(f"\n🚀 {strategy.value.upper().replace('_', ' ')}:")
            print(f"   📝 {info['描述']}")
            print(f"   ✅ 优点: {', '.join(info['优点'])}")
            print(f"   ❌ 缺点: {', '.join(info['缺点'])}")
            print(f"   🎯 适用场景: {info['适用场景']}")
    
    def demo_container_orchestration(self):
        """演示容器编排"""
        print("\n" + "="*60)
        print("🎼 容器编排演示")
        print("="*60)
        
        platforms = {
            OrchestrationPlatform.KUBERNETES: {
                "描述": "Kubernetes - 企业级容器编排平台",
                "特性": ["自动扩缩容", "服务发现", "负载均衡", "滚动更新"],
                "优点": ["功能强大", "生态丰富", "社区活跃"],
                "缺点": ["学习曲线陡峭", "复杂度高"],
                "适用场景": "大规模生产环境"
            },
            OrchestrationPlatform.DOCKER_SWARM: {
                "描述": "Docker Swarm - Docker原生编排工具",
                "特性": ["简单易用", "与Docker集成", "内置负载均衡"],
                "优点": ["学习成本低", "配置简单", "轻量级"],
                "缺点": ["功能有限", "生态较小"],
                "适用场景": "中小规模应用"
            },
            OrchestrationPlatform.NOMAD: {
                "描述": "HashiCorp Nomad - 简单灵活的编排器",
                "特性": ["多工作负载", "简单配置", "高性能"],
                "优点": ["配置简单", "性能优秀", "多平台支持"],
                "缺点": ["生态较小", "功能相对简单"],
                "适用场景": "混合工作负载"
            },
            OrchestrationPlatform.ECS: {
                "描述": "AWS ECS - 亚马逊容器服务",
                "特性": ["AWS集成", "Fargate支持", "自动扩缩容"],
                "优点": ["AWS生态", "托管服务", "无需管理节点"],
                "缺点": ["供应商锁定", "仅限AWS"],
                "适用场景": "AWS云环境"
            },
            OrchestrationPlatform.CLOUD_RUN: {
                "描述": "Google Cloud Run - 无服务器容器平台",
                "特性": ["按需付费", "自动扩缩容", "HTTP触发"],
                "优点": ["完全托管", "按使用付费", "快速部署"],
                "缺点": ["供应商锁定", "功能限制"],
                "适用场景": "HTTP服务、事件驱动应用"
            }
        }
        
        for platform, info in platforms.items():
            print(f"\n🎼 {platform.value.upper().replace('_', ' ')}:")
            print(f"   📝 {info['描述']}")
            print(f"   🔧 特性: {', '.join(info['特性'])}")
            print(f"   ✅ 优点: {', '.join(info['优点'])}")
            print(f"   ❌ 缺点: {', '.join(info['缺点'])}")
            print(f"   🎯 适用场景: {info['适用场景']}")
    
    def demo_environment_management(self):
        """演示环境管理"""
        print("\n" + "="*60)
        print("🌍 环境管理演示")
        print("="*60)
        
        environments = {
            EnvironmentType.DEVELOPMENT: {
                "描述": "开发环境 - 开发人员日常开发",
                "特点": ["快速迭代", "调试友好", "资源较少"],
                "配置": {"replicas": 1, "resources": "minimal", "monitoring": "basic"},
                "部署策略": "recreate"
            },
            EnvironmentType.TESTING: {
                "描述": "测试环境 - 功能和集成测试",
                "特点": ["稳定性要求", "测试数据", "自动化测试"],
                "配置": {"replicas": 2, "resources": "moderate", "monitoring": "detailed"},
                "部署策略": "rolling"
            },
            EnvironmentType.STAGING: {
                "描述": "预发布环境 - 生产前验证",
                "特点": ["生产级配置", "性能测试", "用户验收"],
                "配置": {"replicas": 3, "resources": "production-like", "monitoring": "full"},
                "部署策略": "blue_green"
            },
            EnvironmentType.PRODUCTION: {
                "描述": "生产环境 - 用户实际使用",
                "特点": ["高可用性", "性能要求", "安全性"],
                "配置": {"replicas": 5, "resources": "optimized", "monitoring": "comprehensive"},
                "部署策略": "canary"
            },
            EnvironmentType.DISASTER_RECOVERY: {
                "描述": "灾备环境 - 灾难恢复",
                "特点": ["数据同步", "快速切换", "成本控制"],
                "配置": {"replicas": 3, "resources": "standby", "monitoring": "critical"},
                "部署策略": "blue_green"
            }
        }
        
        for env_type, info in environments.items():
            print(f"\n🌍 {env_type.value.upper().replace('_', ' ')}:")
            print(f"   📝 {info['描述']}")
            print(f"   🔧 特点: {', '.join(info['特点'])}")
            print(f"   ⚙️ 配置: {info['配置']}")
            print(f"   🚀 部署策略: {info['部署策略']}")
    
    def demo_deployment_simulation(self):
        """演示部署模拟"""
        print("\n" + "="*60)
        print("🎭 部署模拟演示")
        print("="*60)
        
        # 选择一个配置进行模拟部署
        config = self.demo_configs[0]  # 单服务部署
        
        print(f"\n🚀 模拟部署: {config.name}")
        print(f"   📍 环境: {config.environment.value}")
        print(f"   🎯 策略: {config.strategy.value}")
        print(f"   📦 服务数: {len(config.services)}")
        print(f"   🏷️ 命名空间: {config.namespace}")
        
        print("\n📋 服务详情:")
        for service in config.services:
            print(f"   🔹 {service.name} v{service.version}")
            print(f"      📊 副本数: {service.replicas}")
            print(f"      🐳 镜像: {service.container.image}:{service.container.tag}")
            print(f"      🔌 端口: {', '.join(map(str, service.container.ports))}")
            print(f"      🏷️ 标签: {service.labels}")
            if service.dependencies:
                print(f"      🔗 依赖: {', '.join(service.dependencies)}")
        
        print("\n🔄 执行模拟部署...")
        
        # 模拟部署过程
        result = self.deployment_manager.deploy(config)
        
        print(f"\n📊 部署结果:")
        print(f"   🆔 部署ID: {result.deployment_id}")
        print(f"   📊 状态: {result.status.value}")
        print(f"   ⏰ 开始时间: {result.start_time.strftime('%Y-%m-%d %H:%M:%S')}")
        if result.end_time:
            duration = (result.end_time - result.start_time).total_seconds()
            print(f"   ⏱️ 持续时间: {duration:.1f}秒")
        print(f"   💬 消息: {result.message}")
        
        if result.logs:
            print(f"\n📝 部署日志:")
            for i, log in enumerate(result.logs, 1):
                print(f"   {i:2d}. {log}")
    
    def demo_deployment_monitoring(self):
        """演示部署监控"""
        print("\n" + "="*60)
        print("📊 部署监控演示")
        print("="*60)
        
        # 获取所有部署历史
        deployments = self.deployment_manager.list_deployments()
        
        if not deployments:
            print("\n❌ 暂无部署历史")
            return
        
        print(f"\n📈 部署统计:")
        total_deployments = len(deployments)
        successful_deployments = len([d for d in deployments if d.status == DeploymentStatus.SUCCESS])
        failed_deployments = len([d for d in deployments if d.status == DeploymentStatus.FAILED])
        
        print(f"   📊 总部署数: {total_deployments}")
        print(f"   ✅ 成功: {successful_deployments} ({successful_deployments/total_deployments*100:.1f}%)")
        print(f"   ❌ 失败: {failed_deployments} ({failed_deployments/total_deployments*100:.1f}%)")
        
        print(f"\n📋 部署历史:")
        for deployment in deployments[-5:]:  # 显示最近5次部署
            status_icon = {
                DeploymentStatus.SUCCESS: "✅",
                DeploymentStatus.FAILED: "❌",
                DeploymentStatus.IN_PROGRESS: "🔄",
                DeploymentStatus.PENDING: "⏳",
                DeploymentStatus.ROLLED_BACK: "🔙",
                DeploymentStatus.CANCELLED: "🚫"
            }.get(deployment.status, "❓")
            
            print(f"   {status_icon} {deployment.deployment_id}")
            print(f"      📊 状态: {deployment.status.value}")
            print(f"      ⏰ 时间: {deployment.start_time.strftime('%Y-%m-%d %H:%M:%S')}")
            if deployment.end_time:
                duration = (deployment.end_time - deployment.start_time).total_seconds()
                print(f"      ⏱️ 持续: {duration:.1f}秒")
            print(f"      💬 消息: {deployment.message}")
    
    async def run_comprehensive_demo(self):
        """运行完整演示"""
        print("🚀 链式服务部署完整演示")
        print("="*80)
        
        try:
            # 1. Dockerfile生成演示
            self.demo_dockerfile_generation()
            
            # 2. Kubernetes YAML生成演示
            self.demo_kubernetes_yaml_generation()
            
            # 3. 部署策略演示
            self.demo_deployment_strategies()
            
            # 4. 容器编排演示
            self.demo_container_orchestration()
            
            # 5. 环境管理演示
            self.demo_environment_management()
            
            # 6. 部署模拟演示
            self.demo_deployment_simulation()
            
            # 7. 部署监控演示
            self.demo_deployment_monitoring()
            
            print("\n" + "="*80)
            print("🎉 链式服务部署演示完成!")
            print("="*80)
            
            print("\n📚 部署最佳实践:")
            best_practices = [
                "基础设施即代码 - 使用声明式配置管理基础设施",
                "容器化优先 - 所有服务都应该容器化部署",
                "自动化部署 - 建立完整的CI/CD流水线",
                "环境一致性 - 开发、测试、生产环境保持一致",
                "渐进式部署 - 使用蓝绿、金丝雀等策略降低风险",
                "监控可观测 - 全面的日志、指标和链路追踪",
                "快速回滚 - 具备快速回滚到稳定版本的能力",
                "安全扫描 - 镜像和配置的安全漏洞扫描",
                "资源管理 - 合理设置资源请求和限制",
                "健康检查 - 配置适当的健康检查和就绪检查"
            ]
            
            for i, practice in enumerate(best_practices, 1):
                print(f"   {i:2d}. {practice}")
                
        except Exception as e:
            print(f"\n❌ 演示过程中发生错误: {str(e)}")
            import traceback
            traceback.print_exc()


def interactive_demo():
    """交互式演示函数"""
    print("🚀 链式服务部署交互式演示")
    print("="*60)
    
    demo = ChainDeploymentDemo()
    
    while True:
        print("\n📋 可用演示选项:")
        print("1. Dockerfile生成演示")
        print("2. Kubernetes YAML生成演示")
        print("3. 部署策略演示")
        print("4. 容器编排演示")
        print("5. 环境管理演示")
        print("6. 部署模拟演示")
        print("7. 部署监控演示")
        print("8. 运行完整演示")
        print("0. 退出")
        
        try:
            choice = input("\n请选择演示选项 (0-8): ").strip()
            
            if choice == "0":
                print("\n👋 感谢使用链式服务部署演示!")
                break
            elif choice == "1":
                demo.demo_dockerfile_generation()
            elif choice == "2":
                demo.demo_kubernetes_yaml_generation()
            elif choice == "3":
                demo.demo_deployment_strategies()
            elif choice == "4":
                demo.demo_container_orchestration()
            elif choice == "5":
                demo.demo_environment_management()
            elif choice == "6":
                demo.demo_deployment_simulation()
            elif choice == "7":
                demo.demo_deployment_monitoring()
            elif choice == "8":
                asyncio.run(demo.run_comprehensive_demo())
            else:
                print("\n❌ 无效选择，请重新输入")
                
        except KeyboardInterrupt:
            print("\n\n👋 演示已中断")
            break
        except Exception as e:
            print(f"\n❌ 发生错误: {str(e)}")


if __name__ == "__main__":
    # 设置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 运行交互式演示
    interactive_demo()