"""
代码插桩器 - 添加调试日志和断点
"""

import os
import ast
import tempfile
import textwrap
from typing import Dict, Any, List, Optional
from pathlib import Path


class CodeInstrumentor:
    """代码插桩器"""
    
    def __init__(self):
        self.debug_prefix = "# DEBUG_AGENT:"
        self.log_format = 'print(f"{prefix} {location}: {message}")'
    
    def add_debug_code(self, file_path: str, analysis_result: Dict[str, Any]) -> Optional[str]:
        """为文件添加调试代码"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                original_content = f.read()
            
            # 解析AST
            tree = ast.parse(original_content)
            
            # 创建插桩器
            instrumentor = DebugInstrumentor(analysis_result)
            instrumented_tree = instrumentor.visit(tree)
            
            # 生成插桩后的代码
            instrumented_code = ast.unparse(instrumented_tree)
            
            # 添加调试导入
            debug_imports = self._get_debug_imports()
            instrumented_code = debug_imports + "\n\n" + instrumented_code
            
            # 保存到临时文件
            temp_file = self._save_to_temp_file(file_path, instrumented_code)
            
            return temp_file
            
        except Exception as e:
            print(f"⚠️ 插桩失败 {file_path}: {str(e)}")
            return None
    
    def add_function_logging(self, file_path: str, function_name: str, 
                           log_entry: bool = True, log_exit: bool = True) -> Optional[str]:
        """为特定函数添加日志"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            tree = ast.parse(content)
            
            # 查找目标函数
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef) and node.name == function_name:
                    self._instrument_function(node, log_entry, log_exit)
            
            instrumented_code = ast.unparse(tree)
            debug_imports = self._get_debug_imports()
            instrumented_code = debug_imports + "\n\n" + instrumented_code
            
            temp_file = self._save_to_temp_file(file_path, instrumented_code)
            return temp_file
            
        except Exception as e:
            print(f"⚠️ 函数日志添加失败: {str(e)}")
            return None
    
    def add_variable_tracking(self, file_path: str, variable_names: List[str]) -> Optional[str]:
        """添加变量追踪"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 简单的变量追踪实现
            instrumented_content = self._add_variable_prints(content, variable_names)
            
            temp_file = self._save_to_temp_file(file_path, instrumented_content)
            return temp_file
            
        except Exception as e:
            print(f"⚠️ 变量追踪添加失败: {str(e)}")
            return None
    
    def add_exception_logging(self, file_path: str) -> Optional[str]:
        """添加异常日志"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            tree = ast.parse(content)
            
            # 为所有try-except块添加日志
            for node in ast.walk(tree):
                if isinstance(node, ast.Try):
                    self._instrument_try_block(node)
            
            instrumented_code = ast.unparse(tree)
            debug_imports = self._get_debug_imports()
            instrumented_code = debug_imports + "\n\n" + instrumented_code
            
            temp_file = self._save_to_temp_file(file_path, instrumented_code)
            return temp_file
            
        except Exception as e:
            print(f"⚠️ 异常日志添加失败: {str(e)}")
            return None
    
    def _get_debug_imports(self) -> str:
        """获取调试所需的导入语句"""
        return textwrap.dedent("""
        # === DEBUG_AGENT 调试代码 ===
        import sys
        import traceback
        import datetime
        
        def _debug_log(message, location="unknown"):
            timestamp = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
            print(f"[DEBUG_AGENT {timestamp}] {location}: {message}")
        
        def _debug_var(name, value, location="unknown"):
            _debug_log(f"{name} = {repr(value)}", location)
        
        def _debug_exception(e, location="unknown"):
            _debug_log(f"Exception: {type(e).__name__}: {str(e)}", location)
            _debug_log(f"Traceback: {traceback.format_exc()}", location)
        # === END DEBUG_AGENT ===
        """).strip()
    
    def _instrument_function(self, func_node: ast.FunctionDef, 
                           log_entry: bool, log_exit: bool):
        """为函数添加进入和退出日志"""
        if log_entry:
            # 添加进入日志
            entry_log = ast.Expr(
                value=ast.Call(
                    func=ast.Name(id='_debug_log', ctx=ast.Load()),
                    args=[
                        ast.Constant(value=f"进入函数 {func_node.name}"),
                        ast.Constant(value=f"{func_node.name}:{func_node.lineno}")
                    ],
                    keywords=[]
                )
            )
            func_node.body.insert(0, entry_log)
        
        if log_exit:
            # 为所有return语句添加退出日志
            for node in ast.walk(func_node):
                if isinstance(node, ast.Return):
                    # 这里简化处理，实际应该更复杂
                    pass
    
    def _instrument_try_block(self, try_node: ast.Try):
        """为try块添加异常日志"""
        for handler in try_node.handlers:
            if handler.name:
                # 添加异常日志
                exception_log = ast.Expr(
                    value=ast.Call(
                        func=ast.Name(id='_debug_exception', ctx=ast.Load()),
                        args=[
                            ast.Name(id=handler.name, ctx=ast.Load()),
                            ast.Constant(value=f"except:{handler.lineno}")
                        ],
                        keywords=[]
                    )
                )
                handler.body.insert(0, exception_log)
    
    def _add_variable_prints(self, content: str, variable_names: List[str]) -> str:
        """添加变量打印语句"""
        lines = content.split('\n')
        instrumented_lines = []
        
        for i, line in enumerate(lines, 1):
            instrumented_lines.append(line)
            
            # 检查是否有目标变量的赋值
            for var_name in variable_names:
                if f"{var_name} =" in line or f"{var_name}=" in line:
                    # 添加变量追踪
                    indent = len(line) - len(line.lstrip())
                    debug_line = " " * indent + f'_debug_var("{var_name}", {var_name}, "line:{i}")'
                    instrumented_lines.append(debug_line)
        
        return '\n'.join(instrumented_lines)
    
    def _save_to_temp_file(self, original_path: str, content: str) -> str:
        """保存到临时文件"""
        original_file = Path(original_path)
        temp_name = f"debug_{original_file.stem}_{id(content)}.py"
        temp_path = Path(tempfile.gettempdir()) / temp_name
        
        with open(temp_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        return str(temp_path)
    
    def cleanup_temp_files(self, temp_files: List[str]):
        """清理临时文件"""
        for temp_file in temp_files:
            try:
                os.remove(temp_file)
                print(f"🧹 清理临时文件: {temp_file}")
            except Exception as e:
                print(f"⚠️ 清理失败 {temp_file}: {str(e)}")


class DebugInstrumentor(ast.NodeTransformer):
    """AST调试插桩转换器"""
    
    def __init__(self, analysis_result: Dict[str, Any]):
        self.analysis_result = analysis_result
        self.current_function = None
        self.line_counter = 0
    
    def visit_FunctionDef(self, node):
        """访问函数定义"""
        old_function = self.current_function
        self.current_function = node.name
        
        # 为复杂函数添加进入日志
        if self._should_instrument_function(node):
            entry_log = ast.Expr(
                value=ast.Call(
                    func=ast.Name(id='_debug_log', ctx=ast.Load()),
                    args=[
                        ast.Constant(value=f"==> 进入函数 {node.name}"),
                        ast.Constant(value=f"{node.name}:{node.lineno}")
                    ],
                    keywords=[]
                )
            )
            node.body.insert(0, entry_log)
        
        # 递归处理函数体
        self.generic_visit(node)
        
        self.current_function = old_function
        return node
    
    def visit_If(self, node):
        """访问if语句"""
        # 为关键的if语句添加日志
        if self._should_instrument_if(node):
            condition_str = ast.unparse(node.test)
            debug_log = ast.Expr(
                value=ast.Call(
                    func=ast.Name(id='_debug_log', ctx=ast.Load()),
                    args=[
                        ast.Constant(value=f"条件判断: {condition_str}"),
                        ast.Constant(value=f"if:{node.lineno}")
                    ],
                    keywords=[]
                )
            )
            node.body.insert(0, debug_log)
        
        self.generic_visit(node)
        return node
    
    def visit_For(self, node):
        """访问for循环"""
        # 为循环添加计数器
        if self._should_instrument_loop(node):
            # 添加循环开始日志
            start_log = ast.Expr(
                value=ast.Call(
                    func=ast.Name(id='_debug_log', ctx=ast.Load()),
                    args=[
                        ast.Constant(value=f"开始for循环"),
                        ast.Constant(value=f"for:{node.lineno}")
                    ],
                    keywords=[]
                )
            )
            node.body.insert(0, start_log)
        
        self.generic_visit(node)
        return node
    
    def visit_Call(self, node):
        """访问函数调用"""
        # 为外部调用添加日志
        if self._should_instrument_call(node):
            if isinstance(node.func, ast.Attribute):
                func_name = f"{ast.unparse(node.func.value)}.{node.func.attr}"
            elif isinstance(node.func, ast.Name):
                func_name = node.func.id
            else:
                func_name = "unknown_call"
            
            # 创建调用日志（这里简化处理，实际实现会更复杂）
            # 在实际应用中，需要更仔细地处理AST插入
            pass
        
        self.generic_visit(node)
        return node
    
    def _should_instrument_function(self, node: ast.FunctionDef) -> bool:
        """判断是否应该为函数添加插桩"""
        # 基于分析结果决定
        analysis = self.analysis_result.get("analysis", {})
        
        # 复杂函数需要插桩
        if analysis.get("complexity_score", 0) > 3:
            return True
        
        # 有外部调用的函数需要插桩
        if analysis.get("has_external_calls", False):
            return True
        
        # 包含问题的函数需要插桩
        issues = analysis.get("issues_found", [])
        for issue in issues:
            if node.name in str(issue):
                return True
        
        return False
    
    def _should_instrument_if(self, node: ast.If) -> bool:
        """判断是否应该为if语句添加插桩"""
        # 复杂条件需要插桩
        condition_str = ast.unparse(node.test)
        
        # 包含多个条件的语句
        if "and" in condition_str or "or" in condition_str:
            return True
        
        # 包含问题关键词的条件
        analysis = self.analysis_result.get("analysis", {})
        context_matches = analysis.get("context_matches", [])
        
        for match in context_matches:
            if match.get("keyword", "") in condition_str:
                return True
        
        return False
    
    def _should_instrument_loop(self, node: ast.For) -> bool:
        """判断是否应该为循环添加插桩"""
        # 默认为复杂循环添加插桩
        return True
    
    def _should_instrument_call(self, node: ast.Call) -> bool:
        """判断是否应该为函数调用添加插桩"""
        # 外部API调用需要插桩
        if isinstance(node.func, ast.Attribute):
            return True
        
        return False