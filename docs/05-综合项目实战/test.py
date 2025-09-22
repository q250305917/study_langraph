#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
快速测试运行脚本

简化的测试执行工具，用于快速运行各种类型的测试。

使用方法:
    python test.py                    # 运行所有测试
    python test.py unit              # 运行单元测试
    python test.py integration       # 运行集成测试
    python test.py api               # 运行API测试
    python test.py e2e               # 运行端到端测试
    python test.py performance       # 运行性能测试
    python test.py coverage          # 运行覆盖率测试
    python test.py specific path     # 运行指定路径的测试

作者: Assistant
创建时间: 2024-01-20
"""

import sys
import os
from pathlib import Path
import subprocess

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "src"))


def run_command(cmd: list, description: str) -> int:
    """运行命令并返回退出码"""
    print(f"\n=== {description} ===")
    print(f"执行命令: {' '.join(cmd)}")
    
    try:
        result = subprocess.run(cmd, cwd=project_root)
        return result.returncode
    except KeyboardInterrupt:
        print("\n测试被用户中断")
        return 130
    except Exception as e:
        print(f"\n执行命令时出错: {e}")
        return 1


def main():
    """主函数"""
    if len(sys.argv) < 2:
        test_type = "all"
    else:
        test_type = sys.argv[1].lower()
    
    # 基础pytest参数
    base_args = [
        "python", "-m", "pytest",
        "-v",
        "--tb=short",
        "--strict-markers",
        "--disable-warnings"
    ]
    
    if test_type == "unit":
        cmd = base_args + [
            "tests/test_models",
            "tests/test_services", 
            "tests/test_utils"
        ]
        description = "运行单元测试"
    
    elif test_type == "integration":
        cmd = base_args + ["tests/test_integration"]
        description = "运行集成测试"
    
    elif test_type == "api":
        cmd = base_args + ["tests/test_api"]
        description = "运行API测试"
    
    elif test_type == "e2e":
        cmd = base_args + [
            "tests/test_integration/test_e2e.py",
            "-m", "not slow"
        ]
        description = "运行端到端测试"
    
    elif test_type == "performance":
        cmd = base_args + [
            "-m", "performance",
            "tests"
        ]
        description = "运行性能测试"
    
    elif test_type == "coverage":
        cmd = base_args + [
            "--cov=src",
            "--cov-report=html",
            "--cov-report=term-missing",
            "--cov-report=xml",
            "tests"
        ]
        description = "运行覆盖率测试"
    
    elif test_type == "specific":
        if len(sys.argv) < 3:
            print("错误: 使用specific时必须指定测试路径")
            print("用法: python test.py specific <test_path>")
            sys.exit(1)
        
        test_path = sys.argv[2]
        cmd = base_args + [test_path]
        description = f"运行指定测试: {test_path}"
    
    elif test_type == "all":
        cmd = base_args + [
            "--cov=src",
            "--cov-report=html",
            "--cov-report=term-missing",
            "-m", "not slow",
            "tests"
        ]
        description = "运行所有测试"
    
    elif test_type == "quick":
        cmd = base_args + [
            "-x",  # 遇到第一个失败就停止
            "--ff",  # 先运行上次失败的测试
            "-m", "not slow and not performance",
            "tests"
        ]
        description = "快速测试（跳过慢速测试）"
    
    elif test_type == "failed":
        cmd = base_args + [
            "--lf",  # 只运行上次失败的测试
            "tests"
        ]
        description = "重新运行失败的测试"
    
    elif test_type == "help" or test_type == "-h" or test_type == "--help":
        print(__doc__)
        sys.exit(0)
    
    else:
        print(f"未知的测试类型: {test_type}")
        print("可用的测试类型: unit, integration, api, e2e, performance, coverage, specific, all, quick, failed")
        print("使用 'python test.py help' 查看详细帮助")
        sys.exit(1)
    
    # 运行测试
    exit_code = run_command(cmd, description)
    
    if exit_code == 0:
        print("\n✓ 测试完成")
    else:
        print(f"\n✗ 测试失败 (退出码: {exit_code})")
    
    sys.exit(exit_code)


if __name__ == "__main__":
    main()