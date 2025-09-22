#!/usr/bin/env python3
"""
LangChain 提示工程演示

展示如何使用LangChain进行高效的提示工程
"""

import os
from langchain.llms import OpenAI
from langchain.chat_models import ChatOpenAI
from langchain.prompts import PromptTemplate, ChatPromptTemplate
from langchain.prompts import FewShotPromptTemplate
from langchain.schema import HumanMessage, SystemMessage
from langchain.output_parsers import PydanticOutputParser, OutputFixingParser
from pydantic import BaseModel, Field
from typing import List


class ProductReview(BaseModel):
    """
    产品评价数据模型
    
    用于结构化输出解析
    """
    product_name: str = Field(description="产品名称")
    rating: int = Field(description="评分（1-5）", ge=1, le=5)
    pros: List[str] = Field(description="优点列表")
    cons: List[str] = Field(description="缺点列表")
    recommendation: bool = Field(description="是否推荐")


def setup_environment():
    """
    设置环境变量
    """
    if not os.getenv("OPENAI_API_KEY"):
        print("⚠️  请设置 OPENAI_API_KEY 环境变量")
        return False
    return True


def basic_prompt_template_demo():
    """
    基础提示模板演示
    
    展示如何使用PromptTemplate
    """
    print("📝 基础提示模板演示")
    print("=" * 40)
    
    try:
        # 创建LLM实例
        llm = OpenAI(temperature=0.7)
        
        # 创建提示模板
        template = """
        你是一个专业的{role}。
        请为{target_audience}写一篇关于{topic}的{content_type}。
        
        要求：
        - 长度约{length}字
        - 语言风格：{style}
        - 包含实际例子
        
        主题：{topic}
        """
        
        prompt = PromptTemplate(
            input_variables=["role", "target_audience", "topic", "content_type", "length", "style"],
            template=template
        )
        
        # 格式化提示
        formatted_prompt = prompt.format(
            role="技术写作专家",
            target_audience="初学者",
            topic="Python装饰器",
            content_type="教程",
            length="500",
            style="简洁易懂"
        )
        
        print("生成的提示：")
        print(formatted_prompt)
        print("\n" + "-" * 40)
        
        # 获取响应
        response = llm(formatted_prompt)
        print("AI响应：")
        print(response.strip())
        
    except Exception as e:
        print(f"❌ 错误: {str(e)}")


def chat_prompt_template_demo():
    """
    聊天提示模板演示
    
    展示如何使用ChatPromptTemplate
    """
    print("\n💬 聊天提示模板演示")
    print("=" * 40)
    
    try:
        # 创建聊天模型
        chat = ChatOpenAI(model_name="gpt-3.5-turbo", temperature=0.3)
        
        # 创建聊天提示模板
        chat_template = ChatPromptTemplate.from_messages([
            ("system", "你是一个专业的{domain}顾问，具有{years}年的经验。你的回答应该专业、准确且实用。"),
            ("human", "我遇到了以下问题：{problem}\n\n请提供详细的解决方案和建议。")
        ])
        
        # 格式化消息
        messages = chat_template.format_messages(
            domain="软件开发",
            years="10",
            problem="我的Python项目中出现了内存泄漏，程序运行一段时间后内存使用量持续增长"
        )
        
        print("生成的消息：")
        for msg in messages:
            print(f"{msg.__class__.__name__}: {msg.content}")
        print("\n" + "-" * 40)
        
        # 获取响应
        response = chat(messages)
        print("AI响应：")
        print(response.content)
        
    except Exception as e:
        print(f"❌ 错误: {str(e)}")


def few_shot_prompt_demo():
    """
    少样本提示演示
    
    展示如何使用FewShotPromptTemplate
    """
    print("\n🎯 少样本提示演示")
    print("=" * 40)
    
    try:
        llm = OpenAI(temperature=0.3)
        
        # 定义示例
        examples = [
            {
                "input": "我今天很开心，因为完成了一个重要项目。",
                "output": "情感：积极\n原因：完成重要项目\n情感强度：高"
            },
            {
                "input": "天气不好，心情有点低落。",
                "output": "情感：消极\n原因：天气影响\n情感强度：中"
            },
            {
                "input": "今天是普通的一天，没什么特别的。",
                "output": "情感：中性\n原因：日常状态\n情感强度：低"
            }
        ]
        
        # 创建示例模板
        example_template = """
        输入：{input}
        输出：{output}
        """
        
        example_prompt = PromptTemplate(
            input_variables=["input", "output"],
            template=example_template
        )
        
        # 创建少样本提示模板
        few_shot_prompt = FewShotPromptTemplate(
            examples=examples,
            example_prompt=example_prompt,
            prefix="请分析以下文本的情感倾向：\n",
            suffix="\n输入：{input}\n输出：",
            input_variables=["input"]
        )
        
        # 测试输入
        test_input = "刚刚收到了心仪公司的offer，太激动了！"
        
        # 格式化提示
        formatted_prompt = few_shot_prompt.format(input=test_input)
        
        print("生成的少样本提示：")
        print(formatted_prompt)
        print("\n" + "-" * 40)
        
        # 获取响应
        response = llm(formatted_prompt)
        print("AI响应：")
        print(response.strip())
        
    except Exception as e:
        print(f"❌ 错误: {str(e)}")


def structured_output_demo():
    """
    结构化输出演示
    
    展示如何使用输出解析器
    """
    print("\n🏗️ 结构化输出演示")
    print("=" * 40)
    
    try:
        llm = OpenAI(temperature=0.3)
        
        # 创建输出解析器
        parser = PydanticOutputParser(pydantic_object=ProductReview)
        
        # 创建带有格式说明的提示模板
        template = """
        请分析以下产品评价并提取关键信息：
        
        评价内容：{review_text}
        
        {format_instructions}
        """
        
        prompt = PromptTemplate(
            template=template,
            input_variables=["review_text"],
            partial_variables={"format_instructions": parser.get_format_instructions()}
        )
        
        # 测试评价
        review_text = """
        我买了这款无线耳机已经用了一个月了。音质非常棒，低音效果特别好，
        而且降噪功能很实用。电池续航也不错，可以用一整天。
        不过价格有点贵，而且有时候连接会不太稳定。
        总的来说还是很满意的，会推荐给朋友。我给4分。
        """
        
        # 格式化提示
        formatted_prompt = prompt.format(review_text=review_text)
        
        print("生成的提示（部分）：")
        print(formatted_prompt[:200] + "...")
        print("\n" + "-" * 40)
        
        # 获取响应
        response = llm(formatted_prompt)
        print("原始AI响应：")
        print(response.strip())
        
        # 解析输出
        try:
            parsed_output = parser.parse(response)
            print("\n解析后的结构化数据：")
            print(f"产品名称: {parsed_output.product_name}")
            print(f"评分: {parsed_output.rating}/5")
            print(f"优点: {', '.join(parsed_output.pros)}")
            print(f"缺点: {', '.join(parsed_output.cons)}")
            print(f"推荐: {'是' if parsed_output.recommendation else '否'}")
        except Exception as parse_error:
            print(f"解析错误: {str(parse_error)}")
            print("尝试使用修复解析器...")
            
            # 使用修复解析器
            fixing_parser = OutputFixingParser.from_llm(parser=parser, llm=llm)
            try:
                fixed_output = fixing_parser.parse(response)
                print("修复后的结构化数据：")
                print(f"产品名称: {fixed_output.product_name}")
                print(f"评分: {fixed_output.rating}/5")
                print(f"优点: {', '.join(fixed_output.pros)}")
                print(f"缺点: {', '.join(fixed_output.cons)}")
                print(f"推荐: {'是' if fixed_output.recommendation else '否'}")
            except Exception as fix_error:
                print(f"修复解析也失败: {str(fix_error)}")
        
    except Exception as e:
        print(f"❌ 错误: {str(e)}")


def chain_of_thought_demo():
    """
    思维链提示演示
    
    展示如何使用思维链提示技术
    """
    print("\n🧠 思维链提示演示")
    print("=" * 40)
    
    try:
        llm = OpenAI(temperature=0.3, max_tokens=500)
        
        # 思维链提示模板
        cot_template = """
        请一步步分析以下问题：
        
        问题：{problem}
        
        请按照以下步骤思考：
        1. 理解问题：首先明确问题在问什么
        2. 分析条件：列出所有已知条件
        3. 制定策略：确定解决问题的方法
        4. 逐步求解：按步骤计算或推理
        5. 验证答案：检查答案是否合理
        
        让我们开始：
        """
        
        prompt = PromptTemplate(
            input_variables=["problem"],
            template=cot_template
        )
        
        # 测试问题
        problem = "一个班级有30名学生，其中60%是女生。如果新转来5名男生，那么现在班级中男生的比例是多少？"
        
        # 格式化提示
        formatted_prompt = prompt.format(problem=problem)
        
        print("思维链提示：")
        print(formatted_prompt)
        print("\n" + "-" * 40)
        
        # 获取响应
        response = llm(formatted_prompt)
        print("AI的思维链分析：")
        print(response.strip())
        
    except Exception as e:
        print(f"❌ 错误: {str(e)}")


def role_playing_demo():
    """
    角色扮演提示演示
    
    展示如何使用角色扮演技术
    """
    print("\n🎭 角色扮演提示演示")
    print("=" * 40)
    
    try:
        chat = ChatOpenAI(model_name="gpt-3.5-turbo", temperature=0.7)
        
        # 角色扮演提示
        system_message = SystemMessage(content="""
        你现在是一位经验丰富的职业规划师，名叫李老师。你有以下特点：
        
        背景：
        - 10年人力资源和职业规划经验
        - 帮助过500+人成功转行或晋升
        - 熟悉各行业发展趋势
        
        性格特点：
        - 耐心细致，善于倾听
        - 实用主义，注重可操作性
        - 鼓励但不盲目乐观
        
        沟通风格：
        - 使用温和、专业的语调
        - 会问具体问题了解情况
        - 给出具体可行的建议
        - 偶尔分享相关案例
        
        请始终保持这个角色，用第一人称回答问题。
        """)
        
        user_message = HumanMessage(content="""
        李老师您好，我是一名工作了3年的前端开发工程师，
        最近对AI和机器学习很感兴趣，想要转行做AI工程师。
        但是我没有相关背景，不知道该如何开始，您能给我一些建议吗？
        """)
        
        messages = [system_message, user_message]
        
        print("角色设定：职业规划师李老师")
        print(f"用户咨询：{user_message.content}")
        print("\n" + "-" * 40)
        
        # 获取响应
        response = chat(messages)
        print("李老师的回复：")
        print(response.content)
        
    except Exception as e:
        print(f"❌ 错误: {str(e)}")


def main():
    """
    主函数
    
    运行所有提示工程演示
    """
    print("🚀 LangChain 提示工程演示")
    print("=" * 60)
    
    # 检查环境设置
    if not setup_environment():
        print("\n💡 提示：")
        print("1. 设置环境变量: export OPENAI_API_KEY='your-key'")
        print("2. 重新运行此脚本")
        return
    
    print("✅ 环境检查通过\n")
    
    # 运行各种提示工程演示
    basic_prompt_template_demo()
    chat_prompt_template_demo()
    few_shot_prompt_demo()
    structured_output_demo()
    chain_of_thought_demo()
    role_playing_demo()
    
    print("\n🎉 提示工程演示完成！")
    print("\n📚 学习要点：")
    print("- 提示模板让提示词更加结构化和可复用")
    print("- 少样本学习可以提高AI的任务理解能力")
    print("- 结构化输出让AI响应更容易处理")
    print("- 思维链提示提高复杂推理能力")
    print("- 角色扮演让AI更有个性和专业性")


if __name__ == "__main__":
    main()