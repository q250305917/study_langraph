#!/usr/bin/env python3
"""
LangGraph工作流编排演示代码包

本包包含了LangGraph工作流编排教程的所有演示代码，涵盖：
- 基础工作流演示
- 条件路由演示
- 并行执行演示
- 人工干预演示
- 多代理协作演示
- 决策系统演示

作者: LangChain学习教程
创建时间: 2024年1月
"""

__version__ = "1.0.0"
__author__ = "LangChain Tutorial Team"

# 导入所有演示模块
from . import basic_workflow_demo
from . import conditional_demo
from . import parallel_demo
from . import human_in_loop_demo
from . import multi_agent_demo
from . import decision_system_demo

__all__ = [
    "basic_workflow_demo",
    "conditional_demo", 
    "parallel_demo",
    "human_in_loop_demo",
    "multi_agent_demo",
    "decision_system_demo"
]