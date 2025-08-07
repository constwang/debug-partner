"""
日志解析器 - 解析和分析日志信息
"""

import re
import json
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
from dataclasses import dataclass


@dataclass
class LogEntry:
    """日志条目"""
    timestamp: Optional[datetime]
    level: str
    message: str
    location: Optional[str]
    thread_id: Optional[str]
    raw_line: str
    line_number: int


class LogParser:
    """日志解析器"""
    
    def __init__(self):
        # 常见日志格式模式
        self.log_patterns = {
            # Python标准日志格式
            "python_standard": r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3}) - (\w+) - ([^-]+) - (.+)",
            
            # 简单格式: LEVEL: message
            "simple": r"(\w+):\s*(.+)",
            
            # 带时间戳: [2023-12-07 10:30:45] LEVEL: message
            "timestamped": r"\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\] (\w+):\s*(.+)",
            
            # Django格式
            "django": r"\[(\d{2}/\w{3}/\d{4} \d{2}:\d{2}:\d{2})\] \"([^\"]+)\" (\d+) (.+)",
            
            # 自定义应用格式
            "app": r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z) \[(\w+)\] (.+)",
        }
        
        # 日志级别映射
        self.level_mapping = {
            "CRITICAL": 50,
            "FATAL": 50,
            "ERROR": 40,
            "WARN": 30,
            "WARNING": 30,
            "INFO": 20,
            "DEBUG": 10,
            "NOTSET": 0
        }
        
        # 错误关键词
        self.error_keywords = [
            "error", "exception", "failed", "failure", "critical",
            "fatal", "traceback", "stack trace", "abort", "crash"
        ]
    
    def parse_log_file(self, file_path: str, max_lines: int = 1000) -> List[LogEntry]:
        """解析日志文件"""
        entries = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            # 限制读取行数以提高性能
            if len(lines) > max_lines:
                lines = lines[-max_lines:]  # 取最后N行
            
            for i, line in enumerate(lines, 1):
                entry = self._parse_log_line(line.strip(), i)
                if entry:
                    entries.append(entry)
            
        except Exception as e:
            print(f"⚠️ 日志文件解析失败: {str(e)}")
        
        return entries
    
    def parse_log_lines(self, log_lines: List[str]) -> List[LogEntry]:
        """解析日志行列表"""
        entries = []
        
        for i, line in enumerate(log_lines, 1):
            entry = self._parse_log_line(line.strip(), i)
            if entry:
                entries.append(entry)
        
        return entries
    
    def _parse_log_line(self, line: str, line_number: int) -> Optional[LogEntry]:
        """解析单行日志"""
        if not line:
            return None
        
        # 尝试不同的日志格式
        for pattern_name, pattern in self.log_patterns.items():
            match = re.match(pattern, line)
            if match:
                return self._create_log_entry(match, pattern_name, line, line_number)
        
        # 如果没有匹配到格式，创建简单条目
        level = self._extract_level_from_text(line)
        return LogEntry(
            timestamp=None,
            level=level,
            message=line,
            location=None,
            thread_id=None,
            raw_line=line,
            line_number=line_number
        )
    
    def _create_log_entry(self, match, pattern_name: str, line: str, line_number: int) -> LogEntry:
        """根据匹配结果创建日志条目"""
        groups = match.groups()
        
        if pattern_name == "python_standard":
            # timestamp, level, location, message
            timestamp = self._parse_timestamp(groups[0])
            return LogEntry(
                timestamp=timestamp,
                level=groups[1],
                message=groups[3],
                location=groups[2],
                thread_id=None,
                raw_line=line,
                line_number=line_number
            )
        
        elif pattern_name == "simple":
            # level, message
            return LogEntry(
                timestamp=None,
                level=groups[0],
                message=groups[1],
                location=None,
                thread_id=None,
                raw_line=line,
                line_number=line_number
            )
        
        elif pattern_name == "timestamped":
            # timestamp, level, message
            timestamp = self._parse_timestamp(groups[0])
            return LogEntry(
                timestamp=timestamp,
                level=groups[1],
                message=groups[2],
                location=None,
                thread_id=None,
                raw_line=line,
                line_number=line_number
            )
        
        elif pattern_name == "app":
            # timestamp, level, message
            timestamp = self._parse_timestamp(groups[0])
            return LogEntry(
                timestamp=timestamp,
                level=groups[1],
                message=groups[2],
                location=None,
                thread_id=None,
                raw_line=line,
                line_number=line_number
            )
        
        else:
            # 默认处理
            return LogEntry(
                timestamp=None,
                level="UNKNOWN",
                message=line,
                location=None,
                thread_id=None,
                raw_line=line,
                line_number=line_number
            )
    
    def _parse_timestamp(self, timestamp_str: str) -> Optional[datetime]:
        """解析时间戳"""
        timestamp_formats = [
            "%Y-%m-%d %H:%M:%S,%f",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S.%fZ",
            "%d/%b/%Y %H:%M:%S",
        ]
        
        for fmt in timestamp_formats:
            try:
                return datetime.strptime(timestamp_str, fmt)
            except ValueError:
                continue
        
        return None
    
    def _extract_level_from_text(self, text: str) -> str:
        """从文本中提取日志级别"""
        text_upper = text.upper()
        
        for level in self.level_mapping.keys():
            if level in text_upper:
                return level
        
        # 检查错误关键词
        for keyword in self.error_keywords:
            if keyword.upper() in text_upper:
                return "ERROR"
        
        return "INFO"
    
    def analyze_logs(self, entries: List[LogEntry]) -> Dict[str, Any]:
        """分析日志条目"""
        if not entries:
            return {"error": "没有日志条目可分析"}
        
        analysis = {
            "total_entries": len(entries),
            "level_distribution": {},
            "error_entries": [],
            "time_range": {},
            "patterns": [],
            "anomalies": [],
            "insights": []
        }
        
        # 统计日志级别分布
        level_counts = {}
        error_entries = []
        timestamps = []
        
        for entry in entries:
            # 级别统计
            level = entry.level
            level_counts[level] = level_counts.get(level, 0) + 1
            
            # 错误条目收集
            if self._is_error_level(level) or self._contains_error_keywords(entry.message):
                error_entries.append(entry)
            
            # 时间戳收集
            if entry.timestamp:
                timestamps.append(entry.timestamp)
        
        analysis["level_distribution"] = level_counts
        analysis["error_entries"] = error_entries
        
        # 时间范围分析
        if timestamps:
            analysis["time_range"] = {
                "start": min(timestamps),
                "end": max(timestamps),
                "duration_minutes": (max(timestamps) - min(timestamps)).total_seconds() / 60
            }
        
        # 模式识别
        analysis["patterns"] = self._identify_patterns(entries)
        
        # 异常检测
        analysis["anomalies"] = self._detect_anomalies(entries)
        
        # 生成洞察
        analysis["insights"] = self._generate_insights(analysis)
        
        return analysis
    
    def _is_error_level(self, level: str) -> bool:
        """判断是否为错误级别"""
        error_levels = ["ERROR", "CRITICAL", "FATAL"]
        return level.upper() in error_levels
    
    def _contains_error_keywords(self, message: str) -> bool:
        """检查消息是否包含错误关键词"""
        message_lower = message.lower()
        return any(keyword in message_lower for keyword in self.error_keywords)
    
    def _identify_patterns(self, entries: List[LogEntry]) -> List[Dict[str, Any]]:
        """识别日志模式"""
        patterns = []
        
        # 重复消息模式
        message_counts = {}
        for entry in entries:
            # 简化消息（去除变量部分）
            simplified = self._simplify_message(entry.message)
            message_counts[simplified] = message_counts.get(simplified, 0) + 1
        
        # 找出重复频繁的消息
        for message, count in message_counts.items():
            if count > 5:  # 出现5次以上认为是模式
                patterns.append({
                    "type": "repeated_message",
                    "message": message,
                    "count": count,
                    "frequency": count / len(entries)
                })
        
        # 错误突发模式
        error_entries = [e for e in entries if self._is_error_level(e.level)]
        if len(error_entries) > len(entries) * 0.1:  # 错误日志超过10%
            patterns.append({
                "type": "error_burst",
                "error_count": len(error_entries),
                "error_rate": len(error_entries) / len(entries)
            })
        
        return patterns
    
    def _simplify_message(self, message: str) -> str:
        """简化日志消息，去除变量部分"""
        # 去除数字
        simplified = re.sub(r'\d+', '{num}', message)
        
        # 去除文件路径
        simplified = re.sub(r'/[^\s]+', '{path}', simplified)
        
        # 去除UUID
        simplified = re.sub(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', '{uuid}', simplified)
        
        return simplified
    
    def _detect_anomalies(self, entries: List[LogEntry]) -> List[Dict[str, Any]]:
        """检测日志异常"""
        anomalies = []
        
        # 时间间隔异常
        if len(entries) > 1:
            timestamps = [e.timestamp for e in entries if e.timestamp]
            if len(timestamps) > 1:
                intervals = []
                for i in range(1, len(timestamps)):
                    interval = (timestamps[i] - timestamps[i-1]).total_seconds()
                    intervals.append(interval)
                
                if intervals:
                    avg_interval = sum(intervals) / len(intervals)
                    # 找出异常长的时间间隔
                    for i, interval in enumerate(intervals):
                        if interval > avg_interval * 3:  # 超过平均值3倍
                            anomalies.append({
                                "type": "long_gap",
                                "interval_seconds": interval,
                                "position": i + 1
                            })
        
        # 日志级别异常
        level_counts = {}
        for entry in entries:
            level_counts[entry.level] = level_counts.get(entry.level, 0) + 1
        
        total = len(entries)
        if level_counts.get("ERROR", 0) / total > 0.2:  # 错误日志超过20%
            anomalies.append({
                "type": "high_error_rate",
                "error_rate": level_counts.get("ERROR", 0) / total
            })
        
        return anomalies
    
    def _generate_insights(self, analysis: Dict[str, Any]) -> List[str]:
        """生成分析洞察"""
        insights = []
        
        total = analysis["total_entries"]
        level_dist = analysis["level_distribution"]
        error_count = len(analysis["error_entries"])
        
        # 基本统计洞察
        insights.append(f"共分析了 {total} 条日志记录")
        
        if error_count > 0:
            error_rate = error_count / total * 100
            insights.append(f"发现 {error_count} 条错误日志 ({error_rate:.1f}%)")
        
        # 日志级别洞察
        if "ERROR" in level_dist and level_dist["ERROR"] > total * 0.1:
            insights.append("错误日志比例较高，建议重点关注")
        
        if "DEBUG" in level_dist and level_dist["DEBUG"] > total * 0.5:
            insights.append("调试日志较多，可能影响性能")
        
        # 模式洞察
        patterns = analysis["patterns"]
        for pattern in patterns:
            if pattern["type"] == "repeated_message":
                insights.append(f"发现重复消息模式: {pattern['message'][:50]}... (出现{pattern['count']}次)")
            elif pattern["type"] == "error_burst":
                insights.append(f"检测到错误突发，错误率: {pattern['error_rate']:.1%}")
        
        # 时间范围洞察
        time_range = analysis.get("time_range", {})
        if time_range:
            duration = time_range.get("duration_minutes", 0)
            if duration > 0:
                insights.append(f"日志时间跨度: {duration:.1f} 分钟")
        
        return insights
    
    def extract_stack_traces(self, entries: List[LogEntry]) -> List[Dict[str, Any]]:
        """提取堆栈跟踪信息"""
        stack_traces = []
        
        current_trace = []
        in_traceback = False
        
        for entry in entries:
            message = entry.message
            
            # 检测堆栈跟踪开始
            if "traceback" in message.lower() or "stack trace" in message.lower():
                in_traceback = True
                current_trace = [entry]
                continue
            
            # 如果在堆栈跟踪中
            if in_traceback:
                # 检测堆栈跟踪行
                if re.match(r'\s*File\s+"[^"]+",\s+line\s+\d+', message) or \
                   re.match(r'\s+at\s+', message) or \
                   message.strip().startswith("^"):
                    current_trace.append(entry)
                else:
                    # 堆栈跟踪结束
                    if len(current_trace) > 1:
                        stack_traces.append({
                            "entries": current_trace,
                            "start_line": current_trace[0].line_number,
                            "end_line": current_trace[-1].line_number
                        })
                    in_traceback = False
                    current_trace = []
        
        # 处理最后一个堆栈跟踪
        if current_trace and len(current_trace) > 1:
            stack_traces.append({
                "entries": current_trace,
                "start_line": current_trace[0].line_number,
                "end_line": current_trace[-1].line_number
            })
        
        return stack_traces