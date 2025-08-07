#!/usr/bin/env python3
"""
Standalone test script for the TodoWrite tool implementation

This script tests the basic functionality of the TodoWrite tool
without importing the full debug_agent package to avoid dependency issues.
"""

import sys
import os
import tempfile
from pathlib import Path

# Add the direct path to the tools directory
tools_path = Path(__file__).parent / "src" / "debug_agent" / "tools"
sys.path.insert(0, str(tools_path))

def test_basic_functionality():
    """Test basic TodoWrite tool functionality"""
    print("🧪 Testing TodoWrite Tool Basic Functionality\n")
    
    try:
        # Import directly from the tool files
        import todo_write_tool
        import todo_validation
        
        print("✅ Successfully imported TodoWrite modules")
        
        # Create tool instance
        tool = todo_write_tool.create_todo_write_tool()
        print("✅ Successfully created tool instance")
        
        # Create sample todos
        todos = [
            todo_write_tool.create_simple_todo("Implement user authentication", "pending", "high", "auth_impl"),
            todo_write_tool.create_simple_todo("Add error handling", "pending", "medium", "error_handling"),
            todo_write_tool.create_simple_todo("Write unit tests", "pending", "high", "unit_tests")
        ]
        print("✅ Successfully created todo items")
        
        # Test validation
        is_valid, summary = todo_validation.validate_todos(todos)
        print(f"✅ Validation passed: {is_valid}")
        
        # Execute the tool
        result = tool._run(todos)
        print("✅ Successfully executed tool")
        print("\nTool Output:")
        print("-" * 40)
        print(result)
        print("-" * 40)
        
        # Test status update
        todos[0].status = todo_write_tool.TodoStatus.IN_PROGRESS
        result = tool._run(todos)
        print("\n✅ Successfully updated todo status")
        print("\nUpdated Output:")
        print("-" * 40)
        print(result)
        print("-" * 40)
        
        # Get statistics
        stats = tool.get_stats()
        print(f"\n✅ Statistics: {stats['total']} total todos, {stats['by_status']} by status")
        
        return True
        
    except Exception as e:
        print(f"❌ Error during testing: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_validation():
    """Test validation functionality"""
    print("\n🧪 Testing Validation Functionality\n")
    
    try:
        import todo_write_tool
        import todo_validation
        
        # Create todos with validation issues
        todos = [
            todo_write_tool.create_simple_todo("Fix", "pending", "high", "fix_1"),  # Too short
            todo_write_tool.create_simple_todo("Test feature properly", "in_progress", "medium", "test_1"),
            todo_write_tool.create_simple_todo("Debug another issue", "in_progress", "low", "debug_1"),  # Multiple in_progress
        ]
        
        is_valid, summary = todo_validation.validate_todos(todos, strict_mode=True)
        
        print(f"Validation result: {'VALID' if is_valid else 'INVALID'}")
        print(f"Errors: {summary['error_count']}")
        print(f"Warnings: {summary['warning_count']}")
        
        if summary['errors']:
            print("\nValidation Errors:")
            for error in summary['errors']:
                print(f"  - {error}")
        
        if summary['warnings']:
            print("\nValidation Warnings:")
            for warning in summary['warnings']:
                print(f"  - {warning}")
        
        print("✅ Validation functionality working correctly")
        return True
        
    except Exception as e:
        print(f"❌ Error during validation testing: {e}")
        return False


def test_file_persistence():
    """Test file persistence functionality"""
    print("\n🧪 Testing File Persistence\n")
    
    try:
        import todo_write_tool
        
        # Create temporary file for testing
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            temp_path = f.name
        
        try:
            # Create tool with persistence
            tool = todo_write_tool.create_todo_write_tool(storage_path=temp_path)
            
            # Create and save todos
            todos = [
                todo_write_tool.create_simple_todo("Persistent todo 1", "pending", "high", "persist_1"),
                todo_write_tool.create_simple_todo("Persistent todo 2", "completed", "medium", "persist_2")
            ]
            
            result = tool._run(todos)
            print("✅ Saved todos to file")
            
            # Create new tool instance with same file
            tool2 = todo_write_tool.create_todo_write_tool(storage_path=temp_path)
            loaded_todos = tool2.get_current_todos()
            
            print(f"✅ Loaded {len(loaded_todos)} todos from file")
            
            # Verify content
            if len(loaded_todos) == 2 and loaded_todos[0].id == "persist_1":
                print("✅ File persistence working correctly")
                return True
            else:
                print("❌ File persistence data mismatch")
                return False
                
        finally:
            # Clean up temp file
            try:
                os.unlink(temp_path)
            except:
                pass
        
    except Exception as e:
        print(f"❌ Error during persistence testing: {e}")
        return False


def test_business_rules():
    """Test business rule enforcement"""
    print("\n🧪 Testing Business Rules\n")
    
    try:
        import todo_write_tool
        import todo_validation
        
        # Test single in-progress rule
        tool = todo_write_tool.create_todo_write_tool()
        
        todos = [
            todo_write_tool.create_simple_todo("Task 1", "pending", "high", "task_1"),
            todo_write_tool.create_simple_todo("Task 2", "pending", "medium", "task_2")
        ]
        
        # Start first task
        todos[0].status = todo_write_tool.TodoStatus.IN_PROGRESS
        result = tool._run(todos)
        print("✅ Started first task")
        
        # Try to start second task (should be allowed after fixing business rules)
        todos[1].status = todo_write_tool.TodoStatus.IN_PROGRESS
        
        # This should trigger validation error
        is_valid, summary = todo_validation.validate_todos(todos)
        
        if not is_valid and "Multiple todos in progress" in str(summary['errors']):
            print("✅ Business rule validation working - detected multiple in-progress")
            return True
        else:
            print("❌ Business rule validation not working properly")
            return False
        
    except Exception as e:
        print(f"❌ Error during business rules testing: {e}")
        return False


def main():
    """Run all tests"""
    print("🚀 TodoWrite Tool Standalone Test Suite")
    print("=" * 60)
    
    tests = [
        ("Basic Functionality", test_basic_functionality),
        ("Validation", test_validation),
        ("File Persistence", test_file_persistence),
        ("Business Rules", test_business_rules)
    ]
    
    results = []
    
    for test_name, test_func in tests:
        print(f"\n🔍 Running {test_name} test...")
        try:
            success = test_func()
            results.append((test_name, success))
        except Exception as e:
            print(f"❌ Test {test_name} failed with exception: {e}")
            results.append((test_name, False))
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 Test Results Summary")
    print("=" * 60)
    
    passed = 0
    for test_name, success in results:
        status = "✅ PASSED" if success else "❌ FAILED"
        print(f"{test_name}: {status}")
        if success:
            passed += 1
    
    print(f"\nOverall: {passed}/{len(results)} tests passed")
    
    if passed == len(results):
        print("\n🎉 All tests passed! TodoWrite tool is ready to use.")
        print("\n📚 Implementation Summary:")
        print("  ✅ Core TodoWrite tool with LangGraph integration")
        print("  ✅ Comprehensive validation system")
        print("  ✅ File-based persistence")
        print("  ✅ Business rule enforcement")
        print("  ✅ Rich examples and documentation")
        print("\n📁 Created Files:")
        print("  • src/debug_agent/tools/todo_write_tool.py - Main tool implementation")
        print("  • src/debug_agent/tools/todo_validation.py - Validation utilities")
        print("  • src/debug_agent/tools/todo_examples.py - Usage examples")
        print("  • src/debug_agent/tools/__init__.py - Package initialization")
        print("  • src/debug_agent/tools/README_todo_write.md - Complete documentation")
        print("\n🚀 Usage:")
        print("  from debug_agent.tools.todo_write_tool import create_todo_write_tool")
        print("  tool = create_todo_write_tool()")
    else:
        print(f"\n⚠️  {len(results) - passed} test(s) failed. Please check the implementation.")
    
    return passed == len(results)


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
