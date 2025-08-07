"""
数据模型 - 定义调试工作流的状态和数据结构
"""

from .state import (
    DebugState, 
    DebugTask,
    ProblemContext,
    Solution,
    TaskStatus,
    ProblemSeverity
)

__all__ = [
    "DebugState",
    "DebugTask", 
    "ProblemContext",
    "Solution",
    "TaskStatus",
    "ProblemSeverity"
]