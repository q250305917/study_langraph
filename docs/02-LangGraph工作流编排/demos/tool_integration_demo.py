#!/usr/bin/env python3
"""
LangGraph工具集成演示

本文件演示了如何使用LangGraph集成各种工具，包括：
1. 自定义工具创建
2. 工具执行器使用
3. 多工具协作
4. 工具链编排
5. 动态工具选择

作者: LangChain学习教程
创建时间: 2024年1月
"""

import os
import json
import time
import random
import requests
from typing import Dict, Any, List, Optional, Literal
from datetime import datetime, timedelta
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolExecutor
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage
from langchain.tools import BaseTool, StructuredTool
from langchain.pydantic_v1 import BaseModel, Field
from langchain.callbacks.manager import CallbackManagerForToolRun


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


# 自定义工具类
class CalculatorTool(BaseTool):
    """
    计算器工具
    
    支持基本的数学运算
    """
    name = "calculator"
    description = "执行基本数学运算，支持加减乘除和简单函数"
    
    def _run(
        self,
        expression: str,
        run_manager: Optional[CallbackManagerForToolRun] = None,
    ) -> str:
        """
        执行数学表达式计算
        
        Args:
            expression: 数学表达式
            run_manager: 回调管理器
            
        Returns:
            str: 计算结果
        """
        try:
            # 安全的数学表达式评估
            allowed_names = {
                k: v for k, v in __builtins__.items() if k in ['abs', 'round', 'min', 'max']
            }
            allowed_names.update({
                'pow': pow,
                'sqrt': lambda x: x ** 0.5,
                'pi': 3.14159265359,
                'e': 2.71828182846
            })
            
            # 移除危险字符
            safe_expression = expression.replace('__', '').replace('import', '').replace('exec', '')
            
            result = eval(safe_expression, {"__builtins__": {}}, allowed_names)
            return f"计算结果: {result}"
            
        except Exception as e:
            return f"计算错误: {str(e)}"


class WeatherTool(BaseTool):
    """
    天气查询工具
    
    模拟天气API调用
    """
    name = "weather"
    description = "查询指定城市的天气信息"
    
    def _run(
        self,
        city: str,
        run_manager: Optional[CallbackManagerForToolRun] = None,
    ) -> str:
        """
        查询天气信息
        
        Args:
            city: 城市名称
            run_manager: 回调管理器
            
        Returns:
            str: 天气信息
        """
        try:
            # 模拟API调用延迟
            time.sleep(random.uniform(0.5, 1.5))
            
            # 模拟天气数据
            weather_conditions = ['晴朗', '多云', '小雨', '阴天', '雷阵雨']
            temperatures = list(range(15, 35))
            humidity = list(range(40, 90))
            
            weather_data = {
                'city': city,
                'condition': random.choice(weather_conditions),
                'temperature': random.choice(temperatures),
                'humidity': random.choice(humidity),
                'wind_speed': random.randint(5, 25),
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            
            return json.dumps(weather_data, ensure_ascii=False, indent=2)
            
        except Exception as e:
            return f"天气查询失败: {str(e)}"


class DatabaseTool(BaseTool):
    """
    数据库查询工具
    
    模拟数据库操作
    """
    name = "database"
    description = "执行数据库查询操作，支持用户信息查询"
    
    def __init__(self):
        super().__init__()
        # 模拟数据库数据
        self.mock_data = {
            'users': [
                {'id': 1, 'name': '张三', 'age': 28, 'city': '北京', 'job': '工程师'},
                {'id': 2, 'name': '李四', 'age': 32, 'city': '上海', 'job': '设计师'},
                {'id': 3, 'name': '王五', 'age': 25, 'city': '广州', 'job': '产品经理'},
                {'id': 4, 'name': '赵六', 'age': 30, 'city': '深圳', 'job': '数据分析师'},
                {'id': 5, 'name': '钱七', 'age': 27, 'city': '杭州', 'job': '运营专员'}
            ],
            'orders': [
                {'id': 101, 'user_id': 1, 'amount': 299.99, 'status': '已完成'},
                {'id': 102, 'user_id': 2, 'amount': 599.50, 'status': '处理中'},
                {'id': 103, 'user_id': 1, 'amount': 199.00, 'status': '已取消'},
                {'id': 104, 'user_id': 3, 'amount': 899.99, 'status': '已完成'},
                {'id': 105, 'user_id': 4, 'amount': 399.00, 'status': '已发货'}
            ]
        }
    
    def _run(
        self,
        query: str,
        run_manager: Optional[CallbackManagerForToolRun] = None,
    ) -> str:
        """
        执行数据库查询
        
        Args:
            query: 查询语句或查询描述
            run_manager: 回调管理器
            
        Returns:
            str: 查询结果
        """
        try:
            # 模拟查询延迟
            time.sleep(random.uniform(0.3, 1.0))
            
            query_lower = query.lower()
            
            # 简单的查询解析
            if 'user' in query_lower or '用户' in query_lower:
                if 'all' in query_lower or '所有' in query_lower:
                    return json.dumps(self.mock_data['users'], ensure_ascii=False, indent=2)
                elif 'count' in query_lower or '数量' in query_lower:
                    return f"用户总数: {len(self.mock_data['users'])}"
                else:
                    # 返回随机用户
                    user = random.choice(self.mock_data['users'])
                    return json.dumps(user, ensure_ascii=False, indent=2)
            
            elif 'order' in query_lower or '订单' in query_lower:
                if 'all' in query_lower or '所有' in query_lower:
                    return json.dumps(self.mock_data['orders'], ensure_ascii=False, indent=2)
                elif 'count' in query_lower or '数量' in query_lower:
                    return f"订单总数: {len(self.mock_data['orders'])}"
                else:
                    # 返回随机订单
                    order = random.choice(self.mock_data['orders'])
                    return json.dumps(order, ensure_ascii=False, indent=2)
            
            else:
                return "支持的查询: 用户信息(user)、订单信息(order)，可添加 'all' 或 'count' 修饰符"
                
        except Exception as e:
            return f"数据库查询失败: {str(e)}"


class FileOperationTool(BaseTool):
    """
    文件操作工具
    
    支持基本的文件读写操作
    """
    name = "file_operations"
    description = "执行文件操作，包括读取、写入、列表等"
    
    def _run(
        self,
        operation: str,
        run_manager: Optional[CallbackManagerForToolRun] = None,
    ) -> str:
        """
        执行文件操作
        
        Args:
            operation: 操作描述，格式如 "read:filename" 或 "write:filename:content"
            run_manager: 回调管理器
            
        Returns:
            str: 操作结果
        """
        try:
            parts = operation.split(':', 2)
            op_type = parts[0].lower()
            
            if op_type == 'read' and len(parts) >= 2:
                filename = parts[1]
                try:
                    with open(filename, 'r', encoding='utf-8') as f:
                        content = f.read()
                    return f"文件内容:\n{content[:500]}{'...' if len(content) > 500 else ''}"
                except FileNotFoundError:
                    return f"文件不存在: {filename}"
                except Exception as e:
                    return f"读取文件失败: {str(e)}"
            
            elif op_type == 'write' and len(parts) >= 3:
                filename = parts[1]
                content = parts[2]
                try:
                    with open(filename, 'w', encoding='utf-8') as f:
                        f.write(content)
                    return f"成功写入文件: {filename}"
                except Exception as e:
                    return f"写入文件失败: {str(e)}"
            
            elif op_type == 'list':
                import os
                try:
                    files = os.listdir('.')
                    return f"当前目录文件:\n" + '\n'.join(files[:20])
                except Exception as e:
                    return f"列出文件失败: {str(e)}"
            
            else:
                return "支持的操作: read:filename, write:filename:content, list"
                
        except Exception as e:
            return f"文件操作失败: {str(e)}"


def create_structured_tools():
    """
    创建结构化工具
    
    使用StructuredTool创建更复杂的工具
    
    Returns:
        List[StructuredTool]: 结构化工具列表
    """
    
    def search_web(query: str, max_results: int = 5) -> str:
        """
        模拟网络搜索
        
        Args:
            query: 搜索查询
            max_results: 最大结果数
            
        Returns:
            str: 搜索结果
        """
        # 模拟搜索延迟
        time.sleep(random.uniform(1.0, 2.0))
        
        # 模拟搜索结果
        mock_results = [
            f"关于'{query}'的搜索结果 {i+1}: 这是一个模拟的搜索结果，包含了相关信息。"
            for i in range(min(max_results, 5))
        ]
        
        return "\n".join(mock_results)
    
    def send_email(to: str, subject: str, body: str) -> str:
        """
        模拟发送邮件
        
        Args:
            to: 收件人
            subject: 主题
            body: 邮件内容
            
        Returns:
            str: 发送结果
        """
        # 模拟发送延迟
        time.sleep(random.uniform(0.5, 1.5))
        
        return f"邮件已发送到 {to}\n主题: {subject}\n内容预览: {body[:50]}..."
    
    def generate_report(data_source: str, report_type: str = "summary") -> str:
        """
        生成报告
        
        Args:
            data_source: 数据源
            report_type: 报告类型
            
        Returns:
            str: 生成的报告
        """
        # 模拟报告生成
        time.sleep(random.uniform(1.0, 3.0))
        
        report = f"""
        {report_type.upper()}报告
        ================
        
        数据源: {data_source}
        生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
        
        报告摘要:
        - 数据处理完成
        - 分析结果已生成
        - 建议已整理
        
        详细内容:
        1. 数据概览: 共处理了{random.randint(100, 1000)}条记录
        2. 关键指标: 平均值{random.randint(50, 200)}, 最大值{random.randint(200, 500)}
        3. 趋势分析: 呈现{random.choice(['上升', '下降', '稳定'])}趋势
        4. 建议: 建议继续{random.choice(['优化', '监控', '调整'])}相关指标
        """
        
        return report
    
    # 创建结构化工具
    tools = [
        StructuredTool.from_function(
            func=search_web,
            name="web_search",
            description="在网络上搜索信息"
        ),
        StructuredTool.from_function(
            func=send_email,
            name="email_sender",
            description="发送电子邮件"
        ),
        StructuredTool.from_function(
            func=generate_report,
            name="report_generator",
            description="基于数据源生成报告"
        )
    ]
    
    return tools


def tool_selector(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    工具选择节点
    
    根据用户请求选择合适的工具
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 包含选择的工具信息的状态
    """
    user_request = state.get("user_request", "")
    available_tools = state.get("available_tools", [])
    
    print(f"🔍 分析用户请求: {user_request}")
    
    # 简单的工具选择逻辑
    tool_keywords = {
        'calculator': ['计算', '数学', '运算', '加', '减', '乘', '除', '求和'],
        'weather': ['天气', '气温', '下雨', '晴天', '温度', '湿度'],
        'database': ['查询', '数据库', '用户', '订单', '数据', '信息'],
        'file_operations': ['文件', '读取', '写入', '保存', '打开'],
        'web_search': ['搜索', '查找', '网络', '百度', '谷歌'],
        'email_sender': ['邮件', '发送', '通知', 'email'],
        'report_generator': ['报告', '分析', '总结', '统计']
    }
    
    selected_tools = []
    confidence_scores = {}
    
    for tool_name, keywords in tool_keywords.items():
        score = sum(1 for keyword in keywords if keyword in user_request)
        if score > 0:
            selected_tools.append(tool_name)
            confidence_scores[tool_name] = score
    
    # 如果没有明确匹配，选择最通用的工具
    if not selected_tools:
        selected_tools = ['web_search']  # 默认使用搜索
        confidence_scores['web_search'] = 0.5
    
    # 按置信度排序
    selected_tools.sort(key=lambda x: confidence_scores.get(x, 0), reverse=True)
    
    print(f"🛠️ 选择的工具: {selected_tools[:3]}")
    
    return {
        "selected_tools": selected_tools[:3],  # 最多选择3个工具
        "tool_confidence": confidence_scores,
        "tool_selection_timestamp": datetime.now().isoformat()
    }


def execute_tools(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    工具执行节点
    
    执行选择的工具
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 包含工具执行结果的状态
    """
    selected_tools = state.get("selected_tools", [])
    user_request = state.get("user_request", "")
    all_tools = state.get("all_tools", {})
    
    if not selected_tools:
        return {"tool_results": [], "execution_success": False}
    
    print(f"⚙️ 执行工具: {selected_tools}")
    
    tool_results = []
    
    for tool_name in selected_tools:
        if tool_name not in all_tools:
            print(f"❌ 工具不存在: {tool_name}")
            continue
        
        try:
            print(f"🔄 正在执行: {tool_name}")
            
            tool = all_tools[tool_name]
            
            # 根据工具类型准备参数
            if tool_name == 'calculator':
                # 提取数学表达式
                import re
                math_pattern = r'[0-9+\-*/().\s]+'
                matches = re.findall(math_pattern, user_request)
                expression = matches[0] if matches else "1+1"
                result = tool.run(expression)
            
            elif tool_name == 'weather':
                # 提取城市名
                cities = ['北京', '上海', '广州', '深圳', '杭州', '南京', '成都', '武汉']
                city = next((c for c in cities if c in user_request), '北京')
                result = tool.run(city)
            
            elif tool_name == 'database':
                result = tool.run(user_request)
            
            elif tool_name == 'file_operations':
                # 简化的文件操作
                if '读取' in user_request or 'read' in user_request.lower():
                    result = tool.run("list")
                else:
                    result = tool.run("list")
            
            elif tool_name == 'web_search':
                # 提取搜索关键词
                query = user_request.replace('搜索', '').replace('查找', '').strip()
                result = tool.run(query or user_request)
            
            elif tool_name == 'email_sender':
                result = tool.run(
                    to="user@example.com",
                    subject="关于您的请求",
                    body=f"您的请求: {user_request}"
                )
            
            elif tool_name == 'report_generator':
                result = tool.run(
                    data_source="用户请求数据",
                    report_type="分析"
                )
            
            else:
                result = f"工具 {tool_name} 执行完成"
            
            tool_results.append({
                "tool_name": tool_name,
                "result": result,
                "timestamp": datetime.now().isoformat(),
                "success": True
            })
            
            print(f"✅ {tool_name} 执行成功")
            
        except Exception as e:
            error_result = {
                "tool_name": tool_name,
                "error": str(e),
                "timestamp": datetime.now().isoformat(),
                "success": False
            }
            tool_results.append(error_result)
            print(f"❌ {tool_name} 执行失败: {str(e)}")
    
    return {
        "tool_results": tool_results,
        "execution_success": len([r for r in tool_results if r.get("success", False)]) > 0
    }


def result_synthesizer(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    结果综合节点
    
    综合多个工具的执行结果
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 包含综合结果的状态
    """
    tool_results = state.get("tool_results", [])
    user_request = state.get("user_request", "")
    
    if not tool_results:
        return {
            "final_response": "抱歉，没有工具能够处理您的请求。",
            "synthesis_success": False
        }
    
    print("🔄 正在综合工具结果...")
    
    # 分离成功和失败的结果
    successful_results = [r for r in tool_results if r.get("success", False)]
    failed_results = [r for r in tool_results if not r.get("success", False)]
    
    if not successful_results:
        return {
            "final_response": "抱歉，所有工具执行都失败了。请检查您的请求或稍后重试。",
            "synthesis_success": False,
            "failed_tools": [r["tool_name"] for r in failed_results]
        }
    
    # 构建综合响应
    response_parts = []
    response_parts.append(f"根据您的请求 \"{user_request}\"，我使用了以下工具为您处理：\n")
    
    for i, result in enumerate(successful_results, 1):
        tool_name = result["tool_name"]
        tool_result = result["result"]
        
        response_parts.append(f"{i}. **{tool_name}工具结果**:")
        
        # 格式化不同工具的结果
        if tool_name == 'calculator':
            response_parts.append(f"   {tool_result}")
        elif tool_name == 'weather':
            try:
                weather_data = json.loads(tool_result)
                response_parts.append(f"   {weather_data['city']}天气: {weather_data['condition']}, 温度{weather_data['temperature']}°C")
            except:
                response_parts.append(f"   {tool_result[:100]}...")
        elif tool_name == 'database':
            response_parts.append(f"   数据库查询结果: {tool_result[:200]}...")
        elif tool_name == 'web_search':
            response_parts.append(f"   搜索结果: {tool_result[:200]}...")
        else:
            response_parts.append(f"   {tool_result[:200]}...")
        
        response_parts.append("")  # 空行分隔
    
    # 添加失败工具的信息
    if failed_results:
        response_parts.append("⚠️ 以下工具执行失败:")
        for result in failed_results:
            response_parts.append(f"   - {result['tool_name']}: {result.get('error', '未知错误')}")
        response_parts.append("")
    
    # 添加总结
    response_parts.append("📊 处理总结:")
    response_parts.append(f"   - 成功执行工具: {len(successful_results)}个")
    response_parts.append(f"   - 失败工具: {len(failed_results)}个")
    response_parts.append(f"   - 处理时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    final_response = "\n".join(response_parts)
    
    print("✅ 结果综合完成")
    
    return {
        "final_response": final_response,
        "synthesis_success": True,
        "successful_tools": [r["tool_name"] for r in successful_results],
        "failed_tools": [r["tool_name"] for r in failed_results]
    }


def create_tool_integration_workflow():
    """
    创建工具集成工作流
    
    构建包含工具选择、执行和结果综合的工作流
    
    Returns:
        CompiledGraph: 编译后的工作流图
    """
    # 创建所有工具
    basic_tools = [
        CalculatorTool(),
        WeatherTool(),
        DatabaseTool(),
        FileOperationTool()
    ]
    
    structured_tools = create_structured_tools()
    
    all_tools = {}
    for tool in basic_tools + structured_tools:
        all_tools[tool.name] = tool
    
    # 创建状态图
    workflow = StateGraph(dict)
    
    # 添加节点
    workflow.add_node("tool_selector", tool_selector)
    workflow.add_node("execute_tools", execute_tools)
    workflow.add_node("result_synthesizer", result_synthesizer)
    
    # 设置入口点
    workflow.set_entry_point("tool_selector")
    
    # 添加边
    workflow.add_edge("tool_selector", "execute_tools")
    workflow.add_edge("execute_tools", "result_synthesizer")
    workflow.add_edge("result_synthesizer", END)
    
    # 编译工作流
    app = workflow.compile()
    
    # 将工具信息添加到应用中
    app.all_tools = all_tools
    
    return app


def run_tool_integration_demo():
    """
    运行工具集成演示
    
    演示不同类型的工具集成和协作
    """
    print("🚀 工具集成工作流演示")
    print("=" * 50)
    
    app = create_tool_integration_workflow()
    
    # 测试不同类型的请求
    test_requests = [
        "帮我计算 25 * 4 + 100 的结果",
        "查询北京的天气情况",
        "从数据库中查询所有用户信息",
        "搜索关于人工智能的最新信息",
        "生成一份关于销售数据的分析报告",
        "计算圆周率乘以半径5的平方，然后查询上海天气，最后搜索相关信息"  # 多工具协作
    ]
    
    for i, request in enumerate(test_requests, 1):
        print(f"\n📝 测试请求 {i}: {request}")
        print("=" * 60)
        
        try:
            result = app.invoke({
                "user_request": request,
                "all_tools": app.all_tools
            })
            
            # 显示处理结果
            if result.get("synthesis_success", False):
                print("\n✅ 处理成功")
                print("\n📄 最终响应:")
                print("-" * 40)
                print(result["final_response"])
                print("-" * 40)
                
                successful_tools = result.get("successful_tools", [])
                if successful_tools:
                    print(f"\n🛠️ 成功使用的工具: {', '.join(successful_tools)}")
                
                failed_tools = result.get("failed_tools", [])
                if failed_tools:
                    print(f"⚠️ 失败的工具: {', '.join(failed_tools)}")
            else:
                print("\n❌ 处理失败")
                print(f"原因: {result.get('final_response', '未知错误')}")
            
        except Exception as e:
            print(f"❌ 执行失败: {str(e)}")
        
        if i < len(test_requests):
            input("\n按回车继续下一个测试...")


def interactive_tool_demo():
    """
    交互式工具集成演示
    
    允许用户输入真实请求并观察工具选择和执行过程
    """
    print("\n🎯 交互式工具集成演示")
    print("=" * 50)
    print("可用的工具类型:")
    print("- 计算器: 数学运算")
    print("- 天气查询: 城市天气信息")
    print("- 数据库: 用户和订单查询")
    print("- 文件操作: 文件读写")
    print("- 网络搜索: 信息搜索")
    print("- 邮件发送: 发送通知")
    print("- 报告生成: 数据分析报告")
    
    app = create_tool_integration_workflow()
    
    while True:
        print("\n请输入您的请求（输入 'quit' 退出，'help' 查看示例）:")
        request = input("> ").strip()
        
        if request.lower() in ['quit', 'exit', '退出', 'q']:
            print("👋 感谢使用！")
            break
        
        if request.lower() in ['help', '帮助', 'h']:
            print("\n📚 请求示例:")
            print("- 计算: '计算 100 + 200 * 3'")
            print("- 天气: '查询深圳的天气'")
            print("- 数据: '查询所有用户信息'")
            print("- 搜索: '搜索机器学习相关资料'")
            print("- 报告: '生成销售数据分析报告'")
            print("- 组合: '计算销售额，然后生成报告'")
            continue
        
        if not request:
            print("❌ 请输入有效请求")
            continue
        
        print(f"\n🔄 正在处理请求: {request}")
        print("-" * 50)
        
        try:
            result = app.invoke({
                "user_request": request,
                "all_tools": app.all_tools
            })
            
            # 显示工具选择过程
            selected_tools = result.get("selected_tools", [])
            if selected_tools:
                print(f"\n🛠️ 选择的工具: {', '.join(selected_tools)}")
            
            # 显示工具执行结果
            tool_results = result.get("tool_results", [])
            if tool_results:
                print(f"\n⚙️ 工具执行详情:")
                for tool_result in tool_results:
                    status = "✅" if tool_result.get("success", False) else "❌"
                    tool_name = tool_result["tool_name"]
                    print(f"   {status} {tool_name}")
            
            # 显示最终结果
            if result.get("synthesis_success", False):
                print(f"\n📄 处理结果:")
                print("=" * 40)
                print(result["final_response"])
                print("=" * 40)
            else:
                print(f"\n❌ 处理失败: {result.get('final_response', '未知错误')}")
            
        except Exception as e:
            print(f"❌ 执行异常: {str(e)}")


if __name__ == "__main__":
    print("LangGraph工具集成演示")
    print("=" * 50)
    
    print("\n请选择演示模式:")
    print("1. 自动演示（测试预设请求）")
    print("2. 交互式演示（输入真实请求）")
    
    choice = input("请输入选择 (1/2): ").strip()
    
    if choice == "1":
        run_tool_integration_demo()
    elif choice == "2":
        interactive_tool_demo()
    else:
        print("❌ 无效选择，运行自动演示")
        run_tool_integration_demo()