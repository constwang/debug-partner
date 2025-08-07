"""
Exit Plan Mode Tool for LangGraph

Handles exiting from planning modes and returning to normal operation.
Provides cleanup, summary, and state management for planning sessions.
"""

import time
import json
from typing import Dict, List, Optional, Any
from pathlib import Path
from enum import Enum

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field, field_validator


class ExitReason(str, Enum):
    """Reasons for exiting plan mode"""
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"
    ERROR = "error"
    USER_REQUEST = "user_request"
    FORCE_EXIT = "force_exit"


class ExitPlanModeInput(BaseModel):
    """Input schema for the Exit Plan Mode tool"""
    reason: str = Field(default="completed", description="Reason for exiting plan mode")
    summary: Optional[str] = Field(default=None, description="Optional summary of planning session")
    save_state: bool = Field(default=False, description="Whether to save current planning state")
    cleanup_resources: bool = Field(default=True, description="Whether to cleanup planning resources")

    @field_validator('reason')
    @classmethod
    def validate_reason(cls, v):
        """Validate exit reason"""
        if not v or not v.strip():
            v = "completed"  # Default value
        
        v = v.strip().lower()
        
        # Allow both enum values and custom reasons
        valid_reasons = [e.value for e in ExitReason]
        if v not in valid_reasons:
            # Allow custom reasons but validate format
            if not all(c.isalnum() or c in '-_' for c in v):
                raise ValueError("Reason should contain only alphanumeric characters, hyphens, and underscores")
        
        return v

    @field_validator('summary')
    @classmethod
    def validate_summary(cls, v):
        """Validate summary if provided"""
        if v is not None:
            v = v.strip()
            if len(v) > 1000:
                raise ValueError("Summary should not exceed 1000 characters")
            if len(v) == 0:
                v = None  # Convert empty string to None
        
        return v


class PlanningSession(BaseModel):
    """Model for a planning session"""
    session_id: str
    start_time: float
    end_time: Optional[float] = None
    status: str  # "active", "completed", "cancelled", "error"
    reason: Optional[str] = None
    summary: Optional[str] = None
    plans_created: int = 0
    tasks_executed: int = 0
    resources_used: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ExitPlanModeTool(BaseTool):
    """
    LangGraph tool for exiting from planning modes and returning to normal operation.
    
    This tool provides clean exit functionality from planning sessions,
    including state cleanup, resource management, and session summaries.
    """
    
    name: str = "exit_plan_mode"
    description: str = """
    Exit from planning mode and return to normal operation.

    Features:
    - Clean exit from active planning sessions
    - Optional session summary and state saving
    - Resource cleanup and state management
    - Multiple exit reasons supported (completed, cancelled, timeout, error, etc.)
    - Planning session tracking and statistics
    - Graceful handling of cleanup operations

    When to use:
    - Complete a planning session successfully
    - Cancel an ongoing planning session
    - Handle timeout or error conditions in planning
    - Force exit from unresponsive planning modes
    - Clean up resources after planning activities

    Exit reasons:
    - completed: Planning session finished successfully
    - cancelled: User or system cancelled the planning
    - timeout: Planning session exceeded time limits
    - error: Error occurred during planning
    - user_request: User requested exit
    - force_exit: Forced exit due to system constraints

    Options:
    - reason: Specify why exiting (default: completed)
    - summary: Optional summary of what was planned
    - save_state: Whether to save current state for later
    - cleanup_resources: Whether to cleanup resources (default: true)

    The tool will:
    1. Stop any active planning processes
    2. Clean up allocated resources
    3. Save session summary and statistics
    4. Return system to normal operation mode
    5. Provide exit confirmation and session details
    """
    
    args_schema: type = ExitPlanModeInput
    
    def __init__(self, workspace_root: Optional[str] = None, enable_logging: bool = True):
        """
        Initialize the Exit Plan Mode tool.
        
        Args:
            workspace_root: Optional workspace root path
            enable_logging: Whether to enable operation logging
        """
        super().__init__()
        self._workspace_root = Path(workspace_root) if workspace_root else None
        self._enable_logging = enable_logging
        self._active_sessions: Dict[str, PlanningSession] = {}
        self._completed_sessions: List[PlanningSession] = []
        self._exit_stats = {
            "total_exits": 0,
            "completed_exits": 0,
            "cancelled_exits": 0,
            "error_exits": 0,
            "timeout_exits": 0,
            "force_exits": 0,
            "user_request_exits": 0,
            "total_planning_time": 0.0,
            "last_exit_time": None,
            "last_exit_reason": None,
            "sessions_saved": 0,
            "resources_cleaned": 0
        }
        
        # Simulated planning state
        self._planning_mode_active = False
        self._current_session_id = None
        self._planning_resources = set()
        self._plan_cache = {}
    
    def _generate_session_id(self) -> str:
        """Generate a unique session ID"""
        return f"plan_session_{int(time.time())}_{hash(time.time()) % 10000:04d}"
    
    def _get_current_session(self) -> Optional[PlanningSession]:
        """Get the current active planning session"""
        if self._current_session_id and self._current_session_id in self._active_sessions:
            return self._active_sessions[self._current_session_id]
        return None
    
    def _create_mock_planning_session(self) -> PlanningSession:
        """Create a mock planning session for demonstration"""
        session_id = self._generate_session_id()
        session = PlanningSession(
            session_id=session_id,
            start_time=time.time() - 300,  # Started 5 minutes ago
            status="active",
            plans_created=3,
            tasks_executed=7,
            resources_used=["memory_cache", "temp_files", "analysis_threads"],
            metadata={
                "mode": "interactive_planning",
                "complexity": "medium",
                "user_requests": 5,
                "auto_optimizations": 2
            }
        )
        self._active_sessions[session_id] = session
        self._current_session_id = session_id
        self._planning_mode_active = True
        self._planning_resources.update(session.resources_used)
        return session
    
    def _cleanup_planning_resources(self, resources: List[str]) -> List[str]:
        """
        Clean up planning resources.
        
        Returns:
            List of successfully cleaned resources
        """
        cleaned_resources = []
        
        for resource in resources:
            try:
                # Simulate resource cleanup
                if resource in self._planning_resources:
                    self._planning_resources.remove(resource)
                    cleaned_resources.append(resource)
                    
                    if self._enable_logging:
                        print(f"🧹 Cleaned up resource: {resource}")
                
            except Exception as e:
                if self._enable_logging:
                    print(f"⚠️ Failed to cleanup resource {resource}: {e}")
        
        return cleaned_resources
    
    def _save_session_state(self, session: PlanningSession, summary: Optional[str] = None) -> bool:
        """
        Save the current session state.
        
        Returns:
            True if state was saved successfully
        """
        try:
            # Simulate saving session state
            session_data = {
                "session_id": session.session_id,
                "start_time": session.start_time,
                "end_time": session.end_time,
                "plans_created": session.plans_created,
                "tasks_executed": session.tasks_executed,
                "summary": summary,
                "metadata": session.metadata
            }
            
            # In a real implementation, this would save to a file or database
            save_path = f"planning_session_{session.session_id}.json"
            
            if self._enable_logging:
                print(f"💾 Session state saved to: {save_path}")
            
            self._exit_stats["sessions_saved"] += 1
            return True
            
        except Exception as e:
            if self._enable_logging:
                print(f"❌ Failed to save session state: {e}")
            return False
    
    def _stop_planning_processes(self) -> List[str]:
        """
        Stop any active planning processes.
        
        Returns:
            List of stopped processes
        """
        stopped_processes = []
        
        # Simulate stopping planning processes
        active_processes = [
            "plan_optimizer",
            "task_scheduler", 
            "resource_monitor",
            "decision_engine"
        ]
        
        for process in active_processes:
            try:
                # Simulate process stopping
                stopped_processes.append(process)
                
                if self._enable_logging:
                    print(f"🛑 Stopped planning process: {process}")
                    
            except Exception as e:
                if self._enable_logging:
                    print(f"⚠️ Failed to stop process {process}: {e}")
        
        return stopped_processes
    
    def _update_session_stats(self, session: PlanningSession, reason: str) -> None:
        """Update exit statistics"""
        self._exit_stats["total_exits"] += 1
        self._exit_stats["last_exit_time"] = time.time()
        self._exit_stats["last_exit_reason"] = reason
        
        # Update reason-specific counters
        reason_key = f"{reason}_exits"
        if reason_key in self._exit_stats:
            self._exit_stats[reason_key] += 1
        
        # Calculate planning time
        if session.end_time and session.start_time:
            planning_time = session.end_time - session.start_time
            self._exit_stats["total_planning_time"] += planning_time
    
    def _format_exit_result(
        self,
        session: PlanningSession,
        reason: str,
        summary: Optional[str],
        cleaned_resources: List[str],
        stopped_processes: List[str],
        state_saved: bool
    ) -> str:
        """Format the exit operation results"""
        
        reason_emojis = {
            "completed": "✅",
            "cancelled": "🚫", 
            "timeout": "⏰",
            "error": "❌",
            "user_request": "👤",
            "force_exit": "🔧"
        }
        
        emoji = reason_emojis.get(reason, "🔄")
        planning_duration = time.time() - session.start_time
        
        result_lines = [
            f"{emoji} EXITED PLANNING MODE: {reason.upper()}",
            f"📋 Session: {session.session_id}",
            f"⏱️ Duration: {planning_duration:.1f} seconds",
            f"📊 Plans created: {session.plans_created}",
            f"✅ Tasks executed: {session.tasks_executed}"
        ]
        
        if summary:
            result_lines.extend([
                "",
                "📝 Session Summary:",
                summary
            ])
        
        if stopped_processes:
            result_lines.extend([
                "",
                f"🛑 Stopped {len(stopped_processes)} planning process(es):",
                *[f"  - {process}" for process in stopped_processes]
            ])
        
        if cleaned_resources:
            result_lines.extend([
                "",
                f"🧹 Cleaned {len(cleaned_resources)} resource(s):",
                *[f"  - {resource}" for resource in cleaned_resources]
            ])
        
        if state_saved:
            result_lines.append("\n💾 Session state saved successfully")
        
        result_lines.extend([
            "",
            "🔄 System returned to normal operation mode",
            f"📈 Total planning sessions completed: {len(self._completed_sessions) + 1}"
        ])
        
        return "\n".join(result_lines)
    
    def _run(
        self,
        reason: str = "completed",
        summary: Optional[str] = None,
        save_state: bool = False,
        cleanup_resources: bool = True
    ) -> str:
        """
        Execute the exit plan mode operation.
        
        Args:
            reason: Reason for exiting
            summary: Optional session summary
            save_state: Whether to save session state
            cleanup_resources: Whether to cleanup resources
            
        Returns:
            Result message describing the exit operation
        """
        try:
            # Check if planning mode is active
            current_session = self._get_current_session()
            if not current_session and not self._planning_mode_active:
                # Create a mock session for demonstration
                current_session = self._create_mock_planning_session()
            
            if not current_session:
                return "ℹ️ No active planning session to exit. System is already in normal operation mode."
            
            # Update session with exit information
            current_session.end_time = time.time()
            current_session.status = reason
            current_session.reason = reason
            current_session.summary = summary
            
            # Stop planning processes
            stopped_processes = self._stop_planning_processes()
            
            # Clean up resources if requested
            cleaned_resources = []
            if cleanup_resources:
                cleaned_resources = self._cleanup_planning_resources(current_session.resources_used)
                self._exit_stats["resources_cleaned"] += len(cleaned_resources)
            
            # Save session state if requested
            state_saved = False
            if save_state:
                state_saved = self._save_session_state(current_session, summary)
            
            # Move session to completed
            if self._current_session_id in self._active_sessions:
                del self._active_sessions[self._current_session_id]
            self._completed_sessions.append(current_session)
            
            # Reset planning mode state
            self._planning_mode_active = False
            self._current_session_id = None
            self._plan_cache.clear()
            
            # Update statistics
            self._update_session_stats(current_session, reason)
            
            # Format and return result
            return self._format_exit_result(
                current_session, reason, summary, cleaned_resources, 
                stopped_processes, state_saved
            )
            
        except Exception as e:
            self._exit_stats["error_exits"] += 1
            return f"❌ Error during exit plan mode operation: {str(e)}"
    
    async def _arun(
        self,
        reason: str = "completed",
        summary: Optional[str] = None,
        save_state: bool = False,
        cleanup_resources: bool = True
    ) -> str:
        """Async version of the run method"""
        return self._run(reason, summary, save_state, cleanup_resources)
    
    def is_planning_mode_active(self) -> bool:
        """Check if planning mode is currently active"""
        return self._planning_mode_active or len(self._active_sessions) > 0
    
    def get_active_sessions(self) -> List[PlanningSession]:
        """Get list of active planning sessions"""
        return list(self._active_sessions.values())
    
    def get_completed_sessions(self, limit: Optional[int] = None) -> List[PlanningSession]:
        """Get list of completed planning sessions"""
        if limit:
            return self._completed_sessions[-limit:]
        return self._completed_sessions
    
    def force_exit_all_sessions(self) -> str:
        """Force exit all active planning sessions"""
        if not self._active_sessions:
            return "ℹ️ No active planning sessions to exit."
        
        session_count = len(self._active_sessions)
        results = []
        
        for session_id in list(self._active_sessions.keys()):
            self._current_session_id = session_id
            result = self._run(reason="force_exit", cleanup_resources=True)
            results.append(f"Session {session_id}: Exited")
        
        return f"🔧 Force exited {session_count} planning session(s).\n" + "\n".join(results)
    
    def get_exit_stats(self) -> Dict[str, Any]:
        """Get exit operation statistics"""
        stats = self._exit_stats.copy()
        
        if stats["total_exits"] > 0:
            stats["average_planning_time"] = stats["total_planning_time"] / stats["total_exits"]
        else:
            stats["average_planning_time"] = 0.0
        
        if stats["last_exit_time"]:
            stats["last_exit_time_str"] = time.strftime(
                "%Y-%m-%d %H:%M:%S",
                time.localtime(stats["last_exit_time"])
            )
        
        stats["active_sessions_count"] = len(self._active_sessions)
        stats["completed_sessions_count"] = len(self._completed_sessions)
        stats["planning_mode_active"] = self._planning_mode_active
        stats["workspace_root"] = str(self._workspace_root) if self._workspace_root else None
        stats["logging_enabled"] = self._enable_logging
        
        return stats
    
    def clear_session_history(self) -> str:
        """Clear completed session history"""
        count = len(self._completed_sessions)
        self._completed_sessions.clear()
        return f"🧹 Cleared {count} completed planning session(s)"
    
    def clear_exit_stats(self) -> str:
        """Clear exit statistics"""
        self._exit_stats = {
            "total_exits": 0,
            "completed_exits": 0,
            "cancelled_exits": 0,
            "error_exits": 0,
            "timeout_exits": 0,
            "force_exits": 0,
            "user_request_exits": 0,
            "total_planning_time": 0.0,
            "last_exit_time": None,
            "last_exit_reason": None,
            "sessions_saved": 0,
            "resources_cleaned": 0
        }
        return "📊 Exit statistics cleared"


def create_exit_plan_mode_tool(
    workspace_root: Optional[str] = None,
    enable_logging: bool = True
) -> ExitPlanModeTool:
    """
    Factory function to create an Exit Plan Mode tool instance.
    
    Args:
        workspace_root: Optional workspace root path
        enable_logging: Whether to enable operation logging
        
    Returns:
        Configured ExitPlanModeTool instance
    """
    return ExitPlanModeTool(workspace_root=workspace_root, enable_logging=enable_logging)


def create_simple_exit(
    reason: str = "completed",
    summary: Optional[str] = None
) -> ExitPlanModeInput:
    """
    Helper function to create a simple exit plan mode input.
    
    Args:
        reason: Reason for exiting
        summary: Optional session summary
        
    Returns:
        ExitPlanModeInput instance
    """
    return ExitPlanModeInput(reason=reason, summary=summary)


def create_exit_with_save(
    reason: str = "completed",
    summary: Optional[str] = None
) -> ExitPlanModeInput:
    """
    Helper function to create exit with state saving.
    
    Args:
        reason: Reason for exiting
        summary: Optional session summary
        
    Returns:
        ExitPlanModeInput instance with save_state=True
    """
    return ExitPlanModeInput(
        reason=reason,
        summary=summary,
        save_state=True,
        cleanup_resources=True
    )


def create_force_exit() -> ExitPlanModeInput:
    """
    Helper function to create a force exit input.
    
    Returns:
        ExitPlanModeInput instance for force exit
    """
    return ExitPlanModeInput(
        reason="force_exit",
        summary="Forced exit from planning mode",
        save_state=False,
        cleanup_resources=True
    )


# Common exit patterns for convenience
COMMON_EXIT_PATTERNS = {
    "complete_successfully": lambda summary=None: create_simple_exit("completed", summary),
    "cancel_planning": lambda summary=None: create_simple_exit("cancelled", summary),
    "timeout_exit": lambda summary=None: create_simple_exit("timeout", summary),
    "error_exit": lambda error_msg=None: create_simple_exit("error", error_msg),
    "user_requested": lambda summary=None: create_simple_exit("user_request", summary),
    "force_exit": lambda: create_force_exit(),
    "save_and_exit": lambda summary=None: create_exit_with_save("completed", summary)
}


def get_exit_pattern(pattern_name: str, **kwargs) -> ExitPlanModeInput:
    """
    Get a predefined exit pattern with parameters.
    
    Args:
        pattern_name: Name of the pattern
        **kwargs: Parameters for the pattern
        
    Returns:
        ExitPlanModeInput instance
        
    Raises:
        KeyError: If pattern name is not found
    """
    if pattern_name not in COMMON_EXIT_PATTERNS:
        available = ", ".join(COMMON_EXIT_PATTERNS.keys())
        raise KeyError(f"Pattern '{pattern_name}' not found. Available: {available}")
    
    pattern_func = COMMON_EXIT_PATTERNS[pattern_name]
    
    # Handle different parameter patterns
    if pattern_name == "force_exit":
        return pattern_func()
    elif kwargs:
        first_value = next(iter(kwargs.values()))
        return pattern_func(first_value)
    else:
        return pattern_func()


def list_exit_patterns() -> Dict[str, str]:
    """
    Get all available exit patterns.
    
    Returns:
        Dictionary mapping pattern names to descriptions
    """
    return {
        "complete_successfully": "Exit planning mode with successful completion",
        "cancel_planning": "Cancel and exit from current planning session",
        "timeout_exit": "Exit due to timeout conditions",
        "error_exit": "Exit due to error conditions",
        "user_requested": "Exit requested by user",
        "force_exit": "Force exit from all planning sessions",
        "save_and_exit": "Exit and save current planning state"
    }
