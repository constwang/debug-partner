"""
测试生成器 - 基于LLM的智能测试用例生成
"""

import tempfile
import textwrap
from typing import Dict, Any, List, Optional
from pathlib import Path

from ..models.state import ProblemContext
from .llm_analyzer import LLMAnalyzer


class TestGenerator:
    """智能测试用例生成器 - 基于LLM生成测试"""
    
    def __init__(self, llm_provider: str = "mock", **llm_kwargs):
        self.llm_analyzer = LLMAnalyzer.create_analyzer(llm_provider, **llm_kwargs)
        
        # 保留一些基础模板作为回退
        self.fallback_templates = {
            "AttributeError": self._get_attribute_error_template(),
            "ImportError": self._get_import_error_template(),
            "KeyError": self._get_key_error_template(),
            "TypeError": self._get_type_error_template(),
            "ValueError": self._get_value_error_template(),
            "IndexError": self._get_index_error_template()
        }
    
    def generate_tests(self, problem_context: ProblemContext, 
                      analysis_results: Dict[str, Any]) -> List[Dict[str, Any]]:
        """基于问题上下文和分析结果生成测试用例 - 使用LLM智能生成"""
        print(f"🤖 使用LLM生成测试用例...")
        
        # 构造LLM分析的上下文
        context_info = self._build_context_info(problem_context, analysis_results)
        
        # 使用LLM生成测试用例
        llm_result = self.llm_analyzer.generate_tests(
            problem_context=context_info,
            code_context=self._extract_code_context(analysis_results)
        )
        
        # 如果LLM生成成功，处理并返回结果
        if "error" not in llm_result and "test_cases" in llm_result:
            print(f"✅ LLM生成了 {len(llm_result['test_cases'])} 个测试用例")
            return self._process_llm_test_cases(llm_result["test_cases"])
        
        # LLM生成失败，使用传统方法作为回退
        print(f"⚠️ LLM生成失败，使用传统测试生成方法")
        return self._generate_fallback_tests(problem_context, analysis_results)
    
    def _build_context_info(self, problem_context: ProblemContext, 
                           analysis_results: Dict[str, Any]) -> str:
        """构建LLM分析的上下文信息"""
        context_parts = []
        
        # 错误信息
        context_parts.append(f"错误信息: {problem_context.error_message}")
        
        # 堆栈跟踪
        if problem_context.stack_trace:
            context_parts.append(f"堆栈跟踪: {problem_context.stack_trace}")
        
        # 日志片段
        if problem_context.log_snippets:
            context_parts.append(f"相关日志: {'; '.join(problem_context.log_snippets[:3])}")
        
        # 可疑模块
        if problem_context.suspected_modules:
            context_parts.append(f"可疑模块: {', '.join(problem_context.suspected_modules)}")
        
        # 严重程度
        context_parts.append(f"严重程度: {problem_context.severity.value}")
        
        return "\n".join(context_parts)
    
    def _extract_code_context(self, analysis_results: Dict[str, Any]) -> str:
        """提取代码上下文信息"""
        context_parts = []
        
        for file_path, analysis in analysis_results.items():
            if isinstance(analysis, dict):
                # 文件信息
                context_parts.append(f"文件: {file_path}")
                
                # 函数信息
                if "functions" in analysis:
                    functions = analysis["functions"]
                    if functions:
                        func_names = [f["name"] for f in functions[:5]]  # 只取前5个
                        context_parts.append(f"函数: {', '.join(func_names)}")
                
                # 发现的问题
                if "issues_found" in analysis:
                    issues = analysis["issues_found"][:3]  # 只取前3个
                    if issues:
                        context_parts.append(f"发现问题: {'; '.join(issues)}")
        
        return "\n".join(context_parts)
    
    def _process_llm_test_cases(self, llm_test_cases: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """处理LLM生成的测试用例"""
        processed_cases = []
        
        for i, test_case in enumerate(llm_test_cases):
            processed_case = {
                "name": test_case.get("name", f"test_case_{i+1}"),
                "type": test_case.get("type", "generated"),
                "description": test_case.get("description", "LLM生成的测试用例"),
                "code": test_case.get("code", "# LLM生成的测试代码"),
                "expected_result": test_case.get("expected_result", "pass"),
                "priority": test_case.get("priority", 5),
                "llm_generated": True
            }
            
            # 添加目标函数和文件信息（如果有）
            if "target_function" in test_case:
                processed_case["target_function"] = test_case["target_function"]
            if "target_file" in test_case:
                processed_case["target_file"] = test_case["target_file"]
            
            processed_cases.append(processed_case)
        
        return processed_cases
    
    def _generate_fallback_tests(self, problem_context: ProblemContext, 
                               analysis_results: Dict[str, Any]) -> List[Dict[str, Any]]:
        """传统测试生成方法作为回退"""
        test_cases = []
        
        # 生成错误重现测试
        if problem_context.error_message:
            error_type = self._classify_error_type(problem_context.error_message)
            
            if error_type in self.fallback_templates:
                test_cases.append({
                    "name": "test_error_reproduction",
                    "type": "reproduction", 
                    "description": f"重现 {error_type} 错误",
                    "code": self.fallback_templates[error_type],
                    "expected_result": "error",
                    "priority": 10,
                    "fallback_generated": True
                })
        
        # 生成基础边界测试
        boundary_tests = self._generate_basic_boundary_tests(problem_context)
        test_cases.extend(boundary_tests)
        
        return test_cases
    
    def _generate_basic_boundary_tests(self, problem_context: ProblemContext) -> List[Dict[str, Any]]:
        """生成基础边界条件测试"""
        test_cases = []
        error_message = problem_context.error_message.lower()
        
        if "none" in error_message or "attributeerror" in error_message:
            test_cases.append({
                "name": "test_none_handling",
                "type": "boundary_test",
                "description": "测试None值处理",
                "code": self._get_none_handling_template(),
                "expected_result": "pass",
                "priority": 8,
                "fallback_generated": True
            })
        
        if "keyerror" in error_message:
            test_cases.append({
                "name": "test_key_safety",
                "type": "boundary_test",
                "description": "测试字典安全访问",
                "code": self._get_key_safety_template(),
                "expected_result": "pass", 
                "priority": 8,
                "fallback_generated": True
            })
        
        return test_cases
    
    def _classify_error_type(self, error_message: str) -> str:
        """分类错误类型"""
        error_message_lower = error_message.lower()
        
        if "attributeerror" in error_message_lower:
            return "AttributeError"
        elif "importerror" in error_message_lower or "modulenotfound" in error_message_lower:
            return "ImportError"
        elif "keyerror" in error_message_lower:
            return "KeyError"
        elif "typeerror" in error_message_lower:
            return "TypeError"
        elif "valueerror" in error_message_lower:
            return "ValueError"
        elif "indexerror" in error_message_lower:
            return "IndexError"
        else:
            return "GenericError"
    
    def _get_attribute_error_template(self) -> str:
        """AttributeError测试模板"""
        return textwrap.dedent("""
        import pytest
        
        def test_attribute_error_reproduction():
            \"\"\"重现AttributeError\"\"\"
            with pytest.raises(AttributeError):
                obj = None
                _ = obj.split(",")  # 对None调用方法
        """).strip()
    
    def _get_import_error_template(self) -> str:
        """ImportError测试模板"""
        return textwrap.dedent("""
        import pytest
        
        def test_import_error_reproduction():
            \"\"\"重现ImportError\"\"\"
            with pytest.raises((ImportError, ModuleNotFoundError)):
                import nonexistent_module
        """).strip()
    
    def _get_key_error_template(self) -> str:
        """KeyError测试模板"""
        return textwrap.dedent("""
        import pytest
        
        def test_key_error_reproduction():
            \"\"\"重现KeyError\"\"\"
            with pytest.raises(KeyError):
                data = {}
                _ = data['missing_key']
        """).strip()
    
    def _get_type_error_template(self) -> str:
        """TypeError测试模板"""
        return textwrap.dedent("""
        import pytest
        
        def test_type_error_reproduction():
            \"\"\"重现TypeError\"\"\"
            with pytest.raises(TypeError):
                result = "string" + 123  # 类型不匹配
        """).strip()
    
    def _get_value_error_template(self) -> str:
        """ValueError测试模板"""
        return textwrap.dedent("""
        import pytest
        
        def test_value_error_reproduction():
            \"\"\"重现ValueError\"\"\"
            with pytest.raises(ValueError):
                int("not_a_number")
        """).strip()
    
    def _get_index_error_template(self) -> str:
        """IndexError测试模板"""
        return textwrap.dedent("""
        import pytest
        
        def test_index_error_reproduction():
            \"\"\"重现IndexError\"\"\"
            with pytest.raises(IndexError):
                data = [1, 2, 3]
                _ = data[10]  # 索引越界
        """).strip()
    
    def _get_none_handling_template(self) -> str:
        """None值处理测试模板"""
        return textwrap.dedent("""
        def test_none_handling():
            \"\"\"测试None值的安全处理\"\"\"
            def safe_process(data):
                if data is None:
                    return None
                return data.split(",") if hasattr(data, 'split') else data
            
            # 测试None输入
            assert safe_process(None) is None
            
            # 测试正常输入
            assert safe_process("a,b,c") == ["a", "b", "c"]
        """).strip()
    
    def _get_key_safety_template(self) -> str:
        """字典安全访问测试模板"""
        return textwrap.dedent("""
        def test_key_safety():
            \"\"\"测试字典的安全访问\"\"\"
            data = {"key1": "value1"}
            
            # 安全访问存在的键
            assert data.get("key1") == "value1"
            
            # 安全访问不存在的键
            assert data.get("missing_key") is None
            assert data.get("missing_key", "default") == "default"
            
            # 检查键是否存在
            assert "key1" in data
            assert "missing_key" not in data
        """).strip()
    
    def save_test_to_file(self, test_case: Dict[str, Any], output_dir: str = None) -> str:
        """将测试用例保存到文件"""
        if output_dir is None:
            output_dir = tempfile.gettempdir()
        
        output_path = Path(output_dir) / f"{test_case['name']}.py"
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(test_case['code'])
        
        return str(output_path)