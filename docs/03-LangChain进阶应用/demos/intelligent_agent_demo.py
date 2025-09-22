#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LangChain智能代理系统构建演示

本模块演示如何使用LangChain构建智能代理系统，包括：
1. 代理架构设计
2. 工具集成与管理
3. 决策推理机制
4. 多代理协作
5. 代理监控与优化

作者: LangChain进阶应用教程
日期: 2024
"""

import asyncio
import json
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Callable, Union

# 模拟LangChain导入
try:
    from langchain.agents import AgentExecutor, create_openai_functions_agent
    from langchain.tools import BaseTool
    from langchain.schema import AgentAction, AgentFinish
    from langchain.memory import ConversationBufferMemory
    from langchain.llms.base import LLM
except ImportError:
    # 模拟类定义
    class BaseTool:
        def __init__(self, name: str, description: str):
            self.name = name
            self.description = description
    
    class AgentAction:
        def __init__(self, tool: str, tool_input: str, log: str):
            self.tool = tool
            self.tool_input = tool_input
            self.log = log
    
    class AgentFinish:
        def __init__(self, return_values: Dict[str, Any], log: str):
            self.return_values = return_values
            self.log = log
    
    class ConversationBufferMemory:
        def __init__(self):
            self.chat_memory = []
    
    class LLM:
        pass


class AgentType(Enum):
    """代理类型枚举"""
    REACTIVE = "reactive"  # 反应式代理
    DELIBERATIVE = "deliberative"  # 深思熟虑代理
    HYBRID = "hybrid"  # 混合代理
    COLLABORATIVE = "collaborative"  # 协作代理


class TaskPriority(Enum):
    """任务优先级枚举"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class AgentStatus(Enum):
    """代理状态枚举"""
    IDLE = "idle"
    THINKING = "thinking"
    ACTING = "acting"
    WAITING = "waiting"
    ERROR = "error"


@dataclass
class Task:
    """任务数据类"""
    id: str
    description: str
    priority: TaskPriority
    deadline: Optional[datetime] = None
    requirements: Dict[str, Any] = field(default_factory=dict)
    context: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    assigned_agent: Optional[str] = None
    status: str = "pending"
    result: Optional[Dict[str, Any]] = None


@dataclass
class AgentConfig:
    """代理配置数据类"""
    name: str
    agent_type: AgentType
    capabilities: List[str]
    max_iterations: int = 10
    timeout: float = 30.0
    enable_memory: bool = True
    enable_planning: bool = True
    collaboration_enabled: bool = False
    tools: List[str] = field(default_factory=list)
    llm_config: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentMetrics:
    """代理性能指标数据类"""
    total_tasks: int = 0
    completed_tasks: int = 0
    failed_tasks: int = 0
    avg_execution_time: float = 0.0
    success_rate: float = 0.0
    tool_usage_stats: Dict[str, int] = field(default_factory=dict)
    error_count: int = 0
    last_activity: Optional[datetime] = None


class CustomTool(BaseTool):
    """自定义工具基类"""
    
    def __init__(self, name: str, description: str, func: Callable):
        super().__init__(name=name, description=description)
        self.func = func
        self.usage_count = 0
        self.last_used = None
    
    def _run(self, *args, **kwargs) -> str:
        """执行工具"""
        try:
            self.usage_count += 1
            self.last_used = datetime.now()
            result = self.func(*args, **kwargs)
            return str(result)
        except Exception as e:
            return f"工具执行失败: {str(e)}"
    
    async def _arun(self, *args, **kwargs) -> str:
        """异步执行工具"""
        return self._run(*args, **kwargs)


class ToolManager:
    """工具管理器
    
    负责工具的注册、管理和调用
    """
    
    def __init__(self):
        self.tools: Dict[str, CustomTool] = {}
        self.tool_categories: Dict[str, List[str]] = {}
        self.logger = logging.getLogger(f"{__name__}.ToolManager")
    
    def register_tool(self, tool: CustomTool, category: str = "general"):
        """注册工具
        
        Args:
            tool: 工具实例
            category: 工具类别
        """
        self.tools[tool.name] = tool
        
        if category not in self.tool_categories:
            self.tool_categories[category] = []
        self.tool_categories[category].append(tool.name)
        
        self.logger.info(f"已注册工具: {tool.name} (类别: {category})")
    
    def get_tool(self, name: str) -> Optional[CustomTool]:
        """获取工具
        
        Args:
            name: 工具名称
            
        Returns:
            Optional[CustomTool]: 工具实例
        """
        return self.tools.get(name)
    
    def get_tools_by_category(self, category: str) -> List[CustomTool]:
        """按类别获取工具
        
        Args:
            category: 工具类别
            
        Returns:
            List[CustomTool]: 工具列表
        """
        tool_names = self.tool_categories.get(category, [])
        return [self.tools[name] for name in tool_names if name in self.tools]
    
    def get_all_tools(self) -> List[CustomTool]:
        """获取所有工具
        
        Returns:
            List[CustomTool]: 所有工具列表
        """
        return list(self.tools.values())
    
    def get_tool_usage_stats(self) -> Dict[str, Dict[str, Any]]:
        """获取工具使用统计
        
        Returns:
            Dict[str, Dict[str, Any]]: 工具使用统计
        """
        stats = {}
        for name, tool in self.tools.items():
            stats[name] = {
                "usage_count": tool.usage_count,
                "last_used": tool.last_used.isoformat() if tool.last_used else None,
                "description": tool.description
            }
        return stats


class BaseAgent(ABC):
    """智能代理基类
    
    定义代理的基本接口和通用功能
    """
    
    def __init__(self, config: AgentConfig, tool_manager: ToolManager):
        self.config = config
        self.tool_manager = tool_manager
        self.status = AgentStatus.IDLE
        self.metrics = AgentMetrics()
        self.memory = ConversationBufferMemory() if config.enable_memory else None
        self.current_task: Optional[Task] = None
        self.task_history: List[Task] = []
        self.logger = logging.getLogger(f"{__name__}.{config.name}")
        
        # 初始化工具
        self.available_tools = self._initialize_tools()
    
    def _initialize_tools(self) -> List[CustomTool]:
        """初始化可用工具
        
        Returns:
            List[CustomTool]: 可用工具列表
        """
        tools = []
        for tool_name in self.config.tools:
            tool = self.tool_manager.get_tool(tool_name)
            if tool:
                tools.append(tool)
            else:
                self.logger.warning(f"工具 {tool_name} 未找到")
        return tools
    
    @abstractmethod
    async def execute_task(self, task: Task) -> Dict[str, Any]:
        """执行任务
        
        Args:
            task: 任务对象
            
        Returns:
            Dict[str, Any]: 执行结果
        """
        pass
    
    @abstractmethod
    def plan_actions(self, task: Task) -> List[AgentAction]:
        """规划行动
        
        Args:
            task: 任务对象
            
        Returns:
            List[AgentAction]: 行动计划
        """
        pass
    
    def update_metrics(self, task: Task, execution_time: float, success: bool):
        """更新性能指标
        
        Args:
            task: 任务对象
            execution_time: 执行时间
            success: 是否成功
        """
        self.metrics.total_tasks += 1
        self.metrics.last_activity = datetime.now()
        
        if success:
            self.metrics.completed_tasks += 1
        else:
            self.metrics.failed_tasks += 1
            self.metrics.error_count += 1
        
        # 更新平均执行时间
        total_time = self.metrics.avg_execution_time * (self.metrics.total_tasks - 1) + execution_time
        self.metrics.avg_execution_time = total_time / self.metrics.total_tasks
        
        # 更新成功率
        self.metrics.success_rate = self.metrics.completed_tasks / self.metrics.total_tasks
    
    def get_status(self) -> Dict[str, Any]:
        """获取代理状态
        
        Returns:
            Dict[str, Any]: 状态信息
        """
        return {
            "name": self.config.name,
            "type": self.config.agent_type.value,
            "status": self.status.value,
            "current_task": self.current_task.id if self.current_task else None,
            "metrics": {
                "total_tasks": self.metrics.total_tasks,
                "success_rate": self.metrics.success_rate,
                "avg_execution_time": self.metrics.avg_execution_time
            },
            "available_tools": [tool.name for tool in self.available_tools],
            "last_activity": self.metrics.last_activity.isoformat() if self.metrics.last_activity else None
        }


class ReactiveAgent(BaseAgent):
    """反应式代理
    
    基于刺激-响应模式的简单代理
    """
    
    def __init__(self, config: AgentConfig, tool_manager: ToolManager):
        super().__init__(config, tool_manager)
        self.reaction_rules: Dict[str, Callable] = {}
        self._setup_default_reactions()
    
    def _setup_default_reactions(self):
        """设置默认反应规则"""
        self.reaction_rules = {
            "计算": self._handle_calculation,
            "搜索": self._handle_search,
            "分析": self._handle_analysis,
            "总结": self._handle_summary
        }
    
    def _handle_calculation(self, task: Task) -> Dict[str, Any]:
        """处理计算任务"""
        calc_tool = self.tool_manager.get_tool("calculator")
        if calc_tool:
            result = calc_tool._run(task.description)
            return {"result": result, "tool_used": "calculator"}
        return {"error": "计算工具不可用"}
    
    def _handle_search(self, task: Task) -> Dict[str, Any]:
        """处理搜索任务"""
        search_tool = self.tool_manager.get_tool("search")
        if search_tool:
            result = search_tool._run(task.description)
            return {"result": result, "tool_used": "search"}
        return {"error": "搜索工具不可用"}
    
    def _handle_analysis(self, task: Task) -> Dict[str, Any]:
        """处理分析任务"""
        return {
            "result": f"对任务 '{task.description}' 的分析结果：这是一个需要深入分析的复杂任务。",
            "confidence": 0.8
        }
    
    def _handle_summary(self, task: Task) -> Dict[str, Any]:
        """处理总结任务"""
        return {
            "result": f"任务 '{task.description}' 的总结：已完成基本处理和分析。",
            "summary_length": len(task.description)
        }
    
    def plan_actions(self, task: Task) -> List[AgentAction]:
        """规划行动（反应式代理通常不需要复杂规划）
        
        Args:
            task: 任务对象
            
        Returns:
            List[AgentAction]: 行动计划
        """
        # 简单的关键词匹配
        for keyword, handler in self.reaction_rules.items():
            if keyword in task.description:
                return [AgentAction(
                    tool=keyword,
                    tool_input=task.description,
                    log=f"检测到关键词 '{keyword}'，执行相应处理"
                )]
        
        # 默认行动
        return [AgentAction(
            tool="default",
            tool_input=task.description,
            log="执行默认处理"
        )]
    
    async def execute_task(self, task: Task) -> Dict[str, Any]:
        """执行任务
        
        Args:
            task: 任务对象
            
        Returns:
            Dict[str, Any]: 执行结果
        """
        start_time = time.time()
        self.status = AgentStatus.ACTING
        self.current_task = task
        
        try:
            # 检测任务类型并执行相应处理
            for keyword, handler in self.reaction_rules.items():
                if keyword in task.description:
                    result = handler(task)
                    break
            else:
                result = {"result": f"已处理任务: {task.description}", "method": "default"}
            
            execution_time = time.time() - start_time
            self.update_metrics(task, execution_time, "error" not in result)
            
            task.status = "completed" if "error" not in result else "failed"
            task.result = result
            self.task_history.append(task)
            
            return result
            
        except Exception as e:
            execution_time = time.time() - start_time
            self.update_metrics(task, execution_time, False)
            self.logger.error(f"任务执行失败: {str(e)}")
            
            return {"error": str(e)}
        
        finally:
            self.status = AgentStatus.IDLE
            self.current_task = None


class DeliberativeAgent(BaseAgent):
    """深思熟虑代理
    
    具备规划和推理能力的高级代理
    """
    
    def __init__(self, config: AgentConfig, tool_manager: ToolManager):
        super().__init__(config, tool_manager)
        self.knowledge_base: Dict[str, Any] = {}
        self.planning_strategies = {
            "sequential": self._plan_sequential,
            "parallel": self._plan_parallel,
            "adaptive": self._plan_adaptive
        }
    
    def _plan_sequential(self, task: Task) -> List[AgentAction]:
        """顺序规划策略"""
        actions = []
        
        # 分析任务
        actions.append(AgentAction(
            tool="analysis",
            tool_input=task.description,
            log="分析任务需求和约束"
        ))
        
        # 收集信息
        if "搜索" in task.description or "查找" in task.description:
            actions.append(AgentAction(
                tool="search",
                tool_input=task.description,
                log="搜索相关信息"
            ))
        
        # 执行处理
        actions.append(AgentAction(
            tool="process",
            tool_input=task.description,
            log="执行主要处理逻辑"
        ))
        
        # 验证结果
        actions.append(AgentAction(
            tool="validate",
            tool_input="验证处理结果",
            log="验证和检查结果质量"
        ))
        
        return actions
    
    def _plan_parallel(self, task: Task) -> List[AgentAction]:
        """并行规划策略"""
        actions = []
        
        # 可以并行执行的任务
        parallel_tasks = [
            ("information_gathering", "收集背景信息"),
            ("resource_check", "检查可用资源"),
            ("constraint_analysis", "分析约束条件")
        ]
        
        for tool, description in parallel_tasks:
            actions.append(AgentAction(
                tool=tool,
                tool_input=task.description,
                log=f"并行执行: {description}"
            ))
        
        return actions
    
    def _plan_adaptive(self, task: Task) -> List[AgentAction]:
        """自适应规划策略"""
        actions = []
        
        # 根据任务复杂度和优先级调整策略
        complexity = len(task.description.split())
        
        if complexity < 10:  # 简单任务
            actions.append(AgentAction(
                tool="quick_process",
                tool_input=task.description,
                log="简单任务，直接处理"
            ))
        elif complexity < 50:  # 中等复杂度
            actions.extend(self._plan_sequential(task))
        else:  # 复杂任务
            actions.extend(self._plan_parallel(task))
            actions.extend(self._plan_sequential(task))
        
        return actions
    
    def plan_actions(self, task: Task) -> List[AgentAction]:
        """规划行动
        
        Args:
            task: 任务对象
            
        Returns:
            List[AgentAction]: 行动计划
        """
        self.status = AgentStatus.THINKING
        
        # 选择规划策略
        strategy = "adaptive"  # 默认使用自适应策略
        if task.priority == TaskPriority.URGENT:
            strategy = "sequential"
        elif "并行" in task.description:
            strategy = "parallel"
        
        planner = self.planning_strategies.get(strategy, self._plan_adaptive)
        actions = planner(task)
        
        self.logger.info(f"为任务 {task.id} 规划了 {len(actions)} 个行动 (策略: {strategy})")
        return actions
    
    async def execute_task(self, task: Task) -> Dict[str, Any]:
        """执行任务
        
        Args:
            task: 任务对象
            
        Returns:
            Dict[str, Any]: 执行结果
        """
        start_time = time.time()
        self.current_task = task
        
        try:
            # 规划阶段
            actions = self.plan_actions(task)
            
            # 执行阶段
            self.status = AgentStatus.ACTING
            results = []
            
            for i, action in enumerate(actions):
                self.logger.info(f"执行行动 {i+1}/{len(actions)}: {action.log}")
                
                # 模拟工具执行
                tool = self.tool_manager.get_tool(action.tool)
                if tool:
                    result = tool._run(action.tool_input)
                else:
                    result = f"模拟执行 {action.tool}: {action.tool_input}"
                
                results.append({
                    "action": action.tool,
                    "result": result,
                    "log": action.log
                })
                
                # 更新工具使用统计
                if action.tool in self.metrics.tool_usage_stats:
                    self.metrics.tool_usage_stats[action.tool] += 1
                else:
                    self.metrics.tool_usage_stats[action.tool] = 1
            
            # 综合结果
            final_result = {
                "task_id": task.id,
                "actions_executed": len(actions),
                "detailed_results": results,
                "summary": f"成功执行了 {len(actions)} 个行动，完成任务: {task.description}",
                "planning_strategy": "deliberative"
            }
            
            execution_time = time.time() - start_time
            self.update_metrics(task, execution_time, True)
            
            task.status = "completed"
            task.result = final_result
            self.task_history.append(task)
            
            return final_result
            
        except Exception as e:
            execution_time = time.time() - start_time
            self.update_metrics(task, execution_time, False)
            self.logger.error(f"任务执行失败: {str(e)}")
            
            return {"error": str(e), "task_id": task.id}
        
        finally:
            self.status = AgentStatus.IDLE
            self.current_task = None


class AgentCoordinator:
    """代理协调器
    
    负责多代理系统的协调和管理
    """
    
    def __init__(self):
        self.agents: Dict[str, BaseAgent] = {}
        self.task_queue: List[Task] = []
        self.completed_tasks: List[Task] = []
        self.tool_manager = ToolManager()
        self.logger = logging.getLogger(f"{__name__}.AgentCoordinator")
        
        # 初始化默认工具
        self._setup_default_tools()
    
    def _setup_default_tools(self):
        """设置默认工具"""
        # 计算器工具
        def calculator(expression: str) -> str:
            try:
                # 安全的数学表达式计算
                allowed_chars = set('0123456789+-*/.() ')
                if all(c in allowed_chars for c in expression):
                    result = eval(expression)
                    return f"计算结果: {result}"
                else:
                    return "无效的数学表达式"
            except Exception as e:
                return f"计算错误: {str(e)}"
        
        # 搜索工具
        def search(query: str) -> str:
            return f"搜索 '{query}' 的结果: 找到了相关信息（模拟结果）"
        
        # 文本分析工具
        def text_analyzer(text: str) -> str:
            word_count = len(text.split())
            char_count = len(text)
            return f"文本分析结果: {word_count} 个词，{char_count} 个字符"
        
        # 注册工具
        self.tool_manager.register_tool(
            CustomTool("calculator", "执行数学计算", calculator),
            "computation"
        )
        self.tool_manager.register_tool(
            CustomTool("search", "搜索信息", search),
            "information"
        )
        self.tool_manager.register_tool(
            CustomTool("text_analyzer", "分析文本", text_analyzer),
            "analysis"
        )
    
    def register_agent(self, agent: BaseAgent):
        """注册代理
        
        Args:
            agent: 代理实例
        """
        self.agents[agent.config.name] = agent
        self.logger.info(f"已注册代理: {agent.config.name} (类型: {agent.config.agent_type.value})")
    
    def add_task(self, task: Task):
        """添加任务
        
        Args:
            task: 任务对象
        """
        self.task_queue.append(task)
        self.logger.info(f"已添加任务: {task.id} (优先级: {task.priority.value})")
    
    def assign_task(self, task: Task) -> Optional[BaseAgent]:
        """分配任务给最适合的代理
        
        Args:
            task: 任务对象
            
        Returns:
            Optional[BaseAgent]: 分配的代理
        """
        available_agents = [
            agent for agent in self.agents.values() 
            if agent.status == AgentStatus.IDLE
        ]
        
        if not available_agents:
            return None
        
        # 简单的任务分配策略：选择成功率最高的空闲代理
        best_agent = max(available_agents, key=lambda a: a.metrics.success_rate)
        task.assigned_agent = best_agent.config.name
        
        self.logger.info(f"任务 {task.id} 分配给代理 {best_agent.config.name}")
        return best_agent
    
    async def process_tasks(self) -> Dict[str, Any]:
        """处理任务队列
        
        Returns:
            Dict[str, Any]: 处理结果统计
        """
        if not self.task_queue:
            return {"message": "没有待处理的任务"}
        
        # 按优先级排序任务
        priority_order = {TaskPriority.URGENT: 0, TaskPriority.HIGH: 1, 
                         TaskPriority.MEDIUM: 2, TaskPriority.LOW: 3}
        self.task_queue.sort(key=lambda t: priority_order[t.priority])
        
        processed_count = 0
        failed_count = 0
        
        while self.task_queue:
            task = self.task_queue.pop(0)
            agent = self.assign_task(task)
            
            if agent:
                try:
                    result = await agent.execute_task(task)
                    if "error" in result:
                        failed_count += 1
                    else:
                        processed_count += 1
                    
                    self.completed_tasks.append(task)
                    
                except Exception as e:
                    self.logger.error(f"任务 {task.id} 执行异常: {str(e)}")
                    failed_count += 1
            else:
                # 没有可用代理，重新放回队列
                self.task_queue.append(task)
                break
        
        return {
            "processed_tasks": processed_count,
            "failed_tasks": failed_count,
            "remaining_tasks": len(self.task_queue),
            "total_completed": len(self.completed_tasks)
        }
    
    def get_system_status(self) -> Dict[str, Any]:
        """获取系统状态
        
        Returns:
            Dict[str, Any]: 系统状态信息
        """
        agent_statuses = {name: agent.get_status() for name, agent in self.agents.items()}
        
        return {
            "agents": agent_statuses,
            "task_queue_length": len(self.task_queue),
            "completed_tasks": len(self.completed_tasks),
            "tool_usage_stats": self.tool_manager.get_tool_usage_stats(),
            "system_uptime": datetime.now().isoformat()
        }


class IntelligentAgentDemo:
    """智能代理系统演示类
    
    提供完整的智能代理系统演示功能
    """
    
    def __init__(self):
        self.coordinator = AgentCoordinator()
        self.logger = logging.getLogger(f"{__name__}.IntelligentAgentDemo")
        
        # 初始化演示代理
        self._setup_demo_agents()
        
        # 准备演示任务
        self.demo_tasks = self._prepare_demo_tasks()
    
    def _setup_demo_agents(self):
        """设置演示代理"""
        # 反应式代理
        reactive_config = AgentConfig(
            name="ReactiveBot",
            agent_type=AgentType.REACTIVE,
            capabilities=["快速响应", "简单处理"],
            tools=["calculator", "search"]
        )
        reactive_agent = ReactiveAgent(reactive_config, self.coordinator.tool_manager)
        self.coordinator.register_agent(reactive_agent)
        
        # 深思熟虑代理
        deliberative_config = AgentConfig(
            name="ThinkingBot",
            agent_type=AgentType.DELIBERATIVE,
            capabilities=["复杂规划", "深度分析"],
            tools=["calculator", "search", "text_analyzer"],
            enable_planning=True
        )
        deliberative_agent = DeliberativeAgent(deliberative_config, self.coordinator.tool_manager)
        self.coordinator.register_agent(deliberative_agent)
    
    def _prepare_demo_tasks(self) -> List[Task]:
        """准备演示任务
        
        Returns:
            List[Task]: 演示任务列表
        """
        tasks = [
            Task(
                id="task_001",
                description="计算 15 * 23 + 47",
                priority=TaskPriority.HIGH
            ),
            Task(
                id="task_002",
                description="搜索人工智能的最新发展",
                priority=TaskPriority.MEDIUM
            ),
            Task(
                id="task_003",
                description="分析这段文本的特征：人工智能是计算机科学的一个分支，致力于创建能够执行通常需要人类智能的任务的系统。",
                priority=TaskPriority.LOW
            ),
            Task(
                id="task_004",
                description="制定一个复杂的项目计划，包括需求分析、设计、开发、测试和部署阶段",
                priority=TaskPriority.URGENT
            )
        ]
        return tasks
    
    def demo_agent_registration(self):
        """演示代理注册"""
        print("\n" + "="*60)
        print("🤖 代理注册演示")
        print("="*60)
        
        print("\n📋 已注册的代理:")
        for name, agent in self.coordinator.agents.items():
            status = agent.get_status()
            print(f"\n🔹 {name}:")
            print(f"   类型: {status['type']}")
            print(f"   状态: {status['status']}")
            print(f"   可用工具: {', '.join(status['available_tools'])}")
            print(f"   成功率: {status['metrics']['success_rate']:.2%}")
    
    def demo_tool_management(self):
        """演示工具管理"""
        print("\n" + "="*60)
        print("🔧 工具管理演示")
        print("="*60)
        
        # 显示所有工具
        tools = self.coordinator.tool_manager.get_all_tools()
        print(f"\n📦 可用工具 ({len(tools)}个):")
        for tool in tools:
            print(f"\n🔹 {tool.name}:")
            print(f"   描述: {tool.description}")
            print(f"   使用次数: {tool.usage_count}")
            print(f"   最后使用: {tool.last_used or '从未使用'}")
        
        # 演示工具使用统计
        stats = self.coordinator.tool_manager.get_tool_usage_stats()
        print(f"\n📊 工具使用统计:")
        print(json.dumps(stats, indent=2, ensure_ascii=False))
    
    def demo_task_assignment(self):
        """演示任务分配"""
        print("\n" + "="*60)
        print("📋 任务分配演示")
        print("="*60)
        
        # 添加演示任务
        for task in self.demo_tasks:
            self.coordinator.add_task(task)
            print(f"\n➕ 添加任务: {task.id}")
            print(f"   描述: {task.description}")
            print(f"   优先级: {task.priority.value}")
        
        print(f"\n📊 任务队列状态:")
        print(f"   待处理任务: {len(self.coordinator.task_queue)}")
        print(f"   已完成任务: {len(self.coordinator.completed_tasks)}")
    
    async def demo_task_execution(self):
        """演示任务执行"""
        print("\n" + "="*60)
        print("⚡ 任务执行演示")
        print("="*60)
        
        if not self.coordinator.task_queue:
            print("\n⚠️ 没有待处理的任务，请先运行任务分配演示")
            return
        
        print("\n🚀 开始处理任务队列...")
        result = await self.coordinator.process_tasks()
        
        print(f"\n📊 处理结果:")
        print(f"   成功处理: {result['processed_tasks']} 个任务")
        print(f"   处理失败: {result['failed_tasks']} 个任务")
        print(f"   剩余任务: {result['remaining_tasks']} 个任务")
        print(f"   总完成数: {result['total_completed']} 个任务")
        
        # 显示完成的任务详情
        if self.coordinator.completed_tasks:
            print(f"\n📋 已完成任务详情:")
            for task in self.coordinator.completed_tasks[-3:]:  # 显示最近3个
                print(f"\n🔹 {task.id}:")
                print(f"   状态: {task.status}")
                print(f"   分配代理: {task.assigned_agent}")
                if task.result and "error" not in task.result:
                    print(f"   结果预览: {str(task.result)[:100]}...")
                elif task.result:
                    print(f"   错误: {task.result.get('error', '未知错误')}")
    
    def demo_system_monitoring(self):
        """演示系统监控"""
        print("\n" + "="*60)
        print("📊 系统监控演示")
        print("="*60)
        
        status = self.coordinator.get_system_status()
        
        print(f"\n🤖 代理状态:")
        for name, agent_status in status['agents'].items():
            print(f"\n🔹 {name}:")
            print(f"   状态: {agent_status['status']}")
            print(f"   当前任务: {agent_status['current_task'] or '无'}")
            print(f"   总任务数: {agent_status['metrics']['total_tasks']}")
            print(f"   成功率: {agent_status['metrics']['success_rate']:.2%}")
            print(f"   平均执行时间: {agent_status['metrics']['avg_execution_time']:.3f}秒")
        
        print(f"\n📈 系统统计:")
        print(f"   任务队列长度: {status['task_queue_length']}")
        print(f"   已完成任务: {status['completed_tasks']}")
        print(f"   系统运行时间: {status['system_uptime']}")
    
    async def run_all_demos(self):
        """运行所有演示"""
        print("\n" + "="*80)
        print("🚀 LangChain智能代理系统构建演示")
        print("="*80)
        print("\n本演示将展示智能代理系统的各种功能:")
        print("1. 代理注册与管理")
        print("2. 工具集成与管理")
        print("3. 任务分配机制")
        print("4. 任务执行过程")
        print("5. 系统监控")
        
        try:
            # 运行各个演示
            self.demo_agent_registration()
            self.demo_tool_management()
            self.demo_task_assignment()
            await self.demo_task_execution()
            self.demo_system_monitoring()
            
            print("\n" + "="*80)
            print("✅ 所有演示完成！")
            print("="*80)
            
        except KeyboardInterrupt:
            print("\n\n⚠️ 演示被用户中断")
        except Exception as e:
            print(f"\n\n❌ 演示过程中出现错误: {str(e)}")


async def interactive_demo():
    """交互式演示函数"""
    demo = IntelligentAgentDemo()
    
    while True:
        print("\n" + "="*50)
        print("🎯 LangChain智能代理系统演示菜单")
        print("="*50)
        print("1. 代理注册演示")
        print("2. 工具管理演示")
        print("3. 任务分配演示")
        print("4. 任务执行演示")
        print("5. 系统监控演示")
        print("6. 运行所有演示")
        print("7. 查看系统状态")
        print("0. 退出")
        
        try:
            choice = input("\n请选择演示项目 (0-7): ").strip()
            
            if choice == "0":
                print("\n👋 感谢使用智能代理系统演示！")
                break
            elif choice == "1":
                demo.demo_agent_registration()
            elif choice == "2":
                demo.demo_tool_management()
            elif choice == "3":
                demo.demo_task_assignment()
            elif choice == "4":
                await demo.demo_task_execution()
            elif choice == "5":
                demo.demo_system_monitoring()
            elif choice == "6":
                await demo.run_all_demos()
            elif choice == "7":
                status = demo.coordinator.get_system_status()
                print("\n📊 系统状态:")
                print(json.dumps(status, indent=2, ensure_ascii=False))
            else:
                print("\n⚠️ 无效选择，请重新输入")
                
        except KeyboardInterrupt:
            print("\n\n👋 演示结束")
            break
        except Exception as e:
            print(f"\n❌ 操作失败: {str(e)}")


if __name__ == "__main__":
    # 设置日志级别
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    print("启动智能代理系统演示...")
    
    # 检查是否为交互模式
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--interactive":
        asyncio.run(interactive_demo())
    else:
        # 自动演示模式
        demo = IntelligentAgentDemo()
        asyncio.run(demo.run_all_demos())