"""
CLI主界面 - 提供命令行交互接口
"""

import click
import logging
import os
import sys
from pathlib import Path
from typing import Optional

from ..models.state import ProblemContext, ProblemSeverity
# 暂时使用简化版工作流以避免LangGraph配置问题
from ..workflows.simple_workflow import SimpleDebugWorkflow as DebugWorkflow
from ..agents.code_analyzer_agent import create_code_analyzer_agent


def setup_logging(level: str = "INFO", format_type: str = "detailed") -> None:
    """配置日志系统
    
    Args:
        level: 日志级别 (DEBUG, INFO, WARNING, ERROR)
        format_type: 日志格式类型 (simple, detailed)
    """
    log_level = getattr(logging, level.upper(), logging.INFO)
    
    if format_type == "simple":
        log_format = "%(levelname)s: %(message)s"
    else:
        log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    # 配置根日志记录器
    logging.basicConfig(
        level=log_level,
        format=log_format,
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.StreamHandler(sys.stdout)
        ]
    )
    
    # 设置第三方库的日志级别
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)
    logging.getLogger("langchain").setLevel(logging.WARNING)
    logging.getLogger("langchain_core").setLevel(logging.WARNING)


@click.group()
@click.version_option(version="0.1.0")
def cli():
    """
    🤖 AI Debug Agent - 智能代码调试助手
    
    自动分析代码问题，定位根因并提供解决方案
    """
    pass


@cli.command()
@click.option("--error-message", "-e", required=True, help="错误消息或异常信息")
@click.option("--stack-trace", "-s", help="堆栈跟踪信息（可选）")
@click.option("--log-file", "-l", help="日志文件路径（可选）")
@click.option("--workspace", "-w", help="工作空间路径（默认为当前目录）")
@click.option("--severity", "-v", 
              type=click.Choice(['low', 'medium', 'high', 'critical']), 
              default='medium', help="问题严重程度")
@click.option("--max-iterations", "-i", default=10, help="最大迭代次数")
@click.option("--suspected-modules", "-m", multiple=True, help="可疑模块列表")
@click.option("--llm-provider", default='mock', help="LLM提供商 (openai/claude/mock)")
def debug(error_message: str, stack_trace: Optional[str], log_file: Optional[str], 
          workspace: Optional[str], severity: str, max_iterations: int, 
          suspected_modules: tuple, llm_provider: str):
    """
    🔍 开始调试分析
    
    分析错误信息并生成解决方案
    """
    # 确定工作空间路径
    workspace_path = Path(workspace) if workspace else Path.cwd()
    
    if not workspace_path.exists():
        click.echo(f"❌ 工作空间路径不存在: {workspace_path}")
        sys.exit(1)
    
    # 显示运行模式
    print("🤖 AI Debug Agent - 智能分析模式")
    
    click.echo(f"🚀 AI Debug Agent 启动中...")
    click.echo(f"📁 工作空间: {workspace_path}")
    click.echo(f"🎯 错误信息: {error_message[:100]}...")
    click.echo(f"⚡ 严重程度: {severity}")
    click.echo("=" * 60)
    
    # 读取日志文件
    log_snippets = []
    if log_file and Path(log_file).exists():
        with open(log_file, 'r', encoding='utf-8') as f:
            log_content = f.read()
            # 简单分割，实际应该更智能
            log_snippets = [line.strip() for line in log_content.split('\n') 
                          if line.strip() and ('error' in line.lower() or 'exception' in line.lower())]
    
    # 创建问题上下文
    problem_context = ProblemContext(
        error_message=error_message,
        stack_trace=stack_trace,
        log_snippets=log_snippets,
        suspected_modules=list(suspected_modules),
        severity=ProblemSeverity(severity)
    )
    
    # 创建并运行调试工作流
    workflow = DebugWorkflow(str(workspace_path))
    
    try:
        with click.progressbar(label="分析中", length=max_iterations) as bar:
            result = workflow.run(problem_context)
            bar.update(max_iterations)
        
        # 显示结果
        _display_debug_result(result)
        
    except KeyboardInterrupt:
        click.echo("\n⚠️ 用户中断了调试过程")
        sys.exit(1)
    except Exception as e:
        click.echo(f"\n❌ 调试过程出错: {str(e)}")
        sys.exit(1)


def _display_debug_result(result: dict):
    """显示调试结果"""
    click.echo("\n" + "=" * 60)
    click.echo("📊 调试结果")
    click.echo("=" * 60)
    
    if result.get("success", False):
        click.echo(f"✅ 调试完成")
        click.echo(f"🔄 执行迭代: {result.get('iterations', 0)}")
        click.echo(f"📋 完成任务: {result.get('completed_tasks', 0)}")
        
        if result.get("problem_resolved", False):
            click.echo("🎯 问题已定位")
            
            # 显示推荐解决方案
            selected_solution = result.get("selected_solution")
            if selected_solution:
                click.echo(f"\n💡 推荐解决方案:")
                click.echo(f"   标题: {selected_solution.title}")
                click.echo(f"   描述: {selected_solution.description}")
                click.echo(f"   置信度: {selected_solution.confidence_score:.2f}")
                click.echo(f"   影响范围: {selected_solution.estimated_impact}")
                
                if selected_solution.code_changes:
                    click.echo(f"\n🔧 需要的代码变更:")
                    for i, change in enumerate(selected_solution.code_changes, 1):
                        click.echo(f"   {i}. {change.get('description', '未描述')}")
                
                if selected_solution.test_plan:
                    click.echo(f"\n🧪 测试计划:")
                    for i, test in enumerate(selected_solution.test_plan, 1):
                        click.echo(f"   {i}. {test}")
            
            # 显示所有候选解决方案
            solutions = result.get("solutions", [])
            if len(solutions) > 1:
                click.echo(f"\n📝 所有候选解决方案 ({len(solutions)} 个):")
                for i, solution in enumerate(solutions, 1):
                    click.echo(f"   {i}. {solution.title} (置信度: {solution.confidence_score:.2f})")
        else:
            click.echo("⚠️ 问题未完全定位，但收集了以下信息:")
            
            solutions = result.get("solutions", [])
            if solutions:
                click.echo(f"\n💭 可能的解决方向:")
                for i, solution in enumerate(solutions, 1):
                    click.echo(f"   {i}. {solution.title}")
    else:
        click.echo(f"❌ 调试失败: {result.get('error', '未知错误')}")


@cli.command()
@click.option("--workspace", "-w", help="工作空间路径（默认为当前目录）")
def status(workspace: Optional[str]):
    """
    📊 显示当前调试状态
    """
    workspace_path = Path(workspace) if workspace else Path.cwd()
    click.echo(f"📁 工作空间: {workspace_path}")
    
    # 这里可以显示正在进行的调试会话信息
    click.echo("ℹ️ 当前无活跃的调试会话")


@cli.command()
def version():
    """
    📋 显示版本信息
    """
    click.echo("🤖 AI Debug Agent v0.1.0")
    click.echo("🏗️ 基于 LangGraph 构建")
    click.echo("🚀 智能代码调试助手")


@cli.command()
@click.option("--workspace", "-w", help="工作空间路径（默认为当前目录）")
@click.option("--api-key", help="OpenAI API Key（也可以通过环境变量 OPENAI_API_KEY 设置）")
@click.option("--model", default="qwen-plus", help="使用的 LLM 模型（默认: qwen-plus）")
@click.option("--custom-prompt", help="自定义分析要求")
@click.option("--log-level", default="INFO", 
              type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR"], case_sensitive=False),
              help="日志级别（默认: INFO）")
@click.option("--log-format", default="simple",
              type=click.Choice(["simple", "detailed"], case_sensitive=False),
              help="日志格式（默认: simple）")
def analyze(workspace: Optional[str], api_key: Optional[str], model: str, custom_prompt: Optional[str], 
           log_level: str, log_format: str):
    """
    🔍 使用 AI Agent 智能分析工作空间代码质量
    
    这个命令使用 LangGraph 构建的 AI Agent 来深度分析你的代码，
    Agent 会使用各种 bash 工具来统计和分析代码分布、质量等信息。
    """
    # 配置日志系统
    setup_logging(level=log_level, format_type=log_format)
    logger = logging.getLogger(__name__)
    
    workspace_path = Path(workspace) if workspace else Path.cwd()
    
    click.echo(f"🔍 开始 AI 分析工作空间: {workspace_path}")
    click.echo("🤖 正在启动代码分析 Agent...")
    logger.info("启动代码分析，工作空间: %s", workspace_path)
    
    # 获取 API Key
    openai_key = api_key or os.getenv("OPENAI_API_KEY")
    if not openai_key:
        click.echo("⚠️ 未提供 OpenAI API Key，将使用简化分析模式")
        click.echo("💡 提示: 可以通过 --api-key 参数或 OPENAI_API_KEY 环境变量提供")
        logger.warning("未提供 API Key，将使用简化分析模式")
    else:
        logger.info("已配置 API Key，使用模型: %s", model)
    
    try:
        # 创建代码分析 Agent
        agent = create_code_analyzer_agent(
            workspace_path=str(workspace_path),
            openai_api_key=openai_key,
            model=model
        )
        
        click.echo("🚀 Agent 已启动，开始分析...")
        logger.info("Agent 初始化完成，开始执行分析")
        
        # 执行分析
        user_message = custom_prompt or f"请全面分析这个工作空间的代码: {workspace_path}"
        if custom_prompt:
            logger.info("使用自定义分析要求: %s", custom_prompt)
        
        result = agent.analyze_code(user_message=user_message)
        
        if result.get("success", False):
            logger.info("AI 分析成功完成")
            click.echo("\n" + "="*60)
            click.echo("🎯 AI 代码分析报告")
            click.echo("="*60)
            
            # 显示最终报告
            final_report = result.get("final_report", "分析完成")
            click.echo(final_report)
            
            # 显示分析统计
            tool_results = result.get("tool_results", [])
            if tool_results:
                logger.info("分析统计: 工具调用 %d 次，迭代 %d 次", 
                           len(tool_results), result.get('iteration_count', 0))
                click.echo(f"\n📊 分析过程统计:")
                click.echo(f"   🔧 执行了 {len(tool_results)} 个工具调用")
                click.echo(f"   🔄 Agent 迭代次数: {result.get('iteration_count', 0)}")
                
                # 显示使用的工具
                tools_used = set(tr["tool"] for tr in tool_results if "tool" in tr)
                if tools_used:
                    click.echo(f"   🛠️ 使用的工具: {', '.join(tools_used)}")
                    logger.debug("使用的工具: %s", tools_used)
            
        else:
            logger.warning("AI 分析失败，回退到简化模式")
            click.echo("❌ AI 分析失败，使用备用分析模式")
            if "error" in result:
                logger.error("分析错误: %s", result['error'])
                click.echo(f"错误: {result['error']}")
            
            # 显示备用分析结果
            fallback = result.get("fallback_result", {})
            if fallback and "final_report" in fallback:
                logger.info("显示备用分析报告")
                click.echo("\n" + "="*60)
                click.echo("📋 备用分析报告")
                click.echo("="*60)
                click.echo(fallback["final_report"])
        
    except Exception as e:
        logger.exception("分析过程中发生未处理的异常")
        click.echo(f"💥 分析过程中发生异常: {str(e)}")
        click.echo("\n💡 建议:")
        click.echo("   1. 检查 OpenAI API Key 是否正确")
        click.echo("   2. 确保网络连接正常")
        click.echo("   3. 尝试使用 'debug' 命令分析具体错误")
        click.echo("   4. 使用 --log-level DEBUG 查看详细日志")
    
    logger.info("分析流程完成，工作空间: %s", workspace_path)
    click.echo(f"\n✅ 分析完成! 工作空间: {workspace_path}")


class DebugCLI:
    """CLI控制器类"""
    
    def __init__(self):
        self.cli = cli
    
    def run(self):
        """运行CLI"""
        self.cli()


if __name__ == "__main__":
    cli()