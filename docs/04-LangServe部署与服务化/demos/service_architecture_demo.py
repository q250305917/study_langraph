#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
服务架构设计演示

本模块演示LangServe的微服务架构设计、服务发现、负载均衡和容错机制。
包括微服务模式、通信协议、数据一致性和服务治理等功能。

主要功能:
- 微服务架构设计
- 服务发现和注册
- 负载均衡策略
- 容错和熔断机制
- 服务间通信
- 配置管理

作者: LangChain教程团队
日期: 2024年1月
"""

import asyncio
import json
import logging
import random
import time
import uuid
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, Any, Optional, List, Union, Callable
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
import threading
from concurrent.futures import ThreadPoolExecutor

# 设置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ServicePattern(Enum):
    """服务模式枚举"""
    MONOLITH = "monolith"              # 单体架构
    MICROSERVICE = "microservice"      # 微服务架构
    SERVERLESS = "serverless"          # 无服务器架构
    HYBRID = "hybrid"                  # 混合架构


class CommunicationPattern(Enum):
    """通信模式枚举"""
    SYNCHRONOUS = "synchronous"        # 同步通信
    ASYNCHRONOUS = "asynchronous"      # 异步通信
    EVENT_DRIVEN = "event_driven"      # 事件驱动
    MESSAGE_QUEUE = "message_queue"    # 消息队列


class DataConsistency(Enum):
    """数据一致性枚举"""
    STRONG = "strong"                  # 强一致性
    EVENTUAL = "eventual"              # 最终一致性
    WEAK = "weak"                      # 弱一致性
    CAUSAL = "causal"                  # 因果一致性


class LoadBalanceStrategy(Enum):
    """负载均衡策略枚举"""
    ROUND_ROBIN = "round_robin"        # 轮询
    WEIGHTED_ROUND_ROBIN = "weighted_round_robin"  # 加权轮询
    LEAST_CONNECTIONS = "least_connections"  # 最少连接
    RANDOM = "random"                  # 随机
    HASH = "hash"                      # 哈希
    HEALTH_BASED = "health_based"      # 基于健康状态


class ServiceStatus(Enum):
    """服务状态枚举"""
    HEALTHY = "healthy"                # 健康
    UNHEALTHY = "unhealthy"            # 不健康
    STARTING = "starting"              # 启动中
    STOPPING = "stopping"              # 停止中
    MAINTENANCE = "maintenance"        # 维护中


@dataclass
class ServiceDependency:
    """服务依赖数据类"""
    service_name: str                  # 服务名称
    version: str                       # 版本
    required: bool                     # 是否必需
    timeout: int                       # 超时时间
    retry_count: int                   # 重试次数
    fallback_enabled: bool = True      # 是否启用降级


@dataclass
class ServiceContract:
    """服务契约数据类"""
    service_name: str                  # 服务名称
    version: str                       # 版本
    endpoints: List[str]               # 端点列表
    input_schema: Dict[str, Any]       # 输入模式
    output_schema: Dict[str, Any]      # 输出模式
    sla: Dict[str, Any]               # 服务级别协议
    dependencies: List[ServiceDependency] = field(default_factory=list)


@dataclass
class ServiceInstance:
    """服务实例数据类"""
    instance_id: str                   # 实例ID
    service_name: str                  # 服务名称
    host: str                          # 主机地址
    port: int                          # 端口
    version: str                       # 版本
    status: ServiceStatus              # 状态
    health_score: float = 1.0          # 健康分数
    load: float = 0.0                  # 负载
    last_heartbeat: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CircuitBreakerConfig:
    """熔断器配置"""
    failure_threshold: int = 5         # 失败阈值
    timeout: int = 60                  # 超时时间(秒)
    recovery_timeout: int = 30         # 恢复超时时间(秒)
    half_open_max_calls: int = 3       # 半开状态最大调用数


class CircuitBreakerState(Enum):
    """熔断器状态枚举"""
    CLOSED = "closed"                  # 关闭状态
    OPEN = "open"                      # 开启状态
    HALF_OPEN = "half_open"            # 半开状态


class ServiceRegistry(ABC):
    """服务注册中心抽象基类"""
    
    @abstractmethod
    async def register_service(self, instance: ServiceInstance) -> bool:
        """注册服务实例"""
        pass
    
    @abstractmethod
    async def deregister_service(self, instance_id: str) -> bool:
        """注销服务实例"""
        pass
    
    @abstractmethod
    async def discover_services(self, service_name: str) -> List[ServiceInstance]:
        """发现服务实例"""
        pass
    
    @abstractmethod
    async def health_check(self, instance_id: str) -> bool:
        """健康检查"""
        pass


class InMemoryServiceRegistry(ServiceRegistry):
    """内存服务注册中心实现"""
    
    def __init__(self):
        """初始化服务注册中心"""
        self.services: Dict[str, List[ServiceInstance]] = {}
        self.instances: Dict[str, ServiceInstance] = {}
        self.lock = threading.RLock()
    
    async def register_service(self, instance: ServiceInstance) -> bool:
        """注册服务实例"""
        try:
            with self.lock:
                service_name = instance.service_name
                
                if service_name not in self.services:
                    self.services[service_name] = []
                
                # 检查是否已存在相同实例
                existing_instances = [
                    inst for inst in self.services[service_name]
                    if inst.instance_id == instance.instance_id
                ]
                
                if existing_instances:
                    # 更新现有实例
                    for i, inst in enumerate(self.services[service_name]):
                        if inst.instance_id == instance.instance_id:
                            self.services[service_name][i] = instance
                            break
                else:
                    # 添加新实例
                    self.services[service_name].append(instance)
                
                self.instances[instance.instance_id] = instance
                
                logger.info(f"服务实例已注册: {instance.service_name}#{instance.instance_id}")
                return True
                
        except Exception as e:
            logger.error(f"注册服务实例失败: {str(e)}")
            return False
    
    async def deregister_service(self, instance_id: str) -> bool:
        """注销服务实例"""
        try:
            with self.lock:
                if instance_id not in self.instances:
                    return False
                
                instance = self.instances[instance_id]
                service_name = instance.service_name
                
                # 从服务列表中移除
                if service_name in self.services:
                    self.services[service_name] = [
                        inst for inst in self.services[service_name]
                        if inst.instance_id != instance_id
                    ]
                    
                    # 如果服务没有实例了，移除服务
                    if not self.services[service_name]:
                        del self.services[service_name]
                
                # 从实例字典中移除
                del self.instances[instance_id]
                
                logger.info(f"服务实例已注销: {service_name}#{instance_id}")
                return True
                
        except Exception as e:
            logger.error(f"注销服务实例失败: {str(e)}")
            return False
    
    async def discover_services(self, service_name: str) -> List[ServiceInstance]:
        """发现服务实例"""
        with self.lock:
            return self.services.get(service_name, []).copy()
    
    async def health_check(self, instance_id: str) -> bool:
        """健康检查"""
        with self.lock:
            if instance_id in self.instances:
                instance = self.instances[instance_id]
                # 简单的心跳检查
                time_since_heartbeat = datetime.now() - instance.last_heartbeat
                return time_since_heartbeat.total_seconds() < 30
            return False
    
    def get_all_services(self) -> Dict[str, List[ServiceInstance]]:
        """获取所有服务"""
        with self.lock:
            return {k: v.copy() for k, v in self.services.items()}
    
    def update_heartbeat(self, instance_id: str):
        """更新心跳"""
        with self.lock:
            if instance_id in self.instances:
                self.instances[instance_id].last_heartbeat = datetime.now()


class LoadBalancer:
    """负载均衡器类"""
    
    def __init__(self, strategy: LoadBalanceStrategy = LoadBalanceStrategy.ROUND_ROBIN):
        """初始化负载均衡器"""
        self.strategy = strategy
        self.round_robin_index = {}
        self.connection_counts = {}
    
    def select_instance(self, instances: List[ServiceInstance]) -> Optional[ServiceInstance]:
        """选择服务实例"""
        if not instances:
            return None
        
        # 过滤健康的实例
        healthy_instances = [
            inst for inst in instances 
            if inst.status == ServiceStatus.HEALTHY
        ]
        
        if not healthy_instances:
            return None
        
        if self.strategy == LoadBalanceStrategy.ROUND_ROBIN:
            return self._round_robin_select(healthy_instances)
        elif self.strategy == LoadBalanceStrategy.WEIGHTED_ROUND_ROBIN:
            return self._weighted_round_robin_select(healthy_instances)
        elif self.strategy == LoadBalanceStrategy.LEAST_CONNECTIONS:
            return self._least_connections_select(healthy_instances)
        elif self.strategy == LoadBalanceStrategy.RANDOM:
            return self._random_select(healthy_instances)
        elif self.strategy == LoadBalanceStrategy.HASH:
            return self._hash_select(healthy_instances)
        elif self.strategy == LoadBalanceStrategy.HEALTH_BASED:
            return self._health_based_select(healthy_instances)
        else:
            return healthy_instances[0]
    
    def _round_robin_select(self, instances: List[ServiceInstance]) -> ServiceInstance:
        """轮询选择"""
        service_name = instances[0].service_name
        
        if service_name not in self.round_robin_index:
            self.round_robin_index[service_name] = 0
        
        index = self.round_robin_index[service_name]
        selected = instances[index % len(instances)]
        
        self.round_robin_index[service_name] = (index + 1) % len(instances)
        
        return selected
    
    def _weighted_round_robin_select(self, instances: List[ServiceInstance]) -> ServiceInstance:
        """加权轮询选择"""
        # 基于健康分数进行加权
        weights = [inst.health_score for inst in instances]
        total_weight = sum(weights)
        
        if total_weight == 0:
            return instances[0]
        
        random_weight = random.uniform(0, total_weight)
        current_weight = 0
        
        for i, weight in enumerate(weights):
            current_weight += weight
            if random_weight <= current_weight:
                return instances[i]
        
        return instances[-1]
    
    def _least_connections_select(self, instances: List[ServiceInstance]) -> ServiceInstance:
        """最少连接选择"""
        min_connections = float('inf')
        selected = instances[0]
        
        for instance in instances:
            connections = self.connection_counts.get(instance.instance_id, 0)
            if connections < min_connections:
                min_connections = connections
                selected = instance
        
        return selected
    
    def _random_select(self, instances: List[ServiceInstance]) -> ServiceInstance:
        """随机选择"""
        return random.choice(instances)
    
    def _hash_select(self, instances: List[ServiceInstance]) -> ServiceInstance:
        """哈希选择"""
        # 基于当前时间的哈希
        hash_value = hash(str(time.time()))
        index = hash_value % len(instances)
        return instances[index]
    
    def _health_based_select(self, instances: List[ServiceInstance]) -> ServiceInstance:
        """基于健康状态选择"""
        # 选择健康分数最高的实例
        return max(instances, key=lambda inst: inst.health_score)
    
    def increment_connection(self, instance_id: str):
        """增加连接计数"""
        self.connection_counts[instance_id] = self.connection_counts.get(instance_id, 0) + 1
    
    def decrement_connection(self, instance_id: str):
        """减少连接计数"""
        if instance_id in self.connection_counts:
            self.connection_counts[instance_id] = max(0, self.connection_counts[instance_id] - 1)


class CircuitBreaker:
    """熔断器类"""
    
    def __init__(self, config: CircuitBreakerConfig):
        """初始化熔断器"""
        self.config = config
        self.state = CircuitBreakerState.CLOSED
        self.failure_count = 0
        self.last_failure_time = None
        self.half_open_calls = 0
        self.lock = threading.RLock()
    
    def can_execute(self) -> bool:
        """检查是否可以执行"""
        with self.lock:
            if self.state == CircuitBreakerState.CLOSED:
                return True
            elif self.state == CircuitBreakerState.OPEN:
                # 检查是否可以转换到半开状态
                if self.last_failure_time:
                    time_since_failure = time.time() - self.last_failure_time
                    if time_since_failure >= self.config.recovery_timeout:
                        self.state = CircuitBreakerState.HALF_OPEN
                        self.half_open_calls = 0
                        logger.info("熔断器转换到半开状态")
                        return True
                return False
            elif self.state == CircuitBreakerState.HALF_OPEN:
                return self.half_open_calls < self.config.half_open_max_calls
            
            return False
    
    def record_success(self):
        """记录成功调用"""
        with self.lock:
            if self.state == CircuitBreakerState.HALF_OPEN:
                self.half_open_calls += 1
                if self.half_open_calls >= self.config.half_open_max_calls:
                    self.state = CircuitBreakerState.CLOSED
                    self.failure_count = 0
                    logger.info("熔断器转换到关闭状态")
            elif self.state == CircuitBreakerState.CLOSED:
                self.failure_count = 0
    
    def record_failure(self):
        """记录失败调用"""
        with self.lock:
            self.failure_count += 1
            self.last_failure_time = time.time()
            
            if self.state == CircuitBreakerState.CLOSED:
                if self.failure_count >= self.config.failure_threshold:
                    self.state = CircuitBreakerState.OPEN
                    logger.warning(f"熔断器开启，失败次数: {self.failure_count}")
            elif self.state == CircuitBreakerState.HALF_OPEN:
                self.state = CircuitBreakerState.OPEN
                logger.warning("熔断器从半开状态转换到开启状态")
    
    def get_state(self) -> CircuitBreakerState:
        """获取当前状态"""
        return self.state


class ServiceMesh:
    """服务网格类"""
    
    def __init__(self, registry: ServiceRegistry):
        """初始化服务网格"""
        self.registry = registry
        self.load_balancer = LoadBalancer()
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        self.service_contracts: Dict[str, ServiceContract] = {}
        self.executor = ThreadPoolExecutor(max_workers=10)
    
    def register_contract(self, contract: ServiceContract):
        """注册服务契约"""
        self.service_contracts[contract.service_name] = contract
        logger.info(f"服务契约已注册: {contract.service_name}")
    
    def get_circuit_breaker(self, service_name: str) -> CircuitBreaker:
        """获取熔断器"""
        if service_name not in self.circuit_breakers:
            config = CircuitBreakerConfig()
            self.circuit_breakers[service_name] = CircuitBreaker(config)
        return self.circuit_breakers[service_name]
    
    async def call_service(self, service_name: str, method: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """调用服务"""
        # 服务发现
        instances = await self.registry.discover_services(service_name)
        if not instances:
            raise Exception(f"未找到服务实例: {service_name}")
        
        # 负载均衡
        selected_instance = self.load_balancer.select_instance(instances)
        if not selected_instance:
            raise Exception(f"没有可用的服务实例: {service_name}")
        
        # 熔断检查
        circuit_breaker = self.get_circuit_breaker(service_name)
        if not circuit_breaker.can_execute():
            raise Exception(f"服务熔断中: {service_name}")
        
        try:
            # 模拟服务调用
            result = await self._simulate_service_call(selected_instance, method, data)
            
            # 记录成功
            circuit_breaker.record_success()
            
            return result
            
        except Exception as e:
            # 记录失败
            circuit_breaker.record_failure()
            raise e
    
    async def _simulate_service_call(self, instance: ServiceInstance, method: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """模拟服务调用"""
        # 模拟网络延迟
        await asyncio.sleep(random.uniform(0.01, 0.1))
        
        # 模拟随机失败
        if random.random() < 0.1:  # 10% 失败率
            raise Exception(f"服务调用失败: {instance.service_name}#{instance.instance_id}")
        
        return {
            "instance_id": instance.instance_id,
            "service_name": instance.service_name,
            "method": method,
            "result": f"处理结果来自 {instance.service_name}#{instance.instance_id}",
            "timestamp": datetime.now().isoformat(),
            "data": data
        }
    
    def get_service_topology(self) -> Dict[str, Any]:
        """获取服务拓扑"""
        all_services = self.registry.get_all_services() if hasattr(self.registry, 'get_all_services') else {}
        
        topology = {
            "services": {},
            "dependencies": {},
            "circuit_breakers": {}
        }
        
        # 服务信息
        for service_name, instances in all_services.items():
            topology["services"][service_name] = {
                "instance_count": len(instances),
                "healthy_instances": len([inst for inst in instances if inst.status == ServiceStatus.HEALTHY]),
                "instances": [
                    {
                        "instance_id": inst.instance_id,
                        "host": inst.host,
                        "port": inst.port,
                        "status": inst.status.value,
                        "health_score": inst.health_score,
                        "load": inst.load
                    }
                    for inst in instances
                ]
            }
        
        # 依赖关系
        for service_name, contract in self.service_contracts.items():
            topology["dependencies"][service_name] = [
                {
                    "service": dep.service_name,
                    "version": dep.version,
                    "required": dep.required,
                    "timeout": dep.timeout
                }
                for dep in contract.dependencies
            ]
        
        # 熔断器状态
        for service_name, circuit_breaker in self.circuit_breakers.items():
            topology["circuit_breakers"][service_name] = {
                "state": circuit_breaker.get_state().value,
                "failure_count": circuit_breaker.failure_count
            }
        
        return topology


class ConfigurationManager:
    """配置管理器类"""
    
    def __init__(self):
        """初始化配置管理器"""
        self.configs: Dict[str, Dict[str, Any]] = {}
        self.watchers: Dict[str, List[Callable]] = {}
        self.lock = threading.RLock()
    
    def set_config(self, service_name: str, config: Dict[str, Any]):
        """设置配置"""
        with self.lock:
            old_config = self.configs.get(service_name, {})
            self.configs[service_name] = config
            
            # 通知观察者
            if service_name in self.watchers:
                for watcher in self.watchers[service_name]:
                    try:
                        watcher(service_name, old_config, config)
                    except Exception as e:
                        logger.error(f"配置变更通知失败: {str(e)}")
    
    def get_config(self, service_name: str, key: str = None) -> Any:
        """获取配置"""
        with self.lock:
            config = self.configs.get(service_name, {})
            if key:
                return config.get(key)
            return config
    
    def watch_config(self, service_name: str, callback: Callable):
        """监听配置变更"""
        with self.lock:
            if service_name not in self.watchers:
                self.watchers[service_name] = []
            self.watchers[service_name].append(callback)
    
    def get_all_configs(self) -> Dict[str, Dict[str, Any]]:
        """获取所有配置"""
        with self.lock:
            return self.configs.copy()


class ServiceArchitectureDemo:
    """服务架构设计演示类"""
    
    def __init__(self):
        """初始化演示"""
        self.registry = InMemoryServiceRegistry()
        self.service_mesh = ServiceMesh(self.registry)
        self.config_manager = ConfigurationManager()
        self.demo_services = self._create_demo_services()
        self.demo_contracts = self._create_demo_contracts()
    
    def _create_demo_services(self) -> List[ServiceInstance]:
        """创建演示服务"""
        services = []
        
        # 用户服务实例
        for i in range(3):
            services.append(ServiceInstance(
                instance_id=f"user-service-{i+1}",
                service_name="user-service",
                host=f"192.168.1.{10+i}",
                port=8000 + i,
                version="1.0.0",
                status=ServiceStatus.HEALTHY,
                health_score=random.uniform(0.8, 1.0),
                load=random.uniform(0.1, 0.5)
            ))
        
        # 订单服务实例
        for i in range(2):
            services.append(ServiceInstance(
                instance_id=f"order-service-{i+1}",
                service_name="order-service",
                host=f"192.168.1.{20+i}",
                port=8010 + i,
                version="1.1.0",
                status=ServiceStatus.HEALTHY,
                health_score=random.uniform(0.7, 0.9),
                load=random.uniform(0.2, 0.6)
            ))
        
        # 支付服务实例
        services.append(ServiceInstance(
            instance_id="payment-service-1",
            service_name="payment-service",
            host="192.168.1.30",
            port=8020,
            version="2.0.0",
            status=ServiceStatus.HEALTHY,
            health_score=0.95,
            load=0.3
        ))
        
        # 通知服务实例
        services.append(ServiceInstance(
            instance_id="notification-service-1",
            service_name="notification-service",
            host="192.168.1.40",
            port=8030,
            version="1.0.0",
            status=ServiceStatus.HEALTHY,
            health_score=0.85,
            load=0.4
        ))
        
        return services
    
    def _create_demo_contracts(self) -> List[ServiceContract]:
        """创建演示契约"""
        contracts = []
        
        # 用户服务契约
        user_contract = ServiceContract(
            service_name="user-service",
            version="1.0.0",
            endpoints=["/users", "/users/{id}", "/users/auth"],
            input_schema={
                "type": "object",
                "properties": {
                    "username": {"type": "string"},
                    "email": {"type": "string"}
                }
            },
            output_schema={
                "type": "object",
                "properties": {
                    "user_id": {"type": "string"},
                    "username": {"type": "string"},
                    "email": {"type": "string"}
                }
            },
            sla={
                "availability": 0.999,
                "response_time": 100,
                "throughput": 1000
            }
        )
        contracts.append(user_contract)
        
        # 订单服务契约
        order_contract = ServiceContract(
            service_name="order-service",
            version="1.1.0",
            endpoints=["/orders", "/orders/{id}", "/orders/status"],
            input_schema={
                "type": "object",
                "properties": {
                    "user_id": {"type": "string"},
                    "items": {"type": "array"},
                    "total": {"type": "number"}
                }
            },
            output_schema={
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"},
                    "status": {"type": "string"},
                    "total": {"type": "number"}
                }
            },
            sla={
                "availability": 0.995,
                "response_time": 200,
                "throughput": 500
            },
            dependencies=[
                ServiceDependency(
                    service_name="user-service",
                    version="1.0.0",
                    required=True,
                    timeout=5,
                    retry_count=3
                ),
                ServiceDependency(
                    service_name="payment-service",
                    version="2.0.0",
                    required=True,
                    timeout=10,
                    retry_count=2
                )
            ]
        )
        contracts.append(order_contract)
        
        return contracts
    
    async def demo_service_registration(self):
        """演示服务注册"""
        print("\n" + "="*60)
        print("📋 服务注册演示")
        print("="*60)
        
        print("\n🔄 注册服务实例...")
        
        for service in self.demo_services:
            success = await self.registry.register_service(service)
            status = "✅ 成功" if success else "❌ 失败"
            print(f"   {status} {service.service_name}#{service.instance_id} ({service.host}:{service.port})")
        
        print("\n📊 注册结果统计:")
        all_services = self.registry.get_all_services()
        for service_name, instances in all_services.items():
            print(f"   🔹 {service_name}: {len(instances)} 个实例")
            for instance in instances:
                print(f"      - {instance.instance_id} ({instance.status.value})")
    
    async def demo_service_discovery(self):
        """演示服务发现"""
        print("\n" + "="*60)
        print("🔍 服务发现演示")
        print("="*60)
        
        service_names = ["user-service", "order-service", "payment-service", "notification-service"]
        
        for service_name in service_names:
            print(f"\n🔎 发现服务: {service_name}")
            instances = await self.registry.discover_services(service_name)
            
            if instances:
                print(f"   📊 找到 {len(instances)} 个实例:")
                for instance in instances:
                    print(f"      🔹 {instance.instance_id}")
                    print(f"         📍 地址: {instance.host}:{instance.port}")
                    print(f"         📊 状态: {instance.status.value}")
                    print(f"         💚 健康分数: {instance.health_score:.2f}")
                    print(f"         📈 负载: {instance.load:.2f}")
            else:
                print(f"   ❌ 未找到实例")
    
    def demo_load_balancing(self):
        """演示负载均衡"""
        print("\n" + "="*60)
        print("⚖️ 负载均衡演示")
        print("="*60)
        
        # 获取用户服务实例
        user_instances = [inst for inst in self.demo_services if inst.service_name == "user-service"]
        
        strategies = [
            LoadBalanceStrategy.ROUND_ROBIN,
            LoadBalanceStrategy.WEIGHTED_ROUND_ROBIN,
            LoadBalanceStrategy.LEAST_CONNECTIONS,
            LoadBalanceStrategy.RANDOM,
            LoadBalanceStrategy.HEALTH_BASED
        ]
        
        for strategy in strategies:
            print(f"\n🔄 {strategy.value.replace('_', ' ').title()} 策略:")
            
            load_balancer = LoadBalancer(strategy)
            selection_count = {}
            
            # 模拟10次选择
            for _ in range(10):
                selected = load_balancer.select_instance(user_instances)
                if selected:
                    instance_id = selected.instance_id
                    selection_count[instance_id] = selection_count.get(instance_id, 0) + 1
            
            # 显示选择结果
            for instance_id, count in selection_count.items():
                percentage = (count / 10) * 100
                print(f"   🔹 {instance_id}: {count}/10 ({percentage:.1f}%)")
    
    def demo_circuit_breaker(self):
        """演示熔断器"""
        print("\n" + "="*60)
        print("🔌 熔断器演示")
        print("="*60)
        
        # 创建熔断器配置
        config = CircuitBreakerConfig(
            failure_threshold=3,
            timeout=60,
            recovery_timeout=5,
            half_open_max_calls=2
        )
        
        circuit_breaker = CircuitBreaker(config)
        
        print(f"\n⚙️ 熔断器配置:")
        print(f"   🔥 失败阈值: {config.failure_threshold}")
        print(f"   ⏰ 超时时间: {config.timeout}秒")
        print(f"   🔄 恢复超时: {config.recovery_timeout}秒")
        print(f"   🔀 半开最大调用: {config.half_open_max_calls}")
        
        print(f"\n🔄 模拟调用序列:")
        
        # 模拟调用序列
        call_results = [
            (True, "成功"),
            (True, "成功"),
            (False, "失败"),
            (False, "失败"),
            (False, "失败"),  # 触发熔断
            (True, "成功"),   # 熔断中，不执行
            (True, "成功"),   # 熔断中，不执行
        ]
        
        for i, (success, description) in enumerate(call_results, 1):
            can_execute = circuit_breaker.can_execute()
            
            if can_execute:
                if success:
                    circuit_breaker.record_success()
                    result = "✅ 执行成功"
                else:
                    circuit_breaker.record_failure()
                    result = "❌ 执行失败"
            else:
                result = "🚫 熔断中，拒绝执行"
            
            state = circuit_breaker.get_state().value
            print(f"   调用 {i}: {description} -> {result} (状态: {state})")
        
        print(f"\n💡 熔断器状态变化:")
        print(f"   🔒 关闭 -> 🔥 开启 -> 🔀 半开 -> 🔒 关闭")
    
    async def demo_service_mesh(self):
        """演示服务网格"""
        print("\n" + "="*60)
        print("🕸️ 服务网格演示")
        print("="*60)
        
        # 注册服务契约
        for contract in self.demo_contracts:
            self.service_mesh.register_contract(contract)
        
        print("\n📋 已注册的服务契约:")
        for contract in self.demo_contracts:
            print(f"   🔹 {contract.service_name} v{contract.version}")
            print(f"      📍 端点: {', '.join(contract.endpoints)}")
            print(f"      📊 SLA: 可用性 {contract.sla['availability']:.1%}, 响应时间 {contract.sla['response_time']}ms")
            if contract.dependencies:
                print(f"      🔗 依赖: {', '.join([dep.service_name for dep in contract.dependencies])}")
        
        print("\n🔄 模拟服务调用:")
        
        # 模拟多次服务调用
        for i in range(5):
            try:
                result = await self.service_mesh.call_service(
                    "user-service",
                    "get_user",
                    {"user_id": f"user_{i+1}"}
                )
                print(f"   ✅ 调用 {i+1}: {result['result']}")
                
            except Exception as e:
                print(f"   ❌ 调用 {i+1}: {str(e)}")
        
        # 显示服务拓扑
        print("\n🗺️ 服务拓扑:")
        topology = self.service_mesh.get_service_topology()
        
        for service_name, info in topology["services"].items():
            print(f"   🔹 {service_name}:")
            print(f"      📊 实例数: {info['instance_count']}")
            print(f"      💚 健康实例: {info['healthy_instances']}")
        
        for service_name, deps in topology["dependencies"].items():
            if deps:
                print(f"   🔗 {service_name} 依赖: {', '.join([dep['service'] for dep in deps])}")
    
    def demo_configuration_management(self):
        """演示配置管理"""
        print("\n" + "="*60)
        print("⚙️ 配置管理演示")
        print("="*60)
        
        # 设置服务配置
        configs = {
            "user-service": {
                "database_url": "postgresql://localhost:5432/users",
                "cache_ttl": 300,
                "max_connections": 100,
                "log_level": "INFO"
            },
            "order-service": {
                "database_url": "postgresql://localhost:5432/orders",
                "payment_timeout": 30,
                "max_retry": 3,
                "log_level": "DEBUG"
            }
        }
        
        print("\n📝 设置服务配置:")
        for service_name, config in configs.items():
            self.config_manager.set_config(service_name, config)
            print(f"   ✅ {service_name}: {len(config)} 个配置项")
        
        print("\n📖 读取配置:")
        for service_name in configs.keys():
            config = self.config_manager.get_config(service_name)
            print(f"   🔹 {service_name}:")
            for key, value in config.items():
                print(f"      {key}: {value}")
        
        # 配置变更监听
        print("\n👂 配置变更监听:")
        
        def config_change_handler(service_name, old_config, new_config):
            print(f"   🔔 {service_name} 配置已变更")
            for key in new_config:
                if key not in old_config or old_config[key] != new_config[key]:
                    old_value = old_config.get(key, "<未设置>")
                    new_value = new_config[key]
                    print(f"      {key}: {old_value} -> {new_value}")
        
        # 注册监听器
        self.config_manager.watch_config("user-service", config_change_handler)
        
        # 模拟配置变更
        print("\n🔄 模拟配置变更:")
        new_config = configs["user-service"].copy()
        new_config["log_level"] = "DEBUG"
        new_config["max_connections"] = 200
        
        self.config_manager.set_config("user-service", new_config)
    
    def demo_service_patterns(self):
        """演示服务模式"""
        print("\n" + "="*60)
        print("🏗️ 服务架构模式演示")
        print("="*60)
        
        patterns = {
            ServicePattern.MONOLITH: {
                "描述": "单体架构 - 所有功能在一个应用中",
                "优点": ["开发简单", "部署容易", "测试方便"],
                "缺点": ["扩展困难", "技术栈固定", "单点故障"],
                "适用场景": "小型应用、原型开发、团队较小"
            },
            ServicePattern.MICROSERVICE: {
                "描述": "微服务架构 - 功能拆分为独立服务",
                "优点": ["独立部署", "技术多样性", "故障隔离"],
                "缺点": ["复杂度高", "网络开销", "数据一致性"],
                "适用场景": "大型应用、多团队开发、高可用要求"
            },
            ServicePattern.SERVERLESS: {
                "描述": "无服务器架构 - 函数即服务",
                "优点": ["按需付费", "自动扩缩容", "无需运维"],
                "缺点": ["冷启动", "供应商锁定", "调试困难"],
                "适用场景": "事件驱动、间歇性负载、快速原型"
            },
            ServicePattern.HYBRID: {
                "描述": "混合架构 - 多种模式组合",
                "优点": ["灵活性高", "渐进式迁移", "成本优化"],
                "缺点": ["管理复杂", "技能要求高", "架构复杂"],
                "适用场景": "大型企业、遗留系统迁移、多样化需求"
            }
        }
        
        for pattern, info in patterns.items():
            print(f"\n🏗️ {pattern.value.upper()}:")
            print(f"   📝 {info['描述']}")
            print(f"   ✅ 优点: {', '.join(info['优点'])}")
            print(f"   ❌ 缺点: {', '.join(info['缺点'])}")
            print(f"   🎯 适用场景: {info['适用场景']}")
        
        print("\n🔄 通信模式:")
        
        communication_patterns = {
            CommunicationPattern.SYNCHRONOUS: "同步通信 - HTTP/REST API",
            CommunicationPattern.ASYNCHRONOUS: "异步通信 - 消息队列",
            CommunicationPattern.EVENT_DRIVEN: "事件驱动 - 发布/订阅",
            CommunicationPattern.MESSAGE_QUEUE: "消息队列 - 可靠传输"
        }
        
        for pattern, description in communication_patterns.items():
            print(f"   🔹 {pattern.value}: {description}")
        
        print("\n📊 数据一致性:")
        
        consistency_levels = {
            DataConsistency.STRONG: "强一致性 - 立即一致",
            DataConsistency.EVENTUAL: "最终一致性 - 延迟一致",
            DataConsistency.WEAK: "弱一致性 - 可能不一致",
            DataConsistency.CAUSAL: "因果一致性 - 因果关系保证"
        }
        
        for level, description in consistency_levels.items():
            print(f"   🔹 {level.value}: {description}")
    
    async def run_comprehensive_demo(self):
        """运行完整演示"""
        print("🏗️ 服务架构设计完整演示")
        print("="*80)
        
        try:
            # 1. 服务注册演示
            await self.demo_service_registration()
            
            # 2. 服务发现演示
            await self.demo_service_discovery()
            
            # 3. 负载均衡演示
            self.demo_load_balancing()
            
            # 4. 熔断器演示
            self.demo_circuit_breaker()
            
            # 5. 服务网格演示
            await self.demo_service_mesh()
            
            # 6. 配置管理演示
            self.demo_configuration_management()
            
            # 7. 服务模式演示
            self.demo_service_patterns()
            
            print("\n" + "="*80)
            print("🎉 服务架构设计演示完成!")
            print("="*80)
            
            print("\n📚 架构设计最佳实践:")
            best_practices = [
                "单一职责原则 - 每个服务专注一个业务领域",
                "数据库分离 - 每个服务拥有独立数据库",
                "API优先 - 通过API进行服务间通信",
                "故障隔离 - 服务故障不影响其他服务",
                "监控可观测 - 全面的日志、指标和链路追踪",
                "自动化部署 - CI/CD流水线和基础设施即代码",
                "安全设计 - 认证、授权和数据加密",
                "性能优化 - 缓存、异步处理和负载均衡"
            ]
            
            for i, practice in enumerate(best_practices, 1):
                print(f"   {i}. {practice}")
                
        except Exception as e:
            print(f"\n❌ 演示过程中发生错误: {str(e)}")
            import traceback
            traceback.print_exc()


def interactive_demo():
    """交互式演示函数"""
    print("🏗️ 服务架构设计交互式演示")
    print("="*60)
    
    demo = ServiceArchitectureDemo()
    
    while True:
        print("\n📋 可用演示选项:")
        print("1. 服务注册演示")
        print("2. 服务发现演示")
        print("3. 负载均衡演示")
        print("4. 熔断器演示")
        print("5. 服务网格演示")
        print("6. 配置管理演示")
        print("7. 服务模式演示")
        print("8. 运行完整演示")
        print("0. 退出")
        
        try:
            choice = input("\n请选择演示选项 (0-8): ").strip()
            
            if choice == "0":
                print("\n👋 感谢使用服务架构设计演示!")
                break
            elif choice == "1":
                asyncio.run(demo.demo_service_registration())
            elif choice == "2":
                asyncio.run(demo.demo_service_discovery())
            elif choice == "3":
                demo.demo_load_balancing()
            elif choice == "4":
                demo.demo_circuit_breaker()
            elif choice == "5":
                asyncio.run(demo.demo_service_mesh())
            elif choice == "6":
                demo.demo_configuration_management()
            elif choice == "7":
                demo.demo_service_patterns()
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