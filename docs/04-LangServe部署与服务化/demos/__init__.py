# -*- coding: utf-8 -*-
"""
LangServe部署与服务化演示包

本包提供了LangServe部署与服务化的完整演示代码，包括：
- LangServe入门和基础使用
- 服务架构设计和最佳实践
- 链式服务部署和容器化
- 性能优化与扩展策略
- 监控与运维体系

作者: LangChain教程团队
版本: 1.0.0
"""

__version__ = "1.0.0"
__author__ = "LangChain教程团队"

# 导入各个演示模块
try:
    from .langserve_basics_demo import (
        LangServeBasicsDemo,
        ServiceConfig,
        ServiceType,
        ResponseFormat,
        AuthMethod
    )
except ImportError:
    pass

try:
    from .service_architecture_demo import (
        ServiceArchitectureDemo,
        ServicePattern,
        CommunicationPattern,
        DataConsistency
    )
except ImportError:
    pass

try:
    from .chain_deployment_demo import (
        ChainDeploymentDemo,
        DeploymentStrategy,
        ContainerConfig,
        KubernetesConfig
    )
except ImportError:
    pass

try:
    from .performance_optimization_demo import (
        PerformanceOptimizationDemo,
        MetricType as PerfMetricType,
        ScalingStrategy,
        LoadBalancingAlgorithm,
        CacheStrategy,
        OptimizationTechnique
    )
except ImportError:
    pass

try:
    from .monitoring_operations_demo import (
        MonitoringOperationsDemo,
        MetricType as MonitoringMetricType,
        AlertLevel,
        ServiceStatus,
        Metric,
        Alert,
        HealthCheck
    )
except ImportError:
    pass

# 导出的主要类和函数
__all__ = [
    # 基础演示
    "LangServeBasicsDemo",
    "ServiceConfig",
    "ServiceType",
    "ResponseFormat",
    "AuthMethod",
    
    # 架构设计演示
    "ServiceArchitectureDemo",
    "ServicePattern",
    "CommunicationPattern",
    "DataConsistency",
    
    # 部署演示
    "ChainDeploymentDemo",
    "DeploymentStrategy",
    "ContainerConfig",
    "KubernetesConfig",
    
    # 性能优化演示
    "PerformanceOptimizationDemo",
    "CacheStrategy",
    "LoadBalancingAlgorithm",
    "ScalingStrategy",
    "OptimizationTechnique",
    
    # 监控运维演示
    "MonitoringOperationsDemo",
    "MetricType",
    "AlertLevel",
    "ServiceStatus",
    "Metric",
    "Alert",
    "HealthCheck",
    
    # 工具函数
    "get_demo_info",
    "list_available_demos",
    "get_demos_by_category"
]


def get_demo_info() -> dict:
    """
    获取演示信息
    
    Returns:
        dict: 包含所有演示模块信息的字典
    """
    return {
        "package": "LangServe部署与服务化演示",
        "version": __version__,
        "author": __author__,
        "demos": {
            "langserve_basics": {
                "name": "LangServe入门演示",
                "description": "演示LangServe的基础概念、安装配置和第一个应用",
                "features": [
                    "服务配置管理",
                    "API接口设计",
                    "客户端集成",
                    "认证和安全"
                ]
            },
            "service_architecture": {
                "name": "服务架构设计演示",
                "description": "演示微服务架构设计原则和最佳实践",
                "features": [
                    "微服务架构模式",
                    "RESTful API设计",
                    "GraphQL实现",
                    "服务间通信"
                ]
            },
            "chain_deployment": {
                "name": "链式服务部署演示",
                "description": "演示链式服务的容器化和集群部署",
                "features": [
                    "Docker容器化",
                    "Kubernetes部署",
                    "配置管理",
                    "服务发现"
                ]
            },
            "performance_optimization": {
                "name": "性能优化与扩展",
                "description": "演示LangServe应用的性能优化和扩展策略",
                "class": "PerformanceOptimizationDemo",
                "category": "优化扩展",
                "difficulty": "高级",
                "features": [
                    "指标收集",
                    "自动扩缩容",
                    "负载均衡",
                    "缓存优化",
                    "性能调优"
                ]
            },
            "monitoring_operations": {
                "name": "监控与运维",
                "description": "演示LangServe应用的监控、日志、告警和运维功能",
                "class": "MonitoringOperationsDemo",
                "category": "监控运维",
                "difficulty": "高级",
                "features": [
                    "指标监控",
                    "告警系统",
                    "健康检查",
                    "日志管理",
                    "故障排除"
                ]
            }
        }
    }


def list_available_demos() -> list:
    """
    列出所有可用的演示
    
    Returns:
        list: 演示名称列表
    """
    demo_info = get_demo_info()
    return list(demo_info["demos"].keys())


def get_demos_by_category(category: str) -> list:
    """
    根据类别获取演示
    
    Args:
        category: 演示类别
        
    Returns:
        list: 该类别下的演示列表
    """
    category_mapping = {
        "基础入门": ["langserve_basics"],
        "架构设计": ["service_architecture"],
        "部署运维": ["chain_deployment", "monitoring_operations"],
        "性能优化": ["performance_optimization"],
        "全部": list_available_demos()
    }
    
    return category_mapping.get(category, [])


if __name__ == "__main__":
    # 打印包信息
    info = get_demo_info()
    print(f"📦 {info['package']} v{info['version']}")
    print(f"👨‍💻 作者: {info['author']}")
    print("\n🎯 可用演示:")
    
    for demo_key, demo_info in info["demos"].items():
        print(f"\n🔹 {demo_info['name']}")
        print(f"   📝 {demo_info['description']}")
        print(f"   ✨ 特性: {', '.join(demo_info['features'])}")