"""
Usage examples for the TodoWrite tool

This module demonstrates various usage patterns and integration approaches
for the TodoWrite tool in LangGraph applications.
"""

import asyncio
from typing import List, Dict, Any
from pathlib import Path

from langchain_core.messages import HumanMessage, AIMessage
from langgraph.graph import StateGraph, END
from langgraph.graph.state import CompiledStateGraph

from .todo_write_tool import (
    TodoWriteTool, 
    TodoItem, 
    TodoStatus, 
    TodoPriority,
    create_todo_write_tool,
    create_simple_todo
)
from .todo_validation import validate_todos, suggest_improvements


# Basic Usage Examples
def example_basic_usage():
    """Demonstrate basic todo creation and management"""
    print("=== Basic TodoWrite Tool Usage ===\n")
    
    # Create tool instance
    tool = create_todo_write_tool(storage_path="/tmp/todos.json")
    
    # Create some example todos
    todos = [
        create_simple_todo("Implement user authentication", "pending", "high", "auth_impl"),
        create_simple_todo("Add dark mode toggle", "pending", "medium", "dark_mode"),
        create_simple_todo("Write unit tests", "pending", "high", "unit_tests"),
        create_simple_todo("Update documentation", "pending", "low", "docs_update")
    ]
    
    # Execute the tool
    result = tool._run(todos)
    print("Initial todo list creation:")
    print(result)
    print("\n" + "="*50 + "\n")
    
    # Update a todo to in_progress
    todos[0].status = TodoStatus.IN_PROGRESS
    result = tool._run(todos)
    print("After marking auth implementation as in progress:")
    print(result)
    print("\n" + "="*50 + "\n")
    
    # Complete a todo and add a new one
    todos[0].status = TodoStatus.COMPLETED
    todos.append(create_simple_todo("Deploy to staging", "pending", "medium", "deploy_staging"))
    
    result = tool._run(todos)
    print("After completing auth and adding deployment task:")
    print(result)


def example_validation():
    """Demonstrate todo validation features"""
    print("=== Todo Validation Examples ===\n")
    
    # Create some todos with validation issues
    todos = [
        create_simple_todo("Fix bug", "pending", "high", "fix_bug"),  # Too short content
        create_simple_todo("Implement comprehensive user authentication system with OAuth2 integration", "pending", "high", "auth"),
        create_simple_todo("Test feature", "in_progress", "medium", "test_1"),
        create_simple_todo("Debug issue", "in_progress", "low", "debug_1"),  # Multiple in_progress
        create_simple_todo("Implement feature X with proper error handling and logging", "pending", "high", "feature_x")
    ]
    
    # Validate the todos
    is_valid, summary = validate_todos(todos, strict_mode=True)
    
    print(f"Validation result: {'VALID' if is_valid else 'INVALID'}")
    print(f"Errors: {summary['error_count']}")
    print(f"Warnings: {summary['warning_count']}")
    
    if summary['errors']:
        print("\nValidation Errors:")
        for error in summary['errors']:
            print(f"  - {error}")
    
    if summary['warnings']:
        print("\nValidation Warnings:")
        for warning in summary['warnings']:
            print(f"  - {warning}")
    
    # Get improvement suggestions
    suggestions = suggest_improvements(todos)
    if suggestions:
        print("\nSuggested Improvements:")
        for suggestion in suggestions:
            print(f"  - {suggestion}")


# LangGraph Integration Examples
class TodoState(dict):
    """State class for LangGraph integration"""
    todos: List[TodoItem]
    current_task: str
    completed_tasks: List[str]
    messages: List[Any]


def create_todo_agent_graph() -> CompiledStateGraph:
    """Create a LangGraph agent that uses the TodoWrite tool"""
    
    # Initialize the tool
    todo_tool = create_todo_write_tool(storage_path="/tmp/agent_todos.json")
    
    def plan_tasks(state: TodoState) -> TodoState:
        """Node to plan tasks based on user input"""
        last_message = state["messages"][-1]
        
        if isinstance(last_message, HumanMessage):
            user_request = last_message.content
            
            # Simple task planning logic
            if "authentication" in user_request.lower():
                planned_todos = [
                    create_simple_todo("Design authentication schema", "pending", "high", "auth_schema"),
                    create_simple_todo("Implement OAuth2 provider integration", "pending", "high", "oauth_impl"),
                    create_simple_todo("Create login/logout endpoints", "pending", "medium", "auth_endpoints"),
                    create_simple_todo("Add authentication middleware", "pending", "medium", "auth_middleware"),
                    create_simple_todo("Write authentication tests", "pending", "high", "auth_tests")
                ]
            elif "api" in user_request.lower():
                planned_todos = [
                    create_simple_todo("Design API schema", "pending", "high", "api_schema"),
                    create_simple_todo("Implement CRUD endpoints", "pending", "high", "crud_endpoints"),
                    create_simple_todo("Add input validation", "pending", "medium", "input_validation"),
                    create_simple_todo("Write API documentation", "pending", "low", "api_docs")
                ]
            else:
                planned_todos = [
                    create_simple_todo("Analyze requirements", "pending", "high", "analyze_req"),
                    create_simple_todo("Create implementation plan", "pending", "medium", "impl_plan"),
                    create_simple_todo("Begin implementation", "pending", "medium", "begin_impl")
                ]
            
            # Update todos using the tool
            result = todo_tool._run(planned_todos)
            
            state["todos"] = todo_tool.get_current_todos()
            state["messages"].append(AIMessage(content=f"I've planned the following tasks:\n{result}"))
        
        return state
    
    def execute_task(state: TodoState) -> TodoState:
        """Node to execute the current task"""
        # Find the next pending task or current in_progress task
        current_todos = todo_tool.get_current_todos()
        
        in_progress = [t for t in current_todos if t.status == TodoStatus.IN_PROGRESS]
        pending = [t for t in current_todos if t.status == TodoStatus.PENDING]
        
        if not in_progress and pending:
            # Start the next pending task
            next_task = pending[0]
            next_task.status = TodoStatus.IN_PROGRESS
            
            # Update the todo list
            result = todo_tool._run(current_todos)
            state["current_task"] = next_task.content
            state["messages"].append(AIMessage(content=f"Starting task: {next_task.content}"))
        
        elif in_progress:
            # Simulate task completion
            current_task = in_progress[0]
            current_task.status = TodoStatus.COMPLETED
            
            # Update the todo list
            result = todo_tool._run(current_todos)
            
            state["completed_tasks"] = state.get("completed_tasks", [])
            state["completed_tasks"].append(current_task.content)
            state["current_task"] = ""
            state["messages"].append(AIMessage(content=f"Completed task: {current_task.content}"))
        
        state["todos"] = todo_tool.get_current_todos()
        return state
    
    def check_completion(state: TodoState) -> str:
        """Conditional node to check if all tasks are completed"""
        current_todos = todo_tool.get_current_todos()
        pending_or_in_progress = [
            t for t in current_todos 
            if t.status in [TodoStatus.PENDING, TodoStatus.IN_PROGRESS]
        ]
        
        if not pending_or_in_progress:
            return "complete"
        else:
            return "continue"
    
    # Create the graph
    workflow = StateGraph(TodoState)
    
    # Add nodes
    workflow.add_node("plan_tasks", plan_tasks)
    workflow.add_node("execute_task", execute_task)
    
    # Add edges
    workflow.set_entry_point("plan_tasks")
    workflow.add_edge("plan_tasks", "execute_task")
    workflow.add_conditional_edges(
        "execute_task",
        check_completion,
        {
            "continue": "execute_task",
            "complete": END
        }
    )
    
    return workflow.compile()


async def example_langgraph_integration():
    """Demonstrate LangGraph integration with TodoWrite tool"""
    print("=== LangGraph Integration Example ===\n")
    
    # Create the agent graph
    graph = create_todo_agent_graph()
    
    # Initial state
    initial_state = TodoState({
        "todos": [],
        "current_task": "",
        "completed_tasks": [],
        "messages": [HumanMessage(content="Please implement user authentication for my web application")]
    })
    
    # Run the graph
    final_state = await graph.ainvoke(initial_state)
    
    print("Conversation flow:")
    for message in final_state["messages"]:
        role = "User" if isinstance(message, HumanMessage) else "Assistant"
        print(f"{role}: {message.content}\n")
    
    print(f"Completed tasks: {final_state.get('completed_tasks', [])}")


# Advanced Examples
def example_complex_project():
    """Demonstrate managing a complex project with multiple phases"""
    print("=== Complex Project Management Example ===\n")
    
    tool = create_todo_write_tool(storage_path="/tmp/complex_project.json")
    
    # Phase 1: Planning and Setup
    phase1_todos = [
        create_simple_todo("Analyze project requirements", "completed", "high", "req_analysis"),
        create_simple_todo("Set up development environment", "completed", "high", "dev_setup"),
        create_simple_todo("Create project structure", "completed", "medium", "project_structure"),
        create_simple_todo("Initialize version control", "completed", "medium", "version_control")
    ]
    
    # Phase 2: Core Implementation
    phase2_todos = [
        create_simple_todo("Implement user management system", "in_progress", "high", "user_mgmt"),
        create_simple_todo("Create database models", "pending", "high", "db_models"),
        create_simple_todo("Implement API endpoints", "pending", "high", "api_endpoints"),
        create_simple_todo("Add authentication middleware", "pending", "medium", "auth_middleware")
    ]
    
    # Phase 3: Testing and Quality Assurance
    phase3_todos = [
        create_simple_todo("Write unit tests", "pending", "high", "unit_tests"),
        create_simple_todo("Implement integration tests", "pending", "medium", "integration_tests"),
        create_simple_todo("Perform security audit", "pending", "high", "security_audit"),
        create_simple_todo("Code review and refactoring", "pending", "medium", "code_review")
    ]
    
    # Phase 4: Deployment and Documentation
    phase4_todos = [
        create_simple_todo("Create deployment scripts", "pending", "medium", "deploy_scripts"),
        create_simple_todo("Set up CI/CD pipeline", "pending", "medium", "cicd_setup"),
        create_simple_todo("Write user documentation", "pending", "low", "user_docs"),
        create_simple_todo("Create API documentation", "pending", "low", "api_docs")
    ]
    
    # Combine all phases
    all_todos = phase1_todos + phase2_todos + phase3_todos + phase4_todos
    
    # Execute and display
    result = tool._run(all_todos)
    print("Complex project todo list:")
    print(result)
    
    # Get statistics
    stats = tool.get_stats()
    print(f"\nProject Statistics:")
    print(f"Total tasks: {stats['total']}")
    print(f"Completed: {stats['by_status'].get('completed', 0)}")
    print(f"In Progress: {stats['by_status'].get('in_progress', 0)}")
    print(f"Pending: {stats['by_status'].get('pending', 0)}")
    
    if stats['current_in_progress']:
        print(f"Currently working on: {stats['current_in_progress']['content']}")


def example_team_collaboration():
    """Example of using todos for team collaboration"""
    print("=== Team Collaboration Example ===\n")
    
    # Simulate different team members' tools
    frontend_tool = create_todo_write_tool(storage_path="/tmp/frontend_todos.json")
    backend_tool = create_todo_write_tool(storage_path="/tmp/backend_todos.json")
    devops_tool = create_todo_write_tool(storage_path="/tmp/devops_todos.json")
    
    # Frontend todos
    frontend_todos = [
        create_simple_todo("Create responsive navbar component", "completed", "high", "navbar"),
        create_simple_todo("Implement user dashboard", "in_progress", "high", "dashboard"),
        create_simple_todo("Add form validation", "pending", "medium", "form_validation"),
        create_simple_todo("Optimize bundle size", "pending", "low", "bundle_opt")
    ]
    
    # Backend todos
    backend_todos = [
        create_simple_todo("Design RESTful API", "completed", "high", "api_design"),
        create_simple_todo("Implement user authentication", "completed", "high", "auth_impl"),
        create_simple_todo("Create data models", "in_progress", "high", "data_models"),
        create_simple_todo("Add logging and monitoring", "pending", "medium", "logging")
    ]
    
    # DevOps todos
    devops_todos = [
        create_simple_todo("Set up Docker containers", "completed", "high", "docker_setup"),
        create_simple_todo("Configure CI/CD pipeline", "in_progress", "high", "cicd_config"),
        create_simple_todo("Set up monitoring alerts", "pending", "medium", "monitoring"),
        create_simple_todo("Implement backup strategy", "pending", "low", "backup_strategy")
    ]
    
    # Execute each team's todos
    teams = [
        ("Frontend Team", frontend_tool, frontend_todos),
        ("Backend Team", backend_tool, backend_todos),
        ("DevOps Team", devops_tool, devops_todos)
    ]
    
    for team_name, tool, todos in teams:
        print(f"{team_name} Progress:")
        result = tool._run(todos)
        print(result)
        print("\n" + "-"*40 + "\n")


# Best Practices Examples
def example_best_practices():
    """Demonstrate best practices for todo management"""
    print("=== Best Practices Examples ===\n")
    
    tool = create_todo_write_tool()
    
    # Good todo examples
    good_todos = [
        create_simple_todo(
            "Implement JWT authentication with refresh token mechanism", 
            "pending", "high", "jwt_auth"
        ),
        create_simple_todo(
            "Add input validation for user registration form with error messages", 
            "pending", "medium", "input_validation"
        ),
        create_simple_todo(
            "Write comprehensive unit tests for authentication service", 
            "pending", "high", "auth_tests"
        ),
        create_simple_todo(
            "Update API documentation with new endpoint specifications", 
            "pending", "low", "api_docs"
        )
    ]
    
    print("✅ Good Todo Examples (Specific, Actionable, Clear Priority):")
    result = tool._run(good_todos)
    print(result)
    print("\n" + "="*50 + "\n")
    
    # Clear the todos for the next example
    tool.clear_todos()
    
    # Bad todo examples (for educational purposes)
    bad_todos = [
        create_simple_todo("Fix stuff", "pending", "high", "fix_stuff"),  # Too vague
        create_simple_todo("Work on authentication", "pending", "high", "auth_work"),  # Not specific
        create_simple_todo("Make it better", "pending", "medium", "improve"),  # No clear action
        create_simple_todo("Testing", "pending", "low", "testing")  # What kind of testing?
    ]
    
    print("❌ Poor Todo Examples (Vague, Not Actionable):")
    result = tool._run(bad_todos)
    print(result)
    
    # Validate and show issues
    is_valid, summary = validate_todos(bad_todos, strict_mode=True)
    
    if summary['warnings']:
        print("\nValidation Warnings for Poor Examples:")
        for warning in summary['warnings']:
            print(f"  - {warning}")


# Main demonstration function
def run_all_examples():
    """Run all examples to demonstrate TodoWrite tool capabilities"""
    examples = [
        ("Basic Usage", example_basic_usage),
        ("Validation", example_validation),
        ("Complex Project", example_complex_project),
        ("Team Collaboration", example_team_collaboration),
        ("Best Practices", example_best_practices)
    ]
    
    for title, example_func in examples:
        print(f"\n{'='*60}")
        print(f"  {title}")
        print(f"{'='*60}\n")
        
        try:
            example_func()
        except Exception as e:
            print(f"Error running {title} example: {e}")
        
        print(f"\n{'='*60}\n")


async def run_async_examples():
    """Run examples that require async execution"""
    print("\n" + "="*60)
    print("  Async Examples")
    print("="*60 + "\n")
    
    try:
        await example_langgraph_integration()
    except Exception as e:
        print(f"Error running LangGraph example: {e}")


if __name__ == "__main__":
    # Run synchronous examples
    run_all_examples()
    
    # Run asynchronous examples
    asyncio.run(run_async_examples())
