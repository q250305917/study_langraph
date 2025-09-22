#!/usr/bin/env python3
"""
LangChain 链式操作演示

展示如何使用LangChain构建和组合不同类型的链
"""

import os
from typing import Dict, Any, List
from langchain.llms import OpenAI
from langchain.chat_models import ChatOpenAI
from langchain.prompts import PromptTemplate, ChatPromptTemplate
from langchain.chains import LLMChain, SimpleSequentialChain, SequentialChain
from langchain.chains import TransformChain, LLMRouterChain, MultiPromptChain
from langchain.chains.router import MultiRouteChain
from langchain.chains.router.llm_router import LLMRouterChain, RouterOutputParser
from langchain.chains.router.multi_prompt_prompt import MULTI_PROMPT_ROUTER_TEMPLATE
from langchain.schema import BaseOutputParser
from langchain.schema.runnable import RunnableLambda, RunnablePassthrough
from langchain.schema.runnable import RunnableParallel, RunnableBranch
from langchain.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field


class ProductAnalysis(BaseModel):
    """
    产品分析结果模型
    
    用于结构化产品分析输出
    """
    product_name: str = Field(description="产品名称")
    category: str = Field(description="产品类别")
    target_audience: str = Field(description="目标受众")
    key_features: List[str] = Field(description="主要特性")
    market_potential: str = Field(description="市场潜力评估")


class ChainDemo:
    """
    链式操作演示类
    
    提供各种链式操作的构建和使用示例
    """
    
    def __init__(self):
        """
        初始化链演示
        """
        self.llm = None
        self.chat_model = None
    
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
            
            print("✅ 环境设置完成")
            return True
            
        except Exception as e:
            print(f"❌ 环境设置失败: {str(e)}")
            return False
    
    def simple_chain_demo(self):
        """
        简单链演示
        
        展示基础的LLMChain使用
        """
        print("\n🔗 简单链演示")
        print("=" * 40)
        
        try:
            # 创建提示模板
            template = """
            你是一个创意写作助手。请为以下主题写一个简短的故事开头：
            
            主题：{topic}
            风格：{style}
            长度：约{length}字
            
            故事开头：
            """
            
            prompt = PromptTemplate(
                input_variables=["topic", "style", "length"],
                template=template
            )
            
            # 创建链
            chain = LLMChain(llm=self.llm, prompt=prompt)
            
            # 测试不同输入
            test_cases = [
                {"topic": "时间旅行", "style": "科幻", "length": "200"},
                {"topic": "失落的城市", "style": "冒险", "length": "150"},
                {"topic": "机器人朋友", "style": "温馨", "length": "180"}
            ]
            
            for i, case in enumerate(test_cases, 1):
                print(f"\n--- 测试案例 {i} ---")
                print(f"输入: {case}")
                
                result = chain.run(case)
                print(f"输出: {result.strip()}")
                print("-" * 50)
                
        except Exception as e:
            print(f"❌ 简单链演示失败: {str(e)}")
    
    def sequential_chain_demo(self):
        """
        顺序链演示
        
        展示SimpleSequentialChain和SequentialChain的使用
        """
        print("\n🔄 顺序链演示")
        print("=" * 40)
        
        try:
            # 第一个链：生成产品概念
            concept_template = """
            作为产品经理，请为以下行业设计一个创新的产品概念：
            
            行业：{industry}
            
            请提供：
            1. 产品名称
            2. 核心功能
            3. 目标用户
            
            产品概念：
            """
            
            concept_prompt = PromptTemplate(
                input_variables=["industry"],
                template=concept_template
            )
            concept_chain = LLMChain(llm=self.llm, prompt=concept_prompt, output_key="concept")
            
            # 第二个链：分析市场潜力
            analysis_template = """
            基于以下产品概念，请分析其市场潜力：
            
            产品概念：{concept}
            
            请分析：
            1. 市场规模
            2. 竞争优势
            3. 潜在挑战
            4. 成功概率
            
            市场分析：
            """
            
            analysis_prompt = PromptTemplate(
                input_variables=["concept"],
                template=analysis_template
            )
            analysis_chain = LLMChain(llm=self.llm, prompt=analysis_prompt, output_key="analysis")
            
            # 第三个链：制定营销策略
            marketing_template = """
            基于产品概念和市场分析，制定营销策略：
            
            产品概念：{concept}
            市场分析：{analysis}
            
            请制定：
            1. 目标客户群体
            2. 营销渠道
            3. 定价策略
            4. 推广计划
            
            营销策略：
            """
            
            marketing_prompt = PromptTemplate(
                input_variables=["concept", "analysis"],
                template=marketing_template
            )
            marketing_chain = LLMChain(llm=self.llm, prompt=marketing_prompt, output_key="strategy")
            
            # 创建顺序链
            overall_chain = SequentialChain(
                chains=[concept_chain, analysis_chain, marketing_chain],
                input_variables=["industry"],
                output_variables=["concept", "analysis", "strategy"],
                verbose=True
            )
            
            # 测试
            test_industry = "智能家居"
            print(f"\n🏭 测试行业: {test_industry}")
            print("-" * 50)
            
            result = overall_chain({"industry": test_industry})
            
            print("\n📋 完整结果:")
            print(f"\n🎯 产品概念:\n{result['concept']}")
            print(f"\n📊 市场分析:\n{result['analysis']}")
            print(f"\n📈 营销策略:\n{result['strategy']}")
            
        except Exception as e:
            print(f"❌ 顺序链演示失败: {str(e)}")
    
    def transform_chain_demo(self):
        """
        转换链演示
        
        展示TransformChain的使用
        """
        print("\n🔄 转换链演示")
        print("=" * 40)
        
        try:
            # 文本预处理转换函数
            def preprocess_text(inputs: Dict[str, Any]) -> Dict[str, Any]:
                """
                文本预处理函数
                
                Args:
                    inputs: 输入字典
                    
                Returns:
                    Dict[str, Any]: 处理后的字典
                """
                text = inputs["raw_text"]
                
                # 清理文本
                cleaned_text = text.strip().lower()
                
                # 统计信息
                word_count = len(cleaned_text.split())
                char_count = len(cleaned_text)
                
                return {
                    "cleaned_text": cleaned_text,
                    "word_count": word_count,
                    "char_count": char_count,
                    "original_text": text
                }
            
            # 创建转换链
            preprocess_chain = TransformChain(
                input_variables=["raw_text"],
                output_variables=["cleaned_text", "word_count", "char_count", "original_text"],
                transform=preprocess_text
            )
            
            # 创建分析链
            analysis_template = """
            请分析以下文本：
            
            原始文本：{original_text}
            清理后文本：{cleaned_text}
            字数：{word_count}
            字符数：{char_count}
            
            请提供：
            1. 文本主题
            2. 情感倾向
            3. 语言风格
            4. 改进建议
            
            分析结果：
            """
            
            analysis_prompt = PromptTemplate(
                input_variables=["original_text", "cleaned_text", "word_count", "char_count"],
                template=analysis_template
            )
            
            analysis_chain = LLMChain(llm=self.llm, prompt=analysis_prompt)
            
            # 组合链
            combined_chain = SimpleSequentialChain(
                chains=[preprocess_chain, analysis_chain],
                verbose=True
            )
            
            # 测试文本
            test_texts = [
                "   Hello World! This is a GREAT day for Learning LangChain.   ",
                "人工智能正在改变我们的世界，它带来了无限的可能性和挑战。",
                "The quick brown fox jumps over the lazy dog. This sentence contains every letter of the alphabet!"
            ]
            
            for i, text in enumerate(test_texts, 1):
                print(f"\n--- 测试文本 {i} ---")
                print(f"输入: '{text}'")
                
                result = combined_chain.run(text)
                print(f"分析结果: {result.strip()}")
                print("-" * 50)
                
        except Exception as e:
            print(f"❌ 转换链演示失败: {str(e)}")
    
    def router_chain_demo(self):
        """
        路由链演示
        
        展示MultiPromptChain的使用
        """
        print("\n🚦 路由链演示")
        print("=" * 40)
        
        try:
            # 定义不同领域的提示模板
            physics_template = """
            你是一位物理学专家。请回答以下物理问题：
            
            问题：{input}
            
            请提供详细的科学解释，包括相关的物理定律和公式。
            
            回答：
            """
            
            math_template = """
            你是一位数学专家。请解决以下数学问题：
            
            问题：{input}
            
            请提供详细的解题步骤和数学推理过程。
            
            解答：
            """
            
            history_template = """
            你是一位历史学家。请回答以下历史问题：
            
            问题：{input}
            
            请提供准确的历史信息，包括时间、地点、人物和事件的背景。
            
            回答：
            """
            
            programming_template = """
            你是一位编程专家。请回答以下编程问题：
            
            问题：{input}
            
            请提供代码示例、最佳实践和详细解释。
            
            回答：
            """
            
            # 创建提示信息
            prompt_infos = [
                {
                    "name": "physics",
                    "description": "适合回答物理学相关问题",
                    "prompt_template": physics_template
                },
                {
                    "name": "math",
                    "description": "适合解决数学问题和计算",
                    "prompt_template": math_template
                },
                {
                    "name": "history",
                    "description": "适合回答历史事件和人物相关问题",
                    "prompt_template": history_template
                },
                {
                    "name": "programming",
                    "description": "适合回答编程和软件开发问题",
                    "prompt_template": programming_template
                }
            ]
            
            # 创建目标链
            destination_chains = {}
            for p_info in prompt_infos:
                name = p_info["name"]
                prompt_template = p_info["prompt_template"]
                prompt = PromptTemplate(template=prompt_template, input_variables=["input"])
                chain = LLMChain(llm=self.llm, prompt=prompt)
                destination_chains[name] = chain
            
            # 创建默认链
            default_prompt = PromptTemplate(
                template="我是一个通用助手。关于'{input}'，我会尽力提供帮助，但可能不如专业领域的专家详细。\n\n回答：",
                input_variables=["input"]
            )
            default_chain = LLMChain(llm=self.llm, prompt=default_prompt)
            
            # 创建路由链
            destinations = [f"{p['name']}: {p['description']}" for p in prompt_infos]
            destinations_str = "\n".join(destinations)
            
            router_template = MULTI_PROMPT_ROUTER_TEMPLATE.format(
                destinations=destinations_str
            )
            
            router_prompt = PromptTemplate(
                template=router_template,
                input_variables=["input"],
                output_parser=RouterOutputParser()
            )
            
            router_chain = LLMRouterChain.from_llm(self.llm, router_prompt)
            
            # 创建多提示链
            chain = MultiPromptChain(
                router_chain=router_chain,
                destination_chains=destination_chains,
                default_chain=default_chain,
                verbose=True
            )
            
            # 测试问题
            test_questions = [
                "什么是牛顿第二定律？",
                "如何计算圆的面积？",
                "第二次世界大战是什么时候开始的？",
                "Python中如何创建一个类？",
                "今天天气怎么样？"  # 这个问题会路由到默认链
            ]
            
            for i, question in enumerate(test_questions, 1):
                print(f"\n--- 问题 {i} ---")
                print(f"问题: {question}")
                
                try:
                    result = chain.run(question)
                    print(f"回答: {result.strip()}")
                except Exception as e:
                    print(f"处理失败: {str(e)}")
                
                print("-" * 50)
                
        except Exception as e:
            print(f"❌ 路由链演示失败: {str(e)}")
    
    def lcel_demo(self):
        """
        LCEL (LangChain Expression Language) 演示
        
        展示现代链式操作语法
        """
        print("\n⚡ LCEL 演示")
        print("=" * 40)
        
        try:
            # 基础LCEL链
            print("\n🔗 基础LCEL链:")
            
            prompt = ChatPromptTemplate.from_template(
                "请用{language}语言写一个关于{topic}的{length}字的{style}故事"
            )
            
            # 创建基础链
            basic_chain = prompt | self.chat_model
            
            # 测试基础链
            result = basic_chain.invoke({
                "language": "中文",
                "topic": "友谊",
                "length": "100",
                "style": "温馨"
            })
            
            print(f"基础链结果: {result.content}")
            
            # 并行链演示
            print("\n🔀 并行链演示:")
            
            # 创建多个分析链
            sentiment_prompt = ChatPromptTemplate.from_template(
                "分析以下文本的情感倾向：{text}\n\n情感分析："
            )
            
            summary_prompt = ChatPromptTemplate.from_template(
                "总结以下文本的主要内容：{text}\n\n内容摘要："
            )
            
            keywords_prompt = ChatPromptTemplate.from_template(
                "提取以下文本的关键词：{text}\n\n关键词："
            )
            
            # 创建并行链
            parallel_chain = RunnableParallel(
                sentiment=sentiment_prompt | self.chat_model,
                summary=summary_prompt | self.chat_model,
                keywords=keywords_prompt | self.chat_model
            )
            
            # 测试文本
            test_text = "人工智能技术正在快速发展，它为我们的生活带来了便利，但同时也带来了一些挑战和担忧。我们需要谨慎地应用这项技术，确保它能够造福人类。"
            
            parallel_result = parallel_chain.invoke({"text": test_text})
            
            print(f"情感分析: {parallel_result['sentiment'].content}")
            print(f"内容摘要: {parallel_result['summary'].content}")
            print(f"关键词: {parallel_result['keywords'].content}")
            
            # 条件链演示
            print("\n🔀 条件链演示:")
            
            def route_by_length(inputs):
                """根据文本长度路由"""
                text = inputs["text"]
                if len(text) > 100:
                    return "long"
                else:
                    return "short"
            
            # 创建不同长度的处理链
            long_text_prompt = ChatPromptTemplate.from_template(
                "这是一段较长的文本，请提供详细分析：{text}"
            )
            
            short_text_prompt = ChatPromptTemplate.from_template(
                "这是一段较短的文本，请简要分析：{text}"
            )
            
            # 创建条件链
            conditional_chain = RunnableBranch(
                (lambda x: len(x["text"]) > 100, long_text_prompt | self.chat_model),
                short_text_prompt | self.chat_model
            )
            
            # 测试不同长度的文本
            short_text = "AI很有用。"
            long_text = "人工智能是一个快速发展的领域，它包括机器学习、深度学习、自然语言处理等多个子领域。这些技术正在改变我们的工作方式和生活方式，从自动驾驶汽车到智能助手，AI的应用无处不在。"
            
            print("短文本处理:")
            short_result = conditional_chain.invoke({"text": short_text})
            print(f"结果: {short_result.content}")
            
            print("\n长文本处理:")
            long_result = conditional_chain.invoke({"text": long_text})
            print(f"结果: {long_result.content}")
            
        except Exception as e:
            print(f"❌ LCEL演示失败: {str(e)}")
    
    def custom_chain_demo(self):
        """
        自定义链演示
        
        展示如何创建自定义的复杂链
        """
        print("\n🛠️ 自定义链演示")
        print("=" * 40)
        
        try:
            # 创建产品分析输出解析器
            parser = PydanticOutputParser(pydantic_object=ProductAnalysis)
            
            # 创建产品分析提示
            analysis_prompt = ChatPromptTemplate.from_template(
                """
                作为产品分析专家，请分析以下产品描述：
                
                产品描述：{product_description}
                
                {format_instructions}
                
                请提供结构化的分析结果：
                """
            ).partial(format_instructions=parser.get_format_instructions())
            
            # 创建改进建议提示
            improvement_prompt = ChatPromptTemplate.from_template(
                """
                基于以下产品分析结果，请提供具体的改进建议：
                
                产品分析：{analysis}
                
                请从以下角度提供建议：
                1. 功能改进
                2. 用户体验优化
                3. 市场定位调整
                4. 技术升级方向
                
                改进建议：
                """
            )
            
            # 创建自定义链
            def create_product_analysis_chain():
                """创建产品分析链"""
                
                def parse_analysis(inputs):
                    """解析分析结果"""
                    try:
                        analysis = parser.parse(inputs["raw_analysis"])
                        return {"analysis": analysis}
                    except Exception as e:
                        # 如果解析失败，返回原始文本
                        return {"analysis": inputs["raw_analysis"]}
                
                # 分析链
                analysis_chain = (
                    analysis_prompt 
                    | self.chat_model 
                    | RunnableLambda(lambda x: {"raw_analysis": x.content})
                    | RunnableLambda(parse_analysis)
                )
                
                # 改进建议链
                improvement_chain = (
                    RunnableLambda(lambda x: {"analysis": str(x["analysis"])})
                    | improvement_prompt
                    | self.chat_model
                )
                
                # 组合链
                full_chain = (
                    RunnablePassthrough()
                    | analysis_chain
                    | RunnableParallel(
                        analysis=RunnableLambda(lambda x: x["analysis"]),
                        improvements=improvement_chain
                    )
                )
                
                return full_chain
            
            # 创建并测试自定义链
            custom_chain = create_product_analysis_chain()
            
            # 测试产品描述
            product_descriptions = [
                "一款智能手表，具有健康监测、运动追踪、消息提醒等功能，目标用户是注重健康的年轻人。",
                "在线学习平台，提供编程课程、项目实战、导师指导，面向想要转行进入科技行业的人群。"
            ]
            
            for i, description in enumerate(product_descriptions, 1):
                print(f"\n--- 产品分析 {i} ---")
                print(f"产品描述: {description}")
                
                try:
                    result = custom_chain.invoke({"product_description": description})
                    
                    print(f"\n📊 分析结果:")
                    if isinstance(result["analysis"], ProductAnalysis):
                        analysis = result["analysis"]
                        print(f"产品名称: {analysis.product_name}")
                        print(f"产品类别: {analysis.category}")
                        print(f"目标受众: {analysis.target_audience}")
                        print(f"主要特性: {', '.join(analysis.key_features)}")
                        print(f"市场潜力: {analysis.market_potential}")
                    else:
                        print(f"分析结果: {result['analysis']}")
                    
                    print(f"\n💡 改进建议:")
                    print(result["improvements"].content)
                    
                except Exception as e:
                    print(f"分析失败: {str(e)}")
                
                print("-" * 60)
                
        except Exception as e:
            print(f"❌ 自定义链演示失败: {str(e)}")


def main():
    """
    主函数
    
    运行链式操作演示
    """
    print("🚀 LangChain 链式操作演示")
    print("=" * 60)
    
    # 创建链演示实例
    chain_demo = ChainDemo()
    
    # 设置环境
    if not chain_demo.setup_environment():
        print("\n💡 提示：")
        print("1. 设置环境变量: export OPENAI_API_KEY='your-key'")
        print("2. 重新运行此脚本")
        return
    
    # 运行各种链演示
    chain_demo.simple_chain_demo()
    chain_demo.sequential_chain_demo()
    chain_demo.transform_chain_demo()
    chain_demo.router_chain_demo()
    chain_demo.lcel_demo()
    chain_demo.custom_chain_demo()
    
    print("\n🎉 链式操作演示完成！")
    print("\n📚 学习要点：")
    print("- 简单链适合单一任务处理")
    print("- 顺序链可以组合多个步骤")
    print("- 转换链用于数据预处理")
    print("- 路由链根据输入选择不同处理路径")
    print("- LCEL提供现代化的链式语法")
    print("- 自定义链可以实现复杂的业务逻辑")


if __name__ == "__main__":
    main()