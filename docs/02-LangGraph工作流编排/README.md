# LangGraph工作流编排教程

## 📚 教程概述

LangGraph是LangChain生态系统中专门用于构建有状态、多参与者应用程序的库。它扩展了LangChain表达式语言，具有协调多个链（或参与者）在多个计算步骤中循环的能力。

## 🎯 学习目标

通过本教程，你将学会：

1. **LangGraph基础概念**
   - 图结构和节点
   - 状态管理
   - 边和条件路由

2. **工作流设计**
   - 简单线性工作流
   - 条件分支工作流
   - 循环和迭代工作流

3. **高级功能**
   - 人工干预节点
   - 并行执行
   - 错误处理和重试

4. **实际应用**
   - 多步骤推理系统
   - 协作代理网络
   - 复杂决策流程

## 📖 教程目录

### 基础教程
1. [LangGraph入门](./01-LangGraph入门.md) - 基本概念和简单示例
2. [图结构设计](./02-图结构设计.md) - 节点、边和状态管理
3. [条件路由](./03-条件路由.md) - 动态路径选择
4. [状态管理](./04-状态管理.md) - 复杂状态处理

### 进阶教程
5. [并行执行](./05-并行执行.md) - 并发处理和同步
6. [人工干预](./06-人工干预.md) - 人机协作工作流
7. [错误处理](./07-错误处理.md) - 异常处理和恢复
8. [性能优化](./08-性能优化.md) - 工作流优化技巧

### 实战项目
9. [多代理协作](./09-多代理协作.md) - 构建代理团队
10. [复杂决策系统](./10-复杂决策系统.md) - 企业级决策流程

## 🚀 快速开始

### 环境准备

```bash
# 安装依赖
pip install langgraph langchain-openai

# 设置环境变量
export OPENAI_API_KEY="your-api-key"
```

### 第一个LangGraph应用

```python
from langgraph.graph import Graph
from langchain_openai import ChatOpenAI

# 创建简单的工作流
def create_simple_workflow():
    llm = ChatOpenAI()
    
    def analyze_step(state):
        response = llm.invoke(f"分析这个问题: {state['question']}")
        return {"analysis": response.content}
    
    def solve_step(state):
        response = llm.invoke(f"基于分析 '{state['analysis']}' 解决问题: {state['question']}")
        return {"solution": response.content}
    
    # 构建图
    workflow = Graph()
    workflow.add_node("analyze", analyze_step)
    workflow.add_node("solve", solve_step)
    workflow.add_edge("analyze", "solve")
    workflow.set_entry_point("analyze")
    workflow.set_finish_point("solve")
    
    return workflow.compile()

# 运行工作流
app = create_simple_workflow()
result = app.invoke({"question": "如何提高团队协作效率？"})
print(result["solution"])
```

## 📁 项目结构

```
02-LangGraph工作流编排/
├── README.md                    # 本文件
├── requirements.txt             # 依赖包列表
├── 01-LangGraph入门.md         # 基础教程
├── 02-图结构设计.md            # 图结构教程
├── 03-条件路由.md              # 条件路由教程
├── 04-状态管理.md              # 状态管理教程
├── 05-并行执行.md              # 并行执行教程
├── 06-人工干预.md              # 人工干预教程
├── 07-错误处理.md              # 错误处理教程
├── 08-性能优化.md              # 性能优化教程
├── 09-多代理协作.md            # 多代理协作教程
├── 10-复杂决策系统.md          # 复杂决策系统教程
└── demos/                       # 演示代码
    ├── basic_workflow_demo.py   # 基础工作流演示
    ├── conditional_demo.py      # 条件路由演示
    ├── parallel_demo.py         # 并行执行演示
    ├── human_in_loop_demo.py    # 人工干预演示
    ├── multi_agent_demo.py      # 多代理演示
    └── decision_system_demo.py  # 决策系统演示
```

## 🔧 核心概念

### 图（Graph）
- **节点（Node）**: 执行特定任务的函数
- **边（Edge）**: 连接节点的路径
- **状态（State）**: 在节点间传递的数据

### 工作流类型
- **线性工作流**: 顺序执行的简单流程
- **分支工作流**: 基于条件选择不同路径
- **循环工作流**: 重复执行直到满足条件
- **并行工作流**: 同时执行多个分支

### 高级特性
- **检查点**: 保存和恢复工作流状态
- **人工干预**: 在关键点暂停等待人工输入
- **错误恢复**: 自动处理异常和重试
- **动态路由**: 运行时决定执行路径

## 📚 学习路径建议

### 初学者（1-2周）
1. 完成基础教程1-4
2. 运行所有基础演示代码
3. 尝试修改示例创建自己的简单工作流

### 进阶学习（2-3周）
1. 学习进阶教程5-8
2. 实践并行执行和人工干预
3. 构建包含错误处理的复杂工作流

### 高级应用（3-4周）
1. 完成实战项目9-10
2. 设计多代理协作系统
3. 开发企业级决策流程

## 🎯 实践建议

1. **从简单开始**: 先掌握基本的线性工作流
2. **逐步复杂化**: 逐渐添加条件、循环和并行
3. **注重状态设计**: 合理设计状态结构是关键
4. **测试驱动**: 为每个节点编写测试用例
5. **可视化调试**: 使用图可视化工具理解流程

## 🔗 相关资源

- [LangGraph官方文档](https://langchain-ai.github.io/langgraph/)
- [LangChain基础教程](../01-LangChain基础教程/)
- [LangServe部署教程](../03-LangServe部署服务/)
- [示例代码仓库](./demos/)

---

**下一步**: 开始学习 [LangGraph入门](./01-LangGraph入门.md)