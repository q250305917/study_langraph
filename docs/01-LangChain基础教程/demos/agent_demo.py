#!/usr/bin/env python3
"""
LangChain 代理系统演示

展示如何创建和使用LangChain代理
"""

import os
import json
import requests
from datetime import datetime
from typing import Optional, Type
from langchain.llms import OpenAI
from langchain.chat_models import ChatOpenAI
from langchain.agents import Tool, AgentType, initialize_agent, AgentExecutor
from langchain.tools import BaseTool
from langchain.callbacks.manager import CallbackManagerForToolRun
from langchain.memory import ConversationBufferMemory
from langchain.schema import AgentAction, AgentFinish
from pydantic import BaseModel, Field


class CalculatorInput(BaseModel):
    """
    计算器工具输入模型
    
    定义计算器工具的输入参数
    """
    expression: str = Field(description="要计算的数学表达式")


class WeatherInput(BaseModel):
    """
    天气查询工具输入模型
    
    定义天气查询工具的输入参数
    """
    city: str = Field(description="要查询天气的城市名称")


class FileOperationInput(BaseModel):
    """
    文件操作工具输入模型
    
    定义文件操作工具的输入参数
    """
    operation: str = Field(description="操作类型：read, write, list")
    file_path: str = Field(description="文件路径")
    content: Optional[str] = Field(default=None, description="写入的内容（仅用于write操作）")


class CalculatorTool(BaseTool):
    """
    自定义计算器工具
    
    提供基础数学计算功能
    """
    name = "calculator"
    description = "用于执行数学计算。输入应该是一个数学表达式。"
    args_schema: Type[BaseModel] = CalculatorInput
    
    def _run(
        self, 
        expression: str, 
        run_manager: Optional[CallbackManagerForToolRun] = None
    ) -> str:
        """
        执行计算
        
        Args:
            expression: 数学表达式
            run_manager: 回调管理器
            
        Returns:
            str: 计算结果
        """
        try:
            # 安全的数学表达式计算
            allowed_names = {
                k: v for k, v in __builtins__.items() if k in ['abs', 'round', 'min', 'max']
            }
            allowed_names.update({
                'sin': __import__('math').sin,
                'cos': __import__('math').cos,
                'tan': __import__('math').tan,
                'sqrt': __import__('math').sqrt,
                'log': __import__('math').log,
                'pi': __import__('math').pi,
                'e': __import__('math').e
            })
            
            result = eval(expression, {"__builtins__": {}}, allowed_names)
            return f"计算结果: {result}"
            
        except Exception as e:
            return f"计算错误: {str(e)}"


class DateTimeTool(BaseTool):
    """
    日期时间工具
    
    提供当前日期时间信息
    """
    name = "datetime"
    description = "获取当前日期和时间信息。不需要输入参数。"
    
    def _run(
        self, 
        query: str = "", 
        run_manager: Optional[CallbackManagerForToolRun] = None
    ) -> str:
        """
        获取当前日期时间
        
        Args:
            query: 查询参数（忽略）
            run_manager: 回调管理器
            
        Returns:
            str: 当前日期时间
        """
        now = datetime.now()
        return f"当前时间: {now.strftime('%Y年%m月%d日 %H:%M:%S')} (星期{['一','二','三','四','五','六','日'][now.weekday()]})"


class MockWeatherTool(BaseTool):
    """
    模拟天气查询工具
    
    提供模拟的天气信息
    """
    name = "weather"
    description = "查询指定城市的天气信息。输入城市名称。"
    args_schema: Type[BaseModel] = WeatherInput
    
    def _run(
        self, 
        city: str, 
        run_manager: Optional[CallbackManagerForToolRun] = None
    ) -> str:
        """
        查询天气信息
        
        Args:
            city: 城市名称
            run_manager: 回调管理器
            
        Returns:
            str: 天气信息
        """
        # 模拟天气数据
        weather_data = {
            "北京": {"temperature": "15°C", "condition": "晴", "humidity": "45%"},
            "上海": {"temperature": "18°C", "condition": "多云", "humidity": "60%"},
            "广州": {"temperature": "25°C", "condition": "小雨", "humidity": "75%"},
            "深圳": {"temperature": "26°C", "condition": "晴", "humidity": "55%"},
            "杭州": {"temperature": "20°C", "condition": "阴", "humidity": "65%"}
        }
        
        if city in weather_data:
            data = weather_data[city]
            return f"{city}天气: {data['condition']}, 温度: {data['temperature']}, 湿度: {data['humidity']}"
        else:
            return f"抱歉，暂时无法获取{city}的天气信息。支持的城市：北京、上海、广州、深圳、杭州"


class FileOperationTool(BaseTool):
    """
    文件操作工具
    
    提供基础的文件读写功能
    """
    name = "file_operations"
    description = "执行文件操作，包括读取、写入和列出文件。操作类型：read, write, list"
    args_schema: Type[BaseModel] = FileOperationInput
    
    def _run(
        self, 
        operation: str, 
        file_path: str, 
        content: Optional[str] = None,
        run_manager: Optional[CallbackManagerForToolRun] = None
    ) -> str:
        """
        执行文件操作
        
        Args:
            operation: 操作类型
            file_path: 文件路径
            content: 文件内容（写入时使用）
            run_manager: 回调管理器
            
        Returns:
            str: 操作结果
        """
        try:
            if operation == "read":
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                return f"文件内容:\n{content}"
                
            elif operation == "write":
                if content is None:
                    return "错误：写入操作需要提供内容"
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                return f"成功写入文件: {file_path}"
                
            elif operation == "list":
                import os
                if os.path.isdir(file_path):
                    files = os.listdir(file_path)
                    return f"目录 {file_path} 中的文件:\n" + "\n".join(files)
                else:
                    return f"错误：{file_path} 不是一个目录"
                    
            else:
                return f"不支持的操作类型: {operation}。支持的操作：read, write, list"
                
        except Exception as e:
            return f"文件操作错误: {str(e)}"


class AgentDemo:
    """
    代理系统演示类
    
    提供完整的代理系统构建和使用示例
    """
    
    def __init__(self):
        """
        初始化代理演示
        """
        self.llm = None
        self.tools = []
        self.agent = None
        self.memory = None
    
    def setup_environment(self) -> bool:
        """
        设置环境和初始化组件
        
        Returns:
            bool: 是否设置成功
        """
        try:
            # 检查API密钥
            if not os.getenv("OPENAI_API_KEY"):
                print("⚠️  请设置 OPENAI_API_KEY 环境变量")
                return False
            
            # 初始化LLM
            self.llm = ChatOpenAI(model_name="gpt-3.5-turbo", temperature=0.3)
            
            # 初始化内存
            self.memory = ConversationBufferMemory(
                memory_key="chat_history",
                return_messages=True
            )
            
            print("✅ 环境设置完成")
            return True
            
        except Exception as e:
            print(f"❌ 环境设置失败: {str(e)}")
            return False
    
    def create_tools(self):
        """
        创建工具集合
        """
        # 自定义工具
        custom_tools = [
            CalculatorTool(),
            DateTimeTool(),
            MockWeatherTool(),
            FileOperationTool()
        ]
        
        # 简单工具
        def search_tool(query: str) -> str:
            """模拟搜索工具"""
            return f"搜索结果：关于'{query}'的信息已找到（这是一个模拟结果）"
        
        def translator_tool(text: str) -> str:
            """模拟翻译工具"""
            translations = {
                "hello": "你好",
                "world": "世界",
                "python": "Python（编程语言）",
                "ai": "人工智能",
                "machine learning": "机器学习"
            }
            
            text_lower = text.lower()
            for en, zh in translations.items():
                if en in text_lower:
                    return f"翻译结果：{text} -> {zh}"
            
            return f"翻译结果：{text} -> （模拟翻译：{text}的中文）"
        
        simple_tools = [
            Tool(
                name="search",
                description="搜索相关信息。输入搜索关键词。",
                func=search_tool
            ),
            Tool(
                name="translator",
                description="翻译英文到中文。输入要翻译的英文文本。",
                func=translator_tool
            )
        ]
        
        self.tools = custom_tools + simple_tools
        print(f"✅ 创建了 {len(self.tools)} 个工具")
        
        # 显示工具信息
        print("\n🛠️ 可用工具：")
        for tool in self.tools:
            print(f"- {tool.name}: {tool.description}")
    
    def create_agent(self, agent_type: str = "zero-shot-react-description"):
        """
        创建代理
        
        Args:
            agent_type: 代理类型
        """
        try:
            if agent_type == "zero-shot-react-description":
                self.agent = initialize_agent(
                    tools=self.tools,
                    llm=self.llm,
                    agent=AgentType.ZERO_SHOT_REACT_DESCRIPTION,
                    memory=self.memory,
                    verbose=True,
                    handle_parsing_errors=True
                )
            elif agent_type == "conversational-react-description":
                self.agent = initialize_agent(
                    tools=self.tools,
                    llm=self.llm,
                    agent=AgentType.CONVERSATIONAL_REACT_DESCRIPTION,
                    memory=self.memory,
                    verbose=True,
                    handle_parsing_errors=True
                )
            else:
                raise ValueError(f"不支持的代理类型: {agent_type}")
            
            print(f"✅ 创建了 {agent_type} 类型的代理")
            
        except Exception as e:
            print(f"❌ 代理创建失败: {str(e)}")
    
    def run_agent(self, query: str):
        """
        运行代理
        
        Args:
            query: 用户查询
        """
        if not self.agent:
            print("❌ 请先创建代理")
            return
        
        try:
            print(f"\n🤖 用户查询: {query}")
            print("=" * 60)
            
            result = self.agent.run(query)
            
            print(f"\n✅ 代理回复: {result}")
            
        except Exception as e:
            print(f"❌ 代理运行失败: {str(e)}")
    
    def test_individual_tools(self):
        """
        测试单个工具
        """
        print("\n🧪 工具测试")
        print("=" * 40)
        
        # 测试计算器
        calc_tool = CalculatorTool()
        print("\n📊 计算器工具测试:")
        print(calc_tool.run("2 + 3 * 4"))
        print(calc_tool.run("sqrt(16) + sin(pi/2)"))
        
        # 测试日期时间
        datetime_tool = DateTimeTool()
        print("\n📅 日期时间工具测试:")
        print(datetime_tool.run(""))
        
        # 测试天气
        weather_tool = MockWeatherTool()
        print("\n🌤️ 天气工具测试:")
        print(weather_tool.run("北京"))
        print(weather_tool.run("纽约"))
        
        # 测试文件操作
        file_tool = FileOperationTool()
        print("\n📁 文件操作工具测试:")
        
        # 创建测试文件
        test_content = "这是一个测试文件\n包含一些示例内容"
        print(file_tool.run("write", "test_file.txt", test_content))
        print(file_tool.run("read", "test_file.txt"))
        
        # 清理测试文件
        try:
            os.remove("test_file.txt")
            print("🗑️ 清理测试文件")
        except:
            pass
    
    def complex_task_demo(self):
        """
        复杂任务演示
        
        展示代理处理多步骤任务的能力
        """
        print("\n🎯 复杂任务演示")
        print("=" * 40)
        
        complex_queries = [
            "请帮我计算 (25 + 15) * 2 的结果，然后告诉我现在的时间",
            "查询北京的天气，如果是晴天就计算 100 * 0.8，如果不是晴天就计算 100 * 0.6",
            "翻译 'machine learning' 到中文，然后搜索相关信息",
            "创建一个文件叫 'weather_report.txt'，内容包含今天的日期和北京的天气信息"
        ]
        
        for i, query in enumerate(complex_queries, 1):
            print(f"\n--- 复杂任务 {i} ---")
            self.run_agent(query)
            print("\n" + "-" * 60)
    
    def error_handling_demo(self):
        """
        错误处理演示
        
        展示代理如何处理错误情况
        """
        print("\n⚠️ 错误处理演示")
        print("=" * 40)
        
        error_queries = [
            "计算 1/0 的结果",
            "查询火星的天气",
            "读取一个不存在的文件 'nonexistent.txt'",
            "使用一个不存在的工具"
        ]
        
        for i, query in enumerate(error_queries, 1):
            print(f"\n--- 错误处理测试 {i} ---")
            self.run_agent(query)
            print("\n" + "-" * 60)
    
    def conversational_demo(self):
        """
        对话式代理演示
        
        展示代理的对话能力
        """
        print("\n💬 对话式代理演示")
        print("=" * 40)
        
        # 重新创建对话式代理
        self.create_agent("conversational-react-description")
        
        conversation = [
            "你好，请告诉我现在的时间",
            "谢谢，现在帮我查一下北京的天气",
            "如果天气不错的话，帮我计算一下 50 * 1.2",
            "把这个计算结果保存到文件 'calculation.txt' 中"
        ]
        
        for i, message in enumerate(conversation, 1):
            print(f"\n--- 对话轮次 {i} ---")
            self.run_agent(message)
            print("\n" + "-" * 60)


def main():
    """
    主函数
    
    运行代理系统演示
    """
    print("🚀 LangChain 代理系统演示")
    print("=" * 60)
    
    # 创建代理演示实例
    agent_demo = AgentDemo()
    
    # 设置环境
    if not agent_demo.setup_environment():
        print("\n💡 提示：")
        print("1. 设置环境变量: export OPENAI_API_KEY='your-key'")
        print("2. 重新运行此脚本")
        return
    
    # 创建工具
    agent_demo.create_tools()
    
    # 测试单个工具
    agent_demo.test_individual_tools()
    
    # 创建代理
    agent_demo.create_agent()
    
    print("\n🎯 第一部分：基础代理演示")
    print("=" * 40)
    
    # 基础查询
    basic_queries = [
        "现在几点了？",
        "计算 15 + 27",
        "北京今天天气怎么样？",
        "翻译 'hello world'",
        "搜索 Python 编程"
    ]
    
    for query in basic_queries:
        agent_demo.run_agent(query)
    
    # 复杂任务演示
    agent_demo.complex_task_demo()
    
    # 错误处理演示
    agent_demo.error_handling_demo()
    
    # 对话式演示
    agent_demo.conversational_demo()
    
    print("\n🎉 代理系统演示完成！")
    print("\n📚 学习要点：")
    print("- 代理可以自动选择和使用工具")
    print("- 自定义工具扩展代理能力")
    print("- 代理具有推理和规划能力")
    print("- 内存让代理具有对话上下文")
    print("- 错误处理确保代理的鲁棒性")
    
    # 清理临时文件
    temp_files = ['weather_report.txt', 'calculation.txt']
    for file in temp_files:
        try:
            if os.path.exists(file):
                os.remove(file)
                print(f"🗑️ 清理临时文件: {file}")
        except:
            pass


if __name__ == "__main__":
    main()