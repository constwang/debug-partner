"""
Glob Tool for LangGraph

Fast file pattern matching tool that works with any codebase size.
Supports glob patterns and returns matching file paths sorted by modification time.
Based on the specification from glob_tool.yaml.
"""

import os
import glob
import time
from typing import List, Optional, Dict, Any
from pathlib import Path

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field, field_validator


class GlobInput(BaseModel):
    """Input schema for the Glob tool"""
    pattern: str = Field(..., description="The glob pattern to match files against")
    path: Optional[str] = Field(
        default=None, 
        description="The directory to search in. If not specified, the current working directory will be used"
    )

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
                raise ValueError(f"Directory does not exist: {v}")
            if not path.is_dir():
                raise ValueError(f"Path is not a directory: {v}")
        
        return v


class GlobTool(BaseTool):
    """
    LangGraph tool for fast file pattern matching using glob patterns.
    
    This tool provides efficient file discovery capabilities for codebases
    of any size, supporting standard glob patterns and returning results
    sorted by modification time.
    """
    
    name: str = "glob"
    description: str = """
    Fast file pattern matching tool that works with any codebase size.

    Features:
    - Supports glob patterns like "**/*.js" or "src/**/*.ts"
    - Returns matching file paths sorted by modification time (newest first)
    - Use this tool when you need to find files by name patterns
    - Efficient processing for large codebases
    - Supports recursive directory traversal with ** patterns

    Common patterns:
    - "*.py" - Python files in current directory
    - "**/*.js" - All JavaScript files recursively
    - "src/**/*.ts" - TypeScript files under src/ directory
    - "test_*.py" - Test files starting with "test_"
    - "**/{test,spec}*.js" - Test/spec files with brace expansion

    Usage tips:
    - Use ** for recursive directory traversal
    - Combine with other tools for comprehensive searches
    - Perform multiple glob searches in parallel for efficiency
    """
    
    args_schema: type = GlobInput
    
    def __init__(self, default_directory: Optional[str] = None, max_results: int = 1000):
        """
        Initialize the Glob tool.
        
        Args:
            default_directory: Default directory to search in if none specified
            max_results: Maximum number of results to return (prevents overwhelming output)
        """
        super().__init__()
        self._default_directory = default_directory
        self._max_results = max_results
        self._search_stats = {
            "total_searches": 0,
            "total_files_found": 0,
            "last_search_time": None,
            "last_pattern": None
        }
    
    def _resolve_search_directory(self, path: Optional[str]) -> str:
        """
        Resolve the directory to search in.
        
        Args:
            path: Optional path provided by user
            
        Returns:
            Absolute path to search directory
        """
        if path:
            return str(Path(path).resolve())
        elif self._default_directory:
            return str(Path(self._default_directory).resolve())
        else:
            return str(Path.cwd().resolve())
    
    def _normalize_glob_pattern(self, pattern: str) -> str:
        """
        Normalize glob pattern for consistent behavior.
        
        Args:
            pattern: Original glob pattern
            
        Returns:
            Normalized pattern
        """
        # Remove leading slashes to prevent absolute path interpretation
        pattern = pattern.lstrip('/')
        
        # Handle common pattern issues
        if pattern.startswith('./'):
            pattern = pattern[2:]
        
        return pattern
    
    def _get_file_info(self, file_path: str) -> Dict[str, Any]:
        """
        Get file information including modification time.
        
        Args:
            file_path: Path to the file
            
        Returns:
            Dictionary with file information
        """
        try:
            stat = os.stat(file_path)
            return {
                "path": file_path,
                "size": stat.st_size,
                "mtime": stat.st_mtime,
                "mtime_str": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(stat.st_mtime))
            }
        except (OSError, IOError):
            return {
                "path": file_path,
                "size": 0,
                "mtime": 0,
                "mtime_str": "unknown"
            }
    
    def _perform_glob_search(self, pattern: str, search_dir: str) -> List[str]:
        """
        Perform the actual glob search.
        
        Args:
            pattern: Glob pattern to search for
            search_dir: Directory to search in
            
        Returns:
            List of matching file paths
        """
        # Change to search directory for relative pattern matching
        original_cwd = os.getcwd()
        matching_files = []
        
        try:
            os.chdir(search_dir)
            
            # Use glob.glob with recursive=True for ** patterns
            if '**' in pattern:
                matches = glob.glob(pattern, recursive=True)
            else:
                matches = glob.glob(pattern)
            
            # Convert to absolute paths and filter out directories
            for match in matches:
                abs_path = os.path.abspath(match)
                if os.path.isfile(abs_path):
                    matching_files.append(abs_path)
            
        finally:
            os.chdir(original_cwd)
        
        return matching_files
    
    def _sort_files_by_modification_time(self, file_paths: List[str]) -> List[Dict[str, Any]]:
        """
        Sort files by modification time and return with metadata.
        
        Args:
            file_paths: List of file paths to sort
            
        Returns:
            List of file info dictionaries sorted by modification time (newest first)
        """
        file_infos = [self._get_file_info(path) for path in file_paths]
        
        # Sort by modification time (newest first)
        file_infos.sort(key=lambda x: x["mtime"], reverse=True)
        
        return file_infos
    
    def _format_results(self, file_infos: List[Dict[str, Any]], pattern: str, search_dir: str) -> str:
        """
        Format the search results for display.
        
        Args:
            file_infos: List of file information dictionaries
            pattern: Original search pattern
            search_dir: Directory that was searched
            
        Returns:
            Formatted results string
        """
        if not file_infos:
            return f"🔍 No files found matching pattern '{pattern}' in {search_dir}"
        
        total_files = len(file_infos)
        displayed_files = file_infos[:self._max_results]
        
        result_lines = [
            f"🔍 Found {total_files} file(s) matching pattern '{pattern}'",
            f"📁 Search directory: {search_dir}",
            f"📊 Showing {len(displayed_files)} file(s) (sorted by modification time, newest first):",
            ""
        ]
        
        for i, file_info in enumerate(displayed_files, 1):
            # Show relative path if within search directory
            try:
                rel_path = os.path.relpath(file_info["path"], search_dir)
                display_path = rel_path if not rel_path.startswith('..') else file_info["path"]
            except ValueError:
                display_path = file_info["path"]
            
            size_kb = file_info["size"] / 1024 if file_info["size"] > 0 else 0
            result_lines.append(
                f"  {i:3d}. {display_path} "
                f"({size_kb:.1f}KB, {file_info['mtime_str']})"
            )
        
        if total_files > self._max_results:
            result_lines.append(f"\n... and {total_files - self._max_results} more files")
            result_lines.append(f"💡 Use more specific patterns to reduce results")
        
        # Add usage suggestions
        if total_files > 0:
            result_lines.append(f"\n💡 Suggestions:")
            result_lines.append(f"  • Use these paths with Read tool to examine files")
            result_lines.append(f"  • Combine with grep for content-based filtering")
            result_lines.append(f"  • Use more specific patterns for targeted searches")
        
        return "\n".join(result_lines)
    
    def _run(self, pattern: str, path: Optional[str] = None) -> str:
        """
        Execute the glob search operation.
        
        Args:
            pattern: Glob pattern to search for
            path: Optional directory to search in
            
        Returns:
            Formatted search results
        """
        try:
            # Update statistics
            self._search_stats["total_searches"] += 1
            self._search_stats["last_pattern"] = pattern
            self._search_stats["last_search_time"] = time.time()
            
            # Resolve search directory
            search_dir = self._resolve_search_directory(path)
            
            # Normalize pattern
            normalized_pattern = self._normalize_glob_pattern(pattern)
            
            # Perform glob search
            matching_files = self._perform_glob_search(normalized_pattern, search_dir)
            
            # Update statistics
            self._search_stats["total_files_found"] += len(matching_files)
            
            # Sort files by modification time and get metadata
            file_infos = self._sort_files_by_modification_time(matching_files)
            
            # Format and return results
            return self._format_results(file_infos, pattern, search_dir)
            
        except Exception as e:
            return f"❌ Glob search failed: {str(e)}"
    
    async def _arun(self, pattern: str, path: Optional[str] = None) -> str:
        """Async version of the run method"""
        return self._run(pattern, path)
    
    def get_file_paths_only(self, pattern: str, path: Optional[str] = None) -> List[str]:
        """
        Get only the file paths without formatting, useful for programmatic use.
        
        Args:
            pattern: Glob pattern to search for
            path: Optional directory to search in
            
        Returns:
            List of matching file paths
        """
        try:
            search_dir = self._resolve_search_directory(path)
            normalized_pattern = self._normalize_glob_pattern(pattern)
            matching_files = self._perform_glob_search(normalized_pattern, search_dir)
            file_infos = self._sort_files_by_modification_time(matching_files)
            return [info["path"] for info in file_infos[:self._max_results]]
        except Exception:
            return []
    
    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about glob tool usage"""
        stats = self._search_stats.copy()
        if stats["last_search_time"]:
            stats["last_search_time_str"] = time.strftime(
                "%Y-%m-%d %H:%M:%S", 
                time.localtime(stats["last_search_time"])
            )
        return {
            **stats,
            "max_results": self._max_results,
            "default_directory": self._default_directory
        }
    
    def clear_stats(self) -> str:
        """Clear search statistics"""
        self._search_stats = {
            "total_searches": 0,
            "total_files_found": 0,
            "last_search_time": None,
            "last_pattern": None
        }
        return "Search statistics cleared."


def create_glob_tool(
    default_directory: Optional[str] = None, 
    max_results: int = 1000
) -> GlobTool:
    """
    Factory function to create a Glob tool instance.
    
    Args:
        default_directory: Default directory to search in if none specified
        max_results: Maximum number of results to return
        
    Returns:
        Configured GlobTool instance
    """
    return GlobTool(default_directory=default_directory, max_results=max_results)


def create_simple_glob(pattern: str, path: Optional[str] = None) -> GlobInput:
    """
    Helper function to create a simple glob input.
    
    Args:
        pattern: Glob pattern to search for
        path: Optional directory to search in
        
    Returns:
        GlobInput instance
    """
    return GlobInput(pattern=pattern, path=path)


# Common glob patterns for convenience
COMMON_PATTERNS = {
    "python_files": "**/*.py",
    "javascript_files": "**/*.js",
    "typescript_files": "**/*.ts",
    "react_components": "**/*.{jsx,tsx}",
    "config_files": "**/*.{json,yaml,yml,toml,ini}",
    "markdown_files": "**/*.md",
    "test_files": "**/test_*.py",
    "spec_files": "**/*{.test,.spec}.{js,ts}",
    "source_code": "**/*.{py,js,ts,jsx,tsx,java,cpp,c,h}",
    "web_assets": "**/*.{css,scss,less,html,htm}",
    "docker_files": "**/Dockerfile*",
    "gitignore_files": "**/.gitignore"
}


def get_common_pattern(pattern_name: str) -> str:
    """
    Get a common glob pattern by name.
    
    Args:
        pattern_name: Name of the common pattern
        
    Returns:
        Glob pattern string
        
    Raises:
        KeyError: If pattern name is not found
    """
    if pattern_name not in COMMON_PATTERNS:
        available = ", ".join(COMMON_PATTERNS.keys())
        raise KeyError(f"Pattern '{pattern_name}' not found. Available: {available}")
    
    return COMMON_PATTERNS[pattern_name]


def list_common_patterns() -> Dict[str, str]:
    """
    Get all available common patterns.
    
    Returns:
        Dictionary mapping pattern names to glob patterns
    """
    return COMMON_PATTERNS.copy()
