"""
Bash工具集 - 为LLM Agent提供命令行工具能力
"""

import subprocess
import os
import re
from typing import Any, Dict, Optional, List
from pathlib import Path

try:
    from langchain_core.tools import BaseTool
    from langchain_core.callbacks import CallbackManagerForToolRun
    LANGCHAIN_AVAILABLE = True
except ImportError:
    LANGCHAIN_AVAILABLE = False
    BaseTool = object
    CallbackManagerForToolRun = object


class BashTool(BaseTool):
    """基础 Bash 命令执行工具"""
    
    name: str = "bash_executor"
    description: str = """执行bash命令来查找和分析代码。
    使用格式: bash_executor(command="ls -la", require_confirmation=True)
    - command: 要执行的bash命令
    - require_confirmation: 是否需要人工确认（默认True）
    
    常用命令示例:
    - find . -name "*.py" -type f | head -10
    - grep -r "error_pattern" . --include="*.py"
    - ls -la src/
    - cat filename.py
    """
    
    def __init__(self, workspace_path: str, **kwargs):
        super().__init__(**kwargs)
        self._workspace_path = Path(workspace_path)
        
        # 危险命令列表 - 需要强制确认
        self._dangerous_commands = [
            'rm', 'rmdir', 'mv', 'cp', 'chmod', 'chown', 
            'sudo', 'su', 'kill', 'killall', 'reboot', 'shutdown',
            'dd', 'fdisk', 'mkfs', 'format'
        ]
        
        # 安全命令列表 - 可以自动执行
        self._safe_commands = [
            'ls', 'find', 'grep', 'cat', 'head', 'tail', 'wc',
            'pwd', 'which', 'echo', 'sort', 'uniq', 'awk', 'sed'
        ]
    
    def _run(
        self,
        command: str,
        require_confirmation: bool = True,
        run_manager: Optional[CallbackManagerForToolRun] = None,
    ) -> str:
        """执行bash命令"""
        
        # 安全检查
        if self._is_dangerous_command(command):
            return f"❌ 危险命令被拒绝: {command}\n请使用安全的查看命令，如 ls, find, grep, cat 等"
        
        # 人工确认逻辑
        if require_confirmation and not self._is_safe_command(command):
            print(f"\n🤖 Agent 想要执行命令:")
            print(f"📋 命令: {command}")
            print(f"📁 工作目录: {self._workspace_path}")
            
            confirm = input("🔍 是否允许执行？ [y/N]: ").lower().strip()
            if confirm not in ['y', 'yes']:
                return "❌ 用户拒绝执行命令"
        
        try:
            # 切换到工作目录
            old_cwd = os.getcwd()
            os.chdir(self._workspace_path)
            
            # 执行命令
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=30  # 30秒超时
            )
            
            # 恢复工作目录
            os.chdir(old_cwd)
            
            # 处理结果
            if result.returncode == 0:
                output = result.stdout.strip()
                return f"✅ 命令执行成功:\n{output}" if output else "✅ 命令执行成功（无输出）"
            else:
                error = result.stderr.strip()
                return f"❌ 命令执行失败 (退出码: {result.returncode}):\n{error}"
                
        except subprocess.TimeoutExpired:
            return "⏰ 命令执行超时（30秒）"
        except Exception as e:
            return f"💥 命令执行异常: {str(e)}"
        finally:
            # 确保恢复工作目录
            try:
                os.chdir(old_cwd)
            except:
                pass
    
    def _is_dangerous_command(self, command: str) -> bool:
        """检查是否为危险命令"""
        cmd_parts = command.strip().split()
        if not cmd_parts:
            return False
        
        base_cmd = cmd_parts[0]
        return any(dangerous in base_cmd for dangerous in self._dangerous_commands)
    
    def _is_safe_command(self, command: str) -> bool:
        """检查是否为安全命令"""
        cmd_parts = command.strip().split()
        if not cmd_parts:
            return False
        
        base_cmd = cmd_parts[0]
        return any(safe in base_cmd for safe in self._safe_commands)


class CodeSearchTool(BaseTool):
    """代码搜索工具 - 专门用于查找代码中的模式"""
    
    name: str = "code_search"
    description: str = """在代码库中搜索特定模式。
    使用格式: code_search(pattern="search_term", file_types=["py"], context_lines=3)
    - pattern: 搜索模式（支持正则表达式）
    - file_types: 文件类型列表，如 ["py", "js", "java"]
    - context_lines: 显示上下文行数（默认3行）
    """
    
    def __init__(self, workspace_path: str, **kwargs):
        super().__init__(**kwargs)
        self._workspace_path = Path(workspace_path)
    
    def _run(
        self,
        pattern: str,
        file_types: Optional[List[str]] = None,
        context_lines: int = 3,
        run_manager: Optional[CallbackManagerForToolRun] = None,
    ) -> str:
        """执行代码搜索"""
        
        if not pattern:
            return "❌ 搜索模式不能为空"
        
        try:
            # 构建grep命令
            cmd_parts = ["grep", "-rn"]
            
            # 添加上下文行数
            if context_lines > 0:
                cmd_parts.extend(["-A", str(context_lines), "-B", str(context_lines)])
            
            # 添加文件类型过滤
            if file_types:
                for ft in file_types:
                    cmd_parts.extend(["--include", f"*.{ft}"])
            
            # 添加搜索模式和目录
            cmd_parts.extend([pattern, str(self._workspace_path)])
            
            # 执行搜索
            result = subprocess.run(
                cmd_parts,
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode == 0:
                output = result.stdout.strip()
                lines = output.split('\n')
                
                # 限制输出行数以避免过长
                if len(lines) > 50:
                    limited_output = '\n'.join(lines[:50])
                    return f"🔍 找到匹配项（显示前50行）:\n{limited_output}\n\n... (还有更多结果，使用更具体的搜索模式)"
                else:
                    return f"🔍 找到匹配项:\n{output}"
            elif result.returncode == 1:
                return f"🔍 未找到匹配的内容: {pattern}"
            else:
                error = result.stderr.strip()
                return f"❌ 搜索失败: {error}"
                
        except subprocess.TimeoutExpired:
            return "⏰ 搜索超时（30秒）"
        except Exception as e:
            return f"💥 搜索异常: {str(e)}"


class FileAnalysisTool(BaseTool):
    """文件分析工具 - 分析特定文件的内容"""
    
    name: str = "file_analysis"
    description: str = """分析特定文件的内容。
    使用格式: file_analysis(file_path="src/app.py", start_line=1, end_line=50)
    - file_path: 文件路径（相对于工作空间）
    - start_line: 开始行号（可选）
    - end_line: 结束行号（可选）
    """
    
    def __init__(self, workspace_path: str, **kwargs):
        super().__init__(**kwargs)
        self._workspace_path = Path(workspace_path)
    
    def _run(
        self,
        file_path: str,
        start_line: Optional[int] = None,
        end_line: Optional[int] = None,
        run_manager: Optional[CallbackManagerForToolRun] = None,
    ) -> str:
        """分析文件内容"""
        
        try:
            full_path = self._workspace_path / file_path
            
            if not full_path.exists():
                return f"❌ 文件不存在: {file_path}"
            
            if not full_path.is_file():
                return f"❌ 不是一个文件: {file_path}"
            
            # 检查文件大小
            file_size = full_path.stat().st_size
            if file_size > 1024 * 1024:  # 1MB
                return f"❌ 文件过大 ({file_size} bytes)，请使用 head 或 tail 命令查看部分内容"
            
            # 读取文件内容
            with open(full_path, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()
            
            # 处理行号范围
            if start_line is not None or end_line is not None:
                start_idx = max(0, (start_line or 1) - 1)
                end_idx = min(len(lines), end_line or len(lines))
                lines = lines[start_idx:end_idx]
                range_info = f"行 {start_line or 1}-{end_idx}"
            else:
                range_info = f"完整文件 ({len(lines)} 行)"
            
            # 限制输出长度
            if len(lines) > 100:
                limited_lines = lines[:100]
                content = ''.join(f"{i+1:4d}: {line}" for i, line in enumerate(limited_lines))
                return f"📄 文件内容 {file_path} ({range_info}, 显示前100行):\n{content}\n... (文件内容过长，已截断)"
            else:
                content = ''.join(f"{i+1:4d}: {line}" for i, line in enumerate(lines))
                return f"📄 文件内容 {file_path} ({range_info}):\n{content}"
                
        except UnicodeDecodeError:
            return f"❌ 文件编码错误，无法读取: {file_path}"
        except Exception as e:
            return f"💥 文件分析异常: {str(e)}"


# 创建工具的便捷函数
def create_bash_tools(workspace_path: str) -> List[BaseTool]:
    """创建所有bash相关工具"""
    if not LANGCHAIN_AVAILABLE:
        print("⚠️ LangChain不可用，无法创建工具")
        return []
    
    return [
        BashTool(workspace_path=workspace_path),
        CodeSearchTool(workspace_path=workspace_path),
        # FileAnalysisTool(workspace_path=workspace_path)
    ]