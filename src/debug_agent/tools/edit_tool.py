"""
Edit Tool for LangGraph

This tool performs exact string replacements in files with comprehensive
validation and safety checks. Based on the specification from edit_tool.yaml.
"""

import os
import re
from typing import Dict, Set, Optional, List
from pathlib import Path

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field, field_validator, model_validator


class EditInput(BaseModel):
    """Input schema for the Edit tool"""
    file_path: str = Field(..., description="The absolute path to the file to modify")
    old_string: str = Field(..., description="The text to replace")
    new_string: str = Field(..., description="The text to replace it with (must be different from old_string)")
    replace_all: bool = Field(default=False, description="Replace all occurences of old_string (default false)")

    @field_validator('file_path')
    @classmethod
    def validate_file_path(cls, v):
        """Validate that file path is absolute and reasonable"""
        if not v or not v.strip():
            raise ValueError("File path cannot be empty")
        
        path = Path(v.strip())
        if not path.is_absolute():
            raise ValueError("File path must be absolute")
        
        return v.strip()

    @field_validator('old_string')
    @classmethod
    def validate_old_string(cls, v):
        """Validate old_string is not empty"""
        if not v:
            raise ValueError("old_string cannot be empty")
        return v

    @model_validator(mode='after')
    def validate_new_string_different(self):
        """Validate that new_string is different from old_string"""
        if hasattr(self, 'old_string') and hasattr(self, 'new_string') and self.new_string == self.old_string:
            raise ValueError("new_string must be different from old_string")
        return self


class EditTool(BaseTool):
    """
    LangGraph tool for performing exact string replacements in files.
    
    This tool provides safe file editing with comprehensive validation,
    requiring files to be read first and ensuring exact string matches.
    """
    
    name: str = "edit"
    description: str = """
    Performs exact string replacements in files.

    Usage:
    - You must use the Read tool at least once before editing any file
    - When editing text, ensure you preserve exact indentation as it appears
    - The edit will FAIL if old_string is not unique unless replace_all=True
    - Use replace_all for renaming variables or replacing multiple instances
    - ALWAYS prefer editing existing files over creating new ones
    - Only use emojis if explicitly requested

    Safety features:
    - Validates file existence and permissions
    - Tracks which files have been read in the session
    - Ensures old_string uniqueness to prevent unintended changes
    - Preserves file backup before modification
    """
    
    args_schema: type = EditInput
    
    def __init__(self, workspace_root: Optional[str] = None, enable_backups: bool = True):
        """
        Initialize the Edit tool.
        
        Args:
            workspace_root: Optional workspace root path for validation
            enable_backups: Whether to create backups before editing
        """
        super().__init__()
        self._workspace_root = Path(workspace_root) if workspace_root else None
        self._enable_backups = enable_backups
        self._read_files: Set[str] = set()  # Track files that have been read
        
    def mark_file_as_read(self, file_path: str) -> None:
        """Mark a file as having been read in this session"""
        normalized_path = str(Path(file_path).resolve())
        self._read_files.add(normalized_path)
    
    def _validate_file_access(self, file_path: str) -> List[str]:
        """
        Validate file access permissions and constraints.
        
        Returns:
            List of validation error messages
        """
        errors = []
        path = Path(file_path)
        
        # Check if file exists
        if not path.exists():
            errors.append(f"File does not exist: {file_path}")
            return errors
        
        # Check if it's actually a file
        if not path.is_file():
            errors.append(f"Path is not a file: {file_path}")
            return errors
        
        # Check read permissions
        if not os.access(file_path, os.R_OK):
            errors.append(f"No read permission for file: {file_path}")
            return errors
            
        # Check write permissions
        if not os.access(file_path, os.W_OK):
            errors.append(f"No write permission for file: {file_path}")
            return errors
        
        # Validate workspace constraints if configured
        if self._workspace_root:
            try:
                path.resolve().relative_to(self._workspace_root.resolve())
            except ValueError:
                errors.append(f"File is outside workspace root: {file_path}")
        
        return errors
    
    def _validate_read_requirement(self, file_path: str) -> List[str]:
        """
        Validate that the file has been read in this session.
        
        Returns:
            List of validation error messages
        """
        errors = []
        normalized_path = str(Path(file_path).resolve())
        
        if normalized_path not in self._read_files:
            errors.append(
                f"File has not been read in this session: {file_path}. "
                "You must use the Read tool before editing."
            )
        
        return errors
    
    def _validate_string_replacement(self, content: str, old_string: str, replace_all: bool) -> List[str]:
        """
        Validate the string replacement operation.
        
        Returns:
            List of validation error messages
        """
        errors = []
        
        # Check if old_string exists in content
        if old_string not in content:
            errors.append(f"old_string not found in file content")
            return errors
        
        # Check uniqueness if not replace_all
        if not replace_all:
            occurrences = content.count(old_string)
            if occurrences > 1:
                errors.append(
                    f"old_string appears {occurrences} times in file. "
                    "Either provide more context to make it unique or use replace_all=True"
                )
        
        return errors
    
    def _create_backup(self, file_path: str) -> Optional[str]:
        """
        Create a backup of the file before editing.
        
        Returns:
            Path to backup file or None if backup failed
        """
        if not self._enable_backups:
            return None
            
        try:
            path = Path(file_path)
            backup_path = path.with_suffix(path.suffix + '.backup')
            
            # Read original content
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Write backup
            with open(backup_path, 'w', encoding='utf-8') as f:
                f.write(content)
                
            return str(backup_path)
            
        except Exception as e:
            print(f"Warning: Could not create backup for {file_path}: {e}")
            return None
    
    def _perform_replacement(
        self, 
        content: str, 
        old_string: str, 
        new_string: str, 
        replace_all: bool
    ) -> str:
        """
        Perform the actual string replacement.
        
        Returns:
            Modified content
        """
        if replace_all:
            return content.replace(old_string, new_string)
        else:
            # Replace only the first occurrence
            return content.replace(old_string, new_string, 1)
    
    def _run(
        self, 
        file_path: str, 
        old_string: str, 
        new_string: str, 
        replace_all: bool = False
    ) -> str:
        """
        Execute the edit operation.
        
        Args:
            file_path: Absolute path to the file to modify
            old_string: Text to replace
            new_string: Text to replace it with
            replace_all: Whether to replace all occurrences
            
        Returns:
            Result message describing the operation
        """
        try:
            # Validate file access
            access_errors = self._validate_file_access(file_path)
            if access_errors:
                return f"File access errors:\n" + "\n".join(f"- {error}" for error in access_errors)
            
            # Validate read requirement
            read_errors = self._validate_read_requirement(file_path)
            if read_errors:
                return f"Read requirement errors:\n" + "\n".join(f"- {error}" for error in read_errors)
            
            # Read current file content
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    original_content = f.read()
            except UnicodeDecodeError:
                try:
                    with open(file_path, 'r', encoding='latin-1') as f:
                        original_content = f.read()
                except Exception as e:
                    return f"Error reading file with fallback encoding: {str(e)}"
            except Exception as e:
                return f"Error reading file: {str(e)}"
            
            # Validate string replacement
            replacement_errors = self._validate_string_replacement(original_content, old_string, replace_all)
            if replacement_errors:
                return f"String replacement errors:\n" + "\n".join(f"- {error}" for error in replacement_errors)
            
            # Create backup if enabled
            backup_path = self._create_backup(file_path)
            
            # Perform replacement
            modified_content = self._perform_replacement(original_content, old_string, new_string, replace_all)
            
            # Write modified content back to file
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(modified_content)
            except Exception as e:
                return f"Error writing modified content to file: {str(e)}"
            
            # Generate result message
            occurrences = original_content.count(old_string)
            replacements_made = occurrences if replace_all else 1
            
            result_lines = [
                f"✅ Successfully edited {file_path}",
                f"📝 Replaced {replacements_made} occurrence(s) of text",
                f"📊 Original content: {len(original_content)} characters",
                f"📊 Modified content: {len(modified_content)} characters"
            ]
            
            if backup_path:
                result_lines.append(f"💾 Backup created: {backup_path}")
            
            # Add preview of changes
            if len(old_string) <= 50 and len(new_string) <= 50:
                result_lines.append(f"🔄 Changed: '{old_string}' → '{new_string}'")
            else:
                result_lines.append(f"🔄 Changed: {len(old_string)} chars → {len(new_string)} chars")
            
            return "\n".join(result_lines)
            
        except Exception as e:
            return f"Unexpected error during edit operation: {str(e)}"
    
    async def _arun(
        self, 
        file_path: str, 
        old_string: str, 
        new_string: str, 
        replace_all: bool = False
    ) -> str:
        """Async version of the run method"""
        return self._run(file_path, old_string, new_string, replace_all)
    
    def get_read_files(self) -> List[str]:
        """Get list of files that have been read in this session"""
        return list(self._read_files)
    
    def clear_read_files(self) -> str:
        """Clear the list of read files"""
        self._read_files.clear()
        return "Read files list cleared."
    
    def get_stats(self) -> Dict[str, any]:
        """Get statistics about the edit tool usage"""
        return {
            "files_read_count": len(self._read_files),
            "files_read": list(self._read_files),
            "backups_enabled": self._enable_backups,
            "workspace_root": str(self._workspace_root) if self._workspace_root else None
        }


def create_edit_tool(
    workspace_root: Optional[str] = None, 
    enable_backups: bool = True
) -> EditTool:
    """
    Factory function to create an Edit tool instance.
    
    Args:
        workspace_root: Optional workspace root path for validation
        enable_backups: Whether to create backups before editing
        
    Returns:
        Configured EditTool instance
    """
    return EditTool(workspace_root=workspace_root, enable_backups=enable_backups)


# Helper functions for common edit operations
def create_simple_edit(
    file_path: str,
    old_string: str, 
    new_string: str,
    replace_all: bool = False
) -> EditInput:
    """
    Helper function to create a simple edit input.
    
    Args:
        file_path: Absolute path to file
        old_string: Text to replace
        new_string: Replacement text
        replace_all: Whether to replace all occurrences
        
    Returns:
        EditInput instance
    """
    return EditInput(
        file_path=file_path,
        old_string=old_string,
        new_string=new_string,
        replace_all=replace_all
    )


def validate_indentation_preservation(old_string: str, new_string: str) -> bool:
    """
    Helper function to validate that indentation is preserved in replacement.
    
    Args:
        old_string: Original text
        new_string: Replacement text
        
    Returns:
        True if indentation appears to be preserved
    """
    # Get leading whitespace from first line of each string
    old_lines = old_string.split('\n')
    new_lines = new_string.split('\n')
    
    if not old_lines or not new_lines:
        return True
    
    # Extract leading whitespace from first line
    old_indent = re.match(r'^(\s*)', old_lines[0])
    new_indent = re.match(r'^(\s*)', new_lines[0])
    
    if old_indent and new_indent:
        return old_indent.group(1) == new_indent.group(1)
    
    return True
