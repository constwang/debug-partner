"""
代码分析工具 - 基于LLM的智能代码分析
"""

import ast
import re
import os
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path

from .llm_analyzer import LLMAnalyzer


class CodeAnalyzer:
    """智能代码分析器 - 基于LLM的深度分析"""
    
    def __init__(self, llm_provider: str = "mock", **llm_kwargs):
        self.llm_analyzer = LLMAnalyzer.create_analyzer(llm_provider, **llm_kwargs)
        
        # 保留一些基础的错误模式用于快速检测
        self.error_patterns = {
            "AttributeError": r"AttributeError|has no attribute",
            "ImportError": r"ImportError|ModuleNotFoundError|No module named", 
            "KeyError": r"KeyError",
            "TypeError": r"TypeError",
            "ValueError": r"ValueError",
            "IndexError": r"IndexError|list index out of range",
            "NameError": r"NameError|is not defined",
            "FileNotFoundError": r"FileNotFoundError|No such file",
            "ConnectionError": r"ConnectionError|connection",
            "TimeoutError": r"TimeoutError|timeout"
        }
    
    def analyze_file(self, file_path: Path, error_context: str = "") -> Dict[str, Any]:
        """分析单个文件 - 使用LLM进行深度分析"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 基础信息
            analysis = {
                "file_path": str(file_path),
                "line_count": len(content.split('\n')),
                "issues_found": [],
                "complexity_score": 0,
                "has_external_calls": False,
                "related_files": [],
                "suggestions": []
            }
            
            # AST基础分析
            try:
                tree = ast.parse(content)
                ast_analysis = self._analyze_ast(tree, content)
                analysis.update(ast_analysis)
            except SyntaxError as e:
                analysis["issues_found"].append(f"语法错误: {str(e)}")
                analysis["syntax_error"] = {
                    "line": e.lineno,
                    "message": e.msg,
                    "text": e.text
                }
                # 语法错误时跳过LLM分析
                return analysis
            
            # 使用LLM进行深度分析
            print(f"🤖 使用LLM分析文件: {file_path.name}...")
            llm_analysis = self.llm_analyzer.analyze_code(
                code_content=content,
                file_path=str(file_path),
                error_context=error_context
            )
            
            # 合并LLM分析结果
            if "file_analysis" in llm_analysis:
                file_analysis = llm_analysis["file_analysis"]
                analysis["complexity_score"] = file_analysis.get("complexity_score", analysis["complexity_score"])
                analysis["issues_found"].extend(file_analysis.get("issues_found", []))
                analysis["suggestions"].extend(file_analysis.get("suggestions", []))
                analysis["has_external_calls"] = file_analysis.get("has_external_calls", analysis["has_external_calls"])
                analysis["risk_level"] = file_analysis.get("risk_level", "low")
            
            # 如果LLM分析失败，使用传统方法作为回退
            if "error" in llm_analysis:
                print(f"⚠️ LLM分析失败，使用传统分析方法")
                fallback_analysis = self._fallback_analysis(content, error_context)
                analysis.update(fallback_analysis)
            
            return analysis
            
        except Exception as e:
            return {
                "file_path": str(file_path),
                "error": f"分析失败: {str(e)}",
                "issues_found": []
            }
    
    def analyze_lines(self, file_path: Path, start_line: int, end_line: int, 
                     error_context: str = "") -> Dict[str, Any]:
        """分析文件的特定行范围"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            # 提取指定行范围
            target_lines = lines[start_line-1:end_line]
            target_content = ''.join(target_lines)
            
            analysis = {
                "line_range": (start_line, end_line),
                "content": target_content,
                "issues_found": [],
                "suggestions": []
            }
            
            # 分析目标行
            for i, line in enumerate(target_lines, start=start_line):
                line_issues = self._analyze_single_line(line.strip(), i, error_context)
                analysis["issues_found"].extend(line_issues)
            
            return analysis
            
        except Exception as e:
            return {"error": f"行分析失败: {str(e)}"}
    
    def deep_error_analysis(self, error_message: str, stack_trace: Optional[str] = None) -> Dict[str, Any]:
        """深度错误分析 - 使用LLM进行智能分析"""
        print(f"🤖 使用LLM进行深度错误分析...")
        
        # 使用LLM进行分析
        llm_analysis = self.llm_analyzer.analyze_error(
            error_message=error_message,
            stack_trace=stack_trace or "",
            code_context=""
        )
        
        # 如果LLM分析成功，直接返回结果
        if "error" not in llm_analysis:
            # 标准化字段名
            if "actions" not in llm_analysis and "suggestions" in llm_analysis:
                llm_analysis["actions"] = llm_analysis["suggestions"]
            
            return llm_analysis
        
        # LLM分析失败，使用传统方法作为回退
        print(f"⚠️ LLM分析失败，使用传统错误分析")
        
        analysis = {
            "error_type": self._classify_error(error_message),
            "root_cause": "",
            "confidence": 0.5,
            "actions": [],
            "related_patterns": []
        }
        
        # 简化的传统分析
        error_type = analysis["error_type"]
        
        if error_type == "AttributeError":
            analysis.update(self._analyze_attribute_error_fallback(error_message))
        elif error_type == "ImportError":
            analysis.update(self._analyze_import_error_fallback(error_message))
        elif error_type == "KeyError":
            analysis.update(self._analyze_key_error_fallback(error_message))
        else:
            analysis.update(self._analyze_generic_error_fallback(error_message))
        
        return analysis
    
    def _analyze_ast(self, tree: ast.AST, content: str) -> Dict[str, Any]:
        """AST分析"""
        visitor = CodeVisitor()
        visitor.visit(tree)
        
        return {
            "functions": visitor.functions,
            "classes": visitor.classes,
            "imports": visitor.imports,
            "has_external_calls": visitor.has_external_calls,
            "variables": visitor.variables,
            "complexity_indicators": visitor.complexity_indicators
        }
    
    def _fallback_analysis(self, content: str, error_context: str) -> Dict[str, Any]:
        """传统分析方法作为LLM分析的回退"""
        fallback_analysis = {
            "complexity_score": self._calculate_complexity(content),
            "context_matches": [],
            "suspicious_patterns": []
        }
        
        # 在代码中搜索错误相关的关键词
        if error_context:
            error_keywords = self._extract_error_keywords(error_context)
            
            for keyword in error_keywords:
                if keyword in content:
                    matches = self._find_keyword_context(content, keyword)
                    fallback_analysis["context_matches"].extend(matches)
        
        return fallback_analysis
    
    def _analyze_single_line(self, line: str, line_num: int, context: str) -> List[str]:
        """分析单行代码"""
        issues = []
        
        # 常见问题检查
        if re.search(r'=\s*None', line) and 'null' in context.lower():
            issues.append(f"第{line_num}行: 可能的空值赋值问题")
        
        if re.search(r'\.(\w+)\(', line) and 'AttributeError' in context:
            issues.append(f"第{line_num}行: 可能的方法调用错误")
        
        if 'import' in line and 'ImportError' in context:
            issues.append(f"第{line_num}行: 可能的导入问题")
        
        return issues
    
    def _calculate_complexity(self, content: str) -> int:
        """计算代码复杂度"""
        # 简化的复杂度计算
        complexity = 0
        
        # 循环复杂度
        complexity += len(re.findall(r'\b(for|while)\b', content))
        
        # 条件复杂度
        complexity += len(re.findall(r'\b(if|elif)\b', content))
        
        # 异常处理复杂度
        complexity += len(re.findall(r'\btry\b', content))
        
        # 函数数量
        complexity += len(re.findall(r'\bdef\b', content))
        
        return complexity
    
    def _classify_error(self, error_message: str) -> str:
        """分类错误类型"""
        for error_type, pattern in self.error_patterns.items():
            if re.search(pattern, error_message, re.IGNORECASE):
                return error_type
        
        return "UnknownError"
    
    def _analyze_attribute_error_fallback(self, error_message: str) -> Dict[str, Any]:
        """AttributeError回退分析"""
        attr_match = re.search(r"has no attribute '(\w+)'", error_message)
        missing_attr = attr_match.group(1) if attr_match else "unknown"
        
        return {
            "root_cause": f"对象缺少属性或方法 '{missing_attr}'",
            "confidence": 0.6,
            "actions": [
                f"检查对象是否具有 '{missing_attr}' 属性",
                "验证对象类型是否正确"
            ]
        }
    
    def _analyze_import_error_fallback(self, error_message: str) -> Dict[str, Any]:
        """ImportError回退分析"""
        module_match = re.search(r"No module named '([^']+)'", error_message)
        missing_module = module_match.group(1) if module_match else "unknown"
        
        return {
            "root_cause": f"缺少模块 '{missing_module}'",
            "confidence": 0.8,
            "actions": [
                f"安装缺少的模块: pip install {missing_module}",
                "检查模块名是否正确"
            ]
        }
    
    def _analyze_key_error_fallback(self, error_message: str) -> Dict[str, Any]:
        """KeyError回退分析"""
        key_match = re.search(r"KeyError: '([^']+)'", error_message)
        missing_key = key_match.group(1) if key_match else "unknown"
        
        return {
            "root_cause": f"字典中缺少键 '{missing_key}'",
            "confidence": 0.6,
            "actions": [
                f"检查字典是否包含键 '{missing_key}'",
                "使用 dict.get() 方法提供默认值"
            ]
        }
    
    def _analyze_generic_error_fallback(self, error_message: str) -> Dict[str, Any]:
        """通用错误回退分析"""
        return {
            "root_cause": "需要进一步分析的错误",
            "confidence": 0.3,
            "actions": [
                "查看完整的错误消息",
                "检查相关代码逻辑"
            ]
        }
    
    def _extract_error_keywords(self, error_context: str) -> List[str]:
        """提取错误关键词"""
        # 提取单引号和双引号中的内容
        keywords = re.findall(r"'([^']*)'" + r'|"([^"]*)"', error_context)
        keywords = [k for group in keywords for k in group if k]
        
        # 提取常见的标识符
        identifiers = re.findall(r'\b[a-zA-Z_]\w*\b', error_context)
        keywords.extend([id for id in identifiers if len(id) > 2])
        
        return list(set(keywords))
    
    def _find_keyword_context(self, content: str, keyword: str) -> List[Dict[str, Any]]:
        """查找关键词上下文"""
        matches = []
        lines = content.split('\n')
        
        for i, line in enumerate(lines, 1):
            if keyword in line:
                matches.append({
                    "line": i,
                    "content": line.strip(),
                    "keyword": keyword
                })
        
        return matches


class CodeVisitor(ast.NodeVisitor):
    """AST访问器"""
    
    def __init__(self):
        self.functions = []
        self.classes = []
        self.imports = []
        self.variables = []
        self.has_external_calls = False
        self.complexity_indicators = {
            "loops": 0,
            "conditions": 0,
            "try_blocks": 0
        }
    
    def visit_FunctionDef(self, node):
        self.functions.append({
            "name": node.name,
            "line": node.lineno,
            "args": [arg.arg for arg in node.args.args]
        })
        self.generic_visit(node)
    
    def visit_ClassDef(self, node):
        self.classes.append({
            "name": node.name,
            "line": node.lineno
        })
        self.generic_visit(node)
    
    def visit_Import(self, node):
        for alias in node.names:
            self.imports.append({
                "name": alias.name,
                "alias": alias.asname,
                "line": node.lineno
            })
    
    def visit_ImportFrom(self, node):
        for alias in node.names:
            self.imports.append({
                "module": node.module,
                "name": alias.name,
                "alias": alias.asname,
                "line": node.lineno
            })
    
    def visit_Call(self, node):
        # 检测外部调用
        if isinstance(node.func, ast.Attribute):
            self.has_external_calls = True
        self.generic_visit(node)
    
    def visit_For(self, node):
        self.complexity_indicators["loops"] += 1
        self.generic_visit(node)
    
    def visit_While(self, node):
        self.complexity_indicators["loops"] += 1
        self.generic_visit(node)
    
    def visit_If(self, node):
        self.complexity_indicators["conditions"] += 1
        self.generic_visit(node)
    
    def visit_Try(self, node):
        self.complexity_indicators["try_blocks"] += 1
        self.generic_visit(node)