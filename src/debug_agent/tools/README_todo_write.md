# TodoWrite Tool for LangGraph

A comprehensive task management tool designed for LangGraph-based AI agents, providing structured todo list capabilities for coding sessions and complex project management.

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [API Reference](#api-reference)
- [LangGraph Integration](#langgraph-integration)
- [Validation](#validation)
- [Examples](#examples)
- [Best Practices](#best-practices)
- [Configuration](#configuration)
- [Contributing](#contributing)

## Overview

The TodoWrite tool helps AI agents and developers manage structured task lists during coding sessions. It provides:

- **Task Management**: Create, update, and track todo items with status and priority
- **Business Rule Validation**: Ensures logical task management (e.g., only one task in progress)
- **Persistence**: Optional file-based storage for todo lists
- **LangGraph Integration**: Native support for LangGraph workflows
- **Comprehensive Validation**: Input validation and quality checks

## Features

### Core Features

- ✅ **Task Status Management**: pending, in_progress, completed
- ✅ **Priority Levels**: high, medium, low
- ✅ **Unique Task IDs**: Automatic ID generation and validation
- ✅ **Timestamps**: Creation and update tracking
- ✅ **Persistent Storage**: JSON-based file storage
- ✅ **Business Rules**: Enforces single in-progress task rule
- ✅ **Validation**: Comprehensive input and business rule validation

### Advanced Features

- 🔍 **Smart Validation**: Content quality checks and actionable language detection
- 📊 **Statistics**: Progress tracking and task analytics
- 🎯 **Suggestions**: Automated improvement recommendations
- 🔗 **LangGraph Ready**: Seamless integration with LangGraph workflows
- 🛡️ **Error Handling**: Graceful error handling and recovery

## Installation

```python
# The tool is self-contained in the provided Python files
# Required dependencies:
pip install langchain-core langgraph pydantic
```

## Quick Start

### Basic Usage

```python
from debug_agent.tools.todo_write_tool import create_todo_write_tool, create_simple_todo

# Create tool instance
tool = create_todo_write_tool(storage_path="./todos.json")

# Create some todos
todos = [
    create_simple_todo("Implement authentication", "pending", "high"),
    create_simple_todo("Add error handling", "pending", "medium"),
    create_simple_todo("Write unit tests", "pending", "high")
]

# Execute the tool
result = tool._run(todos)
print(result)
```

### LangGraph Integration

```python
from langchain_core.tools import BaseTool
from debug_agent.tools.todo_write_tool import TodoWriteTool

# Add to your LangGraph tools
tools = [
    TodoWriteTool(storage_path="./agent_todos.json"),
    # ... other tools
]

# Use in your agent graph
graph = create_agent_graph(tools=tools)
```

## API Reference

### TodoWriteTool Class

The main tool class for todo management.

#### Constructor

```python
TodoWriteTool(storage_path: Optional[str] = None)
```

**Parameters:**
- `storage_path`: Optional path for persistent storage

#### Methods

##### `_run(todos: List[TodoItem]) -> str`

Execute todo operations.

**Parameters:**
- `todos`: List of TodoItem objects to process

**Returns:**
- String summary of the operation results

##### `get_current_todos() -> List[TodoItem]`

Get the current list of todos.

**Returns:**
- List of current TodoItem objects

##### `clear_todos() -> str`

Clear all todos.

**Returns:**
- Confirmation message

##### `get_stats() -> Dict[str, Any]`

Get statistics about current todos.

**Returns:**
- Dictionary with statistics including counts by status/priority

### TodoItem Model

Represents a single todo item.

#### Fields

```python
class TodoItem(BaseModel):
    content: str           # Task description (min 1 char)
    status: TodoStatus     # pending, in_progress, completed
    priority: TodoPriority # high, medium, low
    id: str               # Unique identifier
    created_at: str       # ISO timestamp (auto-generated)
    updated_at: str       # ISO timestamp (auto-updated)
```

#### Example

```python
from debug_agent.tools.todo_write_tool import TodoItem, TodoStatus, TodoPriority

todo = TodoItem(
    content="Implement user authentication with OAuth2",
    status=TodoStatus.PENDING,
    priority=TodoPriority.HIGH,
    id="auth_oauth2"
)
```

### Helper Functions

#### `create_simple_todo(content, status, priority, todo_id=None)`

Convenience function to create TodoItem objects.

```python
todo = create_simple_todo(
    "Fix authentication bug",
    "pending", 
    "high",
    "auth_bug_fix"
)
```

#### `create_todo_write_tool(storage_path=None)`

Factory function to create TodoWriteTool instances.

```python
tool = create_todo_write_tool("./my_todos.json")
```

## LangGraph Integration

### Basic Integration

```python
from langgraph.graph import StateGraph
from debug_agent.tools.todo_write_tool import TodoWriteTool

class AgentState(dict):
    todos: List[TodoItem]
    messages: List[Any]

def planning_node(state: AgentState) -> AgentState:
    tool = TodoWriteTool()
    # Create todos based on user input
    planned_todos = [...]
    result = tool._run(planned_todos)
    state["todos"] = tool.get_current_todos()
    return state

# Add to your graph
workflow = StateGraph(AgentState)
workflow.add_node("plan", planning_node)
```

### Advanced Integration with Conditional Logic

```python
def check_completion(state: AgentState) -> str:
    """Conditional node to check task completion"""
    pending_tasks = [
        t for t in state["todos"] 
        if t.status in [TodoStatus.PENDING, TodoStatus.IN_PROGRESS]
    ]
    return "complete" if not pending_tasks else "continue"

workflow.add_conditional_edges(
    "execute_task",
    check_completion,
    {
        "continue": "execute_task",
        "complete": END
    }
)
```

## Validation

### Automatic Validation

The tool includes comprehensive validation:

```python
from debug_agent.tools.todo_validation import validate_todos

todos = [...]  # Your todo list
is_valid, summary = validate_todos(todos, strict_mode=True)

if not is_valid:
    print(f"Validation errors: {summary['errors']}")
    print(f"Warnings: {summary['warnings']}")
```

### Business Rules

- **Unique IDs**: No duplicate todo IDs allowed
- **Single In-Progress**: Only one task can be in progress at a time
- **Content Requirements**: Minimum 5 characters, maximum 500 characters
- **Valid Timestamps**: Proper ISO format and logical ordering

### Quality Checks (Strict Mode)

- **Actionable Language**: Checks for action verbs
- **Content Quality**: Detects placeholder text
- **Dependency Logic**: Warns about missing setup/testing tasks

## Examples

### Basic Task Management

```python
# Create a todo list for a new feature
todos = [
    create_simple_todo("Design API endpoints", "pending", "high"),
    create_simple_todo("Implement backend logic", "pending", "high"),
    create_simple_todo("Add input validation", "pending", "medium"),
    create_simple_todo("Write API tests", "pending", "high"),
    create_simple_todo("Update documentation", "pending", "low")
]

tool = create_todo_write_tool()
result = tool._run(todos)
print(result)
```

### Progress Tracking

```python
# Start working on first task
todos[0].status = TodoStatus.IN_PROGRESS
tool._run(todos)

# Complete task and move to next
todos[0].status = TodoStatus.COMPLETED
todos[1].status = TodoStatus.IN_PROGRESS
tool._run(todos)

# Get progress statistics
stats = tool.get_stats()
print(f"Completed: {stats['by_status'].get('completed', 0)}")
print(f"Remaining: {stats['by_status'].get('pending', 0)}")
```

### Team Collaboration

```python
# Different team tools with separate storage
frontend_tool = create_todo_write_tool("./frontend_todos.json")
backend_tool = create_todo_write_tool("./backend_todos.json")

# Frontend todos
frontend_todos = [
    create_simple_todo("Create user interface", "in_progress", "high"),
    create_simple_todo("Add responsive design", "pending", "medium")
]

# Backend todos  
backend_todos = [
    create_simple_todo("Implement API endpoints", "completed", "high"),
    create_simple_todo("Add authentication", "in_progress", "high")
]

frontend_tool._run(frontend_todos)
backend_tool._run(backend_todos)
```

## Best Practices

### Writing Good Todos

✅ **Good Examples:**
- "Implement JWT authentication with refresh token mechanism"
- "Add input validation for user registration form with error messages"
- "Write comprehensive unit tests for authentication service"

❌ **Poor Examples:**
- "Fix stuff"
- "Work on authentication"
- "Make it better"

### Task Management Guidelines

1. **Be Specific**: Include clear, actionable descriptions
2. **Set Priorities**: Use high/medium/low appropriately
3. **Break Down Tasks**: Large tasks should be split into smaller ones
4. **Track Progress**: Mark tasks as in_progress when starting
5. **Complete Immediately**: Mark tasks as completed right after finishing

### LangGraph Integration Tips

1. **State Management**: Include todos in your graph state
2. **Conditional Logic**: Use todo status for workflow decisions
3. **Error Handling**: Validate todos before processing
4. **Persistence**: Use storage_path for agent continuity

## Configuration

### Storage Configuration

```python
# File-based persistence
tool = create_todo_write_tool(storage_path="./todos.json")

# In-memory only (no persistence)
tool = create_todo_write_tool()
```

### Validation Configuration

```python
from debug_agent.tools.todo_validation import TodoValidator

# Strict validation
validator = TodoValidator(strict_mode=True)
is_valid = validator.validate_todo_list(todos)

# Standard validation
validator = TodoValidator(strict_mode=False)
is_valid = validator.validate_todo_list(todos)
```

### Custom ID Generation

```python
# Tool automatically generates IDs, but you can provide custom ones
todo = create_simple_todo(
    "My task",
    "pending",
    "high",
    "my_custom_id"  # Custom ID
)
```

## Error Handling

The tool includes comprehensive error handling:

```python
try:
    result = tool._run(todos)
    print(result)
except Exception as e:
    print(f"Error: {e}")
    # Tool continues to function with previous state
```

### Common Error Scenarios

- **Invalid Status/Priority**: Automatically validated by Pydantic
- **Duplicate IDs**: Caught by business rule validation
- **Multiple In-Progress**: Prevented by validation logic
- **File Permission Issues**: Gracefully handled with warnings

## File Structure

```
debug_agent/tools/
├── todo_write_tool.py      # Main tool implementation
├── todo_validation.py      # Validation utilities
├── todo_examples.py        # Usage examples
└── README_todo_write.md    # This documentation
```

## Dependencies

- `langchain-core`: For BaseTool integration
- `pydantic`: For data validation and models
- `langgraph`: For graph workflow integration
- `pathlib`: For file path handling (standard library)
- `json`: For persistence (standard library)
- `datetime`: For timestamps (standard library)

## Contributing

When contributing to the TodoWrite tool:

1. **Follow Type Hints**: All functions should include proper type annotations
2. **Add Tests**: Include unit tests for new functionality
3. **Update Documentation**: Keep README and docstrings current
4. **Validate Changes**: Run validation on your changes
5. **Follow Best Practices**: Use the patterns established in the codebase

## License

This tool is part of the debug-partner project. See the main project license for details.

---

For more examples and advanced usage patterns, see `todo_examples.py` in the same directory.
