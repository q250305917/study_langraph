#!/usr/bin/env python3
"""
LangGraph人机协作演示

本文件演示了如何使用LangGraph实现人机协作工作流，包括：
1. 人工干预点设置
2. 决策确认机制
3. 人工审核流程
4. 交互式工作流控制

作者: LangChain学习教程
创建时间: 2024年1月
"""

import os
import time
import json
from typing import Dict, Any, List, Literal
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolExecutor
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage
from datetime import datetime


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


def analyze_request(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    请求分析节点
    
    分析用户请求的复杂度和风险级别
    
    Args:
        state: 包含用户请求的状态字典
        
    Returns:
        Dict: 包含分析结果的状态
    """
    request = state.get("user_request", "")
    print(f"🔍 分析用户请求: {request[:50]}...")
    
    llm = setup_llm()
    if not llm:
        return {"analysis_result": "LLM服务不可用"}
    
    analysis_prompt = f"""
    请分析以下用户请求，评估其复杂度和风险级别：
    
    用户请求: {request}
    
    请返回JSON格式的分析结果：
    {{
        "complexity": "low/medium/high",
        "risk_level": "low/medium/high",
        "requires_human_review": true/false,
        "estimated_time": "预估处理时间（分钟）",
        "potential_issues": ["可能的问题列表"],
        "recommended_approach": "建议的处理方法",
        "confidence": 0.0-1.0
    }}
    
    评估标准：
    - 复杂度：涉及多个步骤、需要专业知识、有歧义性
    - 风险级别：可能造成损失、涉及敏感信息、不可逆操作
    - 人工审核：高风险或高复杂度的请求需要人工审核
    """
    
    try:
        response = llm.invoke([HumanMessage(content=analysis_prompt)])
        analysis_result = json.loads(response.content)
        
        print(f"📊 分析完成:")
        print(f"   复杂度: {analysis_result.get('complexity', '未知')}")
        print(f"   风险级别: {analysis_result.get('risk_level', '未知')}")
        print(f"   需要人工审核: {'是' if analysis_result.get('requires_human_review', False) else '否'}")
        
        return {
            "analysis_result": analysis_result,
            "analysis_timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        print(f"❌ 分析失败: {e}")
        return {
            "analysis_result": {
                "complexity": "unknown",
                "risk_level": "high",  # 出错时默认高风险
                "requires_human_review": True,
                "error": str(e)
            }
        }


def route_decision(state: Dict[str, Any]) -> Literal["auto_process", "human_review", "human_approval"]:
    """
    路由决策函数
    
    根据分析结果决定下一步处理路径
    
    Args:
        state: 包含分析结果的状态字典
        
    Returns:
        str: 下一个节点的名称
    """
    analysis = state.get("analysis_result", {})
    
    complexity = analysis.get("complexity", "high")
    risk_level = analysis.get("risk_level", "high")
    requires_review = analysis.get("requires_human_review", True)
    
    # 决策逻辑
    if requires_review or risk_level == "high":
        next_node = "human_review"
    elif complexity == "high" or risk_level == "medium":
        next_node = "human_approval"
    else:
        next_node = "auto_process"
    
    print(f"🔀 路由决策: {next_node}")
    return next_node


def auto_process(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    自动处理节点
    
    对低风险、低复杂度的请求进行自动处理
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 处理结果状态
    """
    request = state.get("user_request", "")
    print(f"🤖 自动处理请求: {request[:50]}...")
    
    llm = setup_llm()
    if not llm:
        return {"processing_result": "LLM服务不可用"}
    
    processing_prompt = f"""
    请处理以下用户请求，提供详细的解决方案：
    
    用户请求: {request}
    
    请提供：
    1. 具体的解决步骤
    2. 预期结果
    3. 注意事项
    4. 后续建议
    
    请确保回答准确、实用且安全。
    """
    
    try:
        start_time = time.time()
        response = llm.invoke([HumanMessage(content=processing_prompt)])
        processing_time = time.time() - start_time
        
        result = {
            "solution": response.content,
            "processing_method": "automatic",
            "processing_time": processing_time,
            "timestamp": datetime.now().isoformat(),
            "status": "completed"
        }
        
        print(f"✅ 自动处理完成 - 耗时: {processing_time:.2f}秒")
        
        return {"processing_result": result}
        
    except Exception as e:
        print(f"❌ 自动处理失败: {e}")
        return {
            "processing_result": {
                "error": str(e),
                "status": "failed",
                "processing_method": "automatic"
            }
        }


def human_approval(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    人工批准节点
    
    需要人工确认是否继续处理
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 包含人工决策的状态
    """
    request = state.get("user_request", "")
    analysis = state.get("analysis_result", {})
    
    print(f"\n👤 需要人工批准")
    print("=" * 40)
    print(f"请求: {request}")
    print(f"复杂度: {analysis.get('complexity', '未知')}")
    print(f"风险级别: {analysis.get('risk_level', '未知')}")
    print(f"预估时间: {analysis.get('estimated_time', '未知')}")
    
    potential_issues = analysis.get('potential_issues', [])
    if potential_issues:
        print(f"潜在问题: {', '.join(potential_issues)}")
    
    print(f"建议方法: {analysis.get('recommended_approach', '无')}")
    
    # 获取人工决策
    while True:
        print("\n请选择操作:")
        print("1. 批准处理 (approve)")
        print("2. 拒绝请求 (reject)")
        print("3. 修改请求 (modify)")
        print("4. 转人工处理 (manual)")
        
        choice = input("请输入选择 (1-4): ").strip()
        
        if choice == "1" or choice.lower() == "approve":
            decision = "approved"
            break
        elif choice == "2" or choice.lower() == "reject":
            decision = "rejected"
            reason = input("请输入拒绝原因: ").strip()
            break
        elif choice == "3" or choice.lower() == "modify":
            decision = "modified"
            new_request = input("请输入修改后的请求: ").strip()
            if new_request:
                state["user_request"] = new_request
            break
        elif choice == "4" or choice.lower() == "manual":
            decision = "manual_required"
            break
        else:
            print("❌ 无效选择，请重新输入")
    
    approval_result = {
        "decision": decision,
        "timestamp": datetime.now().isoformat(),
        "approver": "human_operator"
    }
    
    if decision == "rejected":
        approval_result["rejection_reason"] = reason
    
    print(f"✅ 人工决策: {decision}")
    
    return {"approval_result": approval_result}


def human_review(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    人工审核节点
    
    对高风险请求进行详细的人工审核
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 包含审核结果的状态
    """
    request = state.get("user_request", "")
    analysis = state.get("analysis_result", {})
    
    print(f"\n🔍 人工审核流程")
    print("=" * 40)
    print(f"请求: {request}")
    print(f"风险级别: {analysis.get('risk_level', '未知')}")
    print(f"复杂度: {analysis.get('complexity', '未知')}")
    
    potential_issues = analysis.get('potential_issues', [])
    if potential_issues:
        print(f"\n⚠️  潜在风险:")
        for i, issue in enumerate(potential_issues, 1):
            print(f"   {i}. {issue}")
    
    # 详细审核流程
    print("\n请进行详细审核:")
    
    # 1. 安全性评估
    print("\n1. 安全性评估")
    safety_score = input("安全性评分 (1-10, 10最安全): ").strip()
    safety_notes = input("安全性备注: ").strip()
    
    # 2. 合规性检查
    print("\n2. 合规性检查")
    compliance_ok = input("是否符合规定 (y/n): ").strip().lower() == 'y'
    compliance_notes = input("合规性备注: ").strip()
    
    # 3. 资源评估
    print("\n3. 资源评估")
    resource_available = input("资源是否充足 (y/n): ").strip().lower() == 'y'
    resource_notes = input("资源备注: ").strip()
    
    # 4. 最终决策
    print("\n4. 最终审核决策")
    while True:
        print("请选择:")
        print("1. 通过审核 (pass)")
        print("2. 有条件通过 (conditional)")
        print("3. 拒绝请求 (reject)")
        print("4. 需要更多信息 (more_info)")
        
        choice = input("请输入选择 (1-4): ").strip()
        
        if choice == "1":
            review_decision = "passed"
            break
        elif choice == "2":
            review_decision = "conditional"
            conditions = input("请输入通过条件: ").strip()
            break
        elif choice == "3":
            review_decision = "rejected"
            rejection_reason = input("请输入拒绝原因: ").strip()
            break
        elif choice == "4":
            review_decision = "more_info_needed"
            info_needed = input("需要什么额外信息: ").strip()
            break
        else:
            print("❌ 无效选择，请重新输入")
    
    # 构建审核结果
    review_result = {
        "decision": review_decision,
        "safety_score": safety_score,
        "safety_notes": safety_notes,
        "compliance_ok": compliance_ok,
        "compliance_notes": compliance_notes,
        "resource_available": resource_available,
        "resource_notes": resource_notes,
        "reviewer": "human_reviewer",
        "review_timestamp": datetime.now().isoformat()
    }
    
    if review_decision == "conditional":
        review_result["conditions"] = conditions
    elif review_decision == "rejected":
        review_result["rejection_reason"] = rejection_reason
    elif review_decision == "more_info_needed":
        review_result["info_needed"] = info_needed
    
    print(f"✅ 审核完成: {review_decision}")
    
    return {"review_result": review_result}


def process_with_human_input(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    人工辅助处理节点
    
    在人工指导下处理复杂请求
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 处理结果状态
    """
    request = state.get("user_request", "")
    
    print(f"\n👥 人工辅助处理")
    print("=" * 40)
    print(f"请求: {request}")
    
    # 获取人工指导
    print("\n请提供处理指导:")
    approach = input("处理方法: ").strip()
    key_points = input("关键要点 (用逗号分隔): ").strip().split(',')
    constraints = input("约束条件: ").strip()
    
    # 基于人工指导生成解决方案
    llm = setup_llm()
    if llm:
        guided_prompt = f"""
        请根据以下人工指导处理用户请求：
        
        用户请求: {request}
        
        人工指导:
        - 处理方法: {approach}
        - 关键要点: {', '.join([p.strip() for p in key_points if p.strip()])}
        - 约束条件: {constraints}
        
        请提供详细的解决方案，确保遵循人工指导的要求。
        """
        
        try:
            response = llm.invoke([HumanMessage(content=guided_prompt)])
            ai_solution = response.content
        except Exception as e:
            ai_solution = f"AI处理失败: {e}"
    else:
        ai_solution = "LLM服务不可用"
    
    # 人工审核AI生成的解决方案
    print(f"\n🤖 AI生成的解决方案:")
    print("-" * 30)
    print(ai_solution)
    print("-" * 30)
    
    print("\n请审核AI解决方案:")
    solution_ok = input("解决方案是否可接受 (y/n): ").strip().lower() == 'y'
    
    if solution_ok:
        final_solution = ai_solution
        human_modifications = ""
    else:
        print("请提供修改建议或直接提供解决方案:")
        human_modifications = input("> ").strip()
        final_solution = human_modifications if human_modifications else ai_solution
    
    result = {
        "solution": final_solution,
        "processing_method": "human_guided",
        "human_guidance": {
            "approach": approach,
            "key_points": [p.strip() for p in key_points if p.strip()],
            "constraints": constraints
        },
        "ai_solution": ai_solution,
        "human_modifications": human_modifications,
        "solution_approved": solution_ok,
        "timestamp": datetime.now().isoformat(),
        "status": "completed"
    }
    
    print(f"✅ 人工辅助处理完成")
    
    return {"processing_result": result}


def create_human_in_loop_workflow():
    """
    创建人机协作工作流
    
    构建包含多个人工干预点的工作流
    
    Returns:
        CompiledGraph: 编译后的工作流图
    """
    # 创建状态图
    workflow = StateGraph(dict)
    
    # 添加节点
    workflow.add_node("analyze_request", analyze_request)
    workflow.add_node("auto_process", auto_process)
    workflow.add_node("human_approval", human_approval)
    workflow.add_node("human_review", human_review)
    workflow.add_node("human_guided_process", process_with_human_input)
    
    # 设置入口点
    workflow.set_entry_point("analyze_request")
    
    # 添加条件路由
    workflow.add_conditional_edges(
        "analyze_request",
        route_decision,
        {
            "auto_process": "auto_process",
            "human_approval": "human_approval",
            "human_review": "human_review"
        }
    )
    
    # 人工批准后的路由
    def approval_route(state: Dict[str, Any]) -> Literal["auto_process", "human_guided_process", END]:
        approval = state.get("approval_result", {})
        decision = approval.get("decision", "rejected")
        
        if decision == "approved":
            return "auto_process"
        elif decision == "manual_required":
            return "human_guided_process"
        else:  # rejected or modified
            return END
    
    workflow.add_conditional_edges(
        "human_approval",
        approval_route,
        {
            "auto_process": "auto_process",
            "human_guided_process": "human_guided_process",
            END: END
        }
    )
    
    # 人工审核后的路由
    def review_route(state: Dict[str, Any]) -> Literal["auto_process", "human_guided_process", END]:
        review = state.get("review_result", {})
        decision = review.get("decision", "rejected")
        
        if decision == "passed":
            return "auto_process"
        elif decision == "conditional":
            return "human_guided_process"
        else:  # rejected or more_info_needed
            return END
    
    workflow.add_conditional_edges(
        "human_review",
        review_route,
        {
            "auto_process": "auto_process",
            "human_guided_process": "human_guided_process",
            END: END
        }
    )
    
    # 处理节点连接到END
    workflow.add_edge("auto_process", END)
    workflow.add_edge("human_guided_process", END)
    
    # 编译工作流
    app = workflow.compile()
    
    return app


def run_human_in_loop_demo():
    """
    运行人机协作演示
    
    演示不同类型请求的人机协作处理流程
    """
    print("🚀 人机协作工作流演示")
    print("=" * 50)
    
    app = create_human_in_loop_workflow()
    
    # 测试不同类型的请求
    test_requests = [
        "帮我查询今天的天气",  # 低风险，应该自动处理
        "帮我分析公司的财务数据并制定投资策略",  # 高风险，需要审核
        "帮我写一个Python脚本来处理数据",  # 中等复杂度，可能需要批准
    ]
    
    for i, request in enumerate(test_requests, 1):
        print(f"\n📝 测试请求 {i}: {request}")
        print("=" * 60)
        
        try:
            result = app.invoke({"user_request": request})
            
            # 显示处理结果
            processing_result = result.get("processing_result")
            if processing_result:
                print(f"\n✅ 处理完成")
                print(f"处理方法: {processing_result.get('processing_method', '未知')}")
                print(f"状态: {processing_result.get('status', '未知')}")
                
                solution = processing_result.get('solution', '')
                if solution:
                    print(f"\n💡 解决方案预览:")
                    print(solution[:200] + "..." if len(solution) > 200 else solution)
            else:
                print("\n❌ 请求被拒绝或需要更多信息")
                
                # 显示拒绝或审核信息
                approval = result.get("approval_result")
                review = result.get("review_result")
                
                if approval:
                    print(f"批准结果: {approval.get('decision', '未知')}")
                    if 'rejection_reason' in approval:
                        print(f"拒绝原因: {approval['rejection_reason']}")
                
                if review:
                    print(f"审核结果: {review.get('decision', '未知')}")
                    if 'rejection_reason' in review:
                        print(f"拒绝原因: {review['rejection_reason']}")
            
        except Exception as e:
            print(f"❌ 处理失败: {str(e)}")
        
        if i < len(test_requests):
            input("\n按回车继续下一个测试...")


def interactive_human_in_loop_demo():
    """
    交互式人机协作演示
    
    允许用户输入真实请求并体验完整的人机协作流程
    """
    print("\n🎯 交互式人机协作演示")
    print("=" * 50)
    print("系统会根据请求的复杂度和风险级别决定是否需要人工干预")
    
    app = create_human_in_loop_workflow()
    
    while True:
        print("\n请输入您的请求（输入 'quit' 退出）:")
        request = input("> ").strip()
        
        if request.lower() in ['quit', 'exit', '退出', 'q']:
            print("👋 感谢使用！")
            break
            
        if not request:
            print("❌ 请输入有效请求")
            continue
        
        print(f"\n🔄 正在处理请求: {request}")
        print("-" * 50)
        
        try:
            result = app.invoke({"user_request": request})
            
            # 显示最终结果
            print("\n📋 处理结果摘要")
            print("=" * 30)
            
            analysis = result.get("analysis_result", {})
            print(f"复杂度: {analysis.get('complexity', '未知')}")
            print(f"风险级别: {analysis.get('risk_level', '未知')}")
            
            processing_result = result.get("processing_result")
            if processing_result:
                print(f"\n✅ 请求已处理")
                print(f"处理方式: {processing_result.get('processing_method', '未知')}")
                
                solution = processing_result.get('solution', '')
                if solution:
                    print(f"\n💡 解决方案:")
                    print(solution)
            else:
                print(f"\n❌ 请求未完成")
                
                approval = result.get("approval_result")
                review = result.get("review_result")
                
                if approval and approval.get('decision') == 'rejected':
                    print(f"原因: {approval.get('rejection_reason', '未提供原因')}")
                elif review and review.get('decision') == 'rejected':
                    print(f"原因: {review.get('rejection_reason', '未提供原因')}")
                elif review and review.get('decision') == 'more_info_needed':
                    print(f"需要更多信息: {review.get('info_needed', '未指定')}")
            
        except Exception as e:
            print(f"❌ 处理失败: {str(e)}")


if __name__ == "__main__":
    print("LangGraph人机协作演示")
    print("=" * 50)
    
    if not setup_llm():
        print("❌ 环境配置失败，请检查API密钥设置")
        exit(1)
    
    print("\n请选择演示模式:")
    print("1. 自动演示（测试预设请求）")
    print("2. 交互式演示（输入真实请求）")
    
    choice = input("请输入选择 (1/2): ").strip()
    
    if choice == "1":
        run_human_in_loop_demo()
    elif choice == "2":
        interactive_human_in_loop_demo()
    else:
        print("❌ 无效选择，运行自动演示")
        run_human_in_loop_demo()