"""
Code Analyzer Agent - 基于 LangGraph 的智能代码分析 Agent
"""

import json
import logging
from typing import Dict, Any, List, Optional, TypedDict, Annotated
from pathlib import Path

from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI
LANGGRAPH_AVAILABLE = True

from ..tools.bash_tools import create_bash_tools


# 设置模块级别的日志记录器
logger = logging.getLogger(__name__)


class CodeAnalysisState(TypedDict):
    """代码分析 Agent 状态定义"""
    messages: Annotated[List[BaseMessage], add_messages] if LANGGRAPH_AVAILABLE else List
    workspace_path: str
    analysis_results: Dict[str, Any]
    tool_results: List[Dict[str, Any]]
    iteration_count: int
    is_complete: bool
    next_action: str


class CodeAnalyzerAgent:
    """基于 LangGraph 的代码分析 Agent"""
    
    def __init__(self, workspace_path: str, openai_api_key: Optional[str] = None, **llm_kwargs):
        """初始化代码分析 Agent
        
        Args:
            workspace_path: 工作空间路径
            openai_api_key: OpenAI API密钥
            **llm_kwargs: LLM模型参数
        """
        self.workspace_path = Path(workspace_path)
        
        if not LANGGRAPH_AVAILABLE:
            logger.warning("LangGraph 不可用，将使用简化模式")
            self.llm = None
            self.tools = []
            self.graph = None
            return
        
        # 如果没有 API key，不初始化 LLM 和 graph
        if not openai_api_key:
            logger.warning("未提供 API Key，将使用简化分析模式")
            self.llm = None
            self.tools = []
            self.graph = None
            return
        
        try:
            # 初始化 LLM
            self.llm = ChatOpenAI(
                base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
                api_key=openai_api_key,
                model=llm_kwargs.get("model", "qwen-plus"),
                temperature=llm_kwargs.get("temperature", 0.1),
                max_tokens=llm_kwargs.get("max_tokens", 8192),
            )
            
            # 创建工具
            self.tools = create_bash_tools(str(workspace_path))
            
            # 构建工作流图
            self.graph = self._build_graph()
            
        except Exception as e:
            logger.error("LLM 初始化失败: %s，将使用简化分析模式", str(e))
            self.llm = None
            self.tools = []
            self.graph = None
    
    def _build_graph(self) -> StateGraph:
        """构建 LangGraph 工作流"""
        graph = StateGraph(CodeAnalysisState)
        
        # 添加节点
        graph.add_node("planner", self._planner_node)
        graph.add_node("executor", self._executor_node)
        graph.add_node("analyzer", self._analyzer_node)
        graph.add_node("summarizer", self._summarizer_node)
        
        # 添加边
        graph.set_entry_point("planner")
        graph.add_edge("planner", "executor")
        graph.add_conditional_edges(
            "executor",
            self._should_continue_execution,
            {
                "continue": "executor",
                "analyze": "analyzer"
            }
        )
        graph.add_edge("analyzer", "summarizer")
        graph.add_edge("summarizer", END)
        
        return graph.compile()
    
    def _planner_node(self, state: CodeAnalysisState) -> CodeAnalysisState:
        """规划节点 - 制定代码分析计划"""
        logger.info("开始制定代码分析计划")
        
        system_prompt = """你是一个专业的代码分析专家。你的任务是分析给定工作空间中的代码质量、结构和潜在问题。

你有以下工具可以使用：
1. bash_executor - 执行 bash 命令来探索和分析代码
2. code_search - 搜索代码中的特定模式
3. file_analysis - 分析具体文件内容

请制定一个系统性的代码分析计划，包括：
1. 代码结构分析 (目录结构、文件组织)
2. 代码质量检查 (代码行数、复杂度、注释覆盖率)
3. 依赖关系分析 (import/require 关系)
4. 潜在问题识别 (代码异味、安全问题)
5. 技术栈识别 (使用的框架、库等)

开始时先用简单的命令了解工作空间的基本信息。"""
        
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=f"请开始分析工作空间: {self.workspace_path.absolute()}")
        ]
        
        # 使用工具绑定的 LLM
        llm_with_tools = self.llm.bind_tools(self.tools)
        response = llm_with_tools.invoke(messages)
        
        state["messages"].append(response)
        state["next_action"] = "execute"
        state["iteration_count"] = 0
        
        return state
    
    def _executor_node(self, state: CodeAnalysisState) -> CodeAnalysisState:
        """执行节点 - 执行分析任务"""
        last_message = state["messages"][-1]
        
        # 检查是否有工具调用
        if hasattr(last_message, 'tool_calls') and last_message.tool_calls:
            logger.info("检测到 %d 个工具调用，开始执行", len(last_message.tool_calls))
            tool_results = []
            
            from langchain_core.messages import ToolMessage
            
            for tool_call in last_message.tool_calls:
                # 找到对应的工具
                tool_name = tool_call["name"]
                tool_args = tool_call["args"]
                tool_call_id = tool_call["id"]
                
                logger.debug("执行工具: %s，参数: %s", tool_name, tool_args)
                
                tool = next((t for t in self.tools if t.name == tool_name), None)
                if tool:
                    try:
                        result = tool.run(tool_args)
                        logger.debug("工具 %s 执行成功", tool_name)
                        tool_results.append({
                            "tool": tool_name,
                            "args": tool_args,
                            "result": result
                        })
                        
                        # 将结果作为工具消息添加到对话中
                        state["messages"].append(ToolMessage(
                            content=str(result),
                            tool_call_id=tool_call_id
                        ))
                        
                    except Exception as e:
                        error_msg = f"工具执行失败: {str(e)}"
                        logger.error("工具 %s 执行失败: %s", tool_name, str(e))
                        tool_results.append({
                            "tool": tool_name,
                            "args": tool_args,
                            "error": error_msg
                        })
                        
                        # 即使工具执行失败，也要添加响应消息
                        state["messages"].append(ToolMessage(
                            content=error_msg,
                            tool_call_id=tool_call_id
                        ))
                else:
                    # 如果找不到工具，也要添加响应消息
                    error_msg = f"未找到工具: {tool_name}"
                    logger.warning("未找到工具: %s", tool_name)
                    tool_results.append({
                        "tool": tool_name,
                        "args": tool_args,
                        "error": error_msg
                    })
                    
                    state["messages"].append(ToolMessage(
                        content=error_msg,
                        tool_call_id=tool_call_id
                    ))
            
            state["tool_results"].extend(tool_results)
            
            # 验证所有工具调用都有对应的响应
            tool_call_ids = {tc["id"] for tc in last_message.tool_calls}
            response_ids = set()
            
            # 从最后添加的消息中找到所有 ToolMessage 的 tool_call_id
            for i in range(len(tool_results)):
                # 获取刚添加的 ToolMessage
                tool_msg = state["messages"][-(len(tool_results) - i)]
                if hasattr(tool_msg, 'tool_call_id'):
                    response_ids.add(tool_msg.tool_call_id)
            
            # 检查是否有未响应的工具调用
            missing_responses = tool_call_ids - response_ids
            if missing_responses:
                logger.error("发现未响应的工具调用 ID: %s", missing_responses)
                # 为未响应的工具调用添加默认响应
                for missing_id in missing_responses:
                    from langchain_core.messages import ToolMessage
                    state["messages"].append(ToolMessage(
                        content="工具调用处理异常",
                        tool_call_id=missing_id
                    ))
            
            # 检查是否应该继续生成新的响应
            current_iteration = state["iteration_count"]
            tool_call_count = len(state.get("tool_results", []))
            
            # 如果接近限制，就不再让 LLM 生成新的工具调用
            if current_iteration >= 6 or tool_call_count >= 12:
                logger.info("接近执行限制，停止生成新的工具调用 (迭代: %d, 工具: %d)", 
                           current_iteration, tool_call_count)
                from langchain_core.messages import AIMessage
                state["messages"].append(AIMessage(content="工具执行完成，准备进入分析阶段。"))
            else:
                # 继续对话，让 LLM 基于工具结果决定下一步
                try:
                    llm_with_tools = self.llm.bind_tools(self.tools)
                    response = llm_with_tools.invoke(state["messages"])
                    state["messages"].append(response)
                    logger.debug("LLM 响应已添加，类型: %s", type(response).__name__)
                except Exception as e:
                    logger.error("LLM 调用失败: %s", str(e))
                    # 添加一个空的 AI 消息以避免工作流中断
                    from langchain_core.messages import AIMessage
                    state["messages"].append(AIMessage(content="分析过程中遇到问题，继续下一步。"))
        else:
            logger.debug("当前消息没有工具调用")
        
        state["iteration_count"] += 1
        
        return state
    
    def _analyzer_node(self, state: CodeAnalysisState) -> CodeAnalysisState:
        """分析节点 - 深入分析收集到的信息"""
        logger.info("开始深入分析收集到的信息")
        
        analysis_prompt = """基于前面收集到的信息，请进行深入的代码分析：

1. 总结工作空间的整体结构和技术栈
2. 评估代码质量（可维护性、可读性、复杂度）
3. 识别潜在的问题和改进点
4. 提供具体的优化建议
5. 评估项目的健康度和技术债务

请提供结构化的分析报告。"""
        
        state["messages"].append(HumanMessage(content=analysis_prompt))
        
        try:
            response = self.llm.invoke(state["messages"])
            state["messages"].append(response)
            
            # 检查响应是否意外包含工具调用
            if hasattr(response, 'tool_calls') and response.tool_calls:
                logger.warning("分析节点意外收到工具调用，将忽略")
                # 为每个工具调用添加占位响应
                from langchain_core.messages import ToolMessage
                for tool_call in response.tool_calls:
                    state["messages"].append(ToolMessage(
                        content="分析阶段不执行工具调用",
                        tool_call_id=tool_call["id"]
                    ))
            
            # 提取分析结果
            state["analysis_results"]["detailed_analysis"] = response.content
            state["next_action"] = "summarize"
            
        except Exception as e:
            logger.error("分析节点执行失败: %s", str(e))
            # 添加默认分析结果
            from langchain_core.messages import AIMessage
            default_analysis = "由于技术问题，无法完成详细分析。建议检查代码结构和质量。"
            state["messages"].append(AIMessage(content=default_analysis))
            state["analysis_results"]["detailed_analysis"] = default_analysis
            state["next_action"] = "summarize"
        
        return state
    
    def _summarizer_node(self, state: CodeAnalysisState) -> CodeAnalysisState:
        """总结节点 - 生成最终分析报告"""
        logger.info("生成最终分析报告")
        
        summary_prompt = """请基于整个分析过程，生成一个简洁的总结报告，包括：

1. 🏗️ **项目概览**: 技术栈、结构、规模
2. 📊 **代码质量评分**: 整体评估 (1-10分)
3. 🔍 **发现的问题**: 主要问题列表
4. 💡 **改进建议**: 优先级排序的建议
5. 🎯 **下一步行动**: 具体的改进步骤

请用清晰的格式和emoji表情符号来组织报告。"""
        
        state["messages"].append(HumanMessage(content=summary_prompt))
        
        try:
            response = self.llm.invoke(state["messages"])
            state["messages"].append(response)
            
            # 检查响应是否意外包含工具调用
            if hasattr(response, 'tool_calls') and response.tool_calls:
                logger.warning("总结节点意外收到工具调用，将忽略")
                # 为每个工具调用添加占位响应
                from langchain_core.messages import ToolMessage
                for tool_call in response.tool_calls:
                    state["messages"].append(ToolMessage(
                        content="总结阶段不执行工具调用",
                        tool_call_id=tool_call["id"]
                    ))
            
            # 保存最终报告
            state["analysis_results"]["final_report"] = response.content
            state["is_complete"] = True
            
        except Exception as e:
            logger.error("总结节点执行失败: %s", str(e))
            # 添加默认总结报告
            from langchain_core.messages import AIMessage
            default_summary = """
🏗️ **项目概览**: 检测到代码项目，但无法完成详细分析
📊 **代码质量评分**: 无法评估 (技术问题)
🔍 **发现的问题**: 分析过程中遇到技术困难
💡 **改进建议**: 建议检查网络连接和API配置
🎯 **下一步行动**: 重新运行分析或联系技术支持
"""
            state["messages"].append(AIMessage(content=default_summary))
            state["analysis_results"]["final_report"] = default_summary
            state["is_complete"] = True
        
        return state
    
    def _should_continue_execution(self, state: CodeAnalysisState) -> str:
        """决定是否继续执行工具或进入分析阶段"""
        # 首先检查迭代次数限制 - 硬性限制，避免无限循环
        if state["iteration_count"] >= 8:
            logger.info("达到最大迭代次数限制 (8)，强制进入分析阶段")
            return "analyze"
        
        # 检查工具调用次数，避免过度执行工具
        tool_call_count = len(state.get("tool_results", []))
        if tool_call_count >= 15:
            logger.info("工具调用次数达到限制 (15)，进入分析阶段")
            return "analyze"
        
        # 检查最后一条消息是否有工具调用
        last_message = state["messages"][-1]
        has_tool_calls = hasattr(last_message, 'tool_calls') and last_message.tool_calls
        
        if has_tool_calls:
            logger.debug("发现工具调用，继续执行 (迭代: %d, 工具调用: %d)", 
                        state["iteration_count"], tool_call_count)
            return "continue"
        
        # 如果没有工具调用，进入分析阶段
        logger.debug("没有工具调用，进入分析阶段")
        return "analyze"
    
    def analyze_code(self, user_message: str = None) -> Dict[str, Any]:
        """执行代码分析
        
        Args:
            user_message: 用户自定义的分析要求
            
        Returns:
            分析结果字典
        """
        logger.info("开始代码分析，工作空间: %s", self.workspace_path)
        
        # 检查是否有 LLM 实例和 graph（即是否有 API key）
        if not hasattr(self, 'llm') or self.llm is None or self.graph is None:
            logger.info("LLM 不可用，使用简化分析模式")
            fallback_result = self._fallback_analysis(user_message)
            return {
                "success": False,
                "fallback_result": fallback_result
            }
        
        # 初始化状态
        initial_state = {
            "messages": [],
            "workspace_path": str(self.workspace_path),
            "analysis_results": {},
            "tool_results": [],
            "iteration_count": 0,
            "is_complete": False,
            "next_action": "plan"
        }
        
        if user_message:
            initial_state["messages"].append(HumanMessage(content=user_message))
        
        try:
            # 执行工作流
            logger.info("启动 LangGraph 工作流")
            final_state = self.graph.invoke(initial_state, {"recursion_limit": 20})
            
            logger.info("代码分析完成，迭代次数: %d", final_state.get("iteration_count", 0))
            logger.info("工具调用次数: %d", len(final_state.get("tool_results", [])))
            import pickle
            with open("final_state.pickle", "wb") as f:
                pickle.dump(final_state, f)

            
            return {
                "success": True,
                "analysis_results": final_state.get("analysis_results", {}),
                "tool_results": final_state.get("tool_results", []),
                "final_report": final_state.get("analysis_results", {}).get("final_report", "分析完成"),
                "iteration_count": final_state.get("iteration_count", 0)
            }
            
        except Exception as e:
            logger.error("LangGraph 工作流执行失败: %s", str(e))
            logger.info("回退到简化分析模式")
            return {
                "success": False,
                "error": str(e),
                "fallback_result": self._fallback_analysis(user_message)
            }
    
    def _fallback_analysis(self, user_message: str = None) -> Dict[str, Any]:
        """简化分析模式 - 当 LangGraph 不可用时使用"""
        logger.info("使用简化代码分析模式")
        
        results = {
            "workspace_path": str(self.workspace_path),
            "analysis_type": "fallback",
            "findings": []
        }
        
        try:
            # 基本的代码统计
            python_files = list(self.workspace_path.rglob("*.py"))
            js_files = list(self.workspace_path.rglob("*.js")) + list(self.workspace_path.rglob("*.ts"))
            
            results["findings"].append(f"📄 发现 {len(python_files)} 个 Python 文件")
            results["findings"].append(f"📄 发现 {len(js_files)} 个 JavaScript/TypeScript 文件")
            
            # 计算总代码行数
            total_lines = 0
            for py_file in python_files[:10]:  # 限制文件数量
                try:
                    with open(py_file, 'r', encoding='utf-8') as f:
                        lines = len(f.readlines())
                        total_lines += lines
                except:
                    pass
            
            results["findings"].append(f"📊 估计总代码行数: {total_lines}+ 行")
            
            # 检查配置文件
            config_files = []
            for pattern in ["*.toml", "*.json", "*.yaml", "*.yml", "requirements.txt", "package.json"]:
                config_files.extend(list(self.workspace_path.glob(pattern)))
            
            if config_files:
                results["findings"].append(f"⚙️ 发现配置文件: {', '.join([f.name for f in config_files[:5]])}")
            
            results["final_report"] = "\n".join([
                "🏗️ **简化代码分析报告**",
                "",
                *results["findings"],
                "",
                "💡 **建议**: 安装完整依赖以获得详细分析结果"
            ])
            
        except Exception as e:
            results["error"] = str(e)
            results["final_report"] = f"❌ 简化分析失败: {str(e)}"
        
        return results


def create_code_analyzer_agent(workspace_path: str, **kwargs) -> CodeAnalyzerAgent:
    """创建代码分析 Agent 的便捷函数"""
    return CodeAnalyzerAgent(workspace_path=workspace_path, **kwargs)