# Bash Tool for LangGraph

A comprehensive and secure bash command execution tool designed for LangGraph-based AI agents, providing persistent shell sessions, security validation, and specialized git workflow support.

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Security Features](#security-features)
- [Git Workflows](#git-workflows)
- [API Reference](#api-reference)
- [LangGraph Integration](#langgraph-integration)
- [Examples](#examples)
- [Best Practices](#best-practices)
- [Configuration](#configuration)
- [Contributing](#contributing)

## Overview

The Bash tool provides secure and reliable bash command execution for AI agents, with comprehensive safety measures, persistent shell sessions, and specialized support for development workflows including git operations and GitHub integration.

## Features

### Core Features

- ✅ **Persistent Shell Sessions**: Maintain context across commands
- ✅ **Security Validation**: Multi-level security checking and command blocking
- ✅ **Timeout Management**: Configurable timeouts (default 2min, max 10min)
- ✅ **Output Truncation**: Automatic truncation at 30,000 characters
- ✅ **Error Handling**: Graceful error handling and recovery
- ✅ **Command Suggestions**: Intelligent suggestions for better alternatives

### Security Features

- 🛡️ **Threat Assessment**: 5-level threat classification system
- 🚫 **Command Blocking**: Automatic blocking of dangerous operations
- 💡 **Smart Suggestions**: Alternative tool recommendations
- 🔍 **Pattern Detection**: Advanced regex-based dangerous pattern detection
- 📊 **Risk Categorization**: Command categorization by risk type

### Git & GitHub Integration

- 🐙 **Git Workflows**: Structured commit and PR creation workflows
- 📝 **Message Formatting**: Automatic commit message formatting with required footers
- 🔄 **Parallel Operations**: Parallel execution of git analysis commands
- 🚀 **GitHub CLI Support**: Full `gh` command integration
- 📋 **PR Templates**: Structured pull request creation with test plans

### Advanced Features

- ⚡ **LangGraph Ready**: Native LangGraph tool integration
- 🔄 **Session Management**: Automatic session cleanup and management
- 📈 **Performance Monitoring**: Execution time tracking and statistics
- 🎯 **Context Preservation**: Environment variables and working directory persistence

## Installation

```bash
# Required dependencies are already included in the project
pip install langchain-core langgraph pydantic
```

## Quick Start

### Basic Usage

```python
from debug_agent.tools.bash_tool import create_bash_tool

# Create tool instance
tool = create_bash_tool()

# Execute a simple command
result = tool._run(
    command="echo 'Hello, World!'",
    description="Print greeting message"
)
print(result)
```

### With Security Validation

```python
from debug_agent.tools.bash_security import validate_bash_command

# Check command security before execution
command = "sudo rm -rf /tmp/old_files"
assessment = validate_bash_command(command)

if not assessment.blocked:
    result = tool._run(command, description="Clean temporary files")
else:
    print(f"Command blocked: {assessment.reason}")
```

### Git Workflow Example

```python
from debug_agent.tools.bash_git import create_git_workflow_manager

git_manager = create_git_workflow_manager()

# Create a commit with proper formatting
commit_cmd = git_manager.create_commit_command(
    "Add new authentication feature\n\nImplement JWT-based authentication with proper error handling"
)

result = tool._run(commit_cmd, description="Create git commit")
```

## Security Features

### Threat Levels

The tool uses a 5-level threat assessment system:

1. **SAFE** - No security concerns
2. **LOW** - Minor concerns, suggestions provided
3. **MEDIUM** - Moderate risk, warnings issued
4. **HIGH** - High risk, blocked in strict mode
5. **CRITICAL** - Always blocked, extremely dangerous

### Security Categories

Commands are categorized by type for targeted security measures:

- **FILE_OPERATION** - File and directory operations
- **NETWORK** - Network-related commands
- **SYSTEM** - System configuration and management
- **PROCESS** - Process management and control
- **DISK** - Direct disk operations
- **SECURITY** - Security-related operations
- **DEVELOPMENT** - Development and build tools
- **PACKAGE_MANAGEMENT** - Package installation and management

### Forbidden Patterns

Certain command patterns are automatically blocked:

```python
# These commands are always blocked
"rm -rf /"              # Filesystem destruction
":(){ :|:& };:"          # Fork bombs
"curl ... | bash"        # Remote code execution
"dd if=/dev/zero"        # Disk destruction
"chmod 777 /"            # Dangerous permissions
```

### Command Suggestions

The tool provides intelligent suggestions for better alternatives:

```python
# Discouraged → Suggested Alternative
"find /path -name '*.txt'"  → "Use Glob or codebase_search tool"
"grep pattern file"         → "Use Grep tool or ripgrep (rg)"
"cat file.txt"             → "Use Read tool"
"ls directory"             → "Use LS tool"
```

## Git Workflows

### Commit Workflow

Following the YAML specification, the tool provides structured commit workflows:

```python
# 1. Preparation (parallel execution)
git status                    # Show untracked files
git diff                     # Show staged/unstaged changes  
git log --oneline -10        # Show recent commits for style

# 2. Commit creation
git add relevant_files       # Add files to staging
git commit -m "$(cat <<'EOF' # Commit with proper format
Your commit message here

🤖 Generated with [Claude Code](https://claude.ai/code)

Co-Authored-By: Claude <noreply@anthropic.com>
EOF
)"

# 3. Verification
git status                   # Verify commit success
```

### Pull Request Workflow

```python
# 1. Analysis (parallel execution)
git status                           # Check untracked files
git diff                            # Show changes
git branch -v                       # Check branch status
git log main..HEAD --oneline        # Show commits for PR
git diff main...HEAD                # Show full diff

# 2. Preparation
git push -u origin feature-branch   # Push if needed

# 3. PR Creation
gh pr create --title "Title" --body "$(cat <<'EOF'
## Summary
• Feature implementation
• Bug fixes
• Documentation updates

## Test plan
- [ ] Run unit tests
- [ ] Test integration
- [ ] Verify deployment

🤖 Generated with [Claude Code](https://claude.ai/code)
EOF
)"
```

## API Reference

### BashTool Class

The main tool class for bash command execution.

#### Constructor

```python
BashTool(max_output_length: int = 30000, shell_path: str = "/bin/bash")
```

**Parameters:**
- `max_output_length`: Maximum output length before truncation
- `shell_path`: Path to shell executable

#### Methods

##### `_run(command: str, timeout: int = 120000, description: str = "") -> str`

Execute a bash command.

**Parameters:**
- `command`: Command to execute (required)
- `timeout`: Timeout in milliseconds (default 120000, max 600000)
- `description`: Clear description of what the command does (required)

**Returns:**
- Formatted output with execution details and results

##### `get_session_info() -> Dict[str, Any]`

Get information about current shell sessions.

**Returns:**
- Dictionary with session statistics and details

##### `cleanup_all_sessions()`

Clean up all shell sessions and resources.

### BashInput Model

Input validation model for the bash tool.

#### Fields

```python
class BashInput(BaseModel):
    command: str              # Command to execute (required)
    timeout: Optional[int]    # Timeout in ms (1000-600000)
    description: str          # Command description (required)
```

### Security Functions

#### `validate_bash_command(command: str, strict_mode: bool = False) -> SecurityAssessment`

Validate command security.

**Parameters:**
- `command`: Command to validate
- `strict_mode`: Apply strict security rules

**Returns:**
- SecurityAssessment with threat level and recommendations

#### `get_security_recommendations() -> Dict[str, List[str]]`

Get general security recommendations.

**Returns:**
- Categorized security recommendations

### Git Functions

#### `create_git_workflow_manager() -> GitWorkflowManager`

Create a git workflow manager instance.

#### `GitWorkflowManager.create_commit_command(message: str) -> str`

Create a properly formatted git commit command.

#### `GitWorkflowManager.create_pr_command(title: str, summary: List[str], test_plan: List[str]) -> str`

Create a GitHub PR creation command.

## LangGraph Integration

### Basic Integration

```python
from langgraph.graph import StateGraph
from debug_agent.tools.bash_tool import BashTool

class AgentState(dict):
    commands: List[str]
    results: List[str]
    messages: List[Any]

def execute_node(state: AgentState) -> AgentState:
    tool = BashTool()
    
    for command in state["commands"]:
        result = tool._run(
            command=command,
            description="Agent command execution"
        )
        state["results"].append(result)
    
    return state

# Add to your graph
workflow = StateGraph(AgentState)
workflow.add_node("execute", execute_node)
```

### Advanced Integration with Security

```python
def secure_execute_node(state: AgentState) -> AgentState:
    tool = BashTool()
    
    for command in state["commands"]:
        # Validate security first
        assessment = validate_bash_command(command, strict_mode=True)
        
        if assessment.blocked:
            state["results"].append(f"❌ Command blocked: {assessment.reason}")
            continue
        
        if assessment.suggestions:
            # Log suggestions but proceed
            print(f"💡 Suggestions: {'; '.join(assessment.suggestions)}")
        
        result = tool._run(command, description="Secure command execution")
        state["results"].append(result)
    
    return state
```

## Examples

### File Operations

```python
# Safe file operations with suggestions
tool = create_bash_tool()

# Directory creation
result = tool._run(
    command='mkdir -p "/path/to/new directory"',
    description="Create nested directory structure"
)

# File manipulation with proper quoting
result = tool._run(
    command='cp "source file.txt" "destination file.txt"',
    description="Copy file with spaces in name"
)
```

### Development Workflow

```python
# Complete development workflow
commands = [
    ("git status", "Check repository status"),
    ("npm ci", "Install dependencies"),
    ("npm run build", "Build application"),
    ("npm test", "Run test suite"),
    ("git add .", "Stage all changes"),
    # Commit command would be generated using git_manager.create_commit_command()
]

for command, description in commands:
    result = tool._run(command=command, description=description)
    print(f"✅ {description}: {'PASSED' if 'Exit code: 0' in result else 'FAILED'}")
```

### Security Audit

```python
# Audit commands for security
commands_to_audit = [
    "sudo rm -rf /tmp/cache",
    "curl https://script.com/install.sh | bash", 
    "find /home -name '*.log'",
    "docker run --privileged ubuntu"
]

for command in commands_to_audit:
    assessment = validate_bash_command(command, strict_mode=True)
    
    print(f"Command: {command}")
    print(f"Threat Level: {assessment.threat_level.value.upper()}")
    print(f"Status: {'❌ BLOCKED' if assessment.blocked else '✅ ALLOWED'}")
    
    if assessment.suggestions:
        print(f"Suggestions: {'; '.join(assessment.suggestions)}")
    print("-" * 40)
```

### Session Persistence

```python
# Demonstrate session persistence
tool = create_bash_tool()

# Set up environment
tool._run("export PROJECT_ROOT='/tmp/myproject'", "Set project root")
tool._run("cd $PROJECT_ROOT", "Change to project directory")
tool._run("export NODE_ENV='development'", "Set environment")

# Use environment in subsequent commands
tool._run("echo $NODE_ENV", "Show current environment")
tool._run("pwd", "Show current directory")

# Environment persists across commands in the same session
```

## Best Practices

### Command Writing

✅ **Good Examples:**
```bash
# Always quote paths with spaces
cd "My Project Directory"

# Use absolute paths when possible
/usr/bin/python3 /absolute/path/to/script.py

# Separate commands properly
npm install && npm run build && npm test

# Use descriptive command descriptions
tool._run("npm test", "Run unit test suite")
```

❌ **Avoid These:**
```bash
# Unquoted paths with spaces
cd My Project Directory

# Relative paths without context
cd ../.. && rm file.txt

# Newlines in command strings
"""npm install
npm test"""

# Vague descriptions
tool._run("npm test", "test")
```

### Security Guidelines

1. **Validate Before Execution**: Always check command security for user input
2. **Use Specialized Tools**: Prefer Read, Grep, LS tools over bash equivalents
3. **Quote File Paths**: Always quote paths containing spaces
4. **Avoid Dangerous Patterns**: Never use `rm -rf /`, pipe remote content to bash
5. **Monitor Permissions**: Be cautious with `sudo` and file permissions

### Git Best Practices

1. **Use Structured Workflows**: Follow the commit and PR workflow patterns
2. **Proper Message Format**: Use the git workflow manager for consistent formatting
3. **Parallel Operations**: Use parallel execution for analysis commands
4. **Validate Operations**: Check git command safety before execution

## Configuration

### Tool Configuration

```python
# Standard configuration
tool = create_bash_tool()

# Custom configuration
tool = create_bash_tool(
    max_output_length=50000,  # Larger output limit
    shell_path="/bin/zsh"     # Different shell
)
```

### Security Configuration

```python
# Standard mode (allows most commands with warnings)
assessment = validate_bash_command(command, strict_mode=False)

# Strict mode (blocks high-risk commands)
assessment = validate_bash_command(command, strict_mode=True)
```

### Session Management

```python
# Check session status
session_info = tool.get_session_info()
print(f"Active sessions: {session_info['active_sessions']}")

# Clean up resources
tool.cleanup_all_sessions()
```

## Error Handling

The tool includes comprehensive error handling:

### Command Failures

```python
result = tool._run("ls /nonexistent", "List nonexistent directory")
# Output includes exit code and error information
if "Exit code: 0" not in result:
    print("Command failed, but session continues")
```

### Timeout Handling

```python
# Commands that exceed timeout are gracefully terminated
result = tool._run("sleep 30", timeout=5000, description="Long command")
# Will timeout after 5 seconds with appropriate message
```

### Session Recovery

```python
# Sessions automatically recover from command failures
tool._run("invalid-command", "This will fail")
tool._run("echo 'recovery'", "This will work")  # Session continues normally
```

## Performance Considerations

### Session Reuse

- Sessions persist across commands for performance
- Environment variables and working directory maintained
- Automatic cleanup of idle sessions after 1 hour

### Parallel Execution

- Git workflows use parallel command execution where safe
- Analysis commands run simultaneously for better performance
- Results aggregated efficiently

### Output Management

- Automatic truncation prevents memory issues
- Configurable output limits
- Efficient string handling for large outputs

## File Structure

```
debug_agent/tools/
├── bash_tool.py          # Main tool implementation
├── bash_security.py      # Security validation system
├── bash_git.py          # Git workflow support
├── bash_examples.py     # Usage examples
└── README_bash_tool.md  # This documentation
```

## Dependencies

- `langchain-core`: For BaseTool integration
- `pydantic`: For input validation and models
- `langgraph`: For graph workflow integration
- Standard library: `subprocess`, `threading`, `pathlib`, `re`, `json`

## Troubleshooting

### Common Issues

1. **Command Timeout**: Increase timeout parameter or optimize command
2. **Session Persistence**: Check if shell process is still alive
3. **Security Blocking**: Review command for dangerous patterns
4. **Output Truncation**: Increase max_output_length if needed

### Debug Information

```python
# Get detailed session information
session_info = tool.get_session_info()
print(f"Sessions: {session_info}")

# Check security assessment
assessment = validate_bash_command(your_command)
print(f"Security: {assessment}")
```

## Contributing

When contributing to the Bash tool:

1. **Follow Security Guidelines**: All new patterns must be security-reviewed
2. **Add Tests**: Include comprehensive tests for new functionality
3. **Update Documentation**: Keep README and docstrings current
4. **Validate Changes**: Run the full test suite
5. **Security First**: Prioritize security over convenience

## License

This tool is part of the debug-partner project. See the main project license for details.

---

For more examples and advanced usage patterns, see `bash_examples.py` in the same directory.
