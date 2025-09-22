#!/usr/bin/env python3
"""
LangChain 工具集成演示

展示如何创建、使用和集成各种工具到LangChain应用中
"""

import os
import json
import requests
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from langchain.llms import OpenAI
from langchain.chat_models import ChatOpenAI
from langchain.agents import Tool, AgentType, initialize_agent, load_tools
from langchain.tools import BaseTool, DuckDuckGoSearchRun
from langchain.tools.file_management import (
    ReadFileTool,
    WriteFileTool,
    ListDirectoryTool
)
from langchain.utilities import WikipediaAPIWrapper
from langchain.schema import BaseOutputParser
from pydantic import BaseModel, Field
import tempfile
import shutil


class WeatherInfo(BaseModel):
    """
    天气信息模型
    
    用于结构化天气数据
    """
    city: str = Field(description="城市名称")
    temperature: float = Field(description="温度（摄氏度）")
    humidity: int = Field(description="湿度百分比")
    description: str = Field(description="天气描述")
    wind_speed: float = Field(description="风速（km/h）")


class DatabaseQueryTool(BaseTool):
    """
    数据库查询工具
    
    提供SQLite数据库查询功能
    """
    name = "database_query"
    description = "查询SQLite数据库中的数据。输入SQL查询语句，返回查询结果。"
    
    def __init__(self, db_path: str):
        super().__init__()
        self.db_path = db_path
        self._setup_database()
    
    def _setup_database(self):
        """
        设置示例数据库
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 创建示例表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS employees (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                department TEXT NOT NULL,
                salary INTEGER NOT NULL,
                hire_date TEXT NOT NULL
            )
        ''')
        
        # 插入示例数据
        sample_data = [
            (1, '张三', '技术部', 80000, '2022-01-15'),
            (2, '李四', '销售部', 65000, '2021-06-20'),
            (3, '王五', '技术部', 90000, '2020-03-10'),
            (4, '赵六', '人事部', 55000, '2023-02-01'),
            (5, '钱七', '财务部', 70000, '2021-11-30')
        ]
        
        cursor.executemany(
            'INSERT OR REPLACE INTO employees VALUES (?, ?, ?, ?, ?)',
            sample_data
        )
        
        conn.commit()
        conn.close()
    
    def _run(self, query: str) -> str:
        """
        执行数据库查询
        
        Args:
            query: SQL查询语句
            
        Returns:
            str: 查询结果
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute(query)
            results = cursor.fetchall()
            
            # 获取列名
            column_names = [description[0] for description in cursor.description]
            
            conn.close()
            
            if not results:
                return "查询无结果"
            
            # 格式化结果
            formatted_results = []
            formatted_results.append(" | ".join(column_names))
            formatted_results.append("-" * 50)
            
            for row in results:
                formatted_results.append(" | ".join(str(cell) for cell in row))
            
            return "\n".join(formatted_results)
            
        except Exception as e:
            return f"数据库查询错误: {str(e)}"
    
    async def _arun(self, query: str) -> str:
        """
        异步执行（暂时使用同步实现）
        """
        return self._run(query)


class WeatherTool(BaseTool):
    """
    天气查询工具
    
    模拟天气API查询功能
    """
    name = "weather_query"
    description = "查询指定城市的当前天气信息。输入城市名称，返回天气详情。"
    
    def _run(self, city: str) -> str:
        """
        查询天气信息
        
        Args:
            city: 城市名称
            
        Returns:
            str: 天气信息
        """
        # 模拟天气数据
        weather_data = {
            "北京": WeatherInfo(
                city="北京",
                temperature=22.5,
                humidity=65,
                description="多云",
                wind_speed=12.3
            ),
            "上海": WeatherInfo(
                city="上海",
                temperature=26.8,
                humidity=78,
                description="小雨",
                wind_speed=8.7
            ),
            "广州": WeatherInfo(
                city="广州",
                temperature=29.2,
                humidity=82,
                description="晴天",
                wind_speed=6.5
            ),
            "深圳": WeatherInfo(
                city="深圳",
                temperature=28.5,
                humidity=75,
                description="阴天",
                wind_speed=9.2
            )
        }
        
        if city in weather_data:
            weather = weather_data[city]
            return f"""
城市: {weather.city}
温度: {weather.temperature}°C
湿度: {weather.humidity}%
天气: {weather.description}
风速: {weather.wind_speed} km/h
            """.strip()
        else:
            return f"抱歉，暂时无法获取{city}的天气信息。支持的城市：北京、上海、广州、深圳"
    
    async def _arun(self, city: str) -> str:
        """
        异步执行（暂时使用同步实现）
        """
        return self._run(city)


class CalculatorTool(BaseTool):
    """
    计算器工具
    
    提供基础数学计算功能
    """
    name = "calculator"
    description = "执行数学计算。输入数学表达式，返回计算结果。支持+、-、*、/、**、()等运算符。"
    
    def _run(self, expression: str) -> str:
        """
        执行数学计算
        
        Args:
            expression: 数学表达式
            
        Returns:
            str: 计算结果
        """
        try:
            # 安全的数学表达式求值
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
    
    async def _arun(self, expression: str) -> str:
        """
        异步执行（暂时使用同步实现）
        """
        return self._run(expression)


class TextAnalysisTool(BaseTool):
    """
    文本分析工具
    
    提供文本统计和分析功能
    """
    name = "text_analysis"
    description = "分析文本内容，包括字数统计、词频分析等。输入要分析的文本。"
    
    def _run(self, text: str) -> str:
        """
        分析文本
        
        Args:
            text: 要分析的文本
            
        Returns:
            str: 分析结果
        """
        try:
            # 基础统计
            char_count = len(text)
            word_count = len(text.split())
            line_count = len(text.split('\n'))
            
            # 词频统计（简单版本）
            words = text.lower().split()
            word_freq = {}
            for word in words:
                # 简单清理标点符号
                clean_word = ''.join(c for c in word if c.isalnum())
                if clean_word:
                    word_freq[clean_word] = word_freq.get(clean_word, 0) + 1
            
            # 获取最常见的5个词
            top_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)[:5]
            
            result = f"""
文本分析结果:
- 字符数: {char_count}
- 单词数: {word_count}
- 行数: {line_count}
- 平均每行字符数: {char_count/line_count:.1f}
- 平均单词长度: {char_count/word_count:.1f}

高频词汇 (前5个):
            """.strip()
            
            for word, freq in top_words:
                result += f"\n- {word}: {freq}次"
            
            return result
            
        except Exception as e:
            return f"文本分析错误: {str(e)}"
    
    async def _arun(self, text: str) -> str:
        """
        异步执行（暂时使用同步实现）
        """
        return self._run(text)


class MockAPITool(BaseTool):
    """
    模拟API工具
    
    模拟外部API调用
    """
    name = "mock_api"
    description = "调用模拟API获取数据。支持的端点：news（新闻）、quotes（名言）、jokes（笑话）。"
    
    def _run(self, endpoint: str) -> str:
        """
        调用模拟API
        
        Args:
            endpoint: API端点
            
        Returns:
            str: API响应
        """
        mock_data = {
            "news": [
                "人工智能技术在医疗领域取得重大突破",
                "新型量子计算机成功实现商业化应用",
                "绿色能源技术推动可持续发展进程"
            ],
            "quotes": [
                "成功是1%的灵感加上99%的汗水。 - 爱迪生",
                "学而时习之，不亦说乎。 - 孔子",
                "知识就是力量。 - 培根"
            ],
            "jokes": [
                "为什么程序员喜欢黑暗？因为光会产生bug！",
                "有10种人：懂二进制的和不懂二进制的。",
                "程序员的三大美德：懒惰、急躁和傲慢。"
            ]
        }
        
        if endpoint in mock_data:
            import random
            return random.choice(mock_data[endpoint])
        else:
            return f"不支持的端点: {endpoint}。支持的端点: {', '.join(mock_data.keys())}"
    
    async def _arun(self, endpoint: str) -> str:
        """
        异步执行（暂时使用同步实现）
        """
        return self._run(endpoint)


class ToolsDemo:
    """
    工具集成演示类
    
    提供各种工具的创建、使用和集成示例
    """
    
    def __init__(self):
        """
        初始化工具演示
        """
        self.llm = None
        self.chat_model = None
        self.temp_dir = None
        self.db_path = None
    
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
            
            # 初始化模型
            self.llm = OpenAI(temperature=0.7)
            self.chat_model = ChatOpenAI(model_name="gpt-3.5-turbo", temperature=0.3)
            
            # 创建临时目录
            self.temp_dir = tempfile.mkdtemp()
            self.db_path = os.path.join(self.temp_dir, "demo.db")
            
            print("✅ 环境设置完成")
            print(f"📁 临时目录: {self.temp_dir}")
            return True
            
        except Exception as e:
            print(f"❌ 环境设置失败: {str(e)}")
            return False
    
    def cleanup(self):
        """
        清理临时资源
        """
        if self.temp_dir and os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)
            print(f"🧹 已清理临时目录: {self.temp_dir}")
    
    def basic_tools_demo(self):
        """
        基础工具演示
        
        展示自定义工具的创建和使用
        """
        print("\n🔧 基础工具演示")
        print("=" * 40)
        
        try:
            # 创建自定义工具
            calculator = CalculatorTool()
            weather = WeatherTool()
            text_analyzer = TextAnalysisTool()
            
            # 测试计算器工具
            print("\n🧮 计算器工具测试:")
            calc_tests = [
                "2 + 3 * 4",
                "sqrt(16) + pi",
                "sin(pi/2)",
                "2**10"
            ]
            
            for expr in calc_tests:
                result = calculator._run(expr)
                print(f"  {expr} = {result}")
            
            # 测试天气工具
            print("\n🌤️ 天气工具测试:")
            cities = ["北京", "上海", "杭州"]
            
            for city in cities:
                result = weather._run(city)
                print(f"\n{city}天气:")
                print(result)
            
            # 测试文本分析工具
            print("\n📝 文本分析工具测试:")
            sample_text = """
            人工智能是计算机科学的一个分支，它企图了解智能的实质，
            并生产出一种新的能以人类智能相似的方式做出反应的智能机器。
            该领域的研究包括机器人、语言识别、图像识别、自然语言处理和专家系统等。
            """
            
            result = text_analyzer._run(sample_text)
            print(result)
            
        except Exception as e:
            print(f"❌ 基础工具演示失败: {str(e)}")
    
    def builtin_tools_demo(self):
        """
        内置工具演示
        
        展示LangChain内置工具的使用
        """
        print("\n🛠️ 内置工具演示")
        print("=" * 40)
        
        try:
            # 文件操作工具
            print("\n📁 文件操作工具:")
            
            # 创建测试文件
            test_file = os.path.join(self.temp_dir, "test.txt")
            with open(test_file, 'w', encoding='utf-8') as f:
                f.write("这是一个测试文件\n包含多行内容\n用于演示文件操作工具")
            
            # 文件读取工具
            read_tool = ReadFileTool()
            content = read_tool._run(test_file)
            print(f"文件内容:\n{content}")
            
            # 目录列表工具
            list_tool = ListDirectoryTool()
            dir_content = list_tool._run(self.temp_dir)
            print(f"\n目录内容:\n{dir_content}")
            
            # 文件写入工具
            write_tool = WriteFileTool()
            new_file = os.path.join(self.temp_dir, "new_file.txt")
            write_result = write_tool._run({
                "file_path": new_file,
                "text": "这是通过WriteFileTool创建的新文件"
            })
            print(f"\n写入结果: {write_result}")
            
            # 搜索工具（如果可用）
            print("\n🔍 搜索工具:")
            try:
                search = DuckDuckGoSearchRun()
                search_result = search.run("LangChain 教程")
                print(f"搜索结果: {search_result[:200]}...")
            except Exception as e:
                print(f"搜索工具不可用: {str(e)}")
            
            # Wikipedia工具
            print("\n📚 Wikipedia工具:")
            try:
                wikipedia = WikipediaAPIWrapper()
                wiki_result = wikipedia.run("人工智能")
                print(f"Wikipedia结果: {wiki_result[:200]}...")
            except Exception as e:
                print(f"Wikipedia工具不可用: {str(e)}")
                
        except Exception as e:
            print(f"❌ 内置工具演示失败: {str(e)}")
    
    def database_tool_demo(self):
        """
        数据库工具演示
        
        展示数据库查询工具的使用
        """
        print("\n🗄️ 数据库工具演示")
        print("=" * 40)
        
        try:
            # 创建数据库工具
            db_tool = DatabaseQueryTool(self.db_path)
            
            # 测试查询
            queries = [
                "SELECT * FROM employees",
                "SELECT name, department, salary FROM employees WHERE salary > 70000",
                "SELECT department, COUNT(*) as count, AVG(salary) as avg_salary FROM employees GROUP BY department",
                "SELECT * FROM employees WHERE department = '技术部' ORDER BY salary DESC"
            ]
            
            for i, query in enumerate(queries, 1):
                print(f"\n--- 查询 {i} ---")
                print(f"SQL: {query}")
                result = db_tool._run(query)
                print(f"结果:\n{result}")
                print("-" * 50)
                
        except Exception as e:
            print(f"❌ 数据库工具演示失败: {str(e)}")
    
    def agent_with_tools_demo(self):
        """
        代理工具集成演示
        
        展示如何将工具集成到代理中
        """
        print("\n🤖 代理工具集成演示")
        print("=" * 40)
        
        try:
            # 创建工具列表
            tools = [
                CalculatorTool(),
                WeatherTool(),
                TextAnalysisTool(),
                DatabaseQueryTool(self.db_path),
                MockAPITool()
            ]
            
            # 创建代理
            agent = initialize_agent(
                tools=tools,
                llm=self.llm,
                agent=AgentType.ZERO_SHOT_REACT_DESCRIPTION,
                verbose=True,
                max_iterations=3
            )
            
            # 测试任务
            tasks = [
                "计算 15 * 8 + sqrt(144) 的结果",
                "查询北京的天气情况",
                "分析这段文本：'LangChain是一个强大的框架，用于构建基于语言模型的应用程序。它提供了丰富的工具和组件。'",
                "查询技术部门员工的平均工资",
                "获取一条新闻"
            ]
            
            for i, task in enumerate(tasks, 1):
                print(f"\n--- 任务 {i} ---")
                print(f"任务: {task}")
                
                try:
                    result = agent.run(task)
                    print(f"结果: {result}")
                except Exception as e:
                    print(f"任务执行失败: {str(e)}")
                
                print("-" * 60)
                
        except Exception as e:
            print(f"❌ 代理工具集成演示失败: {str(e)}")
    
    def tool_chain_demo(self):
        """
        工具链演示
        
        展示如何组合多个工具完成复杂任务
        """
        print("\n🔗 工具链演示")
        print("=" * 40)
        
        try:
            # 创建工具
            calculator = CalculatorTool()
            weather = WeatherTool()
            text_analyzer = TextAnalysisTool()
            db_tool = DatabaseQueryTool(self.db_path)
            
            # 复杂任务：分析员工数据并生成报告
            print("\n📊 复杂任务：员工数据分析报告")
            
            # 步骤1：查询所有员工数据
            print("\n步骤1：查询员工数据")
            all_employees = db_tool._run("SELECT * FROM employees")
            print(all_employees)
            
            # 步骤2：计算统计数据
            print("\n步骤2：计算统计数据")
            stats_query = "SELECT COUNT(*) as total, AVG(salary) as avg_salary, MIN(salary) as min_salary, MAX(salary) as max_salary FROM employees"
            stats = db_tool._run(stats_query)
            print(stats)
            
            # 步骤3：部门分析
            print("\n步骤3：部门分析")
            dept_query = "SELECT department, COUNT(*) as count, AVG(salary) as avg_salary FROM employees GROUP BY department ORDER BY avg_salary DESC"
            dept_stats = db_tool._run(dept_query)
            print(dept_stats)
            
            # 步骤4：生成分析报告文本
            report_text = f"""
员工数据分析报告

基础统计：
{stats}

部门统计：
{dept_stats}

报告生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
            """
            
            # 步骤5：分析报告文本
            print("\n步骤5：分析报告文本")
            text_analysis = text_analyzer._run(report_text)
            print(text_analysis)
            
            # 步骤6：保存报告
            report_file = os.path.join(self.temp_dir, "employee_report.txt")
            with open(report_file, 'w', encoding='utf-8') as f:
                f.write(report_text)
                f.write("\n\n文本分析结果：\n")
                f.write(text_analysis)
            
            print(f"\n✅ 报告已保存到: {report_file}")
            
        except Exception as e:
            print(f"❌ 工具链演示失败: {str(e)}")
    
    def custom_tool_integration_demo(self):
        """
        自定义工具集成演示
        
        展示如何创建和集成更复杂的自定义工具
        """
        print("\n🛠️ 自定义工具集成演示")
        print("=" * 40)
        
        try:
            class DataProcessingTool(BaseTool):
                """
                数据处理工具
                
                提供数据清洗和转换功能
                """
                name = "data_processing"
                description = "处理和转换数据。支持的操作：clean（清洗）、transform（转换）、aggregate（聚合）。"
                
                def _run(self, operation: str, data: str = None) -> str:
                    """
                    处理数据
                    
                    Args:
                        operation: 操作类型
                        data: 数据（可选）
                        
                    Returns:
                        str: 处理结果
                    """
                    if operation == "clean":
                        # 模拟数据清洗
                        sample_data = "张三,25,技术部;李四,,销售部;王五,30,;赵六,28,人事部"
                        cleaned = []
                        for record in sample_data.split(";"):
                            parts = record.split(",")
                            if len(parts) == 3 and all(part.strip() for part in parts):
                                cleaned.append(record)
                        return f"清洗后数据: {';'.join(cleaned)}"
                    
                    elif operation == "transform":
                        # 模拟数据转换
                        return "数据已转换为JSON格式: [{'name': '张三', 'age': 25, 'dept': '技术部'}]"
                    
                    elif operation == "aggregate":
                        # 模拟数据聚合
                        return "聚合结果: 平均年龄27.7岁，技术部2人，销售部1人，人事部1人"
                    
                    else:
                        return f"不支持的操作: {operation}"
                
                async def _arun(self, operation: str, data: str = None) -> str:
                    return self._run(operation, data)
            
            # 创建自定义工具
            data_processor = DataProcessingTool()
            
            # 测试自定义工具
            operations = ["clean", "transform", "aggregate"]
            
            for op in operations:
                print(f"\n🔄 执行操作: {op}")
                result = data_processor._run(op)
                print(f"结果: {result}")
            
            # 集成到代理中
            print("\n🤖 集成到代理中:")
            tools = [
                CalculatorTool(),
                data_processor,
                TextAnalysisTool()
            ]
            
            agent = initialize_agent(
                tools=tools,
                llm=self.llm,
                agent=AgentType.ZERO_SHOT_REACT_DESCRIPTION,
                verbose=True
            )
            
            # 测试复合任务
            complex_task = "首先清洗数据，然后分析清洗后的数据文本特征"
            print(f"\n复合任务: {complex_task}")
            
            try:
                result = agent.run(complex_task)
                print(f"任务完成: {result}")
            except Exception as e:
                print(f"任务执行失败: {str(e)}")
                
        except Exception as e:
            print(f"❌ 自定义工具集成演示失败: {str(e)}")


def main():
    """
    主函数
    
    运行工具集成演示
    """
    print("🔧 LangChain 工具集成演示")
    print("=" * 60)
    
    # 创建工具演示实例
    tools_demo = ToolsDemo()
    
    try:
        # 设置环境
        if not tools_demo.setup_environment():
            print("\n💡 提示：")
            print("1. 设置环境变量: export OPENAI_API_KEY='your-key'")
            print("2. 重新运行此脚本")
            return
        
        # 运行各种工具演示
        tools_demo.basic_tools_demo()
        tools_demo.builtin_tools_demo()
        tools_demo.database_tool_demo()
        tools_demo.agent_with_tools_demo()
        tools_demo.tool_chain_demo()
        tools_demo.custom_tool_integration_demo()
        
        print("\n🎉 工具集成演示完成！")
        print("\n📚 学习要点：")
        print("- 自定义工具需要继承BaseTool类")
        print("- 工具可以集成到代理中实现智能调用")
        print("- 多个工具可以组合完成复杂任务")
        print("- 内置工具提供了常用功能")
        print("- 工具链可以实现数据处理流水线")
        print("- 合理的工具设计能提高应用效率")
        
    finally:
        # 清理资源
        tools_demo.cleanup()


if __name__ == "__main__":
    main()