"""
MultiEdit Tool for LangGraph

Performs multiple find-and-replace operations on a single file in one atomic operation.
Built on top of the Edit tool patterns with comprehensive validation and safety checks.
Based on the specification from multi_edit_tool.yaml.
"""

import os
import time
from typing import List, Dict, Set, Optional, Any
from pathlib import Path

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field, field_validator, model_validator


class EditOperation(BaseModel):
    """Model for a single edit operation"""
    old_string: str = Field(..., description="The text to replace")
    new_string: str = Field(..., description="The text to replace it with")
    replace_all: bool = Field(default=False, description="Replace all occurences of old_string (default false)")

    @field_validator('old_string')
    @classmethod
    def validate_old_string(cls, v):
        """Validate old_string is not empty for normal edits"""
        # Note: empty old_string is allowed for new file creation
        return v

    @model_validator(mode='after')
    def validate_new_string_different(self):
        """Validate that new_string is different from old_string"""
        if hasattr(self, 'old_string') and hasattr(self, 'new_string') and self.new_string == self.old_string:
            raise ValueError("new_string must be different from old_string")
        return self


class MultiEditInput(BaseModel):
    """Input schema for the MultiEdit tool"""
    file_path: str = Field(..., description="The absolute path to the file to modify")
    edits: List[EditOperation] = Field(..., min_items=1, description="Array of edit operations to perform sequentially on the file")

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

    @field_validator('edits')
    @classmethod
    def validate_edits_not_empty(cls, v):
        """Validate that edits list is not empty"""
        if not v:
            raise ValueError("At least one edit operation is required")
        return v


class MultiEditTool(BaseTool):
    """
    LangGraph tool for making multiple edits to a single file in one operation.
    
    This tool provides atomic multi-edit capabilities with comprehensive
    validation, backup creation, and rollback support for safe file
    modifications with multiple sequential operations.
    """
    
    name: str = "multi_edit"
    description: str = """
    Makes multiple edits to a single file in one atomic operation.

    Features:
    - Multiple find-and-replace operations in sequence
    - Built on top of Edit tool with same safety requirements
    - Atomic operations - either all edits succeed or none are applied
    - Requires absolute paths for security
    - Must read existing files first using Read tool
    - Creates backups before editing existing files
    - Sequential edit application with conflict detection

    Usage requirements:
    - Use Read tool first to understand file contents and context
    - Verify directory path is correct before editing
    - Provide absolute file paths only
    - Plan edits carefully to avoid conflicts between operations
    - Ensure all edits result in correct, idiomatic code

    Edit operations:
    - old_string: Text to replace (must match exactly with whitespace)
    - new_string: Replacement text (must be different from old_string)
    - replace_all: Optional flag to replace all occurrences (default: false)

    Safety features:
    - Read-before-edit validation for existing files
    - Automatic backup creation with rollback capability
    - Sequential validation of each edit operation
    - Atomic transaction support (all-or-nothing)
    - Comprehensive error handling with detailed messages

    Special cases:
    - For new file creation: Use empty old_string in first edit
    - For Jupyter notebooks: Use specialized notebook tools instead
    - Avoid emojis unless explicitly requested by user
    """
    
    args_schema: type = MultiEditInput
    
    def __init__(self, workspace_root: Optional[str] = None, enable_backups: bool = True):
        """
        Initialize the MultiEdit tool.
        
        Args:
            workspace_root: Optional workspace root path for validation
            enable_backups: Whether to create backups before editing
        """
        super().__init__()
        self._workspace_root = Path(workspace_root) if workspace_root else None
        self._enable_backups = enable_backups
        self._read_files: Set[str] = set()  # Track files that have been read
        self._multi_edit_stats = {
            "total_multi_edits": 0,
            "total_edit_operations": 0,
            "files_edited": 0,
            "files_created": 0,
            "backups_created": 0,
            "rollbacks_performed": 0,
            "last_edit_time": None,
            "last_file_path": None
        }
    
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
        
        # Check parent directory exists and is writable
        parent_dir = path.parent
        if not parent_dir.exists():
            errors.append(f"Parent directory does not exist: {parent_dir}")
            return errors
        
        if not os.access(parent_dir, os.W_OK):
            errors.append(f"No write permission for directory: {parent_dir}")
        
        # If file exists, check read and write permissions
        if path.exists():
            if not path.is_file():
                errors.append(f"Path exists but is not a file: {file_path}")
                return errors
            
            if not os.access(file_path, os.R_OK):
                errors.append(f"No read permission for existing file: {file_path}")
            
            if not os.access(file_path, os.W_OK):
                errors.append(f"No write permission for existing file: {file_path}")
        
        # Validate workspace constraints if configured
        if self._workspace_root:
            try:
                path.resolve().relative_to(self._workspace_root.resolve())
            except ValueError:
                errors.append(f"File is outside workspace root: {file_path}")
        
        return errors
    
    def _validate_read_requirement(self, file_path: str) -> List[str]:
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
                    "You MUST use the Read tool before editing existing files."
                )
        
        return errors
    
    def _validate_edit_operations(self, edits: List[EditOperation], content: str) -> List[str]:
        """
        Validate all edit operations before applying any.
        
        Args:
            edits: List of edit operations to validate
            content: Current file content (or empty for new files)
            
        Returns:
            List of validation error messages
        """
        errors = []
        simulated_content = content
        
        for i, edit in enumerate(edits):
            # For new file creation, first edit can have empty old_string
            if i == 0 and not content and not edit.old_string:
                # This is valid for new file creation
                simulated_content = edit.new_string
                continue
            
            # Validate old_string exists in current content
            if edit.old_string not in simulated_content:
                errors.append(
                    f"Edit {i+1}: old_string not found in file content: '{edit.old_string[:50]}...'"
                )
                continue
            
            # Check for uniqueness if not replace_all
            if not edit.replace_all:
                occurrences = simulated_content.count(edit.old_string)
                if occurrences > 1:
                    errors.append(
                        f"Edit {i+1}: old_string appears {occurrences} times. "
                        "Use replace_all=True or provide more context for uniqueness."
                    )
                    continue
            
            # Simulate the edit for next validation
            if edit.replace_all:
                simulated_content = simulated_content.replace(edit.old_string, edit.new_string)
            else:
                simulated_content = simulated_content.replace(edit.old_string, edit.new_string, 1)
        
        return errors
    
    def _create_backup(self, file_path: str) -> Optional[str]:
        """
        Create a backup of the existing file before editing.
        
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
            backup_path = path.with_suffix(f"{path.suffix}.multiedit_backup.{timestamp}")
            
            # Ensure backup path is unique
            counter = 1
            while backup_path.exists():
                backup_path = path.with_suffix(f"{path.suffix}.multiedit_backup.{timestamp}.{counter}")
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
    
    def _apply_edits(self, content: str, edits: List[EditOperation]) -> str:
        """
        Apply all edit operations sequentially to the content.
        
        Args:
            content: Original content (or empty for new files)
            edits: List of edit operations to apply
            
        Returns:
            Modified content after all edits
        """
        current_content = content
        
        for i, edit in enumerate(edits):
            # Handle new file creation case
            if i == 0 and not content and not edit.old_string:
                current_content = edit.new_string
                continue
            
            # Apply the edit
            if edit.replace_all:
                current_content = current_content.replace(edit.old_string, edit.new_string)
            else:
                current_content = current_content.replace(edit.old_string, edit.new_string, 1)
        
        return current_content
    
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
    
    def _restore_from_backup(self, file_path: str, backup_path: str) -> bool:
        """
        Restore file from backup in case of failure.
        
        Returns:
            True if restore was successful
        """
        try:
            if backup_path and os.path.exists(backup_path):
                with open(backup_path, 'rb') as src:
                    content = src.read()
                
                with open(file_path, 'wb') as dst:
                    dst.write(content)
                
                return True
        except Exception as e:
            print(f"Warning: Could not restore from backup {backup_path}: {e}")
        
        return False
    
    def _format_results(
        self,
        file_path: str,
        edits: List[EditOperation],
        original_content: str,
        final_content: str,
        was_existing: bool,
        backup_path: Optional[str]
    ) -> str:
        """
        Format the multi-edit operation results for display.
        
        Returns:
            Formatted results string
        """
        path = Path(file_path)
        original_lines = original_content.count('\n') + 1 if original_content else 0
        final_lines = final_content.count('\n') + 1 if final_content else 0
        final_size = len(final_content.encode('utf-8'))
        
        result_lines = [
            f"✅ Successfully applied {len(edits)} edit(s) to: {file_path}",
            f"📝 Content: {original_lines} → {final_lines} line(s), {final_size} bytes"
        ]
        
        if was_existing:
            result_lines.append("🔄 Modified existing file")
            if backup_path:
                result_lines.append(f"💾 Backup created: {backup_path}")
        else:
            result_lines.append("🆕 Created new file")
        
        # Add edit operation summary
        result_lines.append(f"🔧 Applied {len(edits)} edit operation(s):")
        for i, edit in enumerate(edits, 1):
            if not edit.old_string and i == 1:  # New file creation
                result_lines.append(f"  {i}. Created file with {len(edit.new_string)} characters")
            else:
                old_preview = edit.old_string[:30] + "..." if len(edit.old_string) > 30 else edit.old_string
                new_preview = edit.new_string[:30] + "..." if len(edit.new_string) > 30 else edit.new_string
                replace_mode = " (all)" if edit.replace_all else ""
                result_lines.append(f"  {i}. '{old_preview}' → '{new_preview}'{replace_mode}")
        
        # Add content preview for small changes
        if len(final_content) <= 500 and final_lines <= 20:
            result_lines.extend([
                "",
                "📋 Final content:",
                final_content
            ])
        
        return "\n".join(result_lines)
    
    def _run(self, file_path: str, edits: List[EditOperation]) -> str:
        """
        Execute the multi-edit operation.
        
        Args:
            file_path: Absolute path to file to edit
            edits: List of edit operations to apply
            
        Returns:
            Result message describing the operation
        """
        try:
            # Update statistics
            self._multi_edit_stats["total_multi_edits"] += 1
            self._multi_edit_stats["total_edit_operations"] += len(edits)
            self._multi_edit_stats["last_file_path"] = file_path
            self._multi_edit_stats["last_edit_time"] = time.time()
            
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
            
            # Read current file content (or empty for new files)
            original_content = ""
            if was_existing:
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        original_content = f.read()
                except UnicodeDecodeError:
                    try:
                        with open(file_path, 'r', encoding='latin-1') as f:
                            original_content = f.read()
                    except Exception as e:
                        return f"❌ Error reading file with fallback encoding: {str(e)}"
                except Exception as e:
                    return f"❌ Error reading file: {str(e)}"
            
            # Validate all edit operations before applying any
            edit_errors = self._validate_edit_operations(edits, original_content)
            if edit_errors:
                return f"❌ Edit validation errors:\n" + "\n".join(f"- {error}" for error in edit_errors)
            
            # Create backup if editing existing file
            backup_path = None
            if was_existing:
                backup_path = self._create_backup(file_path)
                if backup_path:
                    self._multi_edit_stats["backups_created"] += 1
            
            # Apply all edits
            try:
                final_content = self._apply_edits(original_content, edits)
            except Exception as e:
                return f"❌ Error applying edits: {str(e)}"
            
            # Write the modified content
            success, error_msg = self._write_file(file_path, final_content)
            if not success:
                # Attempt to restore from backup if write failed
                if backup_path and self._restore_from_backup(file_path, backup_path):
                    self._multi_edit_stats["rollbacks_performed"] += 1
                    return f"❌ Write operation failed, restored from backup: {error_msg}"
                else:
                    return f"❌ Write operation failed: {error_msg}"
            
            # Update statistics
            if was_existing:
                self._multi_edit_stats["files_edited"] += 1
            else:
                self._multi_edit_stats["files_created"] += 1
            
            # Format and return results
            return self._format_results(
                file_path, edits, original_content, final_content, was_existing, backup_path
            )
            
        except Exception as e:
            return f"❌ Unexpected error during multi-edit operation: {str(e)}"
    
    async def _arun(self, file_path: str, edits: List[EditOperation]) -> str:
        """Async version of the run method"""
        return self._run(file_path, edits)
    
    def get_read_files(self) -> List[str]:
        """Get list of files that have been read in this session"""
        return list(self._read_files)
    
    def clear_read_files(self) -> str:
        """Clear the list of read files"""
        self._read_files.clear()
        return "Read files list cleared."
    
    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about multi-edit tool usage"""
        stats = self._multi_edit_stats.copy()
        if stats["last_edit_time"]:
            stats["last_edit_time_str"] = time.strftime(
                "%Y-%m-%d %H:%M:%S", 
                time.localtime(stats["last_edit_time"])
            )
        return {
            **stats,
            "read_files_count": len(self._read_files),
            "backups_enabled": self._enable_backups,
            "workspace_root": str(self._workspace_root) if self._workspace_root else None
        }
    
    def clear_stats(self) -> str:
        """Clear multi-edit statistics"""
        self._multi_edit_stats = {
            "total_multi_edits": 0,
            "total_edit_operations": 0,
            "files_edited": 0,
            "files_created": 0,
            "backups_created": 0,
            "rollbacks_performed": 0,
            "last_edit_time": None,
            "last_file_path": None
        }
        return "Multi-edit statistics cleared."


def create_multi_edit_tool(
    workspace_root: Optional[str] = None, 
    enable_backups: bool = True
) -> MultiEditTool:
    """
    Factory function to create a MultiEdit tool instance.
    
    Args:
        workspace_root: Optional workspace root path for validation
        enable_backups: Whether to create backups before editing files
        
    Returns:
        Configured MultiEditTool instance
    """
    return MultiEditTool(workspace_root=workspace_root, enable_backups=enable_backups)


def create_simple_multi_edit(
    file_path: str, 
    edits: List[Dict[str, Any]]
) -> MultiEditInput:
    """
    Helper function to create a simple multi-edit input.
    
    Args:
        file_path: Absolute path to file to edit
        edits: List of edit dictionaries with old_string, new_string, and optional replace_all
        
    Returns:
        MultiEditInput instance
    """
    edit_operations = [EditOperation(**edit) for edit in edits]
    return MultiEditInput(file_path=file_path, edits=edit_operations)


def create_edit_operation(
    old_string: str, 
    new_string: str, 
    replace_all: bool = False
) -> EditOperation:
    """
    Helper function to create a single edit operation.
    
    Args:
        old_string: Text to replace
        new_string: Replacement text
        replace_all: Whether to replace all occurrences
        
    Returns:
        EditOperation instance
    """
    return EditOperation(old_string=old_string, new_string=new_string, replace_all=replace_all)


def create_new_file_edit(content: str) -> EditOperation:
    """
    Helper function to create an edit operation for new file creation.
    
    Args:
        content: Content for the new file
        
    Returns:
        EditOperation for new file creation (empty old_string)
    """
    return EditOperation(old_string="", new_string=content, replace_all=False)


# Common multi-edit patterns for convenience
COMMON_MULTI_EDIT_PATTERNS = {
    "rename_variable": lambda old_name, new_name: [
        create_edit_operation(old_name, new_name, replace_all=True)
    ],
    
    "add_import": lambda import_statement, after_imports: [
        create_edit_operation(after_imports, after_imports + "\n" + import_statement)
    ],
    
    "replace_function_body": lambda func_signature, new_body: [
        create_edit_operation(
            func_signature + ":\n    pass", 
            func_signature + ":\n" + new_body
        )
    ],
    
    "update_config_value": lambda key, old_value, new_value: [
        create_edit_operation(f'"{key}": {old_value}', f'"{key}": {new_value}')
    ],
    
    "add_class_method": lambda class_end, method_code: [
        create_edit_operation(class_end, method_code + "\n\n" + class_end)
    ]
}


def get_multi_edit_pattern(pattern_name: str, **kwargs) -> List[EditOperation]:
    """
    Get a predefined multi-edit pattern with parameters.
    
    Args:
        pattern_name: Name of the pattern
        **kwargs: Parameters for the pattern
        
    Returns:
        List of EditOperation instances
        
    Raises:
        KeyError: If pattern name is not found
    """
    if pattern_name not in COMMON_MULTI_EDIT_PATTERNS:
        available = ", ".join(COMMON_MULTI_EDIT_PATTERNS.keys())
        raise KeyError(f"Pattern '{pattern_name}' not found. Available: {available}")
    
    pattern_func = COMMON_MULTI_EDIT_PATTERNS[pattern_name]
    return pattern_func(**kwargs)


def list_multi_edit_patterns() -> Dict[str, str]:
    """
    Get all available multi-edit patterns.
    
    Returns:
        Dictionary mapping pattern names to descriptions
    """
    return {
        "rename_variable": "Rename a variable throughout the file",
        "add_import": "Add an import statement after existing imports",
        "replace_function_body": "Replace the body of a function",
        "update_config_value": "Update a configuration value in JSON-like format",
        "add_class_method": "Add a method to a class"
    }
