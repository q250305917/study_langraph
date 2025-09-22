#!/usr/bin/env python3
"""
LangGraph条件路由演示

本文件演示了如何使用LangGraph创建条件路由工作流，包括：
1. 条件判断节点
2. 动态路径选择
3. 不同类型问题的处理策略
4. 复杂的决策逻辑

作者: LangChain学习教程
创建时间: 2024年1月
"""

import os
from typing import Dict, Any, Literal
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage
import re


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
        max_tokens=1000
    )


def classify_question(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    问题分类节点
    
    根据问题内容判断问题类型，决定后续处理路径
    
    Args:
        state: 包含问题的状态字典
        
    Returns:
        Dict: 更新后的状态，包含问题类型
    """
    question = state.get("question", "")
    
    # 定义问题类型关键词
    technical_keywords = ["代码", "编程", "算法", "数据库", "API", "技术", "开发", "bug", "调试"]
    business_keywords = ["商业", "市场", "销售", "营销", "客户", "收入", "成本", "战略"]
    creative_keywords = ["创意", "设计", "艺术", "创新", "想法", "灵感", "美学"]
    personal_keywords = ["个人", "生活", "健康", "学习", "成长", "习惯", "时间管理"]
    
    question_lower = question.lower()
    
    # 计算各类型匹配度
    technical_score = sum(1 for keyword in technical_keywords if keyword in question_lower)
    business_score = sum(1 for keyword in business_keywords if keyword in question_lower)
    creative_score = sum(1 for keyword in creative_keywords if keyword in question_lower)
    personal_score = sum(1 for keyword in personal_keywords if keyword in question_lower)
    
    # 确定问题类型
    scores = {
        "technical": technical_score,
        "business": business_score,
        "creative": creative_score,
        "personal": personal_score
    }
    
    question_type = max(scores, key=scores.get)
    
    # 如果所有分数都为0，使用LLM进行分类
    if max(scores.values()) == 0:
        llm = setup_llm()
        if llm:
            try:
                prompt = f"""
                请将以下问题分类为以下类型之一：
                - technical: 技术相关问题
                - business: 商业相关问题
                - creative: 创意相关问题
                - personal: 个人发展相关问题
                
                问题: {question}
                
                请只回答类型名称（technical/business/creative/personal）。
                """
                
                response = llm.invoke([HumanMessage(content=prompt)])
                ai_classification = response.content.strip().lower()
                
                if ai_classification in ["technical", "business", "creative", "personal"]:
                    question_type = ai_classification
                else:
                    question_type = "general"
                    
            except Exception as e:
                print(f"AI分类失败: {e}")
                question_type = "general"
        else:
            question_type = "general"
    
    print(f"📋 问题分类: {question_type}")
    print(f"📊 分类得分: {scores}")
    
    return {
        "question_type": question_type,
        "classification_scores": scores
    }


def route_question(state: Dict[str, Any]) -> Literal["technical_handler", "business_handler", "creative_handler", "personal_handler", "general_handler"]:
    """
    路由决策函数
    
    根据问题类型决定下一个处理节点
    
    Args:
        state: 包含问题类型的状态字典
        
    Returns:
        str: 下一个节点的名称
    """
    question_type = state.get("question_type", "general")
    
    routing_map = {
        "technical": "technical_handler",
        "business": "business_handler", 
        "creative": "creative_handler",
        "personal": "personal_handler"
    }
    
    next_node = routing_map.get(question_type, "general_handler")
    print(f"🔀 路由到: {next_node}")
    
    return next_node


def technical_handler(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    技术问题处理节点
    
    专门处理技术相关问题，提供技术解决方案
    
    Args:
        state: 状态字典
        
    Returns:
        Dict: 更新后的状态
    """
    llm = setup_llm()
    if not llm:
        return {"solution": "无法连接到LLM服务"}
    
    question = state.get("question", "")
    
    prompt = f"""
    作为一名资深技术专家，请为以下技术问题提供专业解决方案：
    
    问题: {question}
    
    请提供：
    1. 技术分析
    2. 具体解决步骤
    3. 代码示例（如适用）
    4. 最佳实践建议
    5. 潜在风险和注意事项
    
    请确保答案具有技术深度和实用性。
    """
    
    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        solution = response.content
        
        print("🔧 技术问题处理完成")
        return {
            "solution": solution,
            "handler_type": "technical",
            "expertise_level": "expert"
        }
        
    except Exception as e:
        print(f"❌ 技术处理失败: {e}")
        return {"solution": f"技术处理失败: {str(e)}"}


def business_handler(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    商业问题处理节点
    
    专门处理商业相关问题，提供商业策略
    
    Args:
        state: 状态字典
        
    Returns:
        Dict: 更新后的状态
    """
    llm = setup_llm()
    if not llm:
        return {"solution": "无法连接到LLM服务"}
    
    question = state.get("question", "")
    
    prompt = f"""
    作为一名商业策略顾问，请为以下商业问题提供专业建议：
    
    问题: {question}
    
    请提供：
    1. 市场分析
    2. 商业策略建议
    3. 实施计划
    4. 风险评估
    5. 成功指标
    6. 预期ROI分析
    
    请确保建议具有商业价值和可操作性。
    """
    
    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        solution = response.content
        
        print("💼 商业问题处理完成")
        return {
            "solution": solution,
            "handler_type": "business",
            "expertise_level": "strategic"
        }
        
    except Exception as e:
        print(f"❌ 商业处理失败: {e}")
        return {"solution": f"商业处理失败: {str(e)}"}


def creative_handler(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    创意问题处理节点
    
    专门处理创意相关问题，提供创新解决方案
    
    Args:
        state: 状态字典
        
    Returns:
        Dict: 更新后的状态
    """
    llm = setup_llm()
    if not llm:
        return {"solution": "无法连接到LLM服务"}
    
    question = state.get("question", "")
    
    prompt = f"""
    作为一名创意总监，请为以下创意问题提供富有想象力的解决方案：
    
    问题: {question}
    
    请提供：
    1. 创意分析
    2. 多个创新方案
    3. 设计思路
    4. 实现建议
    5. 创意评估标准
    6. 灵感来源
    
    请确保方案具有创新性和可行性。
    """
    
    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        solution = response.content
        
        print("🎨 创意问题处理完成")
        return {
            "solution": solution,
            "handler_type": "creative",
            "expertise_level": "innovative"
        }
        
    except Exception as e:
        print(f"❌ 创意处理失败: {e}")
        return {"solution": f"创意处理失败: {str(e)}"}


def personal_handler(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    个人发展问题处理节点
    
    专门处理个人发展相关问题，提供成长建议
    
    Args:
        state: 状态字典
        
    Returns:
        Dict: 更新后的状态
    """
    llm = setup_llm()
    if not llm:
        return {"solution": "无法连接到LLM服务"}
    
    question = state.get("question", "")
    
    prompt = f"""
    作为一名人生导师，请为以下个人发展问题提供贴心建议：
    
    问题: {question}
    
    请提供：
    1. 问题深度分析
    2. 个人成长建议
    3. 具体行动计划
    4. 习惯养成策略
    5. 进度跟踪方法
    6. 激励和支持建议
    
    请确保建议温暖、实用且易于执行。
    """
    
    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        solution = response.content
        
        print("🌱 个人发展问题处理完成")
        return {
            "solution": solution,
            "handler_type": "personal",
            "expertise_level": "supportive"
        }
        
    except Exception as e:
        print(f"❌ 个人发展处理失败: {e}")
        return {"solution": f"个人发展处理失败: {str(e)}"}


def general_handler(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    通用问题处理节点
    
    处理无法明确分类的问题
    
    Args:
        state: 状态字典
        
    Returns:
        Dict: 更新后的状态
    """
    llm = setup_llm()
    if not llm:
        return {"solution": "无法连接到LLM服务"}
    
    question = state.get("question", "")
    
    prompt = f"""
    请为以下问题提供全面的解决方案：
    
    问题: {question}
    
    请提供：
    1. 问题分析
    2. 多角度解决方案
    3. 实施建议
    4. 注意事项
    
    请确保答案全面且实用。
    """
    
    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        solution = response.content
        
        print("🔍 通用问题处理完成")
        return {
            "solution": solution,
            "handler_type": "general",
            "expertise_level": "comprehensive"
        }
        
    except Exception as e:
        print(f"❌ 通用处理失败: {e}")
        return {"solution": f"通用处理失败: {str(e)}"}


def create_conditional_workflow():
    """
    创建条件路由工作流
    
    构建一个根据问题类型选择不同处理路径的工作流
    
    Returns:
        CompiledGraph: 编译后的工作流图
    """
    # 创建状态图
    workflow = StateGraph(dict)
    
    # 添加节点
    workflow.add_node("classifier", classify_question)
    workflow.add_node("technical_handler", technical_handler)
    workflow.add_node("business_handler", business_handler)
    workflow.add_node("creative_handler", creative_handler)
    workflow.add_node("personal_handler", personal_handler)
    workflow.add_node("general_handler", general_handler)
    
    # 设置入口点
    workflow.set_entry_point("classifier")
    
    # 添加条件边
    workflow.add_conditional_edges(
        "classifier",
        route_question,
        {
            "technical_handler": "technical_handler",
            "business_handler": "business_handler",
            "creative_handler": "creative_handler",
            "personal_handler": "personal_handler",
            "general_handler": "general_handler"
        }
    )
    
    # 所有处理节点都连接到END
    workflow.add_edge("technical_handler", END)
    workflow.add_edge("business_handler", END)
    workflow.add_edge("creative_handler", END)
    workflow.add_edge("personal_handler", END)
    workflow.add_edge("general_handler", END)
    
    # 编译工作流
    app = workflow.compile()
    
    return app


def run_conditional_demo():
    """
    运行条件路由演示
    
    演示不同类型问题的路由和处理
    """
    print("🚀 条件路由工作流演示")
    print("=" * 50)
    
    app = create_conditional_workflow()
    
    # 测试不同类型的问题
    test_questions = [
        {
            "question": "如何优化Python代码的性能？",
            "expected_type": "technical"
        },
        {
            "question": "如何制定有效的市场营销策略？",
            "expected_type": "business"
        },
        {
            "question": "如何设计一个吸引人的logo？",
            "expected_type": "creative"
        },
        {
            "question": "如何提高个人时间管理能力？",
            "expected_type": "personal"
        },
        {
            "question": "什么是可持续发展？",
            "expected_type": "general"
        }
    ]
    
    for i, test_case in enumerate(test_questions, 1):
        question = test_case["question"]
        expected_type = test_case["expected_type"]
        
        print(f"\n📝 测试问题 {i}: {question}")
        print(f"🎯 预期类型: {expected_type}")
        print("-" * 40)
        
        try:
            result = app.invoke({"question": question})
            
            actual_type = result.get("question_type", "unknown")
            handler_type = result.get("handler_type", "unknown")
            
            print(f"📊 实际分类: {actual_type}")
            print(f"🔧 处理器类型: {handler_type}")
            print(f"✅ 分类准确: {'是' if actual_type == expected_type else '否'}")
            
            print(f"\n💡 解决方案预览:")
            solution = result.get("solution", "无解决方案")
            print(solution[:300] + "..." if len(solution) > 300 else solution)
            
        except Exception as e:
            print(f"❌ 处理失败: {str(e)}")
        
        if i < len(test_questions):
            print("\n" + "=" * 50)


def interactive_conditional_demo():
    """
    交互式条件路由演示
    
    允许用户输入问题并观察路由过程
    """
    print("🎯 交互式条件路由演示")
    print("=" * 50)
    print("系统会自动分类您的问题并选择最适合的处理方式")
    
    app = create_conditional_workflow()
    
    while True:
        print("\n请输入您的问题（输入 'quit' 退出）:")
        question = input("> ").strip()
        
        if question.lower() in ['quit', 'exit', '退出', 'q']:
            print("👋 感谢使用！")
            break
            
        if not question:
            print("❌ 请输入有效问题")
            continue
            
        print(f"\n🔄 正在分析和处理问题...")
        print("-" * 40)
        
        try:
            result = app.invoke({"question": question})
            
            print(f"📋 问题分类: {result.get('question_type', '未知')}")
            print(f"🔧 处理器: {result.get('handler_type', '未知')}")
            print(f"⭐ 专业级别: {result.get('expertise_level', '未知')}")
            
            print(f"\n💡 专业解决方案:")
            print(result.get("solution", "无解决方案"))
            
        except Exception as e:
            print(f"❌ 处理失败: {str(e)}")


if __name__ == "__main__":
    print("LangGraph条件路由演示")
    print("=" * 50)
    
    if not setup_llm():
        print("❌ 环境配置失败，请检查API密钥设置")
        exit(1)
    
    print("\n请选择演示模式:")
    print("1. 自动演示（测试预设问题）")
    print("2. 交互式演示（输入自定义问题）")
    
    choice = input("请输入选择 (1/2): ").strip()
    
    if choice == "1":
        run_conditional_demo()
    elif choice == "2":
        interactive_conditional_demo()
    else:
        print("❌ 无效选择，运行自动演示")
        run_conditional_demo()