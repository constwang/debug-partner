"""
Observer Agent - 基于 LangGraph 的智能问题分析 Agent
"""

import json
from typing import Dict, Any, List, Optional, TypedDict, Annotated
from pathlib import Path

try:
    from langgraph.graph import StateGraph, END
    from langgraph.graph.message import add_messages
    from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
    from langchain_core.language_models import BaseChatModel
    from langchain_core.tools import BaseTool
    LANGGRAPH_AVAILABLE = True
except ImportError:
    LANGGRAPH_AVAILABLE = False
    StateGraph = object
    END = "END"
    BaseMessage = object
    HumanMessage = object
    AIMessage = object
    SystemMessage = object
    BaseChatModel = object
    BaseTool = object
    TypedDict = dict
    Annotated = lambda x, y: x

from ..models.state import DebugState, DebugTask, ProblemContext
from ..tools.bash_tools import create_bash_tools
from ..tools.confirmation_tools import create_confirmation_tools
from ..analyzers.llm_analyzer import LLMAnalyzer


class AgentState(TypedDict):
    """Agent 状态定义"""
    messages: Annotated[List[BaseMessage], add_messages] if LANGGRAPH_AVAILABLE else List
    problem_context: Dict[str, Any]
    current_analysis: Dict[str, Any]
    generated_tasks: List[Dict[str, Any]]
    tool_results: List[Dict[str, Any]]
    iteration_count: int
    is_complete: bool
    workspace_path: str


class ObserverAgent:
    """基于 LangGraph 的观察者 Agent"""
    
    def __init__(self, workspace_path: str, llm_provider: str = "openai", **llm_kwargs):
        self.workspace_path = Path(workspace_path)
        
        # 初始化 LLM
        self.llm_analyzer = LLMAnalyzer.create_analyzer(
            provider=llm_provider,
            **llm_kwargs
        )
        
        # 获取 chat model
        self.llm = self._get_chat_model()
        
        # 初始化工具
        self.tools = self._create_tools()
        
        # 构建 LangGraph
        self.workflow = self._build_workflow() if LANGGRAPH_AVAILABLE else None
        
        print(f"🤖 ObserverAgent 初始化完成")
        print(f"📁 工作空间: {workspace_path}")
        print(f"🛠️ 可用工具: {len(self.tools)} 个")
        if not LANGGRAPH_AVAILABLE:
            print("⚠️ LangGraph 不可用，使用简化模式")
    
    def _get_chat_model(self) -> Optional[BaseChatModel]:
        """获取 LLM chat model"""
        if hasattr(self.llm_analyzer.llm_interface, 'chat_model'):
            return self.llm_analyzer.llm_interface.chat_model
        return None
    
    def _create_tools(self) -> List[BaseTool]:
        """创建工具集"""
        tools = []
        
        # 添加 bash 工具
        bash_tools = create_bash_tools(str(self.workspace_path))
        tools.extend(bash_tools)
        
        # 添加确认工具
        confirmation_tools = create_confirmation_tools()
        tools.extend(confirmation_tools)
        
        return tools
    
    def _build_workflow(self) -> StateGraph:
        """构建 LangGraph 工作流"""
        workflow = StateGraph(AgentState)
        
        # 添加节点
        workflow.add_node("analyze_problem", self._analyze_problem_node)
        workflow.add_node("use_tools", self._use_tools_node)
        workflow.add_node("evaluate_results", self._evaluate_results_node)
        workflow.add_node("generate_tasks", self._generate_tasks_node)
        
        # 设置入口点
        workflow.set_entry_point("analyze_problem")
        
        # 添加边
        workflow.add_edge("analyze_problem", "use_tools")
        workflow.add_conditional_edges(
            "use_tools",
            self._should_continue_tools,
            {
                "continue": "use_tools",
                "evaluate": "evaluate_results"
            }
        )
        workflow.add_edge("evaluate_results", "generate_tasks")
        workflow.add_conditional_edges(
            "generate_tasks",
            self._should_end,
            {
                "continue": "use_tools",
                "end": END
            }
        )
        
        return workflow.compile()
    
    def analyze_problem(self, debug_state: DebugState) -> DebugState:
        """分析问题 - 新的 LangGraph 驱动的实现"""
        print(f"🤖 Observer Agent: 开始智能问题分析...")
        
        if not LANGGRAPH_AVAILABLE or not self.workflow:
            print("⚠️ LangGraph 不可用，使用简化分析")
            return self._fallback_analysis(debug_state)
        
        # 构建初始状态
        initial_state: AgentState = {
            "messages": [],
            "problem_context": {
                "error_message": debug_state.problem_context.error_message,
                "stack_trace": debug_state.problem_context.stack_trace or "",
                "workspace_path": str(self.workspace_path),
                "severity": debug_state.problem_context.severity.value,
                "log_snippets": debug_state.problem_context.log_snippets or []
            },
            "current_analysis": {},
            "generated_tasks": [],
            "tool_results": [],
            "iteration_count": 0,
            "is_complete": False,
            "workspace_path": str(self.workspace_path)
        }
        
        try:
            # 执行 LangGraph 工作流
            print("🔄 启动 LangGraph 工作流...")
            final_state = self.workflow.invoke(initial_state)
            
            # 将结果转换回 DebugState
            tasks = self._convert_agent_tasks_to_debug_tasks(final_state["generated_tasks"])
            
            for task in tasks:
                debug_state.add_task(task)
            
            print(f"✅ Agent 分析完成，生成了 {len(tasks)} 个任务")
            return debug_state
            
        except Exception as e:
            print(f"❌ Agent 工作流执行失败: {str(e)}")
            print("🔄 回退到简化分析...")
            return self._fallback_analysis(debug_state)
    
    def _analyze_problem_node(self, state: AgentState) -> AgentState:
        """分析问题节点"""
        print("🔍 节点：分析问题...")
        
        # 构建系统提示
        system_prompt = """你是一个专业的代码调试专家。你需要分析给定的错误信息，并制定调查计划。

你有以下工具可以使用：
1. bash_executor - 执行bash命令查找和分析代码
2. code_search - 在代码库中搜索特定模式
3. file_analysis - 分析特定文件内容
4. human_confirmation - 请求人工确认重要决策
5. progress_report - 向用户汇报进展

分析策略：
1. 首先理解错误信息和堆栈跟踪
2. 使用工具搜索相关代码文件
3. 分析可疑文件的内容
4. 必要时请求人工确认
5. 生成具体的调试任务

请开始分析问题。"""
        
        # 构建问题描述
        problem = state["problem_context"]
        user_message = f"""
请分析以下调试问题：

错误信息: {problem['error_message']}
堆栈跟踪: {problem['stack_trace']}
工作空间: {problem['workspace_path']}
严重程度: {problem['severity']}

请制定详细的调查计划，并开始使用工具进行分析。
"""
        
        # 添加消息
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_message)
        ]
        
        state["messages"] = messages
        state["iteration_count"] = 1
        
        return state
    
    def _use_tools_node(self, state: AgentState) -> AgentState:
        """使用工具节点"""
        print("🛠️ 节点：使用工具...")
        
        if not self.llm:
            print("⚠️ LLM 不可用，跳过工具使用")
            state["is_complete"] = True
            return state
        
        try:
            # 绑定工具到 LLM
            llm_with_tools = self.llm.bind_tools(self.tools)
            
            # 调用 LLM
            response = llm_with_tools.invoke(state["messages"])
            
            # 添加 AI 响应到消息历史
            state["messages"].append(response)
            
            # 处理工具调用
            if hasattr(response, 'tool_calls') and response.tool_calls:
                print(f"🔧 Agent 调用了 {len(response.tool_calls)} 个工具")
                
                for tool_call in response.tool_calls:
                    tool_name = tool_call["name"]
                    tool_args = tool_call["args"]
                    
                    print(f"⚡ 调用工具: {tool_name}")
                    
                    # 查找并执行工具
                    tool = next((t for t in self.tools if t.name == tool_name), None)
                    if tool:
                        try:
                            result = tool.invoke(tool_args)
                            
                            # 记录工具结果
                            state["tool_results"].append({
                                "tool_name": tool_name,
                                "args": tool_args,
                                "result": result
                            })
                            
                            # 添加工具结果到消息历史
                            from langchain_core.messages import ToolMessage
                            state["messages"].append(
                                ToolMessage(
                                    content=result,
                                    tool_call_id=tool_call["id"]
                                )
                            )
                            
                        except Exception as e:
                            error_msg = f"工具执行失败: {str(e)}"
                            print(f"❌ {error_msg}")
                            state["tool_results"].append({
                                "tool_name": tool_name,
                                "args": tool_args,
                                "error": error_msg
                            })
                    else:
                        print(f"❌ 未找到工具: {tool_name}")
            
            state["iteration_count"] += 1
            
        except Exception as e:
            print(f"❌ 工具使用节点失败: {str(e)}")
            state["is_complete"] = True
        
        return state
    
    def _evaluate_results_node(self, state: AgentState) -> AgentState:
        """评估结果节点"""
        print("📊 节点：评估结果...")
        
        # 总结目前的发现
        tool_results = state["tool_results"]
        if tool_results:
            findings = []
            for result in tool_results[-3:]:  # 只看最近3个结果
                if "result" in result:
                    findings.append(f"{result['tool_name']}: {result['result'][:100]}...")
            
            state["current_analysis"] = {
                "findings": findings,
                "tool_results_count": len(tool_results),
                "iteration": state["iteration_count"]
            }
        
        return state
    
    def _generate_tasks_node(self, state: AgentState) -> AgentState:
        """生成任务节点"""
        print("📋 节点：生成任务...")
        
        # 请求 LLM 生成具体的调试任务
        task_prompt = f"""
基于目前的分析结果，请生成具体的调试任务列表。

当前发现：
{json.dumps(state['current_analysis'], ensure_ascii=False, indent=2)}

最近的工具结果：
{json.dumps(state['tool_results'][-3:], ensure_ascii=False, indent=2)}

请以 JSON 格式返回任务列表，格式如下：
{{
    "tasks": [
        {{
            "id": "task_1",
            "description": "任务描述",
            "priority": 8,
            "file_path": "相关文件路径（如果有）",
            "task_type": "file_analysis|error_analysis|dependency_check|log_analysis"
        }}
    ],
    "analysis_complete": true/false,
    "next_action": "继续分析/生成任务/结束"
}}
"""
        
        if self.llm:
            try:
                task_response = self.llm.invoke([HumanMessage(content=task_prompt)])
                
                # 尝试解析 JSON 响应
                try:
                    # 提取 JSON 部分
                    content = task_response.content
                    if "```json" in content:
                        json_part = content.split("```json")[1].split("```")[0]
                    elif "```" in content:
                        json_part = content.split("```")[1]
                    else:
                        json_part = content
                    
                    task_data = json.loads(json_part.strip())
                    
                    state["generated_tasks"] = task_data.get("tasks", [])
                    state["is_complete"] = task_data.get("analysis_complete", True)
                    
                    print(f"✅ 生成了 {len(state['generated_tasks'])} 个任务")
                    
                except json.JSONDecodeError as e:
                    print(f"❌ 任务 JSON 解析失败: {str(e)}")
                    print(f"原始内容: {task_response.content}")
                    state["is_complete"] = True
                    
            except Exception as e:
                print(f"❌ 任务生成失败: {str(e)}")
                state["is_complete"] = True
        else:
            state["is_complete"] = True
        
        return state
    
    def _should_continue_tools(self, state: AgentState) -> str:
        """决定是否继续使用工具"""
        # 检查最后一条消息是否包含工具调用
        if state["messages"] and hasattr(state["messages"][-1], 'tool_calls'):
            if state["messages"][-1].tool_calls:
                return "continue"
        
        # 检查迭代次数
        if state["iteration_count"] < 5:  # 最多5轮工具使用
            # 检查最后的响应是否完整
            last_message = state["messages"][-1] if state["messages"] else None
            if last_message and hasattr(last_message, 'content'):
                content = last_message.content.lower()
                if any(word in content for word in ["继续", "下一步", "进一步", "还需要"]):
                    return "continue"
        
        return "evaluate"
    
    def _should_end(self, state: AgentState) -> str:
        """决定是否结束工作流"""
        if state["is_complete"] or state["iteration_count"] >= 6:
            return "end"
        return "continue"
    
    def _convert_agent_tasks_to_debug_tasks(self, agent_tasks: List[Dict]) -> List[DebugTask]:
        """将 Agent 任务转换为 DebugTask"""
        debug_tasks = []
        
        for i, task in enumerate(agent_tasks):
            debug_task = DebugTask(
                id=task.get("id", f"agent_task_{i+1}"),
                description=task.get("description", "Agent 生成的任务"),
                priority=task.get("priority", 5),
                file_path=task.get("file_path")
            )
            debug_tasks.append(debug_task)
        
        return debug_tasks
    
    def _fallback_analysis(self, debug_state: DebugState) -> DebugState:
        """简化分析模式 - 当 LangGraph 不可用时使用"""
        print("🔄 使用简化分析模式...")
        
        # 基本错误分析
        error_msg = debug_state.problem_context.error_message
        
        tasks = []
        
        # 基于错误信息生成基本任务
        if "AttributeError" in error_msg:
            tasks.append(DebugTask(
                id="analyze_attribute_error",
                description="分析 AttributeError 错误",
                priority=9
            ))
        elif "ImportError" in error_msg or "ModuleNotFoundError" in error_msg:
            tasks.append(DebugTask(
                id="check_imports",
                description="检查导入依赖问题",
                priority=8
            ))
        elif "KeyError" in error_msg:
            tasks.append(DebugTask(
                id="analyze_key_error",
                description="分析字典键值错误",
                priority=7
            ))
        
        # 添加通用文件分析任务
        tasks.append(DebugTask(
            id="general_code_analysis",
            description="通用代码静态分析",
            priority=6
        ))
        
        # 添加任务到状态
        for task in tasks:
            debug_state.add_task(task)
        
        print(f"✅ 简化分析完成，生成了 {len(tasks)} 个任务")
        return debug_state