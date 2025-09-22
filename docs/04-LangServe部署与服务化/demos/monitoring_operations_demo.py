#!/usr/bin/env python3
"""
LangServe监控与运维演示

本模块演示LangServe应用的监控、日志、告警、运维等功能，
包括指标收集、日志管理、告警系统、健康检查、故障排除等。

作者: Assistant
创建时间: 2024
"""

import asyncio
import json
import logging
import time
from datetime import datetime, timedelta
from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Callable
from abc import ABC, abstractmethod
import random
import threading
from collections import defaultdict, deque


class MetricType(Enum):
    """指标类型枚举"""
    COUNTER = "counter"  # 计数器
    GAUGE = "gauge"      # 仪表盘
    HISTOGRAM = "histogram"  # 直方图
    SUMMARY = "summary"  # 摘要


class AlertLevel(Enum):
    """告警级别枚举"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class ServiceStatus(Enum):
    """服务状态枚举"""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    DOWN = "down"


@dataclass
class Metric:
    """指标数据类"""
    name: str
    value: float
    metric_type: MetricType
    labels: Dict[str, str] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)
    description: str = ""


@dataclass
class Alert:
    """告警数据类"""
    id: str
    title: str
    description: str
    level: AlertLevel
    service: str
    metric: str
    threshold: float
    current_value: float
    timestamp: datetime = field(default_factory=datetime.now)
    resolved: bool = False
    resolved_at: Optional[datetime] = None


@dataclass
class HealthCheck:
    """健康检查数据类"""
    service: str
    status: ServiceStatus
    response_time: float
    error_message: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)
    details: Dict[str, Any] = field(default_factory=dict)


class MetricsCollector:
    """指标收集器类"""
    
    def __init__(self):
        """初始化指标收集器"""
        self.metrics: Dict[str, List[Metric]] = defaultdict(list)
        self.running = False
        self.collection_interval = 5  # 秒
        
    def start_collection(self):
        """开始指标收集"""
        self.running = True
        threading.Thread(target=self._collect_loop, daemon=True).start()
        
    def stop_collection(self):
        """停止指标收集"""
        self.running = False
        
    def _collect_loop(self):
        """指标收集循环"""
        while self.running:
            self._collect_system_metrics()
            self._collect_application_metrics()
            time.sleep(self.collection_interval)
            
    def _collect_system_metrics(self):
        """收集系统指标"""
        # 模拟系统指标收集
        cpu_usage = random.uniform(10, 90)
        memory_usage = random.uniform(20, 80)
        disk_usage = random.uniform(30, 70)
        
        self.record_metric("system_cpu_usage", cpu_usage, MetricType.GAUGE)
        self.record_metric("system_memory_usage", memory_usage, MetricType.GAUGE)
        self.record_metric("system_disk_usage", disk_usage, MetricType.GAUGE)
        
    def _collect_application_metrics(self):
        """收集应用指标"""
        # 模拟应用指标收集
        request_count = random.randint(10, 100)
        response_time = random.uniform(50, 500)
        error_rate = random.uniform(0, 5)
        
        self.record_metric("app_request_count", request_count, MetricType.COUNTER)
        self.record_metric("app_response_time", response_time, MetricType.HISTOGRAM)
        self.record_metric("app_error_rate", error_rate, MetricType.GAUGE)
        
    def record_metric(self, name: str, value: float, metric_type: MetricType, 
                     labels: Dict[str, str] = None):
        """记录指标"""
        metric = Metric(
            name=name,
            value=value,
            metric_type=metric_type,
            labels=labels or {}
        )
        self.metrics[name].append(metric)
        
        # 保持最近1000个数据点
        if len(self.metrics[name]) > 1000:
            self.metrics[name] = self.metrics[name][-1000:]
            
    def get_metrics(self, name: str = None) -> Dict[str, List[Metric]]:
        """获取指标数据"""
        if name:
            return {name: self.metrics.get(name, [])}
        return dict(self.metrics)
        
    def get_latest_metric(self, name: str) -> Optional[Metric]:
        """获取最新指标值"""
        if name in self.metrics and self.metrics[name]:
            return self.metrics[name][-1]
        return None


class AlertManager:
    """告警管理器类"""
    
    def __init__(self, metrics_collector: MetricsCollector):
        """初始化告警管理器"""
        self.metrics_collector = metrics_collector
        self.alerts: List[Alert] = []
        self.rules: List[Dict] = []
        self.running = False
        self.check_interval = 10  # 秒
        
    def add_alert_rule(self, metric_name: str, threshold: float, 
                      level: AlertLevel, condition: str = ">"):
        """添加告警规则"""
        rule = {
            "metric_name": metric_name,
            "threshold": threshold,
            "level": level,
            "condition": condition
        }
        self.rules.append(rule)
        
    def start_monitoring(self):
        """开始监控"""
        self.running = True
        threading.Thread(target=self._monitor_loop, daemon=True).start()
        
    def stop_monitoring(self):
        """停止监控"""
        self.running = False
        
    def _monitor_loop(self):
        """监控循环"""
        while self.running:
            self._check_alerts()
            time.sleep(self.check_interval)
            
    def _check_alerts(self):
        """检查告警"""
        for rule in self.rules:
            metric = self.metrics_collector.get_latest_metric(rule["metric_name"])
            if metric:
                self._evaluate_rule(rule, metric)
                
    def _evaluate_rule(self, rule: Dict, metric: Metric):
        """评估告警规则"""
        condition = rule["condition"]
        threshold = rule["threshold"]
        value = metric.value
        
        triggered = False
        if condition == ">" and value > threshold:
            triggered = True
        elif condition == "<" and value < threshold:
            triggered = True
        elif condition == ">=" and value >= threshold:
            triggered = True
        elif condition == "<=" and value <= threshold:
            triggered = True
            
        if triggered:
            self._create_alert(rule, metric)
            
    def _create_alert(self, rule: Dict, metric: Metric):
        """创建告警"""
        alert_id = f"{rule['metric_name']}_{int(time.time())}"
        
        # 检查是否已存在相同告警
        existing_alert = next(
            (a for a in self.alerts 
             if a.metric == rule["metric_name"] and not a.resolved),
            None
        )
        
        if not existing_alert:
            alert = Alert(
                id=alert_id,
                title=f"{rule['metric_name']} 告警",
                description=f"{rule['metric_name']} 当前值 {metric.value} 超过阈值 {rule['threshold']}",
                level=rule["level"],
                service="langserve",
                metric=rule["metric_name"],
                threshold=rule["threshold"],
                current_value=metric.value
            )
            self.alerts.append(alert)
            
    def get_active_alerts(self) -> List[Alert]:
        """获取活跃告警"""
        return [alert for alert in self.alerts if not alert.resolved]
        
    def resolve_alert(self, alert_id: str):
        """解决告警"""
        for alert in self.alerts:
            if alert.id == alert_id:
                alert.resolved = True
                alert.resolved_at = datetime.now()
                break


class HealthChecker:
    """健康检查器类"""
    
    def __init__(self):
        """初始化健康检查器"""
        self.checks: List[HealthCheck] = []
        self.running = False
        self.check_interval = 30  # 秒
        
    def start_health_checks(self):
        """开始健康检查"""
        self.running = True
        threading.Thread(target=self._health_check_loop, daemon=True).start()
        
    def stop_health_checks(self):
        """停止健康检查"""
        self.running = False
        
    def _health_check_loop(self):
        """健康检查循环"""
        while self.running:
            self._perform_health_checks()
            time.sleep(self.check_interval)
            
    def _perform_health_checks(self):
        """执行健康检查"""
        services = ["api", "database", "cache", "queue"]
        
        for service in services:
            check = self._check_service_health(service)
            self.checks.append(check)
            
        # 保持最近100个检查结果
        if len(self.checks) > 100:
            self.checks = self.checks[-100:]
            
    def _check_service_health(self, service: str) -> HealthCheck:
        """检查服务健康状态"""
        start_time = time.time()
        
        # 模拟健康检查
        success_rate = random.uniform(0.8, 1.0)
        response_time = random.uniform(10, 200)
        
        if success_rate > 0.95:
            status = ServiceStatus.HEALTHY
            error_message = None
        elif success_rate > 0.8:
            status = ServiceStatus.DEGRADED
            error_message = "服务性能下降"
        else:
            status = ServiceStatus.UNHEALTHY
            error_message = "服务异常"
            
        return HealthCheck(
            service=service,
            status=status,
            response_time=response_time,
            error_message=error_message,
            details={
                "success_rate": success_rate,
                "endpoint": f"http://{service}.example.com/health"
            }
        )
        
    def get_service_status(self, service: str = None) -> Dict[str, ServiceStatus]:
        """获取服务状态"""
        if not self.checks:
            return {}
            
        latest_checks = {}
        for check in reversed(self.checks):
            if check.service not in latest_checks:
                latest_checks[check.service] = check.status
                
        if service:
            return {service: latest_checks.get(service, ServiceStatus.DOWN)}
        return latest_checks


class LogManager:
    """日志管理器类"""
    
    def __init__(self):
        """初始化日志管理器"""
        self.setup_logging()
        self.log_buffer = deque(maxlen=1000)
        
    def setup_logging(self):
        """设置日志配置"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.StreamHandler(),
                logging.FileHandler('langserve.log')
            ]
        )
        self.logger = logging.getLogger('langserve')
        
    def log_request(self, method: str, path: str, status_code: int, 
                   response_time: float):
        """记录请求日志"""
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "type": "request",
            "method": method,
            "path": path,
            "status_code": status_code,
            "response_time": response_time
        }
        
        self.log_buffer.append(log_entry)
        self.logger.info(f"{method} {path} {status_code} {response_time}ms")
        
    def log_error(self, error: Exception, context: Dict[str, Any] = None):
        """记录错误日志"""
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "type": "error",
            "error": str(error),
            "error_type": type(error).__name__,
            "context": context or {}
        }
        
        self.log_buffer.append(log_entry)
        self.logger.error(f"Error: {error}", exc_info=True)
        
    def get_logs(self, log_type: str = None, limit: int = 100) -> List[Dict]:
        """获取日志"""
        logs = list(self.log_buffer)
        
        if log_type:
            logs = [log for log in logs if log.get("type") == log_type]
            
        return logs[-limit:]


class MonitoringOperationsDemo:
    """监控与运维演示类"""
    
    def __init__(self):
        """初始化演示"""
        self.metrics_collector = MetricsCollector()
        self.alert_manager = AlertManager(self.metrics_collector)
        self.health_checker = HealthChecker()
        self.log_manager = LogManager()
        self.setup_alert_rules()
        
    def setup_alert_rules(self):
        """设置告警规则"""
        # CPU使用率告警
        self.alert_manager.add_alert_rule(
            "system_cpu_usage", 80.0, AlertLevel.WARNING
        )
        self.alert_manager.add_alert_rule(
            "system_cpu_usage", 90.0, AlertLevel.CRITICAL
        )
        
        # 内存使用率告警
        self.alert_manager.add_alert_rule(
            "system_memory_usage", 85.0, AlertLevel.WARNING
        )
        
        # 响应时间告警
        self.alert_manager.add_alert_rule(
            "app_response_time", 300.0, AlertLevel.WARNING
        )
        
        # 错误率告警
        self.alert_manager.add_alert_rule(
            "app_error_rate", 3.0, AlertLevel.ERROR
        )
        
    def start_monitoring(self):
        """启动监控系统"""
        print("🚀 启动监控系统...")
        
        self.metrics_collector.start_collection()
        self.alert_manager.start_monitoring()
        self.health_checker.start_health_checks()
        
        print("✅ 监控系统已启动")
        
    def stop_monitoring(self):
        """停止监控系统"""
        print("🛑 停止监控系统...")
        
        self.metrics_collector.stop_collection()
        self.alert_manager.stop_monitoring()
        self.health_checker.stop_health_checks()
        
        print("✅ 监控系统已停止")
        
    def demo_metrics_collection(self):
        """演示指标收集"""
        print("\n📊 指标收集演示")
        print("=" * 50)
        
        # 启动指标收集
        self.metrics_collector.start_collection()
        
        # 等待收集一些数据
        print("⏳ 收集指标数据中...")
        time.sleep(8)
        
        # 显示收集的指标
        metrics = self.metrics_collector.get_metrics()
        
        for metric_name, metric_list in metrics.items():
            if metric_list:
                latest = metric_list[-1]
                print(f"📈 {metric_name}: {latest.value:.2f} ({latest.metric_type.value})")
                
        self.metrics_collector.stop_collection()
        
    def demo_alert_system(self):
        """演示告警系统"""
        print("\n🚨 告警系统演示")
        print("=" * 50)
        
        # 启动监控
        self.metrics_collector.start_collection()
        self.alert_manager.start_monitoring()
        
        # 模拟高CPU使用率
        print("⚠️ 模拟高CPU使用率...")
        self.metrics_collector.record_metric(
            "system_cpu_usage", 95.0, MetricType.GAUGE
        )
        
        # 等待告警检查
        time.sleep(2)
        
        # 显示告警
        alerts = self.alert_manager.get_active_alerts()
        if alerts:
            print(f"🔔 发现 {len(alerts)} 个告警:")
            for alert in alerts:
                print(f"  - {alert.title} ({alert.level.value})")
                print(f"    {alert.description}")
        else:
            print("✅ 暂无告警")
            
        # 停止监控
        self.metrics_collector.stop_collection()
        self.alert_manager.stop_monitoring()
        
    def demo_health_checks(self):
        """演示健康检查"""
        print("\n💚 健康检查演示")
        print("=" * 50)
        
        # 启动健康检查
        self.health_checker.start_health_checks()
        
        # 等待检查完成
        print("⏳ 执行健康检查中...")
        time.sleep(3)
        
        # 显示服务状态
        status = self.health_checker.get_service_status()
        
        print("🏥 服务健康状态:")
        for service, service_status in status.items():
            status_emoji = {
                ServiceStatus.HEALTHY: "✅",
                ServiceStatus.DEGRADED: "⚠️",
                ServiceStatus.UNHEALTHY: "❌",
                ServiceStatus.DOWN: "🔴"
            }
            print(f"  {status_emoji.get(service_status, '❓')} {service}: {service_status.value}")
            
        self.health_checker.stop_health_checks()
        
    def demo_log_management(self):
        """演示日志管理"""
        print("\n📝 日志管理演示")
        print("=" * 50)
        
        # 模拟一些日志
        self.log_manager.log_request("GET", "/api/chat", 200, 150.5)
        self.log_manager.log_request("POST", "/api/generate", 200, 320.8)
        self.log_manager.log_request("GET", "/api/status", 500, 50.2)
        
        try:
            raise ValueError("模拟错误")
        except Exception as e:
            self.log_manager.log_error(e, {"user_id": "12345", "action": "generate"})
            
        # 显示日志
        print("📋 最近的请求日志:")
        request_logs = self.log_manager.get_logs("request", 5)
        for log in request_logs:
            print(f"  {log['timestamp'][:19]} - {log['method']} {log['path']} - {log['status_code']} - {log['response_time']}ms")
            
        print("\n❌ 最近的错误日志:")
        error_logs = self.log_manager.get_logs("error", 5)
        for log in error_logs:
            print(f"  {log['timestamp'][:19]} - {log['error_type']}: {log['error']}")
            
    def demo_dashboard_view(self):
        """演示监控面板视图"""
        print("\n📊 监控面板演示")
        print("=" * 50)
        
        # 启动所有监控组件
        self.start_monitoring()
        
        # 等待数据收集
        time.sleep(5)
        
        # 显示综合监控面板
        print("\n🎛️ 系统监控面板")
        print("-" * 30)
        
        # 系统指标
        cpu_metric = self.metrics_collector.get_latest_metric("system_cpu_usage")
        memory_metric = self.metrics_collector.get_latest_metric("system_memory_usage")
        
        if cpu_metric and memory_metric:
            print(f"💻 CPU使用率: {cpu_metric.value:.1f}%")
            print(f"🧠 内存使用率: {memory_metric.value:.1f}%")
            
        # 应用指标
        response_time = self.metrics_collector.get_latest_metric("app_response_time")
        error_rate = self.metrics_collector.get_latest_metric("app_error_rate")
        
        if response_time and error_rate:
            print(f"⚡ 响应时间: {response_time.value:.1f}ms")
            print(f"🚫 错误率: {error_rate.value:.2f}%")
            
        # 服务状态
        print("\n🏥 服务状态:")
        status = self.health_checker.get_service_status()
        for service, service_status in status.items():
            print(f"  • {service}: {service_status.value}")
            
        # 活跃告警
        alerts = self.alert_manager.get_active_alerts()
        print(f"\n🚨 活跃告警: {len(alerts)} 个")
        
        self.stop_monitoring()
        
    def demo_troubleshooting(self):
        """演示故障排除"""
        print("\n🔧 故障排除演示")
        print("=" * 50)
        
        print("🔍 故障排除步骤:")
        print("1. 检查服务状态")
        print("2. 查看系统指标")
        print("3. 分析错误日志")
        print("4. 检查告警历史")
        print("5. 执行修复操作")
        
        # 模拟故障场景
        print("\n⚠️ 发现问题: 响应时间过长")
        
        # 检查相关指标
        self.metrics_collector.record_metric(
            "app_response_time", 450.0, MetricType.HISTOGRAM
        )
        
        print("📊 相关指标分析:")
        print("  - 响应时间: 450ms (正常: <300ms)")
        print("  - CPU使用率: 85% (偏高)")
        print("  - 内存使用率: 78% (正常)")
        
        print("\n💡 建议修复措施:")
        print("  1. 增加服务实例数量")
        print("  2. 优化数据库查询")
        print("  3. 启用缓存机制")
        print("  4. 检查网络连接")


def interactive_demo():
    """交互式演示函数"""
    demo = MonitoringOperationsDemo()
    
    while True:
        print("\n" + "=" * 60)
        print("🔍 LangServe监控与运维演示")
        print("=" * 60)
        print("1. 📊 指标收集演示")
        print("2. 🚨 告警系统演示")
        print("3. 💚 健康检查演示")
        print("4. 📝 日志管理演示")
        print("5. 📊 监控面板演示")
        print("6. 🔧 故障排除演示")
        print("0. 退出")
        
        choice = input("\n请选择演示项目 (0-6): ").strip()
        
        if choice == "0":
            print("👋 感谢使用LangServe监控与运维演示！")
            break
        elif choice == "1":
            demo.demo_metrics_collection()
        elif choice == "2":
            demo.demo_alert_system()
        elif choice == "3":
            demo.demo_health_checks()
        elif choice == "4":
            demo.demo_log_management()
        elif choice == "5":
            demo.demo_dashboard_view()
        elif choice == "6":
            demo.demo_troubleshooting()
        else:
            print("❌ 无效选择，请重试")
            
        input("\n按回车键继续...")


if __name__ == "__main__":
    interactive_demo()