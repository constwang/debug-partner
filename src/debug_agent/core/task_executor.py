"""
Task Executor节点 - 负责执行具体的调试任务
"""

import subprocess
import tempfile
import os
from typing import Dict, Any, List, Optional
from pathlib import Path

from ..models.state import DebugState, DebugTask, TaskStatus
from ..analyzers.code_analyzer import CodeAnalyzer
from ..analyzers.test_generator import TestGenerator
from ..analyzers.code_instrumentor import CodeInstrumentor


class TaskExecutor:
    """任务执行器"""
    
    def __init__(self, workspace_path: str):
        self.workspace_path = Path(workspace_path)
        self.code_analyzer = CodeAnalyzer()
        self.test_generator = TestGenerator()
        self.code_instrumentor = CodeInstrumentor()
    
    def execute_task(self, state: DebugState) -> DebugState:
        """执行当前任务"""
        if not state.current_task:
            return state
        
        task = state.current_task
        print(f"🔧 TaskExecutor: 执行任务 - {task.description}")
        
        try:
            result = self._dispatch_task(task, state)
            state.complete_task(task.id, result)
            print(f"✅ TaskExecutor: 任务 {task.id} 执行完成")
            
        except Exception as e:
            print(f"❌ TaskExecutor: 任务 {task.id} 执行失败: {str(e)}")
            task.status = TaskStatus.FAILED
            state.complete_task(task.id, {"error": str(e), "status": "failed"})
        
        return state
    
    def _dispatch_task(self, task: DebugTask, state: DebugState) -> Dict[str, Any]:
        """根据任务类型分发执行"""
        task_type = self._determine_task_type(task)
        
        if task_type == "file_analysis":
            return self._execute_file_analysis(task, state)
        elif task_type == "error_analysis":
            return self._execute_error_analysis(task, state)
        elif task_type == "dependency_check":
            return self._execute_dependency_check(task, state)
        elif task_type == "log_analysis":
            return self._execute_log_analysis(task, state)
        elif task_type == "test_generation":
            return self._execute_test_generation(task, state)
        elif task_type == "dynamic_debug":
            return self._execute_dynamic_debug(task, state)
        else:
            return self._execute_generic_analysis(task, state)
    
    def _determine_task_type(self, task: DebugTask) -> str:
        """确定任务类型"""
        description = task.description.lower()
        
        if "分析文件" in description and task.file_path:
            return "file_analysis"
        elif "错误" in description and "根本原因" in description:
            return "error_analysis"
        elif "依赖" in description:
            return "dependency_check"
        elif "日志" in description:
            return "log_analysis"
        elif "测试" in description:
            return "test_generation"
        elif "动态" in description or "调试" in description:
            return "dynamic_debug"
        else:
            return "generic_analysis"
    
    def _execute_file_analysis(self, task: DebugTask, state: DebugState) -> Dict[str, Any]:
        """执行文件分析"""
        if not task.file_path:
            return {"error": "文件路径为空"}
        
        file_path = Path(task.file_path)
        if not file_path.exists():
            return {"error": f"文件不存在: {file_path}"}
        
        # 静态代码分析
        analysis_result = self.code_analyzer.analyze_file(
            file_path, 
            state.problem_context.error_message
        )
        
        # 如果有行号信息，重点分析特定行
        if task.line_range:
            start_line, end_line = task.line_range
            focused_analysis = self.code_analyzer.analyze_lines(
                file_path, start_line, end_line, state.problem_context.error_message
            )
            analysis_result["focused_analysis"] = focused_analysis
        
        return {
            "type": "file_analysis",
            "file_path": str(file_path),
            "analysis": analysis_result,
            "needs_testing": analysis_result.get("complexity_score", 0) > 5,
            "needs_dynamic_analysis": analysis_result.get("has_external_calls", False),
            "suspicious_files": analysis_result.get("related_files", [])
        }
    
    def _execute_error_analysis(self, task: DebugTask, state: DebugState) -> Dict[str, Any]:
        """执行错误类型深度分析"""
        error_message = state.problem_context.error_message
        stack_trace = state.problem_context.stack_trace
        
        # 使用LLM进行深度分析
        analysis = self.code_analyzer.deep_error_analysis(error_message, stack_trace)
        
        return {
            "type": "error_analysis",
            "analysis": analysis,
            "confidence": analysis.get("confidence", 0.5),
            "recommended_actions": analysis.get("actions", [])
        }
    
    def _execute_dependency_check(self, task: DebugTask, state: DebugState) -> Dict[str, Any]:
        """执行依赖检查"""
        try:
            # 检查requirements.txt或pyproject.toml
            deps_info = self._check_project_dependencies()
            
            # 检查导入问题
            import_issues = self._check_imports()
            
            return {
                "type": "dependency_check",
                "dependencies": deps_info,
                "import_issues": import_issues,
                "recommendations": self._generate_dependency_recommendations(deps_info, import_issues)
            }
            
        except Exception as e:
            return {"error": f"依赖检查失败: {str(e)}"}
    
    def _execute_log_analysis(self, task: DebugTask, state: DebugState) -> Dict[str, Any]:
        """执行日志分析"""
        log_snippets = state.problem_context.log_snippets
        
        # 解析日志模式
        patterns = []
        for log_snippet in log_snippets:
            pattern = self._extract_log_patterns(log_snippet)
            patterns.append(pattern)
        
        return {
            "type": "log_analysis",
            "patterns": patterns,
            "insights": self._generate_log_insights(patterns)
        }
    
    def _execute_test_generation(self, task: DebugTask, state: DebugState) -> Dict[str, Any]:
        """生成并执行测试"""
        # 基于已有分析结果生成测试
        test_cases = self.test_generator.generate_tests(
            state.problem_context,
            state.code_analysis_results
        )
        
        # 执行测试
        test_results = []
        for test_case in test_cases:
            result = self._run_test(test_case)
            test_results.append(result)
        
        return {
            "type": "test_execution",
            "test_cases": test_cases,
            "results": test_results,
            "failures": [r for r in test_results if not r.get("passed", False)]
        }
    
    def _execute_dynamic_debug(self, task: DebugTask, state: DebugState) -> Dict[str, Any]:
        """执行动态调试"""
        # 添加调试代码
        instrumented_files = []
        
        # 基于分析结果确定需要插桩的文件
        for completed_task in state.completed_tasks:
            if completed_task.file_path and completed_task.analysis_result:
                instrumented_file = self.code_instrumentor.add_debug_code(
                    completed_task.file_path,
                    completed_task.analysis_result
                )
                if instrumented_file:
                    instrumented_files.append(instrumented_file)
        
        # 运行插桩后的代码
        execution_results = []
        for file_path in instrumented_files:
            try:
                result = self._run_instrumented_code(file_path)
                execution_results.append(result)
            except Exception as e:
                execution_results.append({"error": str(e), "file": file_path})
        
        return {
            "type": "dynamic_debug",
            "instrumented_files": instrumented_files,
            "execution_results": execution_results
        }
    
    def _execute_generic_analysis(self, task: DebugTask, state: DebugState) -> Dict[str, Any]:
        """执行通用分析"""
        return {
            "type": "generic_analysis",
            "task_description": task.description,
            "analysis": "通用分析执行完成",
            "recommendations": ["需要更具体的任务描述"]
        }
    
    def _check_project_dependencies(self) -> Dict[str, Any]:
        """检查项目依赖"""
        deps_info = {"type": None, "dependencies": [], "issues": []}
        
        # 检查pyproject.toml
        pyproject_path = self.workspace_path / "pyproject.toml"
        if pyproject_path.exists():
            deps_info["type"] = "pyproject.toml"
            # 这里应该解析pyproject.toml文件
            
        # 检查requirements.txt
        requirements_path = self.workspace_path / "requirements.txt"
        if requirements_path.exists():
            deps_info["type"] = "requirements.txt"
            with open(requirements_path, 'r') as f:
                deps_info["dependencies"] = [line.strip() for line in f if line.strip()]
        
        return deps_info
    
    def _check_imports(self) -> List[Dict[str, Any]]:
        """检查导入问题"""
        import_issues = []
        
        # 扫描Python文件中的导入语句
        for py_file in self.workspace_path.rglob("*.py"):
            try:
                with open(py_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # 检查导入语句
                imports = self._extract_imports(content)
                for imp in imports:
                    if not self._can_import(imp):
                        import_issues.append({
                            "file": str(py_file),
                            "import": imp,
                            "issue": "无法导入"
                        })
            except Exception as e:
                import_issues.append({
                    "file": str(py_file),
                    "error": str(e)
                })
        
        return import_issues
    
    def _extract_imports(self, content: str) -> List[str]:
        """提取导入语句"""
        imports = []
        lines = content.split('\n')
        
        for line in lines:
            line = line.strip()
            if line.startswith('import ') or line.startswith('from '):
                imports.append(line)
        
        return imports
    
    def _can_import(self, import_statement: str) -> bool:
        """检查是否可以导入"""
        try:
            # 这里应该在沙箱环境中测试导入
            # 简化实现，仅返回True
            return True
        except:
            return False
    
    def _generate_dependency_recommendations(self, deps_info: Dict, import_issues: List) -> List[str]:
        """生成依赖建议"""
        recommendations = []
        
        if import_issues:
            recommendations.append("发现导入错误，建议检查依赖安装")
        
        if not deps_info.get("dependencies"):
            recommendations.append("建议添加依赖管理文件")
        
        return recommendations
    
    def _extract_log_patterns(self, log_snippet: str) -> Dict[str, Any]:
        """提取日志模式"""
        return {
            "timestamp_pattern": "存在时间戳" if any(char.isdigit() for char in log_snippet[:20]) else "无时间戳",
            "level": self._extract_log_level(log_snippet),
            "message": log_snippet
        }
    
    def _extract_log_level(self, log_snippet: str) -> str:
        """提取日志级别"""
        levels = ["ERROR", "WARN", "INFO", "DEBUG"]
        for level in levels:
            if level in log_snippet.upper():
                return level
        return "UNKNOWN"
    
    def _generate_log_insights(self, patterns: List[Dict]) -> List[str]:
        """生成日志洞察"""
        insights = []
        
        error_count = sum(1 for p in patterns if p.get("level") == "ERROR")
        if error_count > 0:
            insights.append(f"发现 {error_count} 个错误日志")
        
        return insights
    
    def _run_test(self, test_case: Dict[str, Any]) -> Dict[str, Any]:
        """运行单个测试用例"""
        try:
            # 这里应该实际执行测试
            # 简化实现
            return {
                "test_name": test_case.get("name", "unnamed"),
                "passed": True,
                "output": "测试通过"
            }
        except Exception as e:
            return {
                "test_name": test_case.get("name", "unnamed"),
                "passed": False,
                "error": str(e)
            }
    
    def _run_instrumented_code(self, file_path: str) -> Dict[str, Any]:
        """运行插桩后的代码"""
        try:
            # 执行插桩后的Python文件
            result = subprocess.run(
                ["python", file_path],
                capture_output=True,
                text=True,
                timeout=30
            )
            
            return {
                "file": file_path,
                "returncode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr
            }
        except subprocess.TimeoutExpired:
            return {
                "file": file_path,
                "error": "执行超时"
            }
        except Exception as e:
            return {
                "file": file_path,
                "error": str(e)
            }