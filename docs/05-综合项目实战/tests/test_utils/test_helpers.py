"""辅助工具测试模块

本模块包含各种辅助工具函数的单元测试，测试文件处理、数据转换、
时间处理、字符串处理、配置管理等通用功能。
"""

import pytest
import os
import tempfile
import json
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch, mock_open
from pathlib import Path
import hashlib
import base64
from decimal import Decimal

from src.utils.helpers import (
    FileHelper, DataConverter, TimeHelper, StringHelper,
    ConfigManager, ValidationHelper, CacheHelper, LogHelper
)
from src.core.exceptions import ValidationError, FileError


class TestFileHelper:
    """文件辅助工具测试类
    
    测试文件操作、路径处理、文件类型检测等功能。
    """
    
    def test_file_operations(self):
        """测试文件操作"""
        with tempfile.TemporaryDirectory() as temp_dir:
            test_file = os.path.join(temp_dir, "test.txt")
            test_content = "这是测试内容\n包含中文字符"
            
            # 测试文件写入
            FileHelper.write_file(test_file, test_content)
            assert os.path.exists(test_file)
            
            # 测试文件读取
            read_content = FileHelper.read_file(test_file)
            assert read_content == test_content
            
            # 测试文件追加
            append_content = "\n追加的内容"
            FileHelper.append_file(test_file, append_content)
            
            updated_content = FileHelper.read_file(test_file)
            assert updated_content == test_content + append_content
            
            # 测试文件删除
            FileHelper.delete_file(test_file)
            assert not os.path.exists(test_file)
    
    def test_directory_operations(self):
        """测试目录操作"""
        with tempfile.TemporaryDirectory() as temp_dir:
            test_dir = os.path.join(temp_dir, "test_directory")
            
            # 测试目录创建
            FileHelper.create_directory(test_dir)
            assert os.path.isdir(test_dir)
            
            # 测试嵌套目录创建
            nested_dir = os.path.join(test_dir, "nested", "deep", "directory")
            FileHelper.create_directory(nested_dir, recursive=True)
            assert os.path.isdir(nested_dir)
            
            # 测试目录列表
            test_files = ["file1.txt", "file2.py", "file3.json"]
            for filename in test_files:
                file_path = os.path.join(test_dir, filename)
                FileHelper.write_file(file_path, "test content")
            
            files = FileHelper.list_directory(test_dir)
            assert len(files) >= len(test_files)  # 可能包含nested目录
            
            # 测试按扩展名过滤
            txt_files = FileHelper.list_directory(test_dir, extension=".txt")
            assert len(txt_files) == 1
            assert "file1.txt" in txt_files[0]
            
            # 测试目录删除
            FileHelper.delete_directory(test_dir)
            assert not os.path.exists(test_dir)
    
    def test_file_info(self):
        """测试文件信息获取"""
        with tempfile.NamedTemporaryFile(mode='w', delete=False) as temp_file:
            temp_file.write("测试文件内容")
            temp_file_path = temp_file.name
        
        try:
            # 测试文件大小
            size = FileHelper.get_file_size(temp_file_path)
            assert size > 0
            
            # 测试文件修改时间
            mtime = FileHelper.get_modification_time(temp_file_path)
            assert isinstance(mtime, datetime)
            
            # 测试文件哈希
            file_hash = FileHelper.get_file_hash(temp_file_path)
            assert len(file_hash) == 64  # SHA256哈希长度
            
            # 测试文件类型检测
            file_type = FileHelper.get_file_type(temp_file_path)
            assert file_type in ["text", "unknown"]  # 取决于系统
            
            # 测试MIME类型检测
            mime_type = FileHelper.get_mime_type(temp_file_path)
            assert "text" in mime_type.lower()
            
        finally:
            os.unlink(temp_file_path)
    
    def test_path_operations(self):
        """测试路径操作"""
        # 测试路径规范化
        messy_path = "/path//to///file/../file.txt"
        normalized = FileHelper.normalize_path(messy_path)
        assert "//" not in normalized
        assert "../" not in normalized
        
        # 测试相对路径转换
        base_path = "/home/user/project"
        file_path = "/home/user/project/src/main.py"
        relative = FileHelper.get_relative_path(file_path, base_path)
        assert relative == "src/main.py"
        
        # 测试路径连接
        joined = FileHelper.join_path("path", "to", "file.txt")
        expected = os.path.join("path", "to", "file.txt")
        assert joined == expected
        
        # 测试文件扩展名操作
        filename = "document.pdf"
        assert FileHelper.get_extension(filename) == ".pdf"
        assert FileHelper.remove_extension(filename) == "document"
        assert FileHelper.change_extension(filename, ".txt") == "document.txt"
    
    def test_file_validation(self):
        """测试文件验证"""
        # 测试文件扩展名验证
        allowed_extensions = [".txt", ".pdf", ".docx"]
        
        assert FileHelper.is_allowed_extension("document.pdf", allowed_extensions) is True
        assert FileHelper.is_allowed_extension("script.exe", allowed_extensions) is False
        
        # 测试文件大小验证
        with tempfile.NamedTemporaryFile() as temp_file:
            temp_file.write(b"x" * 1024)  # 1KB文件
            temp_file.flush()
            
            assert FileHelper.is_file_size_valid(temp_file.name, max_size=2048) is True
            assert FileHelper.is_file_size_valid(temp_file.name, max_size=512) is False
        
        # 测试安全路径验证
        safe_paths = [
            "documents/file.txt",
            "uploads/images/photo.jpg"
        ]
        
        unsafe_paths = [
            "../../../etc/passwd",
            "/etc/shadow",
            "C:\\Windows\\System32\\config\\sam"
        ]
        
        for path in safe_paths:
            assert FileHelper.is_safe_path(path) is True
        
        for path in unsafe_paths:
            assert FileHelper.is_safe_path(path) is False
    
    def test_file_backup_and_restore(self):
        """测试文件备份和恢复"""
        with tempfile.TemporaryDirectory() as temp_dir:
            original_file = os.path.join(temp_dir, "original.txt")
            original_content = "原始文件内容"
            
            FileHelper.write_file(original_file, original_content)
            
            # 创建备份
            backup_file = FileHelper.create_backup(original_file)
            assert os.path.exists(backup_file)
            assert FileHelper.read_file(backup_file) == original_content
            
            # 修改原文件
            modified_content = "修改后的内容"
            FileHelper.write_file(original_file, modified_content)
            
            # 恢复备份
            FileHelper.restore_backup(backup_file, original_file)
            assert FileHelper.read_file(original_file) == original_content


class TestDataConverter:
    """数据转换器测试类
    
    测试各种数据类型转换、序列化、格式化等功能。
    """
    
    def test_json_operations(self):
        """测试JSON操作"""
        test_data = {
            "name": "测试用户",
            "age": 25,
            "active": True,
            "scores": [85, 92, 78],
            "metadata": {
                "created_at": "2023-01-01T00:00:00Z",
                "tags": ["python", "testing"]
            }
        }
        
        # 测试JSON序列化
        json_str = DataConverter.to_json(test_data)
        assert isinstance(json_str, str)
        assert "测试用户" in json_str
        
        # 测试JSON反序列化
        parsed_data = DataConverter.from_json(json_str)
        assert parsed_data == test_data
        
        # 测试美化JSON
        pretty_json = DataConverter.to_pretty_json(test_data)
        assert "\n" in pretty_json
        assert "  " in pretty_json  # 缩进
        
        # 测试无效JSON处理
        invalid_json = '{"invalid": json,}'
        with pytest.raises(ValidationError):
            DataConverter.from_json(invalid_json)
    
    def test_xml_operations(self):
        """测试XML操作"""
        test_data = {
            "user": {
                "name": "测试用户",
                "email": "test@example.com",
                "preferences": {
                    "theme": "dark",
                    "language": "zh-CN"
                }
            }
        }
        
        # 测试XML序列化
        xml_str = DataConverter.to_xml(test_data)
        assert "<user>" in xml_str
        assert "<name>测试用户</name>" in xml_str
        
        # 测试XML反序列化
        parsed_data = DataConverter.from_xml(xml_str)
        assert parsed_data["user"]["name"] == "测试用户"
        assert parsed_data["user"]["email"] == "test@example.com"
    
    def test_csv_operations(self):
        """测试CSV操作"""
        test_data = [
            {"姓名": "张三", "年龄": 25, "城市": "北京"},
            {"姓名": "李四", "年龄": 30, "城市": "上海"},
            {"姓名": "王五", "年龄": 28, "城市": "广州"}
        ]
        
        # 测试CSV序列化
        csv_str = DataConverter.to_csv(test_data)
        assert "姓名,年龄,城市" in csv_str
        assert "张三,25,北京" in csv_str
        
        # 测试CSV反序列化
        parsed_data = DataConverter.from_csv(csv_str)
        assert len(parsed_data) == 3
        assert parsed_data[0]["姓名"] == "张三"
        assert int(parsed_data[0]["年龄"]) == 25
    
    def test_base64_operations(self):
        """测试Base64编码操作"""
        test_text = "这是需要编码的中文文本"
        test_bytes = test_text.encode('utf-8')
        
        # 测试Base64编码
        encoded = DataConverter.to_base64(test_bytes)
        assert isinstance(encoded, str)
        
        # 测试Base64解码
        decoded = DataConverter.from_base64(encoded)
        assert decoded == test_bytes
        assert decoded.decode('utf-8') == test_text
        
        # 测试文本Base64编码
        text_encoded = DataConverter.encode_text_to_base64(test_text)
        text_decoded = DataConverter.decode_text_from_base64(text_encoded)
        assert text_decoded == test_text
    
    def test_url_encoding(self):
        """测试URL编码"""
        test_params = {
            "query": "搜索关键词",
            "category": "技术文档",
            "page": 1,
            "size": 20
        }
        
        # 测试URL参数编码
        encoded_params = DataConverter.encode_url_params(test_params)
        assert "query=" in encoded_params
        assert "category=" in encoded_params
        
        # 测试URL参数解码
        decoded_params = DataConverter.decode_url_params(encoded_params)
        assert decoded_params["query"] == "搜索关键词"
        assert decoded_params["category"] == "技术文档"
        assert int(decoded_params["page"]) == 1
    
    def test_data_type_conversion(self):
        """测试数据类型转换"""
        # 测试字符串转换
        assert DataConverter.to_string(123) == "123"
        assert DataConverter.to_string(True) == "True"
        assert DataConverter.to_string([1, 2, 3]) == "[1, 2, 3]"
        
        # 测试数字转换
        assert DataConverter.to_int("123") == 123
        assert DataConverter.to_int("123.45") == 123
        assert DataConverter.to_float("123.45") == 123.45
        assert DataConverter.to_decimal("123.45") == Decimal("123.45")
        
        # 测试布尔转换
        assert DataConverter.to_bool("true") is True
        assert DataConverter.to_bool("false") is False
        assert DataConverter.to_bool("1") is True
        assert DataConverter.to_bool("0") is False
        assert DataConverter.to_bool(1) is True
        assert DataConverter.to_bool(0) is False
        
        # 测试列表转换
        assert DataConverter.to_list("1,2,3") == ["1", "2", "3"]
        assert DataConverter.to_list("a;b;c", separator=";") == ["a", "b", "c"]
        
        # 测试字典转换
        dict_str = "key1=value1,key2=value2"
        result = DataConverter.to_dict(dict_str)
        assert result == {"key1": "value1", "key2": "value2"}
    
    def test_data_validation_and_sanitization(self):
        """测试数据验证和清理"""
        # 测试HTML清理
        html_content = "<script>alert('xss')</script><p>正常内容</p>"
        cleaned = DataConverter.sanitize_html(html_content)
        assert "<script>" not in cleaned
        assert "<p>正常内容</p>" in cleaned
        
        # 测试SQL注入清理
        sql_input = "user'; DROP TABLE users; --"
        cleaned_sql = DataConverter.sanitize_sql(sql_input)
        assert "DROP TABLE" not in cleaned_sql
        
        # 测试数据脱敏
        sensitive_data = {
            "phone": "13812345678",
            "email": "user@example.com",
            "id_card": "110101199001011234"
        }
        
        masked_data = DataConverter.mask_sensitive_data(sensitive_data)
        assert "138****5678" in masked_data["phone"]
        assert "u***@example.com" in masked_data["email"]
        assert "110101****1234" in masked_data["id_card"]


class TestTimeHelper:
    """时间辅助工具测试类
    
    测试时间格式化、时区转换、时间计算等功能。
    """
    
    def test_time_formatting(self):
        """测试时间格式化"""
        test_time = datetime(2023, 12, 25, 15, 30, 45)
        
        # 测试标准格式
        iso_format = TimeHelper.to_iso_format(test_time)
        assert iso_format == "2023-12-25T15:30:45"
        
        # 测试自定义格式
        custom_format = TimeHelper.format_datetime(test_time, "%Y年%m月%d日 %H:%M:%S")
        assert custom_format == "2023年12月25日 15:30:45"
        
        # 测试相对时间
        now = datetime.utcnow()
        past_time = now - timedelta(hours=2)
        relative = TimeHelper.get_relative_time(past_time)
        assert "2小时前" in relative or "2 hours ago" in relative
        
        future_time = now + timedelta(days=3)
        relative_future = TimeHelper.get_relative_time(future_time)
        assert "3天后" in relative_future or "in 3 days" in relative_future
    
    def test_time_parsing(self):
        """测试时间解析"""
        # 测试ISO格式解析
        iso_string = "2023-12-25T15:30:45Z"
        parsed_time = TimeHelper.parse_iso_format(iso_string)
        assert parsed_time.year == 2023
        assert parsed_time.month == 12
        assert parsed_time.day == 25
        
        # 测试自定义格式解析
        custom_string = "2023年12月25日 15:30:45"
        parsed_custom = TimeHelper.parse_datetime(custom_string, "%Y年%m月%d日 %H:%M:%S")
        assert parsed_custom.year == 2023
        assert parsed_custom.hour == 15
        
        # 测试智能解析
        date_strings = [
            "2023-12-25",
            "12/25/2023",
            "25-Dec-2023",
            "2023年12月25日"
        ]
        
        for date_str in date_strings:
            try:
                parsed = TimeHelper.smart_parse(date_str)
                assert parsed.year == 2023
                assert parsed.month == 12
                assert parsed.day == 25
            except ValueError:
                # 某些格式可能不被支持
                pass
    
    def test_timezone_operations(self):
        """测试时区操作"""
        # 创建带时区的时间
        utc_time = datetime(2023, 12, 25, 15, 30, 45, tzinfo=timezone.utc)
        
        # 测试时区转换
        beijing_time = TimeHelper.convert_timezone(utc_time, "Asia/Shanghai")
        assert beijing_time.hour == 23  # UTC+8
        
        tokyo_time = TimeHelper.convert_timezone(utc_time, "Asia/Tokyo")
        assert tokyo_time.hour == 0  # UTC+9，次日
        
        # 测试本地时区
        local_time = TimeHelper.to_local_timezone(utc_time)
        assert local_time.tzinfo is not None
        
        # 测试UTC转换
        utc_converted = TimeHelper.to_utc(beijing_time)
        assert utc_converted.hour == 15
        assert utc_converted.tzinfo == timezone.utc
    
    def test_time_calculations(self):
        """测试时间计算"""
        base_time = datetime(2023, 12, 25, 15, 30, 45)
        
        # 测试时间加减
        future_time = TimeHelper.add_time(base_time, days=7, hours=2, minutes=30)
        expected = base_time + timedelta(days=7, hours=2, minutes=30)
        assert future_time == expected
        
        past_time = TimeHelper.subtract_time(base_time, days=3, hours=1)
        expected_past = base_time - timedelta(days=3, hours=1)
        assert past_time == expected_past
        
        # 测试时间差计算
        time1 = datetime(2023, 12, 25, 10, 0, 0)
        time2 = datetime(2023, 12, 25, 15, 30, 45)
        
        diff = TimeHelper.get_time_difference(time1, time2)
        assert diff["hours"] == 5
        assert diff["minutes"] == 30
        assert diff["seconds"] == 45
        
        # 测试工作日计算
        start_date = datetime(2023, 12, 25)  # 周一
        end_date = datetime(2023, 12, 29)    # 周五
        
        business_days = TimeHelper.get_business_days(start_date, end_date)
        assert business_days == 5  # 周一到周五
        
        # 测试下一个工作日
        friday = datetime(2023, 12, 29)  # 周五
        next_business_day = TimeHelper.get_next_business_day(friday)
        assert next_business_day.weekday() == 0  # 周一
    
    def test_time_ranges(self):
        """测试时间范围"""
        # 测试今天范围
        today_range = TimeHelper.get_today_range()
        assert today_range["start"].hour == 0
        assert today_range["start"].minute == 0
        assert today_range["end"].hour == 23
        assert today_range["end"].minute == 59
        
        # 测试本周范围
        week_range = TimeHelper.get_week_range()
        assert week_range["start"].weekday() == 0  # 周一
        assert week_range["end"].weekday() == 6    # 周日
        
        # 测试本月范围
        month_range = TimeHelper.get_month_range()
        assert month_range["start"].day == 1
        
        # 测试自定义范围
        start_date = datetime(2023, 12, 1)
        end_date = datetime(2023, 12, 31)
        custom_range = TimeHelper.create_time_range(start_date, end_date)
        
        assert custom_range["start"] == start_date
        assert custom_range["end"] == end_date
        assert custom_range["duration"].days == 30
    
    def test_time_validation(self):
        """测试时间验证"""
        # 测试时间格式验证
        valid_formats = [
            "2023-12-25T15:30:45Z",
            "2023-12-25 15:30:45",
            "2023/12/25"
        ]
        
        for time_str in valid_formats:
            assert TimeHelper.is_valid_datetime(time_str) is True
        
        invalid_formats = [
            "invalid-date",
            "2023-13-45",
            "25:30:45"
        ]
        
        for time_str in invalid_formats:
            assert TimeHelper.is_valid_datetime(time_str) is False
        
        # 测试时间范围验证
        start_time = datetime(2023, 12, 25, 10, 0, 0)
        end_time = datetime(2023, 12, 25, 15, 0, 0)
        
        assert TimeHelper.is_valid_time_range(start_time, end_time) is True
        assert TimeHelper.is_valid_time_range(end_time, start_time) is False
        
        # 测试工作时间验证
        work_time = datetime(2023, 12, 25, 14, 0, 0)  # 周一下午2点
        non_work_time = datetime(2023, 12, 24, 14, 0, 0)  # 周日下午2点
        
        assert TimeHelper.is_business_hours(work_time) is True
        assert TimeHelper.is_business_hours(non_work_time) is False


class TestStringHelper:
    """字符串辅助工具测试类
    
    测试字符串处理、格式化、验证等功能。
    """
    
    def test_string_formatting(self):
        """测试字符串格式化"""
        # 测试模板格式化
        template = "Hello {name}, you have {count} messages"
        formatted = StringHelper.format_template(template, name="张三", count=5)
        assert formatted == "Hello 张三, you have 5 messages"
        
        # 测试安全模板格式化（防止注入）
        unsafe_template = "Hello {name}, your balance is ${balance}"
        safe_formatted = StringHelper.safe_format_template(
            unsafe_template, 
            name="<script>alert('xss')</script>", 
            balance=1000
        )
        assert "<script>" not in safe_formatted
        assert "1000" in safe_formatted
        
        # 测试多语言格式化
        i18n_template = "欢迎 {name}，您有 {count} 条新消息"
        i18n_formatted = StringHelper.format_template(i18n_template, name="用户", count=3)
        assert i18n_formatted == "欢迎 用户，您有 3 条新消息"
    
    def test_string_manipulation(self):
        """测试字符串操作"""
        test_string = "  Hello World  "
        
        # 测试去除空白
        assert StringHelper.trim(test_string) == "Hello World"
        assert StringHelper.trim_left(test_string) == "Hello World  "
        assert StringHelper.trim_right(test_string) == "  Hello World"
        
        # 测试大小写转换
        assert StringHelper.to_camel_case("hello_world_test") == "helloWorldTest"
        assert StringHelper.to_pascal_case("hello_world_test") == "HelloWorldTest"
        assert StringHelper.to_snake_case("HelloWorldTest") == "hello_world_test"
        assert StringHelper.to_kebab_case("HelloWorldTest") == "hello-world-test"
        
        # 测试字符串截取
        long_string = "这是一个很长的字符串，需要被截取"
        truncated = StringHelper.truncate(long_string, 10)
        assert len(truncated) <= 13  # 10 + "..."
        assert truncated.endswith("...")
        
        # 测试字符串填充
        short_string = "test"
        padded_left = StringHelper.pad_left(short_string, 10, "0")
        assert padded_left == "000000test"
        
        padded_right = StringHelper.pad_right(short_string, 10, "*")
        assert padded_right == "test******"
    
    def test_string_validation(self):
        """测试字符串验证"""
        # 测试邮箱验证
        valid_emails = [
            "user@example.com",
            "test.email+tag@domain.co.uk",
            "用户@域名.中国"
        ]
        
        for email in valid_emails:
            assert StringHelper.is_valid_email(email) is True
        
        invalid_emails = [
            "invalid-email",
            "@domain.com",
            "user@",
            "user..name@domain.com"
        ]
        
        for email in invalid_emails:
            assert StringHelper.is_valid_email(email) is False
        
        # 测试URL验证
        valid_urls = [
            "https://example.com",
            "http://localhost:8080/path",
            "https://域名.中国/路径"
        ]
        
        for url in valid_urls:
            assert StringHelper.is_valid_url(url) is True
        
        invalid_urls = [
            "not-a-url",
            "ftp://example.com",
            "javascript:alert(1)"
        ]
        
        for url in invalid_urls:
            assert StringHelper.is_valid_url(url) is False
        
        # 测试手机号验证
        valid_phones = [
            "13812345678",
            "15987654321",
            "+86-138-1234-5678"
        ]
        
        for phone in valid_phones:
            assert StringHelper.is_valid_phone(phone) is True
        
        invalid_phones = [
            "12345678",
            "1381234567890",
            "abc12345678"
        ]
        
        for phone in invalid_phones:
            assert StringHelper.is_valid_phone(phone) is False
    
    def test_string_encoding(self):
        """测试字符串编码"""
        test_string = "测试中文字符串"
        
        # 测试URL编码
        url_encoded = StringHelper.url_encode(test_string)
        url_decoded = StringHelper.url_decode(url_encoded)
        assert url_decoded == test_string
        
        # 测试HTML编码
        html_string = "<script>alert('test')</script>"
        html_encoded = StringHelper.html_encode(html_string)
        assert "&lt;" in html_encoded
        assert "&gt;" in html_encoded
        
        html_decoded = StringHelper.html_decode(html_encoded)
        assert html_decoded == html_string
        
        # 测试Base64编码
        base64_encoded = StringHelper.base64_encode(test_string)
        base64_decoded = StringHelper.base64_decode(base64_encoded)
        assert base64_decoded == test_string
    
    def test_string_search_and_replace(self):
        """测试字符串搜索和替换"""
        test_text = "Hello world, this is a test world"
        
        # 测试简单替换
        replaced = StringHelper.replace(test_text, "world", "universe")
        assert replaced == "Hello universe, this is a test universe"
        
        # 测试正则替换
        regex_replaced = StringHelper.regex_replace(test_text, r"\bworld\b", "universe")
        assert regex_replaced == "Hello universe, this is a test universe"
        
        # 测试多重替换
        replacements = {
            "Hello": "Hi",
            "world": "universe",
            "test": "example"
        }
        
        multi_replaced = StringHelper.multiple_replace(test_text, replacements)
        assert "Hi" in multi_replaced
        assert "universe" in multi_replaced
        assert "example" in multi_replaced
        
        # 测试搜索
        positions = StringHelper.find_all(test_text, "world")
        assert len(positions) == 2
        assert positions[0] == 6
        assert positions[1] == 30
    
    def test_string_analysis(self):
        """测试字符串分析"""
        test_text = "Hello World! 你好世界！123"
        
        # 测试字符统计
        stats = StringHelper.get_character_stats(test_text)
        assert stats["total_chars"] == len(test_text)
        assert stats["letters"] > 0
        assert stats["digits"] == 3
        assert stats["spaces"] > 0
        assert stats["chinese_chars"] == 4
        
        # 测试单词统计
        english_text = "Hello world this is a test"
        word_stats = StringHelper.get_word_stats(english_text)
        assert word_stats["word_count"] == 6
        assert word_stats["avg_word_length"] > 0
        
        # 测试相似度计算
        string1 = "hello world"
        string2 = "hello word"
        similarity = StringHelper.calculate_similarity(string1, string2)
        assert 0 <= similarity <= 1
        assert similarity > 0.8  # 应该很相似
        
        # 测试编辑距离
        distance = StringHelper.edit_distance(string1, string2)
        assert distance == 1  # 只有一个字符不同


class TestConfigManager:
    """配置管理器测试类
    
    测试配置文件读取、环境变量处理、配置验证等功能。
    """
    
    def test_config_loading(self):
        """测试配置加载"""
        # 测试JSON配置
        json_config = {
            "database": {
                "host": "localhost",
                "port": 5432,
                "name": "testdb"
            },
            "redis": {
                "host": "localhost",
                "port": 6379
            },
            "debug": True
        }
        
        with patch("builtins.open", mock_open(read_data=json.dumps(json_config))):
            config = ConfigManager.load_json_config("config.json")
            assert config["database"]["host"] == "localhost"
            assert config["database"]["port"] == 5432
            assert config["debug"] is True
        
        # 测试YAML配置
        yaml_content = """
        database:
          host: localhost
          port: 5432
          name: testdb
        redis:
          host: localhost
          port: 6379
        debug: true
        """
        
        with patch("builtins.open", mock_open(read_data=yaml_content)):
            with patch("yaml.safe_load") as mock_yaml:
                mock_yaml.return_value = json_config
                config = ConfigManager.load_yaml_config("config.yaml")
                assert config["database"]["host"] == "localhost"
    
    def test_environment_variables(self):
        """测试环境变量处理"""
        # 测试环境变量读取
        with patch.dict(os.environ, {
            "DATABASE_HOST": "prod-db.example.com",
            "DATABASE_PORT": "5432",
            "DEBUG": "false",
            "API_KEY": "secret-key-123"
        }):
            # 测试字符串环境变量
            db_host = ConfigManager.get_env("DATABASE_HOST")
            assert db_host == "prod-db.example.com"
            
            # 测试整数环境变量
            db_port = ConfigManager.get_env_int("DATABASE_PORT")
            assert db_port == 5432
            
            # 测试布尔环境变量
            debug = ConfigManager.get_env_bool("DEBUG")
            assert debug is False
            
            # 测试默认值
            missing_var = ConfigManager.get_env("MISSING_VAR", "default_value")
            assert missing_var == "default_value"
            
            # 测试必需环境变量
            api_key = ConfigManager.get_required_env("API_KEY")
            assert api_key == "secret-key-123"
            
            with pytest.raises(ValueError):
                ConfigManager.get_required_env("MISSING_REQUIRED_VAR")
    
    def test_config_merging(self):
        """测试配置合并"""
        base_config = {
            "database": {
                "host": "localhost",
                "port": 5432,
                "name": "testdb"
            },
            "debug": True,
            "features": ["feature1", "feature2"]
        }
        
        override_config = {
            "database": {
                "host": "prod-db.example.com",
                "ssl": True
            },
            "debug": False,
            "features": ["feature3"]
        }
        
        # 测试深度合并
        merged = ConfigManager.merge_configs(base_config, override_config)
        
        assert merged["database"]["host"] == "prod-db.example.com"  # 覆盖
        assert merged["database"]["port"] == 5432  # 保留
        assert merged["database"]["ssl"] is True  # 新增
        assert merged["debug"] is False  # 覆盖
        assert merged["features"] == ["feature3"]  # 覆盖数组
    
    def test_config_validation(self):
        """测试配置验证"""
        config_schema = {
            "database": {
                "required": True,
                "type": "object",
                "properties": {
                    "host": {"type": "string", "required": True},
                    "port": {"type": "integer", "min": 1, "max": 65535},
                    "name": {"type": "string", "required": True}
                }
            },
            "debug": {"type": "boolean", "default": False},
            "max_connections": {"type": "integer", "min": 1, "default": 100}
        }
        
        # 测试有效配置
        valid_config = {
            "database": {
                "host": "localhost",
                "port": 5432,
                "name": "testdb"
            },
            "debug": True
        }
        
        validated = ConfigManager.validate_config(valid_config, config_schema)
        assert validated["database"]["host"] == "localhost"
        assert validated["debug"] is True
        assert validated["max_connections"] == 100  # 默认值
        
        # 测试无效配置
        invalid_config = {
            "database": {
                "host": "localhost",
                "port": 99999,  # 超出范围
                # 缺少name字段
            }
        }
        
        with pytest.raises(ValidationError):
            ConfigManager.validate_config(invalid_config, config_schema)
    
    def test_config_encryption(self):
        """测试配置加密"""
        sensitive_config = {
            "database": {
                "password": "secret_password",
                "api_key": "secret_api_key"
            },
            "email": {
                "smtp_password": "email_password"
            }
        }
        
        sensitive_fields = ["password", "api_key", "smtp_password"]
        
        # 测试配置加密
        encrypted_config = ConfigManager.encrypt_sensitive_fields(
            sensitive_config, sensitive_fields
        )
        
        assert encrypted_config["database"]["password"] != "secret_password"
        assert encrypted_config["database"]["api_key"] != "secret_api_key"
        assert encrypted_config["email"]["smtp_password"] != "email_password"
        
        # 测试配置解密
        decrypted_config = ConfigManager.decrypt_sensitive_fields(
            encrypted_config, sensitive_fields
        )
        
        assert decrypted_config["database"]["password"] == "secret_password"
        assert decrypted_config["database"]["api_key"] == "secret_api_key"
        assert decrypted_config["email"]["smtp_password"] == "email_password"
    
    def test_config_hot_reload(self):
        """测试配置热重载"""
        config_file = "/tmp/test_config.json"
        initial_config = {"debug": False, "max_connections": 100}
        
        with patch("os.path.getmtime") as mock_mtime:
            with patch.object(ConfigManager, "load_json_config") as mock_load:
                # 初始加载
                mock_mtime.return_value = 1000
                mock_load.return_value = initial_config
                
                config_manager = ConfigManager(config_file)
                config = config_manager.get_config()
                assert config["debug"] is False
                
                # 文件未修改，不重载
                mock_mtime.return_value = 1000
                config = config_manager.get_config()
                assert mock_load.call_count == 1  # 只调用一次
                
                # 文件修改，重载
                updated_config = {"debug": True, "max_connections": 200}
                mock_mtime.return_value = 2000
                mock_load.return_value = updated_config
                
                config = config_manager.get_config()
                assert config["debug"] is True
                assert config["max_connections"] == 200
                assert mock_load.call_count == 2  # 调用两次


class TestValidationHelper:
    """验证辅助工具测试类
    
    测试数据验证、格式检查、业务规则验证等功能。
    """
    
    def test_basic_validations(self):
        """测试基础验证"""
        # 测试非空验证
        assert ValidationHelper.is_not_empty("test") is True
        assert ValidationHelper.is_not_empty("") is False
        assert ValidationHelper.is_not_empty(None) is False
        assert ValidationHelper.is_not_empty([]) is False
        assert ValidationHelper.is_not_empty([1, 2, 3]) is True
        
        # 测试长度验证
        assert ValidationHelper.validate_length("test", min_length=2, max_length=10) is True
        assert ValidationHelper.validate_length("a", min_length=2) is False
        assert ValidationHelper.validate_length("very long string", max_length=10) is False
        
        # 测试范围验证
        assert ValidationHelper.validate_range(5, min_value=1, max_value=10) is True
        assert ValidationHelper.validate_range(0, min_value=1) is False
        assert ValidationHelper.validate_range(15, max_value=10) is False
    
    def test_format_validations(self):
        """测试格式验证"""
        # 测试邮箱格式
        valid_emails = [
            "user@example.com",
            "test.email+tag@domain.co.uk",
            "user123@test-domain.com"
        ]
        
        for email in valid_emails:
            assert ValidationHelper.validate_email(email) is True
        
        invalid_emails = [
            "invalid-email",
            "@domain.com",
            "user@",
            "user..name@domain.com"
        ]
        
        for email in invalid_emails:
            assert ValidationHelper.validate_email(email) is False
        
        # 测试手机号格式
        valid_phones = [
            "13812345678",
            "15987654321",
            "+86-138-1234-5678",
            "(138) 1234-5678"
        ]
        
        for phone in valid_phones:
            assert ValidationHelper.validate_phone(phone) is True
        
        # 测试身份证号格式
        valid_id_cards = [
            "110101199001011234",
            "44030119900101123X"
        ]
        
        for id_card in valid_id_cards:
            assert ValidationHelper.validate_id_card(id_card) is True
        
        invalid_id_cards = [
            "12345678",
            "110101199013011234",  # 无效月份
            "110101199001321234"   # 无效日期
        ]
        
        for id_card in invalid_id_cards:
            assert ValidationHelper.validate_id_card(id_card) is False
    
    def test_business_rule_validations(self):
        """测试业务规则验证"""
        # 测试密码强度
        strong_passwords = [
            "StrongPass123!",
            "MySecure@Password2023",
            "Complex#Pass$word789"
        ]
        
        for password in strong_passwords:
            result = ValidationHelper.validate_password_strength(password)
            assert result["is_strong"] is True
            assert result["score"] >= 3
        
        weak_passwords = [
            "123456",
            "password",
            "abc123"
        ]
        
        for password in weak_passwords:
            result = ValidationHelper.validate_password_strength(password)
            assert result["is_strong"] is False
            assert len(result["suggestions"]) > 0
        
        # 测试年龄验证
        assert ValidationHelper.validate_age(25) is True
        assert ValidationHelper.validate_age(0) is False
        assert ValidationHelper.validate_age(150) is False
        assert ValidationHelper.validate_age(-5) is False
        
        # 测试日期范围验证
        today = datetime.now().date()
        past_date = today - timedelta(days=30)
        future_date = today + timedelta(days=30)
        
        assert ValidationHelper.validate_date_range(past_date, today) is True
        assert ValidationHelper.validate_date_range(future_date, today) is False
    
    def test_file_validations(self):
        """测试文件验证"""
        # 测试文件扩展名
        allowed_extensions = [".jpg", ".png", ".pdf", ".docx"]
        
        assert ValidationHelper.validate_file_extension("image.jpg", allowed_extensions) is True
        assert ValidationHelper.validate_file_extension("document.pdf", allowed_extensions) is True
        assert ValidationHelper.validate_file_extension("script.exe", allowed_extensions) is False
        
        # 测试文件大小
        assert ValidationHelper.validate_file_size(1024, max_size=2048) is True  # 1KB < 2KB
        assert ValidationHelper.validate_file_size(3072, max_size=2048) is False  # 3KB > 2KB
        
        # 测试MIME类型
        allowed_mime_types = ["image/jpeg", "image/png", "application/pdf"]
        
        assert ValidationHelper.validate_mime_type("image/jpeg", allowed_mime_types) is True
        assert ValidationHelper.validate_mime_type("application/exe", allowed_mime_types) is False
    
    def test_data_structure_validations(self):
        """测试数据结构验证"""
        # 测试JSON结构验证
        schema = {
            "type": "object",
            "properties": {
                "name": {"type": "string", "required": True},
                "age": {"type": "integer", "minimum": 0, "maximum": 150},
                "email": {"type": "string", "format": "email"}
            },
            "required": ["name", "email"]
        }
        
        valid_data = {
            "name": "张三",
            "age": 25,
            "email": "zhangsan@example.com"
        }
        
        assert ValidationHelper.validate_json_schema(valid_data, schema) is True
        
        invalid_data = {
            "name": "李四",
            "age": 200,  # 超出范围
            "email": "invalid-email"  # 无效邮箱
        }
        
        assert ValidationHelper.validate_json_schema(invalid_data, schema) is False
        
        # 测试数组验证
        valid_array = [1, 2, 3, 4, 5]
        assert ValidationHelper.validate_array(valid_array, min_length=3, max_length=10) is True
        assert ValidationHelper.validate_array(valid_array, item_type=int) is True
        
        invalid_array = ["a", "b", "c"]
        assert ValidationHelper.validate_array(invalid_array, item_type=int) is False
    
    def test_custom_validators(self):
        """测试自定义验证器"""
        # 注册自定义验证器
        def validate_username(username):
            """验证用户名：3-20字符，只能包含字母、数字、下划线"""
            if not username or len(username) < 3 or len(username) > 20:
                return False
            return all(c.isalnum() or c == '_' for c in username)
        
        ValidationHelper.register_validator("username", validate_username)
        
        # 测试自定义验证器
        assert ValidationHelper.validate("user123", "username") is True
        assert ValidationHelper.validate("test_user", "username") is True
        assert ValidationHelper.validate("ab", "username") is False  # 太短
        assert ValidationHelper.validate("user@name", "username") is False  # 包含特殊字符
        
        # 测试验证器链
        validators = ["not_empty", "username"]
        assert ValidationHelper.validate_chain("valid_user", validators) is True
        assert ValidationHelper.validate_chain("", validators) is False  # 空字符串
        assert ValidationHelper.validate_chain("invalid@user", validators) is False  # 无效用户名
    
    def test_validation_messages(self):
        """测试验证消息"""
        # 测试带消息的验证
        result = ValidationHelper.validate_with_message(
            "", "not_empty", "字段不能为空"
        )
        assert result["is_valid"] is False
        assert result["message"] == "字段不能为空"
        
        result = ValidationHelper.validate_with_message(
            "test", "not_empty", "字段不能为空"
        )
        assert result["is_valid"] is True
        assert result["message"] is None
        
        # 测试多重验证消息
        data = {
            "username": "",
            "email": "invalid-email",
            "age": -5
        }
        
        validation_rules = {
            "username": [("not_empty", "用户名不能为空")],
            "email": [("email", "邮箱格式不正确")],
            "age": [("range", "年龄必须在0-150之间", {"min": 0, "max": 150})]
        }
        
        results = ValidationHelper.validate_multiple(data, validation_rules)
        
        assert results["is_valid"] is False
        assert len(results["errors"]) == 3
        assert "用户名不能为空" in results["errors"]["username"]
        assert "邮箱格式不正确" in results["errors"]["email"]
        assert "年龄必须在0-150之间" in results["errors"]["age"]


class TestCacheHelper:
    """缓存辅助工具测试类
    
    测试内存缓存、Redis缓存、缓存策略等功能。
    """
    
    def test_memory_cache(self):
        """测试内存缓存"""
        cache = CacheHelper.create_memory_cache(max_size=100)
        
        # 测试缓存设置和获取
        cache.set("key1", "value1")
        assert cache.get("key1") == "value1"
        
        # 测试缓存过期
        cache.set("key2", "value2", ttl=1)  # 1秒过期
        assert cache.get("key2") == "value2"
        
        import time
        time.sleep(1.1)
        assert cache.get("key2") is None
        
        # 测试缓存删除
        cache.set("key3", "value3")
        assert cache.get("key3") == "value3"
        cache.delete("key3")
        assert cache.get("key3") is None
        
        # 测试缓存清空
        cache.set("key4", "value4")
        cache.set("key5", "value5")
        cache.clear()
        assert cache.get("key4") is None
        assert cache.get("key5") is None
    
    def test_cache_decorators(self):
        """测试缓存装饰器"""
        call_count = 0
        
        @CacheHelper.cache_result(ttl=60)
        def expensive_function(x, y):
            nonlocal call_count
            call_count += 1
            return x + y
        
        # 第一次调用
        result1 = expensive_function(1, 2)
        assert result1 == 3
        assert call_count == 1
        
        # 第二次调用相同参数，应该使用缓存
        result2 = expensive_function(1, 2)
        assert result2 == 3
        assert call_count == 1  # 没有增加
        
        # 调用不同参数
        result3 = expensive_function(2, 3)
        assert result3 == 5
        assert call_count == 2  # 增加了
    
    def test_cache_strategies(self):
        """测试缓存策略"""
        # 测试LRU策略
        lru_cache = CacheHelper.create_lru_cache(max_size=3)
        
        lru_cache.set("a", 1)
        lru_cache.set("b", 2)
        lru_cache.set("c", 3)
        
        # 访问a，使其成为最近使用
        lru_cache.get("a")
        
        # 添加新项，应该淘汰b（最少使用）
        lru_cache.set("d", 4)
        
        assert lru_cache.get("a") == 1  # 仍然存在
        assert lru_cache.get("b") is None  # 被淘汰
        assert lru_cache.get("c") == 3  # 仍然存在
        assert lru_cache.get("d") == 4  # 新添加
        
        # 测试LFU策略
        lfu_cache = CacheHelper.create_lfu_cache(max_size=3)
        
        lfu_cache.set("x", 1)
        lfu_cache.set("y", 2)
        lfu_cache.set("z", 3)
        
        # 多次访问x
        lfu_cache.get("x")
        lfu_cache.get("x")
        lfu_cache.get("x")
        
        # 访问y一次
        lfu_cache.get("y")
        
        # 添加新项，应该淘汰z（最少使用）
        lfu_cache.set("w", 4)
        
        assert lfu_cache.get("x") == 1  # 仍然存在（最常使用）
        assert lfu_cache.get("y") == 2  # 仍然存在
        assert lfu_cache.get("z") is None  # 被淘汰
        assert lfu_cache.get("w") == 4  # 新添加
    
    def test_cache_serialization(self):
        """测试缓存序列化"""
        # 测试对象缓存
        cache = CacheHelper.create_memory_cache()
        
        complex_object = {
            "user": {
                "name": "张三",
                "age": 25,
                "preferences": ["python", "testing"]
            },
            "timestamp": datetime.now().isoformat()
        }
        
        cache.set("complex_key", complex_object)
        retrieved = cache.get("complex_key")
        
        assert retrieved["user"]["name"] == "张三"
        assert retrieved["user"]["age"] == 25
        assert retrieved["user"]["preferences"] == ["python", "testing"]
    
    def test_cache_statistics(self):
        """测试缓存统计"""
        cache = CacheHelper.create_memory_cache()
        
        # 初始统计
        stats = cache.get_stats()
        assert stats["hits"] == 0
        assert stats["misses"] == 0
        assert stats["size"] == 0
        
        # 设置一些值
        cache.set("key1", "value1")
        cache.set("key2", "value2")
        
        stats = cache.get_stats()
        assert stats["size"] == 2
        
        # 命中和未命中
        cache.get("key1")  # 命中
        cache.get("key3")  # 未命中
        
        stats = cache.get_stats()
        assert stats["hits"] == 1
        assert stats["misses"] == 1
        assert stats["hit_rate"] == 0.5


class TestLogHelper:
    """日志辅助工具测试类
    
    测试日志配置、格式化、过滤、轮转等功能。
    """
    
    def test_logger_creation(self):
        """测试日志器创建"""
        # 测试基础日志器
        logger = LogHelper.create_logger("test_logger")
        assert logger.name == "test_logger"
        
        # 测试带配置的日志器
        config = {
            "level": "DEBUG",
            "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            "handlers": ["console", "file"]
        }
        
        logger_with_config = LogHelper.create_logger("configured_logger", config)
        assert logger_with_config.name == "configured_logger"
    
    def test_log_formatting(self):
        """测试日志格式化"""
        # 测试JSON格式
        json_formatter = LogHelper.create_json_formatter()
        
        import logging
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=10,
            msg="测试消息",
            args=(),
            exc_info=None
        )
        
        formatted = json_formatter.format(record)
        import json
        parsed = json.loads(formatted)
        
        assert parsed["level"] == "INFO"
        assert parsed["message"] == "测试消息"
        assert "timestamp" in parsed
        
        # 测试结构化格式
        structured_formatter = LogHelper.create_structured_formatter()
        structured = structured_formatter.format(record)
        
        assert "INFO" in structured
        assert "测试消息" in structured
    
    def test_log_filtering(self):
        """测试日志过滤"""
        # 创建敏感信息过滤器
        sensitive_filter = LogHelper.create_sensitive_filter([
            "password", "token", "secret"
        ])
        
        import logging
        
        # 测试包含敏感信息的日志
        sensitive_record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=10,
            msg="User login with password=secret123 and token=abc123",
            args=(),
            exc_info=None
        )
        
        # 应用过滤器
        filtered = sensitive_filter.filter(sensitive_record)
        assert "password=***" in sensitive_record.getMessage()
        assert "token=***" in sensitive_record.getMessage()
        assert "secret123" not in sensitive_record.getMessage()
        
        # 测试级别过滤器
        level_filter = LogHelper.create_level_filter(min_level="WARNING")
        
        info_record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="test.py",
            lineno=10, msg="Info message", args=(), exc_info=None
        )
        
        warning_record = logging.LogRecord(
            name="test", level=logging.WARNING, pathname="test.py",
            lineno=10, msg="Warning message", args=(), exc_info=None
        )
        
        assert level_filter.filter(info_record) is False
        assert level_filter.filter(warning_record) is True
    
    def test_log_rotation(self):
        """测试日志轮转"""
        with tempfile.TemporaryDirectory() as temp_dir:
            log_file = os.path.join(temp_dir, "test.log")
            
            # 创建轮转处理器
            rotating_handler = LogHelper.create_rotating_handler(
                log_file,
                max_bytes=1024,  # 1KB
                backup_count=3
            )
            
            logger = LogHelper.create_logger("rotating_test")
            logger.addHandler(rotating_handler)
            
            # 写入大量日志触发轮转
            for i in range(100):
                logger.info(f"这是第{i}条测试日志消息，用于测试日志轮转功能")
            
            # 检查是否创建了轮转文件
            log_files = [f for f in os.listdir(temp_dir) if f.startswith("test.log")]
            assert len(log_files) > 1  # 应该有多个日志文件
    
    def test_log_context(self):
        """测试日志上下文"""
        logger = LogHelper.create_logger("context_test")
        
        # 测试请求上下文
        with LogHelper.request_context(request_id="req-123", user_id="user-456"):
            # 在上下文中的日志应该包含请求信息
            logger.info("处理用户请求")
            
            # 可以通过LogHelper获取当前上下文
            context = LogHelper.get_current_context()
            assert context["request_id"] == "req-123"
            assert context["user_id"] == "user-456"
        
        # 测试嵌套上下文
        with LogHelper.request_context(request_id="req-123"):
            with LogHelper.user_context(user_id="user-456", role="admin"):
                logger.info("管理员操作")
                
                context = LogHelper.get_current_context()
                assert context["request_id"] == "req-123"
                assert context["user_id"] == "user-456"
                assert context["role"] == "admin"
    
    def test_log_metrics(self):
        """测试日志指标"""
        # 创建指标收集器
        metrics_collector = LogHelper.create_metrics_collector()
        
        logger = LogHelper.create_logger("metrics_test")
        logger.addHandler(metrics_collector)
        
        # 记录不同级别的日志
        logger.debug("调试信息")
        logger.info("信息日志")
        logger.warning("警告信息")
        logger.error("错误信息")
        logger.critical("严重错误")
        
        # 获取指标
        metrics = metrics_collector.get_metrics()
        
        assert metrics["total_logs"] == 5
        assert metrics["debug_count"] == 1
        assert metrics["info_count"] == 1
        assert metrics["warning_count"] == 1
        assert metrics["error_count"] == 1
        assert metrics["critical_count"] == 1
        
        # 测试错误率
        error_rate = metrics["error_rate"]
        assert error_rate == 0.4  # 2个错误级别日志 / 5个总日志
    
    def test_log_aggregation(self):
        """测试日志聚合"""
        # 创建日志聚合器
        aggregator = LogHelper.create_log_aggregator()
        
        # 模拟多个日志源
        sources = ["api", "database", "cache", "queue"]
        
        for source in sources:
            logger = LogHelper.create_logger(source)
            aggregator.add_logger(logger)
            
            # 记录一些日志
            logger.info(f"{source}服务启动")
            logger.warning(f"{source}服务负载较高")
        
        # 获取聚合结果
        aggregated_logs = aggregator.get_aggregated_logs()
        
        assert len(aggregated_logs) == 8  # 4个源 * 2条日志
        
        # 按级别聚合
        by_level = aggregator.aggregate_by_level()
        assert by_level["INFO"] == 4
        assert by_level["WARNING"] == 4
        
        # 按源聚合
        by_source = aggregator.aggregate_by_source()
        for source in sources:
            assert by_source[source] == 2


if __name__ == "__main__":
    pytest.main([__file__])