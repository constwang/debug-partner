"""
Grep Tool for LangGraph

A powerful search tool built on ripgrep with comprehensive regex support,
multiple output modes, and advanced filtering capabilities.
Based on the specification from grep_tool.yaml.
"""

import os
import subprocess
import shutil
from typing import List, Optional, Dict, Any, Literal
from pathlib import Path

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field, field_validator


class GrepInput(BaseModel):
    """Input schema for the Grep tool"""
    pattern: str = Field(..., description="The regular expression pattern to search for in file contents")
    path: Optional[str] = Field(default=None, description="File or directory to search in. Defaults to current working directory")
    glob: Optional[str] = Field(default=None, description="Glob pattern to filter files (e.g. '*.js', '*.{ts,tsx}')")
    output_mode: Literal["content", "files_with_matches", "count"] = Field(
        default="files_with_matches", 
        description="Output mode: 'content' shows matching lines, 'files_with_matches' shows file paths, 'count' shows match counts"
    )
    B: Optional[int] = Field(default=None, alias="-B", description="Number of lines to show before each match")
    A: Optional[int] = Field(default=None, alias="-A", description="Number of lines to show after each match")
    C: Optional[int] = Field(default=None, alias="-C", description="Number of lines to show before and after each match")
    n: Optional[bool] = Field(default=None, alias="-n", description="Show line numbers in output")
    i: Optional[bool] = Field(default=None, alias="-i", description="Case insensitive search")
    type: Optional[str] = Field(default=None, description="File type to search (e.g., 'js', 'py', 'rust', 'go', 'java')")
    head_limit: Optional[int] = Field(default=None, description="Limit output to first N lines/entries")
    multiline: Optional[bool] = Field(default=False, description="Enable multiline mode where patterns can span lines")

    @field_validator('pattern')
    @classmethod
    def validate_pattern(cls, v):
        """Validate that pattern is not empty"""
        if not v or not v.strip():
            raise ValueError("Pattern cannot be empty")
        return v.strip()

    @field_validator('path')
    @classmethod
    def validate_path(cls, v):
        """Validate path if provided"""
        if v is not None:
            v = v.strip()
            if not v:
                return None
            
            path = Path(v)
            if not path.exists():
                raise ValueError(f"Path does not exist: {v}")
        
        return v

    @field_validator('B', 'A', 'C', 'head_limit')
    @classmethod
    def validate_positive_numbers(cls, v):
        """Validate that numeric parameters are positive"""
        if v is not None and v < 0:
            raise ValueError("Numeric parameters must be non-negative")
        return v

    class Config:
        allow_population_by_field_name = True


class GrepTool(BaseTool):
    """
    LangGraph tool for powerful text search using ripgrep.
    
    This tool provides comprehensive regex-based search capabilities with
    multiple output modes, context lines, file filtering, and advanced
    formatting options built on top of ripgrep.
    """
    
    name: str = "grep"
    description: str = """
    A powerful search tool built on ripgrep.

    Features:
    - Full regex syntax support (e.g., "log.*Error", "function\\s+\\w+")
    - Multiple output modes: content, files_with_matches, count
    - Context lines (-A, -B, -C) for surrounding content
    - File filtering with glob patterns or file types
    - Case insensitive search and multiline matching
    - Line numbers and head limiting
    - High performance with large codebases

    Usage tips:
    - ALWAYS use this tool for search tasks (never invoke grep/rg as bash commands)
    - Use ripgrep syntax (literal braces need escaping: interface\\{\\})
    - For cross-line patterns, enable multiline mode
    - Combine glob patterns with file types for precise filtering
    - Use context lines (-A/-B/-C) to see surrounding code

    Common patterns:
    - "class\\s+\\w+" - Find class definitions
    - "function\\s+\\w+\\(" - Find function definitions  
    - "import.*from" - Find import statements
    - "TODO|FIXME|XXX" - Find code comments
    - "console\\.log" - Find console.log statements
    """
    
    args_schema: type = GrepInput
    
    def __init__(self, default_directory: Optional[str] = None, ripgrep_path: Optional[str] = None):
        """
        Initialize the Grep tool.
        
        Args:
            default_directory: Default directory to search in if none specified
            ripgrep_path: Custom path to ripgrep binary (auto-detected if None)
        """
        super().__init__()
        self._default_directory = default_directory
        self._ripgrep_path = ripgrep_path or self._find_ripgrep()
        self._search_stats = {
            "total_searches": 0,
            "total_matches": 0,
            "last_search_time": None,
            "last_pattern": None
        }
    
    def _find_ripgrep(self) -> str:
        """
        Find the ripgrep binary on the system.
        
        Returns:
            Path to ripgrep binary
            
        Raises:
            RuntimeError: If ripgrep is not found
        """
        rg_path = shutil.which('rg')
        if not rg_path:
            raise RuntimeError(
                "ripgrep (rg) not found on system. Please install ripgrep:\n"
                "- Ubuntu/Debian: apt install ripgrep\n"
                "- MacOS: brew install ripgrep\n"
                "- Windows: scoop install ripgrep"
            )
        return rg_path
    
    def _resolve_search_path(self, path: Optional[str]) -> str:
        """
        Resolve the path to search in.
        
        Args:
            path: Optional path provided by user
            
        Returns:
            Absolute path to search
        """
        if path:
            return str(Path(path).resolve())
        elif self._default_directory:
            return str(Path(self._default_directory).resolve())
        else:
            return str(Path.cwd().resolve())
    
    def _build_ripgrep_command(self, grep_input: GrepInput) -> List[str]:
        """
        Build the ripgrep command from input parameters.
        
        Args:
            grep_input: Validated input parameters
            
        Returns:
            List of command arguments for ripgrep
        """
        cmd = [self._ripgrep_path]
        
        # Add pattern
        cmd.extend(['--regexp', grep_input.pattern])
        
        # Add output mode specific flags
        if grep_input.output_mode == "files_with_matches":
            cmd.append('--files-with-matches')
        elif grep_input.output_mode == "count":
            cmd.append('--count')
        # content mode is default, no special flag needed
        
        # Add context lines (only for content mode)
        if grep_input.output_mode == "content":
            if grep_input.C is not None:
                cmd.extend(['-C', str(grep_input.C)])
            else:
                if grep_input.A is not None:
                    cmd.extend(['-A', str(grep_input.A)])
                if grep_input.B is not None:
                    cmd.extend(['-B', str(grep_input.B)])
            
            # Add line numbers
            if grep_input.n:
                cmd.append('-n')
        
        # Add case insensitive flag
        if grep_input.i:
            cmd.append('-i')
        
        # Add multiline mode
        if grep_input.multiline:
            cmd.extend(['-U', '--multiline-dotall'])
        
        # Add file type filter
        if grep_input.type:
            cmd.extend(['--type', grep_input.type])
        
        # Add glob pattern filter
        if grep_input.glob:
            cmd.extend(['--glob', grep_input.glob])
        
        # Add search path
        search_path = self._resolve_search_path(grep_input.path)
        cmd.append(search_path)
        
        return cmd
    
    def _execute_ripgrep(self, cmd: List[str]) -> tuple[str, str, int]:
        """
        Execute the ripgrep command.
        
        Args:
            cmd: Complete ripgrep command
            
        Returns:
            Tuple of (stdout, stderr, return_code)
        """
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30  # 30 second timeout
            )
            return result.stdout, result.stderr, result.returncode
        except subprocess.TimeoutExpired:
            return "", "Search timed out after 30 seconds", 1
        except Exception as e:
            return "", f"Command execution failed: {str(e)}", 1
    
    def _apply_head_limit(self, output: str, head_limit: Optional[int]) -> str:
        """
        Apply head limit to output if specified.
        
        Args:
            output: Original output
            head_limit: Maximum number of lines to return
            
        Returns:
            Limited output
        """
        if head_limit is None:
            return output
        
        lines = output.split('\n')
        if len(lines) <= head_limit:
            return output
        
        limited_lines = lines[:head_limit]
        truncated_count = len(lines) - head_limit
        limited_lines.append(f"... and {truncated_count} more lines (use higher head_limit to see more)")
        
        return '\n'.join(limited_lines)
    
    def _format_results(
        self, 
        stdout: str, 
        stderr: str, 
        return_code: int, 
        grep_input: GrepInput,
        cmd: List[str]
    ) -> str:
        """
        Format the search results for display.
        
        Args:
            stdout: Standard output from ripgrep
            stderr: Standard error from ripgrep
            return_code: Exit code from ripgrep
            grep_input: Original input parameters
            cmd: The command that was executed
            
        Returns:
            Formatted results string
        """
        if return_code != 0:
            if return_code == 1 and not stderr:
                # Return code 1 with no stderr means no matches found
                search_path = self._resolve_search_path(grep_input.path)
                return f"🔍 No matches found for pattern '{grep_input.pattern}' in {search_path}"
            else:
                # Actual error occurred
                error_msg = stderr.strip() if stderr else "Unknown error"
                return f"❌ Search failed: {error_msg}"
        
        if not stdout.strip():
            search_path = self._resolve_search_path(grep_input.path)
            return f"🔍 No matches found for pattern '{grep_input.pattern}' in {search_path}"
        
        # Apply head limit
        output = self._apply_head_limit(stdout.strip(), grep_input.head_limit)
        
        # Count matches for statistics
        match_count = len(output.split('\n')) if output else 0
        self._search_stats["total_matches"] += match_count
        
        # Format based on output mode
        search_path = self._resolve_search_path(grep_input.path)
        
        if grep_input.output_mode == "count":
            result_lines = [
                f"🔍 Match counts for pattern '{grep_input.pattern}'",
                f"📁 Search path: {search_path}",
                "",
                output
            ]
        elif grep_input.output_mode == "files_with_matches":
            files = [line for line in output.split('\n') if line.strip()]
            result_lines = [
                f"🔍 Found {len(files)} file(s) with matches for pattern '{grep_input.pattern}'",
                f"📁 Search path: {search_path}",
                ""
            ]
            
            for i, file_path in enumerate(files, 1):
                # Show relative path if within search directory
                try:
                    rel_path = os.path.relpath(file_path, search_path)
                    display_path = rel_path if not rel_path.startswith('..') else file_path
                except ValueError:
                    display_path = file_path
                
                result_lines.append(f"  {i:3d}. {display_path}")
        else:  # content mode
            lines = output.split('\n')
            result_lines = [
                f"🔍 Found {len(lines)} matching line(s) for pattern '{grep_input.pattern}'",
                f"📁 Search path: {search_path}",
                ""
            ]
            result_lines.extend(lines)
        
        # Add usage suggestions
        if match_count > 0:
            result_lines.extend([
                "",
                "💡 Suggestions:",
                "  • Use -A/-B/-C for context lines around matches",
                "  • Try different output modes: content, files_with_matches, count",
                "  • Use glob patterns or file types for more precise filtering",
                "  • Combine with other tools for further analysis"
            ])
        
        # Add command info for debugging
        if grep_input.head_limit and match_count >= grep_input.head_limit:
            result_lines.append(f"\n📊 Output limited to {grep_input.head_limit} lines")
        
        return '\n'.join(result_lines)
    
    def _run(
        self,
        pattern: str,
        path: Optional[str] = None,
        glob: Optional[str] = None,
        output_mode: str = "files_with_matches",
        **kwargs
    ) -> str:
        """
        Execute the grep search operation.
        
        Args:
            pattern: Regular expression pattern to search for
            path: Optional path to search in
            glob: Optional glob pattern for file filtering
            output_mode: Output mode (content, files_with_matches, count)
            **kwargs: Additional parameters (A, B, C, n, i, type, head_limit, multiline)
            
        Returns:
            Formatted search results
        """
        try:
            # Update statistics
            import time
            self._search_stats["total_searches"] += 1
            self._search_stats["last_pattern"] = pattern
            self._search_stats["last_search_time"] = time.time()
            
            # Create input object with all parameters
            grep_input = GrepInput(
                pattern=pattern,
                path=path,
                glob=glob,
                output_mode=output_mode,
                **kwargs
            )
            
            # Build and execute ripgrep command
            cmd = self._build_ripgrep_command(grep_input)
            stdout, stderr, return_code = self._execute_ripgrep(cmd)
            
            # Format and return results
            return self._format_results(stdout, stderr, return_code, grep_input, cmd)
            
        except Exception as e:
            return f"❌ Grep search failed: {str(e)}"
    
    async def _arun(
        self,
        pattern: str,
        path: Optional[str] = None,
        glob: Optional[str] = None,
        output_mode: str = "files_with_matches",
        **kwargs
    ) -> str:
        """Async version of the run method"""
        return self._run(pattern, path, glob, output_mode, **kwargs)
    
    def search_content(
        self, 
        pattern: str, 
        path: Optional[str] = None,
        context_lines: int = 0,
        case_insensitive: bool = False,
        file_type: Optional[str] = None,
        head_limit: Optional[int] = None
    ) -> str:
        """
        Convenience method for content search with common parameters.
        
        Args:
            pattern: Pattern to search for
            path: Optional path to search in
            context_lines: Number of context lines to show around matches
            case_insensitive: Whether to perform case insensitive search
            file_type: Optional file type filter
            head_limit: Maximum number of lines to return
            
        Returns:
            Search results showing matching content
        """
        return self._run(
            pattern=pattern,
            path=path,
            output_mode="content",
            C=context_lines if context_lines > 0 else None,
            i=case_insensitive,
            n=True,  # Always show line numbers for content
            type=file_type,
            head_limit=head_limit
        )
    
    def find_files(
        self,
        pattern: str,
        path: Optional[str] = None,
        glob: Optional[str] = None,
        file_type: Optional[str] = None,
        case_insensitive: bool = False
    ) -> List[str]:
        """
        Find files containing the pattern and return as a list.
        
        Args:
            pattern: Pattern to search for
            path: Optional path to search in
            glob: Optional glob pattern for file filtering
            file_type: Optional file type filter
            case_insensitive: Whether to perform case insensitive search
            
        Returns:
            List of file paths containing matches
        """
        try:
            grep_input = GrepInput(
                pattern=pattern,
                path=path,
                glob=glob,
                output_mode="files_with_matches",
                i=case_insensitive,
                type=file_type
            )
            
            cmd = self._build_ripgrep_command(grep_input)
            stdout, stderr, return_code = self._execute_ripgrep(cmd)
            
            if return_code == 0 and stdout.strip():
                return [line.strip() for line in stdout.split('\n') if line.strip()]
            else:
                return []
                
        except Exception:
            return []
    
    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about grep tool usage"""
        stats = self._search_stats.copy()
        if stats["last_search_time"]:
            import time
            stats["last_search_time_str"] = time.strftime(
                "%Y-%m-%d %H:%M:%S", 
                time.localtime(stats["last_search_time"])
            )
        return {
            **stats,
            "ripgrep_path": self._ripgrep_path,
            "default_directory": self._default_directory
        }
    
    def clear_stats(self) -> str:
        """Clear search statistics"""
        self._search_stats = {
            "total_searches": 0,
            "total_matches": 0,
            "last_search_time": None,
            "last_pattern": None
        }
        return "Search statistics cleared."


def create_grep_tool(
    default_directory: Optional[str] = None,
    ripgrep_path: Optional[str] = None
) -> GrepTool:
    """
    Factory function to create a Grep tool instance.
    
    Args:
        default_directory: Default directory to search in if none specified
        ripgrep_path: Custom path to ripgrep binary (auto-detected if None)
        
    Returns:
        Configured GrepTool instance
    """
    return GrepTool(default_directory=default_directory, ripgrep_path=ripgrep_path)


def create_simple_grep(
    pattern: str,
    path: Optional[str] = None,
    output_mode: str = "files_with_matches",
    **kwargs
) -> GrepInput:
    """
    Helper function to create a simple grep input.
    
    Args:
        pattern: Pattern to search for
        path: Optional path to search in
        output_mode: Output mode
        **kwargs: Additional parameters
        
    Returns:
        GrepInput instance
    """
    return GrepInput(
        pattern=pattern,
        path=path,
        output_mode=output_mode,
        **kwargs
    )


# Common search patterns for convenience
COMMON_SEARCH_PATTERNS = {
    "class_definitions": r"class\s+\w+",
    "function_definitions": r"(def|function)\s+\w+",
    "import_statements": r"(import|from)\s+",
    "todo_comments": r"(TODO|FIXME|XXX|HACK)",
    "console_logs": r"console\.(log|error|warn|debug)",
    "error_handling": r"(try|catch|except|throw|raise)",
    "api_endpoints": r"(GET|POST|PUT|DELETE|PATCH)\s+",
    "sql_queries": r"(SELECT|INSERT|UPDATE|DELETE)\s+",
    "config_keys": r"['\"][^'\"]*['\"]:\s*",
    "env_variables": r"process\.env\.\w+|os\.environ",
    "comments": r"(//|#|\*|<!--)",
    "urls": r"https?://[^\s]+",
    "email_addresses": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
    "ip_addresses": r"\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b",
    "version_numbers": r"\d+\.\d+\.\d+"
}


def get_common_pattern(pattern_name: str) -> str:
    """
    Get a common search pattern by name.
    
    Args:
        pattern_name: Name of the common pattern
        
    Returns:
        Regex pattern string
        
    Raises:
        KeyError: If pattern name is not found
    """
    if pattern_name not in COMMON_SEARCH_PATTERNS:
        available = ", ".join(COMMON_SEARCH_PATTERNS.keys())
        raise KeyError(f"Pattern '{pattern_name}' not found. Available: {available}")
    
    return COMMON_SEARCH_PATTERNS[pattern_name]


def list_common_patterns() -> Dict[str, str]:
    """
    Get all available common search patterns.
    
    Returns:
        Dictionary mapping pattern names to regex patterns
    """
    return COMMON_SEARCH_PATTERNS.copy()
