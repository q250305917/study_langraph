#!/usr/bin/env python3
"""
LangGraph实战项目演示

本文件演示了使用LangGraph构建真实世界的应用项目，包括：
1. 智能客服系统
2. 内容审核工作流
3. 数据处理管道
4. 自动化报告生成
5. 多模态内容处理

作者: LangChain学习教程
创建时间: 2024年1月
"""

import os
import json
import time
import random
import hashlib
from typing import Dict, Any, List, Optional, Literal, Union
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage, AIMessage, SystemMessage
from langchain.prompts import ChatPromptTemplate


def setup_llm():
    """
    设置LLM实例
    
    Returns:
        ChatOpenAI: 配置好的LLM实例
    """
    if not os.getenv("OPENAI_API_KEY"):
        print("警告: 未设置OPENAI_API_KEY环境变量")
        return None
    
    return ChatOpenAI(
        model="gpt-3.5-turbo",
        temperature=0.3,
        max_tokens=1500
    )


class Priority(Enum):
    """
    优先级枚举
    """
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class ContentType(Enum):
    """
    内容类型枚举
    """
    TEXT = "text"
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"
    DOCUMENT = "document"


class ProcessingStatus(Enum):
    """
    处理状态枚举
    """
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    REQUIRES_HUMAN = "requires_human"


@dataclass
class CustomerTicket:
    """
    客服工单数据结构
    """
    id: str
    customer_id: str
    subject: str
    description: str
    category: str = "general"
    priority: Priority = Priority.MEDIUM
    status: ProcessingStatus = ProcessingStatus.PENDING
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    resolution: Optional[str] = None
    agent_notes: List[str] = field(default_factory=list)
    customer_satisfaction: Optional[int] = None


@dataclass
class ContentItem:
    """
    内容项数据结构
    """
    id: str
    content: str
    content_type: ContentType
    source: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    moderation_result: Optional[Dict[str, Any]] = None
    processing_status: ProcessingStatus = ProcessingStatus.PENDING
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    processed_at: Optional[str] = None


@dataclass
class DataRecord:
    """
    数据记录结构
    """
    id: str
    raw_data: Dict[str, Any]
    processed_data: Optional[Dict[str, Any]] = None
    validation_errors: List[str] = field(default_factory=list)
    processing_status: ProcessingStatus = ProcessingStatus.PENDING
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    processed_at: Optional[str] = None


# ==================== 智能客服系统 ====================

def ticket_classification_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    工单分类节点
    
    对客服工单进行自动分类和优先级评估
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 更新后的状态
    """
    ticket = state.get("ticket")
    if not ticket:
        return {"error": "未找到工单信息"}
    
    print(f"🎫 正在分析工单: {ticket.subject}")
    
    # 模拟分类逻辑
    classification_rules = {
        "技术支持": ["bug", "错误", "故障", "无法", "不能", "问题", "异常"],
        "账户问题": ["登录", "密码", "账户", "注册", "验证", "权限"],
        "订单咨询": ["订单", "支付", "退款", "发货", "物流", "配送"],
        "产品咨询": ["功能", "使用", "操作", "教程", "指南", "说明"],
        "投诉建议": ["投诉", "建议", "意见", "反馈", "改进", "不满"]
    }
    
    # 优先级关键词
    priority_keywords = {
        Priority.URGENT: ["紧急", "严重", "无法使用", "系统崩溃", "数据丢失"],
        Priority.HIGH: ["重要", "影响", "阻塞", "无法工作", "客户投诉"],
        Priority.MEDIUM: ["一般", "咨询", "了解", "请问"],
        Priority.LOW: ["建议", "优化", "改进", "未来"]
    }
    
    # 分类
    content = f"{ticket.subject} {ticket.description}".lower()
    
    # 确定类别
    category_scores = {}
    for category, keywords in classification_rules.items():
        score = sum(1 for keyword in keywords if keyword in content)
        if score > 0:
            category_scores[category] = score
    
    if category_scores:
        ticket.category = max(category_scores, key=category_scores.get)
    else:
        ticket.category = "其他"
    
    # 确定优先级
    for priority, keywords in priority_keywords.items():
        if any(keyword in content for keyword in keywords):
            ticket.priority = priority
            break
    
    # 添加分类说明
    classification_note = f"自动分类: {ticket.category}, 优先级: {ticket.priority.value}"
    ticket.agent_notes.append(classification_note)
    ticket.updated_at = datetime.now().isoformat()
    
    print(f"📋 分类结果: {ticket.category} (优先级: {ticket.priority.value})")
    
    return {
        "ticket": ticket,
        "classification_completed": True
    }


def knowledge_base_search_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    知识库搜索节点
    
    在知识库中搜索相关解决方案
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 更新后的状态
    """
    ticket = state.get("ticket")
    if not ticket:
        return {"error": "未找到工单信息"}
    
    print(f"🔍 搜索知识库解决方案...")
    
    # 模拟知识库
    knowledge_base = {
        "技术支持": [
            {
                "title": "常见登录问题解决方案",
                "solution": "1. 清除浏览器缓存\n2. 检查网络连接\n3. 重置密码\n4. 联系技术支持",
                "confidence": 0.85
            },
            {
                "title": "系统错误代码说明",
                "solution": "根据错误代码查看对应解决方案：\n- E001: 网络连接问题\n- E002: 权限不足\n- E003: 数据格式错误",
                "confidence": 0.75
            }
        ],
        "账户问题": [
            {
                "title": "账户安全设置指南",
                "solution": "1. 启用两步验证\n2. 定期更换密码\n3. 检查登录记录\n4. 设置安全问题",
                "confidence": 0.90
            }
        ],
        "订单咨询": [
            {
                "title": "订单状态查询方法",
                "solution": "1. 登录账户查看订单\n2. 使用订单号查询\n3. 联系客服获取状态\n4. 查看物流信息",
                "confidence": 0.80
            }
        ],
        "产品咨询": [
            {
                "title": "产品功能使用教程",
                "solution": "请参考产品文档或观看视频教程：\n1. 基础功能介绍\n2. 高级功能使用\n3. 常见问题解答",
                "confidence": 0.70
            }
        ]
    }
    
    # 搜索相关解决方案
    solutions = knowledge_base.get(ticket.category, [])
    
    # 模拟搜索延迟
    time.sleep(random.uniform(0.5, 1.5))
    
    if solutions:
        best_solution = max(solutions, key=lambda x: x["confidence"])
        
        search_note = f"找到相关解决方案: {best_solution['title']} (置信度: {best_solution['confidence']:.2f})"
        ticket.agent_notes.append(search_note)
        
        print(f"✅ 找到解决方案: {best_solution['title']}")
        
        return {
            "ticket": ticket,
            "suggested_solution": best_solution,
            "knowledge_search_completed": True
        }
    else:
        print(f"❌ 未找到相关解决方案")
        return {
            "ticket": ticket,
            "suggested_solution": None,
            "knowledge_search_completed": True
        }


def response_generation_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    回复生成节点
    
    生成客服回复内容
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 更新后的状态
    """
    ticket = state.get("ticket")
    suggested_solution = state.get("suggested_solution")
    
    if not ticket:
        return {"error": "未找到工单信息"}
    
    print(f"✍️ 生成客服回复...")
    
    # 生成回复模板
    if suggested_solution:
        response_template = f"""
亲爱的客户，您好！

感谢您联系我们的客服。关于您提到的"{ticket.subject}"问题，我们为您提供以下解决方案：

{suggested_solution['solution']}

如果以上方案无法解决您的问题，请随时联系我们，我们将为您提供进一步的帮助。

祝您使用愉快！
客服团队
        """.strip()
    else:
        response_template = f"""
亲爱的客户，您好！

感谢您联系我们的客服。关于您提到的"{ticket.subject}"问题，我们已经收到并正在处理中。

我们的技术团队将在24小时内为您提供详细的解决方案。在此期间，如果您有任何紧急问题，请直接拨打我们的客服热线。

感谢您的耐心等待！
客服团队
        """.strip()
    
    # 模拟生成延迟
    time.sleep(random.uniform(1.0, 2.0))
    
    # 更新工单状态
    ticket.resolution = response_template
    ticket.status = ProcessingStatus.COMPLETED
    ticket.updated_at = datetime.now().isoformat()
    
    response_note = "已生成客服回复"
    ticket.agent_notes.append(response_note)
    
    print(f"✅ 回复生成完成")
    
    return {
        "ticket": ticket,
        "response_generated": True,
        "final_response": response_template
    }


def create_customer_service_workflow():
    """
    创建智能客服工作流
    
    Returns:
        CompiledGraph: 编译后的工作流图
    """
    workflow = StateGraph(dict)
    
    # 添加节点
    workflow.add_node("classification", ticket_classification_node)
    workflow.add_node("knowledge_search", knowledge_base_search_node)
    workflow.add_node("response_generation", response_generation_node)
    
    # 设置入口点
    workflow.set_entry_point("classification")
    
    # 添加边
    workflow.add_edge("classification", "knowledge_search")
    workflow.add_edge("knowledge_search", "response_generation")
    workflow.add_edge("response_generation", END)
    
    return workflow.compile()


# ==================== 内容审核工作流 ====================

def content_analysis_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    内容分析节点
    
    分析内容的基本属性和特征
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 更新后的状态
    """
    content_item = state.get("content_item")
    if not content_item:
        return {"error": "未找到内容项"}
    
    print(f"🔍 分析内容: {content_item.id}")
    
    # 模拟内容分析
    analysis_result = {
        "word_count": len(content_item.content.split()) if content_item.content_type == ContentType.TEXT else 0,
        "language": "zh-CN",  # 模拟语言检测
        "sentiment": random.choice(["positive", "neutral", "negative"]),
        "topics": random.sample(["科技", "娱乐", "体育", "政治", "经济", "文化"], k=random.randint(1, 3)),
        "complexity_score": random.uniform(0.3, 0.9)
    }
    
    # 模拟分析延迟
    time.sleep(random.uniform(0.5, 1.0))
    
    content_item.metadata.update(analysis_result)
    content_item.processing_status = ProcessingStatus.PROCESSING
    
    print(f"📊 分析完成: 情感={analysis_result['sentiment']}, 主题={analysis_result['topics']}")
    
    return {
        "content_item": content_item,
        "analysis_result": analysis_result,
        "analysis_completed": True
    }


def moderation_check_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    内容审核节点
    
    检查内容是否符合社区规范
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 更新后的状态
    """
    content_item = state.get("content_item")
    if not content_item:
        return {"error": "未找到内容项"}
    
    print(f"🛡️ 执行内容审核...")
    
    # 模拟审核规则
    moderation_rules = {
        "spam_keywords": ["广告", "推广", "赚钱", "免费", "点击"],
        "inappropriate_content": ["暴力", "色情", "仇恨", "歧视"],
        "sensitive_topics": ["政治", "宗教", "种族"]
    }
    
    content_lower = content_item.content.lower()
    
    # 检查各种违规情况
    violations = []
    confidence_scores = {}
    
    # 垃圾内容检查
    spam_score = sum(1 for keyword in moderation_rules["spam_keywords"] if keyword in content_lower)
    if spam_score > 0:
        violations.append("spam")
        confidence_scores["spam"] = min(spam_score * 0.3, 1.0)
    
    # 不当内容检查
    inappropriate_score = sum(1 for keyword in moderation_rules["inappropriate_content"] if keyword in content_lower)
    if inappropriate_score > 0:
        violations.append("inappropriate")
        confidence_scores["inappropriate"] = min(inappropriate_score * 0.5, 1.0)
    
    # 敏感话题检查
    sensitive_score = sum(1 for keyword in moderation_rules["sensitive_topics"] if keyword in content_lower)
    if sensitive_score > 0:
        violations.append("sensitive")
        confidence_scores["sensitive"] = min(sensitive_score * 0.4, 1.0)
    
    # 模拟审核延迟
    time.sleep(random.uniform(1.0, 2.0))
    
    # 生成审核结果
    moderation_result = {
        "approved": len(violations) == 0,
        "violations": violations,
        "confidence_scores": confidence_scores,
        "risk_level": "high" if len(violations) > 1 else "medium" if violations else "low",
        "requires_human_review": len(violations) > 1 or any(score > 0.7 for score in confidence_scores.values()),
        "moderated_at": datetime.now().isoformat()
    }
    
    content_item.moderation_result = moderation_result
    
    if moderation_result["approved"]:
        content_item.processing_status = ProcessingStatus.COMPLETED
        print(f"✅ 内容审核通过")
    elif moderation_result["requires_human_review"]:
        content_item.processing_status = ProcessingStatus.REQUIRES_HUMAN
        print(f"⚠️ 需要人工审核: {violations}")
    else:
        content_item.processing_status = ProcessingStatus.FAILED
        print(f"❌ 内容审核未通过: {violations}")
    
    content_item.processed_at = datetime.now().isoformat()
    
    return {
        "content_item": content_item,
        "moderation_result": moderation_result,
        "moderation_completed": True
    }


def create_content_moderation_workflow():
    """
    创建内容审核工作流
    
    Returns:
        CompiledGraph: 编译后的工作流图
    """
    workflow = StateGraph(dict)
    
    # 添加节点
    workflow.add_node("content_analysis", content_analysis_node)
    workflow.add_node("moderation_check", moderation_check_node)
    
    # 设置入口点
    workflow.set_entry_point("content_analysis")
    
    # 添加边
    workflow.add_edge("content_analysis", "moderation_check")
    workflow.add_edge("moderation_check", END)
    
    return workflow.compile()


# ==================== 数据处理管道 ====================

def data_validation_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    数据验证节点
    
    验证数据的完整性和格式
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 更新后的状态
    """
    data_record = state.get("data_record")
    if not data_record:
        return {"error": "未找到数据记录"}
    
    print(f"🔍 验证数据记录: {data_record.id}")
    
    # 模拟数据验证规则
    validation_rules = {
        "required_fields": ["id", "name", "email", "created_at"],
        "email_pattern": r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$",
        "date_format": "%Y-%m-%d",
        "numeric_fields": ["age", "score", "amount"]
    }
    
    raw_data = data_record.raw_data
    validation_errors = []
    
    # 检查必需字段
    for field in validation_rules["required_fields"]:
        if field not in raw_data or not raw_data[field]:
            validation_errors.append(f"缺少必需字段: {field}")
    
    # 检查邮箱格式
    if "email" in raw_data:
        import re
        if not re.match(validation_rules["email_pattern"], str(raw_data["email"])):
            validation_errors.append("邮箱格式不正确")
    
    # 检查数值字段
    for field in validation_rules["numeric_fields"]:
        if field in raw_data:
            try:
                float(raw_data[field])
            except (ValueError, TypeError):
                validation_errors.append(f"字段 {field} 不是有效数值")
    
    # 检查日期格式
    if "created_at" in raw_data:
        try:
            datetime.strptime(str(raw_data["created_at"]), validation_rules["date_format"])
        except ValueError:
            validation_errors.append("日期格式不正确")
    
    # 模拟验证延迟
    time.sleep(random.uniform(0.3, 0.8))
    
    data_record.validation_errors = validation_errors
    
    if validation_errors:
        data_record.processing_status = ProcessingStatus.FAILED
        print(f"❌ 数据验证失败: {len(validation_errors)} 个错误")
    else:
        data_record.processing_status = ProcessingStatus.PROCESSING
        print(f"✅ 数据验证通过")
    
    return {
        "data_record": data_record,
        "validation_completed": True,
        "validation_passed": len(validation_errors) == 0
    }


def data_transformation_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    数据转换节点
    
    对验证通过的数据进行转换和清洗
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 更新后的状态
    """
    data_record = state.get("data_record")
    validation_passed = state.get("validation_passed", False)
    
    if not data_record:
        return {"error": "未找到数据记录"}
    
    if not validation_passed:
        print(f"⏭️ 跳过数据转换（验证未通过）")
        return {
            "data_record": data_record,
            "transformation_completed": True,
            "transformation_skipped": True
        }
    
    print(f"🔄 转换数据记录: {data_record.id}")
    
    raw_data = data_record.raw_data.copy()
    processed_data = {}
    
    # 数据转换规则
    for key, value in raw_data.items():
        if key == "email":
            # 邮箱标准化
            processed_data[key] = str(value).lower().strip()
        elif key == "name":
            # 姓名标准化
            processed_data[key] = str(value).title().strip()
        elif key in ["age", "score", "amount"]:
            # 数值转换
            try:
                processed_data[key] = float(value)
            except (ValueError, TypeError):
                processed_data[key] = 0.0
        elif key == "created_at":
            # 日期标准化
            try:
                dt = datetime.strptime(str(value), "%Y-%m-%d")
                processed_data[key] = dt.isoformat()
            except ValueError:
                processed_data[key] = datetime.now().isoformat()
        else:
            # 其他字段直接复制
            processed_data[key] = value
    
    # 添加计算字段
    processed_data["processed_at"] = datetime.now().isoformat()
    processed_data["data_hash"] = hashlib.md5(json.dumps(processed_data, sort_keys=True).encode()).hexdigest()[:8]
    
    # 模拟转换延迟
    time.sleep(random.uniform(0.5, 1.2))
    
    data_record.processed_data = processed_data
    data_record.processing_status = ProcessingStatus.COMPLETED
    data_record.processed_at = datetime.now().isoformat()
    
    print(f"✅ 数据转换完成")
    
    return {
        "data_record": data_record,
        "transformation_completed": True,
        "transformation_skipped": False
    }


def create_data_processing_workflow():
    """
    创建数据处理工作流
    
    Returns:
        CompiledGraph: 编译后的工作流图
    """
    workflow = StateGraph(dict)
    
    # 添加节点
    workflow.add_node("data_validation", data_validation_node)
    workflow.add_node("data_transformation", data_transformation_node)
    
    # 设置入口点
    workflow.set_entry_point("data_validation")
    
    # 添加边
    workflow.add_edge("data_validation", "data_transformation")
    workflow.add_edge("data_transformation", END)
    
    return workflow.compile()


# ==================== 演示函数 ====================

def demo_customer_service():
    """
    演示智能客服系统
    """
    print("\n🎯 智能客服系统演示")
    print("=" * 50)
    
    workflow = create_customer_service_workflow()
    
    # 测试工单
    test_tickets = [
        CustomerTicket(
            id="T001",
            customer_id="C001",
            subject="无法登录账户",
            description="我尝试登录我的账户，但是一直提示密码错误，我确定密码是正确的。请帮助我解决这个问题。"
        ),
        CustomerTicket(
            id="T002",
            customer_id="C002",
            subject="订单状态查询",
            description="我昨天下了一个订单，订单号是12345，但是到现在还没有收到发货通知，请帮我查询一下订单状态。"
        ),
        CustomerTicket(
            id="T003",
            customer_id="C003",
            subject="系统严重bug",
            description="系统出现严重错误，所有数据都无法保存，这个问题非常紧急，请立即处理！"
        )
    ]
    
    for i, ticket in enumerate(test_tickets, 1):
        print(f"\n📋 处理工单 {i}: {ticket.subject}")
        print("-" * 60)
        
        try:
            result = workflow.invoke({"ticket": ticket})
            
            processed_ticket = result["ticket"]
            final_response = result.get("final_response", "")
            
            print(f"\n✅ 工单处理完成")
            print(f"分类: {processed_ticket.category}")
            print(f"优先级: {processed_ticket.priority.value}")
            print(f"状态: {processed_ticket.status.value}")
            
            print(f"\n📝 处理记录:")
            for note in processed_ticket.agent_notes:
                print(f"   - {note}")
            
            print(f"\n💬 客服回复:")
            print("-" * 40)
            print(final_response)
            print("-" * 40)
            
        except Exception as e:
            print(f"❌ 工单处理失败: {str(e)}")
        
        if i < len(test_tickets):
            input("\n按回车继续下一个工单...")


def demo_content_moderation():
    """
    演示内容审核工作流
    """
    print("\n🛡️ 内容审核系统演示")
    print("=" * 50)
    
    workflow = create_content_moderation_workflow()
    
    # 测试内容
    test_contents = [
        ContentItem(
            id="C001",
            content="这是一篇关于人工智能技术发展的文章，介绍了最新的机器学习算法和应用场景。",
            content_type=ContentType.TEXT,
            source="user_post"
        ),
        ContentItem(
            id="C002",
            content="免费赚钱机会！点击链接立即获得1000元奖励！这是真实的广告推广活动！",
            content_type=ContentType.TEXT,
            source="user_comment"
        ),
        ContentItem(
            id="C003",
            content="这个政策真的很有争议，涉及到很多敏感的政治话题，可能会引起激烈讨论。",
            content_type=ContentType.TEXT,
            source="forum_post"
        )
    ]
    
    for i, content in enumerate(test_contents, 1):
        print(f"\n📄 审核内容 {i}: {content.id}")
        print(f"内容: {content.content[:50]}...")
        print("-" * 60)
        
        try:
            result = workflow.invoke({"content_item": content})
            
            processed_content = result["content_item"]
            moderation_result = result["moderation_result"]
            
            print(f"\n📊 分析结果:")
            metadata = processed_content.metadata
            print(f"   - 词数: {metadata.get('word_count', 0)}")
            print(f"   - 情感: {metadata.get('sentiment', 'unknown')}")
            print(f"   - 主题: {', '.join(metadata.get('topics', []))}")
            
            print(f"\n🛡️ 审核结果:")
            print(f"   - 状态: {processed_content.processing_status.value}")
            print(f"   - 通过: {'是' if moderation_result['approved'] else '否'}")
            print(f"   - 风险等级: {moderation_result['risk_level']}")
            
            if moderation_result['violations']:
                print(f"   - 违规类型: {', '.join(moderation_result['violations'])}")
            
            if moderation_result['requires_human_review']:
                print(f"   - ⚠️ 需要人工审核")
            
        except Exception as e:
            print(f"❌ 内容审核失败: {str(e)}")
        
        if i < len(test_contents):
            input("\n按回车继续下一个内容...")


def demo_data_processing():
    """
    演示数据处理管道
    """
    print("\n🔄 数据处理管道演示")
    print("=" * 50)
    
    workflow = create_data_processing_workflow()
    
    # 测试数据
    test_data = [
        DataRecord(
            id="D001",
            raw_data={
                "id": "001",
                "name": "张三",
                "email": "zhangsan@example.com",
                "age": "25",
                "score": "85.5",
                "created_at": "2024-01-15"
            }
        ),
        DataRecord(
            id="D002",
            raw_data={
                "id": "002",
                "name": "李四",
                "email": "invalid-email",  # 无效邮箱
                "age": "abc",  # 无效年龄
                "created_at": "2024-01-16"
            }
        ),
        DataRecord(
            id="D003",
            raw_data={
                "name": "王五",  # 缺少id字段
                "email": "wangwu@example.com",
                "age": "30",
                "amount": "199.99",
                "created_at": "2024-01-17"
            }
        )
    ]
    
    for i, data_record in enumerate(test_data, 1):
        print(f"\n📊 处理数据记录 {i}: {data_record.id}")
        print(f"原始数据: {data_record.raw_data}")
        print("-" * 60)
        
        try:
            result = workflow.invoke({"data_record": data_record})
            
            processed_record = result["data_record"]
            
            print(f"\n📋 处理结果:")
            print(f"   - 状态: {processed_record.processing_status.value}")
            
            if processed_record.validation_errors:
                print(f"   - 验证错误:")
                for error in processed_record.validation_errors:
                    print(f"     · {error}")
            else:
                print(f"   - ✅ 验证通过")
            
            if processed_record.processed_data:
                print(f"   - 处理后数据:")
                for key, value in processed_record.processed_data.items():
                    print(f"     · {key}: {value}")
            
            if processed_record.processed_at:
                print(f"   - 处理时间: {processed_record.processed_at[:19]}")
            
        except Exception as e:
            print(f"❌ 数据处理失败: {str(e)}")
        
        if i < len(test_data):
            input("\n按回车继续下一个数据记录...")


def interactive_demo():
    """
    交互式演示
    
    允许用户选择不同的演示场景
    """
    print("\n🎯 LangGraph实战项目交互式演示")
    print("=" * 50)
    
    demos = {
        "1": ("智能客服系统", demo_customer_service),
        "2": ("内容审核工作流", demo_content_moderation),
        "3": ("数据处理管道", demo_data_processing)
    }
    
    while True:
        print("\n请选择要演示的系统:")
        for key, (name, _) in demos.items():
            print(f"{key}. {name}")
        print("q. 退出")
        
        choice = input("\n请输入选择: ").strip().lower()
        
        if choice in ['q', 'quit', 'exit', '退出']:
            print("👋 感谢使用LangGraph实战项目演示！")
            break
        
        if choice in demos:
            name, demo_func = demos[choice]
            print(f"\n🚀 启动 {name} 演示...")
            try:
                demo_func()
            except KeyboardInterrupt:
                print("\n⏹️ 演示被用户中断")
            except Exception as e:
                print(f"❌ 演示执行失败: {str(e)}")
        else:
            print("❌ 无效选择，请重新输入")


if __name__ == "__main__":
    print("LangGraph实战项目演示")
    print("=" * 50)
    print("本演示包含以下实战项目:")
    print("1. 智能客服系统 - 自动工单分类、知识库搜索、回复生成")
    print("2. 内容审核工作流 - 内容分析、违规检测、自动审核")
    print("3. 数据处理管道 - 数据验证、清洗转换、质量控制")
    
    interactive_demo()