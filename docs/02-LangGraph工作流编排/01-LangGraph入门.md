# LangGraph入门

## 📚 学习目标

通过本章学习，你将掌握：

1. LangGraph的核心概念和架构
2. 基本图结构的创建和使用
3. 节点和边的定义方法
4. 简单工作流的构建
5. 状态在节点间的传递机制

## 🔍 什么是LangGraph？

LangGraph是一个用于构建有状态、多参与者应用程序的库，它扩展了LangChain表达式语言（LCEL），具有以下特点：

### 核心特性
- **有状态性**: 在多个步骤间维护状态
- **循环支持**: 支持循环和迭代逻辑
- **条件路由**: 基于状态动态选择执行路径
- **并行执行**: 支持并发处理多个分支
- **人工干预**: 在关键点暂停等待人工输入

### 与传统链的区别

| 特性 | LangChain链 | LangGraph |
|------|-------------|----------|
| 执行模式 | 线性顺序 | 图状结构 |
| 状态管理 | 有限 | 完整支持 |
| 循环支持 | 不支持 | 原生支持 |
| 条件分支 | 有限 | 灵活支持 |
| 并行执行 | 有限 | 完整支持 |

## 🏗️ 基础概念

### 1. 图（Graph）
图是LangGraph的核心数据结构，由节点和边组成：

```python
from langgraph.graph import Graph

# 创建图实例
graph = Graph()
```

### 2. 节点（Node）
节点是执行特定任务的函数，接收状态并返回更新后的状态：

```python
def my_node(state):
    """节点函数示例"""
    # 处理状态
    result = process_data(state['input'])
    # 返回状态更新
    return {"output": result}

# 添加节点到图
graph.add_node("process", my_node)
```

### 3. 边（Edge）
边定义节点间的连接关系：

```python
# 添加边
graph.add_edge("node1", "node2")  # 从node1到node2
```

### 4. 状态（State）
状态是在节点间传递的数据字典：

```python
# 初始状态
initial_state = {
    "input": "用户输入",
    "step_count": 0,
    "results": []
}
```

## 🚀 第一个LangGraph应用

让我们创建一个简单的文本处理工作流：

```python
from langgraph.graph import Graph
from langchain_openai import ChatOpenAI
import os

# 设置API密钥
os.environ["OPENAI_API_KEY"] = "your-api-key"

def create_text_processor():
    """创建文本处理工作流"""
    llm = ChatOpenAI(model="gpt-3.5-turbo", temperature=0)
    
    def analyze_text(state):
        """分析文本内容"""
        text = state["text"]
        prompt = f"分析以下文本的主题和情感：\n{text}"
        response = llm.invoke(prompt)
        
        return {
            "analysis": response.content,
            "step": "analysis_complete"
        }
    
    def summarize_text(state):
        """总结文本内容"""
        text = state["text"]
        analysis = state["analysis"]
        
        prompt = f"基于分析结果：{analysis}\n\n为以下文本生成简洁摘要：\n{text}"
        response = llm.invoke(prompt)
        
        return {
            "summary": response.content,
            "step": "summary_complete"
        }
    
    def generate_keywords(state):
        """生成关键词"""
        text = state["text"]
        analysis = state["analysis"]
        
        prompt = f"基于文本分析：{analysis}\n\n为以下文本提取5个关键词：\n{text}"
        response = llm.invoke(prompt)
        
        return {
            "keywords": response.content,
            "step": "keywords_complete"
        }
    
    # 构建图
    workflow = Graph()
    
    # 添加节点
    workflow.add_node("analyze", analyze_text)
    workflow.add_node("summarize", summarize_text)
    workflow.add_node("keywords", generate_keywords)
    
    # 添加边
    workflow.add_edge("analyze", "summarize")
    workflow.add_edge("analyze", "keywords")
    
    # 设置入口和出口
    workflow.set_entry_point("analyze")
    workflow.set_finish_point(["summarize", "keywords"])
    
    return workflow.compile()

# 使用示例
def main():
    # 创建工作流
    app = create_text_processor()
    
    # 准备输入
    input_text = """
    人工智能技术正在快速发展，特别是大语言模型的出现，
    为自然语言处理带来了革命性的变化。这些模型不仅能够
    理解和生成人类语言，还能够执行复杂的推理任务。
    然而，我们也需要关注AI技术的伦理问题和潜在风险。
    """
    
    # 执行工作流
    result = app.invoke({"text": input_text})
    
    # 输出结果
    print("=== 文本分析结果 ===")
    print(f"原文：{input_text.strip()}")
    print(f"\n分析：{result['analysis']}")
    print(f"\n摘要：{result['summary']}")
    print(f"\n关键词：{result['keywords']}")

if __name__ == "__main__":
    main()
```

## 🔄 带条件的工作流

让我们创建一个更复杂的示例，包含条件分支：

```python
from langgraph.graph import Graph
from langchain_openai import ChatOpenAI

def create_conditional_workflow():
    """创建带条件的工作流"""
    llm = ChatOpenAI(model="gpt-3.5-turbo", temperature=0)
    
    def classify_intent(state):
        """分类用户意图"""
        user_input = state["user_input"]
        
        prompt = f"""
        分析用户输入的意图，返回以下类别之一：
        - question: 用户提出问题
        - request: 用户请求帮助
        - complaint: 用户投诉
        - compliment: 用户表扬
        
        用户输入：{user_input}
        
        只返回类别名称，不要其他内容。
        """
        
        response = llm.invoke(prompt)
        intent = response.content.strip().lower()
        
        return {
            "intent": intent,
            "step": "intent_classified"
        }
    
    def handle_question(state):
        """处理问题"""
        user_input = state["user_input"]
        
        prompt = f"用户问题：{user_input}\n\n请提供详细的回答。"
        response = llm.invoke(prompt)
        
        return {
            "response": f"回答：{response.content}",
            "step": "question_handled"
        }
    
    def handle_request(state):
        """处理请求"""
        user_input = state["user_input"]
        
        prompt = f"用户请求：{user_input}\n\n请提供具体的帮助方案。"
        response = llm.invoke(prompt)
        
        return {
            "response": f"帮助方案：{response.content}",
            "step": "request_handled"
        }
    
    def handle_complaint(state):
        """处理投诉"""
        user_input = state["user_input"]
        
        prompt = f"用户投诉：{user_input}\n\n请提供专业的回应和解决方案。"
        response = llm.invoke(prompt)
        
        return {
            "response": f"投诉处理：{response.content}",
            "step": "complaint_handled"
        }
    
    def handle_compliment(state):
        """处理表扬"""
        return {
            "response": "感谢您的表扬！我们会继续努力提供更好的服务。",
            "step": "compliment_handled"
        }
    
    def route_by_intent(state):
        """根据意图路由"""
        intent = state["intent"]
        
        if intent == "question":
            return "handle_question"
        elif intent == "request":
            return "handle_request"
        elif intent == "complaint":
            return "handle_complaint"
        elif intent == "compliment":
            return "handle_compliment"
        else:
            return "handle_question"  # 默认处理为问题
    
    # 构建图
    workflow = Graph()
    
    # 添加节点
    workflow.add_node("classify", classify_intent)
    workflow.add_node("handle_question", handle_question)
    workflow.add_node("handle_request", handle_request)
    workflow.add_node("handle_complaint", handle_complaint)
    workflow.add_node("handle_compliment", handle_compliment)
    
    # 添加条件边
    workflow.add_conditional_edges(
        "classify",
        route_by_intent,
        {
            "handle_question": "handle_question",
            "handle_request": "handle_request",
            "handle_complaint": "handle_complaint",
            "handle_compliment": "handle_compliment"
        }
    )
    
    # 设置入口点
    workflow.set_entry_point("classify")
    
    # 设置结束点
    workflow.set_finish_point(["handle_question", "handle_request", 
                              "handle_complaint", "handle_compliment"])
    
    return workflow.compile()

# 测试条件工作流
def test_conditional_workflow():
    app = create_conditional_workflow()
    
    test_inputs = [
        "如何学习Python编程？",
        "请帮我解决登录问题",
        "你们的服务太慢了，我很不满意",
        "你们的客服态度很好，谢谢！"
    ]
    
    for user_input in test_inputs:
        print(f"\n用户输入：{user_input}")
        result = app.invoke({"user_input": user_input})
        print(f"意图分类：{result['intent']}")
        print(f"系统回应：{result['response']}")
        print("-" * 50)

if __name__ == "__main__":
    test_conditional_workflow()
```

## 🔧 状态管理详解

### 状态更新机制

LangGraph中的状态更新遵循以下规则：

```python
def node_function(state):
    """节点函数的状态处理"""
    # 1. 读取当前状态
    current_value = state.get("key", "default")
    
    # 2. 处理逻辑
    new_value = process(current_value)
    
    # 3. 返回状态更新（会与现有状态合并）
    return {
        "key": new_value,
        "new_key": "new_value"
    }
```

### 状态类型定义

```python
from typing import TypedDict, List

class WorkflowState(TypedDict):
    """定义工作流状态结构"""
    input_text: str
    processed_text: str
    analysis_results: List[str]
    step_count: int
    is_complete: bool

# 使用类型化状态
def typed_node(state: WorkflowState) -> WorkflowState:
    return {
        "processed_text": state["input_text"].upper(),
        "step_count": state["step_count"] + 1
    }
```

## 📊 工作流可视化

```python
def visualize_workflow(workflow):
    """可视化工作流结构"""
    try:
        # 生成Mermaid图表
        mermaid_code = workflow.get_graph().draw_mermaid()
        print("工作流图表（Mermaid格式）：")
        print(mermaid_code)
        
        # 如果安装了graphviz，也可以生成PNG
        # workflow.get_graph().draw_png("workflow.png")
        
    except Exception as e:
        print(f"可视化失败：{e}")
        print("请安装graphviz: pip install graphviz")
```

## 🧪 调试和测试

### 单步调试

```python
def debug_workflow():
    """调试工作流执行"""
    app = create_text_processor()
    
    # 启用调试模式
    config = {"debug": True}
    
    # 逐步执行
    state = {"text": "测试文本"}
    
    for step in app.stream(state, config=config):
        print(f"步骤：{step}")
        print(f"当前状态：{state}")
        print("-" * 30)
```

### 单元测试

```python
import unittest

class TestWorkflow(unittest.TestCase):
    """工作流单元测试"""
    
    def setUp(self):
        self.app = create_text_processor()
    
    def test_basic_flow(self):
        """测试基本流程"""
        result = self.app.invoke({"text": "测试文本"})
        
        self.assertIn("analysis", result)
        self.assertIn("summary", result)
        self.assertIn("keywords", result)
    
    def test_empty_input(self):
        """测试空输入"""
        with self.assertRaises(Exception):
            self.app.invoke({"text": ""})

if __name__ == "__main__":
    unittest.main()
```

## 📝 实践练习

### 练习1：简单计算器工作流

创建一个计算器工作流，包含以下节点：
1. 解析输入表达式
2. 验证表达式有效性
3. 执行计算
4. 格式化输出

### 练习2：文档处理流水线

设计一个文档处理工作流：
1. 上传文档
2. 提取文本
3. 分析内容
4. 生成摘要
5. 提取关键信息

### 练习3：客户服务机器人

构建一个客户服务机器人：
1. 意图识别
2. 实体提取
3. 知识库查询
4. 回复生成
5. 满意度收集

## ✅ 检查清单

完成本章学习后，你应该能够：

- [ ] 理解LangGraph的核心概念
- [ ] 创建基本的图结构
- [ ] 定义节点函数
- [ ] 添加边和条件边
- [ ] 管理工作流状态
- [ ] 设置入口和出口点
- [ ] 编译和运行工作流
- [ ] 调试工作流问题
- [ ] 编写工作流测试

## 🔗 下一步

恭喜完成LangGraph入门！接下来学习：

- [图结构设计](./02-图结构设计.md) - 深入了解复杂图结构
- [条件路由](./03-条件路由.md) - 掌握动态路径选择
- [状态管理](./04-状态管理.md) - 高级状态处理技巧

---

**提示**: 在继续学习之前，建议完成上述实践练习，确保掌握基础概念。