#!/usr/bin/env python3
"""
LangChain进阶应用演示包

本包包含LangChain进阶特性和企业级应用的完整演示代码，涵盖：

高级特性演示：
- custom_components_demo: 自定义组件开发演示
- advanced_prompting_demo: 高级提示工程演示
- complex_rag_demo: 复杂RAG系统演示
- multimodal_demo: 多模态应用演示
- streaming_demo: 流式处理演示

企业级应用演示：
- enterprise_rag_demo: 企业级RAG架构演示
- multi_tenant_demo: 多租户系统演示
- security_demo: 安全与权限控制演示
- monitoring_demo: 性能监控与优化演示
- observability_demo: 可观测性与日志演示

专业应用场景演示：
- finance_demo: 金融领域应用演示
- healthcare_demo: 医疗健康应用演示
- education_demo: 教育培训应用演示
- legal_demo: 法律文档处理演示
- research_demo: 科研数据分析演示

作者: LangChain学习教程
版本: 1.0.0
创建时间: 2024年1月
"""

__version__ = "1.0.0"
__author__ = "LangChain学习教程"

# 高级特性演示模块
from .custom_components_demo import (
    CustomLLMDemo,
    CustomChainDemo,
    CustomToolDemo,
    ComponentRegistryDemo
)

from .advanced_prompting_demo import (
    PromptTemplateDemo,
    FewShotPromptDemo,
    ChainOfThoughtDemo,
    PromptOptimizationDemo
)

from .complex_rag_demo import (
    AdvancedRAGDemo,
    HybridRetrievalDemo,
    RerankingDemo,
    RAGOptimizationDemo
)

from .multimodal_demo import (
    MultiModalRAGDemo,
    ImageAnalysisDemo,
    VideoProcessingDemo,
    AudioTranscriptionDemo
)

from .streaming_demo import (
    StreamingChatDemo,
    RealTimeRAGDemo,
    AsyncProcessingDemo,
    WebSocketDemo
)

# 企业级应用演示模块
from .enterprise_rag_demo import (
    EnterpriseRAGArchitecture,
    ScalableVectorStore,
    DistributedRetrieval,
    CacheOptimization
)

from .multi_tenant_demo import (
    MultiTenantSystem,
    TenantIsolation,
    ResourceManagement,
    BillingIntegration
)

from .security_demo import (
    AuthenticationDemo,
    AuthorizationDemo,
    DataEncryptionDemo,
    AuditLoggingDemo
)

from .monitoring_demo import (
    PerformanceMonitor,
    MetricsCollector,
    AlertingSystem,
    DashboardDemo
)

from .observability_demo import (
    TracingDemo,
    LoggingDemo,
    MetricsDemo,
    DebugToolsDemo
)

# 专业应用场景演示模块
from .finance_demo import (
    FinancialRAGDemo,
    RiskAnalysisDemo,
    ComplianceCheckDemo,
    TradingAssistantDemo
)

from .healthcare_demo import (
    MedicalRAGDemo,
    DiagnosisAssistantDemo,
    DrugInteractionDemo,
    PatientDataDemo
)

from .education_demo import (
    EducationalRAGDemo,
    PersonalizedLearningDemo,
    AssessmentDemo,
    ContentGenerationDemo
)

from .legal_demo import (
    LegalRAGDemo,
    ContractAnalysisDemo,
    CaseResearchDemo,
    ComplianceDemo
)

from .research_demo import (
    ResearchRAGDemo,
    PaperAnalysisDemo,
    DataVisualizationDemo,
    CollaborationDemo
)

# 导出所有演示类
__all__ = [
    # 高级特性
    "CustomLLMDemo",
    "CustomChainDemo", 
    "CustomToolDemo",
    "ComponentRegistryDemo",
    "PromptTemplateDemo",
    "FewShotPromptDemo",
    "ChainOfThoughtDemo",
    "PromptOptimizationDemo",
    "AdvancedRAGDemo",
    "HybridRetrievalDemo",
    "RerankingDemo",
    "RAGOptimizationDemo",
    "MultiModalRAGDemo",
    "ImageAnalysisDemo",
    "VideoProcessingDemo",
    "AudioTranscriptionDemo",
    "StreamingChatDemo",
    "RealTimeRAGDemo",
    "AsyncProcessingDemo",
    "WebSocketDemo",
    
    # 企业级应用
    "EnterpriseRAGArchitecture",
    "ScalableVectorStore",
    "DistributedRetrieval",
    "CacheOptimization",
    "MultiTenantSystem",
    "TenantIsolation",
    "ResourceManagement",
    "BillingIntegration",
    "AuthenticationDemo",
    "AuthorizationDemo",
    "DataEncryptionDemo",
    "AuditLoggingDemo",
    "PerformanceMonitor",
    "MetricsCollector",
    "AlertingSystem",
    "DashboardDemo",
    "TracingDemo",
    "LoggingDemo",
    "MetricsDemo",
    "DebugToolsDemo",
    
    # 专业应用场景
    "FinancialRAGDemo",
    "RiskAnalysisDemo",
    "ComplianceCheckDemo",
    "TradingAssistantDemo",
    "MedicalRAGDemo",
    "DiagnosisAssistantDemo",
    "DrugInteractionDemo",
    "PatientDataDemo",
    "EducationalRAGDemo",
    "PersonalizedLearningDemo",
    "AssessmentDemo",
    "ContentGenerationDemo",
    "LegalRAGDemo",
    "ContractAnalysisDemo",
    "CaseResearchDemo",
    "ComplianceDemo",
    "ResearchRAGDemo",
    "PaperAnalysisDemo",
    "DataVisualizationDemo",
    "CollaborationDemo"
]


def get_demo_info():
    """
    获取所有演示模块的信息
    
    Returns:
        Dict: 演示模块信息字典
    """
    return {
        "package": "LangChain进阶应用演示",
        "version": __version__,
        "author": __author__,
        "categories": {
            "高级特性": [
                "自定义组件开发",
                "高级提示工程", 
                "复杂RAG系统",
                "多模态应用",
                "流式处理"
            ],
            "企业级应用": [
                "企业级RAG架构",
                "多租户系统",
                "安全与权限控制",
                "性能监控与优化",
                "可观测性与日志"
            ],
            "专业应用场景": [
                "金融领域应用",
                "医疗健康应用",
                "教育培训应用",
                "法律文档处理",
                "科研数据分析"
            ]
        },
        "total_demos": len(__all__),
        "description": "完整的LangChain进阶特性和企业级应用演示集合"
    }


def list_available_demos():
    """
    列出所有可用的演示
    
    Returns:
        List[str]: 可用演示列表
    """
    return __all__


def get_demo_by_category(category: str):
    """
    根据类别获取演示列表
    
    Args:
        category: 演示类别
        
    Returns:
        List[str]: 该类别下的演示列表
    """
    category_mapping = {
        "高级特性": [
            "CustomLLMDemo", "CustomChainDemo", "CustomToolDemo", "ComponentRegistryDemo",
            "PromptTemplateDemo", "FewShotPromptDemo", "ChainOfThoughtDemo", "PromptOptimizationDemo",
            "AdvancedRAGDemo", "HybridRetrievalDemo", "RerankingDemo", "RAGOptimizationDemo",
            "MultiModalRAGDemo", "ImageAnalysisDemo", "VideoProcessingDemo", "AudioTranscriptionDemo",
            "StreamingChatDemo", "RealTimeRAGDemo", "AsyncProcessingDemo", "WebSocketDemo"
        ],
        "企业级应用": [
            "EnterpriseRAGArchitecture", "ScalableVectorStore", "DistributedRetrieval", "CacheOptimization",
            "MultiTenantSystem", "TenantIsolation", "ResourceManagement", "BillingIntegration",
            "AuthenticationDemo", "AuthorizationDemo", "DataEncryptionDemo", "AuditLoggingDemo",
            "PerformanceMonitor", "MetricsCollector", "AlertingSystem", "DashboardDemo",
            "TracingDemo", "LoggingDemo", "MetricsDemo", "DebugToolsDemo"
        ],
        "专业应用场景": [
            "FinancialRAGDemo", "RiskAnalysisDemo", "ComplianceCheckDemo", "TradingAssistantDemo",
            "MedicalRAGDemo", "DiagnosisAssistantDemo", "DrugInteractionDemo", "PatientDataDemo",
            "EducationalRAGDemo", "PersonalizedLearningDemo", "AssessmentDemo", "ContentGenerationDemo",
            "LegalRAGDemo", "ContractAnalysisDemo", "CaseResearchDemo", "ComplianceDemo",
            "ResearchRAGDemo", "PaperAnalysisDemo", "DataVisualizationDemo", "CollaborationDemo"
        ]
    }
    
    return category_mapping.get(category, [])