"""
LLM分析器基类 - 提供大模型分析接口，支持多种编程语言
"""

import json
import re
from typing import Dict, Any, List, Optional, Union
from abc import ABC, abstractmethod

try:
    from langchain_openai import ChatOpenAI
    from langchain_anthropic import ChatAnthropic
    from langchain_core.messages import HumanMessage, SystemMessage
    from langchain_core.language_models import BaseChatModel
    LANGCHAIN_AVAILABLE = True
except ImportError:
    LANGCHAIN_AVAILABLE = False
    BaseChatModel = None


class LLMInterface(ABC):
    """LLM接口抽象类"""
    
    @abstractmethod
    def analyze(self, prompt: str, system_prompt: str = "", language: str = "python") -> str:
        """分析文本并返回结果"""
        pass


class MockLLMInterface(LLMInterface):
    """模拟LLM接口 - 用于开发和测试，支持多种编程语言"""
    
    def analyze(self, prompt: str, system_prompt: str = "", language: str = "python") -> str:
        """模拟LLM分析"""
        # 基于编程语言生成不同的模拟结果
        language_lower = language.lower()
        
        if "AttributeError" in prompt or "NullPointerException" in prompt:
            return self._generate_null_error_response(language_lower)
        
        elif "ImportError" in prompt or "ModuleNotFoundError" in prompt or "import" in prompt.lower():
            return self._generate_import_error_response(language_lower)
        
        elif "KeyError" in prompt or "undefined" in prompt.lower():
            return self._generate_key_error_response(language_lower)
        
        elif "分析代码" in prompt or "code analysis" in prompt or "analyze" in prompt.lower():
            return self._generate_code_analysis_response(language_lower)
        
        elif "生成测试" in prompt or "generate test" in prompt or "test" in prompt.lower():
            return self._generate_test_response(language_lower)
        
        else:
            return json.dumps({
                "analysis": f"需要更多 {language} 代码上下文信息进行分析",
                "confidence": 0.3,
                "language": language,
                "suggestions": [f"提供更详细的 {language} 错误信息和代码上下文"]
            })
    
    def _generate_null_error_response(self, language: str) -> str:
        """生成空值错误响应"""
        if language == "python":
            return json.dumps({
                "error_type": "AttributeError",
                "root_cause": "对象为None或缺少指定属性",
                "confidence": 0.85,
                "language": "python",
                "suggestions": [
                    "检查对象是否为None",
                    "使用 hasattr() 验证属性存在",
                    "添加 try-except 异常处理",
                    "使用类型注解提高代码安全性"
                ],
                "code_locations": [],
                "related_patterns": ["null_check", "type_validation"]
            })
        elif language in ["java", "kotlin"]:
            return json.dumps({
                "error_type": "NullPointerException",
                "root_cause": "尝试在空引用上调用方法或访问字段",
                "confidence": 0.9,
                "language": language,
                "suggestions": [
                    "添加空值检查 (if obj != null)",
                    "使用 Optional 类型",
                    "启用空安全编译检查",
                    "使用 @Nullable/@NonNull 注解"
                ],
                "code_locations": [],
                "related_patterns": ["null_safety", "optional_pattern"]
            })
        elif language == "javascript":
            return json.dumps({
                "error_type": "TypeError",
                "root_cause": "尝试访问 null 或 undefined 的属性",
                "confidence": 0.8,
                "language": "javascript",
                "suggestions": [
                    "使用可选链操作符 (?.)",
                    "添加类型检查 (typeof obj !== 'undefined')",
                    "使用 nullish coalescing (??)",
                    "启用 TypeScript 严格模式"
                ],
                "code_locations": [],
                "related_patterns": ["null_safety", "optional_chaining"]
            })
        else:
            return json.dumps({
                "error_type": "NullReference",
                "root_cause": f"{language} 空引用错误",
                "confidence": 0.7,
                "language": language,
                "suggestions": [
                    f"检查 {language} 特定的空值处理方式",
                    "添加适当的空值检查",
                    "使用语言特定的安全访问模式"
                ]
            })
    
    def _generate_import_error_response(self, language: str) -> str:
        """生成导入错误响应"""
        if language == "python":
            return json.dumps({
                "error_type": "ImportError",
                "root_cause": "缺少必要的Python模块或包",
                "confidence": 0.9,
                "language": "python",
                "suggestions": [
                    "使用 pip install 安装缺失包",
                    "检查虚拟环境配置",
                    "验证 PYTHONPATH 设置",
                    "检查包名拼写是否正确"
                ]
            })
        elif language in ["java", "kotlin"]:
            return json.dumps({
                "error_type": "ClassNotFoundException",
                "root_cause": "找不到指定的类或包",
                "confidence": 0.9,
                "language": language,
                "suggestions": [
                    "检查 classpath 配置",
                    "确认依赖已添加到构建文件",
                    "验证包名和导入路径",
                    "检查 Maven/Gradle 依赖"
                ]
            })
        elif language == "javascript":
            return json.dumps({
                "error_type": "ModuleNotFound",
                "root_cause": "无法找到指定的模块",
                "confidence": 0.85,
                "language": "javascript",
                "suggestions": [
                    "使用 npm install 安装依赖",
                    "检查 package.json 配置",
                    "验证模块路径是否正确",
                    "检查 Node.js 版本兼容性"
                ]
            })
        else:
            return json.dumps({
                "error_type": "ImportError",
                "root_cause": f"{language} 模块导入错误",
                "confidence": 0.7,
                "language": language,
                "suggestions": [
                    f"检查 {language} 特定的包管理器",
                    "验证依赖配置文件",
                    "确认模块路径正确"
                ]
            })
    
    def _generate_key_error_response(self, language: str) -> str:
        """生成键错误响应"""
        if language == "python":
            return json.dumps({
                "error_type": "KeyError",
                "root_cause": "访问不存在的字典键",
                "confidence": 0.8,
                "language": "python",
                "suggestions": [
                    "使用 dict.get() 方法",
                    "添加 'key in dict' 检查",
                    "使用 defaultdict",
                    "添加 try-except 处理"
                ]
            })
        elif language == "javascript":
            return json.dumps({
                "error_type": "ReferenceError",
                "root_cause": "访问未定义的变量或属性",
                "confidence": 0.8,
                "language": "javascript",
                "suggestions": [
                    "使用 'prop' in obj 检查",
                    "使用 obj.hasOwnProperty('prop')",
                    "使用可选链 obj?.prop",
                    "添加类型检查"
                ]
            })
        else:
            return json.dumps({
                "error_type": "KeyError",
                "root_cause": f"{language} 键值访问错误",
                "confidence": 0.7,
                "language": language,
                "suggestions": [
                    f"使用 {language} 安全的键值访问方式",
                    "添加键存在性检查"
                ]
            })
    
    def _generate_code_analysis_response(self, language: str) -> str:
        """生成代码分析响应"""
        return json.dumps({
            "file_analysis": {
                "complexity_score": 3,
                "language": language,
                "issues_found": [
                    f"潜在的 {language} 空值访问风险",
                    f"缺少 {language} 异常处理",
                    f"{language} 代码结构可以优化"
                ],
                "suggestions": [
                    f"添加 {language} 特定的空值检查",
                    f"完善 {language} 异常处理机制",
                    f"使用 {language} 最佳实践",
                    "增加代码注释和文档"
                ],
                "has_external_calls": True,
                "risk_level": "medium"
            }
        })
    
    def _generate_test_response(self, language: str) -> str:
        """生成测试响应"""
        return json.dumps({
            "test_cases": [
                {
                    "name": f"test_{language}_error_reproduction",
                    "type": "reproduction", 
                    "description": f"重现 {language} 错误",
                    "priority": 10,
                    "language": language,
                    "code": self._generate_mock_test_code("reproduction", language)
                },
                {
                    "name": f"test_{language}_edge_cases",
                    "type": "edge_case",
                    "description": f"测试 {language} 边界条件",
                    "priority": 8,
                    "language": language,
                    "code": self._generate_mock_test_code("edge_case", language)
                }
            ]
        })
    
    def _generate_mock_test_code(self, test_type: str, language: str = "python") -> str:
        """生成模拟测试代码"""
        if language == "python":
            if test_type == "reproduction":
                return '''
import pytest

def test_error_reproduction():
    """重现原始错误"""
    with pytest.raises(AttributeError):
        obj = None
        result = obj.split(",")  # 这会引发AttributeError
'''
            elif test_type == "edge_case":
                return '''
def test_edge_cases():
    """测试边界条件"""
    # 测试None输入
    assert handle_data(None) is None
    
    # 测试空字符串
    assert handle_data("") == []
    
    # 测试正常情况
    assert handle_data("a,b,c") == ["a", "b", "c"]
'''
        elif language == "java":
            if test_type == "reproduction":
                return '''
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

@Test
void testErrorReproduction() {
    // 重现原始错误
    assertThrows(NullPointerException.class, () -> {
        String obj = null;
        obj.split(","); // 这会引发NullPointerException
    });
}
'''
            elif test_type == "edge_case":
                return '''
@Test
void testEdgeCases() {
    // 测试null输入
    assertNull(handleData(null));
    
    // 测试空字符串
    assertEquals(0, handleData("").length);
    
    // 测试正常情况
    assertArrayEquals(new String[]{"a", "b", "c"}, handleData("a,b,c"));
}
'''
        elif language == "javascript":
            if test_type == "reproduction":
                return '''
describe('Error Reproduction', () => {
    test('should reproduce original error', () => {
        expect(() => {
            const obj = null;
            obj.split(","); // 这会引发TypeError
        }).toThrow(TypeError);
    });
});
'''
            elif test_type == "edge_case":
                return '''
describe('Edge Cases', () => {
    test('should handle edge cases', () => {
        // 测试null/undefined输入
        expect(handleData(null)).toBeNull();
        expect(handleData(undefined)).toBeUndefined();
        
        // 测试空字符串
        expect(handleData("")).toEqual([]);
        
        // 测试正常情况
        expect(handleData("a,b,c")).toEqual(["a", "b", "c"]);
    });
});
'''
        
        return f"# {language} 测试代码占位符"


class LangChainInterface(LLMInterface):
    """LangChain统一接口实现"""
    
    def __init__(self, chat_model: BaseChatModel):
        self.chat_model = chat_model
    
    def analyze(self, prompt: str, system_prompt: str = "", language: str = "python") -> str:
        """使用LangChain ChatModel进行分析"""
        if not LANGCHAIN_AVAILABLE:
            print("⚠️ LangChain不可用，回退到Mock模式")
            mock_interface = MockLLMInterface()
            return mock_interface.analyze(prompt, system_prompt, language)
        
        try:
            messages = []
            if system_prompt:
                messages.append(SystemMessage(content=system_prompt))
            messages.append(HumanMessage(content=prompt))
            
            response = self.chat_model.invoke(messages)
            return response.content
            
        except Exception as e:
            print(f"⚠️ LangChain调用失败: {str(e)}，回退到Mock模式")
            mock_interface = MockLLMInterface()
            return mock_interface.analyze(prompt, system_prompt, language)


class LLMAnalyzer:
    """LLM分析器 - 统一的LLM调用接口，支持多种编程语言"""
    
    def __init__(self, llm_interface: Optional[LLMInterface] = None):
        self.llm_interface = llm_interface or MockLLMInterface()
        
        # 支持的编程语言映射
        self.language_patterns = {
            'python': ['.py', 'python', 'py'],
            'java': ['.java', 'java'],
            'javascript': ['.js', '.ts', '.jsx', '.tsx', 'javascript', 'typescript', 'js', 'ts'],
            'go': ['.go', 'golang', 'go'],
            'rust': ['.rs', 'rust'],
            'cpp': ['.cpp', '.cc', '.cxx', '.c++', 'c++', 'cpp'],
            'c': ['.c', 'c'],
            'csharp': ['.cs', 'c#', 'csharp'],
            'kotlin': ['.kt', 'kotlin'],
            'swift': ['.swift', 'swift'],
            'php': ['.php', 'php'],
            'ruby': ['.rb', 'ruby'],
            'scala': ['.scala', 'scala'],
            'dart': ['.dart', 'dart'],
            'shell': ['.sh', '.bash', 'bash', 'shell'],
        }
    
    def detect_language(self, file_path: str = "", code_content: str = "", 
                       explicit_language: str = "") -> str:
        """检测编程语言"""
        # 如果明确指定了语言
        if explicit_language:
            return explicit_language.lower()
        
        # 从文件路径检测
        if file_path:
            file_lower = file_path.lower()
            for lang, patterns in self.language_patterns.items():
                for pattern in patterns:
                    if file_lower.endswith(pattern):
                        return lang
        
        # 从代码内容检测
        if code_content:
            return self._detect_language_from_content(code_content)
        
        # 默认返回Python
        return "python"
    
    def _detect_language_from_content(self, code_content: str) -> str:
        """从代码内容检测编程语言"""
        content_lower = code_content.lower()
        
        # 特征词检测
        language_keywords = {
            'python': ['def ', 'import ', 'from ', 'if __name__', 'print('],
            'java': ['public class', 'public static', 'import java', 'System.out'],
            'javascript': ['function ', 'const ', 'let ', 'var ', '=>', 'console.log'],
            'go': ['package ', 'func ', 'import ', 'fmt.Print'],
            'rust': ['fn ', 'let ', 'use ', 'println!'],
            'cpp': ['#include', 'std::', 'cout', 'int main'],
            'c': ['#include', 'printf', 'int main', 'stdio.h'],
            'csharp': ['using System', 'public class', 'Console.Write'],
            'kotlin': ['fun ', 'val ', 'var ', 'println'],
            'swift': ['func ', 'let ', 'var ', 'print('],
            'php': ['<?php', 'echo ', '$'],
            'ruby': ['def ', 'puts ', 'require '],
            'shell': ['#!/bin/bash', 'echo ', 'export ']
        }
        
        scores = {}
        for lang, keywords in language_keywords.items():
            score = sum(1 for keyword in keywords if keyword in content_lower)
            if score > 0:
                scores[lang] = score
        
        if scores:
            return max(scores, key=scores.get)
        
        return "python"
    
    def analyze_error(self, error_message: str, stack_trace: str = "", 
                     code_context: str = "", file_path: str = "", 
                     language: str = "") -> Dict[str, Any]:
        """分析错误信息"""
        # 检测编程语言
        detected_language = self.detect_language(file_path, code_context, language)
        
        prompt = f"""
请分析以下 {detected_language.upper()} 代码的错误信息，并提供详细的分析结果：

编程语言: {detected_language}
错误信息: {error_message}

堆栈跟踪:
{stack_trace}

代码上下文:
{code_context}

文件路径: {file_path}

请以JSON格式返回分析结果，包含：
- error_type: 错误类型
- root_cause: 根本原因分析
- confidence: 置信度(0-1)
- language: 编程语言
- suggestions: 针对{detected_language}的建议解决方案列表
- code_locations: 可能的问题代码位置
- related_patterns: 相关的错误模式
- fix_examples: 修复示例代码(如果适用)
"""
        
        system_prompt = f"""你是一个专业的多语言代码调试专家，精通 {detected_language.upper()} 开发。
请基于提供的错误信息进行深度分析，识别根本原因，并提供针对 {detected_language} 的实用解决建议。
考虑该语言的特性、最佳实践和常见陷阱。返回结构化的JSON格式结果。"""
        
        result = self.llm_interface.analyze(prompt, system_prompt, detected_language)
        
        try:
            parsed_result = json.loads(result)
            parsed_result["language"] = detected_language  # 确保包含语言信息
            return parsed_result
        except json.JSONDecodeError:
            return {
                "error": "LLM返回结果解析失败",
                "raw_result": result,
                "confidence": 0.1,
                "language": detected_language
            }
    
    def analyze_code(self, code_content: str, file_path: str = "", 
                    error_context: str = "", language: str = "") -> Dict[str, Any]:
        """分析代码内容"""
        # 检测编程语言
        detected_language = self.detect_language(file_path, code_content, language)
        
        prompt = f"""
请分析以下 {detected_language.upper()} 代码，识别潜在问题和改进建议：

编程语言: {detected_language}
文件路径: {file_path}

代码内容:
```{detected_language}
{code_content}
```

错误上下文: {error_context}

请以JSON格式返回分析结果，包含：
- file_analysis: 文件分析结果
  - language: 编程语言
  - complexity_score: 复杂度评分(1-10)
  - issues_found: 发现的问题列表
  - suggestions: 针对{detected_language}的改进建议列表
  - has_external_calls: 是否有外部调用
  - risk_level: 风险级别(low/medium/high)
  - code_smells: 代码异味检测
- functions: 函数/方法分析
- imports: 导入/依赖分析
- variables: 变量使用分析
- security_issues: 安全问题(如果有)
- performance_hints: 性能优化建议
"""
        
        system_prompt = f"""你是一个专业的 {detected_language.upper()} 代码审查专家。
请对代码进行深度静态分析，识别:
1. 潜在的bug和逻辑错误
2. 性能问题和优化机会
3. 安全风险和漏洞
4. 代码质量和可维护性问题
5. 语言特定的最佳实践违反

考虑 {detected_language} 的语言特性、常见陷阱、和社区最佳实践。
返回结构化的JSON格式结果。"""
        
        result = self.llm_interface.analyze(prompt, system_prompt, detected_language)
        
        try:
            parsed_result = json.loads(result)
            # 确保包含语言信息
            if "file_analysis" in parsed_result:
                parsed_result["file_analysis"]["language"] = detected_language
            return parsed_result
        except json.JSONDecodeError:
            return {
                "error": "LLM返回结果解析失败", 
                "raw_result": result,
                "file_analysis": {
                    "language": detected_language,
                    "complexity_score": 0,
                    "issues_found": [],
                    "suggestions": [],
                    "has_external_calls": False,
                    "risk_level": "unknown"
                }
            }
    
    def generate_tests(self, problem_context: str, code_context: str = "", 
                      file_path: str = "", language: str = "") -> Dict[str, Any]:
        """生成测试用例"""
        # 检测编程语言
        detected_language = self.detect_language(file_path, code_context, language)
        
        # 获取语言特定的测试框架信息
        test_framework = self._get_test_framework(detected_language)
        
        prompt = f"""
基于以下问题上下文和 {detected_language.upper()} 代码，生成相应的测试用例：

编程语言: {detected_language}
测试框架: {test_framework}
文件路径: {file_path}

问题上下文:
{problem_context}

代码上下文:
{code_context}

请生成以下类型的测试用例：
1. 错误重现测试 - 重现原始问题
2. 边界条件测试 - 测试边界值和特殊情况
3. 正常流程测试 - 验证正常功能
4. 异常处理测试 - 验证错误处理逻辑

请以JSON格式返回，包含：
- test_cases: 测试用例列表
  - name: 测试名称
  - type: 测试类型(reproduction/edge_case/normal/exception)
  - description: 测试描述
  - priority: 优先级(1-10)
  - language: 编程语言
  - framework: 测试框架
  - code: 完整的{test_framework}测试代码
  - setup_requirements: 测试前置条件(如果需要)
"""
        
        system_prompt = f"""你是一个专业的 {detected_language.upper()} 测试工程师，精通 {test_framework} 测试框架。
请根据错误信息和代码上下文，生成全面的测试用例来：
1. 重现和验证问题
2. 确保修复的正确性
3. 防止回归问题
4. 覆盖边界条件和异常情况

生成的测试代码应该：
- 符合 {detected_language} 语言规范
- 使用 {test_framework} 框架的最佳实践
- 可以直接运行
- 包含清晰的测试意图说明

返回结构化的JSON格式结果。"""
        
        result = self.llm_interface.analyze(prompt, system_prompt, detected_language)
        
        try:
            parsed_result = json.loads(result)
            # 确保所有测试用例包含语言信息
            if "test_cases" in parsed_result:
                for test_case in parsed_result["test_cases"]:
                    test_case["language"] = detected_language
                    test_case["framework"] = test_framework
            return parsed_result
        except json.JSONDecodeError:
            return {
                "error": "LLM返回结果解析失败",
                "raw_result": result,
                "test_cases": [],
                "language": detected_language
            }
    
    def _get_test_framework(self, language: str) -> str:
        """获取语言对应的测试框架"""
        framework_map = {
            'python': 'pytest',
            'java': 'JUnit 5',
            'javascript': 'Jest',
            'typescript': 'Jest',
            'go': 'testing',
            'rust': 'cargo test',
            'cpp': 'Google Test',
            'c': 'Unity',
            'csharp': 'NUnit',
            'kotlin': 'JUnit 5',
            'swift': 'XCTest',
            'php': 'PHPUnit',
            'ruby': 'RSpec',
            'scala': 'ScalaTest'
        }
        return framework_map.get(language, 'framework')
    
    @classmethod
    def create_analyzer(cls, provider: str = "openai", **kwargs) -> "LLMAnalyzer":
        """创建LLM分析器实例"""
        if not LANGCHAIN_AVAILABLE:
            print("⚠️ LangChain不可用，使用Mock模式")
            return cls(MockLLMInterface())
        
        try:
            if provider == "openai":
                # 默认使用ChatOpenAI
                model = kwargs.get("model", "gpt-4")
                api_key = kwargs.get("api_key", None)
                chat_model = ChatOpenAI(
                    model=model,
                    api_key=api_key,
                    temperature=kwargs.get("temperature", 0.1),
                    max_tokens=kwargs.get("max_tokens", 2000)
                )
                interface = LangChainInterface(chat_model)
                
            elif provider == "claude":
                model = kwargs.get("model", "claude-3-sonnet-20240229")
                api_key = kwargs.get("api_key", None)
                chat_model = ChatAnthropic(
                    model=model,
                    api_key=api_key,
                    temperature=kwargs.get("temperature", 0.1),
                    max_tokens=kwargs.get("max_tokens", 2000)
                )
                interface = LangChainInterface(chat_model)
                
            elif provider == "mock":
                interface = MockLLMInterface()
                
            else:
                # 支持自定义LangChain ChatModel
                if "chat_model" in kwargs:
                    interface = LangChainInterface(kwargs["chat_model"])
                else:
                    raise ValueError(f"Unsupported LLM provider: {provider}")
            
            return cls(interface)
            
        except Exception as e:
            print(f"⚠️ 创建{provider}接口失败: {str(e)}，回退到Mock模式")
            return cls(MockLLMInterface())