#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试运行脚本

本脚本用于运行项目的所有测试，包括单元测试、集成测试和端到端测试。
支持不同的测试模式和配置选项。

作者: Assistant
创建时间: 2024-01-20
"""

import argparse
import os
import sys
import subprocess
import time
from pathlib import Path
from typing import List, Optional


class TestRunner:
    """
    测试运行器类
    
    负责执行各种类型的测试，生成报告，管理测试环境
    """
    
    def __init__(self):
        """初始化测试运行器"""
        self.project_root = Path(__file__).parent
        self.tests_dir = self.project_root / "tests"
        self.reports_dir = self.project_root / "reports"
        self.logs_dir = self.tests_dir / "logs"
        
        # 确保目录存在
        self.reports_dir.mkdir(exist_ok=True)
        self.logs_dir.mkdir(exist_ok=True)
        
        # 基础pytest命令
        self.base_cmd = ["python", "-m", "pytest"]
        
    def run_command(self, cmd: List[str], description: str) -> bool:
        """
        执行命令
        
        Args:
            cmd: 要执行的命令列表
            description: 命令描述
            
        Returns:
            bool: 命令是否执行成功
        """
        print(f"\n{'='*60}")
        print(f"执行: {description}")
        print(f"命令: {' '.join(cmd)}")
        print(f"{'='*60}")
        
        start_time = time.time()
        
        try:
            result = subprocess.run(
                cmd,
                cwd=self.project_root,
                check=True,
                capture_output=False
            )
            
            end_time = time.time()
            duration = end_time - start_time
            
            print(f"\n✅ {description} 执行成功 (耗时: {duration:.2f}秒)")
            return True
            
        except subprocess.CalledProcessError as e:
            end_time = time.time()
            duration = end_time - start_time
            
            print(f"\n❌ {description} 执行失败 (耗时: {duration:.2f}秒)")
            print(f"错误代码: {e.returncode}")
            return False
            
        except KeyboardInterrupt:
            print(f"\n⚠️ {description} 被用户中断")
            return False
            
    def run_unit_tests(self, verbose: bool = False) -> bool:
        """
        运行单元测试
        
        Args:
            verbose: 是否显示详细输出
            
        Returns:
            bool: 测试是否通过
        """
        cmd = self.base_cmd + [
            "-m", "unit",
            "--tb=short",
            "--durations=10"
        ]
        
        if verbose:
            cmd.append("-v")
            
        return self.run_command(cmd, "单元测试")
        
    def run_integration_tests(self, verbose: bool = False) -> bool:
        """
        运行集成测试
        
        Args:
            verbose: 是否显示详细输出
            
        Returns:
            bool: 测试是否通过
        """
        cmd = self.base_cmd + [
            "-m", "integration",
            "--tb=short",
            "--durations=10"
        ]
        
        if verbose:
            cmd.append("-v")
            
        return self.run_command(cmd, "集成测试")
        
    def run_e2e_tests(self, verbose: bool = False) -> bool:
        """
        运行端到端测试
        
        Args:
            verbose: 是否显示详细输出
            
        Returns:
            bool: 测试是否通过
        """
        cmd = self.base_cmd + [
            "-m", "e2e",
            "--tb=long",
            "--durations=20",
            "--maxfail=3"
        ]
        
        if verbose:
            cmd.append("-v")
            
        return self.run_command(cmd, "端到端测试")
        
    def run_performance_tests(self, verbose: bool = False) -> bool:
        """
        运行性能测试
        
        Args:
            verbose: 是否显示详细输出
            
        Returns:
            bool: 测试是否通过
        """
        cmd = self.base_cmd + [
            "-m", "performance",
            "--tb=short",
            "--durations=30",
            "--benchmark-only",
            "--benchmark-sort=mean",
            f"--benchmark-json={self.reports_dir}/benchmark.json"
        ]
        
        if verbose:
            cmd.append("-v")
            
        return self.run_command(cmd, "性能测试")
        
    def run_coverage_tests(self, min_coverage: int = 80) -> bool:
        """
        运行覆盖率测试
        
        Args:
            min_coverage: 最小覆盖率要求
            
        Returns:
            bool: 测试是否通过
        """
        cmd = self.base_cmd + [
            "--cov=src",
            "--cov-report=html:htmlcov",
            "--cov-report=term-missing",
            "--cov-report=xml",
            f"--cov-fail-under={min_coverage}",
            "--tb=short"
        ]
        
        return self.run_command(cmd, f"覆盖率测试 (最小覆盖率: {min_coverage}%)")
        
    def run_module_tests(self, module: str, verbose: bool = False) -> bool:
        """
        运行特定模块测试
        
        Args:
            module: 模块名称
            verbose: 是否显示详细输出
            
        Returns:
            bool: 测试是否通过
        """
        cmd = self.base_cmd + [
            "-m", module,
            "--tb=short",
            "--durations=10"
        ]
        
        if verbose:
            cmd.append("-v")
            
        return self.run_command(cmd, f"{module}模块测试")
        
    def run_specific_test(self, test_path: str, verbose: bool = False) -> bool:
        """
        运行特定测试文件或测试函数
        
        Args:
            test_path: 测试路径
            verbose: 是否显示详细输出
            
        Returns:
            bool: 测试是否通过
        """
        cmd = self.base_cmd + [
            test_path,
            "--tb=long"
        ]
        
        if verbose:
            cmd.append("-v")
            
        return self.run_command(cmd, f"特定测试: {test_path}")
        
    def run_failed_tests(self, verbose: bool = False) -> bool:
        """
        重新运行失败的测试
        
        Args:
            verbose: 是否显示详细输出
            
        Returns:
            bool: 测试是否通过
        """
        cmd = self.base_cmd + [
            "--lf",  # last failed
            "--tb=long"
        ]
        
        if verbose:
            cmd.append("-v")
            
        return self.run_command(cmd, "重新运行失败的测试")
        
    def run_changed_tests(self, verbose: bool = False) -> bool:
        """
        运行变更相关的测试
        
        Args:
            verbose: 是否显示详细输出
            
        Returns:
            bool: 测试是否通过
        """
        cmd = self.base_cmd + [
            "--testmon",
            "--tb=short"
        ]
        
        if verbose:
            cmd.append("-v")
            
        return self.run_command(cmd, "运行变更相关的测试")
        
    def run_parallel_tests(self, workers: Optional[int] = None, verbose: bool = False) -> bool:
        """
        并行运行测试
        
        Args:
            workers: 工作进程数量
            verbose: 是否显示详细输出
            
        Returns:
            bool: 测试是否通过
        """
        cmd = self.base_cmd + [
            "-n", str(workers) if workers else "auto",
            "--tb=short",
            "--durations=10"
        ]
        
        if verbose:
            cmd.append("-v")
            
        return self.run_command(cmd, f"并行测试 (工作进程: {workers or 'auto'})")
        
    def run_smoke_tests(self, verbose: bool = False) -> bool:
        """
        运行冒烟测试
        
        Args:
            verbose: 是否显示详细输出
            
        Returns:
            bool: 测试是否通过
        """
        cmd = self.base_cmd + [
            "-m", "smoke or critical",
            "--tb=short",
            "--maxfail=1"
        ]
        
        if verbose:
            cmd.append("-v")
            
        return self.run_command(cmd, "冒烟测试")
        
    def run_regression_tests(self, verbose: bool = False) -> bool:
        """
        运行回归测试
        
        Args:
            verbose: 是否显示详细输出
            
        Returns:
            bool: 测试是否通过
        """
        cmd = self.base_cmd + [
            "-m", "regression",
            "--tb=short",
            "--durations=20"
        ]
        
        if verbose:
            cmd.append("-v")
            
        return self.run_command(cmd, "回归测试")
        
    def run_security_tests(self, verbose: bool = False) -> bool:
        """
        运行安全测试
        
        Args:
            verbose: 是否显示详细输出
            
        Returns:
            bool: 测试是否通过
        """
        cmd = self.base_cmd + [
            "-m", "security",
            "--tb=long",
            "--durations=15"
        ]
        
        if verbose:
            cmd.append("-v")
            
        return self.run_command(cmd, "安全测试")
        
    def run_all_tests(self, verbose: bool = False) -> bool:
        """
        运行所有测试
        
        Args:
            verbose: 是否显示详细输出
            
        Returns:
            bool: 测试是否通过
        """
        cmd = self.base_cmd + [
            "--tb=short",
            "--durations=20",
            "--cov=src",
            "--cov-report=html:htmlcov",
            "--cov-report=term-missing"
        ]
        
        if verbose:
            cmd.append("-v")
            
        return self.run_command(cmd, "所有测试")
        
    def generate_report(self) -> None:
        """
        生成测试报告
        """
        print("\n📊 生成测试报告...")
        
        # HTML覆盖率报告
        if (self.project_root / "htmlcov" / "index.html").exists():
            print(f"📄 HTML覆盖率报告: {self.project_root}/htmlcov/index.html")
            
        # XML覆盖率报告
        if (self.project_root / "coverage.xml").exists():
            print(f"📄 XML覆盖率报告: {self.project_root}/coverage.xml")
            
        # 基准测试报告
        benchmark_file = self.reports_dir / "benchmark.json"
        if benchmark_file.exists():
            print(f"📄 基准测试报告: {benchmark_file}")
            
        # 测试日志
        log_file = self.logs_dir / "pytest.log"
        if log_file.exists():
            print(f"📄 测试日志: {log_file}")
            
    def clean_cache(self) -> None:
        """
        清理测试缓存
        """
        print("\n🧹 清理测试缓存...")
        
        cache_dirs = [
            self.tests_dir / ".pytest_cache",
            self.project_root / ".coverage",
            self.project_root / "htmlcov",
            self.project_root / "coverage.xml",
            self.tests_dir / ".testmondata"
        ]
        
        for cache_dir in cache_dirs:
            if cache_dir.exists():
                if cache_dir.is_dir():
                    import shutil
                    shutil.rmtree(cache_dir)
                    print(f"🗑️ 删除目录: {cache_dir}")
                else:
                    cache_dir.unlink()
                    print(f"🗑️ 删除文件: {cache_dir}")
                    
        print("✅ 缓存清理完成")
        
    def check_environment(self) -> bool:
        """
        检查测试环境
        
        Returns:
            bool: 环境是否正常
        """
        print("\n🔍 检查测试环境...")
        
        # 检查Python版本
        python_version = sys.version_info
        if python_version < (3, 8):
            print(f"❌ Python版本过低: {python_version.major}.{python_version.minor}")
            print("   需要Python 3.8或更高版本")
            return False
        else:
            print(f"✅ Python版本: {python_version.major}.{python_version.minor}.{python_version.micro}")
            
        # 检查必要的包
        required_packages = [
            "pytest",
            "pytest-asyncio",
            "pytest-cov",
            "pytest-xdist",
            "pytest-mock"
        ]
        
        missing_packages = []
        for package in required_packages:
            try:
                __import__(package.replace("-", "_"))
                print(f"✅ {package}")
            except ImportError:
                print(f"❌ {package} (未安装)")
                missing_packages.append(package)
                
        if missing_packages:
            print(f"\n请安装缺失的包: pip install {' '.join(missing_packages)}")
            return False
            
        # 检查测试目录
        if not self.tests_dir.exists():
            print(f"❌ 测试目录不存在: {self.tests_dir}")
            return False
        else:
            print(f"✅ 测试目录: {self.tests_dir}")
            
        print("✅ 环境检查通过")
        return True


def main():
    """
    主函数
    
    解析命令行参数并执行相应的测试
    """
    parser = argparse.ArgumentParser(
        description="智能文档问答系统测试运行器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s --unit                    # 运行单元测试
  %(prog)s --integration             # 运行集成测试
  %(prog)s --e2e                     # 运行端到端测试
  %(prog)s --performance             # 运行性能测试
  %(prog)s --coverage                # 运行覆盖率测试
  %(prog)s --module user             # 运行用户模块测试
  %(prog)s --test tests/test_api.py  # 运行特定测试文件
  %(prog)s --failed                  # 重新运行失败的测试
  %(prog)s --smoke                   # 运行冒烟测试
  %(prog)s --all                     # 运行所有测试
  %(prog)s --clean                   # 清理测试缓存
  %(prog)s --check                   # 检查测试环境
        """
    )
    
    # 测试类型选项
    test_group = parser.add_mutually_exclusive_group()
    test_group.add_argument("--unit", action="store_true", help="运行单元测试")
    test_group.add_argument("--integration", action="store_true", help="运行集成测试")
    test_group.add_argument("--e2e", action="store_true", help="运行端到端测试")
    test_group.add_argument("--performance", action="store_true", help="运行性能测试")
    test_group.add_argument("--coverage", action="store_true", help="运行覆盖率测试")
    test_group.add_argument("--smoke", action="store_true", help="运行冒烟测试")
    test_group.add_argument("--regression", action="store_true", help="运行回归测试")
    test_group.add_argument("--security", action="store_true", help="运行安全测试")
    test_group.add_argument("--all", action="store_true", help="运行所有测试")
    test_group.add_argument("--failed", action="store_true", help="重新运行失败的测试")
    test_group.add_argument("--changed", action="store_true", help="运行变更相关的测试")
    
    # 特定测试选项
    parser.add_argument("--module", type=str, help="运行特定模块测试")
    parser.add_argument("--test", type=str, help="运行特定测试文件或函数")
    
    # 执行选项
    parser.add_argument("-v", "--verbose", action="store_true", help="显示详细输出")
    parser.add_argument("-j", "--workers", type=int, help="并行工作进程数量")
    parser.add_argument("--min-coverage", type=int, default=80, help="最小覆盖率要求")
    
    # 工具选项
    parser.add_argument("--clean", action="store_true", help="清理测试缓存")
    parser.add_argument("--check", action="store_true", help="检查测试环境")
    parser.add_argument("--report", action="store_true", help="生成测试报告")
    
    args = parser.parse_args()
    
    # 创建测试运行器
    runner = TestRunner()
    
    # 处理工具选项
    if args.clean:
        runner.clean_cache()
        return
        
    if args.check:
        success = runner.check_environment()
        sys.exit(0 if success else 1)
        
    if args.report:
        runner.generate_report()
        return
        
    # 检查环境
    if not runner.check_environment():
        print("\n❌ 环境检查失败，请修复后重试")
        sys.exit(1)
        
    # 执行测试
    success = False
    
    try:
        if args.unit:
            success = runner.run_unit_tests(args.verbose)
        elif args.integration:
            success = runner.run_integration_tests(args.verbose)
        elif args.e2e:
            success = runner.run_e2e_tests(args.verbose)
        elif args.performance:
            success = runner.run_performance_tests(args.verbose)
        elif args.coverage:
            success = runner.run_coverage_tests(args.min_coverage)
        elif args.smoke:
            success = runner.run_smoke_tests(args.verbose)
        elif args.regression:
            success = runner.run_regression_tests(args.verbose)
        elif args.security:
            success = runner.run_security_tests(args.verbose)
        elif args.all:
            success = runner.run_all_tests(args.verbose)
        elif args.failed:
            success = runner.run_failed_tests(args.verbose)
        elif args.changed:
            success = runner.run_changed_tests(args.verbose)
        elif args.module:
            success = runner.run_module_tests(args.module, args.verbose)
        elif args.test:
            success = runner.run_specific_test(args.test, args.verbose)
        elif args.workers:
            success = runner.run_parallel_tests(args.workers, args.verbose)
        else:
            # 默认运行所有测试
            success = runner.run_all_tests(args.verbose)
            
    except KeyboardInterrupt:
        print("\n⚠️ 测试被用户中断")
        sys.exit(130)
        
    # 生成报告
    runner.generate_report()
    
    # 退出
    if success:
        print("\n🎉 测试执行成功！")
        sys.exit(0)
    else:
        print("\n💥 测试执行失败！")
        sys.exit(1)


if __name__ == "__main__":
    main()