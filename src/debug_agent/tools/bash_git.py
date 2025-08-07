"""
Git operations and GitHub integration for Bash tool

This module provides specialized support for git workflows and GitHub operations,
including commit creation, pull request management, and repository operations.
"""

import re
import subprocess
from typing import List, Dict, Optional, Tuple, Any
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class GitOperationType(str, Enum):
    """Types of git operations"""
    STATUS = "status"
    DIFF = "diff"
    LOG = "log"
    COMMIT = "commit"
    PUSH = "push"
    PULL = "pull"
    MERGE = "merge"
    REBASE = "rebase"
    BRANCH = "branch"
    TAG = "tag"
    STASH = "stash"
    RESET = "reset"
    CLEAN = "clean"
    ADD = "add"
    CHECKOUT = "checkout"


class GitHubOperationType(str, Enum):
    """Types of GitHub operations"""
    PR_CREATE = "pr_create"
    PR_LIST = "pr_list"
    PR_VIEW = "pr_view"
    PR_MERGE = "pr_merge"
    PR_CLOSE = "pr_close"
    ISSUE_CREATE = "issue_create"
    ISSUE_LIST = "issue_list"
    ISSUE_VIEW = "issue_view"
    ISSUE_CLOSE = "issue_close"
    REPO_VIEW = "repo_view"
    RELEASE_CREATE = "release_create"


@dataclass
class GitWorkflowStep:
    """Represents a step in a git workflow"""
    command: str
    description: str
    required: bool = True
    parallel: bool = False


@dataclass
class GitCommitWorkflow:
    """Workflow for creating git commits"""
    preparation_steps: List[GitWorkflowStep]
    commit_steps: List[GitWorkflowStep]
    verification_steps: List[GitWorkflowStep]


@dataclass
class GitPullRequestWorkflow:
    """Workflow for creating pull requests"""
    analysis_steps: List[GitWorkflowStep]
    preparation_steps: List[GitWorkflowStep]
    creation_steps: List[GitWorkflowStep]


class GitWorkflowManager:
    """
    Manager for git workflows and GitHub integration.
    
    Provides structured workflows for common git operations as specified
    in the bash_tool.yaml requirements.
    """
    
    def __init__(self):
        """Initialize the git workflow manager"""
        self.commit_footer = """
🤖 Generated with [Claude Code](https://claude.ai/code)

Co-Authored-By: Claude <noreply@anthropic.com>"""
    
    def create_commit_workflow(self, files: Optional[List[str]] = None) -> GitCommitWorkflow:
        """
        Create a structured workflow for git commits.
        
        Args:
            files: Optional list of specific files to commit
            
        Returns:
            GitCommitWorkflow with all necessary steps
        """
        # Preparation steps (run in parallel for performance)
        preparation_steps = [
            GitWorkflowStep(
                command="git status",
                description="Show all untracked files",
                parallel=True
            ),
            GitWorkflowStep(
                command="git diff",
                description="Show both staged and unstaged changes",
                parallel=True
            ),
            GitWorkflowStep(
                command="git log --oneline -10",
                description="Show recent commit messages for style reference",
                parallel=True
            )
        ]
        
        # Commit steps
        commit_steps = []
        
        if files:
            # Add specific files
            for file in files:
                commit_steps.append(GitWorkflowStep(
                    command=f'git add "{file}"',
                    description=f"Add {file} to staging area",
                    parallel=True
                ))
        else:
            # Add all relevant files
            commit_steps.append(GitWorkflowStep(
                command="git add .",
                description="Add all changes to staging area"
            ))
        
        # Create commit (this will be customized with actual message)
        commit_steps.append(GitWorkflowStep(
            command="# COMMIT_PLACEHOLDER",
            description="Create commit with message",
            required=True
        ))
        
        # Verification steps
        verification_steps = [
            GitWorkflowStep(
                command="git status",
                description="Verify commit succeeded",
                required=True
            )
        ]
        
        return GitCommitWorkflow(
            preparation_steps=preparation_steps,
            commit_steps=commit_steps,
            verification_steps=verification_steps
        )
    
    def create_pr_workflow(self, base_branch: str = "main") -> GitPullRequestWorkflow:
        """
        Create a structured workflow for pull request creation.
        
        Args:
            base_branch: Base branch for the pull request
            
        Returns:
            GitPullRequestWorkflow with all necessary steps
        """
        # Analysis steps (run in parallel)
        analysis_steps = [
            GitWorkflowStep(
                command="git status",
                description="Show all untracked files",
                parallel=True
            ),
            GitWorkflowStep(
                command="git diff",
                description="Show both staged and unstaged changes",
                parallel=True
            ),
            GitWorkflowStep(
                command="git branch -v",
                description="Check current branch and remote tracking",
                parallel=True
            ),
            GitWorkflowStep(
                command=f"git log {base_branch}..HEAD --oneline",
                description="Show commits that will be included in PR",
                parallel=True
            ),
            GitWorkflowStep(
                command=f"git diff {base_branch}...HEAD",
                description="Show full diff from base branch",
                parallel=True
            )
        ]
        
        # Preparation steps
        preparation_steps = [
            GitWorkflowStep(
                command="# BRANCH_CREATION_PLACEHOLDER",
                description="Create new branch if needed",
                required=False
            ),
            GitWorkflowStep(
                command="# PUSH_PLACEHOLDER", 
                description="Push to remote with -u flag if needed",
                required=False
            )
        ]
        
        # Creation steps
        creation_steps = [
            GitWorkflowStep(
                command="# PR_CREATE_PLACEHOLDER",
                description="Create PR using gh pr create",
                required=True
            )
        ]
        
        return GitPullRequestWorkflow(
            analysis_steps=analysis_steps,
            preparation_steps=preparation_steps,
            creation_steps=creation_steps
        )
    
    def format_commit_message(self, message: str) -> str:
        """
        Format a git commit message with required footer.
        
        Args:
            message: Base commit message
            
        Returns:
            Properly formatted commit message
        """
        # Ensure message doesn't already have the footer
        if "🤖 Generated with [Claude Code]" not in message:
            return message + self.commit_footer
        return message
    
    def create_commit_command(self, message: str) -> str:
        """
        Create a properly formatted git commit command using heredoc.
        
        Args:
            message: Commit message
            
        Returns:
            Formatted git commit command
        """
        formatted_message = self.format_commit_message(message)
        
        # Use heredoc for proper formatting as specified in YAML
        return f"""git commit -m "$(cat <<'EOF'
{formatted_message}
EOF
)" """
    
    def create_pr_command(self, title: str, summary: List[str], test_plan: List[str]) -> str:
        """
        Create a GitHub PR creation command with proper formatting.
        
        Args:
            title: PR title
            summary: List of summary bullet points
            test_plan: List of test plan items
            
        Returns:
            Formatted gh pr create command
        """
        # Format summary
        summary_text = "\n".join(f"• {item}" for item in summary)
        
        # Format test plan
        test_plan_text = "\n".join(f"- [ ] {item}" for item in test_plan)
        
        # Create body
        body = f"""## Summary

{summary_text}

## Test plan

{test_plan_text}

🤖 Generated with [Claude Code](https://claude.ai/code)"""
        
        # Use heredoc for proper formatting
        return f"""gh pr create --title "{title}" --body "$(cat <<'EOF'
{body}
EOF
)" """
    
    def analyze_commit_requirements(self, git_status_output: str, git_diff_output: str) -> Dict[str, Any]:
        """
        Analyze git status and diff output to determine commit requirements.
        
        Args:
            git_status_output: Output from git status
            git_diff_output: Output from git diff
            
        Returns:
            Dictionary with analysis results
        """
        analysis = {
            "has_staged_changes": False,
            "has_unstaged_changes": False,
            "untracked_files": [],
            "modified_files": [],
            "deleted_files": [],
            "renamed_files": [],
            "commit_ready": False,
            "recommendations": []
        }
        
        # Parse git status output
        status_lines = git_status_output.split('\n')
        for line in status_lines:
            line = line.strip()
            
            if line.startswith('M '):
                analysis["modified_files"].append(line[2:].strip())
                analysis["has_staged_changes"] = True
            elif line.startswith(' M'):
                analysis["modified_files"].append(line[2:].strip())
                analysis["has_unstaged_changes"] = True
            elif line.startswith('D '):
                analysis["deleted_files"].append(line[2:].strip())
                analysis["has_staged_changes"] = True
            elif line.startswith('R '):
                analysis["renamed_files"].append(line[2:].strip())
                analysis["has_staged_changes"] = True
            elif line.startswith('??'):
                analysis["untracked_files"].append(line[2:].strip())
        
        # Determine if ready to commit
        analysis["commit_ready"] = analysis["has_staged_changes"]
        
        # Generate recommendations
        if analysis["untracked_files"]:
            analysis["recommendations"].append(
                f"Add {len(analysis['untracked_files'])} untracked files to staging area"
            )
        
        if analysis["has_unstaged_changes"]:
            analysis["recommendations"].append(
                "Stage modified files with 'git add' before committing"
            )
        
        if not analysis["commit_ready"]:
            analysis["recommendations"].append(
                "No staged changes found - add files to staging area first"
            )
        
        return analysis
    
    def analyze_pr_requirements(self, branch_info: str, log_output: str, diff_output: str) -> Dict[str, Any]:
        """
        Analyze repository state for pull request creation.
        
        Args:
            branch_info: Output from git branch -v
            log_output: Output from git log
            diff_output: Output from git diff
            
        Returns:
            Dictionary with analysis results
        """
        analysis = {
            "current_branch": "",
            "tracks_remote": False,
            "needs_push": False,
            "commit_count": 0,
            "commits": [],
            "has_changes": False,
            "recommendations": []
        }
        
        # Parse branch info
        branch_lines = branch_info.split('\n')
        for line in branch_lines:
            if line.startswith('*'):
                # Current branch
                parts = line.split()
                if len(parts) >= 2:
                    analysis["current_branch"] = parts[1]
                
                # Check if tracks remote
                if '[' in line and ']' in line:
                    analysis["tracks_remote"] = True
                    if 'ahead' in line:
                        analysis["needs_push"] = True
        
        # Parse commit log
        log_lines = [line.strip() for line in log_output.split('\n') if line.strip()]
        analysis["commit_count"] = len(log_lines)
        analysis["commits"] = log_lines[:10]  # Limit to 10 most recent
        
        # Check if there are changes
        analysis["has_changes"] = bool(diff_output.strip())
        
        # Generate recommendations
        if not analysis["tracks_remote"]:
            analysis["recommendations"].append(
                "Branch doesn't track a remote - use 'git push -u origin <branch>'"
            )
        
        if analysis["needs_push"]:
            analysis["recommendations"].append(
                "Local branch is ahead of remote - push changes before creating PR"
            )
        
        if analysis["commit_count"] == 0:
            analysis["recommendations"].append(
                "No commits found - make commits before creating PR"
            )
        
        if not analysis["has_changes"]:
            analysis["recommendations"].append(
                "No changes detected - ensure you have committed your changes"
            )
        
        return analysis
    
    def suggest_commit_message(self, file_changes: List[str], change_type: str = "update") -> str:
        """
        Suggest a commit message based on file changes.
        
        Args:
            file_changes: List of changed files
            change_type: Type of change (add, update, fix, etc.)
            
        Returns:
            Suggested commit message
        """
        if not file_changes:
            return f"{change_type}: general improvements"
        
        # Analyze file types
        file_types = set()
        for file in file_changes:
            ext = Path(file).suffix
            if ext in ['.py', '.js', '.ts', '.java', '.cpp', '.c']:
                file_types.add('code')
            elif ext in ['.md', '.txt', '.rst']:
                file_types.add('documentation')
            elif ext in ['.yaml', '.yml', '.json', '.toml', '.cfg']:
                file_types.add('configuration')
            elif ext in ['.html', '.css', '.scss']:
                file_types.add('frontend')
            else:
                file_types.add('files')
        
        # Generate message based on changes
        if len(file_changes) == 1:
            file_name = Path(file_changes[0]).name
            return f"{change_type}: {file_name}"
        elif 'code' in file_types and len(file_types) == 1:
            return f"{change_type}: code implementation"
        elif 'documentation' in file_types and len(file_types) == 1:
            return f"{change_type}: documentation"
        elif 'configuration' in file_types and len(file_types) == 1:
            return f"{change_type}: configuration files"
        else:
            return f"{change_type}: multiple files ({len(file_changes)} files)"
    
    def validate_git_command(self, command: str) -> Tuple[bool, List[str]]:
        """
        Validate git command for safety and best practices.
        
        Args:
            command: Git command to validate
            
        Returns:
            Tuple of (is_safe, warnings)
        """
        warnings = []
        is_safe = True
        
        # Check for dangerous operations
        dangerous_patterns = [
            (r'git\s+push\s+--force(?!\s+--with-lease)', 'Use --force-with-lease instead of --force'),
            (r'git\s+reset\s+--hard', 'Hard reset will discard all local changes'),
            (r'git\s+clean\s+-fd', 'Git clean will permanently delete untracked files'),
            (r'git\s+rebase\s+-i', 'Interactive rebase not supported in non-interactive shells'),
            (r'git\s+add\s+-i', 'Interactive add not supported in non-interactive shells'),
        ]
        
        for pattern, warning in dangerous_patterns:
            if re.search(pattern, command, re.IGNORECASE):
                warnings.append(warning)
                if 'permanently' in warning or 'discard' in warning:
                    is_safe = False
        
        # Check for proper commit message format
        if 'git commit -m' in command and 'EOF' not in command:
            warnings.append('Consider using heredoc format for multi-line commit messages')
        
        return is_safe, warnings
    
    def get_github_operation_type(self, command: str) -> Optional[GitHubOperationType]:
        """
        Identify the type of GitHub operation.
        
        Args:
            command: GitHub CLI command
            
        Returns:
            GitHubOperationType if recognized, None otherwise
        """
        command_lower = command.lower()
        
        if 'gh pr create' in command_lower:
            return GitHubOperationType.PR_CREATE
        elif 'gh pr list' in command_lower:
            return GitHubOperationType.PR_LIST
        elif 'gh pr view' in command_lower:
            return GitHubOperationType.PR_VIEW
        elif 'gh pr merge' in command_lower:
            return GitHubOperationType.PR_MERGE
        elif 'gh issue create' in command_lower:
            return GitHubOperationType.ISSUE_CREATE
        elif 'gh issue list' in command_lower:
            return GitHubOperationType.ISSUE_LIST
        elif 'gh repo view' in command_lower:
            return GitHubOperationType.REPO_VIEW
        elif 'gh release create' in command_lower:
            return GitHubOperationType.RELEASE_CREATE
        
        return None


def create_git_workflow_manager() -> GitWorkflowManager:
    """
    Factory function to create a GitWorkflowManager instance.
    
    Returns:
        Configured GitWorkflowManager instance
    """
    return GitWorkflowManager()


def parse_git_status(status_output: str) -> Dict[str, List[str]]:
    """
    Parse git status output into categorized file lists.
    
    Args:
        status_output: Raw git status output
        
    Returns:
        Dictionary with categorized file lists
    """
    result = {
        "staged": [],
        "modified": [],
        "untracked": [],
        "deleted": [],
        "renamed": []
    }
    
    lines = status_output.split('\n')
    for line in lines:
        line = line.strip()
        if len(line) < 3:
            continue
        
        status_char = line[:2]
        filename = line[3:] if len(line) > 3 else ""
        
        if status_char[0] in ['M', 'A', 'D', 'R']:
            result["staged"].append(filename)
        if status_char[1] == 'M':
            result["modified"].append(filename)
        elif status_char == '??':
            result["untracked"].append(filename)
        elif status_char[0] == 'D' or status_char[1] == 'D':
            result["deleted"].append(filename)
        elif status_char[0] == 'R':
            result["renamed"].append(filename)
    
    return result


def extract_commit_info(log_output: str) -> List[Dict[str, str]]:
    """
    Extract commit information from git log output.
    
    Args:
        log_output: Raw git log output
        
    Returns:
        List of commit information dictionaries
    """
    commits = []
    lines = log_output.split('\n')
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
        
        # Parse format: hash message
        parts = line.split(' ', 1)
        if len(parts) >= 2:
            commits.append({
                "hash": parts[0],
                "message": parts[1] if len(parts) > 1 else ""
            })
    
    return commits
