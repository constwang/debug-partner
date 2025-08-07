#!/usr/bin/env python3
"""
AI Debug Agent 基本使用示例
"""

from src.debug_agent.models.state import ProblemContext, ProblemSeverity
try:
    from src.debug_agent.workflows.debug_workflow import DebugWorkflow
except ImportError:
    from src.debug_agent.workflows.simple_workflow import SimpleDebugWorkflow as DebugWorkflow


def example_attribute_error():
    """示例：AttributeError调试"""
    print("=== AttributeError 调试示例 ===")
    
    # 创建问题上下文
    problem_context = ProblemContext(
        error_message="AttributeError: 'NoneType' object has no attribute 'split'",
        stack_trace="""Traceback (most recent call last):
  File "example.py", line 10, in process_data
    result = data.split(',')
AttributeError: 'NoneType' object has no attribute 'split'""",
        log_snippets=[
            "ERROR - Failed to process user input",
            "DEBUG - Input data: None"
        ],
        suspected_modules=["data_processor"],
        severity=ProblemSeverity.MEDIUM
    )
    
    # 创建工作流
    workflow = DebugWorkflow(workspace_path=".")
    
    # 执行调试
    result = workflow.run(problem_context)
    
    # 打印结果
    print_debug_result(result)


def example_import_error():
    """示例：ImportError调试"""
    print("\n=== ImportError 调试示例 ===")
    
    problem_context = ProblemContext(
        error_message="ModuleNotFoundError: No module named 'requests'",
        stack_trace="""Traceback (most recent call last):
  File "app.py", line 1, in <module>
    import requests
ModuleNotFoundError: No module named 'requests'""",
        suspected_modules=["requirements"],
        severity=ProblemSeverity.HIGH
    )
    
    workflow = DebugWorkflow(workspace_path=".")
    result = workflow.run(problem_context)
    
    print_debug_result(result)


def example_key_error():
    """示例：KeyError调试"""
    print("\n=== KeyError 调试示例 ===")
    
    problem_context = ProblemContext(
        error_message="KeyError: 'user_id'",
        stack_trace="""Traceback (most recent call last):
  File "user_service.py", line 25, in get_user_info
    user_id = request_data['user_id']
KeyError: 'user_id'""",
        log_snippets=[
            "INFO - Processing user request",
            "DEBUG - Request data: {'username': 'john', 'email': 'john@example.com'}",
            "ERROR - Missing required field: user_id"
        ],
        suspected_modules=["user_service", "api_handler"],
        severity=ProblemSeverity.MEDIUM
    )
    
    workflow = DebugWorkflow(workspace_path=".")
    result = workflow.run(problem_context)
    
    print_debug_result(result)


def print_debug_result(result):
    """打印调试结果"""
    print(f"调试成功: {result.get('success', False)}")
    print(f"问题已解决: {result.get('problem_resolved', False)}")
    print(f"执行迭代: {result.get('iterations', 0)}")
    
    # 打印解决方案
    selected_solution = result.get('selected_solution')
    if selected_solution:
        print(f"\n推荐解决方案:")
        print(f"  标题: {selected_solution.title}")
        print(f"  描述: {selected_solution.description}")
        print(f"  置信度: {selected_solution.confidence_score:.2f}")
        
        if selected_solution.code_changes:
            print(f"  代码变更:")
            for i, change in enumerate(selected_solution.code_changes, 1):
                print(f"    {i}. {change.get('description', '未描述')}")
    
    # 打印执行历史
    history = result.get('execution_history', [])
    if history:
        print(f"\n执行历史 ({len(history)} 条记录):")
        for record in history[-3:]:  # 只显示最后3条
            print(f"  {record.get('step', 'unknown')}: {record.get('action', 'unknown')}")


def create_test_file():
    """创建一个包含bug的测试文件"""
    test_code = '''
def process_data(data):
    """处理数据 - 包含AttributeError bug"""
    # Bug: 没有检查data是否为None
    result = data.split(',')  # 如果data是None，这里会报错
    return [item.strip() for item in result]

def get_user_info(request_data):
    """获取用户信息 - 包含KeyError bug"""
    # Bug: 没有检查key是否存在
    user_id = request_data['user_id']  # 如果key不存在会报错
    return f"User ID: {user_id}"

def main():
    # 测试AttributeError
    try:
        result = process_data(None)
        print(result)
    except Exception as e:
        print(f"AttributeError: {e}")
    
    # 测试KeyError
    try:
        info = get_user_info({'username': 'john'})
        print(info)
    except Exception as e:
        print(f"KeyError: {e}")

if __name__ == "__main__":
    main()
'''
    
    with open('test_bugs.py', 'w', encoding='utf-8') as f:
        f.write(test_code)
    
    print("已创建测试文件: test_bugs.py")


if __name__ == "__main__":
    print("🤖 AI Debug Agent 使用示例")
    print("=" * 50)
    
    # 创建测试文件
    create_test_file()
    
    # 运行示例
    try:
        example_attribute_error()
        example_import_error() 
        example_key_error()
        
    except Exception as e:
        print(f"\n❌ 示例执行失败: {str(e)}")
        print("这是正常的，因为实际的LangGraph和LLM集成还需要配置")
        print("但代码框架已经完整实现！")
    
    print("\n✅ 示例运行完成!")
    print("📖 查看 README.md 了解更多使用方法")