"""
Security validation and safety measures for Bash tool

This module provides comprehensive security validation for bash commands,
including pattern detection, sandboxing recommendations, and safety checks.
"""

import re
import shlex
import subprocess
from typing import List, Dict, Set, Optional, Tuple, Any
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class ThreatLevel(str, Enum):
    """Threat levels for security assessment"""
    SAFE = "safe"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class CommandCategory(str, Enum):
    """Categories of commands for security analysis"""
    FILE_OPERATION = "file_operation"
    NETWORK = "network"
    SYSTEM = "system"
    PROCESS = "process"
    DISK = "disk"
    SECURITY = "security"
    DEVELOPMENT = "development"
    PACKAGE_MANAGEMENT = "package_management"


@dataclass
class SecurityAssessment:
    """Result of security assessment for a command"""
    threat_level: ThreatLevel
    categories: List[CommandCategory]
    risks: List[str]
    suggestions: List[str]
    blocked: bool = False
    reason: Optional[str] = None


class BashSecurityValidator:
    """
    Comprehensive security validator for bash commands.
    
    Provides multiple layers of security checking:
    1. Pattern-based detection of dangerous commands
    2. Argument analysis for risky operations
    3. Path validation for sensitive locations
    4. Network operation detection
    5. Privilege escalation detection
    """
    
    def __init__(self, strict_mode: bool = False):
        """
        Initialize security validator.
        
        Args:
            strict_mode: If True, applies stricter security rules
        """
        self.strict_mode = strict_mode
        self._init_security_patterns()
    
    def _init_security_patterns(self):
        """Initialize security pattern databases"""
        # Critical patterns that should always be blocked
        self.critical_patterns = {
            r'rm\s+-rf\s+/(?:\s|$)': 'Attempts to delete entire filesystem',
            r':\(\)\{.*\|.*&.*\}': 'Fork bomb pattern detected',
            r'dd\s+if=/dev/(zero|random)\s+of=/dev/sd': 'Direct disk destruction',
            r'mkfs\.': 'Filesystem formatting (destroys data)',
            r'fdisk.*(/dev/sd|/dev/nvme)': 'Disk partitioning (can destroy data)',
            r'>\s*/dev/sd[a-z]': 'Direct disk write operation',
            r'curl.*\|\s*bash': 'Piping remote content to bash',
            r'wget.*\|\s*bash': 'Piping remote content to bash',
            r'echo.*>\s*/etc/passwd': 'Modifying system user database',
            r'chmod\s+777\s+/': 'Setting dangerous permissions on root',
        }
        
        # High-risk patterns
        self.high_risk_patterns = {
            r'sudo\s+rm\s+-rf': 'Recursive deletion with sudo',
            r'chown\s+-R.*root': 'Changing ownership to root recursively',
            r'chmod\s+777': 'Setting dangerous permissions (world writable)',
            r'/etc/(passwd|shadow|group)': 'Accessing sensitive system files',
            r'iptables.*FLUSH': 'Flushing firewall rules',
            r'systemctl.*disable': 'Disabling system services',
            r'killall.*-9': 'Force killing all processes',
            r'nohup.*&.*rm': 'Background process with file deletion',
        }
        
        # Medium-risk patterns
        self.medium_risk_patterns = {
            r'sudo\s+': 'Privilege escalation detected',
            r'rm\s+-rf': 'Recursive deletion',
            r'mv.*\/bin\/': 'Moving files to system binary directory',
            r'cp.*\/bin\/': 'Copying files to system binary directory',
            r'nc\s+-l': 'Network listener (potential backdoor)',
            r'ssh.*-R': 'SSH reverse tunnel',
            r'crontab\s+-e': 'Editing scheduled tasks',
            r'/tmp/.*\|\s*bash': 'Executing temporary files',
        }
        
        # Commands that should use specialized tools instead
        self.discouraged_commands = {
            'find': 'Use Glob or codebase_search tool for file searching',
            'grep': 'Use Grep tool or ripgrep (rg) for text searching',
            'cat': 'Use Read tool for file reading',
            'head': 'Use Read tool with limit parameter',
            'tail': 'Use Read tool with offset parameter',
            'ls': 'Use LS tool for directory listing',
            'less': 'Use Read tool for file viewing',
            'more': 'Use Read tool for file viewing',
            'locate': 'Use Glob tool for file location',
            'which': 'Use type command or check PATH manually',
        }
        
        # Sensitive directories
        self.sensitive_paths = {
            '/etc': 'System configuration directory',
            '/var/log': 'System log directory',
            '/proc': 'Process information filesystem',
            '/sys': 'System information filesystem',
            '/dev': 'Device files directory',
            '/boot': 'Boot loader files',
            '/root': 'Root user home directory',
            '/usr/bin': 'System binaries directory',
            '/bin': 'Essential binaries directory',
            '/sbin': 'System administration binaries',
        }
        
        # Network-related commands
        self.network_commands = {
            'curl', 'wget', 'nc', 'netcat', 'ssh', 'scp', 'rsync',
            'ping', 'telnet', 'ftp', 'sftp', 'nmap', 'tcpdump'
        }
        
        # Package management commands
        self.package_commands = {
            'apt', 'apt-get', 'yum', 'dnf', 'pacman', 'zypper',
            'pip', 'npm', 'yarn', 'brew', 'snap', 'flatpak'
        }
    
    def validate_command(self, command: str) -> SecurityAssessment:
        """
        Perform comprehensive security validation of a command.
        
        Args:
            command: Command to validate
            
        Returns:
            SecurityAssessment with threat level and recommendations
        """
        risks = []
        suggestions = []
        categories = []
        threat_level = ThreatLevel.SAFE
        blocked = False
        reason = None
        
        # Check critical patterns first
        for pattern, description in self.critical_patterns.items():
            if re.search(pattern, command, re.IGNORECASE):
                return SecurityAssessment(
                    threat_level=ThreatLevel.CRITICAL,
                    categories=[CommandCategory.SYSTEM],
                    risks=[description],
                    suggestions=["Command blocked for security reasons"],
                    blocked=True,
                    reason=description
                )
        
        # Check high-risk patterns
        for pattern, description in self.high_risk_patterns.items():
            if re.search(pattern, command, re.IGNORECASE):
                risks.append(description)
                threat_level = ThreatLevel.HIGH
                if self.strict_mode:
                    blocked = True
                    reason = description
        
        # Check medium-risk patterns
        for pattern, description in self.medium_risk_patterns.items():
            if re.search(pattern, command, re.IGNORECASE):
                risks.append(description)
                if threat_level == ThreatLevel.SAFE:
                    threat_level = ThreatLevel.MEDIUM
        
        # Analyze command structure
        try:
            parts = shlex.split(command)
            if parts:
                base_command = parts[0]
                
                # Check discouraged commands
                if base_command in self.discouraged_commands:
                    suggestions.append(self.discouraged_commands[base_command])
                    categories.append(CommandCategory.DEVELOPMENT)
                    if threat_level == ThreatLevel.SAFE:
                        threat_level = ThreatLevel.LOW
                
                # Check network commands
                if base_command in self.network_commands:
                    categories.append(CommandCategory.NETWORK)
                    if 'curl' in command and '|' in command:
                        risks.append("Piping network content to shell")
                        threat_level = ThreatLevel.HIGH
                
                # Check package management
                if base_command in self.package_commands:
                    categories.append(CommandCategory.PACKAGE_MANAGEMENT)
                    if 'sudo' in command:
                        risks.append("Package management with elevated privileges")
                        threat_level = ThreatLevel.MEDIUM
                
                # Check for sensitive paths
                for path, description in self.sensitive_paths.items():
                    if path in command:
                        risks.append(f"Accessing {description}")
                        categories.append(CommandCategory.SYSTEM)
                        if threat_level == ThreatLevel.SAFE:
                            threat_level = ThreatLevel.LOW
        
        except ValueError:
            # Command parsing failed - potentially malformed
            risks.append("Command contains shell metacharacters or malformed syntax")
            threat_level = ThreatLevel.MEDIUM
        
        # Additional security checks
        security_checks = self._perform_additional_checks(command)
        risks.extend(security_checks['risks'])
        suggestions.extend(security_checks['suggestions'])
        categories.extend(security_checks['categories'])
        
        # Upgrade threat level if needed
        if security_checks['threat_level'].value > threat_level.value:
            threat_level = security_checks['threat_level']
        
        return SecurityAssessment(
            threat_level=threat_level,
            categories=list(set(categories)),
            risks=list(set(risks)),
            suggestions=list(set(suggestions)),
            blocked=blocked,
            reason=reason
        )
    
    def _perform_additional_checks(self, command: str) -> Dict[str, Any]:
        """Perform additional security checks"""
        risks = []
        suggestions = []
        categories = []
        threat_level = ThreatLevel.SAFE
        
        # Check for privilege escalation
        if re.search(r'\bsudo\b|\bsu\b', command):
            risks.append("Privilege escalation detected")
            categories.append(CommandCategory.SECURITY)
            threat_level = ThreatLevel.MEDIUM
        
        # Check for file operations
        if re.search(r'\b(rm|mv|cp|chmod|chown)\b', command):
            categories.append(CommandCategory.FILE_OPERATION)
            if '-rf' in command or '-R' in command:
                risks.append("Recursive file operation")
                threat_level = ThreatLevel.MEDIUM
        
        # Check for process operations
        if re.search(r'\b(kill|killall|pkill)\b', command):
            categories.append(CommandCategory.PROCESS)
            if '-9' in command:
                risks.append("Force killing processes")
                threat_level = ThreatLevel.LOW
        
        # Check for disk operations
        if re.search(r'\b(dd|mount|umount|fsck)\b', command):
            categories.append(CommandCategory.DISK)
            risks.append("Direct disk operation")
            threat_level = ThreatLevel.MEDIUM
        
        # Check for shell metacharacters that could be dangerous
        dangerous_chars = ['|', '&', ';', '>', '<', '`', '$()']
        found_chars = [char for char in dangerous_chars if char in command]
        if found_chars:
            if len(found_chars) > 2:
                risks.append("Complex shell command with multiple operators")
                threat_level = ThreatLevel.LOW
        
        # Check for potential code injection
        if re.search(r'\$\(.*\)', command) or '`' in command:
            risks.append("Command substitution detected")
            categories.append(CommandCategory.SECURITY)
            threat_level = ThreatLevel.LOW
        
        # Check for background processes
        if '&' in command and 'nohup' in command:
            risks.append("Background process creation")
            categories.append(CommandCategory.PROCESS)
            threat_level = ThreatLevel.LOW
        
        return {
            'risks': risks,
            'suggestions': suggestions,
            'categories': categories,
            'threat_level': threat_level
        }
    
    def suggest_safer_alternatives(self, command: str) -> List[str]:
        """
        Suggest safer alternatives for potentially dangerous commands.
        
        Args:
            command: Original command
            
        Returns:
            List of suggested safer alternatives
        """
        suggestions = []
        
        # Suggest safer file operations
        if 'rm -rf' in command:
            suggestions.append("Consider using 'rm -r' instead of 'rm -rf' for safer deletion")
            suggestions.append("Use absolute paths to avoid accidental deletion")
            suggestions.append("Test with 'ls' first to verify target directory")
        
        # Suggest safer network operations
        if re.search(r'curl.*\|\s*bash', command):
            suggestions.append("Download scripts first, then review before execution")
            suggestions.append("Use 'curl -o filename' then 'bash filename'")
        
        # Suggest safer privilege operations
        if 'sudo rm' in command:
            suggestions.append("Double-check paths before running sudo rm")
            suggestions.append("Consider using trash utilities instead of rm")
        
        # Suggest alternatives for discouraged commands
        parts = command.split()
        if parts and parts[0] in self.discouraged_commands:
            suggestions.append(self.discouraged_commands[parts[0]])
        
        return suggestions
    
    def check_path_safety(self, path: str) -> Tuple[bool, List[str]]:
        """
        Check if a path is safe to operate on.
        
        Args:
            path: File or directory path
            
        Returns:
            Tuple of (is_safe, warnings)
        """
        warnings = []
        is_safe = True
        
        # Check for sensitive system paths
        path_obj = Path(path).resolve()
        
        sensitive_roots = ['/etc', '/bin', '/sbin', '/usr/bin', '/usr/sbin', '/boot']
        for sensitive in sensitive_roots:
            if str(path_obj).startswith(sensitive):
                warnings.append(f"Path is in sensitive system directory: {sensitive}")
                is_safe = False
        
        # Check for root directory operations
        if str(path_obj) == '/':
            warnings.append("Operation on root directory - extremely dangerous")
            is_safe = False
        
        # Check for user directory operations
        if str(path_obj).startswith('/home') and '*' in path:
            warnings.append("Wildcard operation in user directories")
        
        # Check for hidden files
        if path_obj.name.startswith('.') and path_obj.name in ['.bashrc', '.profile', '.ssh']:
            warnings.append("Operation on important user configuration file")
        
        return is_safe, warnings
    
    def validate_git_operation(self, command: str) -> Dict[str, Any]:
        """
        Special validation for git operations.
        
        Args:
            command: Git command to validate
            
        Returns:
            Dictionary with validation results
        """
        issues = []
        suggestions = []
        
        # Check for potentially dangerous git operations
        if 'git push --force' in command:
            issues.append("Force push can overwrite remote history")
            suggestions.append("Use 'git push --force-with-lease' instead")
        
        if 'git reset --hard' in command:
            issues.append("Hard reset will discard all local changes")
            suggestions.append("Consider 'git stash' to save changes first")
        
        if 'git clean -fd' in command:
            issues.append("Git clean will permanently delete untracked files")
            suggestions.append("Use 'git clean -n' first to preview what will be deleted")
        
        # Check for interactive commands that won't work
        interactive_flags = ['-i', '--interactive']
        if any(flag in command for flag in interactive_flags):
            issues.append("Interactive git commands are not supported in non-interactive shells")
            suggestions.append("Use non-interactive alternatives or specific flags")
        
        return {
            'issues': issues,
            'suggestions': suggestions,
            'safe': len(issues) == 0
        }


def validate_bash_command(command: str, strict_mode: bool = False) -> SecurityAssessment:
    """
    Convenience function to validate a bash command.
    
    Args:
        command: Command to validate
        strict_mode: Whether to apply strict security rules
        
    Returns:
        SecurityAssessment with results
    """
    validator = BashSecurityValidator(strict_mode=strict_mode)
    return validator.validate_command(command)


def get_security_recommendations() -> Dict[str, List[str]]:
    """
    Get general security recommendations for bash usage.
    
    Returns:
        Dictionary of categorized security recommendations
    """
    return {
        "general": [
            "Always use absolute paths when possible",
            "Quote file paths that contain spaces",
            "Test commands in safe environments first",
            "Avoid piping remote content directly to bash",
            "Use specialized tools instead of generic commands when available"
        ],
        "file_operations": [
            "Use 'ls' to verify paths before destructive operations",
            "Prefer moving to trash over permanent deletion",
            "Set appropriate permissions (avoid 777)",
            "Backup important files before modifications"
        ],
        "privilege_operations": [
            "Minimize use of sudo - only when necessary",
            "Verify commands before running with elevated privileges",
            "Use principle of least privilege",
            "Consider using sudo with specific commands only"
        ],
        "network_operations": [
            "Verify URLs and sources before downloading",
            "Use HTTPS when possible",
            "Scan downloaded files for malware",
            "Avoid executing network content directly"
        ],
        "development": [
            "Use version control for code changes",
            "Test in isolated environments",
            "Document dangerous operations",
            "Use linters and security scanners"
        ]
    }
