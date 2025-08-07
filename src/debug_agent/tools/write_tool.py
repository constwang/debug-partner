"""
Write Tool for LangGraph

Writes files to the local filesystem with comprehensive validation and safety checks.
Requires files to be read first before writing and prefers editing over creating new files.
Based on the specification from write_tool.yaml.
"""

import os
import time
from typing import Dict, Set, Optional, Any
from pathlib import Path

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field, field_validator


class WriteInput(BaseModel):
    """Input schema for the Write tool"""
    file_path: str = Field(..., description="The absolute path to the file to write (must be absolute, not relative)")
    content: str = Field(..., description="The content to write to the file")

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

    @field_validator('content')
    @classmethod
    def validate_content(cls, v):
        """Validate content (can be empty but not None)"""
        if v is None:
            raise ValueError("Content cannot be None")
        return v


class WriteTool(BaseTool):
    """
    LangGraph tool for writing files to the local filesystem with safety checks.
    
    This tool provides comprehensive file writing capabilities with
    read-before-write validation, backup creation, and strict safety
    requirements for AI agent file operations.
    """
    
    name: str = "write"
    description: str = """
    Writes a file to the local filesystem with comprehensive safety checks.

    Features:
    - Requires absolute paths for security
    - Overwrites existing files (with backup creation)
    - MUST read existing files first using Read tool
    - Prefers editing existing files over creating new ones
    - Creates backups before overwriting existing files
    - Validates file permissions and access
    - Tracks file operations for safety

    Usage requirements:
    - Always provide absolute file paths
    - Use Read tool first for existing files (tool will fail otherwise)
    - Prefer editing existing files over creating new files
    - Never proactively create documentation files (*.md, README)
    - Only include emojis if explicitly requested by user

    Safety features:
    - Read-before-write validation for existing files
    - Automatic backup creation before overwriting
    - File permission and access validation
    - Operation tracking and statistics
    - Comprehensive error handling

    Common use cases:
    - Writing configuration files
    - Creating source code files
    - Updating existing files after reading
    - Generating data files and outputs
    - Creating scripts and utilities
    """
    
    args_schema: type = WriteInput
    
    def __init__(self, workspace_root: Optional[str] = None, enable_backups: bool = True):
        """
        Initialize the Write tool.
        
        Args:
            workspace_root: Optional workspace root path for validation
            enable_backups: Whether to create backups before overwriting files
        """
        super().__init__()
        self._workspace_root = Path(workspace_root) if workspace_root else None
        self._enable_backups = enable_backups
        self._read_files: Set[str] = set()  # Track files that have been read
        self._write_stats = {
            "total_writes": 0,
            "files_overwritten": 0,
            "files_created": 0,
            "backups_created": 0,
            "last_write_time": None,
            "last_file_path": None
        }
    
    def mark_file_as_read(self, file_path: str) -> None:
        """Mark a file as having been read in this session"""
        normalized_path = str(Path(file_path).resolve())
        self._read_files.add(normalized_path)
    
    def _validate_file_access(self, file_path: str) -> list[str]:
        """
        Validate file access permissions and constraints.
        
        Returns:
            List of validation error messages
        """
        errors = []
        path = Path(file_path)
        
        # Check parent directory exists and is writable
        parent_dir = path.parent
        if not parent_dir.exists():
            errors.append(f"Parent directory does not exist: {parent_dir}")
            return errors
        
        if not os.access(parent_dir, os.W_OK):
            errors.append(f"No write permission for directory: {parent_dir}")
        
        # If file exists, check write permissions
        if path.exists():
            if not path.is_file():
                errors.append(f"Path exists but is not a file: {file_path}")
                return errors
            
            if not os.access(file_path, os.W_OK):
                errors.append(f"No write permission for existing file: {file_path}")
        
        # Validate workspace constraints if configured
        if self._workspace_root:
            try:
                path.resolve().relative_to(self._workspace_root.resolve())
            except ValueError:
                errors.append(f"File is outside workspace root: {file_path}")
        
        return errors
    
    def _validate_read_requirement(self, file_path: str) -> list[str]:
        """
        Validate that existing files have been read first.
        
        Returns:
            List of validation error messages
        """
        errors = []
        path = Path(file_path)
        normalized_path = str(path.resolve())
        
        # Only check read requirement for existing files
        if path.exists() and path.is_file():
            if normalized_path not in self._read_files:
                errors.append(
                    f"Existing file has not been read first: {file_path}. "
                    "You MUST use the Read tool before writing to existing files."
                )
        
        return errors
    
    def _validate_file_creation_policy(self, file_path: str) -> list[str]:
        """
        Validate file creation policies and restrictions.
        
        Returns:
            List of validation error messages
        """
        errors = []
        path = Path(file_path)
        
        # Check if creating new documentation files
        if not path.exists():
            suffix = path.suffix.lower()
            name = path.name.lower()
            
            # Check for documentation files
            if suffix == '.md' or name.startswith('readme'):
                errors.append(
                    f"Creating documentation files is not allowed: {file_path}. "
                    "Only create documentation files if explicitly requested by the user."
                )
        
        return errors
    
    def _create_backup(self, file_path: str) -> Optional[str]:
        """
        Create a backup of the existing file before overwriting.
        
        Returns:
            Path to backup file or None if backup failed/disabled
        """
        if not self._enable_backups:
            return None
        
        path = Path(file_path)
        if not path.exists():
            return None
        
        try:
            # Generate backup filename with timestamp
            timestamp = int(time.time())
            backup_path = path.with_suffix(f"{path.suffix}.backup.{timestamp}")
            
            # Ensure backup path is unique
            counter = 1
            while backup_path.exists():
                backup_path = path.with_suffix(f"{path.suffix}.backup.{timestamp}.{counter}")
                counter += 1
            
            # Copy file content to backup
            with open(file_path, 'rb') as src:
                content = src.read()
            
            with open(backup_path, 'wb') as dst:
                dst.write(content)
            
            return str(backup_path)
            
        except Exception as e:
            print(f"Warning: Could not create backup for {file_path}: {e}")
            return None
    
    def _write_file(self, file_path: str, content: str) -> tuple[bool, str]:
        """
        Write content to the file.
        
        Returns:
            Tuple of (success, error_message)
        """
        try:
            # Write content to file
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            return True, ""
            
        except UnicodeEncodeError:
            # Try with different encoding if UTF-8 fails
            try:
                with open(file_path, 'w', encoding='latin-1') as f:
                    f.write(content)
                return True, ""
            except Exception as e:
                return False, f"Failed to write with fallback encoding: {str(e)}"
                
        except Exception as e:
            return False, f"Failed to write file: {str(e)}"
    
    def _format_results(
        self,
        file_path: str,
        content: str,
        was_existing: bool,
        backup_path: Optional[str]
    ) -> str:
        """
        Format the write operation results for display.
        
        Returns:
            Formatted results string
        """
        path = Path(file_path)
        content_lines = content.count('\n') + 1 if content else 0
        content_size = len(content.encode('utf-8'))
        
        result_lines = [
            f"✅ Successfully wrote file: {file_path}",
            f"📝 Content: {content_lines} line(s), {content_size} bytes"
        ]
        
        if was_existing:
            result_lines.append("🔄 Overwrote existing file")
            if backup_path:
                result_lines.append(f"💾 Backup created: {backup_path}")
        else:
            result_lines.append("🆕 Created new file")
        
        # Add content preview if reasonable size
        if content and len(content) <= 200:
            result_lines.extend([
                "",
                "📋 Content preview:",
                content[:200] + ("..." if len(content) > 200 else "")
            ])
        elif content_lines <= 10:
            lines = content.split('\n')[:5]
            result_lines.extend([
                "",
                "📋 First few lines:",
                *[f"  {i+1}. {line}" for i, line in enumerate(lines)]
            ])
            if content_lines > 5:
                result_lines.append(f"  ... and {content_lines - 5} more lines")
        
        return "\n".join(result_lines)
    
    def _run(self, file_path: str, content: str) -> str:
        """
        Execute the file write operation.
        
        Args:
            file_path: Absolute path to file to write
            content: Content to write to the file
            
        Returns:
            Result message describing the operation
        """
        try:
            # Update statistics
            self._write_stats["total_writes"] += 1
            self._write_stats["last_file_path"] = file_path
            self._write_stats["last_write_time"] = time.time()
            
            path = Path(file_path)
            was_existing = path.exists()
            
            # Validate file access
            access_errors = self._validate_file_access(file_path)
            if access_errors:
                return f"❌ File access errors:\n" + "\n".join(f"- {error}" for error in access_errors)
            
            # Validate read requirement for existing files
            read_errors = self._validate_read_requirement(file_path)
            if read_errors:
                return f"❌ Read requirement errors:\n" + "\n".join(f"- {error}" for error in read_errors)
            
            # Validate file creation policy
            creation_errors = self._validate_file_creation_policy(file_path)
            if creation_errors:
                return f"❌ File creation policy errors:\n" + "\n".join(f"- {error}" for error in creation_errors)
            
            # Create backup if overwriting existing file
            backup_path = None
            if was_existing:
                backup_path = self._create_backup(file_path)
                if backup_path:
                    self._write_stats["backups_created"] += 1
            
            # Write the file
            success, error_msg = self._write_file(file_path, content)
            if not success:
                return f"❌ Write operation failed: {error_msg}"
            
            # Update statistics
            if was_existing:
                self._write_stats["files_overwritten"] += 1
            else:
                self._write_stats["files_created"] += 1
            
            # Format and return results
            return self._format_results(file_path, content, was_existing, backup_path)
            
        except Exception as e:
            return f"❌ Unexpected error during write operation: {str(e)}"
    
    async def _arun(self, file_path: str, content: str) -> str:
        """Async version of the run method"""
        return self._run(file_path, content)
    
    def get_read_files(self) -> list[str]:
        """Get list of files that have been read in this session"""
        return list(self._read_files)
    
    def clear_read_files(self) -> str:
        """Clear the list of read files"""
        self._read_files.clear()
        return "Read files list cleared."
    
    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about write tool usage"""
        stats = self._write_stats.copy()
        if stats["last_write_time"]:
            stats["last_write_time_str"] = time.strftime(
                "%Y-%m-%d %H:%M:%S", 
                time.localtime(stats["last_write_time"])
            )
        return {
            **stats,
            "read_files_count": len(self._read_files),
            "backups_enabled": self._enable_backups,
            "workspace_root": str(self._workspace_root) if self._workspace_root else None
        }
    
    def clear_stats(self) -> str:
        """Clear write statistics"""
        self._write_stats = {
            "total_writes": 0,
            "files_overwritten": 0,
            "files_created": 0,
            "backups_created": 0,
            "last_write_time": None,
            "last_file_path": None
        }
        return "Write statistics cleared."


def create_write_tool(
    workspace_root: Optional[str] = None, 
    enable_backups: bool = True
) -> WriteTool:
    """
    Factory function to create a Write tool instance.
    
    Args:
        workspace_root: Optional workspace root path for validation
        enable_backups: Whether to create backups before overwriting files
        
    Returns:
        Configured WriteTool instance
    """
    return WriteTool(workspace_root=workspace_root, enable_backups=enable_backups)


def create_simple_write(file_path: str, content: str) -> WriteInput:
    """
    Helper function to create a simple write input.
    
    Args:
        file_path: Absolute path to file to write
        content: Content to write to the file
        
    Returns:
        WriteInput instance
    """
    return WriteInput(file_path=file_path, content=content)


# Common file templates for convenience
COMMON_FILE_TEMPLATES = {
    "python_script": '''#!/usr/bin/env python3
"""
{description}
"""

def main():
    """Main function"""
    pass

if __name__ == "__main__":
    main()
''',
    
    "python_module": '''"""
{description}
"""

# Add your module code here
''',
    
    "json_config": '''{{
    "name": "{name}",
    "version": "1.0.0",
    "description": "{description}"
}}''',
    
    "yaml_config": '''name: {name}
version: 1.0.0
description: {description}

# Add configuration here
''',
    
    "shell_script": '''#!/bin/bash
# {description}

set -e

# Add your script here
''',
    
    "gitignore": '''# Byte-compiled / optimized / DLL files
__pycache__/
*.py[cod]
*$py.class

# Distribution / packaging
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg

# PyInstaller
*.manifest
*.spec

# Installer logs
pip-log.txt
pip-delete-this-directory.txt

# Unit test / coverage reports
htmlcov/
.tox/
.coverage
.coverage.*
.cache
nosetests.xml
coverage.xml
*.cover
.hypothesis/
.pytest_cache/

# Translations
*.mo
*.pot

# Django stuff:
*.log
local_settings.py
db.sqlite3

# Flask stuff:
instance/
.webassets-cache

# Scrapy stuff:
.scrapy

# Sphinx documentation
docs/_build/

# PyBuilder
target/

# Jupyter Notebook
.ipynb_checkpoints

# pyenv
.python-version

# celery beat schedule file
celerybeat-schedule

# SageMath parsed files
*.sage.py

# Environments
.env
.venv
env/
venv/
ENV/
env.bak/
venv.bak/

# Spyder project settings
.spyderproject
.spyproject

# Rope project settings
.ropeproject

# mkdocs documentation
/site

# mypy
.mypy_cache/
.dmypy.json
dmypy.json
''',
    
    "requirements_txt": '''# Add your Python dependencies here
# Example:
# requests>=2.25.0
# flask>=2.0.0
''',
    
    "dockerfile": '''FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "main.py"]
''',
    
    "makefile": '''# Makefile for {name}

.PHONY: help install test clean

help:
\t@echo "Available commands:"
\t@echo "  install  - Install dependencies"
\t@echo "  test     - Run tests"
\t@echo "  clean    - Clean build artifacts"

install:
\t@echo "Installing dependencies..."

test:
\t@echo "Running tests..."

clean:
\t@echo "Cleaning up..."
'''
}


def get_file_template(template_name: str, **kwargs) -> str:
    """
    Get a file template with variable substitution.
    
    Args:
        template_name: Name of the template
        **kwargs: Variables to substitute in the template
        
    Returns:
        Template content with substitutions
        
    Raises:
        KeyError: If template name is not found
    """
    if template_name not in COMMON_FILE_TEMPLATES:
        available = ", ".join(COMMON_FILE_TEMPLATES.keys())
        raise KeyError(f"Template '{template_name}' not found. Available: {available}")
    
    template = COMMON_FILE_TEMPLATES[template_name]
    
    # Provide default values for common variables
    defaults = {
        "name": "unnamed",
        "description": "Add description here"
    }
    
    # Merge defaults with provided kwargs
    variables = {**defaults, **kwargs}
    
    try:
        return template.format(**variables)
    except KeyError as e:
        raise ValueError(f"Template requires variable: {e}")


def list_file_templates() -> Dict[str, str]:
    """
    Get all available file templates.
    
    Returns:
        Dictionary mapping template names to template content
    """
    return COMMON_FILE_TEMPLATES.copy()


def create_file_from_template(
    template_name: str,
    file_path: str,
    **kwargs
) -> WriteInput:
    """
    Create a WriteInput from a template.
    
    Args:
        template_name: Name of the template to use
        file_path: Absolute path where file should be written
        **kwargs: Variables to substitute in template
        
    Returns:
        WriteInput instance with template content
    """
    content = get_file_template(template_name, **kwargs)
    return WriteInput(file_path=file_path, content=content)


def detect_file_type_from_path(file_path: str) -> str:
    """
    Detect likely file type from file path.
    
    Args:
        file_path: Path to analyze
        
    Returns:
        Detected file type or "unknown"
    """
    path = Path(file_path)
    suffix = path.suffix.lower()
    name = path.name.lower()
    
    type_mappings = {
        '.py': 'python',
        '.js': 'javascript', 
        '.ts': 'typescript',
        '.json': 'json',
        '.yaml': 'yaml',
        '.yml': 'yaml',
        '.sh': 'shell',
        '.bat': 'batch',
        '.dockerfile': 'dockerfile',
        '.md': 'markdown',
        '.txt': 'text',
        '.cfg': 'config',
        '.ini': 'config',
        '.toml': 'config'
    }
    
    if suffix in type_mappings:
        return type_mappings[suffix]
    
    if name in ['makefile', 'dockerfile', 'requirements.txt', '.gitignore']:
        return name.replace('.', '')
    
    return "unknown"
