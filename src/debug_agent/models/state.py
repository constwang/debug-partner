"""
调试工作流的状态管理模型
"""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from enum import Enum


class TaskStatus(Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class ProblemSeverity(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class DebugTask:
    """单个调试任务"""
    id: str
    description: str
    status: TaskStatus = TaskStatus.PENDING
    priority: int = 1  # 1-10, 10最高
    file_path: Optional[str] = None
    line_range: Optional[tuple] = None
    analysis_result: Optional[Dict[str, Any]] = None
    test_result: Optional[Dict[str, Any]] = None
    created_at: str = ""
    updated_at: str = ""


@dataclass
class ProblemContext:
    """问题上下文信息"""
    error_message: str
    stack_trace: Optional[str] = None
    log_snippets: List[str] = field(default_factory=list)
    monitoring_data: Dict[str, Any] = field(default_factory=dict)
    suspected_modules: List[str] = field(default_factory=list)
    severity: ProblemSeverity = ProblemSeverity.MEDIUM


@dataclass
class Solution:
    """解决方案"""
    id: str
    title: str
    description: str
    code_changes: List[Dict[str, Any]] = field(default_factory=list)
    confidence_score: float = 0.0
    estimated_impact: str = ""
    test_plan: List[str] = field(default_factory=list)


@dataclass
class DebugState:
    """调试工作流的全局状态"""
    # 输入信息
    problem_context: ProblemContext
    
    # 任务管理
    todo_tasks: List[DebugTask] = field(default_factory=list)
    completed_tasks: List[DebugTask] = field(default_factory=list)
    current_task: Optional[DebugTask] = None
    
    # 分析结果
    code_analysis_results: Dict[str, Any] = field(default_factory=dict)
    test_execution_results: List[Dict[str, Any]] = field(default_factory=list)
    
    # 解决方案
    candidate_solutions: List[Solution] = field(default_factory=list)
    selected_solution: Optional[Solution] = None
    
    # 工作流状态
    current_step: str = "init"
    max_iterations: int = 10
    current_iteration: int = 0
    is_problem_resolved: bool = False
    
    # 执行历史
    execution_history: List[Dict[str, Any]] = field(default_factory=list)
    
    def add_task(self, task: DebugTask):
        """添加新任务"""
        self.todo_tasks.append(task)
        self.todo_tasks.sort(key=lambda x: x.priority, reverse=True)
    
    def complete_task(self, task_id: str, result: Dict[str, Any]):
        """完成任务"""
        for i, task in enumerate(self.todo_tasks):
            if task.id == task_id:
                task.status = TaskStatus.COMPLETED
                task.analysis_result = result
                completed_task = self.todo_tasks.pop(i)
                self.completed_tasks.append(completed_task)
                break
    
    def get_next_task(self) -> Optional[DebugTask]:
        """获取下一个待执行任务"""
        if self.todo_tasks:
            task = self.todo_tasks[0]
            task.status = TaskStatus.IN_PROGRESS
            self.current_task = task
            return task
        return None
    
    def add_execution_record(self, step: str, action: str, result: Any):
        """添加执行记录"""
        self.execution_history.append({
            "step": step,
            "action": action,
            "result": result,
            "iteration": self.current_iteration,
            "timestamp": str(datetime.now())
        })


from datetime import datetime