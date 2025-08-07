"""
TodoWrite Tool for LangGraph

This tool provides structured task list management for coding sessions,
helping to track progress, organize complex tasks, and demonstrate thoroughness.

Based on the specification from todo_write_tool.yaml
"""

import json
import uuid
from typing import List, Dict, Any, Optional
from datetime import datetime
from pathlib import Path
from enum import Enum

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field, field_validator


class TodoStatus(str, Enum):
    """Enumeration for todo item status"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class TodoPriority(str, Enum):
    """Enumeration for todo item priority"""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class TodoItem(BaseModel):
    """Model for a single todo item"""
    content: str = Field(..., min_length=1, description="The todo item content")
    status: TodoStatus = Field(..., description="Current status of the todo item")
    priority: TodoPriority = Field(..., description="Priority level of the todo item")
    id: str = Field(..., description="Unique identifier for the todo item")
    created_at: Optional[str] = Field(default=None, description="When the todo was created")
    updated_at: Optional[str] = Field(default=None, description="When the todo was last updated")

    @field_validator('id')
    @classmethod
    def validate_id(cls, v):
        """Ensure ID is not empty"""
        if not v or not v.strip():
            raise ValueError("ID cannot be empty")
        return v.strip()

    def __init__(self, **data):
        if 'created_at' not in data:
            data['created_at'] = datetime.now().isoformat()
        if 'updated_at' not in data:
            data['updated_at'] = datetime.now().isoformat()
        super().__init__(**data)


class TodoWriteInput(BaseModel):
    """Input schema for the TodoWrite tool"""
    todos: List[TodoItem] = Field(..., description="The updated todo list")


class TodoWriteTool(BaseTool):
    """
    LangGraph tool for managing structured task lists.
    
    This tool helps create and manage todos for complex coding tasks,
    providing progress tracking and task organization capabilities.
    """
    
    name: str = "todo_write"
    description: str = """
    Use this tool to create and manage a structured task list for your current 
    coding session. This helps track progress, organize complex tasks, and 
    demonstrate thoroughness.
    
    When to use:
    - Complex multi-step tasks (3+ distinct steps)
    - Non-trivial tasks requiring careful planning
    - User explicitly requests todo list
    - User provides multiple tasks
    - After receiving new instructions
    - When starting work on a task (mark as in_progress)
    - After completing a task (mark as completed)
    
    When NOT to use:
    - Single, straightforward tasks
    - Trivial tasks with no organizational benefit
    - Tasks completable in <3 trivial steps
    - Purely conversational/informational requests
    """
    
    args_schema: type = TodoWriteInput
    
    def __init__(self, storage_path: Optional[str] = None):
        """
        Initialize the TodoWrite tool.
        
        Args:
            storage_path: Optional path to store todo data persistently
        """
        super().__init__()
        self._storage_path = Path(storage_path) if storage_path else None
        self._todos: List[TodoItem] = []
        self._load_todos()
    
    def _load_todos(self) -> None:
        """Load todos from persistent storage if available"""
        if self._storage_path and self._storage_path.exists():
            try:
                with open(self._storage_path, 'r') as f:
                    data = json.load(f)
                    self._todos = [TodoItem(**item) for item in data]
            except (json.JSONDecodeError, FileNotFoundError, KeyError) as e:
                print(f"Warning: Could not load todos from {self._storage_path}: {e}")
                self._todos = []
    
    def _save_todos(self) -> None:
        """Save todos to persistent storage if configured"""
        if self._storage_path:
            try:
                self._storage_path.parent.mkdir(parents=True, exist_ok=True)
                with open(self._storage_path, 'w') as f:
                    json.dump([todo.dict() for todo in self._todos], f, indent=2)
            except Exception as e:
                print(f"Warning: Could not save todos to {self._storage_path}: {e}")
    
    def _validate_business_rules(self, todos: List[TodoItem]) -> List[str]:
        """
        Validate business rules for todo management.
        
        Returns:
            List of validation error messages
        """
        errors = []
        
        # Check for duplicate IDs
        ids = [todo.id for todo in todos]
        if len(ids) != len(set(ids)):
            errors.append("Duplicate todo IDs found")
        
        # Check for multiple in_progress tasks
        in_progress_count = sum(1 for todo in todos if todo.status == TodoStatus.IN_PROGRESS)
        if in_progress_count > 1:
            errors.append(
                f"Found {in_progress_count} tasks in progress. "
                "Only one task should be in progress at a time."
            )
        
        # Validate content is meaningful
        for todo in todos:
            if len(todo.content.strip()) < 5:
                errors.append(f"Todo '{todo.id}' has insufficient content description")
        
        return errors
    
    def _generate_todo_id(self, content: str) -> str:
        """Generate a unique ID for a todo item based on content"""
        # Create a readable ID based on content
        base_id = content.lower().replace(' ', '_')[:20]
        # Remove special characters
        base_id = ''.join(c for c in base_id if c.isalnum() or c == '_')
        
        # Ensure uniqueness
        existing_ids = {todo.id for todo in self._todos}
        if base_id not in existing_ids:
            return base_id
        
        # Add suffix if needed
        counter = 1
        while f"{base_id}_{counter}" in existing_ids:
            counter += 1
        return f"{base_id}_{counter}"
    
    def _merge_todos(self, new_todos: List[TodoItem]) -> List[TodoItem]:
        """
        Merge new todos with existing ones, updating timestamps appropriately.
        
        Args:
            new_todos: List of new todo items to merge
            
        Returns:
            Merged and updated todo list
        """
        # Create lookup for existing todos
        existing_todos = {todo.id: todo for todo in self._todos}
        merged_todos = []
        
        for new_todo in new_todos:
            if new_todo.id in existing_todos:
                # Update existing todo
                existing = existing_todos[new_todo.id]
                updated_todo = new_todo.copy()
                updated_todo.created_at = existing.created_at
                updated_todo.updated_at = datetime.now().isoformat()
                merged_todos.append(updated_todo)
            else:
                # Add new todo
                new_todo.created_at = datetime.now().isoformat()
                new_todo.updated_at = datetime.now().isoformat()
                merged_todos.append(new_todo)
        
        return merged_todos
    
    def _format_todo_summary(self, todos: List[TodoItem]) -> str:
        """Format a summary of the current todo list"""
        if not todos:
            return "No todos currently active."
        
        summary_lines = ["Current Todo List:"]
        
        # Group by status
        by_status = {}
        for todo in todos:
            if todo.status not in by_status:
                by_status[todo.status] = []
            by_status[todo.status].append(todo)
        
        # Format each status group
        status_order = [TodoStatus.IN_PROGRESS, TodoStatus.PENDING, TodoStatus.COMPLETED]
        
        for status in status_order:
            if status in by_status:
                status_name = status.value.replace('_', ' ').title()
                summary_lines.append(f"\n{status_name}:")
                for todo in by_status[status]:
                    priority_marker = {
                        TodoPriority.HIGH: "🔴",
                        TodoPriority.MEDIUM: "🟡", 
                        TodoPriority.LOW: "🟢"
                    }.get(todo.priority, "")
                    summary_lines.append(f"  {priority_marker} {todo.content} (ID: {todo.id})")
        
        return "\n".join(summary_lines)
    
    def _run(self, todos: List[TodoItem]) -> str:
        """
        Execute the todo write operation.
        
        Args:
            todos: List of todo items to process
            
        Returns:
            Summary of the operation results
        """
        try:
            # Validate business rules
            validation_errors = self._validate_business_rules(todos)
            if validation_errors:
                return f"Validation errors:\n" + "\n".join(f"- {error}" for error in validation_errors)
            
            # Generate IDs for todos that don't have them
            for todo in todos:
                if not todo.id or todo.id.strip() == "":
                    todo.id = self._generate_todo_id(todo.content)
            
            # Merge with existing todos
            self._todos = self._merge_todos(todos)
            
            # Save to persistent storage
            self._save_todos()
            
            # Generate summary
            summary = self._format_todo_summary(self._todos)
            
            # Add usage guidance
            in_progress = [t for t in self._todos if t.status == TodoStatus.IN_PROGRESS]
            if len(in_progress) == 0:
                summary += "\n\n💡 Tip: Mark a task as 'in_progress' before starting work on it."
            elif len(in_progress) == 1:
                summary += f"\n\n▶️ Currently working on: {in_progress[0].content}"
            
            completed_count = len([t for t in self._todos if t.status == TodoStatus.COMPLETED])
            pending_count = len([t for t in self._todos if t.status == TodoStatus.PENDING])
            
            summary += f"\n\n📊 Progress: {completed_count} completed, {pending_count} pending"
            
            return summary
            
        except Exception as e:
            return f"Error processing todos: {str(e)}"
    
    async def _arun(self, todos: List[TodoItem]) -> str:
        """Async version of the run method"""
        return self._run(todos)
    
    def get_current_todos(self) -> List[TodoItem]:
        """Get the current list of todos"""
        return self._todos.copy()
    
    def clear_todos(self) -> str:
        """Clear all todos"""
        self._todos = []
        self._save_todos()
        return "All todos cleared."
    
    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about current todos"""
        if not self._todos:
            return {"total": 0}
        
        stats = {
            "total": len(self._todos),
            "by_status": {},
            "by_priority": {},
            "oldest_pending": None,
            "current_in_progress": None
        }
        
        for todo in self._todos:
            # Count by status
            status_key = todo.status.value
            stats["by_status"][status_key] = stats["by_status"].get(status_key, 0) + 1
            
            # Count by priority
            priority_key = todo.priority.value
            stats["by_priority"][priority_key] = stats["by_priority"].get(priority_key, 0) + 1
            
            # Find oldest pending
            if todo.status == TodoStatus.PENDING:
                if not stats["oldest_pending"] or todo.created_at < stats["oldest_pending"]["created_at"]:
                    stats["oldest_pending"] = {
                        "id": todo.id,
                        "content": todo.content,
                        "created_at": todo.created_at
                    }
            
            # Find current in progress
            if todo.status == TodoStatus.IN_PROGRESS:
                stats["current_in_progress"] = {
                    "id": todo.id,
                    "content": todo.content,
                    "started_at": todo.updated_at
                }
        
        return stats


def create_todo_write_tool(storage_path: Optional[str] = None) -> TodoWriteTool:
    """
    Factory function to create a TodoWrite tool instance.
    
    Args:
        storage_path: Optional path for persistent todo storage
        
    Returns:
        Configured TodoWriteTool instance
    """
    return TodoWriteTool(storage_path=storage_path)


# Example usage and helper functions
def create_todo_from_dict(data: Dict[str, Any]) -> TodoItem:
    """Helper function to create TodoItem from dictionary"""
    return TodoItem(**data)


def create_simple_todo(
    content: str, 
    status: str = "pending", 
    priority: str = "medium",
    todo_id: Optional[str] = None
) -> TodoItem:
    """
    Helper function to create a simple todo item.
    
    Args:
        content: Description of the todo item
        status: Status (pending, in_progress, completed)
        priority: Priority level (high, medium, low)
        todo_id: Optional custom ID, will be generated if not provided
        
    Returns:
        TodoItem instance
    """
    if not todo_id:
        todo_id = str(uuid.uuid4())[:8]
    
    return TodoItem(
        content=content,
        status=TodoStatus(status),
        priority=TodoPriority(priority),
        id=todo_id
    )
