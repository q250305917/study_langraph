#!/usr/bin/env python3
"""
LangGraph基础工作流演示

本文件演示了如何使用LangGraph创建基础的工作流，包括：
1. 简单的线性工作流
2. 状态传递和管理
3. 节点函数的定义
4. 图的构建和执行

作者: LangChain学习教程
创建时间: 2024年1月
"""

import os
from typing import Dict, Any
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage


class BasicWorkflowState:
    """
    基础工作流状态类
    
    定义工作流中传递的状态数据结构
    """
    
    def __init__(self):
        self.question: str = ""
        self.analysis: str = ""
        self.solution: str = ""
        self.summary: str = ""


def setup_environment():
    """
    设置环境变量和配置
    
    Returns:
        ChatOpenAI: 配置好的LLM实例
    """
    # 检查API密钥
    if not os.getenv("OPENAI_API_KEY"):
        print("警告: 未设置OPENAI_API_KEY环境变量")
        print("请设置: export OPENAI_API_KEY='your-api-key'")
        return None
    
    # 初始化LLM
    llm = ChatOpenAI(
        model="gpt-3.5-turbo",
        temperature=0.7,
        max_tokens=1000
    )
    
    return llm


def analyze_question(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    分析问题节点
    
    对输入的问题进行深入分析，识别关键要素和潜在解决方向
    
    Args:
        state: 包含问题的状态字典
        
    Returns:
        Dict: 更新后的状态，包含分析结果
    """
    llm = setup_environment()
    if not llm:
        return {"analysis": "无法连接到LLM服务"}
    
    question = state.get("question", "")
    
    prompt = f"""
    请对以下问题进行深入分析：
    
    问题: {question}
    
    请从以下角度进行分析：
    1. 问题的核心要素
    2. 可能的影响因素
    3. 解决问题的关键点
    4. 需要考虑的约束条件
    
    请提供结构化的分析结果。
    """
    
    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        analysis = response.content
        
        print(f"✅ 问题分析完成: {question[:50]}...")
        return {"analysis": analysis}
        
    except Exception as e:
        print(f"❌ 分析过程出错: {str(e)}")
        return {"analysis": f"分析失败: {str(e)}"}


def generate_solution(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    生成解决方案节点
    
    基于问题分析结果，生成具体的解决方案
    
    Args:
        state: 包含问题和分析结果的状态字典
        
    Returns:
        Dict: 更新后的状态，包含解决方案
    """
    llm = setup_environment()
    if not llm:
        return {"solution": "无法连接到LLM服务"}
    
    question = state.get("question", "")
    analysis = state.get("analysis", "")
    
    prompt = f"""
    基于以下问题和分析，请提供具体的解决方案：
    
    原始问题: {question}
    
    分析结果: {analysis}
    
    请提供：
    1. 具体的解决步骤
    2. 实施建议
    3. 预期效果
    4. 风险评估
    
    请确保方案具有可操作性。
    """
    
    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        solution = response.content
        
        print(f"✅ 解决方案生成完成")
        return {"solution": solution}
        
    except Exception as e:
        print(f"❌ 方案生成出错: {str(e)}")
        return {"solution": f"方案生成失败: {str(e)}"}


def create_summary(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    创建总结节点
    
    对整个工作流的结果进行总结
    
    Args:
        state: 包含完整工作流结果的状态字典
        
    Returns:
        Dict: 更新后的状态，包含总结
    """
    llm = setup_environment()
    if not llm:
        return {"summary": "无法连接到LLM服务"}
    
    question = state.get("question", "")
    analysis = state.get("analysis", "")
    solution = state.get("solution", "")
    
    prompt = f"""
    请对以下工作流程进行总结：
    
    原始问题: {question}
    分析结果: {analysis}
    解决方案: {solution}
    
    请提供简洁的总结，包括：
    1. 问题要点
    2. 关键发现
    3. 推荐行动
    """
    
    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        summary = response.content
        
        print(f"✅ 总结创建完成")
        return {"summary": summary}
        
    except Exception as e:
        print(f"❌ 总结创建出错: {str(e)}")
        return {"summary": f"总结创建失败: {str(e)}"}


def create_basic_workflow():
    """
    创建基础工作流
    
    构建一个包含分析、解决方案生成和总结的线性工作流
    
    Returns:
        CompiledGraph: 编译后的工作流图
    """
    # 定义状态图
    workflow = StateGraph(dict)
    
    # 添加节点
    workflow.add_node("analyze", analyze_question)
    workflow.add_node("solve", generate_solution)
    workflow.add_node("summarize", create_summary)
    
    # 定义边（执行顺序）
    workflow.add_edge("analyze", "solve")
    workflow.add_edge("solve", "summarize")
    workflow.add_edge("summarize", END)
    
    # 设置入口点
    workflow.set_entry_point("analyze")
    
    # 编译工作流
    app = workflow.compile()
    
    return app


def run_basic_workflow_demo():
    """
    运行基础工作流演示
    
    演示如何使用基础工作流解决问题
    """
    print("🚀 开始基础工作流演示")
    print("=" * 50)
    
    # 创建工作流
    app = create_basic_workflow()
    
    # 测试问题列表
    test_questions = [
        "如何提高团队协作效率？",
        "怎样设计一个用户友好的移动应用界面？",
        "如何在项目中有效管理技术债务？"
    ]
    
    for i, question in enumerate(test_questions, 1):
        print(f"\n📝 测试问题 {i}: {question}")
        print("-" * 40)
        
        try:
            # 运行工作流
            result = app.invoke({"question": question})
            
            # 显示结果
            print(f"\n📊 分析结果:")
            print(result.get("analysis", "无分析结果")[:200] + "...")
            
            print(f"\n💡 解决方案:")
            print(result.get("solution", "无解决方案")[:200] + "...")
            
            print(f"\n📋 总结:")
            print(result.get("summary", "无总结")[:200] + "...")
            
        except Exception as e:
            print(f"❌ 工作流执行失败: {str(e)}")
        
        if i < len(test_questions):
            print("\n" + "=" * 50)


def interactive_workflow_demo():
    """
    交互式工作流演示
    
    允许用户输入自定义问题并查看工作流执行过程
    """
    print("🎯 交互式基础工作流演示")
    print("=" * 50)
    
    app = create_basic_workflow()
    
    while True:
        print("\n请输入您的问题（输入 'quit' 退出）:")
        question = input("> ").strip()
        
        if question.lower() in ['quit', 'exit', '退出', 'q']:
            print("👋 感谢使用！")
            break
            
        if not question:
            print("❌ 请输入有效问题")
            continue
            
        print(f"\n🔄 正在处理问题: {question}")
        print("-" * 40)
        
        try:
            result = app.invoke({"question": question})
            
            print(f"\n📊 分析结果:")
            print(result.get("analysis", "无分析结果"))
            
            print(f"\n💡 解决方案:")
            print(result.get("solution", "无解决方案"))
            
            print(f"\n📋 总结:")
            print(result.get("summary", "无总结"))
            
        except Exception as e:
            print(f"❌ 处理失败: {str(e)}")


if __name__ == "__main__":
    print("LangGraph基础工作流演示")
    print("=" * 50)
    
    # 检查环境
    if not setup_environment():
        print("❌ 环境配置失败，请检查API密钥设置")
        exit(1)
    
    # 选择演示模式
    print("\n请选择演示模式:")
    print("1. 自动演示（使用预设问题）")
    print("2. 交互式演示（输入自定义问题）")
    
    choice = input("请输入选择 (1/2): ").strip()
    
    if choice == "1":
        run_basic_workflow_demo()
    elif choice == "2":
        interactive_workflow_demo()
    else:
        print("❌ 无效选择，运行自动演示")
        run_basic_workflow_demo()