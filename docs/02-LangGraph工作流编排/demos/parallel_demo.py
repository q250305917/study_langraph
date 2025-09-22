#!/usr/bin/env python3
"""
LangGraph并行执行演示

本文件演示了如何使用LangGraph创建并行执行工作流，包括：
1. 并行任务执行
2. 结果聚合
3. 性能优化
4. 错误处理

作者: LangChain学习教程
创建时间: 2024年1月
"""

import os
import time
import asyncio
from typing import Dict, Any, List
from concurrent.futures import ThreadPoolExecutor, as_completed
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage
import json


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
        max_tokens=800
    )


def analyze_sentiment(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    情感分析节点
    
    分析文本的情感倾向
    
    Args:
        state: 包含文本的状态字典
        
    Returns:
        Dict: 包含情感分析结果的状态
    """
    text = state.get("text", "")
    start_time = time.time()
    
    llm = setup_llm()
    if not llm:
        return {"sentiment_result": "LLM服务不可用"}
    
    prompt = f"""
    请分析以下文本的情感倾向：
    
    文本: {text}
    
    请返回JSON格式的结果，包含：
    {{
        "sentiment": "positive/negative/neutral",
        "confidence": 0.0-1.0,
        "emotions": ["具体情感列表"],
        "key_phrases": ["关键短语"]
    }}
    """
    
    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        result = response.content
        
        # 尝试解析JSON
        try:
            sentiment_data = json.loads(result)
        except:
            sentiment_data = {"sentiment": "neutral", "confidence": 0.5, "raw_result": result}
        
        processing_time = time.time() - start_time
        
        print(f"😊 情感分析完成 - 耗时: {processing_time:.2f}秒")
        
        return {
            "sentiment_result": sentiment_data,
            "sentiment_time": processing_time
        }
        
    except Exception as e:
        processing_time = time.time() - start_time
        print(f"❌ 情感分析失败: {e} - 耗时: {processing_time:.2f}秒")
        return {
            "sentiment_result": f"分析失败: {str(e)}",
            "sentiment_time": processing_time
        }


def extract_keywords(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    关键词提取节点
    
    从文本中提取关键词和主题
    
    Args:
        state: 包含文本的状态字典
        
    Returns:
        Dict: 包含关键词提取结果的状态
    """
    text = state.get("text", "")
    start_time = time.time()
    
    llm = setup_llm()
    if not llm:
        return {"keywords_result": "LLM服务不可用"}
    
    prompt = f"""
    请从以下文本中提取关键词和主题：
    
    文本: {text}
    
    请返回JSON格式的结果，包含：
    {{
        "keywords": ["关键词列表"],
        "topics": ["主题列表"],
        "entities": ["实体列表"],
        "importance_scores": {{"词汇": 分数}}
    }}
    """
    
    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        result = response.content
        
        # 尝试解析JSON
        try:
            keywords_data = json.loads(result)
        except:
            keywords_data = {"keywords": [], "topics": [], "raw_result": result}
        
        processing_time = time.time() - start_time
        
        print(f"🔑 关键词提取完成 - 耗时: {processing_time:.2f}秒")
        
        return {
            "keywords_result": keywords_data,
            "keywords_time": processing_time
        }
        
    except Exception as e:
        processing_time = time.time() - start_time
        print(f"❌ 关键词提取失败: {e} - 耗时: {processing_time:.2f}秒")
        return {
            "keywords_result": f"提取失败: {str(e)}",
            "keywords_time": processing_time
        }


def summarize_text(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    文本摘要节点
    
    生成文本摘要
    
    Args:
        state: 包含文本的状态字典
        
    Returns:
        Dict: 包含摘要结果的状态
    """
    text = state.get("text", "")
    start_time = time.time()
    
    llm = setup_llm()
    if not llm:
        return {"summary_result": "LLM服务不可用"}
    
    prompt = f"""
    请为以下文本生成摘要：
    
    文本: {text}
    
    请返回JSON格式的结果，包含：
    {{
        "short_summary": "简短摘要（1-2句）",
        "detailed_summary": "详细摘要（3-5句）",
        "main_points": ["要点列表"],
        "word_count": 原文字数,
        "compression_ratio": 压缩比例
    }}
    """
    
    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        result = response.content
        
        # 尝试解析JSON
        try:
            summary_data = json.loads(result)
        except:
            summary_data = {"short_summary": result[:200], "raw_result": result}
        
        processing_time = time.time() - start_time
        
        print(f"📝 文本摘要完成 - 耗时: {processing_time:.2f}秒")
        
        return {
            "summary_result": summary_data,
            "summary_time": processing_time
        }
        
    except Exception as e:
        processing_time = time.time() - start_time
        print(f"❌ 文本摘要失败: {e} - 耗时: {processing_time:.2f}秒")
        return {
            "summary_result": f"摘要失败: {str(e)}",
            "summary_time": processing_time
        }


def classify_text(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    文本分类节点
    
    对文本进行分类
    
    Args:
        state: 包含文本的状态字典
        
    Returns:
        Dict: 包含分类结果的状态
    """
    text = state.get("text", "")
    start_time = time.time()
    
    llm = setup_llm()
    if not llm:
        return {"classification_result": "LLM服务不可用"}
    
    prompt = f"""
    请对以下文本进行分类：
    
    文本: {text}
    
    请返回JSON格式的结果，包含：
    {{
        "primary_category": "主要类别",
        "secondary_categories": ["次要类别列表"],
        "confidence_scores": {{"类别": 置信度}},
        "genre": "文本体裁",
        "domain": "领域分类"
    }}
    
    可能的类别包括：新闻、科技、娱乐、体育、政治、经济、教育、健康、旅游、美食等
    """
    
    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        result = response.content
        
        # 尝试解析JSON
        try:
            classification_data = json.loads(result)
        except:
            classification_data = {"primary_category": "未分类", "raw_result": result}
        
        processing_time = time.time() - start_time
        
        print(f"📂 文本分类完成 - 耗时: {processing_time:.2f}秒")
        
        return {
            "classification_result": classification_data,
            "classification_time": processing_time
        }
        
    except Exception as e:
        processing_time = time.time() - start_time
        print(f"❌ 文本分类失败: {e} - 耗时: {processing_time:.2f}秒")
        return {
            "classification_result": f"分类失败: {str(e)}",
            "classification_time": processing_time
        }


def aggregate_results(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    结果聚合节点
    
    聚合所有并行任务的结果
    
    Args:
        state: 包含所有任务结果的状态字典
        
    Returns:
        Dict: 聚合后的最终结果
    """
    print("🔄 开始聚合并行任务结果...")
    
    # 收集所有结果
    sentiment_result = state.get("sentiment_result", {})
    keywords_result = state.get("keywords_result", {})
    summary_result = state.get("summary_result", {})
    classification_result = state.get("classification_result", {})
    
    # 收集处理时间
    processing_times = {
        "sentiment": state.get("sentiment_time", 0),
        "keywords": state.get("keywords_time", 0),
        "summary": state.get("summary_time", 0),
        "classification": state.get("classification_time", 0)
    }
    
    total_time = max(processing_times.values())  # 并行执行，取最长时间
    sequential_time = sum(processing_times.values())  # 如果顺序执行的时间
    
    # 创建综合分析报告
    comprehensive_analysis = {
        "text_analysis": {
            "sentiment": sentiment_result,
            "keywords": keywords_result,
            "summary": summary_result,
            "classification": classification_result
        },
        "performance_metrics": {
            "parallel_execution_time": total_time,
            "sequential_execution_time": sequential_time,
            "time_saved": sequential_time - total_time,
            "efficiency_gain": f"{((sequential_time - total_time) / sequential_time * 100):.1f}%" if sequential_time > 0 else "0%",
            "individual_times": processing_times
        },
        "analysis_summary": {
            "total_tasks": 4,
            "successful_tasks": sum(1 for result in [sentiment_result, keywords_result, summary_result, classification_result] if isinstance(result, dict)),
            "failed_tasks": sum(1 for result in [sentiment_result, keywords_result, summary_result, classification_result] if isinstance(result, str))
        }
    }
    
    print(f"✅ 结果聚合完成")
    print(f"⏱️  并行执行时间: {total_time:.2f}秒")
    print(f"⚡ 相比顺序执行节省: {sequential_time - total_time:.2f}秒")
    print(f"📈 效率提升: {comprehensive_analysis['performance_metrics']['efficiency_gain']}")
    
    return {
        "final_analysis": comprehensive_analysis,
        "execution_completed": True
    }


def create_parallel_workflow():
    """
    创建并行执行工作流
    
    构建一个同时执行多个文本分析任务的工作流
    
    Returns:
        CompiledGraph: 编译后的工作流图
    """
    # 创建状态图
    workflow = StateGraph(dict)
    
    # 添加并行执行的节点
    workflow.add_node("sentiment_analysis", analyze_sentiment)
    workflow.add_node("keyword_extraction", extract_keywords)
    workflow.add_node("text_summarization", summarize_text)
    workflow.add_node("text_classification", classify_text)
    workflow.add_node("result_aggregation", aggregate_results)
    
    # 设置多个入口点（并行开始）
    workflow.set_entry_point("sentiment_analysis")
    workflow.set_entry_point("keyword_extraction")
    workflow.set_entry_point("text_summarization")
    workflow.set_entry_point("text_classification")
    
    # 所有并行任务完成后聚合结果
    workflow.add_edge("sentiment_analysis", "result_aggregation")
    workflow.add_edge("keyword_extraction", "result_aggregation")
    workflow.add_edge("text_summarization", "result_aggregation")
    workflow.add_edge("text_classification", "result_aggregation")
    
    # 聚合完成后结束
    workflow.add_edge("result_aggregation", END)
    
    # 编译工作流
    app = workflow.compile()
    
    return app


def create_sequential_workflow():
    """
    创建顺序执行工作流（用于性能对比）
    
    构建一个顺序执行文本分析任务的工作流
    
    Returns:
        CompiledGraph: 编译后的工作流图
    """
    # 创建状态图
    workflow = StateGraph(dict)
    
    # 添加顺序执行的节点
    workflow.add_node("sentiment_analysis", analyze_sentiment)
    workflow.add_node("keyword_extraction", extract_keywords)
    workflow.add_node("text_summarization", summarize_text)
    workflow.add_node("text_classification", classify_text)
    workflow.add_node("result_aggregation", aggregate_results)
    
    # 设置入口点
    workflow.set_entry_point("sentiment_analysis")
    
    # 顺序连接
    workflow.add_edge("sentiment_analysis", "keyword_extraction")
    workflow.add_edge("keyword_extraction", "text_summarization")
    workflow.add_edge("text_summarization", "text_classification")
    workflow.add_edge("text_classification", "result_aggregation")
    
    # 聚合完成后结束
    workflow.add_edge("result_aggregation", END)
    
    # 编译工作流
    app = workflow.compile()
    
    return app


def run_parallel_demo():
    """
    运行并行执行演示
    
    演示并行工作流的执行和性能优势
    """
    print("🚀 并行执行工作流演示")
    print("=" * 50)
    
    # 测试文本
    test_text = """
    人工智能技术正在快速发展，深度学习和机器学习算法在各个领域都取得了突破性进展。
    从自然语言处理到计算机视觉，从推荐系统到自动驾驶，AI技术正在改变我们的生活方式。
    然而，随着技术的进步，我们也需要关注AI的伦理问题和社会影响。
    如何确保AI技术的发展能够造福人类，而不是带来负面影响，这是我们需要深入思考的问题。
    未来，AI技术将继续演进，我们期待看到更多创新应用的出现。
    """
    
    print(f"📄 测试文本: {test_text[:100]}...")
    print("\n🔄 开始并行执行分析任务...")
    print("-" * 40)
    
    # 创建并行工作流
    parallel_app = create_parallel_workflow()
    
    try:
        start_time = time.time()
        result = parallel_app.invoke({"text": test_text})
        total_time = time.time() - start_time
        
        print(f"\n✅ 并行执行完成 - 总耗时: {total_time:.2f}秒")
        
        # 显示结果
        final_analysis = result.get("final_analysis", {})
        
        print("\n📊 分析结果概览:")
        print("-" * 30)
        
        # 情感分析结果
        sentiment = final_analysis.get("text_analysis", {}).get("sentiment", {})
        if isinstance(sentiment, dict):
            print(f"😊 情感分析: {sentiment.get('sentiment', '未知')} (置信度: {sentiment.get('confidence', 0)})")
        
        # 关键词提取结果
        keywords = final_analysis.get("text_analysis", {}).get("keywords", {})
        if isinstance(keywords, dict):
            print(f"🔑 关键词: {', '.join(keywords.get('keywords', [])[:5])}")
        
        # 摘要结果
        summary = final_analysis.get("text_analysis", {}).get("summary", {})
        if isinstance(summary, dict):
            print(f"📝 摘要: {summary.get('short_summary', '无摘要')[:100]}...")
        
        # 分类结果
        classification = final_analysis.get("text_analysis", {}).get("classification", {})
        if isinstance(classification, dict):
            print(f"📂 分类: {classification.get('primary_category', '未分类')}")
        
        # 性能指标
        performance = final_analysis.get("performance_metrics", {})
        print(f"\n⚡ 性能指标:")
        print(f"   并行执行时间: {performance.get('parallel_execution_time', 0):.2f}秒")
        print(f"   顺序执行时间: {performance.get('sequential_execution_time', 0):.2f}秒")
        print(f"   节省时间: {performance.get('time_saved', 0):.2f}秒")
        print(f"   效率提升: {performance.get('efficiency_gain', '0%')}")
        
    except Exception as e:
        print(f"❌ 并行执行失败: {str(e)}")


def run_performance_comparison():
    """
    运行性能对比演示
    
    对比并行执行和顺序执行的性能差异
    """
    print("\n🏁 性能对比演示")
    print("=" * 50)
    
    test_text = """
    区块链技术作为一种分布式账本技术，正在金融、供应链、医疗等多个行业中得到应用。
    它的去中心化特性和不可篡改性为数据安全和信任建立提供了新的解决方案。
    然而，区块链技术也面临着可扩展性、能耗和监管等挑战。
    随着技术的不断成熟，我们期待看到更多实用的区块链应用落地。
    """
    
    print(f"📄 测试文本: {test_text[:80]}...")
    
    # 并行执行测试
    print("\n🔄 测试1: 并行执行")
    print("-" * 30)
    
    parallel_app = create_parallel_workflow()
    
    start_time = time.time()
    try:
        parallel_result = parallel_app.invoke({"text": test_text})
        parallel_time = time.time() - start_time
        print(f"✅ 并行执行完成 - 耗时: {parallel_time:.2f}秒")
    except Exception as e:
        parallel_time = float('inf')
        print(f"❌ 并行执行失败: {str(e)}")
    
    # 顺序执行测试
    print("\n🔄 测试2: 顺序执行")
    print("-" * 30)
    
    sequential_app = create_sequential_workflow()
    
    start_time = time.time()
    try:
        sequential_result = sequential_app.invoke({"text": test_text})
        sequential_time = time.time() - start_time
        print(f"✅ 顺序执行完成 - 耗时: {sequential_time:.2f}秒")
    except Exception as e:
        sequential_time = float('inf')
        print(f"❌ 顺序执行失败: {str(e)}")
    
    # 性能对比
    print("\n📊 性能对比结果:")
    print("=" * 30)
    
    if parallel_time != float('inf') and sequential_time != float('inf'):
        time_saved = sequential_time - parallel_time
        efficiency_gain = (time_saved / sequential_time * 100) if sequential_time > 0 else 0
        
        print(f"⚡ 并行执行: {parallel_time:.2f}秒")
        print(f"🐌 顺序执行: {sequential_time:.2f}秒")
        print(f"💾 节省时间: {time_saved:.2f}秒")
        print(f"📈 效率提升: {efficiency_gain:.1f}%")
        print(f"🚀 速度倍数: {sequential_time/parallel_time:.1f}x")
    else:
        print("❌ 无法完成性能对比（执行失败）")


def interactive_parallel_demo():
    """
    交互式并行执行演示
    
    允许用户输入文本并观察并行处理过程
    """
    print("\n🎯 交互式并行执行演示")
    print("=" * 50)
    print("系统会并行执行多个文本分析任务")
    
    app = create_parallel_workflow()
    
    while True:
        print("\n请输入要分析的文本（输入 'quit' 退出）:")
        text = input("> ").strip()
        
        if text.lower() in ['quit', 'exit', '退出', 'q']:
            print("👋 感谢使用！")
            break
            
        if not text:
            print("❌ 请输入有效文本")
            continue
            
        if len(text) < 20:
            print("⚠️  建议输入更长的文本以获得更好的分析效果")
            
        print(f"\n🔄 正在并行分析文本...")
        print("-" * 40)
        
        try:
            start_time = time.time()
            result = app.invoke({"text": text})
            total_time = time.time() - start_time
            
            print(f"\n✅ 分析完成 - 总耗时: {total_time:.2f}秒")
            
            # 显示简化结果
            final_analysis = result.get("final_analysis", {})
            text_analysis = final_analysis.get("text_analysis", {})
            
            print("\n📊 分析结果:")
            print("-" * 20)
            
            # 显示各项分析结果
            for analysis_type, analysis_result in text_analysis.items():
                if isinstance(analysis_result, dict):
                    print(f"\n{analysis_type.upper()}:")
                    for key, value in list(analysis_result.items())[:3]:  # 只显示前3项
                        if isinstance(value, list):
                            print(f"  {key}: {', '.join(map(str, value[:3]))}")
                        else:
                            print(f"  {key}: {str(value)[:100]}")
                            
        except Exception as e:
            print(f"❌ 分析失败: {str(e)}")


if __name__ == "__main__":
    print("LangGraph并行执行演示")
    print("=" * 50)
    
    if not setup_llm():
        print("❌ 环境配置失败，请检查API密钥设置")
        exit(1)
    
    print("\n请选择演示模式:")
    print("1. 基础并行演示")
    print("2. 性能对比演示")
    print("3. 交互式演示")
    
    choice = input("请输入选择 (1/2/3): ").strip()
    
    if choice == "1":
        run_parallel_demo()
    elif choice == "2":
        run_performance_comparison()
    elif choice == "3":
        interactive_parallel_demo()
    else:
        print("❌ 无效选择，运行基础演示")
        run_parallel_demo()