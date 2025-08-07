"""
简化版调试工作流 - 不依赖LangGraph，用于基本功能演示
"""

from typing import Dict, Any
from ..models.state import DebugState, ProblemContext
from ..core.observer import Observer
from ..core.task_executor import TaskExecutor
from ..core.evaluator import ResultEvaluator
from ..core.solution_generator import SolutionGenerator


class SimpleDebugWorkflow:
    """简化版调试工作流"""
    
    def __init__(self, workspace_path: str, llm_provider: str = "mock", **llm_kwargs):
        self.workspace_path = workspace_path
        
        # 初始化各个组件 - 现在只使用智能 Agent 模式
        self.observer = Observer(
            workspace_path, 
            llm_provider=llm_provider,
            **llm_kwargs
        )
        self.task_executor = TaskExecutor(workspace_path)
        self.evaluator = ResultEvaluator()
        self.solution_generator = SolutionGenerator()
    
    def run(self, problem_context: ProblemContext) -> Dict[str, Any]:
        """运行简化版调试工作流"""
        print(f"🚀 SimpleDebugWorkflow: 开始调试工作流...")
        
        try:
            # 初始化状态
            state = DebugState(problem_context=problem_context)
            
            # 1. 问题分析阶段
            print("🔍 阶段1：问题分析")
            state = self.observer.analyze_problem(state)
            
            # 2. 任务执行阶段
            print("🔧 阶段2：任务执行")
            max_tasks = min(3, len(state.todo_tasks))  # 限制最多执行3个任务
            
            for i in range(max_tasks):
                if not state.todo_tasks:
                    break
                
                # 获取下一个任务
                task = state.get_next_task()
                if task:
                    print(f"   执行任务 {i+1}/{max_tasks}: {task.description}")
                    state = self.task_executor.execute_task(state)
                    
                    # 评估结果
                    state = self.evaluator.evaluate_progress(state)
                    
                    # 如果问题已解决，提前退出
                    if state.is_problem_resolved:
                        print("✅ 问题已定位！")
                        break
            
            # 3. 解决方案生成阶段
            print("💡 阶段3：解决方案生成")
            if state.completed_tasks:
                state = self.solution_generator.generate_solutions(state)
                
                # 选择最佳解决方案
                if state.candidate_solutions:
                    best_solution = state.candidate_solutions[0]
                    state.selected_solution = best_solution
                    print(f"🎯 推荐解决方案: {best_solution.title}")
            
            # 返回结果
            return {
                "success": True,
                "problem_resolved": state.is_problem_resolved,
                "solutions": state.candidate_solutions,
                "selected_solution": state.selected_solution,
                "execution_history": state.execution_history,
                "completed_tasks": len(state.completed_tasks),
                "iterations": state.current_iteration,
                "workflow_type": "simple"
            }
            
        except Exception as e:
            print(f"❌ SimpleDebugWorkflow: 工作流执行失败: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "problem_resolved": False,
                "workflow_type": "simple"
            }