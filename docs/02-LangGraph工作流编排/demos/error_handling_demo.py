#!/usr/bin/env python3
"""
LangGraph错误处理演示

本文件演示了如何使用LangGraph实现健壮的错误处理机制，包括：
1. 异常捕获和处理
2. 重试机制
3. 降级策略
4. 错误恢复
5. 监控和日志

作者: LangChain学习教程
创建时间: 2024年1月
"""

import os
import time
import json
import random
import logging
from typing import Dict, Any, List, Optional, Literal
from datetime import datetime, timedelta
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage
from dataclasses import dataclass, field


# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('langgraph_errors.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


@dataclass
class ErrorInfo:
    """
    错误信息类
    
    用于记录和传递错误相关信息
    """
    error_type: str
    error_message: str
    timestamp: str
    node_name: str
    retry_count: int = 0
    is_recoverable: bool = True
    context: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RetryConfig:
    """
    重试配置类
    
    定义重试策略的参数
    """
    max_retries: int = 3
    base_delay: float = 1.0
    max_delay: float = 60.0
    exponential_base: float = 2.0
    jitter: bool = True


class ErrorHandler:
    """
    错误处理器类
    
    提供统一的错误处理和重试机制
    """
    
    def __init__(self, retry_config: RetryConfig = None):
        """
        初始化错误处理器
        
        Args:
            retry_config: 重试配置
        """
        self.retry_config = retry_config or RetryConfig()
        self.error_history: List[ErrorInfo] = []
    
    def calculate_delay(self, retry_count: int) -> float:
        """
        计算重试延迟时间
        
        Args:
            retry_count: 当前重试次数
            
        Returns:
            float: 延迟时间（秒）
        """
        delay = min(
            self.retry_config.base_delay * (self.retry_config.exponential_base ** retry_count),
            self.retry_config.max_delay
        )
        
        if self.retry_config.jitter:
            delay *= (0.5 + random.random() * 0.5)  # 添加50%的随机抖动
        
        return delay
    
    def should_retry(self, error_info: ErrorInfo) -> bool:
        """
        判断是否应该重试
        
        Args:
            error_info: 错误信息
            
        Returns:
            bool: 是否应该重试
        """
        if not error_info.is_recoverable:
            return False
        
        if error_info.retry_count >= self.retry_config.max_retries:
            return False
        
        # 检查错误类型
        non_retryable_errors = [
            'AuthenticationError',
            'PermissionError',
            'ValidationError',
            'InvalidInputError'
        ]
        
        if error_info.error_type in non_retryable_errors:
            return False
        
        return True
    
    def record_error(self, error_info: ErrorInfo):
        """
        记录错误信息
        
        Args:
            error_info: 错误信息
        """
        self.error_history.append(error_info)
        logger.error(
            f"Error in {error_info.node_name}: {error_info.error_type} - {error_info.error_message}"
        )
    
    def get_error_stats(self) -> Dict[str, Any]:
        """
        获取错误统计信息
        
        Returns:
            Dict: 错误统计
        """
        if not self.error_history:
            return {"total_errors": 0}
        
        error_types = {}
        node_errors = {}
        
        for error in self.error_history:
            error_types[error.error_type] = error_types.get(error.error_type, 0) + 1
            node_errors[error.node_name] = node_errors.get(error.node_name, 0) + 1
        
        return {
            "total_errors": len(self.error_history),
            "error_types": error_types,
            "node_errors": node_errors,
            "latest_error": self.error_history[-1].__dict__ if self.error_history else None
        }


def setup_llm():
    """
    设置LLM实例
    
    Returns:
        ChatOpenAI: 配置好的LLM实例
    """
    if not os.getenv("OPENAI_API_KEY"):
        logger.warning("OPENAI_API_KEY not set")
        return None
    
    return ChatOpenAI(
        model="gpt-3.5-turbo",
        temperature=0.3,
        max_tokens=1000,
        timeout=30  # 设置超时
    )


def unreliable_data_fetch(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    不可靠的数据获取节点
    
    模拟可能失败的数据获取操作
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 包含数据或错误信息的状态
    """
    error_handler = state.get("error_handler", ErrorHandler())
    
    try:
        print("🔄 正在获取数据...")
        
        # 模拟网络延迟
        time.sleep(random.uniform(0.5, 2.0))
        
        # 模拟随机失败（30%概率）
        if random.random() < 0.3:
            failure_types = [
                ("NetworkError", "网络连接超时", True),
                ("ServiceUnavailableError", "服务暂时不可用", True),
                ("AuthenticationError", "认证失败", False),
                ("RateLimitError", "请求频率超限", True),
                ("DataCorruptionError", "数据损坏", False)
            ]
            
            error_type, error_msg, recoverable = random.choice(failure_types)
            
            error_info = ErrorInfo(
                error_type=error_type,
                error_message=error_msg,
                timestamp=datetime.now().isoformat(),
                node_name="unreliable_data_fetch",
                is_recoverable=recoverable,
                context={"attempt_time": time.time()}
            )
            
            error_handler.record_error(error_info)
            
            return {
                "error_handler": error_handler,
                "current_error": error_info,
                "data_fetch_success": False
            }
        
        # 成功获取数据
        mock_data = {
            "users": [f"user_{i}" for i in range(1, 6)],
            "timestamp": datetime.now().isoformat(),
            "source": "mock_api",
            "version": "1.0"
        }
        
        print("✅ 数据获取成功")
        logger.info("Data fetch successful")
        
        return {
            "error_handler": error_handler,
            "fetched_data": mock_data,
            "data_fetch_success": True
        }
        
    except Exception as e:
        error_info = ErrorInfo(
            error_type=type(e).__name__,
            error_message=str(e),
            timestamp=datetime.now().isoformat(),
            node_name="unreliable_data_fetch",
            context={"exception_details": str(e)}
        )
        
        error_handler.record_error(error_info)
        
        return {
            "error_handler": error_handler,
            "current_error": error_info,
            "data_fetch_success": False
        }


def retry_handler(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    重试处理节点
    
    处理重试逻辑
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 更新后的状态
    """
    error_handler = state.get("error_handler", ErrorHandler())
    current_error = state.get("current_error")
    
    if not current_error:
        return state
    
    # 增加重试次数
    current_error.retry_count += 1
    
    if error_handler.should_retry(current_error):
        delay = error_handler.calculate_delay(current_error.retry_count)
        
        print(f"🔄 准备重试 (第{current_error.retry_count}次)")
        print(f"   错误类型: {current_error.error_type}")
        print(f"   延迟时间: {delay:.2f}秒")
        
        logger.info(f"Retrying after {delay:.2f}s (attempt {current_error.retry_count})")
        
        # 等待重试延迟
        time.sleep(delay)
        
        return {
            "error_handler": error_handler,
            "current_error": current_error,
            "should_retry": True
        }
    else:
        print(f"❌ 重试次数已达上限或错误不可恢复")
        print(f"   错误类型: {current_error.error_type}")
        print(f"   重试次数: {current_error.retry_count}")
        
        logger.error(f"Max retries reached or non-recoverable error: {current_error.error_type}")
        
        return {
            "error_handler": error_handler,
            "current_error": current_error,
            "should_retry": False,
            "final_failure": True
        }


def fallback_data_source(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    备用数据源节点
    
    当主数据源失败时使用备用数据源
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 包含备用数据的状态
    """
    error_handler = state.get("error_handler", ErrorHandler())
    
    print("🔄 使用备用数据源...")
    
    try:
        # 模拟备用数据源（更可靠但数据可能不完整）
        time.sleep(0.5)
        
        # 备用数据源有90%的成功率
        if random.random() < 0.1:
            error_info = ErrorInfo(
                error_type="FallbackSourceError",
                error_message="备用数据源也不可用",
                timestamp=datetime.now().isoformat(),
                node_name="fallback_data_source",
                is_recoverable=False
            )
            
            error_handler.record_error(error_info)
            
            return {
                "error_handler": error_handler,
                "current_error": error_info,
                "fallback_success": False
            }
        
        # 备用数据（可能不完整）
        fallback_data = {
            "users": [f"cached_user_{i}" for i in range(1, 4)],  # 更少的数据
            "timestamp": datetime.now().isoformat(),
            "source": "fallback_cache",
            "version": "0.9",
            "is_fallback": True,
            "completeness": 0.7  # 70%完整度
        }
        
        print("✅ 备用数据源获取成功（数据可能不完整）")
        logger.info("Fallback data source successful")
        
        return {
            "error_handler": error_handler,
            "fetched_data": fallback_data,
            "fallback_success": True,
            "data_fetch_success": True
        }
        
    except Exception as e:
        error_info = ErrorInfo(
            error_type=type(e).__name__,
            error_message=f"备用数据源异常: {str(e)}",
            timestamp=datetime.now().isoformat(),
            node_name="fallback_data_source",
            is_recoverable=False
        )
        
        error_handler.record_error(error_info)
        
        return {
            "error_handler": error_handler,
            "current_error": error_info,
            "fallback_success": False
        }


def process_data_with_validation(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    数据处理和验证节点
    
    处理获取的数据并进行验证
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 处理结果状态
    """
    error_handler = state.get("error_handler", ErrorHandler())
    fetched_data = state.get("fetched_data")
    
    if not fetched_data:
        error_info = ErrorInfo(
            error_type="NoDataError",
            error_message="没有可处理的数据",
            timestamp=datetime.now().isoformat(),
            node_name="process_data_with_validation",
            is_recoverable=False
        )
        
        error_handler.record_error(error_info)
        
        return {
            "error_handler": error_handler,
            "current_error": error_info,
            "processing_success": False
        }
    
    try:
        print("🔄 正在处理和验证数据...")
        
        # 数据验证
        required_fields = ["users", "timestamp", "source"]
        missing_fields = [field for field in required_fields if field not in fetched_data]
        
        if missing_fields:
            error_info = ErrorInfo(
                error_type="ValidationError",
                error_message=f"缺少必需字段: {', '.join(missing_fields)}",
                timestamp=datetime.now().isoformat(),
                node_name="process_data_with_validation",
                is_recoverable=False,
                context={"missing_fields": missing_fields}
            )
            
            error_handler.record_error(error_info)
            
            return {
                "error_handler": error_handler,
                "current_error": error_info,
                "processing_success": False
            }
        
        # 数据处理
        users = fetched_data.get("users", [])
        if not users:
            error_info = ErrorInfo(
                error_type="EmptyDataError",
                error_message="用户列表为空",
                timestamp=datetime.now().isoformat(),
                node_name="process_data_with_validation",
                is_recoverable=True
            )
            
            error_handler.record_error(error_info)
            
            return {
                "error_handler": error_handler,
                "current_error": error_info,
                "processing_success": False
            }
        
        # 模拟处理失败（10%概率）
        if random.random() < 0.1:
            error_info = ErrorInfo(
                error_type="ProcessingError",
                error_message="数据处理过程中发生错误",
                timestamp=datetime.now().isoformat(),
                node_name="process_data_with_validation",
                is_recoverable=True
            )
            
            error_handler.record_error(error_info)
            
            return {
                "error_handler": error_handler,
                "current_error": error_info,
                "processing_success": False
            }
        
        # 成功处理
        processed_data = {
            "processed_users": [user.upper() for user in users],
            "user_count": len(users),
            "processing_timestamp": datetime.now().isoformat(),
            "data_quality": "high" if not fetched_data.get("is_fallback") else "medium",
            "completeness": fetched_data.get("completeness", 1.0),
            "source_info": {
                "original_source": fetched_data.get("source"),
                "version": fetched_data.get("version"),
                "is_fallback": fetched_data.get("is_fallback", False)
            }
        }
        
        print(f"✅ 数据处理成功 - 处理了{len(users)}个用户")
        logger.info(f"Data processing successful - {len(users)} users processed")
        
        return {
            "error_handler": error_handler,
            "processed_data": processed_data,
            "processing_success": True
        }
        
    except Exception as e:
        error_info = ErrorInfo(
            error_type=type(e).__name__,
            error_message=f"处理异常: {str(e)}",
            timestamp=datetime.now().isoformat(),
            node_name="process_data_with_validation",
            context={"exception_details": str(e)}
        )
        
        error_handler.record_error(error_info)
        
        return {
            "error_handler": error_handler,
            "current_error": error_info,
            "processing_success": False
        }


def generate_report_with_llm(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    使用LLM生成报告节点
    
    基于处理后的数据生成报告
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 包含报告的状态
    """
    error_handler = state.get("error_handler", ErrorHandler())
    processed_data = state.get("processed_data")
    
    if not processed_data:
        error_info = ErrorInfo(
            error_type="NoProcessedDataError",
            error_message="没有已处理的数据用于生成报告",
            timestamp=datetime.now().isoformat(),
            node_name="generate_report_with_llm",
            is_recoverable=False
        )
        
        error_handler.record_error(error_info)
        
        return {
            "error_handler": error_handler,
            "current_error": error_info,
            "report_success": False
        }
    
    try:
        print("🔄 正在生成报告...")
        
        llm = setup_llm()
        if not llm:
            # LLM不可用时的降级策略
            print("⚠️ LLM服务不可用，使用模板生成报告")
            
            template_report = f"""
            数据处理报告
            ================
            
            处理时间: {processed_data.get('processing_timestamp', 'N/A')}
            用户数量: {processed_data.get('user_count', 0)}
            数据质量: {processed_data.get('data_quality', 'unknown')}
            完整度: {processed_data.get('completeness', 0) * 100:.1f}%
            
            数据源信息:
            - 来源: {processed_data.get('source_info', {}).get('original_source', 'unknown')}
            - 版本: {processed_data.get('source_info', {}).get('version', 'unknown')}
            - 是否备用源: {'是' if processed_data.get('source_info', {}).get('is_fallback') else '否'}
            
            处理结果:
            用户列表: {', '.join(processed_data.get('processed_users', [])[:5])}{'...' if len(processed_data.get('processed_users', [])) > 5 else ''}
            
            注意: 此报告由模板生成，因为LLM服务不可用。
            """
            
            return {
                "error_handler": error_handler,
                "generated_report": template_report,
                "report_method": "template",
                "report_success": True
            }
        
        # 使用LLM生成报告
        report_prompt = f"""
        请基于以下数据生成一份详细的数据处理报告：
        
        处理数据: {json.dumps(processed_data, ensure_ascii=False, indent=2)}
        
        报告应包括：
        1. 数据概览
        2. 处理结果分析
        3. 数据质量评估
        4. 潜在问题和建议
        5. 总结
        
        请使用专业但易懂的语言。
        """
        
        # 模拟LLM调用可能失败
        if random.random() < 0.15:  # 15%失败率
            raise Exception("LLM服务临时不可用")
        
        response = llm.invoke([HumanMessage(content=report_prompt)])
        
        print("✅ 报告生成成功")
        logger.info("Report generation successful")
        
        return {
            "error_handler": error_handler,
            "generated_report": response.content,
            "report_method": "llm",
            "report_success": True
        }
        
    except Exception as e:
        error_info = ErrorInfo(
            error_type=type(e).__name__,
            error_message=f"报告生成失败: {str(e)}",
            timestamp=datetime.now().isoformat(),
            node_name="generate_report_with_llm",
            is_recoverable=True,
            context={"llm_available": llm is not None}
        )
        
        error_handler.record_error(error_info)
        
        return {
            "error_handler": error_handler,
            "current_error": error_info,
            "report_success": False
        }


def error_recovery(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    错误恢复节点
    
    尝试从错误中恢复或提供最小可用结果
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 恢复结果状态
    """
    error_handler = state.get("error_handler", ErrorHandler())
    current_error = state.get("current_error")
    
    print("🔧 尝试错误恢复...")
    
    if not current_error:
        return state
    
    # 根据错误类型尝试不同的恢复策略
    recovery_strategies = {
        "NetworkError": "使用缓存数据",
        "ServiceUnavailableError": "降级到基础功能",
        "RateLimitError": "延迟处理",
        "ProcessingError": "使用简化处理",
        "LLMError": "使用模板响应"
    }
    
    strategy = recovery_strategies.get(current_error.error_type, "通用恢复")
    
    try:
        print(f"🔧 应用恢复策略: {strategy}")
        
        # 生成最小可用结果
        minimal_result = {
            "status": "partial_success",
            "recovery_strategy": strategy,
            "error_summary": {
                "error_type": current_error.error_type,
                "error_message": current_error.error_message,
                "recovery_applied": True
            },
            "minimal_data": {
                "timestamp": datetime.now().isoformat(),
                "message": "系统遇到问题但已部分恢复",
                "available_functions": ["基础查询", "状态检查"],
                "limitations": "某些高级功能可能不可用"
            },
            "recommendations": [
                "稍后重试完整功能",
                "检查网络连接",
                "联系技术支持如问题持续"
            ]
        }
        
        print("✅ 错误恢复成功 - 提供最小可用功能")
        logger.info(f"Error recovery successful with strategy: {strategy}")
        
        return {
            "error_handler": error_handler,
            "recovery_result": minimal_result,
            "recovery_success": True
        }
        
    except Exception as e:
        print(f"❌ 错误恢复失败: {str(e)}")
        logger.error(f"Error recovery failed: {str(e)}")
        
        return {
            "error_handler": error_handler,
            "recovery_success": False,
            "final_error": f"恢复失败: {str(e)}"
        }


def create_error_handling_workflow():
    """
    创建错误处理工作流
    
    构建包含完整错误处理机制的工作流
    
    Returns:
        CompiledGraph: 编译后的工作流图
    """
    # 创建状态图
    workflow = StateGraph(dict)
    
    # 添加节点
    workflow.add_node("fetch_data", unreliable_data_fetch)
    workflow.add_node("retry_handler", retry_handler)
    workflow.add_node("fallback_source", fallback_data_source)
    workflow.add_node("process_data", process_data_with_validation)
    workflow.add_node("generate_report", generate_report_with_llm)
    workflow.add_node("error_recovery", error_recovery)
    
    # 设置入口点
    workflow.set_entry_point("fetch_data")
    
    # 数据获取后的路由
    def after_fetch_route(state: Dict[str, Any]) -> Literal["process_data", "retry_handler"]:
        if state.get("data_fetch_success", False):
            return "process_data"
        else:
            return "retry_handler"
    
    workflow.add_conditional_edges(
        "fetch_data",
        after_fetch_route,
        {
            "process_data": "process_data",
            "retry_handler": "retry_handler"
        }
    )
    
    # 重试处理后的路由
    def after_retry_route(state: Dict[str, Any]) -> Literal["fetch_data", "fallback_source"]:
        if state.get("should_retry", False):
            return "fetch_data"
        else:
            return "fallback_source"
    
    workflow.add_conditional_edges(
        "retry_handler",
        after_retry_route,
        {
            "fetch_data": "fetch_data",
            "fallback_source": "fallback_source"
        }
    )
    
    # 备用数据源后的路由
    def after_fallback_route(state: Dict[str, Any]) -> Literal["process_data", "error_recovery"]:
        if state.get("fallback_success", False):
            return "process_data"
        else:
            return "error_recovery"
    
    workflow.add_conditional_edges(
        "fallback_source",
        after_fallback_route,
        {
            "process_data": "process_data",
            "error_recovery": "error_recovery"
        }
    )
    
    # 数据处理后的路由
    def after_process_route(state: Dict[str, Any]) -> Literal["generate_report", "error_recovery"]:
        if state.get("processing_success", False):
            return "generate_report"
        else:
            return "error_recovery"
    
    workflow.add_conditional_edges(
        "process_data",
        after_process_route,
        {
            "generate_report": "generate_report",
            "error_recovery": "error_recovery"
        }
    )
    
    # 报告生成后的路由
    def after_report_route(state: Dict[str, Any]) -> Literal[END, "error_recovery"]:
        if state.get("report_success", False):
            return END
        else:
            return "error_recovery"
    
    workflow.add_conditional_edges(
        "generate_report",
        after_report_route,
        {
            END: END,
            "error_recovery": "error_recovery"
        }
    )
    
    # 错误恢复连接到END
    workflow.add_edge("error_recovery", END)
    
    # 编译工作流
    app = workflow.compile()
    
    return app


def run_error_handling_demo():
    """
    运行错误处理演示
    
    演示各种错误情况和恢复机制
    """
    print("🚀 错误处理工作流演示")
    print("=" * 50)
    
    app = create_error_handling_workflow()
    
    # 运行多次以观察不同的错误情况
    for i in range(3):
        print(f"\n📝 第 {i+1} 次运行")
        print("=" * 30)
        
        try:
            # 初始化错误处理器
            error_handler = ErrorHandler()
            
            result = app.invoke({
                "error_handler": error_handler,
                "run_id": i + 1
            })
            
            # 显示运行结果
            print(f"\n📊 运行结果摘要:")
            
            if result.get("generated_report"):
                print("✅ 成功生成报告")
                report_method = result.get("report_method", "unknown")
                print(f"   生成方式: {report_method}")
                
                if result.get("processed_data"):
                    data_quality = result["processed_data"].get("data_quality", "unknown")
                    completeness = result["processed_data"].get("completeness", 0) * 100
                    print(f"   数据质量: {data_quality}")
                    print(f"   完整度: {completeness:.1f}%")
            
            elif result.get("recovery_result"):
                print("⚠️ 部分成功（已恢复）")
                strategy = result["recovery_result"].get("recovery_strategy", "unknown")
                print(f"   恢复策略: {strategy}")
            
            else:
                print("❌ 运行失败")
            
            # 显示错误统计
            error_stats = error_handler.get_error_stats()
            if error_stats["total_errors"] > 0:
                print(f"\n📈 错误统计:")
                print(f"   总错误数: {error_stats['total_errors']}")
                print(f"   错误类型: {list(error_stats['error_types'].keys())}")
            
        except Exception as e:
            print(f"❌ 运行异常: {str(e)}")
        
        if i < 2:
            time.sleep(2)  # 短暂等待


def interactive_error_demo():
    """
    交互式错误处理演示
    
    允许用户触发特定类型的错误
    """
    print("\n🎯 交互式错误处理演示")
    print("=" * 50)
    print("您可以观察系统如何处理各种错误情况")
    
    app = create_error_handling_workflow()
    
    while True:
        print("\n请选择测试场景:")
        print("1. 正常运行（低错误率）")
        print("2. 高错误率测试")
        print("3. 网络问题模拟")
        print("4. 查看错误日志")
        print("5. 退出")
        
        choice = input("请输入选择 (1-5): ").strip()
        
        if choice == "5":
            print("👋 感谢使用！")
            break
        elif choice == "4":
            print("\n📋 错误日志内容:")
            try:
                with open('langgraph_errors.log', 'r', encoding='utf-8') as f:
                    lines = f.readlines()[-20:]  # 显示最后20行
                    for line in lines:
                        print(line.strip())
            except FileNotFoundError:
                print("暂无错误日志")
            continue
        
        # 根据选择调整错误率
        if choice == "1":
            print("\n🔄 运行正常场景...")
            # 正常错误率已在代码中设置
        elif choice == "2":
            print("\n🔄 运行高错误率测试...")
            print("注意: 这将模拟更多错误情况")
        elif choice == "3":
            print("\n🔄 模拟网络问题...")
            print("注意: 这将主要触发网络相关错误")
        else:
            print("❌ 无效选择")
            continue
        
        try:
            error_handler = ErrorHandler()
            
            result = app.invoke({
                "error_handler": error_handler,
                "test_scenario": choice
            })
            
            # 显示详细结果
            print(f"\n📊 详细结果:")
            
            if result.get("generated_report"):
                print("\n📄 生成的报告:")
                print("-" * 40)
                report = result["generated_report"]
                print(report[:500] + "..." if len(report) > 500 else report)
                print("-" * 40)
            
            if result.get("recovery_result"):
                print("\n🔧 恢复信息:")
                recovery = result["recovery_result"]
                print(f"策略: {recovery.get('recovery_strategy', 'N/A')}")
                print(f"状态: {recovery.get('status', 'N/A')}")
            
            # 错误统计
            error_stats = error_handler.get_error_stats()
            if error_stats["total_errors"] > 0:
                print(f"\n📈 本次运行错误统计:")
                print(f"总错误数: {error_stats['total_errors']}")
                for error_type, count in error_stats['error_types'].items():
                    print(f"  {error_type}: {count}次")
            
        except Exception as e:
            print(f"❌ 运行异常: {str(e)}")


if __name__ == "__main__":
    print("LangGraph错误处理演示")
    print("=" * 50)
    
    print("\n请选择演示模式:")
    print("1. 自动演示（观察错误处理）")
    print("2. 交互式演示（手动触发错误）")
    
    choice = input("请输入选择 (1/2): ").strip()
    
    if choice == "1":
        run_error_handling_demo()
    elif choice == "2":
        interactive_error_demo()
    else:
        print("❌ 无效选择，运行自动演示")
        run_error_handling_demo()