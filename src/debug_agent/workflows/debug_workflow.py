"""
基于LangGraph的调试工作流
"""

from typing import Dict, Any, List
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

from ..models.state import DebugState, ProblemContext
from ..core.observer import Observer
from ..core.task_executor import TaskExecutor
from ..core.evaluator import ResultEvaluator
from ..core.solution_generator import SolutionGenerator


class DebugWorkflow:
    """调试工作流管理器"""
    
    def __init__(self, workspace_path: str):
        self.workspace_path = workspace_path
        
        # 初始化各个节点
        self.observer = Observer(workspace_path)
        self.task_executor = TaskExecutor(workspace_path)
        self.evaluator = ResultEvaluator()
        self.solution_generator = SolutionGenerator()
        
        # 构建工作流图
        self.workflow = self._build_workflow()
    
    def _build_workflow(self) -> StateGraph:
        """构建LangGraph工作流"""
        # 定义状态图
        workflow = StateGraph(DebugState)
        
        # 添加节点
        workflow.add_node("analyze_problem", self._analyze_problem_node)
        workflow.add_node("execute_task", self._execute_task_node)
        workflow.add_node("evaluate_result", self._evaluate_result_node)
        workflow.add_node("update_tasks", self._update_tasks_node)
        workflow.add_node("generate_solution", self._generate_solution_node)
        workflow.add_node("present_solution", self._present_solution_node)
        
        # 设置入口点
        workflow.set_entry_point("analyze_problem")
        
        # 添加条件边
        workflow.add_conditional_edges(
            "analyze_problem",
            self._should_continue_analysis,
            {
                "execute_task": "execute_task",
                "no_tasks": END
            }
        )
        
        workflow.add_edge("execute_task", "evaluate_result")
        
        workflow.add_conditional_edges(
            "evaluate_result", 
            self._decide_next_step,
            {
                "continue": "execute_task",
                "update_tasks": "update_tasks", 
                "generate_solution": "generate_solution",
                "end": END
            }
        )
        
        workflow.add_edge("update_tasks", "execute_task")
        workflow.add_edge("generate_solution", "present_solution")
        workflow.add_edge("present_solution", END)
        
        return workflow
    
    def run(self, problem_context: ProblemContext) -> Dict[str, Any]:
        """运行调试工作流"""
        print(f"🚀 DebugWorkflow: 开始调试工作流...")
        
        # 初始化状态
        initial_state = DebugState(problem_context=problem_context)
        
        # 编译并运行工作流
        app = self.workflow.compile()
        
        try:
            # 执行工作流
            final_state = app.invoke(initial_state)
            
            # 返回结果
            return {
                "success": True,
                "problem_resolved": final_state.is_problem_resolved,
                "solutions": final_state.candidate_solutions,
                "selected_solution": final_state.selected_solution,
                "execution_history": final_state.execution_history,
                "completed_tasks": len(final_state.completed_tasks),
                "iterations": final_state.current_iteration
            }
            
        except Exception as e:
            print(f"❌ DebugWorkflow: 工作流执行失败: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "problem_resolved": False
            }
    
    def _analyze_problem_node(self, state: DebugState) -> DebugState:
        """问题分析节点"""
        print(f"📋 执行节点: analyze_problem")
        state.current_step = "analyzing_problem"
        
        # 执行问题分析
        updated_state = self.observer.analyze_problem(state)
        
        return updated_state
    
    def _execute_task_node(self, state: DebugState) -> DebugState:
        """任务执行节点"""
        print(f"⚙️ 执行节点: execute_task")
        state.current_step = "executing_task"
        
        # 获取下一个任务
        next_task = state.get_next_task()
        
        if next_task:
            print(f"🔧 执行任务: {next_task.description}")
            updated_state = self.task_executor.execute_task(state)
        else:
            print("⚠️ 没有可执行的任务")
            updated_state = state
        
        return updated_state
    
    def _evaluate_result_node(self, state: DebugState) -> DebugState:
        """结果评估节点"""
        print(f"📊 执行节点: evaluate_result")
        state.current_step = "evaluating_result"
        
        # 评估任务结果
        task_evaluation = self.evaluator.evaluate_task_result(state)
        
        # 评估整体进度
        updated_state = self.evaluator.evaluate_progress(state)
        
        # 记录任务评估结果
        updated_state.add_execution_record(
            "task_evaluation",
            "evaluate_task_result", 
            task_evaluation
        )
        
        return updated_state
    
    def _update_tasks_node(self, state: DebugState) -> DebugState:
        """任务更新节点"""
        print(f"🔄 执行节点: update_tasks")
        state.current_step = "updating_tasks"
        
        # 基于结果更新任务
        updated_state = self.observer.update_tasks_based_on_results(state)
        
        return updated_state
    
    def _generate_solution_node(self, state: DebugState) -> DebugState:
        """解决方案生成节点"""
        print(f"💡 执行节点: generate_solution")
        state.current_step = "generating_solution"
        
        # 生成解决方案
        updated_state = self.solution_generator.generate_solutions(state)
        
        return updated_state
    
    def _present_solution_node(self, state: DebugState) -> DebugState:
        """解决方案展示节点"""
        print(f"📝 执行节点: present_solution")
        state.current_step = "presenting_solution"
        
        # 选择最佳解决方案
        if state.candidate_solutions:
            best_solution = state.candidate_solutions[0]  # 已按置信度排序
            state.selected_solution = best_solution
            
            print(f"✨ 推荐解决方案: {best_solution.title}")
            print(f"🎯 置信度: {best_solution.confidence_score:.2f}")
            print(f"📊 影响范围: {best_solution.estimated_impact}")
        
        return state
    
    def _should_continue_analysis(self, state: DebugState) -> str:
        """判断是否应该继续分析"""
        if state.todo_tasks:
            return "execute_task"
        else:
            return "no_tasks"
    
    def _decide_next_step(self, state: DebugState) -> str:
        """决定下一步行动"""
        if state.is_problem_resolved:
            return "generate_solution"
        elif state.current_iteration >= state.max_iterations:
            return "end"
        elif not state.todo_tasks:
            return "update_tasks"
        else:
            return "continue"
    
    def get_workflow_status(self, state: DebugState) -> Dict[str, Any]:
        """获取工作流状态信息"""
        return {
            "current_step": state.current_step,
            "iteration": state.current_iteration,
            "max_iterations": state.max_iterations,
            "todo_tasks": len(state.todo_tasks),
            "completed_tasks": len(state.completed_tasks),
            "problem_resolved": state.is_problem_resolved,
            "candidate_solutions": len(state.candidate_solutions)
        }