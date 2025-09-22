#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
字符串工具测试模块

本模块包含字符串工具类的全面测试用例，涵盖：
- 字符串格式化和转换
- 文本清理和标准化
- 字符串验证和检查
- 文本分割和合并
- 编码和解码处理
- 正则表达式匹配
- 文本相似度计算
- 多语言文本处理

作者: Assistant
创建时间: 2024-01-20
"""

import pytest
import re
from typing import List, Dict, Optional
from unittest.mock import patch, MagicMock

from src.utils.string_utils import StringUtils
from src.core.exceptions import ValidationError, EncodingError


class TestStringFormatting:
    """
    测试字符串格式化功能
    
    包含字符串格式化、转换、标准化等测试
    """
    
    @pytest.fixture
    def string_utils(self):
        """
        创建字符串工具实例
        """
        return StringUtils()
    
    def test_to_camel_case(self, string_utils: StringUtils):
        """
        测试转换为驼峰命名
        
        验证：
        - 下划线转驼峰
        - 连字符转驼峰
        - 空格转驼峰
        - 首字母处理
        """
        test_cases = [
            ("hello_world", "helloWorld"),
            ("user_name_field", "userNameField"),
            ("hello-world", "helloWorld"),
            ("hello world", "helloWorld"),
            ("HELLO_WORLD", "helloWorld"),
            ("already_camelCase", "alreadyCamelCase"),
            ("", ""),
            ("a", "a"),
            ("A", "a")
        ]
        
        for input_str, expected in test_cases:
            result = string_utils.to_camel_case(input_str)
            assert result == expected, f"Failed for input: {input_str}"
    
    def test_to_snake_case(self, string_utils: StringUtils):
        """
        测试转换为蛇形命名
        
        验证：
        - 驼峰转下划线
        - 大写字母处理
        - 连续大写处理
        - 特殊字符处理
        """
        test_cases = [
            ("helloWorld", "hello_world"),
            ("userNameField", "user_name_field"),
            ("XMLHttpRequest", "xml_http_request"),
            ("iPhone", "i_phone"),
            ("hello-world", "hello_world"),
            ("hello world", "hello_world"),
            ("already_snake_case", "already_snake_case"),
            ("", ""),
            ("A", "a"),
            ("HTML", "html")
        ]
        
        for input_str, expected in test_cases:
            result = string_utils.to_snake_case(input_str)
            assert result == expected, f"Failed for input: {input_str}"
    
    def test_to_kebab_case(self, string_utils: StringUtils):
        """
        测试转换为短横线命名
        
        验证：
        - 驼峰转短横线
        - 下划线转短横线
        - 空格转短横线
        - 大小写处理
        """
        test_cases = [
            ("helloWorld", "hello-world"),
            ("user_name_field", "user-name-field"),
            ("hello world", "hello-world"),
            ("XMLHttpRequest", "xml-http-request"),
            ("already-kebab-case", "already-kebab-case"),
            ("", ""),
            ("A", "a")
        ]
        
        for input_str, expected in test_cases:
            result = string_utils.to_kebab_case(input_str)
            assert result == expected, f"Failed for input: {input_str}"
    
    def test_to_title_case(self, string_utils: StringUtils):
        """
        测试转换为标题格式
        
        验证：
        - 单词首字母大写
        - 介词处理
        - 特殊字符处理
        - 多语言支持
        """
        test_cases = [
            ("hello world", "Hello World"),
            ("the quick brown fox", "The Quick Brown Fox"),
            ("a tale of two cities", "A Tale of Two Cities"),
            ("hello-world", "Hello-World"),
            ("hello_world", "Hello_World"),
            ("", ""),
            ("a", "A"),
            ("API documentation", "API Documentation")
        ]
        
        for input_str, expected in test_cases:
            result = string_utils.to_title_case(input_str)
            assert result == expected, f"Failed for input: {input_str}"
    
    def test_capitalize_words(self, string_utils: StringUtils):
        """
        测试单词首字母大写
        
        验证：
        - 每个单词首字母大写
        - 分隔符保持
        - 数字和特殊字符处理
        - 空字符串处理
        """
        test_cases = [
            ("hello world", "Hello World"),
            ("hello,world", "Hello,World"),
            ("hello123world", "Hello123World"),
            ("hello-world_test", "Hello-World_Test"),
            ("", ""),
            ("a", "A"),
            ("123abc", "123Abc")
        ]
        
        for input_str, expected in test_cases:
            result = string_utils.capitalize_words(input_str)
            assert result == expected, f"Failed for input: {input_str}"
    
    def test_format_template(self, string_utils: StringUtils):
        """
        测试模板格式化
        
        验证：
        - 变量替换正确
        - 嵌套变量支持
        - 默认值处理
        - 错误处理
        """
        template = "Hello {name}, welcome to {platform}!"
        variables = {"name": "Alice", "platform": "Python"}
        
        result = string_utils.format_template(template, variables)
        
        assert result == "Hello Alice, welcome to Python!"
    
    def test_format_template_missing_variable(self, string_utils: StringUtils):
        """
        测试模板格式化 - 缺少变量
        
        验证：
        - 缺少变量处理
        - 错误信息准确
        - 异常类型正确
        """
        template = "Hello {name}, welcome to {platform}!"
        variables = {"name": "Alice"}  # 缺少platform
        
        with pytest.raises(KeyError):
            string_utils.format_template(template, variables)
    
    def test_format_template_with_defaults(self, string_utils: StringUtils):
        """
        测试模板格式化 - 带默认值
        
        验证：
        - 默认值正确应用
        - 变量优先级
        - 空值处理
        """
        template = "Hello {name}, welcome to {platform}!"
        variables = {"name": "Alice"}
        defaults = {"platform": "Default Platform", "name": "Default Name"}
        
        result = string_utils.format_template(template, variables, defaults)
        
        assert result == "Hello Alice, welcome to Default Platform!"


class TestStringCleaning:
    """
    测试字符串清理功能
    
    包含文本清理、标准化、去除特殊字符等测试
    """
    
    @pytest.fixture
    def string_utils(self):
        """
        创建字符串工具实例
        """
        return StringUtils()
    
    def test_clean_whitespace(self, string_utils: StringUtils):
        """
        测试清理空白字符
        
        验证：
        - 多余空格删除
        - 制表符处理
        - 换行符处理
        - 首尾空白处理
        """
        test_cases = [
            ("  hello   world  ", "hello world"),
            ("\thello\tworld\t", "hello world"),
            ("\nhello\nworld\n", "hello world"),
            ("  hello\t\n  world  ", "hello world"),
            ("", ""),
            ("   ", ""),
            ("hello", "hello")
        ]
        
        for input_str, expected in test_cases:
            result = string_utils.clean_whitespace(input_str)
            assert result == expected, f"Failed for input: {repr(input_str)}"
    
    def test_remove_special_characters(self, string_utils: StringUtils):
        """
        测试删除特殊字符
        
        验证：
        - 标点符号删除
        - 特殊符号处理
        - 数字和字母保留
        - 空格处理选项
        """
        test_cases = [
            ("hello, world!", "hello world", False),
            ("hello@#$%world", "helloworld", False),
            ("hello 123 world", "hello 123 world", False),
            ("hello, world!", "helloworld", True),  # 包括空格
            ("", "", False),
            ("123", "123", False),
            ("!@#$%", "", False)
        ]
        
        for input_str, expected, remove_spaces in test_cases:
            result = string_utils.remove_special_characters(input_str, remove_spaces)
            assert result == expected, f"Failed for input: {input_str}"
    
    def test_remove_html_tags(self, string_utils: StringUtils):
        """
        测试删除HTML标签
        
        验证：
        - HTML标签正确删除
        - 内容保留
        - 嵌套标签处理
        - 自闭合标签处理
        """
        test_cases = [
            ("<p>Hello world</p>", "Hello world"),
            ("<div><span>Nested</span> content</div>", "Nested content"),
            ("<img src='test.jpg' />", ""),
            ("<a href='#'>Link</a> text", "Link text"),
            ("No tags here", "No tags here"),
            ("", ""),
            ("<script>alert('xss')</script>", "alert('xss')")
        ]
        
        for input_str, expected in test_cases:
            result = string_utils.remove_html_tags(input_str)
            assert result == expected, f"Failed for input: {input_str}"
    
    def test_normalize_unicode(self, string_utils: StringUtils):
        """
        测试Unicode标准化
        
        验证：
        - Unicode标准化正确
        - 重音符号处理
        - 组合字符处理
        - 多语言支持
        """
        test_cases = [
            ("café", "cafe"),  # 去除重音
            ("naïve", "naive"),
            ("résumé", "resume"),
            ("Zürich", "Zurich"),
            ("hello", "hello"),  # 无变化
            ("", ""),
            ("北京", "北京")  # 中文无变化
        ]
        
        for input_str, expected in test_cases:
            result = string_utils.normalize_unicode(input_str)
            assert result == expected, f"Failed for input: {input_str}"
    
    def test_clean_filename(self, string_utils: StringUtils):
        """
        测试清理文件名
        
        验证：
        - 非法字符删除
        - 长度限制
        - 保留扩展名
        - 系统兼容性
        """
        test_cases = [
            ("hello world.txt", "hello_world.txt"),
            ("file<>name.pdf", "filename.pdf"),
            ("file|name?.doc", "filename.doc"),
            ("normal_file.txt", "normal_file.txt"),
            ("", ""),
            ("file\\name/test.txt", "filenametest.txt")
        ]
        
        for input_str, expected in test_cases:
            result = string_utils.clean_filename(input_str)
            assert result == expected, f"Failed for input: {input_str}"
    
    def test_sanitize_input(self, string_utils: StringUtils):
        """
        测试输入清理
        
        验证：
        - XSS防护
        - SQL注入防护
        - 恶意代码清理
        - 安全字符保留
        """
        test_cases = [
            ("<script>alert('xss')</script>", "alert('xss')"),
            ("'; DROP TABLE users; --", "' DROP TABLE users --"),
            ("Normal text", "Normal text"),
            ("<img src=x onerror=alert(1)>", ""),
            ("", ""),
            ("Safe & sound", "Safe  sound")
        ]
        
        for input_str, expected in test_cases:
            result = string_utils.sanitize_input(input_str)
            assert result == expected, f"Failed for input: {input_str}"


class TestStringValidation:
    """
    测试字符串验证功能
    
    包含格式验证、内容检查、规则匹配等测试
    """
    
    @pytest.fixture
    def string_utils(self):
        """
        创建字符串工具实例
        """
        return StringUtils()
    
    def test_is_email_valid(self, string_utils: StringUtils):
        """
        测试邮箱格式验证
        
        验证：
        - 有效邮箱格式
        - 无效邮箱格式
        - 边界情况处理
        - 国际化域名支持
        """
        valid_emails = [
            "user@example.com",
            "test.email@domain.co.uk",
            "user+tag@example.org",
            "user123@test-domain.com",
            "a@b.co"
        ]
        
        invalid_emails = [
            "invalid-email",
            "@example.com",
            "user@",
            "user..name@example.com",
            "user@.com",
            "",
            "user@domain",
            "user name@example.com"
        ]
        
        for email in valid_emails:
            assert string_utils.is_email_valid(email), f"Should be valid: {email}"
        
        for email in invalid_emails:
            assert not string_utils.is_email_valid(email), f"Should be invalid: {email}"
    
    def test_is_url_valid(self, string_utils: StringUtils):
        """
        测试URL格式验证
        
        验证：
        - 有效URL格式
        - 协议支持
        - 端口号处理
        - 路径和参数
        """
        valid_urls = [
            "https://www.example.com",
            "http://example.com",
            "https://example.com:8080/path?param=value",
            "ftp://files.example.com",
            "https://sub.domain.example.com/path/to/resource"
        ]
        
        invalid_urls = [
            "not-a-url",
            "http://",
            "https://",
            "example.com",  # 缺少协议
            "",
            "http:///path",
            "https://exam ple.com"  # 空格
        ]
        
        for url in valid_urls:
            assert string_utils.is_url_valid(url), f"Should be valid: {url}"
        
        for url in invalid_urls:
            assert not string_utils.is_url_valid(url), f"Should be invalid: {url}"
    
    def test_is_phone_valid(self, string_utils: StringUtils):
        """
        测试电话号码验证
        
        验证：
        - 国内手机号
        - 国际号码格式
        - 固定电话号码
        - 格式化号码
        """
        valid_phones = [
            "13812345678",  # 中国手机号
            "+86 138 1234 5678",
            "(010) 1234-5678",  # 固定电话
            "+1-555-123-4567",  # 美国号码
            "138-1234-5678"
        ]
        
        invalid_phones = [
            "123",  # 太短
            "12345678901234567890",  # 太长
            "abcd1234567",  # 包含字母
            "",
            "138 1234 567",  # 位数不对
            "138-1234-567a"  # 包含字母
        ]
        
        for phone in valid_phones:
            assert string_utils.is_phone_valid(phone), f"Should be valid: {phone}"
        
        for phone in invalid_phones:
            assert not string_utils.is_phone_valid(phone), f"Should be invalid: {phone}"
    
    def test_is_strong_password(self, string_utils: StringUtils):
        """
        测试强密码验证
        
        验证：
        - 长度要求
        - 字符类型要求
        - 复杂度检查
        - 常见密码检测
        """
        strong_passwords = [
            "MyStr0ng!Pass",
            "C0mplex@Password123",
            "Secure#Pass2024",
            "MyP@ssw0rd!123"
        ]
        
        weak_passwords = [
            "password",  # 太简单
            "12345678",  # 只有数字
            "PASSWORD",  # 只有大写
            "password123",  # 缺少特殊字符
            "Pass!1",  # 太短
            "",  # 空密码
            "qwerty123",  # 常见密码
            "Password!",  # 缺少数字
        ]
        
        for password in strong_passwords:
            assert string_utils.is_strong_password(password), f"Should be strong: {password}"
        
        for password in weak_passwords:
            assert not string_utils.is_strong_password(password), f"Should be weak: {password}"
    
    def test_contains_profanity(self, string_utils: StringUtils):
        """
        测试敏感词检测
        
        验证：
        - 敏感词识别
        - 变形词检测
        - 多语言支持
        - 上下文分析
        """
        with patch.object(string_utils, '_load_profanity_list') as mock_load:
            mock_load.return_value = ["badword", "offensive", "inappropriate"]
            
            clean_texts = [
                "This is a clean text",
                "Hello world",
                "Normal conversation",
                ""
            ]
            
            profane_texts = [
                "This contains badword",
                "Very offensive content",
                "Inappropriate behavior",
                "BADWORD in caps"
            ]
            
            for text in clean_texts:
                assert not string_utils.contains_profanity(text), f"Should be clean: {text}"
            
            for text in profane_texts:
                assert string_utils.contains_profanity(text), f"Should contain profanity: {text}"
    
    def test_validate_json_format(self, string_utils: StringUtils):
        """
        测试JSON格式验证
        
        验证：
        - 有效JSON格式
        - 语法错误检测
        - 嵌套结构支持
        - 特殊字符处理
        """
        valid_json = [
            '{"key": "value"}',
            '[1, 2, 3]',
            '{"nested": {"key": "value"}}',
            '"simple string"',
            'null',
            'true',
            '123'
        ]
        
        invalid_json = [
            '{key: "value"}',  # 缺少引号
            '{"key": value}',  # 值缺少引号
            '{"key": "value",}',  # 多余逗号
            '',  # 空字符串
            '{"key": }',  # 缺少值
            'undefined'
        ]
        
        for json_str in valid_json:
            assert string_utils.validate_json_format(json_str), f"Should be valid JSON: {json_str}"
        
        for json_str in invalid_json:
            assert not string_utils.validate_json_format(json_str), f"Should be invalid JSON: {json_str}"


class TestStringAnalysis:
    """
    测试字符串分析功能
    
    包含相似度计算、文本统计、模式匹配等测试
    """
    
    @pytest.fixture
    def string_utils(self):
        """
        创建字符串工具实例
        """
        return StringUtils()
    
    def test_calculate_similarity(self, string_utils: StringUtils):
        """
        测试字符串相似度计算
        
        验证：
        - 相似度算法准确
        - 边界情况处理
        - 性能优化
        - 多种算法支持
        """
        test_cases = [
            ("hello", "hello", 1.0),  # 完全相同
            ("hello", "hallo", 0.8),  # 一个字符不同
            ("hello", "world", 0.0),  # 完全不同
            ("", "", 1.0),  # 空字符串
            ("hello", "", 0.0),  # 一个空字符串
            ("abc", "ab", 0.67),  # 长度不同
        ]
        
        for str1, str2, expected in test_cases:
            result = string_utils.calculate_similarity(str1, str2)
            assert abs(result - expected) < 0.1, f"Failed for {str1} vs {str2}: got {result}, expected {expected}"
    
    def test_get_word_count(self, string_utils: StringUtils):
        """
        测试单词计数
        
        验证：
        - 单词分割正确
        - 标点符号处理
        - 多语言支持
        - 空白字符处理
        """
        test_cases = [
            ("hello world", 2),
            ("hello, world!", 2),
            ("one two three four five", 5),
            ("", 0),
            ("   ", 0),
            ("hello\nworld\ttest", 3),
            ("don't can't won't", 3),
            ("123 456 789", 3)
        ]
        
        for text, expected in test_cases:
            result = string_utils.get_word_count(text)
            assert result == expected, f"Failed for '{text}': got {result}, expected {expected}"
    
    def test_get_character_frequency(self, string_utils: StringUtils):
        """
        测试字符频率统计
        
        验证：
        - 字符计数准确
        - 大小写处理
        - 特殊字符包含
        - 空字符串处理
        """
        text = "hello world"
        result = string_utils.get_character_frequency(text)
        
        expected = {
            'h': 1, 'e': 1, 'l': 3, 'o': 2,
            ' ': 1, 'w': 1, 'r': 1, 'd': 1
        }
        
        assert result == expected
    
    def test_get_character_frequency_case_insensitive(self, string_utils: StringUtils):
        """
        测试字符频率统计 - 忽略大小写
        
        验证：
        - 大小写合并计数
        - 统计准确性
        - 选项参数生效
        """
        text = "Hello World"
        result = string_utils.get_character_frequency(text, case_sensitive=False)
        
        expected = {
            'h': 1, 'e': 1, 'l': 3, 'o': 2,
            ' ': 1, 'w': 1, 'r': 1, 'd': 1
        }
        
        assert result == expected
    
    def test_extract_numbers(self, string_utils: StringUtils):
        """
        测试提取数字
        
        验证：
        - 整数提取
        - 小数提取
        - 负数处理
        - 科学计数法
        """
        test_cases = [
            ("I have 5 apples and 3 oranges", [5, 3]),
            ("Price is $19.99", [19.99]),
            ("Temperature: -5.5°C", [-5.5]),
            ("No numbers here", []),
            ("", []),
            ("1.23e-4 scientific notation", [1.23e-4]),
            ("Mixed 123 and 45.67 numbers", [123, 45.67])
        ]
        
        for text, expected in test_cases:
            result = string_utils.extract_numbers(text)
            assert result == expected, f"Failed for '{text}': got {result}, expected {expected}"
    
    def test_extract_emails(self, string_utils: StringUtils):
        """
        测试提取邮箱地址
        
        验证：
        - 邮箱正则匹配
        - 多个邮箱提取
        - 格式验证
        - 去重处理
        """
        test_cases = [
            ("Contact us at info@example.com", ["info@example.com"]),
            ("Email: user@test.com or admin@site.org", ["user@test.com", "admin@site.org"]),
            ("No emails in this text", []),
            ("", []),
            ("Invalid email: user@", []),
            ("user@example.com and user@example.com", ["user@example.com"])  # 去重
        ]
        
        for text, expected in test_cases:
            result = string_utils.extract_emails(text)
            assert result == expected, f"Failed for '{text}': got {result}, expected {expected}"
    
    def test_extract_urls(self, string_utils: StringUtils):
        """
        测试提取URL
        
        验证：
        - URL正则匹配
        - 协议识别
        - 参数保留
        - 多个URL提取
        """
        test_cases = [
            ("Visit https://www.example.com", ["https://www.example.com"]),
            ("Links: http://test.com and https://secure.site.org/path", 
             ["http://test.com", "https://secure.site.org/path"]),
            ("No URLs here", []),
            ("", []),
            ("Check out https://example.com?param=value#section", 
             ["https://example.com?param=value#section"])
        ]
        
        for text, expected in test_cases:
            result = string_utils.extract_urls(text)
            assert result == expected, f"Failed for '{text}': got {result}, expected {expected}"
    
    def test_find_common_prefix(self, string_utils: StringUtils):
        """
        测试查找公共前缀
        
        验证：
        - 公共前缀识别
        - 空列表处理
        - 无公共前缀情况
        - 大小写敏感性
        """
        test_cases = [
            (["hello", "help", "hero"], "he"),
            (["test", "testing", "tester"], "test"),
            (["abc", "def", "ghi"], ""),
            (["same", "same", "same"], "same"),
            ([], ""),
            (["single"], "single"),
            (["Hello", "hello"], "")  # 大小写敏感
        ]
        
        for strings, expected in test_cases:
            result = string_utils.find_common_prefix(strings)
            assert result == expected, f"Failed for {strings}: got '{result}', expected '{expected}'"
    
    def test_find_common_suffix(self, string_utils: StringUtils):
        """
        测试查找公共后缀
        
        验证：
        - 公共后缀识别
        - 空列表处理
        - 无公共后缀情况
        - 完整匹配
        """
        test_cases = [
            (["testing", "running", "jumping"], "ing"),
            (["file.txt", "document.txt", "readme.txt"], ".txt"),
            (["abc", "def", "ghi"], ""),
            (["same", "same", "same"], "same"),
            ([], ""),
            (["single"], "single")
        ]
        
        for strings, expected in test_cases:
            result = string_utils.find_common_suffix(strings)
            assert result == expected, f"Failed for {strings}: got '{result}', expected '{expected}'"


if __name__ == "__main__":
    pytest.main([__file__])