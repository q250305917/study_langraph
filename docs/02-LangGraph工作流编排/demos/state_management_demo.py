#!/usr/bin/env python3
"""
LangGraph状态管理演示

本文件演示了如何使用LangGraph进行状态管理，包括：
1. 状态定义和初始化
2. 状态传递和更新
3. 状态持久化
4. 复杂状态操作

作者: LangChain学习教程
创建时间: 2024年1月
"""

import os
import json
import time
from typing import Dict, Any, List, Optional, TypedDict
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage
from dataclasses import dataclass, asdict
from datetime import datetime


class ConversationState(TypedDict):
    """
    对话状态类型定义
    
    定义了对话过程中需要维护的所有状态信息
    """
    user_id: str
    session_id: str
    conversation_history: List[Dict[str, str]]
    user_profile: Dict[str, Any]
    current_topic: str
    mood_score: float
    preferences: Dict[str, Any]
    context_memory: List[str]
    last_update: str
    step_count: int


@dataclass
class UserProfile:
    """
    用户档案数据类
    
    存储用户的基本信息和偏好
    """
    name: str = ""
    age: Optional[int] = None
    interests: List[str] = None
    communication_style: str = "friendly"
    expertise_areas: List[str] = None
    learning_goals: List[str] = None
    
    def __post_init__(self):
        if self.interests is None:
            self.interests = []
        if self.expertise_areas is None:
            self.expertise_areas = []
        if self.learning_goals is None:
            self.learning_goals = []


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


def initialize_state(state: ConversationState) -> ConversationState:
    """
    状态初始化节点
    
    初始化对话状态和用户档案
    
    Args:
        state: 输入状态
        
    Returns:
        ConversationState: 初始化后的状态
    """
    print("🔄 初始化对话状态...")
    
    # 如果是新会话，初始化基本状态
    if not state.get("session_id"):
        state["session_id"] = f"session_{int(time.time())}"
        state["user_id"] = state.get("user_id", "anonymous_user")
        state["conversation_history"] = []
        state["current_topic"] = "general"
        state["mood_score"] = 0.5
        state["preferences"] = {}
        state["context_memory"] = []
        state["step_count"] = 0
    
    # 初始化用户档案
    if not state.get("user_profile"):
        default_profile = UserProfile()
        state["user_profile"] = asdict(default_profile)
    
    # 更新时间戳
    state["last_update"] = datetime.now().isoformat()
    state["step_count"] += 1
    
    print(f"✅ 状态初始化完成 - 会话ID: {state['session_id']}")
    print(f"📊 当前步骤: {state['step_count']}")
    
    return state


def analyze_user_input(state: ConversationState) -> ConversationState:
    """
    用户输入分析节点
    
    分析用户输入并更新相关状态
    
    Args:
        state: 当前状态
        
    Returns:
        ConversationState: 更新后的状态
    """
    user_input = state.get("current_input", "")
    if not user_input:
        return state
    
    print(f"🔍 分析用户输入: {user_input[:50]}...")
    
    llm = setup_llm()
    if not llm:
        return state
    
    # 分析用户输入的意图和情感
    analysis_prompt = f"""
    请分析以下用户输入，返回JSON格式的分析结果：
    
    用户输入: {user_input}
    
    请分析：
    {{
        "intent": "用户意图（询问、请求、闲聊、抱怨等）",
        "topic": "主要话题",
        "mood": "情绪评分（0-1，0=消极，1=积极）",
        "complexity": "复杂度（simple/medium/complex）",
        "keywords": ["关键词列表"],
        "requires_memory": "是否需要记住这次对话（true/false）"
    }}
    """
    
    try:
        response = llm.invoke([HumanMessage(content=analysis_prompt)])
        analysis_result = json.loads(response.content)
        
        # 更新状态
        state["current_topic"] = analysis_result.get("topic", state["current_topic"])
        state["mood_score"] = float(analysis_result.get("mood", state["mood_score"]))
        
        # 添加到对话历史
        state["conversation_history"].append({
            "timestamp": datetime.now().isoformat(),
            "type": "user",
            "content": user_input,
            "analysis": analysis_result
        })
        
        # 如果需要记住，添加到上下文记忆
        if analysis_result.get("requires_memory", False):
            state["context_memory"].append(user_input)
            # 保持记忆列表不超过10条
            if len(state["context_memory"]) > 10:
                state["context_memory"] = state["context_memory"][-10:]
        
        # 更新用户偏好（基于关键词）
        keywords = analysis_result.get("keywords", [])
        for keyword in keywords:
            if keyword in state["preferences"]:
                state["preferences"][keyword] += 1
            else:
                state["preferences"][keyword] = 1
        
        state["last_update"] = datetime.now().isoformat()
        state["step_count"] += 1
        
        print(f"📈 情绪评分: {state['mood_score']:.2f}")
        print(f"🎯 当前话题: {state['current_topic']}")
        print(f"🧠 记忆条目: {len(state['context_memory'])}")
        
    except Exception as e:
        print(f"❌ 输入分析失败: {e}")
        # 添加基本记录
        state["conversation_history"].append({
            "timestamp": datetime.now().isoformat(),
            "type": "user",
            "content": user_input,
            "analysis": {"error": str(e)}
        })
    
    return state


def update_user_profile(state: ConversationState) -> ConversationState:
    """
    用户档案更新节点
    
    根据对话内容更新用户档案
    
    Args:
        state: 当前状态
        
    Returns:
        ConversationState: 更新后的状态
    """
    print("👤 更新用户档案...")
    
    llm = setup_llm()
    if not llm:
        return state
    
    # 获取最近的对话历史
    recent_history = state["conversation_history"][-5:] if state["conversation_history"] else []
    history_text = "\n".join([f"{msg['type']}: {msg['content']}" for msg in recent_history])
    
    current_profile = state["user_profile"]
    
    profile_update_prompt = f"""
    基于以下对话历史，更新用户档案信息：
    
    对话历史:
    {history_text}
    
    当前用户档案:
    {json.dumps(current_profile, ensure_ascii=False, indent=2)}
    
    请返回更新后的用户档案JSON，包含：
    {{
        "name": "用户姓名（如果提到）",
        "age": "年龄（如果提到）",
        "interests": ["兴趣爱好列表"],
        "communication_style": "沟通风格（formal/casual/friendly等）",
        "expertise_areas": ["专业领域"],
        "learning_goals": ["学习目标"]
    }}
    
    只更新有新信息的字段，保持其他字段不变。
    """
    
    try:
        response = llm.invoke([HumanMessage(content=profile_update_prompt)])
        updated_profile = json.loads(response.content)
        
        # 合并更新档案
        for key, value in updated_profile.items():
            if value and value != current_profile.get(key):
                if isinstance(value, list):
                    # 对于列表类型，合并去重
                    existing_list = current_profile.get(key, [])
                    combined_list = list(set(existing_list + value))
                    state["user_profile"][key] = combined_list
                else:
                    state["user_profile"][key] = value
        
        state["last_update"] = datetime.now().isoformat()
        state["step_count"] += 1
        
        print(f"✅ 用户档案已更新")
        print(f"🎯 兴趣: {', '.join(state['user_profile'].get('interests', [])[:3])}")
        
    except Exception as e:
        print(f"❌ 档案更新失败: {e}")
    
    return state


def generate_response(state: ConversationState) -> ConversationState:
    """
    响应生成节点
    
    基于当前状态生成个性化响应
    
    Args:
        state: 当前状态
        
    Returns:
        ConversationState: 包含响应的状态
    """
    print("💬 生成个性化响应...")
    
    llm = setup_llm()
    if not llm:
        state["current_response"] = "抱歉，我现在无法回应。"
        return state
    
    user_input = state.get("current_input", "")
    user_profile = state["user_profile"]
    context_memory = state["context_memory"]
    mood_score = state["mood_score"]
    current_topic = state["current_topic"]
    
    response_prompt = f"""
    作为一个智能助手，请基于以下信息生成个性化响应：
    
    用户输入: {user_input}
    
    用户档案:
    - 兴趣: {', '.join(user_profile.get('interests', []))}
    - 沟通风格: {user_profile.get('communication_style', 'friendly')}
    - 专业领域: {', '.join(user_profile.get('expertise_areas', []))}
    - 学习目标: {', '.join(user_profile.get('learning_goals', []))}
    
    上下文记忆: {'; '.join(context_memory[-3:]) if context_memory else '无'}
    
    当前话题: {current_topic}
    用户情绪评分: {mood_score:.2f} (0=消极, 1=积极)
    
    请生成一个个性化、有帮助且符合用户沟通风格的响应。
    如果用户情绪较低，请给予更多关怀和支持。
    """
    
    try:
        response = llm.invoke([HumanMessage(content=response_prompt)])
        generated_response = response.content
        
        # 添加响应到对话历史
        state["conversation_history"].append({
            "timestamp": datetime.now().isoformat(),
            "type": "assistant",
            "content": generated_response,
            "context": {
                "topic": current_topic,
                "mood_score": mood_score,
                "profile_used": True
            }
        })
        
        state["current_response"] = generated_response
        state["last_update"] = datetime.now().isoformat()
        state["step_count"] += 1
        
        print(f"✅ 响应生成完成")
        print(f"📝 响应长度: {len(generated_response)} 字符")
        
    except Exception as e:
        print(f"❌ 响应生成失败: {e}")
        state["current_response"] = "抱歉，我遇到了一些问题，请稍后再试。"
    
    return state


def save_state(state: ConversationState) -> ConversationState:
    """
    状态保存节点
    
    将当前状态保存到文件（模拟持久化）
    
    Args:
        state: 当前状态
        
    Returns:
        ConversationState: 状态（添加保存信息）
    """
    print("💾 保存对话状态...")
    
    try:
        # 创建保存目录
        save_dir = "/tmp/langgraph_states"
        os.makedirs(save_dir, exist_ok=True)
        
        # 保存状态到文件
        session_id = state["session_id"]
        save_path = f"{save_dir}/{session_id}.json"
        
        # 准备保存的数据（移除不需要保存的临时字段）
        save_data = dict(state)
        save_data.pop("current_input", None)
        save_data.pop("current_response", None)
        
        with open(save_path, 'w', encoding='utf-8') as f:
            json.dump(save_data, f, ensure_ascii=False, indent=2)
        
        state["save_path"] = save_path
        state["last_save"] = datetime.now().isoformat()
        
        print(f"✅ 状态已保存到: {save_path}")
        
    except Exception as e:
        print(f"❌ 状态保存失败: {e}")
        state["save_error"] = str(e)
    
    return state


def load_state(session_id: str) -> Optional[ConversationState]:
    """
    加载保存的状态
    
    从文件加载之前保存的对话状态
    
    Args:
        session_id: 会话ID
        
    Returns:
        Optional[ConversationState]: 加载的状态或None
    """
    try:
        save_path = f"/tmp/langgraph_states/{session_id}.json"
        
        if os.path.exists(save_path):
            with open(save_path, 'r', encoding='utf-8') as f:
                loaded_state = json.load(f)
            
            print(f"✅ 状态已从 {save_path} 加载")
            return loaded_state
        else:
            print(f"⚠️  未找到会话 {session_id} 的保存状态")
            return None
            
    except Exception as e:
        print(f"❌ 状态加载失败: {e}")
        return None


def create_stateful_workflow():
    """
    创建状态管理工作流
    
    构建一个完整的状态管理工作流
    
    Returns:
        CompiledGraph: 编译后的工作流图
    """
    # 创建状态图
    workflow = StateGraph(ConversationState)
    
    # 添加节点
    workflow.add_node("initialize", initialize_state)
    workflow.add_node("analyze_input", analyze_user_input)
    workflow.add_node("update_profile", update_user_profile)
    workflow.add_node("generate_response", generate_response)
    workflow.add_node("save_state", save_state)
    
    # 设置入口点
    workflow.set_entry_point("initialize")
    
    # 连接节点
    workflow.add_edge("initialize", "analyze_input")
    workflow.add_edge("analyze_input", "update_profile")
    workflow.add_edge("update_profile", "generate_response")
    workflow.add_edge("generate_response", "save_state")
    workflow.add_edge("save_state", END)
    
    # 编译工作流
    app = workflow.compile()
    
    return app


def run_state_management_demo():
    """
    运行状态管理演示
    
    演示完整的状态管理流程
    """
    print("🚀 状态管理工作流演示")
    print("=" * 50)
    
    app = create_stateful_workflow()
    
    # 模拟多轮对话
    conversation_inputs = [
        "你好，我是张三，我对人工智能很感兴趣",
        "我想学习机器学习，你能推荐一些资源吗？",
        "我有编程基础，主要用Python",
        "最近工作压力很大，感觉有点焦虑",
        "谢谢你的建议，我会试试的"
    ]
    
    # 初始状态
    current_state = {
        "user_id": "user_123",
        "current_input": ""
    }
    
    for i, user_input in enumerate(conversation_inputs, 1):
        print(f"\n🔄 第 {i} 轮对话")
        print("-" * 30)
        print(f"👤 用户: {user_input}")
        
        # 设置当前输入
        current_state["current_input"] = user_input
        
        try:
            # 执行工作流
            result = app.invoke(current_state)
            
            # 显示响应
            response = result.get("current_response", "无响应")
            print(f"🤖 助手: {response}")
            
            # 显示状态信息
            print(f"\n📊 状态信息:")
            print(f"   话题: {result.get('current_topic', '未知')}")
            print(f"   情绪: {result.get('mood_score', 0):.2f}")
            print(f"   步骤: {result.get('step_count', 0)}")
            print(f"   记忆: {len(result.get('context_memory', []))} 条")
            
            # 更新状态用于下一轮
            current_state = result
            
        except Exception as e:
            print(f"❌ 对话处理失败: {e}")
            break
    
    # 显示最终状态摘要
    print("\n📋 最终状态摘要")
    print("=" * 30)
    print(f"会话ID: {current_state.get('session_id', '未知')}")
    print(f"总步骤数: {current_state.get('step_count', 0)}")
    print(f"对话轮数: {len(current_state.get('conversation_history', []))}")
    
    user_profile = current_state.get('user_profile', {})
    print(f"\n👤 用户档案:")
    print(f"   兴趣: {', '.join(user_profile.get('interests', []))}")
    print(f"   专业领域: {', '.join(user_profile.get('expertise_areas', []))}")
    print(f"   学习目标: {', '.join(user_profile.get('learning_goals', []))}")
    
    preferences = current_state.get('preferences', {})
    if preferences:
        top_preferences = sorted(preferences.items(), key=lambda x: x[1], reverse=True)[:5]
        print(f"\n🎯 偏好关键词: {', '.join([f'{k}({v})' for k, v in top_preferences])}")


def interactive_state_demo():
    """
    交互式状态管理演示
    
    允许用户进行真实对话并观察状态变化
    """
    print("\n🎯 交互式状态管理演示")
    print("=" * 50)
    print("系统会记住我们的对话并学习您的偏好")
    
    app = create_stateful_workflow()
    
    # 询问是否加载已有会话
    print("\n是否要加载已有会话？")
    load_choice = input("输入会话ID（或按回车创建新会话）: ").strip()
    
    if load_choice:
        loaded_state = load_state(load_choice)
        if loaded_state:
            current_state = loaded_state
            print(f"✅ 已加载会话: {load_choice}")
        else:
            current_state = {"user_id": "interactive_user"}
            print("🆕 创建新会话")
    else:
        current_state = {"user_id": "interactive_user"}
        print("🆕 创建新会话")
    
    while True:
        print("\n请输入您的消息（输入 'quit' 退出，'status' 查看状态）:")
        user_input = input("> ").strip()
        
        if user_input.lower() in ['quit', 'exit', '退出', 'q']:
            print("👋 感谢使用！会话已保存。")
            break
        
        if user_input.lower() == 'status':
            # 显示当前状态
            print("\n📊 当前状态:")
            print(f"会话ID: {current_state.get('session_id', '未设置')}")
            print(f"步骤数: {current_state.get('step_count', 0)}")
            print(f"话题: {current_state.get('current_topic', '未知')}")
            print(f"情绪: {current_state.get('mood_score', 0):.2f}")
            print(f"记忆条目: {len(current_state.get('context_memory', []))}")
            continue
            
        if not user_input:
            print("❌ 请输入有效消息")
            continue
        
        # 设置当前输入
        current_state["current_input"] = user_input
        
        try:
            # 执行工作流
            result = app.invoke(current_state)
            
            # 显示响应
            response = result.get("current_response", "无响应")
            print(f"\n🤖 助手: {response}")
            
            # 显示简要状态
            mood = result.get('mood_score', 0)
            topic = result.get('current_topic', '未知')
            print(f"\n💭 [话题: {topic} | 情绪: {mood:.2f} | 步骤: {result.get('step_count', 0)}]")
            
            # 更新状态
            current_state = result
            
        except Exception as e:
            print(f"❌ 处理失败: {e}")


if __name__ == "__main__":
    print("LangGraph状态管理演示")
    print("=" * 50)
    
    if not setup_llm():
        print("❌ 环境配置失败，请检查API密钥设置")
        exit(1)
    
    print("\n请选择演示模式:")
    print("1. 自动演示（模拟多轮对话）")
    print("2. 交互式演示（真实对话）")
    
    choice = input("请输入选择 (1/2): ").strip()
    
    if choice == "1":
        run_state_management_demo()
    elif choice == "2":
        interactive_state_demo()
    else:
        print("❌ 无效选择，运行自动演示")
        run_state_management_demo()