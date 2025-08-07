"""
Result Evaluator节点 - 负责评估执行结果并决定下一步行动
"""

from typing import Dict, Any, List, Optional, Tuple
from ..models.state import DebugState, TaskStatus, Solution


class ResultEvaluator:
    """结果评估器"""
    
    def __init__(self):
        self.confidence_threshold = 0.7
        self.max_iterations = 10
    
    def evaluate_progress(self, state: DebugState) -> DebugState:
        """评估整体调试进度"""
        print(f"📊 ResultEvaluator: 评估调试进度...")
        
        # 更新当前迭代
        state.current_iteration += 1
        
        # 评估是否找到了问题根因
        is_resolved = self._assess_problem_resolution(state)
        state.is_problem_resolved = is_resolved
        
        if is_resolved:
            print("✅ ResultEvaluator: 问题已定位，准备生成解决方案")
            state.current_step = "solution_generation"
        elif state.current_iteration >= state.max_iterations:
            print("⚠️ ResultEvaluator: 达到最大迭代次数，准备总结当前发现")
            state.current_step = "max_iterations_reached"
        elif not state.todo_tasks:
            print("📝 ResultEvaluator: 当前任务完成，需要生成新任务")
            state.current_step = "need_more_tasks"
        else:
            print("🔄 ResultEvaluator: 继续执行剩余任务")
            state.current_step = "continue_execution"
        
        # 记录评估结果
        state.add_execution_record(
            "evaluation",
            "progress_assessment",
            {
                "is_resolved": is_resolved,
                "iteration": state.current_iteration,
                "remaining_tasks": len(state.todo_tasks),
                "completed_tasks": len(state.completed_tasks)
            }
        )
        
        return state
    
    def _assess_problem_resolution(self, state: DebugState) -> bool:
        """评估问题是否已经解决"""
        if not state.completed_tasks:
            return False
        
        # 收集所有分析结果
        analysis_results = []
        for task in state.completed_tasks:
            if task.analysis_result and task.status == TaskStatus.COMPLETED:
                analysis_results.append(task.analysis_result)
        
        if not analysis_results:
            return False
        
        # 评估指标
        confidence_scores = []
        error_identified = False
        solution_feasible = False
        
        for result in analysis_results:
            # 置信度评估
            if "confidence" in result:
                confidence_scores.append(result["confidence"])
            
            # 错误识别评估
            if result.get("type") == "file_analysis":
                analysis = result.get("analysis", {})
                if analysis.get("issues_found", []):
                    error_identified = True
            
            # 解决方案可行性评估
            if "recommended_actions" in result:
                actions = result["recommended_actions"]
                if actions and all(self._is_action_feasible(action) for action in actions):
                    solution_feasible = True
        
        # 综合评估
        avg_confidence = sum(confidence_scores) / len(confidence_scores) if confidence_scores else 0.0
        
        resolution_criteria = [
            avg_confidence >= self.confidence_threshold,
            error_identified,
            solution_feasible
        ]
        
        # 至少满足2个条件才认为问题已定位
        return sum(resolution_criteria) >= 2
    
    def _is_action_feasible(self, action: str) -> bool:
        """评估推荐行动的可行性"""
        # 简化实现：检查行动描述的关键词
        feasible_keywords = [
            "修改", "添加", "删除", "更新", "替换", 
            "安装", "配置", "检查", "重构"
        ]
        
        return any(keyword in action for keyword in feasible_keywords)
    
    def evaluate_task_result(self, state: DebugState) -> Dict[str, Any]:
        """评估单个任务执行结果"""
        if not state.current_task or not state.current_task.analysis_result:
            return {"evaluation": "no_result", "quality": 0.0}
        
        result = state.current_task.analysis_result
        
        # 结果质量评估
        quality_score = self._calculate_result_quality(result)
        
        # 结果类型分析
        result_type = result.get("type", "unknown")
        
        # 是否需要后续行动
        needs_followup = self._needs_followup_action(result)
        
        evaluation = {
            "evaluation": "success" if quality_score > 0.5 else "low_quality",
            "quality": quality_score,
            "result_type": result_type,
            "needs_followup": needs_followup,
            "insights": self._extract_insights(result)
        }
        
        print(f"📊 ResultEvaluator: 任务结果质量评分: {quality_score:.2f}")
        
        return evaluation
    
    def _calculate_result_quality(self, result: Dict[str, Any]) -> float:
        """计算结果质量分数 (0-1)"""
        score = 0.0
        
        # 基础分数：有结果就给0.3分
        if result:
            score += 0.3
        
        # 错误处理：如果有错误，扣分
        if "error" in result:
            score -= 0.5
        
        # 内容丰富度：根据结果包含的信息量评分
        content_indicators = [
            "analysis", "recommendations", "actions", 
            "insights", "patterns", "issues_found"
        ]
        
        for indicator in content_indicators:
            if indicator in result and result[indicator]:
                score += 0.1
        
        # 置信度加权
        if "confidence" in result:
            confidence = result["confidence"]
            score = score * (0.5 + 0.5 * confidence)
        
        return min(1.0, max(0.0, score))
    
    def _needs_followup_action(self, result: Dict[str, Any]) -> bool:
        """判断是否需要后续行动"""
        # 检查是否有新发现需要进一步调查
        followup_indicators = [
            "suspicious_files", "needs_testing", "needs_dynamic_analysis",
            "import_issues", "related_files"
        ]
        
        for indicator in followup_indicators:
            if result.get(indicator):
                return True
        
        return False
    
    def _extract_insights(self, result: Dict[str, Any]) -> List[str]:
        """从结果中提取关键洞察"""
        insights = []
        
        # 从不同类型的分析结果中提取洞察
        if result.get("type") == "file_analysis":
            analysis = result.get("analysis", {})
            issues = analysis.get("issues_found", [])
            for issue in issues:
                insights.append(f"发现代码问题: {issue}")
        
        elif result.get("type") == "error_analysis":
            analysis = result.get("analysis", {})
            if "root_cause" in analysis:
                insights.append(f"可能的根因: {analysis['root_cause']}")
        
        elif result.get("type") == "dependency_check":
            issues = result.get("import_issues", [])
            if issues:
                insights.append(f"发现 {len(issues)} 个依赖问题")
        
        elif result.get("type") == "test_execution":
            failures = result.get("failures", [])
            if failures:
                insights.append(f"测试失败 {len(failures)} 个用例")
        
        # 从推荐行动中提取洞察
        recommendations = result.get("recommendations", [])
        for rec in recommendations[:2]:  # 只取前2个主要建议
            insights.append(f"建议: {rec}")
        
        return insights
    
    def prioritize_next_actions(self, state: DebugState) -> List[str]:
        """基于当前状态确定下一步行动优先级"""
        actions = []
        
        if state.is_problem_resolved:
            actions.append("生成解决方案")
        elif not state.todo_tasks:
            actions.append("基于当前发现生成新任务")
        elif state.current_iteration >= state.max_iterations:
            actions.append("总结当前分析结果")
        else:
            # 根据任务优先级排序
            high_priority_tasks = [t for t in state.todo_tasks if t.priority >= 8]
            if high_priority_tasks:
                actions.append(f"执行高优先级任务: {high_priority_tasks[0].description}")
            else:
                actions.append(f"执行下一个任务: {state.todo_tasks[0].description}")
        
        return actions