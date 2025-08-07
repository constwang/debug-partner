"""
TodoWrite Tool Package

A comprehensive task management tool for LangGraph-based AI agents.
Provides structured todo list capabilities for coding sessions and project management.
"""

from .todo_write_tool import (
    TodoWriteTool,
    TodoItem,
    TodoStatus,
    TodoPriority,
    TodoWriteInput,
    create_todo_write_tool,
    create_simple_todo,
    create_todo_from_dict
)

from .todo_validation import (
    TodoValidator,
    TodoValidationError,
    validate_todos,
    suggest_improvements
)

from .bash_tool import (
    BashTool,
    BashInput,
    ShellSession,
    CommandSecurity,
    create_bash_tool
)

from .bash_security import (
    BashSecurityValidator,
    SecurityAssessment,
    ThreatLevel,
    CommandCategory,
    validate_bash_command,
    get_security_recommendations
)

from .bash_git import (
    GitWorkflowManager,
    GitCommitWorkflow,
    GitPullRequestWorkflow,
    GitOperationType,
    GitHubOperationType,
    create_git_workflow_manager,
    parse_git_status,
    extract_commit_info
)

from .edit_tool import (
    EditTool,
    EditInput,
    create_edit_tool,
    create_simple_edit,
    validate_indentation_preservation
)

from .glob_tool import (
    GlobTool,
    GlobInput,
    create_glob_tool,
    create_simple_glob,
    get_common_pattern,
    list_common_patterns,
    COMMON_PATTERNS
)

from .grep_tool import (
    GrepTool,
    GrepInput,
    create_grep_tool,
    create_simple_grep,
    get_common_pattern as get_common_search_pattern,
    list_common_patterns as list_common_search_patterns,
    COMMON_SEARCH_PATTERNS
)

from .ls_tool import (
    LSTool,
    LSInput,
    FileInfo,
    create_ls_tool,
    create_simple_ls,
    get_common_ignore_patterns,
    list_common_ignore_patterns,
    combine_ignore_patterns,
    COMMON_IGNORE_PATTERNS
)

from .read_tool import (
    ReadTool,
    ReadInput,
    create_read_tool,
    create_simple_read,
    get_file_extensions_by_type,
    list_common_file_types,
    detect_file_category,
    COMMON_FILE_TYPES
)

from .write_tool import (
    WriteTool,
    WriteInput,
    create_write_tool,
    create_simple_write,
    get_file_template,
    list_file_templates,
    create_file_from_template,
    detect_file_type_from_path,
    COMMON_FILE_TEMPLATES
)

from .multi_edit_tool import (
    MultiEditTool,
    MultiEditInput,
    EditOperation,
    create_multi_edit_tool,
    create_simple_multi_edit,
    create_edit_operation,
    create_new_file_edit,
    get_multi_edit_pattern,
    list_multi_edit_patterns,
    COMMON_MULTI_EDIT_PATTERNS
)

from .task_tool import (
    TaskTool,
    TaskInput,
    TaskResult,
    SubAgentType,
    create_task_tool,
    create_simple_task,
    create_slash_command_task,
    get_task_pattern,
    list_task_patterns,
    COMMON_TASK_PATTERNS
)

from .exit_plan_mode_tool import (
    ExitPlanModeTool,
    ExitPlanModeInput,
    PlanningSession,
    ExitReason,
    create_exit_plan_mode_tool,
    create_simple_exit,
    create_exit_with_save,
    create_force_exit,
    get_exit_pattern,
    list_exit_patterns,
    COMMON_EXIT_PATTERNS
)

# Version information
__version__ = "1.0.0"
__author__ = "Debug Partner Team"

# Export main classes and functions
__all__ = [
    # Todo tool classes
    "TodoWriteTool",
    "TodoItem",
    "TodoStatus", 
    "TodoPriority",
    "TodoWriteInput",
    
    # Todo factory functions
    "create_todo_write_tool",
    "create_simple_todo",
    "create_todo_from_dict",
    
    # Todo validation classes and functions
    "TodoValidator",
    "TodoValidationError",
    "validate_todos",
    "suggest_improvements",
    
    # Bash tool classes
    "BashTool",
    "BashInput",
    "ShellSession",
    "CommandSecurity",
    
    # Bash factory functions
    "create_bash_tool",
    
    # Bash security classes and functions
    "BashSecurityValidator",
    "SecurityAssessment",
    "ThreatLevel",
    "CommandCategory",
    "validate_bash_command",
    "get_security_recommendations",
    
    # Git workflow classes and functions
    "GitWorkflowManager",
    "GitCommitWorkflow",
    "GitPullRequestWorkflow",
    "GitOperationType",
    "GitHubOperationType",
    "create_git_workflow_manager",
    "parse_git_status",
    "extract_commit_info",
    
    # Edit tool classes and functions
    "EditTool",
    "EditInput",
    "create_edit_tool",
    "create_simple_edit",
    "validate_indentation_preservation",
    
    # Glob tool classes and functions
    "GlobTool",
    "GlobInput", 
    "create_glob_tool",
    "create_simple_glob",
    "get_common_pattern",
    "list_common_patterns",
    "COMMON_PATTERNS",
    
    # Grep tool classes and functions
    "GrepTool",
    "GrepInput",
    "create_grep_tool",
    "create_simple_grep",
    "get_common_search_pattern",
    "list_common_search_patterns",
    "COMMON_SEARCH_PATTERNS",
    
    # LS tool classes and functions
    "LSTool",
    "LSInput",
    "FileInfo",
    "create_ls_tool",
    "create_simple_ls",
    "get_common_ignore_patterns",
    "list_common_ignore_patterns",
    "combine_ignore_patterns",
    "COMMON_IGNORE_PATTERNS",
    
    # Read tool classes and functions
    "ReadTool",
    "ReadInput",
    "create_read_tool",
    "create_simple_read",
    "get_file_extensions_by_type",
    "list_common_file_types",
    "detect_file_category",
    "COMMON_FILE_TYPES",
    
    # Write tool classes and functions
    "WriteTool",
    "WriteInput",
    "create_write_tool",
    "create_simple_write",
    "get_file_template",
    "list_file_templates",
    "create_file_from_template",
    "detect_file_type_from_path",
    "COMMON_FILE_TEMPLATES",
    
    # MultiEdit tool classes and functions
    "MultiEditTool",
    "MultiEditInput",
    "EditOperation",
    "create_multi_edit_tool",
    "create_simple_multi_edit",
    "create_edit_operation",
    "create_new_file_edit",
    "get_multi_edit_pattern",
    "list_multi_edit_patterns",
    "COMMON_MULTI_EDIT_PATTERNS",
    
    # Task tool classes and functions
    "TaskTool",
    "TaskInput",
    "TaskResult",
    "SubAgentType",
    "create_task_tool",
    "create_simple_task",
    "create_slash_command_task",
    "get_task_pattern",
    "list_task_patterns",
    "COMMON_TASK_PATTERNS",
    
    # Exit Plan Mode tool classes and functions
    "ExitPlanModeTool",
    "ExitPlanModeInput",
    "PlanningSession",
    "ExitReason",
    "create_exit_plan_mode_tool",
    "create_simple_exit",
    "create_exit_with_save",
    "create_force_exit",
    "get_exit_pattern",
    "list_exit_patterns",
    "COMMON_EXIT_PATTERNS",
    
    # Package metadata
    "__version__",
    "__author__"
]

# Package-level documentation
def get_package_info():
    """
    Get information about the TodoWrite tool package.
    
    Returns:
        Dict with package information including version, features, and usage
    """
    return {
        "name": "TodoWrite Tool",
        "version": __version__,
        "description": "Task management tool for LangGraph AI agents",
        "features": [
            "Structured todo list management",
            "Status and priority tracking",
            "Business rule validation",
            "Persistent storage support",
            "LangGraph integration",
            "Comprehensive validation"
        ],
        "main_classes": {
            "TodoWriteTool": "Main tool class for todo management",
            "TodoItem": "Data model for individual todo items",
            "TodoValidator": "Validation utilities for todo lists"
        },
        "quick_start": {
            "import": "from debug_agent.tools import create_todo_write_tool, create_simple_todo",
            "create_tool": "tool = create_todo_write_tool()",
            "create_todo": "todo = create_simple_todo('Task description', 'pending', 'high')",
            "execute": "result = tool._run([todo])"
        }
    }


def print_package_info():
    """Print package information to console"""
    info = get_package_info()
    
    print(f"📋 {info['name']} v{info['version']}")
    print(f"📝 {info['description']}")
    print("\n🚀 Features:")
    for feature in info['features']:
        print(f"  • {feature}")
    
    print("\n🔧 Main Classes:")
    for class_name, description in info['main_classes'].items():
        print(f"  • {class_name}: {description}")
    
    print("\n⚡ Quick Start:")
    for step, code in info['quick_start'].items():
        print(f"  {step}: {code}")
    
    print(f"\n📚 Full documentation: See README_todo_write.md")


# Convenience imports for common usage patterns
def quick_start_example():
    """
    Demonstrate basic usage of the TodoWrite tool.
    
    Returns:
        String with example output
    """
    # Create tool instance
    tool = create_todo_write_tool()
    
    # Create sample todos
    todos = [
        create_simple_todo("Implement user authentication", "pending", "high", "auth_impl"),
        create_simple_todo("Add error handling", "pending", "medium", "error_handling"),
        create_simple_todo("Write unit tests", "pending", "high", "unit_tests")
    ]
    
    # Execute the tool
    result = tool._run(todos)
    
    return f"""
TodoWrite Tool Quick Start Example:

{result}

Tool Statistics:
{tool.get_stats()}

Next steps:
1. Mark a task as in_progress: todos[0].status = TodoStatus.IN_PROGRESS
2. Execute again: tool._run(todos)
3. Complete tasks and track progress
"""


# Package initialization message
def _show_welcome_message():
    """Show welcome message when package is imported"""
    try:
        import os
        if os.getenv("TODOWRITE_SHOW_WELCOME", "false").lower() == "true":
            print("📋 TodoWrite Tool loaded successfully!")
            print("   Use print_package_info() for details or quick_start_example() for a demo")
    except:
        pass  # Silently fail if environment check fails


# Show welcome message on import (if enabled)
_show_welcome_message()