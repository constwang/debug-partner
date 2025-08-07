"""
Observer节点 - 基于 LangGraph + LLM + Tools 的智能分析系统
"""

from typing import Optional
from pathlib import Path

from ..models.state import DebugState
from ..agents.observer_agent import ObserverAgent


class Observer:
    """智能代码观察者和任务生成器 - 纯 Agent 驱动"""
    
    def __init__(self, workspace_path: str, llm_provider: str = "mock", **llm_kwargs):
        self.workspace_path = Path(workspace_path)
        
        # 初始化智能 Agent
        try:
            self.agent = ObserverAgent(
                workspace_path=str(self.workspace_path),
                llm_provider=llm_provider,
                **llm_kwargs
            )
            print(f"🤖 Observer: 智能 Agent 已启动")
        except Exception as e:
            print(f"❌ Observer Agent 初始化失败: {str(e)}")
            raise RuntimeError(f"无法初始化 Observer Agent: {str(e)}")
    
    def analyze_problem(self, state: DebugState) -> DebugState:
        """使用智能 Agent 分析问题并生成任务列表"""
        print(f"🔍 Observer: 开始智能问题分析...")
        
        try:
            return self.agent.analyze_problem(state)
        except Exception as e:
            print(f"❌ Agent 分析失败: {str(e)}")
            raise RuntimeError(f"Observer Agent 分析失败: {str(e)}")
    
    def update_tasks_based_on_results(self, state: DebugState) -> DebugState:
        """基于执行结果更新任务列表 - 委托给 Agent 处理"""
        print(f"🔄 Observer: Agent 将基于结果动态生成新任务...")
        
        # Agent 模式下，任务更新由 Agent 内部的工作流处理
        # 这里主要用于兼容现有接口
        return state