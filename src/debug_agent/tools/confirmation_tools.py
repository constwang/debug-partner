"""
人工确认工具 - 为关键决策提供人工干预
"""

from typing import Any, Optional, Dict

try:
    from langchain_core.tools import BaseTool
    from langchain_core.callbacks import CallbackManagerForToolRun
    LANGCHAIN_AVAILABLE = True
except ImportError:
    LANGCHAIN_AVAILABLE = False
    BaseTool = object
    CallbackManagerForToolRun = object


class HumanConfirmationTool(BaseTool):
    """人工确认工具"""
    
    name: str = "human_confirmation"
    description: str = """向用户请求确认重要决策。
    使用格式: human_confirmation(question="问题描述", options=["选项1", "选项2"], default="默认选项")
    - question: 需要确认的问题
    - options: 可选择的选项列表（可选）
    - default: 默认选项（可选）
    """
    
    def _run(
        self,
        question: str,
        options: Optional[list] = None,
        default: Optional[str] = None,
        run_manager: Optional[CallbackManagerForToolRun] = None,
    ) -> str:
        """请求用户确认"""
        
        print(f"\n🤔 Agent 需要人工确认:")
        print(f"❓ {question}")
        
        if options:
            print(f"📋 选项:")
            for i, option in enumerate(options, 1):
                marker = " (默认)" if option == default else ""
                print(f"  {i}. {option}{marker}")
            
            while True:
                try:
                    response = input(f"🔢 请选择 (1-{len(options)}): ").strip()
                    
                    if not response and default:
                        return f"用户选择: {default} (默认)"
                    
                    choice_idx = int(response) - 1
                    if 0 <= choice_idx < len(options):
                        return f"用户选择: {options[choice_idx]}"
                    else:
                        print(f"❌ 请输入 1-{len(options)} 之间的数字")
                        
                except ValueError:
                    print("❌ 请输入有效的数字")
                except KeyboardInterrupt:
                    return "用户取消了操作"
        else:
            # 简单的 yes/no 确认
            default_text = f" [Y/n]" if default == "yes" else f" [y/N]"
            response = input(f"🔍 {default_text}: ").lower().strip()
            
            if not response:
                response = default or "no"
            
            if response in ['y', 'yes', '是', '确认']:
                return "用户确认: 是"
            else:
                return "用户确认: 否"


class ProgressReportTool(BaseTool):
    """进度报告工具 - 向用户汇报当前进展"""
    
    name: str = "progress_report"
    description: str = """向用户汇报当前分析进展。
    使用格式: progress_report(status="状态描述", findings=["发现1", "发现2"], next_steps=["下一步1", "下一步2"])
    """
    
    def _run(
        self,
        status: str,
        findings: Optional[list] = None,
        next_steps: Optional[list] = None,
        run_manager: Optional[CallbackManagerForToolRun] = None,
    ) -> str:
        """汇报进展"""
        
        print(f"\n📊 Agent 进展汇报:")
        print(f"📍 当前状态: {status}")
        
        if findings:
            print(f"🔍 已发现:")
            for finding in findings:
                print(f"  • {finding}")
        
        if next_steps:
            print(f"🎯 计划下一步:")
            for step in next_steps:
                print(f"  • {step}")
        
        print()
        return "已向用户汇报进展"


def create_confirmation_tools() -> list:
    """创建确认相关工具"""
    if not LANGCHAIN_AVAILABLE:
        print("⚠️ LangChain不可用，无法创建确认工具")
        return []
    
    return [
        HumanConfirmationTool(),
        ProgressReportTool()
    ]