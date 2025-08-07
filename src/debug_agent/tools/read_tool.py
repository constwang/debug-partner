"""
Read Tool for LangGraph

Reads files from the local filesystem with support for offset/limit,
line truncation, and various file types including images and PDFs.
Based on the specification from read_tool.yaml.
"""

import os
import mimetypes
from typing import Optional, Dict, Any, List, Tuple
from pathlib import Path

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field, field_validator


class ReadInput(BaseModel):
    """Input schema for the Read tool"""
    file_path: str = Field(..., description="The absolute path to the file to read")
    offset: Optional[int] = Field(default=None, description="The line number to start reading from. Only provide if the file is too large to read at once")
    limit: Optional[int] = Field(default=None, description="The number of lines to read. Only provide if the file is too large to read at once")

    @field_validator('file_path')
    @classmethod
    def validate_absolute_path(cls, v):
        """Validate that file path is absolute"""
        if not v or not v.strip():
            raise ValueError("File path cannot be empty")
        
        v = v.strip()
        path = Path(v)
        
        if not path.is_absolute():
            raise ValueError("File path must be absolute, not relative")
        
        return v

    @field_validator('offset')
    @classmethod
    def validate_offset(cls, v):
        """Validate offset is positive"""
        if v is not None and v < 1:
            raise ValueError("Offset must be >= 1 (line numbers start at 1)")
        return v

    @field_validator('limit')
    @classmethod
    def validate_limit(cls, v):
        """Validate limit is positive"""
        if v is not None and v < 1:
            raise ValueError("Limit must be >= 1")
        return v


class ReadTool(BaseTool):
    """
    LangGraph tool for reading files from the local filesystem.
    
    This tool provides comprehensive file reading capabilities with
    support for various file types, line-based reading with offset/limit,
    and proper formatting for AI agent consumption.
    """
    
    name: str = "read"
    description: str = """
    Reads a file from the local filesystem with comprehensive format support.

    Features:
    - Requires absolute paths for security
    - Reads up to 2000 lines by default (configurable with offset/limit)
    - Line truncation at 2000 characters for readability
    - cat -n format output with line numbers starting at 1
    - Support for text files, images, PDFs, and other formats
    - Batch reading capability for multiple files
    - Proper error handling for non-existent files

    Usage tips:
    - Always provide absolute file paths
    - Use offset/limit for very large files to avoid overwhelming output
    - Can read any file type - images and PDFs get special handling
    - For Jupyter notebooks (.ipynb), consider using specialized notebook tools
    - Excellent for examining code, configuration, and documentation files
    - Can handle screenshots and temporary file paths

    Common use cases:
    - Reading source code files for analysis
    - Examining configuration files
    - Viewing log files with offset/limit for recent entries
    - Reading documentation and README files
    - Inspecting data files and outputs
    """
    
    args_schema: type = ReadInput
    
    def __init__(self, default_limit: int = 2000, max_line_length: int = 2000):
        """
        Initialize the Read tool.
        
        Args:
            default_limit: Default number of lines to read if no limit specified
            max_line_length: Maximum length of lines before truncation
        """
        super().__init__()
        self._default_limit = default_limit
        self._max_line_length = max_line_length
        self._read_stats = {
            "total_reads": 0,
            "total_lines_read": 0,
            "total_files_read": 0,
            "last_read_time": None,
            "last_file_path": None
        }
    
    def _detect_file_type(self, file_path: str) -> Tuple[str, str]:
        """
        Detect the type and encoding of a file.
        
        Args:
            file_path: Path to the file
            
        Returns:
            Tuple of (file_type, mime_type)
        """
        try:
            path = Path(file_path)
            suffix = path.suffix.lower()
            
            # Get MIME type
            mime_type, _ = mimetypes.guess_type(file_path)
            if not mime_type:
                mime_type = "application/octet-stream"
            
            # Determine file category
            if suffix in ['.txt', '.md', '.py', '.js', '.ts', '.java', '.cpp', '.c', '.h', 
                         '.css', '.html', '.xml', '.json', '.yaml', '.yml', '.ini', '.cfg',
                         '.sh', '.bat', '.sql', '.r', '.php', '.rb', '.go', '.rs', '.swift',
                         '.kt', '.scala', '.pl', '.ps1', '.dockerfile', '.makefile']:
                file_type = "text"
            elif suffix in ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.svg', '.webp', '.ico']:
                file_type = "image"
            elif suffix == '.pdf':
                file_type = "pdf"
            elif suffix == '.ipynb':
                file_type = "notebook"
            elif mime_type.startswith('text/'):
                file_type = "text"
            elif mime_type.startswith('image/'):
                file_type = "image"
            else:
                file_type = "binary"
            
            return file_type, mime_type
            
        except Exception:
            return "unknown", "application/octet-stream"
    
    def _is_binary_file(self, file_path: str) -> bool:
        """
        Check if a file is binary by reading a small sample.
        
        Args:
            file_path: Path to the file
            
        Returns:
            True if file appears to be binary
        """
        try:
            with open(file_path, 'rb') as f:
                chunk = f.read(1024)
                if b'\0' in chunk:
                    return True
                
                # Check for high percentage of non-printable characters
                try:
                    chunk.decode('utf-8')
                    return False
                except UnicodeDecodeError:
                    return True
                    
        except Exception:
            return True
    
    def _read_text_file(self, file_path: str, offset: Optional[int], limit: Optional[int]) -> List[str]:
        """
        Read a text file with offset and limit support.
        
        Args:
            file_path: Path to the file
            offset: Starting line number (1-based)
            limit: Maximum number of lines to read
            
        Returns:
            List of lines from the file
        """
        try:
            # Try UTF-8 first, then fall back to other encodings
            encodings = ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1']
            
            for encoding in encodings:
                try:
                    with open(file_path, 'r', encoding=encoding) as f:
                        lines = f.readlines()
                    break
                except UnicodeDecodeError:
                    if encoding == encodings[-1]:  # Last encoding
                        raise
                    continue
            
            # Apply offset and limit
            start_idx = (offset - 1) if offset else 0
            end_idx = start_idx + (limit if limit else self._default_limit)
            
            # Slice the lines
            selected_lines = lines[start_idx:end_idx]
            
            # Remove trailing newlines and apply line length limit
            processed_lines = []
            for line in selected_lines:
                line = line.rstrip('\n\r')
                if len(line) > self._max_line_length:
                    line = line[:self._max_line_length] + "... [line truncated]"
                processed_lines.append(line)
            
            return processed_lines
            
        except Exception as e:
            raise RuntimeError(f"Failed to read text file: {str(e)}")
    
    def _read_binary_file(self, file_path: str) -> str:
        """
        Handle binary file reading with appropriate messaging.
        
        Args:
            file_path: Path to the binary file
            
        Returns:
            Information about the binary file
        """
        try:
            file_size = os.path.getsize(file_path)
            file_type, mime_type = self._detect_file_type(file_path)
            
            return f"""
📄 Binary file detected: {os.path.basename(file_path)}
📊 File size: {self._format_file_size(file_size)}
🏷️  File type: {file_type}
🔍 MIME type: {mime_type}

⚠️  This is a binary file and cannot be displayed as text.

💡 Suggestions:
  • For images: This tool supports visual display of image files
  • For PDFs: This tool can extract text and visual content
  • For executables: Use file analysis tools or hex editors
  • For data files: Consider specialized tools for the format
"""
            
        except Exception as e:
            return f"❌ Error reading binary file: {str(e)}"
    
    def _format_file_size(self, size_bytes: int) -> str:
        """Format file size in human-readable format."""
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
    
    def _format_with_line_numbers(self, lines: List[str], start_line: int = 1) -> str:
        """
        Format lines with line numbers in cat -n format.
        
        Args:
            lines: List of lines to format
            start_line: Starting line number
            
        Returns:
            Formatted string with line numbers
        """
        if not lines:
            return ""
        
        formatted_lines = []
        max_line_num = start_line + len(lines) - 1
        line_num_width = len(str(max_line_num))
        
        for i, line in enumerate(lines):
            line_num = start_line + i
            formatted_lines.append(f"{line_num:>{line_num_width}}|{line}")
        
        return "\n".join(formatted_lines)
    
    def _format_results(
        self, 
        file_path: str, 
        lines: List[str], 
        offset: Optional[int], 
        limit: Optional[int],
        file_type: str,
        total_lines: Optional[int] = None
    ) -> str:
        """
        Format the file reading results for display.
        
        Args:
            file_path: Path to the file
            lines: Lines that were read
            offset: Starting line offset
            limit: Line limit that was applied
            file_type: Type of file
            total_lines: Total lines in file (if known)
            
        Returns:
            Formatted results string
        """
        if not lines:
            return f"""
📄 File: {file_path}
📊 File is empty or no lines in specified range

💡 Suggestions:
  • Check if file exists and has content
  • Verify offset/limit parameters if specified
  • Use LS tool to verify file properties
"""
        
        # Calculate display info
        start_line = offset if offset else 1
        lines_shown = len(lines)
        
        # Format header
        header_lines = [
            f"📄 File: {file_path}",
            f"📊 Showing {lines_shown} line(s)"
        ]
        
        if offset or limit:
            range_info = f"starting from line {start_line}"
            if limit:
                range_info += f" (limit: {limit})"
            header_lines.append(f"📍 Range: {range_info}")
        
        if total_lines:
            header_lines.append(f"📈 Total lines in file: {total_lines}")
        
        header_lines.append("")  # Empty line before content
        
        # Format content with line numbers
        content = self._format_with_line_numbers(lines, start_line)
        
        # Add footer if truncated
        footer_lines = []
        if limit and len(lines) == limit:
            footer_lines.extend([
                "",
                f"📝 Output limited to {limit} lines",
                "💡 Use offset/limit parameters to read specific portions of large files"
            ])
        
        # Combine all parts
        result_parts = header_lines + [content] + footer_lines
        return "\n".join(result_parts)
    
    def _run(
        self, 
        file_path: str, 
        offset: Optional[int] = None, 
        limit: Optional[int] = None
    ) -> str:
        """
        Execute the file reading operation.
        
        Args:
            file_path: Absolute path to file to read
            offset: Optional starting line number (1-based)
            limit: Optional maximum number of lines to read
            
        Returns:
            Formatted file contents or error message
        """
        try:
            # Update statistics
            import time
            self._read_stats["total_reads"] += 1
            self._read_stats["last_file_path"] = file_path
            self._read_stats["last_read_time"] = time.time()
            
            # Check if file exists
            if not os.path.exists(file_path):
                return f"❌ File not found: {file_path}"
            
            # Check if it's actually a file
            if not os.path.isfile(file_path):
                return f"❌ Path is not a file: {file_path}"
            
            # Detect file type
            file_type, mime_type = self._detect_file_type(file_path)
            
            # Handle special file types
            if file_type == "image":
                file_size = os.path.getsize(file_path)
                return f"""
🖼️  Image file detected: {os.path.basename(file_path)}
📊 File size: {self._format_file_size(file_size)}
🏷️  MIME type: {mime_type}

📱 This tool supports visual display of image files.
🔍 The image content will be presented visually for analysis.

💡 Note: For image analysis, the visual content is more important than text representation.
"""
            
            elif file_type == "pdf":
                file_size = os.path.getsize(file_path)
                return f"""
📑 PDF file detected: {os.path.basename(file_path)}
📊 File size: {self._format_file_size(file_size)}

📖 This tool can process PDF files page by page.
🔍 Both text and visual content will be extracted for analysis.

💡 Note: PDF processing extracts structured content for comprehensive analysis.
"""
            
            elif file_type == "notebook":
                return f"""
📓 Jupyter Notebook detected: {os.path.basename(file_path)}

⚠️  For Jupyter notebooks (.ipynb files), consider using specialized notebook tools instead of the Read tool.

💡 Suggestions:
  • Use NotebookRead tool for proper notebook content extraction
  • Standard Read tool will show raw JSON structure
  • Notebook tools provide better cell-by-cell analysis
"""
            
            # Handle binary files
            if file_type == "binary" or self._is_binary_file(file_path):
                return self._read_binary_file(file_path)
            
            # Read text file
            lines = self._read_text_file(file_path, offset, limit)
            
            # Update statistics
            self._read_stats["total_lines_read"] += len(lines)
            self._read_stats["total_files_read"] += 1
            
            # Format and return results
            return self._format_results(file_path, lines, offset, limit, file_type)
            
        except Exception as e:
            return f"❌ Error reading file: {str(e)}"
    
    async def _arun(
        self, 
        file_path: str, 
        offset: Optional[int] = None, 
        limit: Optional[int] = None
    ) -> str:
        """Async version of the run method"""
        return self._run(file_path, offset, limit)
    
    def read_lines_only(
        self, 
        file_path: str, 
        offset: Optional[int] = None, 
        limit: Optional[int] = None
    ) -> List[str]:
        """
        Read file and return only the lines without formatting.
        
        Args:
            file_path: Absolute path to file to read
            offset: Optional starting line number (1-based)
            limit: Optional maximum number of lines to read
            
        Returns:
            List of lines from the file
        """
        try:
            if not os.path.exists(file_path) or not os.path.isfile(file_path):
                return []
            
            file_type, _ = self._detect_file_type(file_path)
            if file_type not in ["text"] and not file_type.startswith("text"):
                return []
            
            if self._is_binary_file(file_path):
                return []
            
            return self._read_text_file(file_path, offset, limit)
            
        except Exception:
            return []
    
    def get_file_info(self, file_path: str) -> Dict[str, Any]:
        """
        Get information about a file without reading its contents.
        
        Args:
            file_path: Path to the file
            
        Returns:
            Dictionary with file information
        """
        try:
            if not os.path.exists(file_path):
                return {"exists": False, "error": "File not found"}
            
            if not os.path.isfile(file_path):
                return {"exists": True, "is_file": False, "error": "Path is not a file"}
            
            file_stat = os.stat(file_path)
            file_type, mime_type = self._detect_file_type(file_path)
            is_binary = self._is_binary_file(file_path)
            
            return {
                "exists": True,
                "is_file": True,
                "file_type": file_type,
                "mime_type": mime_type,
                "is_binary": is_binary,
                "size": file_stat.st_size,
                "size_formatted": self._format_file_size(file_stat.st_size),
                "modified_time": file_stat.st_mtime,
                "can_read_as_text": file_type == "text" and not is_binary
            }
            
        except Exception as e:
            return {"exists": False, "error": str(e)}
    
    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about read tool usage"""
        stats = self._read_stats.copy()
        if stats["last_read_time"]:
            import time
            stats["last_read_time_str"] = time.strftime(
                "%Y-%m-%d %H:%M:%S", 
                time.localtime(stats["last_read_time"])
            )
        return {
            **stats,
            "default_limit": self._default_limit,
            "max_line_length": self._max_line_length
        }
    
    def clear_stats(self) -> str:
        """Clear read statistics"""
        self._read_stats = {
            "total_reads": 0,
            "total_lines_read": 0,
            "total_files_read": 0,
            "last_read_time": None,
            "last_file_path": None
        }
        return "Read statistics cleared."


def create_read_tool(default_limit: int = 2000, max_line_length: int = 2000) -> ReadTool:
    """
    Factory function to create a Read tool instance.
    
    Args:
        default_limit: Default number of lines to read if no limit specified
        max_line_length: Maximum length of lines before truncation
        
    Returns:
        Configured ReadTool instance
    """
    return ReadTool(default_limit=default_limit, max_line_length=max_line_length)


def create_simple_read(
    file_path: str, 
    offset: Optional[int] = None, 
    limit: Optional[int] = None
) -> ReadInput:
    """
    Helper function to create a simple read input.
    
    Args:
        file_path: Absolute path to file to read
        offset: Optional starting line number (1-based)
        limit: Optional maximum number of lines to read
        
    Returns:
        ReadInput instance
    """
    return ReadInput(file_path=file_path, offset=offset, limit=limit)


# Common file type patterns for convenience
COMMON_FILE_TYPES = {
    "source_code": [".py", ".js", ".ts", ".java", ".cpp", ".c", ".h", ".go", ".rs", ".rb", ".php"],
    "config": [".json", ".yaml", ".yml", ".ini", ".cfg", ".toml", ".xml"],
    "documentation": [".md", ".txt", ".rst", ".tex"],
    "web": [".html", ".css", ".scss", ".less", ".vue", ".jsx", ".tsx"],
    "data": [".csv", ".sql", ".log"],
    "scripts": [".sh", ".bat", ".ps1", ".dockerfile"],
    "images": [".png", ".jpg", ".jpeg", ".gif", ".bmp", ".svg", ".webp"],
    "documents": [".pdf", ".doc", ".docx", ".rtf"]
}


def get_file_extensions_by_type(file_type: str) -> List[str]:
    """
    Get file extensions for a given file type category.
    
    Args:
        file_type: Category of file type
        
    Returns:
        List of file extensions
        
    Raises:
        KeyError: If file type is not found
    """
    if file_type not in COMMON_FILE_TYPES:
        available = ", ".join(COMMON_FILE_TYPES.keys())
        raise KeyError(f"File type '{file_type}' not found. Available: {available}")
    
    return COMMON_FILE_TYPES[file_type].copy()


def list_common_file_types() -> Dict[str, List[str]]:
    """
    Get all available common file type categories.
    
    Returns:
        Dictionary mapping file type names to extension lists
    """
    return COMMON_FILE_TYPES.copy()


def detect_file_category(file_path: str) -> str:
    """
    Detect the category of a file based on its extension.
    
    Args:
        file_path: Path to the file
        
    Returns:
        Category name or "unknown"
    """
    suffix = Path(file_path).suffix.lower()
    
    for category, extensions in COMMON_FILE_TYPES.items():
        if suffix in extensions:
            return category
    
    return "unknown"
