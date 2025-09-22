#!/usr/bin/env python3
"""
LangGraph多智能体协作演示

本文件演示了如何使用LangGraph构建多智能体协作系统，包括：
1. 智能体角色定义
2. 智能体间通信
3. 任务分配与协调
4. 协作工作流编排
5. 冲突解决机制

作者: LangChain学习教程
创建时间: 2024年1月
"""

import os
import json
import time
import random
from typing import Dict, Any, List, Optional, Literal
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage, AIMessage, SystemMessage
from langchain.prompts import ChatPromptTemplate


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
        temperature=0.7,
        max_tokens=1000
    )


class AgentRole(Enum):
    """
    智能体角色枚举
    
    定义系统中不同的智能体角色
    """
    COORDINATOR = "coordinator"  # 协调者
    RESEARCHER = "researcher"    # 研究员
    ANALYST = "analyst"          # 分析师
    WRITER = "writer"            # 写作者
    REVIEWER = "reviewer"        # 审核者
    EXECUTOR = "executor"        # 执行者


class TaskStatus(Enum):
    """
    任务状态枚举
    
    定义任务的不同状态
    """
    PENDING = "pending"          # 待处理
    IN_PROGRESS = "in_progress"  # 进行中
    COMPLETED = "completed"      # 已完成
    FAILED = "failed"            # 失败
    REVIEW_NEEDED = "review_needed"  # 需要审核


@dataclass
class Message:
    """
    智能体间通信消息
    
    定义智能体之间传递的消息格式
    """
    sender: AgentRole
    receiver: AgentRole
    content: str
    message_type: str = "info"  # info, request, response, error
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Task:
    """
    任务定义
    
    定义系统中的任务结构
    """
    id: str
    title: str
    description: str
    assigned_to: Optional[AgentRole] = None
    status: TaskStatus = TaskStatus.PENDING
    priority: int = 1  # 1-5, 5最高
    dependencies: List[str] = field(default_factory=list)
    result: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    metadata: Dict[str, Any] = field(default_factory=dict)


class Agent:
    """
    智能体基类
    
    定义智能体的基本属性和行为
    """
    
    def __init__(self, role: AgentRole, name: str, llm=None):
        """
        初始化智能体
        
        Args:
            role: 智能体角色
            name: 智能体名称
            llm: 语言模型实例
        """
        self.role = role
        self.name = name
        self.llm = llm or setup_llm()
        self.capabilities = self._define_capabilities()
        self.current_tasks = []
        self.completed_tasks = []
        self.message_history = []
    
    def _define_capabilities(self) -> List[str]:
        """
        定义智能体能力
        
        Returns:
            List[str]: 能力列表
        """
        capabilities_map = {
            AgentRole.COORDINATOR: [
                "任务分配", "进度跟踪", "资源协调", "冲突解决", "决策制定"
            ],
            AgentRole.RESEARCHER: [
                "信息收集", "数据搜索", "文献调研", "事实核查", "趋势分析"
            ],
            AgentRole.ANALYST: [
                "数据分析", "统计建模", "趋势预测", "报告生成", "洞察提取"
            ],
            AgentRole.WRITER: [
                "内容创作", "文档编写", "报告撰写", "文本优化", "格式调整"
            ],
            AgentRole.REVIEWER: [
                "质量审核", "内容校对", "合规检查", "标准验证", "改进建议"
            ],
            AgentRole.EXECUTOR: [
                "任务执行", "操作实施", "流程运行", "结果输出", "状态更新"
            ]
        }
        return capabilities_map.get(self.role, [])
    
    def process_message(self, message: Message) -> Optional[Message]:
        """
        处理接收到的消息
        
        Args:
            message: 接收到的消息
            
        Returns:
            Optional[Message]: 回复消息
        """
        self.message_history.append(message)
        
        print(f"📨 {self.name} 收到来自 {message.sender.value} 的消息: {message.content[:50]}...")
        
        # 根据消息类型和内容生成回复
        if message.message_type == "request":
            return self._handle_request(message)
        elif message.message_type == "info":
            return self._handle_info(message)
        else:
            return None
    
    def _handle_request(self, message: Message) -> Optional[Message]:
        """
        处理请求消息
        
        Args:
            message: 请求消息
            
        Returns:
            Optional[Message]: 回复消息
        """
        # 模拟处理时间
        time.sleep(random.uniform(0.5, 1.5))
        
        response_content = f"{self.name} 已收到请求并正在处理: {message.content}"
        
        return Message(
            sender=self.role,
            receiver=message.sender,
            content=response_content,
            message_type="response"
        )
    
    def _handle_info(self, message: Message) -> Optional[Message]:
        """
        处理信息消息
        
        Args:
            message: 信息消息
            
        Returns:
            Optional[Message]: 回复消息（如果需要）
        """
        # 信息消息通常不需要回复
        print(f"ℹ️ {self.name} 已记录信息: {message.content[:30]}...")
        return None
    
    def execute_task(self, task: Task) -> Task:
        """
        执行任务
        
        Args:
            task: 要执行的任务
            
        Returns:
            Task: 更新后的任务
        """
        print(f"🔄 {self.name} 开始执行任务: {task.title}")
        
        task.assigned_to = self.role
        task.status = TaskStatus.IN_PROGRESS
        task.updated_at = datetime.now().isoformat()
        
        self.current_tasks.append(task)
        
        # 模拟任务执行
        execution_time = random.uniform(1.0, 3.0)
        time.sleep(execution_time)
        
        # 根据角色生成不同的任务结果
        task.result = self._generate_task_result(task)
        task.status = TaskStatus.COMPLETED
        task.updated_at = datetime.now().isoformat()
        
        # 移动到已完成任务
        self.current_tasks.remove(task)
        self.completed_tasks.append(task)
        
        print(f"✅ {self.name} 完成任务: {task.title}")
        
        return task
    
    def _generate_task_result(self, task: Task) -> str:
        """
        根据智能体角色生成任务结果
        
        Args:
            task: 任务对象
            
        Returns:
            str: 任务结果
        """
        role_results = {
            AgentRole.COORDINATOR: f"已协调任务'{task.title}'，分配给相关团队成员，预计完成时间: {(datetime.now() + timedelta(hours=2)).strftime('%H:%M')}",
            AgentRole.RESEARCHER: f"完成'{task.title}'的研究工作，收集了{random.randint(5, 20)}个相关资料，发现{random.randint(2, 8)}个关键洞察",
            AgentRole.ANALYST: f"分析'{task.title}'相关数据，处理了{random.randint(100, 1000)}条记录，生成{random.randint(3, 10)}个关键指标",
            AgentRole.WRITER: f"完成'{task.title}'的文档撰写，共{random.randint(500, 2000)}字，包含{random.randint(3, 8)}个章节",
            AgentRole.REVIEWER: f"审核'{task.title}'内容，发现{random.randint(0, 5)}个问题，提出{random.randint(2, 6)}条改进建议",
            AgentRole.EXECUTOR: f"执行'{task.title}'操作，成功率{random.randint(85, 100)}%，处理了{random.randint(10, 50)}个项目"
        }
        
        return role_results.get(self.role, f"完成任务: {task.title}")


def coordinator_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    协调者节点
    
    负责任务分配和整体协调
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 更新后的状态
    """
    coordinator = state.get("agents", {}).get(AgentRole.COORDINATOR)
    project_request = state.get("project_request", "")
    
    if not coordinator:
        return {"error": "协调者智能体未找到"}
    
    print(f"\n🎯 {coordinator.name} 开始项目协调")
    print(f"项目需求: {project_request}")
    
    # 分析项目需求并创建任务
    tasks = _create_project_tasks(project_request)
    
    # 分配任务给不同的智能体
    task_assignments = _assign_tasks_to_agents(tasks, state.get("agents", {}))
    
    # 创建协调计划
    coordination_plan = {
        "project_overview": project_request,
        "total_tasks": len(tasks),
        "task_assignments": task_assignments,
        "estimated_completion": (datetime.now() + timedelta(hours=len(tasks))).isoformat(),
        "coordination_strategy": "并行执行独立任务，串行执行依赖任务"
    }
    
    print(f"📋 创建了 {len(tasks)} 个任务")
    print(f"📊 任务分配完成，涉及 {len(task_assignments)} 个智能体")
    
    return {
        "tasks": tasks,
        "task_assignments": task_assignments,
        "coordination_plan": coordination_plan,
        "current_phase": "task_execution"
    }


def task_execution_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    任务执行节点
    
    执行分配的任务
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 更新后的状态
    """
    agents = state.get("agents", {})
    tasks = state.get("tasks", [])
    task_assignments = state.get("task_assignments", {})
    
    print(f"\n⚙️ 开始执行 {len(tasks)} 个任务")
    
    completed_tasks = []
    task_results = {}
    
    # 按优先级排序任务
    sorted_tasks = sorted(tasks, key=lambda t: t.priority, reverse=True)
    
    for task in sorted_tasks:
        assigned_role = task_assignments.get(task.id)
        if not assigned_role or assigned_role not in agents:
            print(f"❌ 任务 {task.title} 没有分配到有效的智能体")
            task.status = TaskStatus.FAILED
            continue
        
        agent = agents[assigned_role]
        
        # 检查任务依赖
        if not _check_task_dependencies(task, completed_tasks):
            print(f"⏳ 任务 {task.title} 等待依赖任务完成")
            continue
        
        # 执行任务
        try:
            completed_task = agent.execute_task(task)
            completed_tasks.append(completed_task)
            task_results[task.id] = completed_task.result
            
            # 发送完成通知
            completion_message = Message(
                sender=assigned_role,
                receiver=AgentRole.COORDINATOR,
                content=f"任务 '{task.title}' 已完成: {completed_task.result}",
                message_type="info"
            )
            
        except Exception as e:
            print(f"❌ 任务 {task.title} 执行失败: {str(e)}")
            task.status = TaskStatus.FAILED
            task_results[task.id] = f"执行失败: {str(e)}"
    
    # 处理剩余的依赖任务
    remaining_tasks = [t for t in sorted_tasks if t.status == TaskStatus.PENDING]
    for task in remaining_tasks:
        if _check_task_dependencies(task, completed_tasks):
            assigned_role = task_assignments.get(task.id)
            if assigned_role and assigned_role in agents:
                agent = agents[assigned_role]
                try:
                    completed_task = agent.execute_task(task)
                    completed_tasks.append(completed_task)
                    task_results[task.id] = completed_task.result
                except Exception as e:
                    task.status = TaskStatus.FAILED
                    task_results[task.id] = f"执行失败: {str(e)}"
    
    execution_summary = {
        "total_tasks": len(tasks),
        "completed_tasks": len([t for t in completed_tasks if t.status == TaskStatus.COMPLETED]),
        "failed_tasks": len([t for t in tasks if t.status == TaskStatus.FAILED]),
        "execution_time": datetime.now().isoformat()
    }
    
    print(f"\n📊 任务执行完成:")
    print(f"   - 总任务数: {execution_summary['total_tasks']}")
    print(f"   - 完成任务: {execution_summary['completed_tasks']}")
    print(f"   - 失败任务: {execution_summary['failed_tasks']}")
    
    return {
        "completed_tasks": completed_tasks,
        "task_results": task_results,
        "execution_summary": execution_summary,
        "current_phase": "result_integration"
    }


def result_integration_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    结果整合节点
    
    整合所有任务的执行结果
    
    Args:
        state: 当前状态
        
    Returns:
        Dict: 更新后的状态
    """
    completed_tasks = state.get("completed_tasks", [])
    task_results = state.get("task_results", {})
    coordination_plan = state.get("coordination_plan", {})
    project_request = state.get("project_request", "")
    
    print(f"\n🔄 开始整合项目结果")
    
    # 按角色分组结果
    results_by_role = {}
    for task in completed_tasks:
        if task.assigned_to:
            if task.assigned_to not in results_by_role:
                results_by_role[task.assigned_to] = []
            results_by_role[task.assigned_to].append({
                "task": task.title,
                "result": task.result,
                "status": task.status.value
            })
    
    # 生成项目总结
    project_summary = _generate_project_summary(
        project_request, completed_tasks, results_by_role
    )
    
    # 计算项目指标
    project_metrics = {
        "success_rate": len([t for t in completed_tasks if t.status == TaskStatus.COMPLETED]) / len(completed_tasks) * 100 if completed_tasks else 0,
        "total_execution_time": _calculate_total_execution_time(completed_tasks),
        "agent_utilization": len(results_by_role),
        "task_complexity_score": sum(task.priority for task in completed_tasks) / len(completed_tasks) if completed_tasks else 0
    }
    
    # 生成改进建议
    improvement_suggestions = _generate_improvement_suggestions(
        completed_tasks, project_metrics
    )
    
    final_result = {
        "project_request": project_request,
        "project_summary": project_summary,
        "results_by_role": results_by_role,
        "project_metrics": project_metrics,
        "improvement_suggestions": improvement_suggestions,
        "completion_timestamp": datetime.now().isoformat()
    }
    
    print(f"\n✅ 项目整合完成")
    print(f"   - 成功率: {project_metrics['success_rate']:.1f}%")
    print(f"   - 参与智能体: {project_metrics['agent_utilization']} 个")
    print(f"   - 任务复杂度: {project_metrics['task_complexity_score']:.1f}")
    
    return {
        "final_result": final_result,
        "project_completed": True
    }


def _create_project_tasks(project_request: str) -> List[Task]:
    """
    根据项目需求创建任务列表
    
    Args:
        project_request: 项目需求描述
        
    Returns:
        List[Task]: 任务列表
    """
    # 根据项目类型生成不同的任务
    if "分析" in project_request or "数据" in project_request:
        return [
            Task("task_001", "需求分析", "分析项目需求和目标", priority=5),
            Task("task_002", "数据收集", "收集相关数据和信息", priority=4, dependencies=["task_001"]),
            Task("task_003", "数据分析", "执行数据分析和建模", priority=4, dependencies=["task_002"]),
            Task("task_004", "报告撰写", "撰写分析报告", priority=3, dependencies=["task_003"]),
            Task("task_005", "结果审核", "审核分析结果和报告", priority=3, dependencies=["task_004"])
        ]
    elif "研究" in project_request or "调研" in project_request:
        return [
            Task("task_001", "研究计划", "制定研究计划和方法", priority=5),
            Task("task_002", "文献调研", "收集和整理相关文献", priority=4, dependencies=["task_001"]),
            Task("task_003", "实地调研", "执行实地调研工作", priority=4, dependencies=["task_001"]),
            Task("task_004", "数据整理", "整理和分析调研数据", priority=3, dependencies=["task_002", "task_003"]),
            Task("task_005", "研究报告", "撰写研究报告", priority=3, dependencies=["task_004"]),
            Task("task_006", "报告审核", "审核研究报告质量", priority=2, dependencies=["task_005"])
        ]
    else:
        # 通用项目任务
        return [
            Task("task_001", "项目启动", "项目启动和规划", priority=5),
            Task("task_002", "需求收集", "收集和整理项目需求", priority=4, dependencies=["task_001"]),
            Task("task_003", "方案设计", "设计解决方案", priority=4, dependencies=["task_002"]),
            Task("task_004", "实施执行", "执行解决方案", priority=3, dependencies=["task_003"]),
            Task("task_005", "质量检查", "检查执行质量", priority=3, dependencies=["task_004"]),
            Task("task_006", "项目总结", "总结项目成果", priority=2, dependencies=["task_005"])
        ]


def _assign_tasks_to_agents(tasks: List[Task], agents: Dict[AgentRole, Agent]) -> Dict[str, AgentRole]:
    """
    将任务分配给智能体
    
    Args:
        tasks: 任务列表
        agents: 智能体字典
        
    Returns:
        Dict[str, AgentRole]: 任务ID到智能体角色的映射
    """
    assignments = {}
    
    # 任务类型到智能体角色的映射
    task_role_mapping = {
        "需求分析": AgentRole.ANALYST,
        "项目启动": AgentRole.COORDINATOR,
        "研究计划": AgentRole.COORDINATOR,
        "数据收集": AgentRole.RESEARCHER,
        "文献调研": AgentRole.RESEARCHER,
        "实地调研": AgentRole.RESEARCHER,
        "数据分析": AgentRole.ANALYST,
        "数据整理": AgentRole.ANALYST,
        "报告撰写": AgentRole.WRITER,
        "研究报告": AgentRole.WRITER,
        "方案设计": AgentRole.ANALYST,
        "实施执行": AgentRole.EXECUTOR,
        "结果审核": AgentRole.REVIEWER,
        "报告审核": AgentRole.REVIEWER,
        "质量检查": AgentRole.REVIEWER,
        "项目总结": AgentRole.WRITER,
        "需求收集": AgentRole.RESEARCHER
    }
    
    for task in tasks:
        # 根据任务标题匹配智能体角色
        assigned_role = None
        for keyword, role in task_role_mapping.items():
            if keyword in task.title and role in agents:
                assigned_role = role
                break
        
        # 如果没有匹配到，使用默认分配策略
        if not assigned_role:
            available_roles = list(agents.keys())
            if available_roles:
                assigned_role = random.choice(available_roles)
        
        if assigned_role:
            assignments[task.id] = assigned_role
            print(f"📋 任务 '{task.title}' 分配给 {assigned_role.value}")
    
    return assignments


def _check_task_dependencies(task: Task, completed_tasks: List[Task]) -> bool:
    """
    检查任务依赖是否满足
    
    Args:
        task: 要检查的任务
        completed_tasks: 已完成的任务列表
        
    Returns:
        bool: 依赖是否满足
    """
    if not task.dependencies:
        return True
    
    completed_task_ids = {t.id for t in completed_tasks if t.status == TaskStatus.COMPLETED}
    return all(dep_id in completed_task_ids for dep_id in task.dependencies)


def _generate_project_summary(project_request: str, completed_tasks: List[Task], results_by_role: Dict[AgentRole, List[Dict]]) -> str:
    """
    生成项目总结
    
    Args:
        project_request: 项目需求
        completed_tasks: 完成的任务列表
        results_by_role: 按角色分组的结果
        
    Returns:
        str: 项目总结
    """
    summary_parts = []
    summary_parts.append(f"项目需求: {project_request}")
    summary_parts.append(f"\n项目执行概况:")
    summary_parts.append(f"- 总任务数: {len(completed_tasks)}")
    summary_parts.append(f"- 成功完成: {len([t for t in completed_tasks if t.status == TaskStatus.COMPLETED])}")
    summary_parts.append(f"- 参与智能体: {len(results_by_role)}")
    
    summary_parts.append(f"\n各智能体贡献:")
    for role, results in results_by_role.items():
        summary_parts.append(f"- {role.value}: 完成 {len(results)} 个任务")
        for result in results[:2]:  # 只显示前2个任务
            summary_parts.append(f"  · {result['task']}: {result['result'][:50]}...")
    
    return "\n".join(summary_parts)


def _calculate_total_execution_time(completed_tasks: List[Task]) -> float:
    """
    计算总执行时间
    
    Args:
        completed_tasks: 完成的任务列表
        
    Returns:
        float: 总执行时间（小时）
    """
    if not completed_tasks:
        return 0.0
    
    start_times = []
    end_times = []
    
    for task in completed_tasks:
        try:
            created = datetime.fromisoformat(task.created_at)
            updated = datetime.fromisoformat(task.updated_at)
            start_times.append(created)
            end_times.append(updated)
        except:
            continue
    
    if start_times and end_times:
        total_duration = max(end_times) - min(start_times)
        return total_duration.total_seconds() / 3600  # 转换为小时
    
    return 0.0


def _generate_improvement_suggestions(completed_tasks: List[Task], project_metrics: Dict[str, Any]) -> List[str]:
    """
    生成改进建议
    
    Args:
        completed_tasks: 完成的任务列表
        project_metrics: 项目指标
        
    Returns:
        List[str]: 改进建议列表
    """
    suggestions = []
    
    # 基于成功率的建议
    success_rate = project_metrics.get("success_rate", 0)
    if success_rate < 80:
        suggestions.append("建议加强任务前期规划，提高任务执行成功率")
    elif success_rate > 95:
        suggestions.append("项目执行效果优秀，可以考虑承担更复杂的任务")
    
    # 基于智能体利用率的建议
    agent_utilization = project_metrics.get("agent_utilization", 0)
    if agent_utilization < 3:
        suggestions.append("建议增加智能体协作，提高工作效率")
    
    # 基于任务复杂度的建议
    complexity_score = project_metrics.get("task_complexity_score", 0)
    if complexity_score > 4:
        suggestions.append("任务复杂度较高，建议增加质量检查环节")
    
    # 基于执行时间的建议
    execution_time = project_metrics.get("total_execution_time", 0)
    if execution_time > 5:
        suggestions.append("执行时间较长，建议优化任务并行度")
    
    # 默认建议
    if not suggestions:
        suggestions.append("项目执行良好，继续保持当前协作模式")
    
    return suggestions


def create_multi_agent_workflow():
    """
    创建多智能体协作工作流
    
    Returns:
        CompiledGraph: 编译后的工作流图
    """
    # 创建智能体实例
    agents = {
        AgentRole.COORDINATOR: Agent(AgentRole.COORDINATOR, "项目协调员"),
        AgentRole.RESEARCHER: Agent(AgentRole.RESEARCHER, "研究专员"),
        AgentRole.ANALYST: Agent(AgentRole.ANALYST, "数据分析师"),
        AgentRole.WRITER: Agent(AgentRole.WRITER, "内容撰写员"),
        AgentRole.REVIEWER: Agent(AgentRole.REVIEWER, "质量审核员"),
        AgentRole.EXECUTOR: Agent(AgentRole.EXECUTOR, "执行专员")
    }
    
    # 创建状态图
    workflow = StateGraph(dict)
    
    # 添加节点
    workflow.add_node("coordinator", coordinator_node)
    workflow.add_node("task_execution", task_execution_node)
    workflow.add_node("result_integration", result_integration_node)
    
    # 设置入口点
    workflow.set_entry_point("coordinator")
    
    # 添加边
    workflow.add_edge("coordinator", "task_execution")
    workflow.add_edge("task_execution", "result_integration")
    workflow.add_edge("result_integration", END)
    
    # 编译工作流
    app = workflow.compile()
    
    # 将智能体信息添加到应用中
    app.agents = agents
    
    return app


def run_multi_agent_demo():
    """
    运行多智能体协作演示
    
    演示不同类型的项目协作
    """
    print("🚀 多智能体协作系统演示")
    print("=" * 50)
    
    app = create_multi_agent_workflow()
    
    # 测试不同类型的项目
    test_projects = [
        "进行市场竞争分析，了解主要竞争对手的产品特点和市场策略",
        "研究人工智能在教育领域的应用现状和发展趋势",
        "开发一个客户满意度调查系统，包括问卷设计和数据分析",
        "分析公司销售数据，识别增长机会和潜在风险"
    ]
    
    for i, project in enumerate(test_projects, 1):
        print(f"\n🎯 项目 {i}: {project}")
        print("=" * 80)
        
        try:
            result = app.invoke({
                "project_request": project,
                "agents": app.agents
            })
            
            # 显示项目结果
            if result.get("project_completed", False):
                final_result = result["final_result"]
                
                print("\n✅ 项目完成")
                print("\n📊 项目指标:")
                metrics = final_result["project_metrics"]
                print(f"   - 成功率: {metrics['success_rate']:.1f}%")
                print(f"   - 执行时间: {metrics['total_execution_time']:.2f} 小时")
                print(f"   - 参与智能体: {metrics['agent_utilization']} 个")
                print(f"   - 任务复杂度: {metrics['task_complexity_score']:.1f}")
                
                print("\n📋 智能体贡献:")
                for role, results in final_result["results_by_role"].items():
                    print(f"   - {role.value}: {len(results)} 个任务")
                
                print("\n💡 改进建议:")
                for suggestion in final_result["improvement_suggestions"]:
                    print(f"   - {suggestion}")
                
                print("\n📄 项目总结:")
                print("-" * 40)
                print(final_result["project_summary"])
                print("-" * 40)
            else:
                print("\n❌ 项目执行失败")
                print(f"错误信息: {result.get('error', '未知错误')}")
            
        except Exception as e:
            print(f"❌ 项目执行异常: {str(e)}")
        
        if i < len(test_projects):
            input("\n按回车继续下一个项目...")


def interactive_multi_agent_demo():
    """
    交互式多智能体协作演示
    
    允许用户输入自定义项目需求
    """
    print("\n🎯 交互式多智能体协作演示")
    print("=" * 50)
    print("可用的智能体角色:")
    print("- 项目协调员: 负责任务分配和进度协调")
    print("- 研究专员: 负责信息收集和调研工作")
    print("- 数据分析师: 负责数据分析和建模")
    print("- 内容撰写员: 负责文档和报告撰写")
    print("- 质量审核员: 负责质量检查和审核")
    print("- 执行专员: 负责具体任务执行")
    
    app = create_multi_agent_workflow()
    
    while True:
        print("\n请输入项目需求（输入 'quit' 退出，'help' 查看示例）:")
        project_request = input("> ").strip()
        
        if project_request.lower() in ['quit', 'exit', '退出', 'q']:
            print("👋 感谢使用多智能体协作系统！")
            break
        
        if project_request.lower() in ['help', '帮助', 'h']:
            print("\n📚 项目需求示例:")
            print("- 分析竞争对手的产品策略和市场定位")
            print("- 研究区块链技术在金融领域的应用")
            print("- 设计并实施员工满意度调查")
            print("- 分析客户流失原因并提出改进方案")
            print("- 制定新产品的市场推广策略")
            continue
        
        if not project_request:
            print("❌ 请输入有效的项目需求")
            continue
        
        print(f"\n🔄 正在处理项目: {project_request}")
        print("-" * 60)
        
        try:
            result = app.invoke({
                "project_request": project_request,
                "agents": app.agents
            })
            
            # 显示详细的执行过程
            if "coordination_plan" in result:
                plan = result["coordination_plan"]
                print(f"\n📋 协调计划:")
                print(f"   - 总任务数: {plan['total_tasks']}")
                print(f"   - 预计完成时间: {plan['estimated_completion'][:19]}")
                print(f"   - 协调策略: {plan['coordination_strategy']}")
            
            if "execution_summary" in result:
                summary = result["execution_summary"]
                print(f"\n⚙️ 执行摘要:")
                print(f"   - 总任务: {summary['total_tasks']}")
                print(f"   - 完成: {summary['completed_tasks']}")
                print(f"   - 失败: {summary['failed_tasks']}")
            
            # 显示最终结果
            if result.get("project_completed", False):
                final_result = result["final_result"]
                
                print(f"\n✅ 项目执行完成")
                print(f"\n📊 性能指标:")
                metrics = final_result["project_metrics"]
                print(f"   - 成功率: {metrics['success_rate']:.1f}%")
                print(f"   - 执行时间: {metrics['total_execution_time']:.2f} 小时")
                print(f"   - 智能体利用率: {metrics['agent_utilization']} 个")
                
                print(f"\n🤖 智能体工作分配:")
                for role, results in final_result["results_by_role"].items():
                    print(f"   - {role.value}: 完成 {len(results)} 个任务")
                    for result_item in results[:1]:  # 显示第一个任务结果
                        print(f"     · {result_item['task']}: {result_item['result'][:60]}...")
                
                print(f"\n💡 系统建议:")
                for suggestion in final_result["improvement_suggestions"]:
                    print(f"   - {suggestion}")
                
                print(f"\n📄 项目总结:")
                print("=" * 50)
                print(final_result["project_summary"])
                print("=" * 50)
            else:
                print(f"\n❌ 项目执行未完成")
                print(f"状态: {result.get('current_phase', '未知阶段')}")
            
        except Exception as e:
            print(f"❌ 项目执行异常: {str(e)}")


if __name__ == "__main__":
    print("LangGraph多智能体协作演示")
    print("=" * 50)
    
    print("\n请选择演示模式:")
    print("1. 自动演示（测试预设项目）")
    print("2. 交互式演示（输入自定义项目）")
    
    choice = input("请输入选择 (1/2): ").strip()
    
    if choice == "1":
        run_multi_agent_demo()
    elif choice == "2":
        interactive_multi_agent_demo()
    else:
        print("❌ 无效选择，运行自动演示")
        run_multi_agent_demo()