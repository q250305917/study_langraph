# 06-企业级LangChain应用架构

## 学习目标

通过本章学习，你将掌握：

1. 企业级LangChain应用的架构设计原则
2. 微服务架构在LangChain应用中的实现
3. 分布式系统设计和负载均衡策略
4. 企业级安全和权限管理机制
5. 监控、日志和性能优化方案
6. 容器化部署和CI/CD流程

## 1. 企业级架构设计原则

### 1.1 架构核心组件

```python
"""
企业级LangChain应用架构核心组件

本模块定义了企业级应用的基础架构组件和设计模式
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Protocol, Union
from abc import ABC, abstractmethod
import asyncio
import logging
from datetime import datetime
import uuid

class ServiceType(Enum):
    """服务类型枚举"""
    GATEWAY = "gateway"          # API网关
    AUTH = "auth"                # 认证服务
    LLM = "llm"                  # LLM服务
    VECTOR = "vector"            # 向量数据库服务
    CACHE = "cache"              # 缓存服务
    MONITOR = "monitor"          # 监控服务
    WORKFLOW = "workflow"        # 工作流服务
    STORAGE = "storage"          # 存储服务

class DeploymentMode(Enum):
    """部署模式枚举"""
    STANDALONE = "standalone"    # 单机部署
    CLUSTER = "cluster"          # 集群部署
    CLOUD = "cloud"              # 云部署
    HYBRID = "hybrid"            # 混合部署

class SecurityLevel(Enum):
    """安全级别枚举"""
    PUBLIC = "public"            # 公开访问
    INTERNAL = "internal"        # 内部访问
    RESTRICTED = "restricted"    # 受限访问
    CONFIDENTIAL = "confidential" # 机密访问

@dataclass
class ServiceConfig:
    """服务配置数据类"""
    service_id: str
    service_type: ServiceType
    name: str
    version: str
    host: str
    port: int
    health_check_path: str = "/health"
    security_level: SecurityLevel = SecurityLevel.INTERNAL
    dependencies: List[str] = field(default_factory=list)
    environment: Dict[str, str] = field(default_factory=dict)
    resources: Dict[str, Any] = field(default_factory=dict)
    
@dataclass
class ArchitectureConfig:
    """架构配置数据类"""
    deployment_mode: DeploymentMode
    services: List[ServiceConfig]
    load_balancer_config: Dict[str, Any]
    security_config: Dict[str, Any]
    monitoring_config: Dict[str, Any]
    scaling_config: Dict[str, Any]
    backup_config: Dict[str, Any]
```

### 1.2 服务注册与发现

```python
class ServiceRegistry(ABC):
    """服务注册与发现抽象基类
    
    定义了服务注册、发现和健康检查的标准接口
    """
    
    @abstractmethod
    async def register_service(self, config: ServiceConfig) -> bool:
        """注册服务"""
        pass
    
    @abstractmethod
    async def deregister_service(self, service_id: str) -> bool:
        """注销服务"""
        pass
    
    @abstractmethod
    async def discover_services(self, service_type: ServiceType) -> List[ServiceConfig]:
        """发现服务"""
        pass
    
    @abstractmethod
    async def health_check(self, service_id: str) -> bool:
        """健康检查"""
        pass

class EtcdServiceRegistry(ServiceRegistry):
    """基于Etcd的服务注册与发现实现
    
    使用Etcd作为服务注册中心，提供高可用的服务发现机制
    """
    
    def __init__(self, etcd_hosts: List[str]):
        self.etcd_hosts = etcd_hosts
        self.services: Dict[str, ServiceConfig] = {}
        self.health_status: Dict[str, bool] = {}
        self.logger = logging.getLogger(self.__class__.__name__)
        
    async def register_service(self, config: ServiceConfig) -> bool:
        """注册服务到Etcd"""
        try:
            # 模拟Etcd注册逻辑
            service_key = f"/services/{config.service_type.value}/{config.service_id}"
            service_data = {
                'config': config.__dict__,
                'registered_at': datetime.now().isoformat(),
                'status': 'active'
            }
            
            # 存储服务配置
            self.services[config.service_id] = config
            self.health_status[config.service_id] = True
            
            self.logger.info(f"服务注册成功: {config.name} ({config.service_id})")
            
            # 启动健康检查
            asyncio.create_task(self._start_health_monitoring(config))
            
            return True
            
        except Exception as e:
            self.logger.error(f"服务注册失败: {e}")
            return False
    
    async def deregister_service(self, service_id: str) -> bool:
        """从Etcd注销服务"""
        try:
            if service_id in self.services:
                config = self.services[service_id]
                service_key = f"/services/{config.service_type.value}/{service_id}"
                
                # 从注册表中移除
                del self.services[service_id]
                if service_id in self.health_status:
                    del self.health_status[service_id]
                
                self.logger.info(f"服务注销成功: {service_id}")
                return True
            else:
                self.logger.warning(f"服务不存在: {service_id}")
                return False
                
        except Exception as e:
            self.logger.error(f"服务注销失败: {e}")
            return False
    
    async def discover_services(self, service_type: ServiceType) -> List[ServiceConfig]:
        """发现指定类型的健康服务"""
        healthy_services = []
        
        for service_id, config in self.services.items():
            if (config.service_type == service_type and 
                self.health_status.get(service_id, False)):
                healthy_services.append(config)
        
        self.logger.debug(f"发现 {len(healthy_services)} 个 {service_type.value} 服务")
        return healthy_services
    
    async def health_check(self, service_id: str) -> bool:
        """执行服务健康检查"""
        if service_id not in self.services:
            return False
        
        config = self.services[service_id]
        
        try:
            # 模拟HTTP健康检查
            import aiohttp
            
            health_url = f"http://{config.host}:{config.port}{config.health_check_path}"
            
            async with aiohttp.ClientSession() as session:
                async with session.get(health_url, timeout=5) as response:
                    is_healthy = response.status == 200
                    self.health_status[service_id] = is_healthy
                    return is_healthy
                    
        except Exception as e:
            self.logger.warning(f"健康检查失败 {service_id}: {e}")
            self.health_status[service_id] = False
            return False
    
    async def _start_health_monitoring(self, config: ServiceConfig):
        """启动健康监控"""
        while config.service_id in self.services:
            await self.health_check(config.service_id)
            await asyncio.sleep(30)  # 每30秒检查一次
    
    def get_service_status(self) -> Dict[str, Any]:
        """获取所有服务状态"""
        return {
            'total_services': len(self.services),
            'healthy_services': sum(1 for status in self.health_status.values() if status),
            'services': {
                service_id: {
                    'config': config.__dict__,
                    'healthy': self.health_status.get(service_id, False)
                }
                for service_id, config in self.services.items()
            }
        }
```

## 2. 负载均衡与高可用设计

### 2.1 负载均衡器实现

```python
class LoadBalancingStrategy(Enum):
    """负载均衡策略枚举"""
    ROUND_ROBIN = "round_robin"      # 轮询
    WEIGHTED = "weighted"            # 加权轮询
    LEAST_CONNECTIONS = "least_conn" # 最少连接
    RANDOM = "random"                # 随机
    HASH = "hash"                    # 哈希

@dataclass
class ServiceInstance:
    """服务实例数据类"""
    config: ServiceConfig
    weight: int = 1
    current_connections: int = 0
    total_requests: int = 0
    error_count: int = 0
    last_error_time: Optional[datetime] = None
    
class LoadBalancer:
    """企业级负载均衡器
    
    支持多种负载均衡策略和健康检查机制
    """
    
    def __init__(self, strategy: LoadBalancingStrategy = LoadBalancingStrategy.ROUND_ROBIN):
        self.strategy = strategy
        self.service_instances: Dict[str, List[ServiceInstance]] = {}
        self.round_robin_counters: Dict[str, int] = {}
        self.logger = logging.getLogger(self.__class__.__name__)
        
    def register_service_instance(self, service_type: str, instance: ServiceInstance):
        """注册服务实例"""
        if service_type not in self.service_instances:
            self.service_instances[service_type] = []
            self.round_robin_counters[service_type] = 0
            
        self.service_instances[service_type].append(instance)
        self.logger.info(f"注册服务实例: {service_type} - {instance.config.service_id}")
    
    def remove_service_instance(self, service_type: str, service_id: str):
        """移除服务实例"""
        if service_type in self.service_instances:
            self.service_instances[service_type] = [
                instance for instance in self.service_instances[service_type]
                if instance.config.service_id != service_id
            ]
            self.logger.info(f"移除服务实例: {service_type} - {service_id}")
    
    async def select_instance(self, service_type: str, 
                            request_context: Dict[str, Any] = None) -> Optional[ServiceInstance]:
        """根据负载均衡策略选择服务实例"""
        if service_type not in self.service_instances:
            return None
            
        healthy_instances = await self._get_healthy_instances(service_type)
        if not healthy_instances:
            return None
        
        if self.strategy == LoadBalancingStrategy.ROUND_ROBIN:
            return self._round_robin_select(service_type, healthy_instances)
        elif self.strategy == LoadBalancingStrategy.WEIGHTED:
            return self._weighted_select(healthy_instances)
        elif self.strategy == LoadBalancingStrategy.LEAST_CONNECTIONS:
            return self._least_connections_select(healthy_instances)
        elif self.strategy == LoadBalancingStrategy.RANDOM:
            return self._random_select(healthy_instances)
        elif self.strategy == LoadBalancingStrategy.HASH:
            return self._hash_select(healthy_instances, request_context)
        else:
            return healthy_instances[0]
    
    async def _get_healthy_instances(self, service_type: str) -> List[ServiceInstance]:
        """获取健康的服务实例"""
        instances = self.service_instances.get(service_type, [])
        healthy_instances = []
        
        for instance in instances:
            if await self._is_instance_healthy(instance):
                healthy_instances.append(instance)
        
        return healthy_instances
    
    async def _is_instance_healthy(self, instance: ServiceInstance) -> bool:
        """检查实例是否健康"""
        # 检查错误率
        if instance.total_requests > 0:
            error_rate = instance.error_count / instance.total_requests
            if error_rate > 0.1:  # 错误率超过10%
                return False
        
        # 检查最近错误时间
        if instance.last_error_time:
            time_since_error = (datetime.now() - instance.last_error_time).total_seconds()
            if time_since_error < 60:  # 1分钟内有错误
                return False
        
        return True
    
    def _round_robin_select(self, service_type: str, 
                          instances: List[ServiceInstance]) -> ServiceInstance:
        """轮询选择"""
        counter = self.round_robin_counters[service_type]
        selected = instances[counter % len(instances)]
        self.round_robin_counters[service_type] = (counter + 1) % len(instances)
        return selected
    
    def _weighted_select(self, instances: List[ServiceInstance]) -> ServiceInstance:
        """加权选择"""
        total_weight = sum(instance.weight for instance in instances)
        if total_weight == 0:
            return instances[0]
        
        import random
        random_weight = random.randint(1, total_weight)
        
        current_weight = 0
        for instance in instances:
            current_weight += instance.weight
            if random_weight <= current_weight:
                return instance
        
        return instances[-1]
    
    def _least_connections_select(self, instances: List[ServiceInstance]) -> ServiceInstance:
        """最少连接选择"""
        return min(instances, key=lambda x: x.current_connections)
    
    def _random_select(self, instances: List[ServiceInstance]) -> ServiceInstance:
        """随机选择"""
        import random
        return random.choice(instances)
    
    def _hash_select(self, instances: List[ServiceInstance], 
                    request_context: Dict[str, Any]) -> ServiceInstance:
        """哈希选择"""
        # 使用客户端IP或用户ID进行哈希
        hash_key = request_context.get('client_ip', 'default')
        if 'user_id' in request_context:
            hash_key = request_context['user_id']
        
        hash_value = hash(hash_key)
        index = hash_value % len(instances)
        return instances[index]
    
    def record_request_result(self, instance: ServiceInstance, success: bool):
        """记录请求结果"""
        instance.total_requests += 1
        
        if success:
            instance.current_connections = max(0, instance.current_connections - 1)
        else:
            instance.error_count += 1
            instance.last_error_time = datetime.now()
    
    def get_load_balancer_stats(self) -> Dict[str, Any]:
        """获取负载均衡器统计信息"""
        stats = {
            'strategy': self.strategy.value,
            'service_types': list(self.service_instances.keys()),
            'instances': {}
        }
        
        for service_type, instances in self.service_instances.items():
            stats['instances'][service_type] = [
                {
                    'service_id': instance.config.service_id,
                    'weight': instance.weight,
                    'connections': instance.current_connections,
                    'total_requests': instance.total_requests,
                    'error_count': instance.error_count,
                    'error_rate': instance.error_count / max(1, instance.total_requests)
                }
                for instance in instances
            ]
        
        return stats
```

### 2.2 熔断器实现

```python
class CircuitBreakerState(Enum):
    """熔断器状态枚举"""
    CLOSED = "closed"        # 关闭状态（正常）
    OPEN = "open"            # 开启状态（熔断）
    HALF_OPEN = "half_open"  # 半开状态（试探）

@dataclass
class CircuitBreakerConfig:
    """熔断器配置"""
    failure_threshold: int = 5          # 失败阈值
    timeout: int = 60                   # 熔断超时时间（秒）
    success_threshold: int = 3          # 半开状态成功阈值
    window_size: int = 100              # 滑动窗口大小

class CircuitBreaker:
    """熔断器实现
    
    防止级联故障，提供快速失败机制
    """
    
    def __init__(self, service_id: str, config: CircuitBreakerConfig):
        self.service_id = service_id
        self.config = config
        self.state = CircuitBreakerState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time: Optional[datetime] = None
        self.request_history: List[bool] = []  # True for success, False for failure
        self.logger = logging.getLogger(f"{self.__class__.__name__}_{service_id}")
    
    async def call(self, func, *args, **kwargs):
        """通过熔断器调用函数"""
        if not self._can_execute():
            raise Exception(f"Circuit breaker is OPEN for service {self.service_id}")
        
        try:
            result = await func(*args, **kwargs)
            self._record_success()
            return result
        except Exception as e:
            self._record_failure()
            raise e
    
    def _can_execute(self) -> bool:
        """检查是否可以执行请求"""
        if self.state == CircuitBreakerState.CLOSED:
            return True
        elif self.state == CircuitBreakerState.OPEN:
            return self._should_attempt_reset()
        elif self.state == CircuitBreakerState.HALF_OPEN:
            return True
        return False
    
    def _should_attempt_reset(self) -> bool:
        """检查是否应该尝试重置熔断器"""
        if self.last_failure_time is None:
            return True
        
        time_since_failure = (datetime.now() - self.last_failure_time).total_seconds()
        if time_since_failure >= self.config.timeout:
            self.state = CircuitBreakerState.HALF_OPEN
            self.success_count = 0
            self.logger.info(f"熔断器进入半开状态: {self.service_id}")
            return True
        
        return False
    
    def _record_success(self):
        """记录成功请求"""
        self.request_history.append(True)
        self._trim_history()
        
        if self.state == CircuitBreakerState.HALF_OPEN:
            self.success_count += 1
            if self.success_count >= self.config.success_threshold:
                self.state = CircuitBreakerState.CLOSED
                self.failure_count = 0
                self.logger.info(f"熔断器重置为关闭状态: {self.service_id}")
    
    def _record_failure(self):
        """记录失败请求"""
        self.request_history.append(False)
        self._trim_history()
        self.last_failure_time = datetime.now()
        
        if self.state == CircuitBreakerState.HALF_OPEN:
            self.state = CircuitBreakerState.OPEN
            self.logger.warning(f"熔断器重新开启: {self.service_id}")
        elif self.state == CircuitBreakerState.CLOSED:
            self.failure_count += 1
            if self._should_trip():
                self.state = CircuitBreakerState.OPEN
                self.logger.warning(f"熔断器开启: {self.service_id}")
    
    def _should_trip(self) -> bool:
        """检查是否应该触发熔断"""
        if len(self.request_history) < self.config.failure_threshold:
            return False
        
        recent_failures = sum(1 for success in self.request_history[-self.config.window_size:] if not success)
        failure_rate = recent_failures / min(len(self.request_history), self.config.window_size)
        
        return failure_rate >= 0.5  # 50%失败率触发熔断
    
    def _trim_history(self):
        """修剪历史记录"""
        if len(self.request_history) > self.config.window_size:
            self.request_history = self.request_history[-self.config.window_size:]
    
    def get_state(self) -> Dict[str, Any]:
        """获取熔断器状态"""
        return {
            'service_id': self.service_id,
            'state': self.state.value,
            'failure_count': self.failure_count,
            'success_count': self.success_count,
            'last_failure_time': self.last_failure_time.isoformat() if self.last_failure_time else None,
            'request_history_size': len(self.request_history)
        }
```

## 3. 企业级安全管理

### 3.1 认证与授权系统

```python
class Permission(Enum):
    """权限枚举"""
    READ = "read"
    WRITE = "write"
    DELETE = "delete"
    ADMIN = "admin"
    EXECUTE = "execute"

class Role(Enum):
    """角色枚举"""
    GUEST = "guest"
    USER = "user"
    DEVELOPER = "developer"
    ADMIN = "admin"
    SUPER_ADMIN = "super_admin"

@dataclass
class User:
    """用户数据类"""
    user_id: str
    username: str
    email: str
    roles: List[Role]
    permissions: List[Permission]
    created_at: datetime
    last_login: Optional[datetime] = None
    is_active: bool = True

@dataclass
class AccessToken:
    """访问令牌数据类"""
    token_id: str
    user_id: str
    token: str
    expires_at: datetime
    scopes: List[str]
    created_at: datetime

class AuthenticationService:
    """认证服务
    
    提供用户认证、令牌管理和权限验证功能
    """
    
    def __init__(self):
        self.users: Dict[str, User] = {}
        self.tokens: Dict[str, AccessToken] = {}
        self.role_permissions: Dict[Role, List[Permission]] = {
            Role.GUEST: [Permission.READ],
            Role.USER: [Permission.READ, Permission.WRITE],
            Role.DEVELOPER: [Permission.READ, Permission.WRITE, Permission.EXECUTE],
            Role.ADMIN: [Permission.READ, Permission.WRITE, Permission.DELETE, Permission.EXECUTE],
            Role.SUPER_ADMIN: list(Permission)
        }
        self.logger = logging.getLogger(self.__class__.__name__)
    
    def create_user(self, username: str, email: str, 
                   roles: List[Role] = None) -> User:
        """创建用户"""
        if roles is None:
            roles = [Role.USER]
        
        user_id = str(uuid.uuid4())
        
        # 计算用户权限
        permissions = set()
        for role in roles:
            permissions.update(self.role_permissions.get(role, []))
        
        user = User(
            user_id=user_id,
            username=username,
            email=email,
            roles=roles,
            permissions=list(permissions),
            created_at=datetime.now()
        )
        
        self.users[user_id] = user
        self.logger.info(f"创建用户: {username} ({user_id})")
        
        return user
    
    async def authenticate(self, username: str, password: str) -> Optional[AccessToken]:
        """用户认证"""
        # 查找用户
        user = None
        for u in self.users.values():
            if u.username == username and u.is_active:
                user = u
                break
        
        if not user:
            self.logger.warning(f"认证失败: 用户不存在 {username}")
            return None
        
        # 简化的密码验证（实际应用中应该使用哈希验证）
        if not self._verify_password(password, user):
            self.logger.warning(f"认证失败: 密码错误 {username}")
            return None
        
        # 生成访问令牌
        token = self._generate_access_token(user)
        
        # 更新最后登录时间
        user.last_login = datetime.now()
        
        self.logger.info(f"用户认证成功: {username}")
        return token
    
    def _verify_password(self, password: str, user: User) -> bool:
        """验证密码（简化实现）"""
        # 实际实现中应该使用bcrypt等安全哈希算法
        return len(password) >= 6
    
    def _generate_access_token(self, user: User) -> AccessToken:
        """生成访问令牌"""
        import secrets
        
        token_id = str(uuid.uuid4())
        token_value = f"valid_{user.user_id}_{secrets.token_urlsafe(32)}"
        
        # 令牌有效期1小时
        expires_at = datetime.now() + timedelta(hours=1)
        
        token = AccessToken(
            token_id=token_id,
            user_id=user.user_id,
            token=token_value,
            expires_at=expires_at,
            scopes=[role.value for role in user.roles],
            created_at=datetime.now()
        )
        
        self.tokens[token_value] = token
        return token
    
    def validate_token(self, token: str) -> Optional[User]:
        """验证访问令牌"""
        if token not in self.tokens:
            return None
        
        access_token = self.tokens[token]
        
        # 检查令牌是否过期
        if datetime.now() > access_token.expires_at:
            del self.tokens[token]
            return None
        
        # 返回用户信息
        return self.users.get(access_token.user_id)
    
    def check_permission(self, user: User, required_permission: Permission, 
                        resource: str = None) -> bool:
        """检查用户权限"""
        if not user.is_active:
            return False
        
        # 检查直接权限
        if required_permission in user.permissions:
            return True
        
        # 检查角色权限
        for role in user.roles:
            role_permissions = self.role_permissions.get(role, [])
            if required_permission in role_permissions:
                return True
        
        return False
    
    def revoke_token(self, token: str) -> bool:
        """撤销令牌"""
        if token in self.tokens:
            del self.tokens[token]
            self.logger.info(f"令牌已撤销: {token[:20]}...")
            return True
        return False
    
    def get_user_sessions(self, user_id: str) -> List[AccessToken]:
        """获取用户会话"""
        return [
            token for token in self.tokens.values()
            if token.user_id == user_id and datetime.now() <= token.expires_at
        ]
    
    def cleanup_expired_tokens(self):
        """清理过期令牌"""
        current_time = datetime.now()
        expired_tokens = [
            token for token, access_token in self.tokens.items()
            if current_time > access_token.expires_at
        ]
        
        for token in expired_tokens:
            del self.tokens[token]
        
        if expired_tokens:
             self.logger.info(f"清理了 {len(expired_tokens)} 个过期令牌")
```

### 3.2 数据加密与安全传输

```python
class EncryptionService:
    """数据加密服务
    
    提供数据加密、解密和安全传输功能
    """
    
    def __init__(self, encryption_key: str = None):
        from cryptography.fernet import Fernet
        
        if encryption_key:
            self.cipher = Fernet(encryption_key.encode())
        else:
            # 生成新的加密密钥
            key = Fernet.generate_key()
            self.cipher = Fernet(key)
            self.encryption_key = key.decode()
        
        self.logger = logging.getLogger(self.__class__.__name__)
    
    def encrypt_data(self, data: str) -> str:
        """加密数据"""
        try:
            encrypted_data = self.cipher.encrypt(data.encode())
            return encrypted_data.decode()
        except Exception as e:
            self.logger.error(f"数据加密失败: {e}")
            raise
    
    def decrypt_data(self, encrypted_data: str) -> str:
        """解密数据"""
        try:
            decrypted_data = self.cipher.decrypt(encrypted_data.encode())
            return decrypted_data.decode()
        except Exception as e:
            self.logger.error(f"数据解密失败: {e}")
            raise
    
    def encrypt_sensitive_fields(self, data: Dict[str, Any], 
                               sensitive_fields: List[str]) -> Dict[str, Any]:
        """加密敏感字段"""
        encrypted_data = data.copy()
        
        for field in sensitive_fields:
            if field in encrypted_data and encrypted_data[field]:
                encrypted_data[field] = self.encrypt_data(str(encrypted_data[field]))
        
        return encrypted_data
    
    def decrypt_sensitive_fields(self, data: Dict[str, Any], 
                               sensitive_fields: List[str]) -> Dict[str, Any]:
        """解密敏感字段"""
        decrypted_data = data.copy()
        
        for field in sensitive_fields:
            if field in decrypted_data and decrypted_data[field]:
                decrypted_data[field] = self.decrypt_data(decrypted_data[field])
        
        return decrypted_data
```

## 4. 监控与日志系统

### 4.1 企业级监控系统

```python
class MetricType(Enum):
    """指标类型枚举"""
    COUNTER = "counter"        # 计数器
    GAUGE = "gauge"            # 仪表盘
    HISTOGRAM = "histogram"    # 直方图
    SUMMARY = "summary"        # 摘要

@dataclass
class Metric:
    """指标数据类"""
    name: str
    metric_type: MetricType
    value: float
    labels: Dict[str, str]
    timestamp: datetime
    description: str = ""

@dataclass
class Alert:
    """告警数据类"""
    alert_id: str
    metric_name: str
    threshold: float
    current_value: float
    severity: str  # low, medium, high, critical
    message: str
    created_at: datetime
    resolved_at: Optional[datetime] = None

class MonitoringSystem:
    """企业级监控系统
    
    提供指标收集、告警和可视化功能
    """
    
    def __init__(self):
        self.metrics: Dict[str, List[Metric]] = {}
        self.alerts: Dict[str, Alert] = {}
        self.alert_rules: Dict[str, Dict[str, Any]] = {}
        self.logger = logging.getLogger(self.__class__.__name__)
    
    def record_metric(self, name: str, value: float, 
                     metric_type: MetricType = MetricType.GAUGE,
                     labels: Dict[str, str] = None,
                     description: str = ""):
        """记录指标"""
        if labels is None:
            labels = {}
        
        metric = Metric(
            name=name,
            metric_type=metric_type,
            value=value,
            labels=labels,
            timestamp=datetime.now(),
            description=description
        )
        
        if name not in self.metrics:
            self.metrics[name] = []
        
        self.metrics[name].append(metric)
        
        # 保持最近1000个指标记录
        if len(self.metrics[name]) > 1000:
            self.metrics[name] = self.metrics[name][-1000:]
        
        # 检查告警规则
        self._check_alert_rules(metric)
    
    def add_alert_rule(self, metric_name: str, threshold: float, 
                      condition: str = "greater", severity: str = "medium"):
        """添加告警规则"""
        self.alert_rules[metric_name] = {
            'threshold': threshold,
            'condition': condition,  # greater, less, equal
            'severity': severity
        }
        self.logger.info(f"添加告警规则: {metric_name} {condition} {threshold}")
    
    def _check_alert_rules(self, metric: Metric):
        """检查告警规则"""
        if metric.name not in self.alert_rules:
            return
        
        rule = self.alert_rules[metric.name]
        threshold = rule['threshold']
        condition = rule['condition']
        severity = rule['severity']
        
        should_alert = False
        
        if condition == "greater" and metric.value > threshold:
            should_alert = True
        elif condition == "less" and metric.value < threshold:
            should_alert = True
        elif condition == "equal" and metric.value == threshold:
            should_alert = True
        
        if should_alert:
            self._create_alert(metric, threshold, severity)
    
    def _create_alert(self, metric: Metric, threshold: float, severity: str):
        """创建告警"""
        alert_id = f"{metric.name}_{int(metric.timestamp.timestamp())}"
        
        # 检查是否已存在相同告警
        existing_alerts = [
            alert for alert in self.alerts.values()
            if alert.metric_name == metric.name and alert.resolved_at is None
        ]
        
        if existing_alerts:
            return  # 避免重复告警
        
        alert = Alert(
            alert_id=alert_id,
            metric_name=metric.name,
            threshold=threshold,
            current_value=metric.value,
            severity=severity,
            message=f"指标 {metric.name} 当前值 {metric.value} 超过阈值 {threshold}",
            created_at=metric.timestamp
        )
        
        self.alerts[alert_id] = alert
        self.logger.warning(f"触发告警: {alert.message}")
    
    def resolve_alert(self, alert_id: str):
        """解决告警"""
        if alert_id in self.alerts:
            self.alerts[alert_id].resolved_at = datetime.now()
            self.logger.info(f"告警已解决: {alert_id}")
    
    def get_metrics_summary(self, metric_name: str = None, 
                          time_range: int = 3600) -> Dict[str, Any]:
        """获取指标摘要"""
        current_time = datetime.now()
        cutoff_time = current_time - timedelta(seconds=time_range)
        
        summary = {}
        
        metrics_to_analyze = [metric_name] if metric_name else self.metrics.keys()
        
        for name in metrics_to_analyze:
            if name not in self.metrics:
                continue
            
            recent_metrics = [
                metric for metric in self.metrics[name]
                if metric.timestamp >= cutoff_time
            ]
            
            if not recent_metrics:
                continue
            
            values = [metric.value for metric in recent_metrics]
            
            summary[name] = {
                'count': len(values),
                'min': min(values),
                'max': max(values),
                'avg': sum(values) / len(values),
                'latest': values[-1],
                'timestamp': recent_metrics[-1].timestamp.isoformat()
            }
        
        return summary
    
    def get_active_alerts(self) -> List[Alert]:
        """获取活跃告警"""
        return [
            alert for alert in self.alerts.values()
            if alert.resolved_at is None
        ]
    
    def get_system_health(self) -> Dict[str, Any]:
        """获取系统健康状态"""
        active_alerts = self.get_active_alerts()
        
        # 按严重程度分组
        alerts_by_severity = {}
        for alert in active_alerts:
            severity = alert.severity
            if severity not in alerts_by_severity:
                alerts_by_severity[severity] = 0
            alerts_by_severity[severity] += 1
        
        # 计算健康分数
        health_score = 100
        health_score -= alerts_by_severity.get('critical', 0) * 30
        health_score -= alerts_by_severity.get('high', 0) * 20
        health_score -= alerts_by_severity.get('medium', 0) * 10
        health_score -= alerts_by_severity.get('low', 0) * 5
        health_score = max(0, health_score)
        
        return {
            'health_score': health_score,
            'status': 'healthy' if health_score >= 80 else 'warning' if health_score >= 60 else 'critical',
            'active_alerts': len(active_alerts),
            'alerts_by_severity': alerts_by_severity,
            'total_metrics': sum(len(metrics) for metrics in self.metrics.values()),
            'last_updated': datetime.now().isoformat()
        }
```

### 4.2 分布式日志系统

```python
class LogLevel(Enum):
    """日志级别枚举"""
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"

@dataclass
class LogEntry:
    """日志条目数据类"""
    log_id: str
    timestamp: datetime
    level: LogLevel
    service_id: str
    message: str
    context: Dict[str, Any]
    trace_id: Optional[str] = None
    span_id: Optional[str] = None

class DistributedLogger:
    """分布式日志系统
    
    提供结构化日志记录和查询功能
    """
    
    def __init__(self, service_id: str):
        self.service_id = service_id
        self.log_entries: List[LogEntry] = []
        self.max_entries = 10000
        self.logger = logging.getLogger(f"{self.__class__.__name__}_{service_id}")
    
    def log(self, level: LogLevel, message: str, 
           context: Dict[str, Any] = None,
           trace_id: str = None, span_id: str = None):
        """记录日志"""
        if context is None:
            context = {}
        
        log_entry = LogEntry(
            log_id=str(uuid.uuid4()),
            timestamp=datetime.now(),
            level=level,
            service_id=self.service_id,
            message=message,
            context=context,
            trace_id=trace_id,
            span_id=span_id
        )
        
        self.log_entries.append(log_entry)
        
        # 保持最大条目数限制
        if len(self.log_entries) > self.max_entries:
            self.log_entries = self.log_entries[-self.max_entries:]
        
        # 输出到标准日志
        self._output_to_standard_logger(log_entry)
    
    def _output_to_standard_logger(self, log_entry: LogEntry):
        """输出到标准日志系统"""
        log_message = f"[{log_entry.trace_id or 'N/A'}] {log_entry.message}"
        
        if log_entry.context:
            log_message += f" | Context: {log_entry.context}"
        
        if log_entry.level == LogLevel.DEBUG:
            self.logger.debug(log_message)
        elif log_entry.level == LogLevel.INFO:
            self.logger.info(log_message)
        elif log_entry.level == LogLevel.WARNING:
            self.logger.warning(log_message)
        elif log_entry.level == LogLevel.ERROR:
            self.logger.error(log_message)
        elif log_entry.level == LogLevel.CRITICAL:
            self.logger.critical(log_message)
    
    def debug(self, message: str, **kwargs):
        """记录调试日志"""
        self.log(LogLevel.DEBUG, message, **kwargs)
    
    def info(self, message: str, **kwargs):
        """记录信息日志"""
        self.log(LogLevel.INFO, message, **kwargs)
    
    def warning(self, message: str, **kwargs):
        """记录警告日志"""
        self.log(LogLevel.WARNING, message, **kwargs)
    
    def error(self, message: str, **kwargs):
        """记录错误日志"""
        self.log(LogLevel.ERROR, message, **kwargs)
    
    def critical(self, message: str, **kwargs):
        """记录严重错误日志"""
        self.log(LogLevel.CRITICAL, message, **kwargs)
    
    def search_logs(self, query: str = None, level: LogLevel = None,
                   start_time: datetime = None, end_time: datetime = None,
                   trace_id: str = None, limit: int = 100) -> List[LogEntry]:
        """搜索日志"""
        filtered_logs = self.log_entries
        
        # 按时间过滤
        if start_time:
            filtered_logs = [log for log in filtered_logs if log.timestamp >= start_time]
        if end_time:
            filtered_logs = [log for log in filtered_logs if log.timestamp <= end_time]
        
        # 按级别过滤
        if level:
            filtered_logs = [log for log in filtered_logs if log.level == level]
        
        # 按追踪ID过滤
        if trace_id:
            filtered_logs = [log for log in filtered_logs if log.trace_id == trace_id]
        
        # 按查询字符串过滤
        if query:
            filtered_logs = [
                log for log in filtered_logs
                if query.lower() in log.message.lower() or
                   any(query.lower() in str(v).lower() for v in log.context.values())
            ]
        
        # 按时间倒序排列并限制数量
        filtered_logs.sort(key=lambda x: x.timestamp, reverse=True)
        return filtered_logs[:limit]
    
    def get_log_statistics(self, time_range: int = 3600) -> Dict[str, Any]:
        """获取日志统计信息"""
        current_time = datetime.now()
        cutoff_time = current_time - timedelta(seconds=time_range)
        
        recent_logs = [
            log for log in self.log_entries
            if log.timestamp >= cutoff_time
        ]
        
        # 按级别统计
        level_counts = {}
        for log in recent_logs:
            level = log.level.value
            level_counts[level] = level_counts.get(level, 0) + 1
        
        return {
            'total_logs': len(recent_logs),
            'level_distribution': level_counts,
            'time_range_hours': time_range / 3600,
            'service_id': self.service_id,
            'last_updated': current_time.isoformat()
        }
```

## 5. 配置管理系统

### 5.1 动态配置管理

```python
class ConfigSource(Enum):
    """配置源枚举"""
    FILE = "file"
    ENVIRONMENT = "environment"
    DATABASE = "database"
    REMOTE = "remote"

@dataclass
class ConfigItem:
    """配置项数据类"""
    key: str
    value: Any
    source: ConfigSource
    last_updated: datetime
    description: str = ""
    is_sensitive: bool = False

class ConfigurationManager:
    """动态配置管理器
    
    支持多源配置和动态更新
    """
    
    def __init__(self, encryption_service: EncryptionService = None):
        self.config_items: Dict[str, ConfigItem] = {}
        self.config_watchers: Dict[str, List[Callable]] = {}
        self.encryption_service = encryption_service
        self.logger = logging.getLogger(self.__class__.__name__)
        
        # 加载默认配置
        self._load_default_config()
    
    def _load_default_config(self):
        """加载默认配置"""
        default_configs = {
            'app.name': 'LangChain Enterprise App',
            'app.version': '1.0.0',
            'app.debug': False,
            'database.host': 'localhost',
            'database.port': 5432,
            'cache.ttl': 3600,
            'api.rate_limit': 1000,
            'security.token_expiry': 3600
        }
        
        for key, value in default_configs.items():
            self.set_config(key, value, ConfigSource.FILE, "默认配置")
    
    def set_config(self, key: str, value: Any, source: ConfigSource,
                  description: str = "", is_sensitive: bool = False):
        """设置配置项"""
        # 加密敏感配置
        stored_value = value
        if is_sensitive and self.encryption_service:
            stored_value = self.encryption_service.encrypt_data(str(value))
        
        old_value = self.config_items.get(key)
        
        config_item = ConfigItem(
            key=key,
            value=stored_value,
            source=source,
            last_updated=datetime.now(),
            description=description,
            is_sensitive=is_sensitive
        )
        
        self.config_items[key] = config_item
        
        # 通知配置变更监听器
        if old_value and old_value.value != stored_value:
            self._notify_config_watchers(key, value, old_value.value)
        
        self.logger.info(f"配置更新: {key} = {'***' if is_sensitive else value}")
    
    def get_config(self, key: str, default: Any = None) -> Any:
        """获取配置项"""
        if key not in self.config_items:
            return default
        
        config_item = self.config_items[key]
        
        # 解密敏感配置
        if config_item.is_sensitive and self.encryption_service:
            try:
                return self.encryption_service.decrypt_data(config_item.value)
            except Exception as e:
                self.logger.error(f"解密配置失败: {key} - {e}")
                return default
        
        return config_item.value
    
    def get_config_typed(self, key: str, config_type: type, default: Any = None):
        """获取指定类型的配置项"""
        value = self.get_config(key, default)
        
        if value is None:
            return default
        
        try:
            if config_type == bool:
                if isinstance(value, str):
                    return value.lower() in ('true', '1', 'yes', 'on')
                return bool(value)
            elif config_type == int:
                return int(value)
            elif config_type == float:
                return float(value)
            elif config_type == str:
                return str(value)
            else:
                return value
        except (ValueError, TypeError) as e:
            self.logger.error(f"配置类型转换失败: {key} - {e}")
            return default
    
    def watch_config(self, key: str, callback: Callable[[str, Any, Any], None]):
        """监听配置变更"""
        if key not in self.config_watchers:
            self.config_watchers[key] = []
        
        self.config_watchers[key].append(callback)
        self.logger.info(f"添加配置监听器: {key}")
    
    def _notify_config_watchers(self, key: str, new_value: Any, old_value: Any):
        """通知配置变更监听器"""
        if key in self.config_watchers:
            for callback in self.config_watchers[key]:
                try:
                    callback(key, new_value, old_value)
                except Exception as e:
                    self.logger.error(f"配置监听器回调失败: {key} - {e}")
    
    def load_from_file(self, file_path: str):
        """从文件加载配置"""
        try:
            import json
            with open(file_path, 'r', encoding='utf-8') as f:
                config_data = json.load(f)
            
            for key, value in config_data.items():
                self.set_config(key, value, ConfigSource.FILE, f"从文件加载: {file_path}")
            
            self.logger.info(f"从文件加载配置: {file_path}")
        except Exception as e:
            self.logger.error(f"加载配置文件失败: {file_path} - {e}")
    
    def load_from_environment(self, prefix: str = "APP_"):
        """从环境变量加载配置"""
        import os
        
        for key, value in os.environ.items():
            if key.startswith(prefix):
                config_key = key[len(prefix):].lower().replace('_', '.')
                self.set_config(config_key, value, ConfigSource.ENVIRONMENT, 
                              f"环境变量: {key}")
        
        self.logger.info(f"从环境变量加载配置，前缀: {prefix}")
    
    def export_config(self, include_sensitive: bool = False) -> Dict[str, Any]:
        """导出配置"""
        exported = {}
        
        for key, config_item in self.config_items.items():
            if config_item.is_sensitive and not include_sensitive:
                exported[key] = "***"
            else:
                exported[key] = self.get_config(key)
        
        return exported
    
    def get_config_info(self, key: str) -> Optional[Dict[str, Any]]:
        """获取配置项详细信息"""
        if key not in self.config_items:
            return None
        
        config_item = self.config_items[key]
        
        return {
            'key': key,
            'value': '***' if config_item.is_sensitive else config_item.value,
            'source': config_item.source.value,
            'last_updated': config_item.last_updated.isoformat(),
            'description': config_item.description,
            'is_sensitive': config_item.is_sensitive
        }
```

## 6. 实践示例

### 6.1 企业级LangChain应用集成

```python
class EnterpriseApplication:
    """企业级LangChain应用
    
    集成所有企业级组件的完整应用
    """
    
    def __init__(self):
        # 初始化核心组件
        self.config_manager = ConfigurationManager()
        self.encryption_service = EncryptionService()
        self.auth_service = AuthenticationService()
        self.monitoring_system = MonitoringSystem()
        self.logger = DistributedLogger("enterprise-app")
        
        # 初始化服务发现和负载均衡
        self.service_registry = EtcdServiceRegistry()
        self.load_balancer = LoadBalancer(LoadBalancingStrategy.WEIGHTED)
        self.api_gateway = APIGateway(self.auth_service, self.load_balancer)
        
        # 初始化熔断器
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        
        self._setup_monitoring()
        self._setup_configuration()
    
    def _setup_monitoring(self):
        """设置监控"""
        # 添加基础告警规则
        self.monitoring_system.add_alert_rule("response_time", 1000, "greater", "high")
        self.monitoring_system.add_alert_rule("error_rate", 0.05, "greater", "critical")
        self.monitoring_system.add_alert_rule("cpu_usage", 80, "greater", "medium")
        self.monitoring_system.add_alert_rule("memory_usage", 85, "greater", "high")
    
    def _setup_configuration(self):
        """设置配置"""
        # 加载环境变量配置
        self.config_manager.load_from_environment("LANGCHAIN_")
        
        # 监听关键配置变更
        self.config_manager.watch_config(
            "api.rate_limit", 
            self._on_rate_limit_changed
        )
    
    def _on_rate_limit_changed(self, key: str, new_value: Any, old_value: Any):
        """处理限流配置变更"""
        self.logger.info(f"API限流配置更新: {old_value} -> {new_value}")
        # 更新API网关限流配置
        self.api_gateway.update_rate_limit(int(new_value))
    
    async def process_request(self, request_data: Dict[str, Any], 
                            user_token: str = None) -> Dict[str, Any]:
        """处理请求"""
        trace_id = str(uuid.uuid4())
        start_time = time.time()
        
        try:
            # 记录请求开始
            self.logger.info(
                "处理请求开始",
                context={'request_id': trace_id, 'endpoint': request_data.get('endpoint')},
                trace_id=trace_id
            )
            
            # 用户认证
            user = None
            if user_token:
                user = self.auth_service.validate_token(user_token)
                if not user:
                    raise Exception("无效的访问令牌")
            
            # 权限检查
            if user and not self.auth_service.check_permission(user, Permission.EXECUTE):
                raise Exception("权限不足")
            
            # 选择服务实例
            service_type = request_data.get('service_type', 'langchain')
            instance = await self.load_balancer.select_instance(
                service_type, 
                {'user_id': user.user_id if user else None}
            )
            
            if not instance:
                raise Exception(f"没有可用的服务实例: {service_type}")
            
            # 通过熔断器调用服务
            circuit_breaker = self._get_circuit_breaker(instance.config.service_id)
            result = await circuit_breaker.call(
                self._call_service_instance, 
                instance, 
                request_data, 
                trace_id
            )
            
            # 记录成功指标
            response_time = (time.time() - start_time) * 1000
            self.monitoring_system.record_metric(
                "response_time", 
                response_time, 
                MetricType.HISTOGRAM,
                {'service_type': service_type, 'status': 'success'}
            )
            
            self.load_balancer.record_request_result(instance, True)
            
            self.logger.info(
                "请求处理成功",
                context={
                    'request_id': trace_id,
                    'response_time_ms': response_time,
                    'service_instance': instance.config.service_id
                },
                trace_id=trace_id
            )
            
            return {
                'success': True,
                'data': result,
                'trace_id': trace_id,
                'response_time_ms': response_time
            }
            
        except Exception as e:
            # 记录错误指标
            response_time = (time.time() - start_time) * 1000
            self.monitoring_system.record_metric(
                "error_rate", 
                1, 
                MetricType.COUNTER,
                {'service_type': service_type, 'error_type': type(e).__name__}
            )
            
            if 'instance' in locals():
                self.load_balancer.record_request_result(instance, False)
            
            self.logger.error(
                f"请求处理失败: {str(e)}",
                context={
                    'request_id': trace_id,
                    'error_type': type(e).__name__,
                    'response_time_ms': response_time
                },
                trace_id=trace_id
            )
            
            return {
                'success': False,
                'error': str(e),
                'trace_id': trace_id,
                'response_time_ms': response_time
            }
    
    def _get_circuit_breaker(self, service_id: str) -> CircuitBreaker:
        """获取熔断器"""
        if service_id not in self.circuit_breakers:
            config = CircuitBreakerConfig(
                failure_threshold=5,
                timeout=60,
                success_threshold=3
            )
            self.circuit_breakers[service_id] = CircuitBreaker(service_id, config)
        
        return self.circuit_breakers[service_id]
    
    async def _call_service_instance(self, instance: ServiceInstance, 
                                   request_data: Dict[str, Any], 
                                   trace_id: str) -> Any:
        """调用服务实例"""
        # 模拟服务调用
        await asyncio.sleep(0.1)  # 模拟网络延迟
        
        # 模拟LangChain处理
        if request_data.get('action') == 'chat':
            return {
                'response': f"这是来自服务 {instance.config.service_id} 的回复",
                'model': 'gpt-3.5-turbo',
                'tokens_used': 150
            }
        else:
            return {'result': 'success', 'service_id': instance.config.service_id}
    
    def get_system_status(self) -> Dict[str, Any]:
        """获取系统状态"""
        return {
            'health': self.monitoring_system.get_system_health(),
            'active_alerts': len(self.monitoring_system.get_active_alerts()),
            'circuit_breakers': {
                service_id: breaker.get_state()
                for service_id, breaker in self.circuit_breakers.items()
            },
            'load_balancer': self.load_balancer.get_load_balancer_stats(),
            'configuration': {
                'total_configs': len(self.config_manager.config_items),
                'last_updated': max(
                    (item.last_updated for item in self.config_manager.config_items.values()),
                    default=datetime.now()
                ).isoformat()
            }
        }

# 使用示例
async def main():
    """企业级应用使用示例"""
    # 创建企业级应用
    app = EnterpriseApplication()
    
    # 创建用户
    user = app.auth_service.create_user(
        "admin", 
        "admin@company.com", 
        [Role.ADMIN]
    )
    
    # 用户登录
    token = await app.auth_service.authenticate("admin", "password123")
    
    # 注册服务实例
    service_config = ServiceConfig(
        service_id="langchain-service-1",
        service_type="langchain",
        host="localhost",
        port=8000,
        metadata={"version": "1.0.0"}
    )
    
    service_instance = ServiceInstance(service_config, weight=10)
    app.load_balancer.register_service_instance("langchain", service_instance)
    
    # 处理请求
    request_data = {
        'service_type': 'langchain',
        'action': 'chat',
        'message': '你好，请介绍一下LangChain',
        'endpoint': '/api/chat'
    }
    
    result = await app.process_request(request_data, token.token)
    print(f"请求结果: {result}")
    
    # 获取系统状态
    status = app.get_system_status()
    print(f"系统状态: {status}")
    
    # 获取监控指标
    metrics = app.monitoring_system.get_metrics_summary()
    print(f"监控指标: {metrics}")

if __name__ == "__main__":
    asyncio.run(main())
```

## 7. 总结

### 7.1 核心技术要点

1. **微服务架构设计**
   - 服务注册与发现
   - API网关统一入口
   - 负载均衡策略
   - 熔断器保护

2. **企业级安全**
   - 认证与授权系统
   - 数据加密传输
   - 权限细粒度控制
   - 令牌管理机制

3. **监控与运维**
   - 实时指标收集
   - 智能告警系统
   - 分布式日志追踪
   - 系统健康检查

4. **配置管理**
   - 动态配置更新
   - 多源配置支持
   - 敏感信息加密
   - 配置变更监听

### 7.2 最佳实践

1. **架构设计原则**
   - 高内聚低耦合
   - 单一职责原则
   - 开闭原则
   - 依赖倒置原则

2. **性能优化策略**
   - 连接池管理
   - 缓存策略设计
   - 异步处理机制
   - 资源合理分配

3. **安全防护措施**
   - 输入验证和过滤
   - SQL注入防护
   - XSS攻击防护
   - CSRF令牌验证

4. **运维监控体系**
   - 全链路追踪
   - 业务指标监控
   - 异常告警机制
   - 容量规划预警

### 7.3 扩展方向

1. **云原生部署**
   - Kubernetes集群部署
   - Docker容器化
   - Helm包管理
   - Istio服务网格

2. **数据处理增强**
   - 流式数据处理
   - 批量数据处理
   - 数据湖集成
   - 实时分析能力

3. **AI能力扩展**
   - 多模型集成
   - 模型版本管理
   - A/B测试框架
   - 模型性能监控

4. **国际化支持**
   - 多语言界面
   - 时区处理
   - 本地化配置
   - 文化适配性

通过本教程的学习，你已经掌握了构建企业级LangChain应用的核心技术和最佳实践。这些知识将帮助你在实际项目中设计和实现高可用、高性能、高安全性的AI应用系统。

### 1.3 API网关实现

```python
class APIGateway:
    """企业级API网关
    
    提供统一的API入口，包括路由、认证、限流、监控等功能
    """
    
    def __init__(self, service_registry: ServiceRegistry):
        self.service_registry = service_registry
        self.routes: Dict[str, Dict[str, Any]] = {}
        self.middleware_stack: List[Any] = []
        self.rate_limiters: Dict[str, Any] = {}
        self.logger = logging.getLogger(self.__class__.__name__)
        
    def add_route(self, path: str, service_type: ServiceType, 
                  methods: List[str] = None, 
                  auth_required: bool = True,
                  rate_limit: Optional[Dict[str, int]] = None):
        """添加路由规则"""
        if methods is None:
            methods = ['GET', 'POST']
            
        route_config = {
            'service_type': service_type,
            'methods': methods,
            'auth_required': auth_required,
            'rate_limit': rate_limit or {'requests': 100, 'window': 60},
            'created_at': datetime.now()
        }
        
        self.routes[path] = route_config
        self.logger.info(f"添加路由: {path} -> {service_type.value}")
    
    async def handle_request(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """处理API请求"""
        path = request_data.get('path', '')
        method = request_data.get('method', 'GET')
        headers = request_data.get('headers', {})
        
        # 查找匹配的路由
        route_config = self._find_matching_route(path)
        if not route_config:
            return {
                'status': 404,
                'error': 'Route not found',
                'path': path
            }
        
        # 检查HTTP方法
        if method not in route_config['methods']:
            return {
                'status': 405,
                'error': 'Method not allowed',
                'allowed_methods': route_config['methods']
            }
        
        # 执行中间件
        middleware_result = await self._execute_middleware(request_data, route_config)
        if middleware_result.get('status', 200) != 200:
            return middleware_result
        
        # 服务发现和负载均衡
        target_service = await self._select_target_service(route_config['service_type'])
        if not target_service:
            return {
                'status': 503,
                'error': 'Service unavailable',
                'service_type': route_config['service_type'].value
            }
        
        # 转发请求
        response = await self._forward_request(target_service, request_data)
        
        # 记录访问日志
        self._log_request(request_data, response, target_service)
        
        return response
    
    def _find_matching_route(self, path: str) -> Optional[Dict[str, Any]]:
        """查找匹配的路由"""
        # 精确匹配
        if path in self.routes:
            return self.routes[path]
        
        # 模式匹配（简化版）
        for route_path, config in self.routes.items():
            if self._path_matches(path, route_path):
                return config
        
        return None
    
    def _path_matches(self, request_path: str, route_path: str) -> bool:
        """路径匹配逻辑"""
        # 简化的路径匹配，支持通配符
        if '*' in route_path:
            prefix = route_path.split('*')[0]
            return request_path.startswith(prefix)
        return request_path == route_path
    
    async def _execute_middleware(self, request_data: Dict[str, Any], 
                                route_config: Dict[str, Any]) -> Dict[str, Any]:
        """执行中间件链"""
        # 认证中间件
        if route_config['auth_required']:
            auth_result = await self._authenticate_request(request_data)
            if not auth_result['success']:
                return {
                    'status': 401,
                    'error': 'Authentication failed',
                    'details': auth_result['error']
                }
        
        # 限流中间件
        rate_limit_result = await self._check_rate_limit(request_data, route_config)
        if not rate_limit_result['allowed']:
            return {
                'status': 429,
                'error': 'Rate limit exceeded',
                'retry_after': rate_limit_result['retry_after']
            }
        
        return {'status': 200}
    
    async def _authenticate_request(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """请求认证"""
        headers = request_data.get('headers', {})
        auth_header = headers.get('Authorization', '')
        
        if not auth_header.startswith('Bearer '):
            return {
                'success': False,
                'error': 'Missing or invalid authorization header'
            }
        
        token = auth_header[7:]  # 移除 'Bearer ' 前缀
        
        # 模拟token验证
        if self._validate_token(token):
            return {
                'success': True,
                'user_id': self._extract_user_id(token)
            }
        else:
            return {
                'success': False,
                'error': 'Invalid token'
            }
    
    def _validate_token(self, token: str) -> bool:
        """验证token（简化实现）"""
        # 实际实现中应该验证JWT token或查询认证服务
        return len(token) > 10 and token.startswith('valid_')
    
    def _extract_user_id(self, token: str) -> str:
        """从token提取用户ID"""
        # 简化实现
        return token.split('_')[-1] if '_' in token else 'unknown'
    
    async def _check_rate_limit(self, request_data: Dict[str, Any], 
                              route_config: Dict[str, Any]) -> Dict[str, Any]:
        """检查限流"""
        rate_limit = route_config['rate_limit']
        client_ip = request_data.get('client_ip', 'unknown')
        
        # 简化的限流实现
        current_time = datetime.now().timestamp()
        window_start = current_time - rate_limit['window']
        
        # 实际实现中应该使用Redis等外部存储
        limiter_key = f"{client_ip}:{route_config['service_type'].value}"
        
        if limiter_key not in self.rate_limiters:
            self.rate_limiters[limiter_key] = []
        
        # 清理过期的请求记录
        self.rate_limiters[limiter_key] = [
            timestamp for timestamp in self.rate_limiters[limiter_key]
            if timestamp > window_start
        ]
        
        # 检查是否超过限制
        if len(self.rate_limiters[limiter_key]) >= rate_limit['requests']:
            return {
                'allowed': False,
                'retry_after': rate_limit['window']
            }
        
        # 记录当前请求
        self.rate_limiters[limiter_key].append(current_time)
        
        return {'allowed': True}
    
    async def _select_target_service(self, service_type: ServiceType) -> Optional[ServiceConfig]:
        """选择目标服务（负载均衡）"""
        available_services = await self.service_registry.discover_services(service_type)
        
        if not available_services:
            return None
        
        # 简单的轮询负载均衡
        import random
        return random.choice(available_services)
    
    async def _forward_request(self, target_service: ServiceConfig, 
                             request_data: Dict[str, Any]) -> Dict[str, Any]:
        """转发请求到目标服务"""
        try:
            # 模拟HTTP请求转发
            target_url = f"http://{target_service.host}:{target_service.port}{request_data['path']}"
            
            # 实际实现中使用aiohttp等HTTP客户端
            response = {
                'status': 200,
                'data': {
                    'message': 'Request processed successfully',
                    'service': target_service.name,
                    'service_id': target_service.service_id,
                    'timestamp': datetime.now().isoformat()
                },
                'headers': {
                    'X-Service-Name': target_service.name,
                    'X-Service-Version': target_service.version
                }
            }
            
            return response
            
        except Exception as e:
            self.logger.error(f"请求转发失败: {e}")
            return {
                'status': 500,
                'error': 'Internal server error',
                'details': str(e)
            }
    
    def _log_request(self, request_data: Dict[str, Any], 
                    response: Dict[str, Any], 
                    target_service: ServiceConfig):
        """记录访问日志"""
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'method': request_data.get('method'),
            'path': request_data.get('path'),
            'client_ip': request_data.get('client_ip'),
            'status': response.get('status'),
            'target_service': target_service.service_id,
            'response_time': 0  # 实际实现中计算响应时间
        }
        
        self.logger.info(f"API请求: {log_entry}")
    
    def get_gateway_stats(self) -> Dict[str, Any]:
        """获取网关统计信息"""
        return {
            'routes_count': len(self.routes),
            'routes': {
                path: {
                    'service_type': config['service_type'].value,
                    'methods': config['methods'],
                    'auth_required': config['auth_required']
                }
                for path, config in self.routes.items()
            },
            'rate_limiters': len(self.rate_limiters)
        }
```