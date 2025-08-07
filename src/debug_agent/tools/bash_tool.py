"""
Bash Tool for LangGraph

This tool provides secure bash command execution in persistent shell sessions,
with proper timeout handling, security measures, and GitHub integration.

Based on the specification from bash_tool.yaml
"""

import asyncio
import subprocess
import threading
import time
import re
import shlex
from typing import Dict, List, Optional, Tuple, Any, ClassVar
from datetime import datetime, timedelta
from pathlib import Path
from enum import Enum

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field, field_validator


class CommandSecurity(str, Enum):
    """Security levels for commands"""
    SAFE = "safe"
    CAUTIOUS = "cautious"
    DANGEROUS = "dangerous"
    FORBIDDEN = "forbidden"


class BashInput(BaseModel):
    """Input schema for the Bash tool"""
    command: str = Field(..., description="The command to execute")
    timeout: Optional[int] = Field(
        default=120000, 
        description="Optional timeout in milliseconds (max 600000)",
        ge=1000,  # Minimum 1 second
        le=600000  # Maximum 10 minutes
    )
    description: str = Field(
        ..., 
        description="""
         Clear, concise description of what this command does in 5-10 words. Examples:
        Input: ls
        Output: Lists files in current directory

        Input: git status
        Output: Shows working tree status

        Input: npm install
        Output: Installs package dependencies

        Input: mkdir foo
        Output: Creates directory 'foo'
        """
    )

    @field_validator('command')
    @classmethod
    def validate_command(cls, v):
        """Basic command validation"""
        if not v or not v.strip():
            raise ValueError("Command cannot be empty")
        return v.strip()

    @field_validator('description')
    @classmethod
    def validate_description(cls, v):
        """Validate description length and content"""
        if not v or not v.strip():
            raise ValueError("Description cannot be empty")
        
        words = v.strip().split()
        if len(words) < 3:
            raise ValueError("Description should be at least 3 words")
        if len(words) > 15:
            raise ValueError("Description should be at most 15 words (preferably 5-10)")
        
        return v.strip()


class ShellSession:
    """Manages a persistent shell session"""
    
    def __init__(self, shell_path: str = "/bin/bash"):
        """
        Initialize a new shell session.
        
        Args:
            shell_path: Path to the shell executable
        """
        self.shell_path = shell_path
        self.process: Optional[subprocess.Popen] = None
        self.session_id = f"bash_{int(time.time())}"
        self.created_at = datetime.now()
        self.last_used = datetime.now()
        self.command_count = 0
        self._lock = threading.Lock()
        
    def start(self) -> bool:
        """
        Start the shell session.
        
        Returns:
            True if started successfully, False otherwise
        """
        try:
            with self._lock:
                if self.process and self.process.poll() is None:
                    return True  # Already running
                
                self.process = subprocess.Popen(
                    [self.shell_path],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=0,
                    universal_newlines=True
                )
                return True
        except Exception as e:
            print(f"Failed to start shell session: {e}")
            return False
    
    def execute(self, command: str, timeout: int = 120000) -> Tuple[str, int]:
        """
        Execute a command in the shell session.
        
        Args:
            command: Command to execute
            timeout: Timeout in milliseconds
            
        Returns:
            Tuple of (output, exit_code)
        """
        if not self.start():
            return "Failed to start shell session", 1
        
        try:
            with self._lock:
                self.last_used = datetime.now()
                self.command_count += 1
                
                # Prepare command with exit code capture
                wrapped_command = f"{command}; echo \"__EXIT_CODE__$?\""
                
                # Send command
                self.process.stdin.write(wrapped_command + "\n")
                self.process.stdin.flush()
                
                # Read output with timeout
                output_lines = []
                start_time = time.time()
                timeout_seconds = timeout / 1000.0
                
                while time.time() - start_time < timeout_seconds:
                    if self.process.stdout.readable():
                        line = self.process.stdout.readline()
                        if line:
                            if line.strip().startswith("__EXIT_CODE__"):
                                exit_code = int(line.strip().replace("__EXIT_CODE__", ""))
                                break
                            output_lines.append(line.rstrip('\n'))
                    else:
                        time.sleep(0.01)
                else:
                    # Timeout occurred
                    return "Command timed out", 124
                
                output = "\n".join(output_lines)
                return output, exit_code
                
        except Exception as e:
            return f"Error executing command: {e}", 1
    
    def stop(self):
        """Stop the shell session"""
        try:
            with self._lock:
                if self.process:
                    self.process.terminate()
                    try:
                        self.process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        self.process.kill()
                    self.process = None
        except Exception as e:
            print(f"Error stopping shell session: {e}")
    
    def is_alive(self) -> bool:
        """Check if the shell session is still alive"""
        return self.process is not None and self.process.poll() is None


class BashTool(BaseTool):
    """
    LangGraph tool for executing bash commands with security and persistence.
    
    This tool provides secure bash command execution with:
    - Persistent shell sessions
    - Timeout handling
    - Security validation
    - Command suggestions
    - Git workflow support
    - GitHub integration capabilities
    """
    
    name: str = "bash"
    description: str = """
    Executes a given bash command in a persistent shell session with optional
    timeout, ensuring proper handling and security measures.
    
    Before executing commands:
    1. Directory Verification: Use LS tool to verify parent directories exist
    2. Command Execution: Quote file paths with spaces properly
    
    Features:
    - Persistent shell sessions for context retention
    - Configurable timeouts (default 2min, max 10min)
    - Security validation and command suggestions
    - Output truncation at 30000 characters
    - Special support for git workflows and GitHub integration
    
    Usage notes:
    - Always quote paths with spaces: cd "path with spaces"
    - Avoid find/grep/cat/head/tail - use specialized tools instead
    - Use ripgrep (rg) instead of grep when needed
    - Separate multiple commands with ';' or '&&', not newlines
    - Maintain working directory with absolute paths when possible
    """
    
    args_schema: type = BashInput
    
    # Command categories for security validation
    DISCOURAGED_COMMANDS: ClassVar[Dict[str, str]] = {
        'find': 'Use Glob or codebase_search tool instead',
        'grep': 'Use Grep tool or ripgrep (rg) instead', 
        'cat': 'Use Read tool instead',
        'head': 'Use Read tool with limit parameter instead',
        'tail': 'Use Read tool with offset parameter instead',
        'ls': 'Use LS tool instead',
        'less': 'Use Read tool instead',
        'more': 'Use Read tool instead'
    }
    
    DANGEROUS_COMMANDS: ClassVar[Dict[str, str]] = {
        'rm -rf /': 'Extremely dangerous - deletes entire filesystem',
        'dd if=/dev/zero': 'Can destroy data or fill disk',
        'mkfs': 'Formats filesystem - destroys data',
        'fdisk': 'Disk partitioning - can destroy data',
        ':(){ :|:& };:': 'Fork bomb - will crash system'
    }
    
    FORBIDDEN_PATTERNS: ClassVar[List[str]] = [
        r'rm\s+-rf\s+/',  # rm -rf /
        r'dd\s+if=/dev/(zero|random)',  # dd commands
        r'>\s*/dev/sd[a-z]',  # Direct disk writes
        r':\(\)\{.*\}',  # Fork bombs
    ]
    
    def __init__(self, max_output_length: int = 30000, shell_path: str = "/bin/bash"):
        """
        Initialize the Bash tool.
        
        Args:
            max_output_length: Maximum output length before truncation
            shell_path: Path to shell executable
        """
        super().__init__()
        # Use object.__setattr__ to bypass Pydantic's field validation
        object.__setattr__(self, 'max_output_length', max_output_length)
        object.__setattr__(self, 'shell_path', shell_path)
        object.__setattr__(self, 'sessions', {})
        object.__setattr__(self, 'current_session_id', None)
        object.__setattr__(self, '_cleanup_interval', 300)  # 5 minutes
        object.__setattr__(self, '_last_cleanup', time.time())
    
    def _get_current_session(self) -> ShellSession:
        """Get or create the current shell session"""
        self._cleanup_old_sessions()
        
        current_session_id = getattr(self, 'current_session_id', None)
        sessions = getattr(self, 'sessions', {})
        
        if (current_session_id and 
            current_session_id in sessions and
            sessions[current_session_id].is_alive()):
            return sessions[current_session_id]
        
        # Create new session
        shell_path = getattr(self, 'shell_path', '/bin/bash')
        session = ShellSession(shell_path)
        sessions[session.session_id] = session
        object.__setattr__(self, 'current_session_id', session.session_id)
        return session
    
    def _cleanup_old_sessions(self):
        """Clean up old or dead sessions"""
        current_time = time.time()
        cleanup_interval = getattr(self, '_cleanup_interval', 300)
        last_cleanup = getattr(self, '_last_cleanup', 0)
        
        if current_time - last_cleanup < cleanup_interval:
            return
        
        object.__setattr__(self, '_last_cleanup', current_time)
        cutoff_time = datetime.now() - timedelta(hours=1)
        
        sessions = getattr(self, 'sessions', {})
        current_session_id = getattr(self, 'current_session_id', None)
        
        to_remove = []
        for session_id, session in sessions.items():
            if not session.is_alive() or session.last_used < cutoff_time:
                session.stop()
                to_remove.append(session_id)
        
        for session_id in to_remove:
            del sessions[session_id]
            if current_session_id == session_id:
                object.__setattr__(self, 'current_session_id', None)
    
    def _validate_command_security(self, command: str) -> Tuple[CommandSecurity, List[str]]:
        """
        Validate command security and provide suggestions.
        
        Args:
            command: Command to validate
            
        Returns:
            Tuple of (security_level, suggestions)
        """
        suggestions = []
        security_level = CommandSecurity.SAFE
        
        # Check for forbidden patterns
        for pattern in self.FORBIDDEN_PATTERNS:
            if re.search(pattern, command, re.IGNORECASE):
                return CommandSecurity.FORBIDDEN, ["Command contains dangerous patterns and is forbidden"]
        
        # Check for dangerous commands
        for dangerous_cmd, reason in self.DANGEROUS_COMMANDS.items():
            if dangerous_cmd.lower() in command.lower():
                suggestions.append(f"WARNING: {reason}")
                security_level = CommandSecurity.DANGEROUS
        
        # Check for discouraged commands
        words = command.split()
        if words:
            base_cmd = words[0]
            if base_cmd in self.DISCOURAGED_COMMANDS:
                suggestions.append(f"Consider: {self.DISCOURAGED_COMMANDS[base_cmd]}")
                if security_level == CommandSecurity.SAFE:
                    security_level = CommandSecurity.CAUTIOUS
        
        # Check for unquoted paths with spaces
        if ' ' in command and not any(quote in command for quote in ['"', "'"]):
            # Simple heuristic to detect potential unquoted paths
            words = command.split()
            for word in words:
                if '/' in word and ' ' in word:
                    suggestions.append("Consider quoting paths with spaces using double quotes")
                    break
        
        return security_level, suggestions
    
    def _truncate_output(self, output: str) -> str:
        """Truncate output if it exceeds maximum length"""
        max_output_length = getattr(self, 'max_output_length', 30000)
        
        if len(output) <= max_output_length:
            return output
        
        truncated = output[:max_output_length]
        return f"{truncated}\n\n... [Output truncated at {max_output_length} characters]"
    
    def _format_git_commit_message(self, message: str) -> str:
        """Format git commit message with required footer"""
        footer = """

🤖 Generated with [Claude Code](https://claude.ai/code)

Co-Authored-By: Claude <noreply@anthropic.com>"""
        
        if footer.strip() not in message:
            return message + footer
        return message
    
    def _detect_git_operation(self, command: str) -> Optional[str]:
        """Detect and categorize git operations"""
        command_lower = command.lower().strip()
        
        if command_lower.startswith('git commit'):
            return 'commit'
        elif command_lower.startswith('gh pr create'):
            return 'pr_create'
        elif 'git' in command_lower and any(op in command_lower for op in ['push', 'pull', 'merge', 'rebase']):
            return 'git_advanced'
        elif command_lower.startswith('git'):
            return 'git_basic'
        
        return None
    
    def _run(self, command: str, timeout: int = 120000, description: str = "") -> str:
        """
        Execute the bash command.
        
        Args:
            command: Command to execute
            timeout: Timeout in milliseconds
            description: Description of what the command does
            
        Returns:
            Command output and status information
        """
        try:
            # Validate command security
            security_level, suggestions = self._validate_command_security(command)
            
            if security_level == CommandSecurity.FORBIDDEN:
                return f"❌ FORBIDDEN: Command rejected for security reasons.\n{'; '.join(suggestions)}"
            
            # Get shell session
            session = self._get_current_session()
            
            # Prepare execution info
            execution_info = [
                f"🔧 Executing: {command}",
                f"📝 Description: {description}",
                f"⏱️ Timeout: {timeout/1000:.1f}s",
                f"🔒 Security: {security_level.value}"
            ]
            
            if suggestions:
                execution_info.extend([f"💡 Suggestion: {s}" for s in suggestions])
            
            # Detect git operations for special handling
            git_operation = self._detect_git_operation(command)
            if git_operation:
                execution_info.append(f"🐙 Git operation detected: {git_operation}")
            
            execution_info.append("=" * 50)
            
            # Execute command
            start_time = time.time()
            output, exit_code = session.execute(command, timeout)
            execution_time = time.time() - start_time
            
            # Format results
            result_lines = execution_info + [output]
            
            # Add execution summary
            result_lines.extend([
                "=" * 50,
                f"✅ Exit code: {exit_code}",
                f"⏱️ Execution time: {execution_time:.2f}s",
                f"📊 Session: {session.session_id} (commands: {session.command_count})"
            ])
            
            if exit_code != 0:
                result_lines.append("⚠️ Command failed (non-zero exit code)")
            
            # Join and truncate if necessary
            full_output = "\n".join(result_lines)
            return self._truncate_output(full_output)
            
        except Exception as e:
            return f"❌ Error executing command: {str(e)}"
    
    async def _arun(self, command: str, timeout: int = 120000, description: str = "") -> str:
        """Async version of the run method"""
        # For bash commands, we'll run in a thread to avoid blocking
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._run, command, timeout, description)
    
    def get_session_info(self) -> Dict[str, Any]:
        """Get information about current shell sessions"""
        current_session_id = getattr(self, 'current_session_id', None)
        sessions = getattr(self, 'sessions', {})
        
        return {
            "current_session": current_session_id,
            "total_sessions": len(sessions),
            "active_sessions": sum(1 for s in sessions.values() if s.is_alive()),
            "sessions": {
                sid: {
                    "created_at": s.created_at.isoformat(),
                    "last_used": s.last_used.isoformat(),
                    "command_count": s.command_count,
                    "is_alive": s.is_alive()
                }
                for sid, s in sessions.items()
            }
        }
    
    def cleanup_all_sessions(self):
        """Clean up all shell sessions"""
        sessions = getattr(self, 'sessions', {})
        for session in sessions.values():
            session.stop()
        sessions.clear()
        object.__setattr__(self, 'current_session_id', None)


def create_bash_tool(max_output_length: int = 30000, shell_path: str = "/bin/bash") -> BashTool:
    """
    Factory function to create a Bash tool instance.
    
    Args:
        max_output_length: Maximum output length before truncation
        shell_path: Path to shell executable
        
    Returns:
        Configured BashTool instance
    """
    return BashTool(max_output_length=max_output_length, shell_path=shell_path)


# Helper functions for common operations
def create_git_commit_command(message: str, files: Optional[List[str]] = None) -> str:
    """
    Create a properly formatted git commit command.
    
    Args:
        message: Commit message
        files: Optional list of files to add
        
    Returns:
        Formatted git commit command
    """
    commands = []
    
    if files:
        for file in files:
            commands.append(f'git add "{file}"')
    
    # Format commit message with heredoc
    formatted_message = f"""{message}

🤖 Generated with [Claude Code](https://claude.ai/code)

Co-Authored-By: Claude <noreply@anthropic.com>"""
    
    commit_cmd = f"""git commit -m "$(cat <<'EOF'
{formatted_message}
EOF
)" """
    
    commands.append(commit_cmd)
    return " && ".join(commands)


def create_pr_command(title: str, summary: List[str], test_plan: List[str]) -> str:
    """
    Create a GitHub PR creation command.
    
    Args:
        title: PR title
        summary: List of summary bullet points
        test_plan: List of test plan items
        
    Returns:
        Formatted gh pr create command
    """
    summary_text = "\n".join(f"• {item}" for item in summary)
    test_plan_text = "\n".join(f"- [ ] {item}" for item in test_plan)
    
    body = f"""## Summary

{summary_text}

## Test plan

{test_plan_text}

🤖 Generated with [Claude Code](https://claude.ai/code)"""
    
    return f"""gh pr create --title "{title}" --body "$(cat <<'EOF'
{body}
EOF
)" """


def quote_path(path: str) -> str:
    """
    Quote a file path if it contains spaces.
    
    Args:
        path: File path to quote
        
    Returns:
        Properly quoted path
    """
    if ' ' in path and not (path.startswith('"') and path.endswith('"')):
        return f'"{path}"'
    return path
