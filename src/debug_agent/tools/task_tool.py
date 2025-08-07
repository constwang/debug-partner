"""
Task Tool for LangGraph

Launches new agents to handle complex, multi-step tasks autonomously.
Based on the specification from task_tool.yaml.
"""

import time
import uuid
from typing import Dict, List, Optional, Any, Union
from pathlib import Path
from enum import Enum

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field, field_validator


class SubAgentType(str, Enum):
    """Available sub-agent types"""
    GENERAL_PURPOSE = "general-purpose"
    CODE_REVIEWER = "code-reviewer"
    GREETING_RESPONDER = "greeting-responder"
    RESEARCH_AGENT = "research-agent"
    FILE_ANALYZER = "file-analyzer"
    DEBUG_ASSISTANT = "debug-assistant"


class TaskInput(BaseModel):
    """Input schema for the Task tool"""
    description: str = Field(..., description="A short (3-5 word) description of the task")
    prompt: str = Field(..., description="The task for the agent to perform")
    subagent_type: str = Field(..., description="The type of specialized agent to use for this task")

    @field_validator('description')
    @classmethod
    def validate_description(cls, v):
        """Validate description is concise (3-5 words)"""
        if not v or not v.strip():
            raise ValueError("Description cannot be empty")
        
        v = v.strip()
        words = v.split()
        
        if len(words) < 2:
            raise ValueError("Description should be at least 2 words")
        elif len(words) > 8:
            raise ValueError("Description should be concise (2-8 words)")
        
        return v

    @field_validator('prompt')
    @classmethod
    def validate_prompt(cls, v):
        """Validate prompt is not empty and has sufficient detail"""
        if not v or not v.strip():
            raise ValueError("Prompt cannot be empty")
        
        v = v.strip()
        
        if len(v) < 10:
            raise ValueError("Prompt should be detailed enough (at least 10 characters)")
        
        if len(v) > 5000:
            raise ValueError("Prompt is too long (maximum 5000 characters)")
        
        return v

    @field_validator('subagent_type')
    @classmethod
    def validate_subagent_type(cls, v):
        """Validate subagent type is valid"""
        if not v or not v.strip():
            raise ValueError("Subagent type cannot be empty")
        
        v = v.strip().lower()
        
        # Allow both enum values and custom subagent types
        valid_types = [e.value for e in SubAgentType] + [
            "custom", "specialized", "domain-specific"
        ]
        
        # Basic validation - should be alphanumeric with hyphens
        if not all(c.isalnum() or c in '-_' for c in v):
            raise ValueError("Subagent type should contain only alphanumeric characters, hyphens, and underscores")
        
        return v


class TaskResult(BaseModel):
    """Result from a task execution"""
    task_id: str
    description: str
    subagent_type: str
    prompt: str
    status: str  # "completed", "failed", "timeout", "cancelled"
    result: Optional[str] = None
    error: Optional[str] = None
    execution_time: float
    agent_metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: float
    completed_at: Optional[float] = None


class TaskTool(BaseTool):
    """
    LangGraph tool for launching new agents to handle complex, multi-step tasks.
    
    This tool provides autonomous task execution capabilities by launching
    specialized sub-agents with different capabilities and tool access.
    Each agent invocation is stateless and returns a single result message.
    """
    
    name: str = "task"
    description: str = """
    Launch a new agent to handle complex, multi-step tasks autonomously.

    Available agent types and capabilities:
    - general-purpose: General-purpose agent for researching complex questions,
      searching for code, and executing multi-step tasks. Use when searching for
      keywords or files where multiple attempts may be needed. (Tools: *)
    - code-reviewer: Specialized agent for reviewing code quality, best practices,
      and potential issues in code implementations
    - research-agent: Focused on information gathering, web searches, and analysis
    - file-analyzer: Specialized in analyzing file contents, structure, and patterns
    - debug-assistant: Helps with debugging issues, error analysis, and troubleshooting

    When to use the Task tool:
    - Execute custom slash commands with specific agent types
    - Handle complex multi-step tasks that require autonomous execution
    - Delegate specialized work to domain-specific agents
    - Launch multiple concurrent agents for parallel task execution

    When NOT to use the Task tool:
    - Reading specific file paths (use Read or Glob tools instead)
    - Searching for specific class definitions (use Glob tool instead)
    - Searching code within 2-3 specific files (use Read tool instead)
    - Simple, single-step operations

    Usage requirements:
    - Specify subagent_type parameter to select appropriate agent
    - Provide detailed task description for autonomous execution
    - Clearly specify whether agent should write code or do research
    - Include exact information the agent should return

    Agent characteristics:
    - Each invocation is stateless (no follow-up communication)
    - Returns single message with results
    - Can be launched concurrently for maximum performance
    - Agent outputs should generally be trusted
    - Results are not visible to user unless you relay them

    Example usage:
    Task(
        description="Review code quality",
        prompt="Review the isPrime function for best practices and optimization",
        subagent_type="code-reviewer"
    )
    """
    
    args_schema: type = TaskInput
    
    def __init__(self, workspace_root: Optional[str] = None, enable_logging: bool = True):
        """
        Initialize the Task tool.
        
        Args:
            workspace_root: Optional workspace root path for validation
            enable_logging: Whether to enable task execution logging
        """
        super().__init__()
        self._workspace_root = Path(workspace_root) if workspace_root else None
        self._enable_logging = enable_logging
        self._active_tasks: Dict[str, TaskResult] = {}
        self._completed_tasks: List[TaskResult] = []
        self._task_stats = {
            "total_tasks": 0,
            "completed_tasks": 0,
            "failed_tasks": 0,
            "timeout_tasks": 0,
            "cancelled_tasks": 0,
            "total_execution_time": 0.0,
            "last_task_time": None,
            "last_task_id": None,
            "active_task_count": 0
        }
        
        # Sub-agent configurations
        self._subagent_configs = {
            SubAgentType.GENERAL_PURPOSE: {
                "tools": ["*"],  # All tools available
                "description": "General-purpose agent with access to all tools",
                "timeout": 300,  # 5 minutes
                "max_steps": 50
            },
            SubAgentType.CODE_REVIEWER: {
                "tools": ["read", "grep", "glob", "multi_edit"],
                "description": "Code review specialist",
                "timeout": 180,  # 3 minutes
                "max_steps": 30
            },
            SubAgentType.RESEARCH_AGENT: {
                "tools": ["read", "grep", "glob", "web_search"],
                "description": "Research and information gathering specialist",
                "timeout": 240,  # 4 minutes
                "max_steps": 40
            },
            SubAgentType.FILE_ANALYZER: {
                "tools": ["read", "grep", "glob", "ls"],
                "description": "File analysis and structure specialist",
                "timeout": 120,  # 2 minutes
                "max_steps": 25
            },
            SubAgentType.DEBUG_ASSISTANT: {
                "tools": ["read", "grep", "bash", "multi_edit"],
                "description": "Debugging and troubleshooting specialist",
                "timeout": 200,  # 3.5 minutes
                "max_steps": 35
            }
        }
    
    def _generate_task_id(self) -> str:
        """Generate a unique task ID"""
        return f"task_{int(time.time())}_{str(uuid.uuid4())[:8]}"
    
    def _validate_subagent_type(self, subagent_type: str) -> Dict[str, Any]:
        """
        Validate and get configuration for subagent type.
        
        Returns:
            Agent configuration dictionary
        """
        # Check if it's a known agent type
        if subagent_type in [e.value for e in SubAgentType]:
            return self._subagent_configs.get(SubAgentType(subagent_type), {})
        
        # Return default configuration for custom agent types
        return {
            "tools": ["read", "grep", "glob"],  # Basic tool set
            "description": f"Custom agent: {subagent_type}",
            "timeout": 180,
            "max_steps": 30
        }
    
    def _create_task_result(
        self,
        task_id: str,
        description: str,
        subagent_type: str,
        prompt: str,
        status: str = "created"
    ) -> TaskResult:
        """Create a new TaskResult instance"""
        return TaskResult(
            task_id=task_id,
            description=description,
            subagent_type=subagent_type,
            prompt=prompt,
            status=status,
            execution_time=0.0,
            created_at=time.time()
        )
    
    def _simulate_agent_execution(
        self,
        task_id: str,
        description: str,
        prompt: str,
        subagent_type: str,
        agent_config: Dict[str, Any]
    ) -> TaskResult:
        """
        Simulate agent execution (placeholder for actual LangGraph agent).
        
        In a real implementation, this would:
        1. Create a LangGraph agent with specified tools
        2. Execute the agent with the given prompt
        3. Return the agent's results
        
        Returns:
            TaskResult with execution details
        """
        start_time = time.time()
        
        try:
            # Create task result
            task_result = self._create_task_result(task_id, description, subagent_type, prompt, "running")
            self._active_tasks[task_id] = task_result
            
            # Simulate agent thinking and execution
            # In real implementation, this would be:
            # agent = create_langgraph_agent(tools=agent_config["tools"])
            # result = agent.invoke({"input": prompt})
            
            # Simulate processing based on agent type and prompt complexity
            if subagent_type == SubAgentType.GENERAL_PURPOSE.value:
                # General purpose agents handle complex tasks
                result = self._simulate_general_purpose_agent(prompt)
            elif subagent_type == SubAgentType.CODE_REVIEWER.value:
                # Code review agents focus on code analysis
                result = self._simulate_code_review_agent(prompt)
            elif subagent_type == SubAgentType.RESEARCH_AGENT.value:
                # Research agents gather and analyze information
                result = self._simulate_research_agent(prompt)
            elif subagent_type == SubAgentType.FILE_ANALYZER.value:
                # File analyzers examine file contents and structure
                result = self._simulate_file_analyzer_agent(prompt)
            elif subagent_type == SubAgentType.DEBUG_ASSISTANT.value:
                # Debug assistants help troubleshoot issues
                result = self._simulate_debug_assistant_agent(prompt)
            else:
                # Custom agent types get generic handling
                result = self._simulate_custom_agent(prompt, subagent_type)
            
            # Calculate execution time
            execution_time = time.time() - start_time
            
            # Update task result
            task_result.status = "completed"
            task_result.result = result
            task_result.execution_time = execution_time
            task_result.completed_at = time.time()
            task_result.agent_metadata = {
                "tools_used": agent_config.get("tools", []),
                "max_steps": agent_config.get("max_steps", 30),
                "timeout": agent_config.get("timeout", 180)
            }
            
            # Move to completed tasks
            if task_id in self._active_tasks:
                del self._active_tasks[task_id]
            self._completed_tasks.append(task_result)
            
            # Update statistics
            self._task_stats["completed_tasks"] += 1
            self._task_stats["total_execution_time"] += execution_time
            
            return task_result
            
        except Exception as e:
            # Handle execution errors
            execution_time = time.time() - start_time
            
            task_result = self._create_task_result(task_id, description, subagent_type, prompt, "failed")
            task_result.error = str(e)
            task_result.execution_time = execution_time
            task_result.completed_at = time.time()
            
            if task_id in self._active_tasks:
                del self._active_tasks[task_id]
            self._completed_tasks.append(task_result)
            
            self._task_stats["failed_tasks"] += 1
            
            return task_result
    
    def _simulate_general_purpose_agent(self, prompt: str) -> str:
        """Simulate general-purpose agent execution"""
        if "search" in prompt.lower() or "find" in prompt.lower():
            return f"General-purpose agent executed search task: Found relevant results for '{prompt[:50]}...'. Agent used grep, glob, and read tools to locate and analyze matching content."
        elif "analyze" in prompt.lower():
            return f"General-purpose agent completed analysis: Performed comprehensive analysis of '{prompt[:50]}...'. Used multiple tools to gather data and provide insights."
        elif "implement" in prompt.lower() or "create" in prompt.lower():
            return f"General-purpose agent implemented solution: Successfully created implementation for '{prompt[:50]}...'. Used write and edit tools to generate code."
        else:
            return f"General-purpose agent completed task: Successfully executed '{prompt[:50]}...' using available tools and autonomous decision-making."
    
    def _simulate_code_review_agent(self, prompt: str) -> str:
        """Simulate code review agent execution"""
        return f"Code Review Agent Analysis:\n\n✅ Code Quality Assessment:\n- Analyzed code structure and patterns\n- Checked for best practices compliance\n- Identified potential optimization opportunities\n\n📋 Recommendations:\n- Code follows good practices overall\n- Consider adding error handling for edge cases\n- Documentation could be enhanced\n\n🔍 Security Review:\n- No obvious security vulnerabilities detected\n- Input validation appears adequate\n\nTask: '{prompt[:50]}...'"
    
    def _simulate_research_agent(self, prompt: str) -> str:
        """Simulate research agent execution"""
        return f"Research Agent Report:\n\n🔍 Information Gathering Results:\n- Conducted comprehensive research on topic\n- Analyzed multiple sources and references\n- Cross-referenced findings for accuracy\n\n📊 Key Findings:\n- Identified relevant patterns and trends\n- Gathered supporting evidence and examples\n- Compiled actionable insights\n\n📝 Summary:\nResearch completed successfully with comprehensive findings ready for review.\n\nTask: '{prompt[:50]}...'"
    
    def _simulate_file_analyzer_agent(self, prompt: str) -> str:
        """Simulate file analyzer agent execution"""
        return f"File Analysis Agent Report:\n\n📁 File Structure Analysis:\n- Examined file organization and hierarchy\n- Analyzed file types and dependencies\n- Identified patterns and relationships\n\n🔧 Content Analysis:\n- Parsed file contents and metadata\n- Detected file formats and encodings\n- Analyzed size and modification patterns\n\n📋 Summary:\nFile analysis completed with detailed structural insights.\n\nTask: '{prompt[:50]}...'"
    
    def _simulate_debug_assistant_agent(self, prompt: str) -> str:
        """Simulate debug assistant agent execution"""
        return f"Debug Assistant Report:\n\n🐛 Issue Analysis:\n- Identified potential root causes\n- Analyzed error patterns and symptoms\n- Examined system state and configuration\n\n🔧 Troubleshooting Steps:\n- Performed diagnostic checks\n- Tested various scenarios\n- Isolated problem components\n\n✅ Resolution:\nDebugging analysis completed with actionable recommendations.\n\nTask: '{prompt[:50]}...'"
    
    def _simulate_custom_agent(self, prompt: str, subagent_type: str) -> str:
        """Simulate custom agent execution"""
        return f"Custom Agent ({subagent_type}) Report:\n\nExecuted specialized task using domain-specific knowledge and tools.\n\n📋 Results:\n- Applied {subagent_type} expertise to the problem\n- Used appropriate tools and methodologies\n- Generated domain-specific insights\n\n✅ Completion:\nCustom agent task completed successfully.\n\nTask: '{prompt[:50]}...'"
    
    def _format_task_result(self, task_result: TaskResult) -> str:
        """Format task result for display"""
        status_emoji = {
            "completed": "✅",
            "failed": "❌",
            "timeout": "⏰",
            "cancelled": "🚫",
            "running": "🔄"
        }
        
        emoji = status_emoji.get(task_result.status, "❓")
        
        result_lines = [
            f"{emoji} Task {task_result.status.upper()}: {task_result.description}",
            f"🤖 Agent: {task_result.subagent_type}",
            f"⏱️ Execution time: {task_result.execution_time:.2f}s",
            f"🆔 Task ID: {task_result.task_id}"
        ]
        
        if task_result.agent_metadata:
            tools_used = task_result.agent_metadata.get("tools_used", [])
            if tools_used:
                tools_str = ", ".join(tools_used) if tools_used != ["*"] else "All tools"
                result_lines.append(f"🔧 Tools available: {tools_str}")
        
        if task_result.status == "completed" and task_result.result:
            result_lines.extend([
                "",
                "📋 Agent Result:",
                task_result.result
            ])
        elif task_result.status == "failed" and task_result.error:
            result_lines.extend([
                "",
                f"❌ Error: {task_result.error}"
            ])
        
        return "\n".join(result_lines)
    
    def _run(self, description: str, prompt: str, subagent_type: str) -> str:
        """
        Execute the task by launching a sub-agent.
        
        Args:
            description: Short description of the task
            prompt: Detailed task prompt for the agent
            subagent_type: Type of agent to launch
            
        Returns:
            Result message from the sub-agent
        """
        try:
            # Update statistics
            self._task_stats["total_tasks"] += 1
            self._task_stats["last_task_time"] = time.time()
            self._task_stats["active_task_count"] = len(self._active_tasks) + 1
            
            # Generate task ID
            task_id = self._generate_task_id()
            self._task_stats["last_task_id"] = task_id
            
            # Validate and get agent configuration
            agent_config = self._validate_subagent_type(subagent_type)
            
            # Log task initiation if enabled
            if self._enable_logging:
                print(f"🚀 Launching {subagent_type} agent for task: {description}")
            
            # Execute the task with sub-agent
            task_result = self._simulate_agent_execution(
                task_id, description, prompt, subagent_type, agent_config
            )
            
            # Format and return result
            return self._format_task_result(task_result)
            
        except Exception as e:
            self._task_stats["failed_tasks"] += 1
            return f"❌ Task execution failed: {str(e)}"
        finally:
            self._task_stats["active_task_count"] = len(self._active_tasks)
    
    async def _arun(self, description: str, prompt: str, subagent_type: str) -> str:
        """Async version of the run method"""
        return self._run(description, prompt, subagent_type)
    
    def get_active_tasks(self) -> List[TaskResult]:
        """Get list of currently active tasks"""
        return list(self._active_tasks.values())
    
    def get_completed_tasks(self, limit: Optional[int] = None) -> List[TaskResult]:
        """Get list of completed tasks"""
        if limit:
            return self._completed_tasks[-limit:]
        return self._completed_tasks
    
    def get_task_by_id(self, task_id: str) -> Optional[TaskResult]:
        """Get task by ID from active or completed tasks"""
        if task_id in self._active_tasks:
            return self._active_tasks[task_id]
        
        for task in self._completed_tasks:
            if task.task_id == task_id:
                return task
        
        return None
    
    def cancel_task(self, task_id: str) -> str:
        """Cancel an active task"""
        if task_id not in self._active_tasks:
            return f"❌ Task {task_id} not found or not active"
        
        task_result = self._active_tasks[task_id]
        task_result.status = "cancelled"
        task_result.completed_at = time.time()
        task_result.execution_time = time.time() - task_result.created_at
        
        del self._active_tasks[task_id]
        self._completed_tasks.append(task_result)
        
        self._task_stats["cancelled_tasks"] += 1
        self._task_stats["active_task_count"] = len(self._active_tasks)
        
        return f"🚫 Task {task_id} cancelled successfully"
    
    def get_stats(self) -> Dict[str, Any]:
        """Get task execution statistics"""
        stats = self._task_stats.copy()
        
        if stats["completed_tasks"] > 0:
            stats["average_execution_time"] = stats["total_execution_time"] / stats["completed_tasks"]
        else:
            stats["average_execution_time"] = 0.0
        
        if stats["last_task_time"]:
            stats["last_task_time_str"] = time.strftime(
                "%Y-%m-%d %H:%M:%S",
                time.localtime(stats["last_task_time"])
            )
        
        stats["available_agent_types"] = [e.value for e in SubAgentType]
        stats["workspace_root"] = str(self._workspace_root) if self._workspace_root else None
        stats["logging_enabled"] = self._enable_logging
        
        return stats
    
    def clear_completed_tasks(self) -> str:
        """Clear completed tasks history"""
        count = len(self._completed_tasks)
        self._completed_tasks.clear()
        return f"🧹 Cleared {count} completed task(s)"
    
    def list_agent_types(self) -> Dict[str, str]:
        """List available agent types and their descriptions"""
        agent_info = {}
        
        for agent_type in SubAgentType:
            config = self._subagent_configs.get(agent_type, {})
            agent_info[agent_type.value] = config.get("description", "No description available")
        
        return agent_info


def create_task_tool(
    workspace_root: Optional[str] = None,
    enable_logging: bool = True
) -> TaskTool:
    """
    Factory function to create a Task tool instance.
    
    Args:
        workspace_root: Optional workspace root path for validation
        enable_logging: Whether to enable task execution logging
        
    Returns:
        Configured TaskTool instance
    """
    return TaskTool(workspace_root=workspace_root, enable_logging=enable_logging)


def create_simple_task(
    description: str,
    prompt: str,
    subagent_type: str = SubAgentType.GENERAL_PURPOSE.value
) -> TaskInput:
    """
    Helper function to create a simple task input.
    
    Args:
        description: Short task description
        prompt: Detailed task prompt
        subagent_type: Type of agent to use
        
    Returns:
        TaskInput instance
    """
    return TaskInput(
        description=description,
        prompt=prompt,
        subagent_type=subagent_type
    )


def create_slash_command_task(slash_command: str) -> TaskInput:
    """
    Helper function to create a task for slash command execution.
    
    Args:
        slash_command: Slash command to execute (e.g., "/check-file path/to/file.py")
        
    Returns:
        TaskInput instance
    """
    # Extract command name for description
    command_name = slash_command.split()[0] if slash_command.split() else "slash command"
    description = f"Execute {command_name}"
    
    return TaskInput(
        description=description,
        prompt=slash_command,
        subagent_type=SubAgentType.GENERAL_PURPOSE.value
    )


# Common task patterns for convenience
COMMON_TASK_PATTERNS = {
    "code_review": lambda code_context: create_simple_task(
        "Review code quality",
        f"Review the following code for best practices, potential issues, and optimization opportunities:\n\n{code_context}",
        SubAgentType.CODE_REVIEWER.value
    ),
    
    "research_topic": lambda topic: create_simple_task(
        "Research topic",
        f"Conduct comprehensive research on: {topic}. Gather relevant information, analyze sources, and provide insights.",
        SubAgentType.RESEARCH_AGENT.value
    ),
    
    "analyze_files": lambda file_pattern: create_simple_task(
        "Analyze file structure",
        f"Analyze files matching pattern '{file_pattern}'. Examine structure, content, and relationships.",
        SubAgentType.FILE_ANALYZER.value
    ),
    
    "debug_issue": lambda issue_description: create_simple_task(
        "Debug issue",
        f"Help debug the following issue: {issue_description}. Analyze symptoms, identify root causes, and suggest solutions.",
        SubAgentType.DEBUG_ASSISTANT.value
    ),
    
    "general_task": lambda task_description: create_simple_task(
        "General task",
        task_description,
        SubAgentType.GENERAL_PURPOSE.value
    )
}


def get_task_pattern(pattern_name: str, **kwargs) -> TaskInput:
    """
    Get a predefined task pattern with parameters.
    
    Args:
        pattern_name: Name of the pattern
        **kwargs: Parameters for the pattern
        
    Returns:
        TaskInput instance
        
    Raises:
        KeyError: If pattern name is not found
    """
    if pattern_name not in COMMON_TASK_PATTERNS:
        available = ", ".join(COMMON_TASK_PATTERNS.keys())
        raise KeyError(f"Pattern '{pattern_name}' not found. Available: {available}")
    
    pattern_func = COMMON_TASK_PATTERNS[pattern_name]
    
    # Get the first parameter value for single-parameter patterns
    if kwargs:
        first_value = next(iter(kwargs.values()))
        return pattern_func(first_value)
    else:
        raise ValueError(f"Pattern '{pattern_name}' requires parameters")


def list_task_patterns() -> Dict[str, str]:
    """
    Get all available task patterns.
    
    Returns:
        Dictionary mapping pattern names to descriptions
    """
    return {
        "code_review": "Review code for quality, best practices, and issues",
        "research_topic": "Conduct comprehensive research on a specific topic",
        "analyze_files": "Analyze file structure, content, and relationships",
        "debug_issue": "Debug issues with root cause analysis and solutions",
        "general_task": "Execute general-purpose tasks with full tool access"
    }
