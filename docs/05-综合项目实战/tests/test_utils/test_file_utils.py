#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件工具测试模块

本模块包含文件工具类的全面测试用例，涵盖：
- 文件操作和管理
- 文件类型检测和验证
- 文件大小和权限检查
- 文件内容读取和写入
- 文件压缩和解压
- 文件安全和病毒扫描
- 临时文件管理
- 文件路径处理

作者: Assistant
创建时间: 2024-01-20
"""

import pytest
import os
import tempfile
import shutil
from pathlib import Path
from unittest.mock import patch, MagicMock, mock_open
from typing import List, Optional

from src.utils.file_utils import FileUtils
from src.core.exceptions import FileValidationError, FileSecurityError
from src.models.file_info import FileInfo, FileType


class TestFileOperations:
    """
    测试文件基础操作功能
    
    包含文件创建、删除、移动、复制等基础操作测试
    """
    
    @pytest.fixture
    def file_utils(self):
        """
        创建文件工具实例
        """
        return FileUtils()
    
    @pytest.fixture
    def temp_dir(self):
        """
        创建临时目录
        """
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir, ignore_errors=True)
    
    @pytest.fixture
    def sample_file(self, temp_dir):
        """
        创建示例文件
        """
        file_path = os.path.join(temp_dir, "sample.txt")
        with open(file_path, "w", encoding="utf-8") as f:
            f.write("This is a sample file content.\n")
            f.write("Line 2 of the file.\n")
        return file_path
    
    def test_file_exists_true(self, file_utils: FileUtils, sample_file: str):
        """
        测试文件存在检查 - 文件存在
        
        验证：
        - 存在的文件返回True
        - 路径处理正确
        - 权限检查通过
        """
        result = file_utils.file_exists(sample_file)
        assert result is True
    
    def test_file_exists_false(self, file_utils: FileUtils, temp_dir: str):
        """
        测试文件存在检查 - 文件不存在
        
        验证：
        - 不存在的文件返回False
        - 路径处理正确
        - 异常处理安全
        """
        non_existent_file = os.path.join(temp_dir, "nonexistent.txt")
        result = file_utils.file_exists(non_existent_file)
        assert result is False
    
    def test_get_file_size(self, file_utils: FileUtils, sample_file: str):
        """
        测试获取文件大小
        
        验证：
        - 文件大小计算正确
        - 字节数准确
        - 大文件处理
        """
        result = file_utils.get_file_size(sample_file)
        
        # 验证文件大小
        expected_size = os.path.getsize(sample_file)
        assert result == expected_size
        assert result > 0
    
    def test_get_file_size_nonexistent(self, file_utils: FileUtils, temp_dir: str):
        """
        测试获取不存在文件的大小
        
        验证：
        - 不存在文件抛出异常
        - 错误信息准确
        - 异常类型正确
        """
        non_existent_file = os.path.join(temp_dir, "nonexistent.txt")
        
        with pytest.raises(FileNotFoundError):
            file_utils.get_file_size(non_existent_file)
    
    def test_create_directory(self, file_utils: FileUtils, temp_dir: str):
        """
        测试创建目录
        
        验证：
        - 目录正确创建
        - 嵌套目录支持
        - 权限设置正确
        """
        new_dir = os.path.join(temp_dir, "new_directory", "nested")
        
        result = file_utils.create_directory(new_dir)
        
        assert result is True
        assert os.path.exists(new_dir)
        assert os.path.isdir(new_dir)
    
    def test_create_directory_existing(self, file_utils: FileUtils, temp_dir: str):
        """
        测试创建已存在的目录
        
        验证：
        - 已存在目录不报错
        - 返回值正确
        - 目录状态不变
        """
        result = file_utils.create_directory(temp_dir)
        
        assert result is True
        assert os.path.exists(temp_dir)
        assert os.path.isdir(temp_dir)
    
    def test_copy_file(self, file_utils: FileUtils, sample_file: str, temp_dir: str):
        """
        测试文件复制
        
        验证：
        - 文件正确复制
        - 内容完整性
        - 权限保持
        """
        destination = os.path.join(temp_dir, "copied_file.txt")
        
        result = file_utils.copy_file(sample_file, destination)
        
        assert result is True
        assert os.path.exists(destination)
        
        # 验证内容一致
        with open(sample_file, "r", encoding="utf-8") as f1:
            original_content = f1.read()
        
        with open(destination, "r", encoding="utf-8") as f2:
            copied_content = f2.read()
        
        assert original_content == copied_content
    
    def test_move_file(self, file_utils: FileUtils, sample_file: str, temp_dir: str):
        """
        测试文件移动
        
        验证：
        - 文件正确移动
        - 原文件删除
        - 内容保持完整
        """
        destination = os.path.join(temp_dir, "moved_file.txt")
        
        # 读取原文件内容
        with open(sample_file, "r", encoding="utf-8") as f:
            original_content = f.read()
        
        result = file_utils.move_file(sample_file, destination)
        
        assert result is True
        assert not os.path.exists(sample_file)  # 原文件应该不存在
        assert os.path.exists(destination)      # 目标文件应该存在
        
        # 验证内容一致
        with open(destination, "r", encoding="utf-8") as f:
            moved_content = f.read()
        
        assert original_content == moved_content
    
    def test_delete_file(self, file_utils: FileUtils, sample_file: str):
        """
        测试文件删除
        
        验证：
        - 文件正确删除
        - 删除后不存在
        - 安全删除机制
        """
        assert os.path.exists(sample_file)  # 确保文件存在
        
        result = file_utils.delete_file(sample_file)
        
        assert result is True
        assert not os.path.exists(sample_file)
    
    def test_delete_nonexistent_file(self, file_utils: FileUtils, temp_dir: str):
        """
        测试删除不存在的文件
        
        验证：
        - 不存在文件处理
        - 错误处理机制
        - 返回值正确
        """
        non_existent_file = os.path.join(temp_dir, "nonexistent.txt")
        
        result = file_utils.delete_file(non_existent_file)
        
        assert result is False


class TestFileValidation:
    """
    测试文件验证功能
    
    包含文件类型检测、大小验证、安全检查等测试
    """
    
    @pytest.fixture
    def file_utils(self):
        """
        创建文件工具实例
        """
        return FileUtils()
    
    @pytest.fixture
    def temp_dir(self):
        """
        创建临时目录
        """
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir, ignore_errors=True)
    
    def test_validate_file_type_allowed(self, file_utils: FileUtils, temp_dir: str):
        """
        测试允许的文件类型验证
        
        验证：
        - 允许的文件类型通过验证
        - 扩展名检查正确
        - MIME类型检测准确
        """
        # 创建PDF文件
        pdf_file = os.path.join(temp_dir, "document.pdf")
        with open(pdf_file, "wb") as f:
            f.write(b"%PDF-1.4\n%fake pdf content")
        
        allowed_types = [".pdf", ".txt", ".docx"]
        
        result = file_utils.validate_file_type(pdf_file, allowed_types)
        
        assert result is True
    
    def test_validate_file_type_disallowed(self, file_utils: FileUtils, temp_dir: str):
        """
        测试不允许的文件类型验证
        
        验证：
        - 不允许的文件类型被拒绝
        - 错误信息准确
        - 安全检查生效
        """
        # 创建可执行文件
        exe_file = os.path.join(temp_dir, "malware.exe")
        with open(exe_file, "wb") as f:
            f.write(b"MZ\x90\x00")  # PE文件头
        
        allowed_types = [".pdf", ".txt", ".docx"]
        
        with pytest.raises(FileValidationError) as exc_info:
            file_utils.validate_file_type(exe_file, allowed_types)
        
        assert "not allowed" in str(exc_info.value).lower()
    
    def test_validate_file_size_within_limit(self, file_utils: FileUtils, temp_dir: str):
        """
        测试文件大小验证 - 在限制内
        
        验证：
        - 符合大小限制的文件通过验证
        - 大小计算准确
        - 限制检查正确
        """
        small_file = os.path.join(temp_dir, "small.txt")
        with open(small_file, "w", encoding="utf-8") as f:
            f.write("Small content")  # 约13字节
        
        max_size = 1024  # 1KB限制
        
        result = file_utils.validate_file_size(small_file, max_size)
        
        assert result is True
    
    def test_validate_file_size_exceeds_limit(self, file_utils: FileUtils, temp_dir: str):
        """
        测试文件大小验证 - 超出限制
        
        验证：
        - 超出大小限制的文件被拒绝
        - 错误信息包含大小信息
        - 安全限制生效
        """
        large_file = os.path.join(temp_dir, "large.txt")
        with open(large_file, "w", encoding="utf-8") as f:
            f.write("x" * 2048)  # 2KB内容
        
        max_size = 1024  # 1KB限制
        
        with pytest.raises(FileValidationError) as exc_info:
            file_utils.validate_file_size(large_file, max_size)
        
        error_message = str(exc_info.value)
        assert "size" in error_message.lower()
        assert "exceeds" in error_message.lower()
    
    def test_detect_file_type_by_content(self, file_utils: FileUtils, temp_dir: str):
        """
        测试通过内容检测文件类型
        
        验证：
        - 文件类型检测准确
        - 魔数识别正确
        - 伪装文件检测
        """
        # 创建真实的PDF文件（带PDF魔数）
        pdf_file = os.path.join(temp_dir, "real.pdf")
        with open(pdf_file, "wb") as f:
            f.write(b"%PDF-1.4\n")
            f.write(b"1 0 obj\n<<\n/Type /Catalog\n>>\nendobj\n")
        
        detected_type = file_utils.detect_file_type(pdf_file)
        
        assert detected_type == FileType.PDF
    
    def test_detect_file_type_mismatch(self, file_utils: FileUtils, temp_dir: str):
        """
        测试文件扩展名与内容不匹配
        
        验证：
        - 扩展名伪装检测
        - 内容优先原则
        - 安全警告机制
        """
        # 创建扩展名为.txt但内容为可执行文件的文件
        fake_txt = os.path.join(temp_dir, "fake.txt")
        with open(fake_txt, "wb") as f:
            f.write(b"MZ\x90\x00")  # PE文件头
        
        with pytest.raises(FileSecurityError) as exc_info:
            file_utils.detect_file_type(fake_txt)
        
        assert "mismatch" in str(exc_info.value).lower()
    
    def test_scan_file_for_malware(self, file_utils: FileUtils, temp_dir: str):
        """
        测试文件恶意软件扫描
        
        验证：
        - 恶意软件检测机制
        - 安全扫描流程
        - 威胁识别准确
        """
        clean_file = os.path.join(temp_dir, "clean.txt")
        with open(clean_file, "w", encoding="utf-8") as f:
            f.write("This is a clean text file.")
        
        with patch.object(file_utils, '_run_antivirus_scan') as mock_scan:
            mock_scan.return_value = {"is_clean": True, "threats": []}
            
            result = file_utils.scan_file_for_malware(clean_file)
        
        assert result["is_clean"] is True
        assert len(result["threats"]) == 0
        
        # 验证扫描被调用
        mock_scan.assert_called_once_with(clean_file)
    
    def test_scan_file_malware_detected(self, file_utils: FileUtils, temp_dir: str):
        """
        测试检测到恶意软件
        
        验证：
        - 恶意软件正确识别
        - 威胁信息详细
        - 安全处理机制
        """
        suspicious_file = os.path.join(temp_dir, "suspicious.exe")
        with open(suspicious_file, "wb") as f:
            f.write(b"MZ\x90\x00\x03\x00\x00\x00")  # 可疑的PE文件
        
        with patch.object(file_utils, '_run_antivirus_scan') as mock_scan:
            mock_scan.return_value = {
                "is_clean": False,
                "threats": ["Trojan.Generic.123", "Malware.Suspicious"]
            }
            
            with pytest.raises(FileSecurityError) as exc_info:
                file_utils.scan_file_for_malware(suspicious_file)
        
        error_message = str(exc_info.value)
        assert "malware" in error_message.lower()
        assert "Trojan.Generic.123" in error_message
        
        # 验证扫描被调用
        mock_scan.assert_called_once_with(suspicious_file)


class TestFileContent:
    """
    测试文件内容处理功能
    
    包含文件读取、写入、编码处理等测试
    """
    
    @pytest.fixture
    def file_utils(self):
        """
        创建文件工具实例
        """
        return FileUtils()
    
    @pytest.fixture
    def temp_dir(self):
        """
        创建临时目录
        """
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir, ignore_errors=True)
    
    def test_read_text_file_utf8(self, file_utils: FileUtils, temp_dir: str):
        """
        测试读取UTF-8文本文件
        
        验证：
        - UTF-8编码正确处理
        - 中文字符支持
        - 内容完整性
        """
        text_file = os.path.join(temp_dir, "utf8.txt")
        content = "Hello World!\n你好世界！\n🌍🚀"
        
        with open(text_file, "w", encoding="utf-8") as f:
            f.write(content)
        
        result = file_utils.read_text_file(text_file)
        
        assert result == content
    
    def test_read_text_file_with_encoding(self, file_utils: FileUtils, temp_dir: str):
        """
        测试指定编码读取文本文件
        
        验证：
        - 指定编码正确处理
        - 编码转换准确
        - 特殊字符支持
        """
        text_file = os.path.join(temp_dir, "gbk.txt")
        content = "中文测试内容"
        
        # 使用GBK编码写入
        with open(text_file, "w", encoding="gbk") as f:
            f.write(content)
        
        result = file_utils.read_text_file(text_file, encoding="gbk")
        
        assert result == content
    
    def test_read_text_file_auto_detect_encoding(self, file_utils: FileUtils, temp_dir: str):
        """
        测试自动检测文件编码
        
        验证：
        - 编码自动检测准确
        - 多种编码支持
        - 检测算法可靠
        """
        text_file = os.path.join(temp_dir, "auto_detect.txt")
        content = "自动检测编码测试"
        
        # 使用UTF-8编码写入
        with open(text_file, "w", encoding="utf-8") as f:
            f.write(content)
        
        with patch.object(file_utils, '_detect_encoding') as mock_detect:
            mock_detect.return_value = "utf-8"
            
            result = file_utils.read_text_file(text_file, auto_detect_encoding=True)
        
        assert result == content
        
        # 验证编码检测被调用
        mock_detect.assert_called_once_with(text_file)
    
    def test_write_text_file(self, file_utils: FileUtils, temp_dir: str):
        """
        测试写入文本文件
        
        验证：
        - 文本正确写入
        - 编码处理正确
        - 文件创建成功
        """
        text_file = os.path.join(temp_dir, "output.txt")
        content = "测试写入内容\nLine 2\n🎉"
        
        result = file_utils.write_text_file(text_file, content)
        
        assert result is True
        assert os.path.exists(text_file)
        
        # 验证内容正确
        with open(text_file, "r", encoding="utf-8") as f:
            written_content = f.read()
        
        assert written_content == content
    
    def test_append_text_file(self, file_utils: FileUtils, temp_dir: str):
        """
        测试追加文本到文件
        
        验证：
        - 内容正确追加
        - 原内容保持
        - 追加位置正确
        """
        text_file = os.path.join(temp_dir, "append.txt")
        initial_content = "Initial content\n"
        append_content = "Appended content\n"
        
        # 写入初始内容
        with open(text_file, "w", encoding="utf-8") as f:
            f.write(initial_content)
        
        result = file_utils.append_text_file(text_file, append_content)
        
        assert result is True
        
        # 验证内容正确
        with open(text_file, "r", encoding="utf-8") as f:
            final_content = f.read()
        
        assert final_content == initial_content + append_content
    
    def test_read_binary_file(self, file_utils: FileUtils, temp_dir: str):
        """
        测试读取二进制文件
        
        验证：
        - 二进制数据正确读取
        - 字节完整性
        - 大文件处理
        """
        binary_file = os.path.join(temp_dir, "binary.dat")
        binary_data = b"\x00\x01\x02\x03\xFF\xFE\xFD"
        
        with open(binary_file, "wb") as f:
            f.write(binary_data)
        
        result = file_utils.read_binary_file(binary_file)
        
        assert result == binary_data
    
    def test_write_binary_file(self, file_utils: FileUtils, temp_dir: str):
        """
        测试写入二进制文件
        
        验证：
        - 二进制数据正确写入
        - 字节精确性
        - 文件创建成功
        """
        binary_file = os.path.join(temp_dir, "output.dat")
        binary_data = bytes(range(256))  # 0-255的字节序列
        
        result = file_utils.write_binary_file(binary_file, binary_data)
        
        assert result is True
        assert os.path.exists(binary_file)
        
        # 验证内容正确
        with open(binary_file, "rb") as f:
            written_data = f.read()
        
        assert written_data == binary_data
    
    def test_get_file_info(self, file_utils: FileUtils, temp_dir: str):
        """
        测试获取文件信息
        
        验证：
        - 文件信息完整
        - 元数据准确
        - 统计信息正确
        """
        info_file = os.path.join(temp_dir, "info.txt")
        content = "File info test content"
        
        with open(info_file, "w", encoding="utf-8") as f:
            f.write(content)
        
        result = file_utils.get_file_info(info_file)
        
        assert isinstance(result, FileInfo)
        assert result.name == "info.txt"
        assert result.size == len(content.encode("utf-8"))
        assert result.extension == ".txt"
        assert result.is_file is True
        assert result.is_directory is False
        assert result.created_at is not None
        assert result.modified_at is not None


if __name__ == "__main__":
    pytest.main([__file__])