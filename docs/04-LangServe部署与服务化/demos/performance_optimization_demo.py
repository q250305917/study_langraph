#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LangServe性能优化与扩展演示

本模块演示LangServe应用的性能优化与扩展技术，包括：
1. 指标收集与监控
2. 自动扩缩容
3. 负载均衡
4. 缓存策略
5. 性能分析与优化

作者: Assistant
日期: 2024
"""

import random
import uuid
import asyncio
import json
import logging
import time
import statistics
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, Any, Optional, List, Union, Callable
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
import threading
import psutil
import aiohttp
import redis
from collections import defaultdict, deque
import numpy as np

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# 枚举类定义
class MetricType(Enum):
    """指标类型枚举"""
    LATENCY = "latency"                # 延迟
    THROUGHPUT = "throughput"          # 吞吐量
    ERROR_RATE = "error_rate"          # 错误率
    CPU_USAGE = "cpu_usage"            # CPU使用率
    MEMORY_USAGE = "memory_usage"      # 内存使用率
    DISK_IO = "disk_io"                # 磁盘IO
    NETWORK_IO = "network_io"          # 网络IO
    QUEUE_LENGTH = "queue_length"      # 队列长度
    CACHE_HIT_RATE = "cache_hit_rate"  # 缓存命中率


class ScalingDirection(Enum):
    """扩缩容方向枚举"""
    SCALE_UP = "scale_up"              # 扩容
    SCALE_DOWN = "scale_down"          # 缩容
    SCALE_OUT = "scale_out"            # 横向扩展
    SCALE_IN = "scale_in"              # 横向收缩


class LoadBalancingAlgorithm(Enum):
    """负载均衡算法枚举"""
    ROUND_ROBIN = "round_robin"        # 轮询
    WEIGHTED_ROUND_ROBIN = "weighted_round_robin"  # 加权轮询
    LEAST_CONNECTIONS = "least_connections"  # 最少连接
    LEAST_RESPONSE_TIME = "least_response_time"  # 最短响应时间
    IP_HASH = "ip_hash"                # IP哈希
    CONSISTENT_HASH = "consistent_hash"  # 一致性哈希
    RANDOM = "random"                  # 随机


class CacheStrategy(Enum):
    """缓存策略枚举"""
    LRU = "lru"                        # 最近最少使用
    LFU = "lfu"                        # 最少使用频率
    FIFO = "fifo"                      # 先进先出
    TTL = "ttl"                        # 生存时间
    WRITE_THROUGH = "write_through"    # 写穿透
    WRITE_BACK = "write_back"          # 写回
    WRITE_AROUND = "write_around"      # 写绕过


class OptimizationLevel(Enum):
    """优化级别枚举"""
    BASIC = "basic"                    # 基础优化
    INTERMEDIATE = "intermediate"      # 中级优化
    ADVANCED = "advanced"              # 高级优化
    EXPERT = "expert"                  # 专家级优化


# 数据类定义
@dataclass
class PerformanceMetric:
    """性能指标数据类"""
    name: str                          # 指标名称
    value: float                       # 指标值
    unit: str                          # 单位
    timestamp: datetime                # 时间戳
    tags: Dict[str, str] = field(default_factory=dict)  # 标签
    threshold: Optional[float] = None  # 阈值


@dataclass
class ScalingRule:
    """扩缩容规则数据类"""
    metric_type: MetricType            # 指标类型
    threshold_up: float                # 扩容阈值
    threshold_down: float              # 缩容阈值
    min_replicas: int                  # 最小副本数
    max_replicas: int                  # 最大副本数
    scale_up_cooldown: int             # 扩容冷却时间(秒)
    scale_down_cooldown: int           # 缩容冷却时间(秒)
    enabled: bool = True               # 是否启用


@dataclass
class LoadBalancerConfig:
    """负载均衡配置数据类"""
    algorithm: LoadBalancingAlgorithm  # 负载均衡算法
    health_check_interval: int         # 健康检查间隔(秒)
    health_check_timeout: int          # 健康检查超时(秒)
    max_retries: int                   # 最大重试次数
    retry_delay: float                 # 重试延迟(秒)
    sticky_sessions: bool = False      # 会话保持
    weights: Dict[str, int] = field(default_factory=dict)  # 权重配置


@dataclass
class CacheConfig:
    """缓存配置数据类"""
    strategy: CacheStrategy            # 缓存策略
    max_size: int                      # 最大缓存大小
    ttl: int                           # 生存时间(秒)
    eviction_policy: str               # 淘汰策略
    compression: bool = False          # 是否压缩
    serialization: str = "json"        # 序列化方式
    redis_config: Dict[str, Any] = field(default_factory=dict)  # Redis配置


@dataclass
class OptimizationResult:
    """优化结果数据类"""
    optimization_id: str               # 优化ID
    level: OptimizationLevel           # 优化级别
    before_metrics: Dict[str, float]   # 优化前指标
    after_metrics: Dict[str, float]    # 优化后指标
    improvements: Dict[str, float]     # 改进幅度
    recommendations: List[str]         # 建议
    timestamp: datetime                # 时间戳


# 核心组件类
class MetricsCollector:
    """指标收集器"""
    
    def __init__(self, collection_interval: int = 10):
        """初始化指标收集器"""
        self.collection_interval = collection_interval
        self.metrics_storage = defaultdict(deque)
        self.is_collecting = False
        self.collection_thread = None
        self.max_metrics_per_type = 1000
    
    def start_collection(self):
        """开始收集指标"""
        if not self.is_collecting:
            self.is_collecting = True
            self.collection_thread = threading.Thread(
                target=self._collect_loop,
                daemon=True
            )
            self.collection_thread.start()
            logger.info("指标收集已启动")
    
    def stop_collection(self):
        """停止收集指标"""
        if self.is_collecting:
            self.is_collecting = False
            if self.collection_thread:
                self.collection_thread.join(timeout=5)
            logger.info("指标收集已停止")
    
    def _collect_loop(self):
        """指标收集循环"""
        while self.is_collecting:
            try:
                # 收集系统指标
                self._collect_system_metrics()
                
                # 收集应用指标
                self._collect_application_metrics()
                
                time.sleep(self.collection_interval)
            except Exception as e:
                logger.error(f"指标收集出错: {e}")
                time.sleep(1)
    
    def _collect_system_metrics(self):
        """收集系统指标"""
        timestamp = datetime.now()
        
        # CPU使用率
        cpu_percent = psutil.cpu_percent(interval=1)
        cpu_metric = PerformanceMetric(
            name="cpu_usage",
            value=cpu_percent,
            unit="%",
            timestamp=timestamp,
            tags={"type": "system"}
        )
        self.add_metric(cpu_metric)
        
        # 内存使用率
        memory = psutil.virtual_memory()
        memory_metric = PerformanceMetric(
            name="memory_usage",
            value=memory.percent,
            unit="%",
            timestamp=timestamp,
            tags={"type": "system"}
        )
        self.add_metric(memory_metric)
        
        # 磁盘IO
        disk_io = psutil.disk_io_counters()
        if disk_io:
            disk_metric = PerformanceMetric(
                name="disk_io",
                value=disk_io.read_bytes + disk_io.write_bytes,
                unit="bytes",
                timestamp=timestamp,
                tags={"type": "system"}
            )
            self.add_metric(disk_metric)
        
        # 网络IO
        network_io = psutil.net_io_counters()
        if network_io:
            network_metric = PerformanceMetric(
                name="network_io",
                value=network_io.bytes_sent + network_io.bytes_recv,
                unit="bytes",
                timestamp=timestamp,
                tags={"type": "system"}
            )
            self.add_metric(network_metric)
    
    def _collect_application_metrics(self):
        """收集应用指标"""
        timestamp = datetime.now()
        
        # 模拟请求延迟
        latency = random.uniform(10, 200)
        latency_metric = PerformanceMetric(
            name="request_latency",
            value=latency,
            unit="ms",
            timestamp=timestamp,
            tags={"type": "application"}
        )
        self.add_metric(latency_metric)
        
        # 模拟吞吐量
        throughput = random.uniform(100, 1000)
        throughput_metric = PerformanceMetric(
            name="request_throughput",
            value=throughput,
            unit="req/s",
            timestamp=timestamp,
            tags={"type": "application"}
        )
        self.add_metric(throughput_metric)
        
        # 模拟错误率
        error_rate = random.uniform(0, 5)
        error_metric = PerformanceMetric(
            name="error_rate",
            value=error_rate,
            unit="%",
            timestamp=timestamp,
            tags={"type": "application"}
        )
        self.add_metric(error_metric)
    
    def add_metric(self, metric: PerformanceMetric):
        """添加指标"""
        self.metrics_storage[metric.name].append(metric)
        
        # 限制存储的指标数量
        if len(self.metrics_storage[metric.name]) > self.max_metrics_per_type:
            self.metrics_storage[metric.name].popleft()
    
    def get_latest_metric(self, metric_name: str) -> Optional[PerformanceMetric]:
        """获取最新指标"""
        metrics = self.metrics_storage.get(metric_name)
        if metrics:
            return metrics[-1]
        return None
    
    def get_metric_history(self, metric_name: str, duration_minutes: int = 60) -> List[PerformanceMetric]:
        """获取指标历史"""
        cutoff_time = datetime.now() - timedelta(minutes=duration_minutes)
        metrics = self.metrics_storage.get(metric_name, [])
        
        return [m for m in metrics if m.timestamp >= cutoff_time]
    
    def get_metric_statistics(self, metric_name: str, duration_minutes: int = 60) -> Dict[str, float]:
        """获取指标统计"""
        history = self.get_metric_history(metric_name, duration_minutes)
        
        if not history:
            return {}
        
        values = [m.value for m in history]
        
        return {
            "count": len(values),
            "mean": statistics.mean(values),
            "median": statistics.median(values),
            "min": min(values),
            "max": max(values),
            "std": statistics.stdev(values) if len(values) > 1 else 0,
            "p95": np.percentile(values, 95),
            "p99": np.percentile(values, 99)
        }


class PerformanceOptimizationDemo:
    """性能优化与扩展演示类"""
    
    def __init__(self):
        """初始化演示"""
        self.metrics_collector = MetricsCollector()
        self._setup_demo_components()
        print("🚀 性能优化与扩展演示初始化完成")
    
    def _setup_demo_components(self):
        """设置演示组件"""
        # 启动指标收集
        self.metrics_collector.start_collection()
        
        # 等待一些初始数据
        time.sleep(2)
    
    def demo_metrics_collection(self):
        """演示指标收集"""
        print("\n" + "="*60)
        print("📊 指标收集演示")
        print("="*60)
        
        print("\n🚀 启动指标收集...")
        self.metrics_collector.start_collection()
        
        print("⏳ 收集指标中... (10秒)")
        time.sleep(10)
        
        print("\n📈 当前指标:")
        metric_names = ["cpu_usage", "memory_usage", "request_latency", "request_throughput", "error_rate"]
        
        for metric_name in metric_names:
            latest_metric = self.metrics_collector.get_latest_metric(metric_name)
            if latest_metric:
                print(f"   📊 {metric_name}: {latest_metric.value:.2f} {latest_metric.unit}")
        
        print("\n📊 指标统计 (过去5分钟):")
        for metric_name in metric_names:
            stats = self.metrics_collector.get_metric_statistics(metric_name, 5)
            if stats:
                print(f"   📈 {metric_name}:")
                print(f"      平均值: {stats['mean']:.2f}")
                print(f"      最小值: {stats['min']:.2f}")
                print(f"      最大值: {stats['max']:.2f}")
                print(f"      P95: {stats['p95']:.2f}")
                print(f"      P99: {stats['p99']:.2f}")
    
    def cleanup(self):
        """清理资源"""
        print("\n🧹 清理演示资源...")
        self.metrics_collector.stop_collection()
        print("✅ 资源清理完成")


def interactive_demo():
    """交互式演示函数"""
    print("🚀 LangServe性能优化与扩展演示")
    print("="*60)
    
    demo = PerformanceOptimizationDemo()
    
    try:
        while True:
            print("\n📋 可用演示:")
            print("1. 指标收集演示")
            print("2. 退出")
            
            choice = input("\n请选择演示 (1-2): ").strip()
            
            if choice == "1":
                demo.demo_metrics_collection()
            elif choice == "2":
                break
            else:
                print("❌ 无效选择，请重试")
            
            input("\n按回车键继续...")
    
    except KeyboardInterrupt:
        print("\n\n👋 演示被用户中断")
    
    finally:
        demo.cleanup()


if __name__ == "__main__":
    interactive_demo()