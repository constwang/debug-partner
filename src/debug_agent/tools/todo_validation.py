"""
Validation utilities for TodoWrite tool

This module provides comprehensive validation functions for todo items,
ensuring data integrity and business rule compliance.
"""

import re
from typing import List, Dict, Set, Optional, Tuple
from datetime import datetime, timedelta

try:
    from .todo_write_tool import TodoItem, TodoStatus, TodoPriority
except ImportError:
    # Fallback for direct imports
    from todo_write_tool import TodoItem, TodoStatus, TodoPriority


class TodoValidationError(Exception):
    """Custom exception for todo validation errors"""
    pass


class TodoValidator:
    """
    Comprehensive validator for todo items and todo lists.
    
    Provides validation for individual items, business rules,
    and todo list consistency.
    """
    
    # Configuration
    MIN_CONTENT_LENGTH = 5
    MAX_CONTENT_LENGTH = 500
    MAX_TODOS_PER_SESSION = 50
    VALID_ID_PATTERN = re.compile(r'^[a-zA-Z0-9_-]+$')
    
    def __init__(self, strict_mode: bool = False):
        """
        Initialize validator.
        
        Args:
            strict_mode: If True, applies stricter validation rules
        """
        self.strict_mode = strict_mode
        self.validation_errors: List[str] = []
        self.validation_warnings: List[str] = []
    
    def clear_errors(self) -> None:
        """Clear accumulated validation errors and warnings"""
        self.validation_errors.clear()
        self.validation_warnings.clear()
    
    def validate_todo_item(self, todo: TodoItem) -> bool:
        """
        Validate a single todo item.
        
        Args:
            todo: TodoItem to validate
            
        Returns:
            True if valid, False otherwise
        """
        is_valid = True
        
        # Validate content
        if not self._validate_content(todo.content):
            is_valid = False
        
        # Validate ID
        if not self._validate_id(todo.id):
            is_valid = False
        
        # Validate status and priority (automatically validated by Pydantic enum)
        
        # Validate timestamps if present
        if not self._validate_timestamps(todo):
            is_valid = False
        
        # Additional strict mode validations
        if self.strict_mode:
            if not self._validate_content_quality(todo.content):
                is_valid = False
        
        return is_valid
    
    def validate_todo_list(self, todos: List[TodoItem]) -> bool:
        """
        Validate a list of todo items and business rules.
        
        Args:
            todos: List of todo items to validate
            
        Returns:
            True if all validation passes, False otherwise
        """
        is_valid = True
        
        # Check individual items
        for i, todo in enumerate(todos):
            if not self.validate_todo_item(todo):
                self.validation_errors.append(f"Todo item {i} ({todo.id}) failed validation")
                is_valid = False
        
        # Check business rules
        if not self._validate_business_rules(todos):
            is_valid = False
        
        # Check list constraints
        if not self._validate_list_constraints(todos):
            is_valid = False
        
        return is_valid
    
    def _validate_content(self, content: str) -> bool:
        """Validate todo content"""
        if not content or not content.strip():
            self.validation_errors.append("Todo content cannot be empty")
            return False
        
        content = content.strip()
        
        if len(content) < self.MIN_CONTENT_LENGTH:
            self.validation_errors.append(
                f"Todo content too short (minimum {self.MIN_CONTENT_LENGTH} characters)"
            )
            return False
        
        if len(content) > self.MAX_CONTENT_LENGTH:
            self.validation_errors.append(
                f"Todo content too long (maximum {self.MAX_CONTENT_LENGTH} characters)"
            )
            return False
        
        return True
    
    def _validate_id(self, todo_id: str) -> bool:
        """Validate todo ID format and requirements"""
        if not todo_id or not todo_id.strip():
            self.validation_errors.append("Todo ID cannot be empty")
            return False
        
        todo_id = todo_id.strip()
        
        if not self.VALID_ID_PATTERN.match(todo_id):
            self.validation_errors.append(
                "Todo ID can only contain letters, numbers, hyphens, and underscores"
            )
            return False
        
        if len(todo_id) > 50:
            self.validation_errors.append("Todo ID too long (maximum 50 characters)")
            return False
        
        return True
    
    def _validate_timestamps(self, todo: TodoItem) -> bool:
        """Validate timestamp formats and logical consistency"""
        try:
            if todo.created_at:
                created = datetime.fromisoformat(todo.created_at.replace('Z', '+00:00'))
                
                # Check if created_at is not in the future
                if created > datetime.now():
                    self.validation_warnings.append(
                        f"Todo {todo.id} has future creation timestamp"
                    )
            
            if todo.updated_at:
                updated = datetime.fromisoformat(todo.updated_at.replace('Z', '+00:00'))
                
                # Check if updated_at is not in the future
                if updated > datetime.now():
                    self.validation_warnings.append(
                        f"Todo {todo.id} has future update timestamp"
                    )
                
                # Check logical order if both timestamps exist
                if todo.created_at:
                    created = datetime.fromisoformat(todo.created_at.replace('Z', '+00:00'))
                    if updated < created:
                        self.validation_errors.append(
                            f"Todo {todo.id} updated timestamp is before created timestamp"
                        )
                        return False
        
        except ValueError as e:
            self.validation_errors.append(f"Invalid timestamp format: {e}")
            return False
        
        return True
    
    def _validate_content_quality(self, content: str) -> bool:
        """Strict mode validation for content quality"""
        content = content.strip()
        
        # Check for meaningful content (not just placeholder text)
        placeholder_patterns = [
            r'^todo\s*\d*$',
            r'^task\s*\d*$',
            r'^item\s*\d*$',
            r'^test\s*item$',
            r'^placeholder',
        ]
        
        for pattern in placeholder_patterns:
            if re.match(pattern, content.lower()):
                self.validation_warnings.append(
                    "Todo content appears to be placeholder text"
                )
                break
        
        # Check for actionable language
        actionable_verbs = [
            'implement', 'create', 'add', 'fix', 'update', 'remove', 'refactor',
            'test', 'deploy', 'configure', 'setup', 'install', 'debug', 'review'
        ]
        
        has_actionable_verb = any(verb in content.lower() for verb in actionable_verbs)
        if not has_actionable_verb:
            self.validation_warnings.append(
                "Todo content should start with an actionable verb"
            )
        
        return True
    
    def _validate_business_rules(self, todos: List[TodoItem]) -> bool:
        """Validate business rules across the todo list"""
        is_valid = True
        
        # Check for duplicate IDs
        ids = [todo.id for todo in todos]
        if len(ids) != len(set(ids)):
            duplicates = [id_ for id_ in ids if ids.count(id_) > 1]
            self.validation_errors.append(f"Duplicate todo IDs found: {set(duplicates)}")
            is_valid = False
        
        # Check for multiple in_progress tasks
        in_progress_todos = [todo for todo in todos if todo.status == TodoStatus.IN_PROGRESS]
        if len(in_progress_todos) > 1:
            self.validation_errors.append(
                f"Multiple todos in progress: {[t.id for t in in_progress_todos]}. "
                "Only one task should be in progress at a time."
            )
            is_valid = False
        
        # Check for logical task dependencies (if in strict mode)
        if self.strict_mode:
            self._validate_task_dependencies(todos)
        
        return is_valid
    
    def _validate_list_constraints(self, todos: List[TodoItem]) -> bool:
        """Validate constraints on the todo list as a whole"""
        # Check maximum number of todos
        if len(todos) > self.MAX_TODOS_PER_SESSION:
            self.validation_warnings.append(
                f"Large number of todos ({len(todos)}). "
                f"Consider breaking into smaller sessions (max recommended: {self.MAX_TODOS_PER_SESSION})"
            )
        
        # Check for balanced priorities
        priority_counts = {}
        for todo in todos:
            if todo.status != TodoStatus.COMPLETED:
                priority_counts[todo.priority] = priority_counts.get(todo.priority, 0) + 1
        
        total_active = sum(priority_counts.values())
        if total_active > 0:
            high_priority_ratio = priority_counts.get(TodoPriority.HIGH, 0) / total_active
            if high_priority_ratio > 0.5:
                self.validation_warnings.append(
                    "More than 50% of active todos are high priority. "
                    "Consider reviewing priority assignments."
                )
        
        return True
    
    def _validate_task_dependencies(self, todos: List[TodoItem]) -> None:
        """Validate logical task dependencies (strict mode only)"""
        # Check for common dependency patterns
        setup_keywords = ['setup', 'install', 'configure', 'initialize']
        implementation_keywords = ['implement', 'create', 'add', 'build']
        test_keywords = ['test', 'verify', 'validate']
        
        has_setup = any(
            any(keyword in todo.content.lower() for keyword in setup_keywords)
            for todo in todos if todo.status != TodoStatus.COMPLETED
        )
        
        has_implementation = any(
            any(keyword in todo.content.lower() for keyword in implementation_keywords)
            for todo in todos if todo.status != TodoStatus.COMPLETED
        )
        
        has_testing = any(
            any(keyword in todo.content.lower() for keyword in test_keywords)
            for todo in todos if todo.status != TodoStatus.COMPLETED
        )
        
        # Warn about potentially missing dependencies
        if has_implementation and not has_setup:
            self.validation_warnings.append(
                "Implementation tasks found without setup tasks. "
                "Consider adding environment setup tasks."
            )
        
        if has_implementation and not has_testing:
            self.validation_warnings.append(
                "Implementation tasks found without testing tasks. "
                "Consider adding testing and validation tasks."
            )
    
    def get_validation_summary(self) -> Dict[str, any]:
        """Get a summary of validation results"""
        return {
            "errors": self.validation_errors.copy(),
            "warnings": self.validation_warnings.copy(),
            "error_count": len(self.validation_errors),
            "warning_count": len(self.validation_warnings),
            "is_valid": len(self.validation_errors) == 0
        }


def validate_todos(
    todos: List[TodoItem], 
    strict_mode: bool = False
) -> Tuple[bool, Dict[str, any]]:
    """
    Convenience function to validate a list of todos.
    
    Args:
        todos: List of todo items to validate
        strict_mode: Whether to apply strict validation rules
        
    Returns:
        Tuple of (is_valid, validation_summary)
    """
    validator = TodoValidator(strict_mode=strict_mode)
    is_valid = validator.validate_todo_list(todos)
    summary = validator.get_validation_summary()
    
    return is_valid, summary


def suggest_improvements(todos: List[TodoItem]) -> List[str]:
    """
    Suggest improvements for a todo list.
    
    Args:
        todos: List of todo items to analyze
        
    Returns:
        List of improvement suggestions
    """
    suggestions = []
    
    # Analyze completion rate
    completed = len([t for t in todos if t.status == TodoStatus.COMPLETED])
    total = len(todos)
    
    if total > 0:
        completion_rate = completed / total
        
        if completion_rate < 0.3:
            suggestions.append("Consider breaking large tasks into smaller, more manageable ones")
        elif completion_rate > 0.8:
            suggestions.append("Great progress! Consider adding new tasks or goals")
    
    # Analyze task age (if timestamps are available)
    old_pending_tasks = []
    current_time = datetime.now()
    
    for todo in todos:
        if todo.status == TodoStatus.PENDING and todo.created_at:
            try:
                created = datetime.fromisoformat(todo.created_at.replace('Z', '+00:00'))
                age = current_time - created
                if age > timedelta(days=7):  # Tasks older than a week
                    old_pending_tasks.append(todo.id)
            except ValueError:
                continue
    
    if old_pending_tasks:
        suggestions.append(
            f"Consider reviewing old pending tasks: {', '.join(old_pending_tasks)}"
        )
    
    # Check for priority distribution
    pending_todos = [t for t in todos if t.status == TodoStatus.PENDING]
    if pending_todos:
        high_priority = len([t for t in pending_todos if t.priority == TodoPriority.HIGH])
        if high_priority == 0:
            suggestions.append("Consider prioritizing some pending tasks as high priority")
        elif high_priority == len(pending_todos):
            suggestions.append("Not all tasks can be high priority - consider reviewing priorities")
    
    return suggestions
