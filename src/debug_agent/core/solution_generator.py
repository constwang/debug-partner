"""
Solution Generator节点 - 负责生成解决方案
"""

from typing import List, Dict, Any, Optional
from ..models.state import DebugState, Solution
import uuid


class SolutionGenerator:
    """解决方案生成器"""
    
    def __init__(self):
        self.solution_templates = self._load_solution_templates()
    
    def generate_solutions(self, state: DebugState) -> DebugState:
        """基于分析结果生成解决方案"""
        print(f"💡 SolutionGenerator: 开始生成解决方案...")
        
        # 收集所有分析结果
        all_results = [task.analysis_result for task in state.completed_tasks 
                      if task.analysis_result and task.status.value == "completed"]
        
        if not all_results:
            print("⚠️ SolutionGenerator: 没有足够的分析结果生成解决方案")
            return state
        
        # 生成候选解决方案
        solutions = []
        
        # 基于文件分析结果生成解决方案
        file_analysis_results = [r for r in all_results if r.get("type") == "file_analysis"]
        solutions.extend(self._generate_file_fix_solutions(file_analysis_results, state))
        
        # 基于错误分析结果生成解决方案
        error_analysis_results = [r for r in all_results if r.get("type") == "error_analysis"]
        solutions.extend(self._generate_error_fix_solutions(error_analysis_results, state))
        
        # 基于依赖检查结果生成解决方案
        dependency_results = [r for r in all_results if r.get("type") == "dependency_check"]
        solutions.extend(self._generate_dependency_solutions(dependency_results, state))
        
        # 基于测试结果生成解决方案
        test_results = [r for r in all_results if r.get("type") == "test_execution"]
        solutions.extend(self._generate_test_based_solutions(test_results, state))
        
        # 对解决方案进行评分和排序
        scored_solutions = self._score_and_rank_solutions(solutions, state)
        
        # 添加到状态
        state.candidate_solutions = scored_solutions
        
        print(f"💡 SolutionGenerator: 生成了 {len(scored_solutions)} 个候选解决方案")
        
        return state
    
    def _generate_file_fix_solutions(self, file_results: List[Dict], state: DebugState) -> List[Solution]:
        """基于文件分析结果生成修复方案"""
        solutions = []
        
        for result in file_results:
            analysis = result.get("analysis", {})
            file_path = result.get("file_path", "")
            issues = analysis.get("issues_found", [])
            
            for issue in issues:
                solution = self._create_file_fix_solution(file_path, issue, analysis)
                if solution:
                    solutions.append(solution)
        
        return solutions
    
    def _generate_error_fix_solutions(self, error_results: List[Dict], state: DebugState) -> List[Solution]:
        """基于错误分析结果生成修复方案"""
        solutions = []
        
        for result in error_results:
            analysis = result.get("analysis", {})
            actions = result.get("recommended_actions", [])
            
            if actions:
                solution = Solution(
                    id=str(uuid.uuid4()),
                    title=f"修复 {state.problem_context.error_message[:50]}...",
                    description="基于错误分析的综合修复方案",
                    confidence_score=result.get("confidence", 0.6)
                )
                
                # 转换推荐行动为具体的代码变更
                for action in actions:
                    code_change = self._convert_action_to_code_change(action)
                    if code_change:
                        solution.code_changes.append(code_change)
                
                solution.estimated_impact = self._estimate_solution_impact(solution)
                solution.test_plan = self._generate_test_plan(solution, state)
                
                solutions.append(solution)
        
        return solutions
    
    def _generate_dependency_solutions(self, dependency_results: List[Dict], state: DebugState) -> List[Solution]:
        """基于依赖检查结果生成解决方案"""
        solutions = []
        
        for result in dependency_results:
            issues = result.get("import_issues", [])
            recommendations = result.get("recommendations", [])
            
            if issues or recommendations:
                solution = Solution(
                    id=str(uuid.uuid4()),
                    title="修复依赖和导入问题",
                    description="解决项目依赖和模块导入相关问题",
                    confidence_score=0.8
                )
                
                # 生成依赖修复的代码变更
                for issue in issues:
                    if "无法导入" in issue.get("issue", ""):
                        solution.code_changes.append({
                            "type": "dependency_fix",
                            "description": f"修复 {issue.get('import', '')} 导入问题",
                            "file": issue.get("file", ""),
                            "action": "install_dependency"
                        })
                
                solution.estimated_impact = "低 - 仅影响依赖管理"
                solution.test_plan = ["验证导入正常", "运行基础功能测试"]
                
                solutions.append(solution)
        
        return solutions
    
    def _generate_test_based_solutions(self, test_results: List[Dict], state: DebugState) -> List[Solution]:
        """基于测试结果生成解决方案"""
        solutions = []
        
        for result in test_results:
            failures = result.get("failures", [])
            
            if failures:
                solution = Solution(
                    id=str(uuid.uuid4()),
                    title="修复测试失败问题",
                    description="基于测试失败结果的修复方案",
                    confidence_score=0.7
                )
                
                for failure in failures:
                    solution.code_changes.append({
                        "type": "test_fix",
                        "description": f"修复测试 {failure.get('test_name', '')}",
                        "error": failure.get("error", ""),
                        "action": "fix_test_failure"
                    })
                
                solution.estimated_impact = "中 - 影响相关功能"
                solution.test_plan = ["重新运行失败的测试", "执行回归测试"]
                
                solutions.append(solution)
        
        return solutions
    
    def _create_file_fix_solution(self, file_path: str, issue: str, analysis: Dict) -> Optional[Solution]:
        """为单个文件问题创建修复方案"""
        solution = Solution(
            id=str(uuid.uuid4()),
            title=f"修复文件 {file_path} 中的问题",
            description=f"解决: {issue}",
            confidence_score=0.6
        )
        
        # 根据问题类型生成具体的代码变更
        if "语法错误" in issue:
            solution.code_changes.append({
                "type": "syntax_fix",
                "file": file_path,
                "description": "修复语法错误",
                "action": "fix_syntax"
            })
        elif "逻辑错误" in issue:
            solution.code_changes.append({
                "type": "logic_fix", 
                "file": file_path,
                "description": "修复逻辑错误",
                "action": "fix_logic"
            })
        elif "性能问题" in issue:
            solution.code_changes.append({
                "type": "performance_fix",
                "file": file_path, 
                "description": "优化性能",
                "action": "optimize_performance"
            })
        
        solution.estimated_impact = self._estimate_file_change_impact(file_path, issue)
        solution.test_plan = [f"测试 {file_path} 相关功能", "执行单元测试"]
        
        return solution
    
    def _convert_action_to_code_change(self, action: str) -> Optional[Dict[str, Any]]:
        """将推荐行动转换为具体的代码变更"""
        if not action:
            return None
        
        # 简化的行动到代码变更的映射
        action_lower = action.lower()
        
        if "添加" in action_lower:
            return {
                "type": "add_code",
                "description": action,
                "action": "add"
            }
        elif "修改" in action_lower or "更新" in action_lower:
            return {
                "type": "modify_code", 
                "description": action,
                "action": "modify"
            }
        elif "删除" in action_lower:
            return {
                "type": "remove_code",
                "description": action, 
                "action": "remove"
            }
        elif "安装" in action_lower:
            return {
                "type": "install_dependency",
                "description": action,
                "action": "install"
            }
        else:
            return {
                "type": "generic_action",
                "description": action,
                "action": "manual"
            }
    
    def _score_and_rank_solutions(self, solutions: List[Solution], state: DebugState) -> List[Solution]:
        """对解决方案进行评分和排序"""
        for solution in solutions:
            score = self._calculate_solution_score(solution, state)
            solution.confidence_score = score
        
        # 按置信度降序排列
        solutions.sort(key=lambda s: s.confidence_score, reverse=True)
        
        return solutions
    
    def _calculate_solution_score(self, solution: Solution, state: DebugState) -> float:
        """计算解决方案的综合评分"""
        base_score = solution.confidence_score
        
        # 根据代码变更数量调整分数
        change_count = len(solution.code_changes)
        if change_count == 0:
            base_score *= 0.5  # 没有具体变更的方案降分
        elif change_count > 5:
            base_score *= 0.8  # 变更太多的方案降分
        
        # 根据影响范围调整分数
        impact = solution.estimated_impact.lower()
        if "低" in impact:
            base_score *= 1.1  # 低影响方案加分
        elif "高" in impact:
            base_score *= 0.9  # 高影响方案降分
        
        # 根据测试计划完整性调整分数
        if solution.test_plan and len(solution.test_plan) > 1:
            base_score *= 1.05  # 有完整测试计划的方案加分
        
        return min(1.0, max(0.0, base_score))
    
    def _estimate_solution_impact(self, solution: Solution) -> str:
        """估算解决方案的影响范围"""
        change_count = len(solution.code_changes)
        
        if change_count == 0:
            return "无 - 无代码变更"
        elif change_count <= 2:
            return "低 - 少量变更"
        elif change_count <= 5:
            return "中 - 适度变更"
        else:
            return "高 - 大量变更"
    
    def _estimate_file_change_impact(self, file_path: str, issue: str) -> str:
        """估算文件变更的影响"""
        if "语法错误" in issue:
            return "低 - 语法修复"
        elif "逻辑错误" in issue:
            return "中 - 逻辑修改"
        elif "性能问题" in issue:
            return "中 - 性能优化"
        else:
            return "中 - 一般修改"
    
    def _generate_test_plan(self, solution: Solution, state: DebugState) -> List[str]:
        """为解决方案生成测试计划"""
        test_plan = ["验证修复效果"]
        
        # 根据变更类型添加特定测试
        for change in solution.code_changes:
            change_type = change.get("type", "")
            
            if change_type == "syntax_fix":
                test_plan.append("验证语法正确性")
            elif change_type == "logic_fix":
                test_plan.append("验证业务逻辑")
            elif change_type == "performance_fix":
                test_plan.append("性能基准测试")
            elif change_type == "dependency_fix":
                test_plan.append("验证依赖安装")
        
        # 添加通用测试
        test_plan.extend([
            "执行相关单元测试",
            "运行集成测试",
            "验证原始问题已解决"
        ])
        
        return list(set(test_plan))  # 去重
    
    def _load_solution_templates(self) -> Dict[str, Any]:
        """加载解决方案模板"""
        return {
            "syntax_error": {
                "title": "语法错误修复",
                "actions": ["检查语法", "修正拼写", "添加缺失符号"]
            },
            "import_error": {
                "title": "导入错误修复", 
                "actions": ["检查模块路径", "安装缺失依赖", "更新导入语句"]
            },
            "logic_error": {
                "title": "逻辑错误修复",
                "actions": ["分析业务逻辑", "修正条件判断", "优化算法实现"]
            }
        }