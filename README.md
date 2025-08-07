# AI Debug Agent - 智能代码调试助手

🤖 基于LangGraph的智能代码调试代理，能够自动分析代码问题、定位根因并提供解决方案。

## 🎯 核心功能

1. **智能问题分析** - 基于异常日志和监控信息，自动分析可能的问题原因
2. **代码静态分析** - 深度分析相关代码文件，识别潜在问题
3. **动态测试验证** - 自动生成和执行测试用例验证问题
4. **代码插桩调试** - 智能添加调试日志和断点进行动态分析
5. **解决方案生成** - 基于分析结果生成具体的修复方案

## 🏗️ 技术架构

### 核心组件

- **Observer** - 代码观察者，负责分析代码并生成调试任务
- **TaskExecutor** - 任务执行器，执行静态分析和动态测试
- **ResultEvaluator** - 结果评估器，评估分析结果并决定下一步
- **SolutionGenerator** - 解决方案生成器，基于分析结果生成修复方案

### 工作流程

```mermaid
graph TD
    A[输入异常信息] --> B[问题分析]
    B --> C[生成调试任务]
    C --> D[执行任务]
    D --> E[评估结果]
    E --> F{问题已定位?}
    F -->|否| G[更新任务列表]
    G --> D
    F -->|是| H[生成解决方案]
    H --> I[展示结果]
```

## 🚀 快速开始

### 安装

```bash
# 克隆项目
git clone <repository-url>
cd debug-partner

# 安装依赖
uv install

# 或使用pip
pip install -e .
```

### 基本使用

```bash
# 分析Python错误
debug-agent debug -e "AttributeError: 'NoneType' object has no attribute 'split'" -w /path/to/project

# 包含堆栈跟踪的分析
debug-agent debug -e "KeyError: 'missing_key'" -s "Traceback (most recent call last)..." -w .

# 分析日志文件
debug-agent debug -e "Connection failed" -l /path/to/app.log -w .

# 指定可疑模块
debug-agent debug -e "Import error" -m database -m auth -w .
```

### 高级用法

```bash
# 设置最大迭代次数
debug-agent debug -e "Error message" -i 5 -w .

# 设置问题严重程度
debug-agent debug -e "Critical error" -v critical -w .

# 查看版本信息
debug-agent version

# 分析工作空间代码质量
debug-agent analyze -w .
```

## 📁 项目结构

```
src/debug_agent/
├── __init__.py                 # 包初始化
├── models/                     # 数据模型
│   ├── __init__.py
│   └── state.py               # 状态管理
├── core/                      # 核心组件
│   ├── __init__.py
│   ├── observer.py            # 代码观察者
│   ├── task_executor.py       # 任务执行器
│   ├── evaluator.py           # 结果评估器
│   └── solution_generator.py  # 解决方案生成器
├── workflows/                 # 工作流
│   ├── __init__.py
│   └── debug_workflow.py      # LangGraph工作流
├── utils/                     # 工具模块
│   ├── __init__.py
│   ├── code_analyzer.py       # 代码分析器
│   ├── test_generator.py      # 测试生成器
│   ├── code_instrumentor.py   # 代码插桩器
│   └── log_parser.py          # 日志解析器
└── cli/                       # 命令行界面
    ├── __init__.py
    └── main.py                # CLI主程序
```

## 💡 使用示例

### 1. AttributeError 调试

```bash
debug-agent debug \
    -e "AttributeError: 'NoneType' object has no attribute 'split'" \
    -s "File 'app.py', line 42, in process_data" \
    -w /path/to/project
```

**输出示例:**
```
🚀 AI Debug Agent 启动中...
📁 工作空间: /path/to/project
🎯 错误信息: AttributeError: 'NoneType' object has no attribute 'split'...
⚡ 严重程度: medium
============================================================

🔍 Observer: 开始分析问题...
✅ Observer: 生成了 3 个调试任务

🔧 TaskExecutor: 执行任务 - 分析文件 app.py 中的潜在问题
✅ TaskExecutor: 任务 analyze_file_1 执行完成

📊 ResultEvaluator: 评估调试进度...
✅ ResultEvaluator: 问题已定位，准备生成解决方案

💡 SolutionGenerator: 开始生成解决方案...
💡 SolutionGenerator: 生成了 2 个候选解决方案

============================================================
📊 调试结果
============================================================
✅ 调试完成
🔄 执行迭代: 2
📋 完成任务: 3
🎯 问题已定位

💡 推荐解决方案:
   标题: 修复文件 app.py 中的空值问题
   描述: 解决: 对象可能为None，调用split()方法前需要检查
   置信度: 0.85
   影响范围: 低 - 少量变更

🔧 需要的代码变更:
   1. 添加空值检查before调用split()方法
   2. 提供默认值或适当的错误处理

🧪 测试计划:
   1. 验证修复效果
   2. 验证空值处理逻辑
   3. 执行相关单元测试
   4. 运行集成测试
   5. 验证原始问题已解决
```

### 2. 导入错误调试

```bash
debug-agent debug \
    -e "ModuleNotFoundError: No module named 'requests'" \
    -w .
```

## 🔧 配置选项

### 环境变量

- `DEBUG_AGENT_MAX_ITERATIONS` - 最大迭代次数 (默认: 10)
- `DEBUG_AGENT_LOG_LEVEL` - 日志级别 (默认: INFO)
- `DEBUG_AGENT_TEMP_DIR` - 临时文件目录

### 配置文件

可以在项目根目录创建 `.debug_agent.json` 配置文件:

```json
{
    "max_iterations": 10,
    "confidence_threshold": 0.7,
    "excluded_patterns": ["**/node_modules/**", "**/.git/**"],
    "preferred_test_framework": "pytest"
}
```

## 🤝 参与贡献

1. Fork 项目
2. 创建功能分支 (`git checkout -b feature/amazing-feature`)
3. 提交更改 (`git commit -m 'Add some amazing feature'`)
4. 推送到分支 (`git push origin feature/amazing-feature`)
5. 打开 Pull Request

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情。

## 🙏 致谢

- [LangGraph](https://github.com/langchain-ai/langgraph) - 工作流引擎
- [Click](https://click.palletsprojects.com/) - CLI框架
- [AST](https://docs.python.org/3/library/ast.html) - Python抽象语法树

## 📞 支持

如果您有任何问题或建议，请创建 Issue 或联系维护者。
