"""
LS Tool for LangGraph

Lists files and directories in a given path with optional glob pattern filtering.
Provides detailed file metadata and supports ignore patterns for cleaner output.
Based on the specification from ls_tool.yaml.
"""

import os
import stat
import time
import fnmatch
from typing import List, Optional, Dict, Any, Union
from pathlib import Path

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field, field_validator


class LSInput(BaseModel):
    """Input schema for the LS tool"""
    path: str = Field(..., description="The absolute path to the directory to list (must be absolute, not relative)")
    ignore: Optional[List[str]] = Field(default=None, description="List of glob patterns to ignore")

    @field_validator('path')
    @classmethod
    def validate_absolute_path(cls, v):
        """Validate that path is absolute and exists"""
        if not v or not v.strip():
            raise ValueError("Path cannot be empty")
        
        v = v.strip()
        path = Path(v)
        
        if not path.is_absolute():
            raise ValueError("Path must be absolute, not relative")
        
        if not path.exists():
            raise ValueError(f"Path does not exist: {v}")
        
        if not path.is_dir():
            raise ValueError(f"Path is not a directory: {v}")
        
        return v

    @field_validator('ignore')
    @classmethod
    def validate_ignore_patterns(cls, v):
        """Validate ignore patterns are not empty"""
        if v is not None:
            # Filter out empty patterns
            v = [pattern.strip() for pattern in v if pattern and pattern.strip()]
            return v if v else None
        return v


class FileInfo(BaseModel):
    """Model for file/directory information"""
    name: str
    path: str
    is_directory: bool
    is_file: bool
    is_symlink: bool
    size: int
    permissions: str
    owner: str
    group: str
    modified_time: float
    modified_time_str: str
    is_hidden: bool


class LSTool(BaseTool):
    """
    LangGraph tool for listing files and directories with advanced filtering.
    
    This tool provides comprehensive directory listing capabilities with
    glob pattern filtering, detailed file metadata, and clean formatting
    suitable for AI agent consumption.
    """
    
    name: str = "ls"
    description: str = """
    Lists files and directories in a given path.

    Features:
    - Requires absolute paths for security and clarity
    - Optional glob pattern filtering to ignore unwanted files
    - Detailed file metadata (size, permissions, timestamps)
    - Distinguishes between files, directories, and symlinks
    - Clean, organized output suitable for AI processing
    - Hidden file detection and handling

    Usage tips:
    - Always provide absolute paths (e.g., /home/user/project)
    - Use ignore patterns to filter out unwanted files (e.g., "*.pyc", "__pycache__")
    - Generally prefer Glob and Grep tools if you know specific search patterns
    - Useful for exploring unknown directory structures
    - Combine with other tools for comprehensive file analysis

    Common ignore patterns:
    - ".*" - Hide all hidden files
    - "*.pyc" - Ignore Python bytecode files
    - "__pycache__" - Ignore Python cache directories
    - "node_modules" - Ignore Node.js dependencies
    - ".git" - Ignore Git repository data
    """
    
    args_schema: type = LSInput
    
    def __init__(self, show_hidden: bool = True, show_metadata: bool = True):
        """
        Initialize the LS tool.
        
        Args:
            show_hidden: Whether to show hidden files by default
            show_metadata: Whether to include detailed file metadata
        """
        super().__init__()
        self._show_hidden = show_hidden
        self._show_metadata = show_metadata
        self._listing_stats = {
            "total_listings": 0,
            "total_files_listed": 0,
            "last_listing_time": None,
            "last_path": None
        }
    
    def _should_ignore_file(self, file_name: str, ignore_patterns: Optional[List[str]]) -> bool:
        """
        Check if a file should be ignored based on patterns.
        
        Args:
            file_name: Name of the file to check
            ignore_patterns: List of glob patterns to match against
            
        Returns:
            True if file should be ignored
        """
        if not ignore_patterns:
            return False
        
        for pattern in ignore_patterns:
            if fnmatch.fnmatch(file_name, pattern):
                return True
        
        return False
    
    def _get_file_permissions(self, file_path: str) -> str:
        """
        Get human-readable file permissions.
        
        Args:
            file_path: Path to the file
            
        Returns:
            Permission string (e.g., "rwxr-xr--")
        """
        try:
            file_stat = os.stat(file_path)
            mode = file_stat.st_mode
            
            permissions = ""
            
            # Owner permissions
            permissions += "r" if mode & stat.S_IRUSR else "-"
            permissions += "w" if mode & stat.S_IWUSR else "-"
            permissions += "x" if mode & stat.S_IXUSR else "-"
            
            # Group permissions
            permissions += "r" if mode & stat.S_IRGRP else "-"
            permissions += "w" if mode & stat.S_IWGRP else "-"
            permissions += "x" if mode & stat.S_IXGRP else "-"
            
            # Other permissions
            permissions += "r" if mode & stat.S_IROTH else "-"
            permissions += "w" if mode & stat.S_IWOTH else "-"
            permissions += "x" if mode & stat.S_IXOTH else "-"
            
            return permissions
            
        except (OSError, IOError):
            return "unknown"
    
    def _get_file_owner_info(self, file_path: str) -> tuple[str, str]:
        """
        Get file owner and group information.
        
        Args:
            file_path: Path to the file
            
        Returns:
            Tuple of (owner, group)
        """
        try:
            file_stat = os.stat(file_path)
            
            # Try to get user and group names
            try:
                import pwd
                import grp
                owner = pwd.getpwuid(file_stat.st_uid).pw_name
                group = grp.getgrgid(file_stat.st_gid).gr_name
            except (ImportError, KeyError):
                # Fallback to numeric IDs
                owner = str(file_stat.st_uid)
                group = str(file_stat.st_gid)
            
            return owner, group
            
        except (OSError, IOError):
            return "unknown", "unknown"
    
    def _collect_file_info(self, file_path: str, file_name: str) -> FileInfo:
        """
        Collect comprehensive information about a file or directory.
        
        Args:
            file_path: Full path to the file
            file_name: Name of the file
            
        Returns:
            FileInfo object with metadata
        """
        try:
            path_obj = Path(file_path)
            file_stat = os.stat(file_path)
            
            # Basic file type detection
            is_directory = path_obj.is_dir()
            is_file = path_obj.is_file()
            is_symlink = path_obj.is_symlink()
            is_hidden = file_name.startswith('.')
            
            # File size
            size = file_stat.st_size if is_file else 0
            
            # Permissions and ownership
            permissions = self._get_file_permissions(file_path)
            owner, group = self._get_file_owner_info(file_path)
            
            # Modification time
            modified_time = file_stat.st_mtime
            modified_time_str = time.strftime(
                "%Y-%m-%d %H:%M:%S", 
                time.localtime(modified_time)
            )
            
            return FileInfo(
                name=file_name,
                path=file_path,
                is_directory=is_directory,
                is_file=is_file,
                is_symlink=is_symlink,
                size=size,
                permissions=permissions,
                owner=owner,
                group=group,
                modified_time=modified_time,
                modified_time_str=modified_time_str,
                is_hidden=is_hidden
            )
            
        except (OSError, IOError) as e:
            # Return minimal info for inaccessible files
            return FileInfo(
                name=file_name,
                path=file_path,
                is_directory=False,
                is_file=False,
                is_symlink=False,
                size=0,
                permissions="unknown",
                owner="unknown",
                group="unknown",
                modified_time=0,
                modified_time_str="unknown",
                is_hidden=file_name.startswith('.')
            )
    
    def _list_directory_contents(self, directory_path: str, ignore_patterns: Optional[List[str]]) -> List[FileInfo]:
        """
        List all files and directories in the given path.
        
        Args:
            directory_path: Path to directory to list
            ignore_patterns: Patterns to ignore
            
        Returns:
            List of FileInfo objects
        """
        try:
            entries = []
            
            for item in os.listdir(directory_path):
                # Check if item should be ignored
                if self._should_ignore_file(item, ignore_patterns):
                    continue
                
                # Skip hidden files if configured
                if not self._show_hidden and item.startswith('.'):
                    continue
                
                item_path = os.path.join(directory_path, item)
                file_info = self._collect_file_info(item_path, item)
                entries.append(file_info)
            
            # Sort entries: directories first, then files, alphabetically
            entries.sort(key=lambda x: (not x.is_directory, x.name.lower()))
            
            return entries
            
        except (OSError, IOError) as e:
            raise RuntimeError(f"Failed to list directory contents: {str(e)}")
    
    def _format_file_size(self, size_bytes: int) -> str:
        """
        Format file size in human-readable format.
        
        Args:
            size_bytes: Size in bytes
            
        Returns:
            Formatted size string
        """
        if size_bytes == 0:
            return "0B"
        
        units = ["B", "KB", "MB", "GB", "TB"]
        unit_index = 0
        size = float(size_bytes)
        
        while size >= 1024 and unit_index < len(units) - 1:
            size /= 1024
            unit_index += 1
        
        if unit_index == 0:
            return f"{int(size)}B"
        else:
            return f"{size:.1f}{units[unit_index]}"
    
    def _format_results(self, entries: List[FileInfo], directory_path: str, ignore_patterns: Optional[List[str]]) -> str:
        """
        Format the directory listing results for display.
        
        Args:
            entries: List of file information objects
            directory_path: Path that was listed
            ignore_patterns: Patterns that were ignored
            
        Returns:
            Formatted results string
        """
        if not entries:
            result_lines = [
                f"📁 Directory listing for: {directory_path}",
                "📂 Directory is empty (or all files are ignored)"
            ]
        else:
            # Count different types
            dirs = [e for e in entries if e.is_directory]
            files = [e for e in entries if e.is_file]
            symlinks = [e for e in entries if e.is_symlink]
            hidden = [e for e in entries if e.is_hidden]
            
            result_lines = [
                f"📁 Directory listing for: {directory_path}",
                f"📊 Found {len(entries)} items ({len(dirs)} directories, {len(files)} files, {len(symlinks)} symlinks)",
                ""
            ]
            
            if hidden:
                result_lines.append(f"🔒 Hidden items: {len(hidden)}")
            
            if ignore_patterns:
                result_lines.append(f"🚫 Ignore patterns: {', '.join(ignore_patterns)}")
            
            result_lines.append("")
            
            # Format entries
            for i, entry in enumerate(entries, 1):
                # File type indicator
                if entry.is_directory:
                    icon = "📁"
                elif entry.is_symlink:
                    icon = "🔗"
                elif entry.is_hidden:
                    icon = "🔒"
                else:
                    icon = "📄"
                
                # Basic info line
                if self._show_metadata:
                    size_str = self._format_file_size(entry.size) if entry.is_file else "-"
                    result_lines.append(
                        f"  {i:3d}. {icon} {entry.name} "
                        f"({size_str}, {entry.permissions}, {entry.modified_time_str})"
                    )
                else:
                    result_lines.append(f"  {i:3d}. {icon} {entry.name}")
        
        # Add usage suggestions
        if entries:
            result_lines.extend([
                "",
                "💡 Suggestions:",
                "  • Use Glob tool for pattern-based file discovery",
                "  • Use Grep tool for content-based file searches",
                "  • Use Read tool to examine specific files",
                "  • Add ignore patterns to filter unwanted files"
            ])
        
        return "\n".join(result_lines)
    
    def _run(self, path: str, ignore: Optional[List[str]] = None) -> str:
        """
        Execute the directory listing operation.
        
        Args:
            path: Absolute path to directory to list
            ignore: Optional list of glob patterns to ignore
            
        Returns:
            Formatted directory listing
        """
        try:
            # Update statistics
            import time
            self._listing_stats["total_listings"] += 1
            self._listing_stats["last_path"] = path
            self._listing_stats["last_listing_time"] = time.time()
            
            # List directory contents
            entries = self._list_directory_contents(path, ignore)
            
            # Update statistics
            self._listing_stats["total_files_listed"] += len(entries)
            
            # Format and return results
            return self._format_results(entries, path, ignore)
            
        except Exception as e:
            return f"❌ Directory listing failed: {str(e)}"
    
    async def _arun(self, path: str, ignore: Optional[List[str]] = None) -> str:
        """Async version of the run method"""
        return self._run(path, ignore)
    
    def get_entries_only(self, path: str, ignore: Optional[List[str]] = None) -> List[FileInfo]:
        """
        Get directory entries as FileInfo objects for programmatic use.
        
        Args:
            path: Absolute path to directory to list
            ignore: Optional list of glob patterns to ignore
            
        Returns:
            List of FileInfo objects
        """
        try:
            return self._list_directory_contents(path, ignore)
        except Exception:
            return []
    
    def get_file_names_only(self, path: str, ignore: Optional[List[str]] = None) -> List[str]:
        """
        Get only file names for simple programmatic use.
        
        Args:
            path: Absolute path to directory to list
            ignore: Optional list of glob patterns to ignore
            
        Returns:
            List of file names
        """
        try:
            entries = self._list_directory_contents(path, ignore)
            return [entry.name for entry in entries]
        except Exception:
            return []
    
    def get_directories_only(self, path: str, ignore: Optional[List[str]] = None) -> List[str]:
        """
        Get only directory names.
        
        Args:
            path: Absolute path to directory to list
            ignore: Optional list of glob patterns to ignore
            
        Returns:
            List of directory names
        """
        try:
            entries = self._list_directory_contents(path, ignore)
            return [entry.name for entry in entries if entry.is_directory]
        except Exception:
            return []
    
    def get_files_only(self, path: str, ignore: Optional[List[str]] = None) -> List[str]:
        """
        Get only file names (excluding directories).
        
        Args:
            path: Absolute path to directory to list
            ignore: Optional list of glob patterns to ignore
            
        Returns:
            List of file names
        """
        try:
            entries = self._list_directory_contents(path, ignore)
            return [entry.name for entry in entries if entry.is_file]
        except Exception:
            return []
    
    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about LS tool usage"""
        stats = self._listing_stats.copy()
        if stats["last_listing_time"]:
            import time
            stats["last_listing_time_str"] = time.strftime(
                "%Y-%m-%d %H:%M:%S", 
                time.localtime(stats["last_listing_time"])
            )
        return {
            **stats,
            "show_hidden": self._show_hidden,
            "show_metadata": self._show_metadata
        }
    
    def clear_stats(self) -> str:
        """Clear listing statistics"""
        self._listing_stats = {
            "total_listings": 0,
            "total_files_listed": 0,
            "last_listing_time": None,
            "last_path": None
        }
        return "Listing statistics cleared."


def create_ls_tool(show_hidden: bool = True, show_metadata: bool = True) -> LSTool:
    """
    Factory function to create an LS tool instance.
    
    Args:
        show_hidden: Whether to show hidden files by default
        show_metadata: Whether to include detailed file metadata
        
    Returns:
        Configured LSTool instance
    """
    return LSTool(show_hidden=show_hidden, show_metadata=show_metadata)


def create_simple_ls(path: str, ignore: Optional[List[str]] = None) -> LSInput:
    """
    Helper function to create a simple LS input.
    
    Args:
        path: Absolute path to directory to list
        ignore: Optional list of glob patterns to ignore
        
    Returns:
        LSInput instance
    """
    return LSInput(path=path, ignore=ignore)


# Common ignore patterns for convenience
COMMON_IGNORE_PATTERNS = {
    "python": ["*.pyc", "*.pyo", "__pycache__", "*.egg-info", ".pytest_cache"],
    "node": ["node_modules", "*.log", ".npm", ".yarn"],
    "git": [".git", ".gitignore"],
    "build": ["build", "dist", "*.o", "*.so", "*.dll"],
    "temp": ["*.tmp", "*.temp", "temp", "tmp"],
    "hidden": [".*"],
    "backup": ["*.bak", "*.backup", "*~"],
    "ide": [".vscode", ".idea", "*.swp", "*.swo"],
    "os": [".DS_Store", "Thumbs.db", "desktop.ini"],
    "logs": ["*.log", "logs", "log"]
}


def get_common_ignore_patterns(pattern_name: str) -> List[str]:
    """
    Get common ignore patterns by name.
    
    Args:
        pattern_name: Name of the common pattern set
        
    Returns:
        List of ignore patterns
        
    Raises:
        KeyError: If pattern name is not found
    """
    if pattern_name not in COMMON_IGNORE_PATTERNS:
        available = ", ".join(COMMON_IGNORE_PATTERNS.keys())
        raise KeyError(f"Pattern set '{pattern_name}' not found. Available: {available}")
    
    return COMMON_IGNORE_PATTERNS[pattern_name].copy()


def list_common_ignore_patterns() -> Dict[str, List[str]]:
    """
    Get all available common ignore pattern sets.
    
    Returns:
        Dictionary mapping pattern names to ignore pattern lists
    """
    return COMMON_IGNORE_PATTERNS.copy()


def combine_ignore_patterns(*pattern_names: str) -> List[str]:
    """
    Combine multiple common ignore pattern sets.
    
    Args:
        *pattern_names: Names of pattern sets to combine
        
    Returns:
        Combined list of ignore patterns
    """
    combined = []
    for name in pattern_names:
        combined.extend(get_common_ignore_patterns(name))
    
    # Remove duplicates while preserving order
    seen = set()
    result = []
    for pattern in combined:
        if pattern not in seen:
            seen.add(pattern)
            result.append(pattern)
    
    return result
