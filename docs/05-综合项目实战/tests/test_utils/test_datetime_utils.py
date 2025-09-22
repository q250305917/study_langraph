#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
日期时间工具测试模块

本模块包含日期时间工具类的全面测试用例，涵盖：
- 日期时间格式化和解析
- 时区转换和处理
- 日期计算和比较
- 时间间隔计算
- 工作日和节假日处理
- 时间戳转换
- 相对时间计算
- 日期验证和校正

作者: Assistant
创建时间: 2024-01-20
"""

import pytest
from datetime import datetime, date, time, timedelta, timezone
from unittest.mock import patch, MagicMock
from typing import Optional, List
import pytz

from src.utils.datetime_utils import DateTimeUtils
from src.core.exceptions import DateTimeError, ValidationError


class TestDateTimeFormatting:
    """
    测试日期时间格式化功能
    
    包含日期时间格式化、解析、转换等测试
    """
    
    @pytest.fixture
    def datetime_utils(self):
        """
        创建日期时间工具实例
        """
        return DateTimeUtils()
    
    @pytest.fixture
    def sample_datetime(self):
        """
        创建示例日期时间
        """
        return datetime(2024, 1, 20, 15, 30, 45, 123456)
    
    def test_format_datetime_default(self, datetime_utils: DateTimeUtils, sample_datetime: datetime):
        """
        测试默认格式化日期时间
        
        验证：
        - 默认格式正确
        - 时间精度保持
        - 本地化处理
        """
        result = datetime_utils.format_datetime(sample_datetime)
        
        # 默认格式应该是 ISO 8601
        expected = "2024-01-20T15:30:45"
        assert result == expected
    
    def test_format_datetime_custom(self, datetime_utils: DateTimeUtils, sample_datetime: datetime):
        """
        测试自定义格式化日期时间
        
        验证：
        - 自定义格式支持
        - 格式字符串正确解析
        - 特殊字符处理
        """
        test_cases = [
            ("%Y-%m-%d", "2024-01-20"),
            ("%Y年%m月%d日", "2024年01月20日"),
            ("%H:%M:%S", "15:30:45"),
            ("%Y-%m-%d %H:%M:%S", "2024-01-20 15:30:45"),
            ("%A, %B %d, %Y", "Saturday, January 20, 2024")
        ]
        
        for format_str, expected in test_cases:
            result = datetime_utils.format_datetime(sample_datetime, format_str)
            assert result == expected, f"Failed for format: {format_str}"
    
    def test_parse_datetime_iso(self, datetime_utils: DateTimeUtils):
        """
        测试解析ISO格式日期时间
        
        验证：
        - ISO 8601格式解析
        - 时区信息处理
        - 微秒精度支持
        """
        test_cases = [
            ("2024-01-20T15:30:45", datetime(2024, 1, 20, 15, 30, 45)),
            ("2024-01-20T15:30:45.123456", datetime(2024, 1, 20, 15, 30, 45, 123456)),
            ("2024-01-20", datetime(2024, 1, 20, 0, 0, 0)),
            ("15:30:45", datetime(1900, 1, 1, 15, 30, 45))
        ]
        
        for date_str, expected in test_cases:
            result = datetime_utils.parse_datetime(date_str)
            assert result == expected, f"Failed for: {date_str}"
    
    def test_parse_datetime_custom_format(self, datetime_utils: DateTimeUtils):
        """
        测试解析自定义格式日期时间
        
        验证：
        - 自定义格式解析
        - 格式匹配准确
        - 错误处理机制
        """
        test_cases = [
            ("20/01/2024", "%d/%m/%Y", datetime(2024, 1, 20)),
            ("2024年01月20日", "%Y年%m月%d日", datetime(2024, 1, 20)),
            ("Jan 20, 2024 3:30 PM", "%b %d, %Y %I:%M %p", datetime(2024, 1, 20, 15, 30)),
            ("Saturday, January 20, 2024", "%A, %B %d, %Y", datetime(2024, 1, 20))
        ]
        
        for date_str, format_str, expected in test_cases:
            result = datetime_utils.parse_datetime(date_str, format_str)
            assert result == expected, f"Failed for: {date_str} with format {format_str}"
    
    def test_parse_datetime_invalid(self, datetime_utils: DateTimeUtils):
        """
        测试解析无效日期时间
        
        验证：
        - 无效格式处理
        - 错误信息准确
        - 异常类型正确
        """
        invalid_dates = [
            "invalid-date",
            "2024-13-01",  # 无效月份
            "2024-01-32",  # 无效日期
            "25:00:00",    # 无效时间
            "",             # 空字符串
            "2024/01/20"   # 格式不匹配
        ]
        
        for date_str in invalid_dates:
            with pytest.raises((ValueError, DateTimeError)):
                datetime_utils.parse_datetime(date_str)
    
    def test_to_timestamp(self, datetime_utils: DateTimeUtils, sample_datetime: datetime):
        """
        测试转换为时间戳
        
        验证：
        - 时间戳转换正确
        - 精度保持
        - 时区处理
        """
        result = datetime_utils.to_timestamp(sample_datetime)
        
        # 验证时间戳可以转换回原始时间
        converted_back = datetime.fromtimestamp(result)
        assert abs((converted_back - sample_datetime).total_seconds()) < 1
    
    def test_from_timestamp(self, datetime_utils: DateTimeUtils):
        """
        测试从时间戳创建日期时间
        
        验证：
        - 时间戳解析正确
        - 精度处理
        - 边界值处理
        """
        timestamp = 1705756245.123456  # 2024-01-20 15:30:45.123456
        
        result = datetime_utils.from_timestamp(timestamp)
        
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 20
        assert result.hour == 15
        assert result.minute == 30
        assert result.second == 45
    
    def test_format_relative_time(self, datetime_utils: DateTimeUtils):
        """
        测试相对时间格式化
        
        验证：
        - 相对时间计算
        - 多语言支持
        - 精度选择
        """
        now = datetime.now()
        
        test_cases = [
            (now - timedelta(seconds=30), "30秒前"),
            (now - timedelta(minutes=5), "5分钟前"),
            (now - timedelta(hours=2), "2小时前"),
            (now - timedelta(days=1), "1天前"),
            (now - timedelta(days=7), "1周前"),
            (now - timedelta(days=30), "1个月前"),
            (now + timedelta(hours=1), "1小时后")
        ]
        
        for dt, expected in test_cases:
            result = datetime_utils.format_relative_time(dt, now)
            assert expected in result, f"Failed for time difference: {dt - now}"


class TestTimezoneHandling:
    """
    测试时区处理功能
    
    包含时区转换、本地化、UTC处理等测试
    """
    
    @pytest.fixture
    def datetime_utils(self):
        """
        创建日期时间工具实例
        """
        return DateTimeUtils()
    
    def test_convert_timezone(self, datetime_utils: DateTimeUtils):
        """
        测试时区转换
        
        验证：
        - 时区转换正确
        - 夏令时处理
        - 时区信息保持
        """
        # 创建UTC时间
        utc_time = datetime(2024, 1, 20, 15, 30, 45, tzinfo=timezone.utc)
        
        # 转换到不同时区
        beijing_tz = pytz.timezone('Asia/Shanghai')
        result = datetime_utils.convert_timezone(utc_time, beijing_tz)
        
        # 北京时间应该是UTC+8
        assert result.hour == 23  # 15 + 8 = 23
        assert result.tzinfo == beijing_tz
    
    def test_to_utc(self, datetime_utils: DateTimeUtils):
        """
        测试转换为UTC时间
        
        验证：
        - UTC转换正确
        - 时区信息处理
        - 本地时间转换
        """
        # 创建北京时间
        beijing_tz = pytz.timezone('Asia/Shanghai')
        beijing_time = beijing_tz.localize(datetime(2024, 1, 20, 23, 30, 45))
        
        result = datetime_utils.to_utc(beijing_time)
        
        # 应该转换为UTC时间
        assert result.hour == 15  # 23 - 8 = 15
        assert result.tzinfo == timezone.utc
    
    def test_to_local_timezone(self, datetime_utils: DateTimeUtils):
        """
        测试转换为本地时区
        
        验证：
        - 本地时区转换
        - 系统时区检测
        - 时间准确性
        """
        # 创建UTC时间
        utc_time = datetime(2024, 1, 20, 15, 30, 45, tzinfo=timezone.utc)
        
        with patch('time.timezone', 28800):  # 模拟UTC+8时区
            result = datetime_utils.to_local_timezone(utc_time)
            
            # 验证转换结果
            assert result.tzinfo is not None
            # 具体时间取决于系统时区设置
    
    def test_get_timezone_offset(self, datetime_utils: DateTimeUtils):
        """
        测试获取时区偏移
        
        验证：
        - 时区偏移计算
        - 夏令时考虑
        - 不同时区支持
        """
        test_cases = [
            ('UTC', 0),
            ('Asia/Shanghai', 8),
            ('America/New_York', -5),  # 标准时间
            ('Europe/London', 0),      # 标准时间
        ]
        
        base_time = datetime(2024, 1, 20, 12, 0, 0)  # 冬季时间，避免夏令时
        
        for tz_name, expected_offset in test_cases:
            tz = pytz.timezone(tz_name)
            result = datetime_utils.get_timezone_offset(tz, base_time)
            
            assert result == expected_offset, f"Failed for timezone: {tz_name}"
    
    def test_list_timezones(self, datetime_utils: DateTimeUtils):
        """
        测试列出时区
        
        验证：
        - 时区列表完整
        - 常用时区包含
        - 格式正确
        """
        result = datetime_utils.list_timezones()
        
        # 验证包含常用时区
        common_timezones = [
            'UTC',
            'Asia/Shanghai',
            'America/New_York',
            'Europe/London',
            'Asia/Tokyo'
        ]
        
        for tz in common_timezones:
            assert tz in result, f"Missing timezone: {tz}"
        
        # 验证返回类型
        assert isinstance(result, list)
        assert len(result) > 0
    
    def test_is_dst(self, datetime_utils: DateTimeUtils):
        """
        测试夏令时检测
        
        验证：
        - 夏令时正确检测
        - 不同时区支持
        - 边界时间处理
        """
        # 美国东部时区
        eastern_tz = pytz.timezone('America/New_York')
        
        # 夏令时期间（7月）
        summer_time = eastern_tz.localize(datetime(2024, 7, 20, 12, 0, 0))
        assert datetime_utils.is_dst(summer_time) is True
        
        # 标准时间期间（1月）
        winter_time = eastern_tz.localize(datetime(2024, 1, 20, 12, 0, 0))
        assert datetime_utils.is_dst(winter_time) is False
        
        # UTC时区没有夏令时
        utc_time = datetime(2024, 7, 20, 12, 0, 0, tzinfo=timezone.utc)
        assert datetime_utils.is_dst(utc_time) is False


class TestDateCalculations:
    """
    测试日期计算功能
    
    包含日期加减、间隔计算、工作日计算等测试
    """
    
    @pytest.fixture
    def datetime_utils(self):
        """
        创建日期时间工具实例
        """
        return DateTimeUtils()
    
    def test_add_days(self, datetime_utils: DateTimeUtils):
        """
        测试添加天数
        
        验证：
        - 天数计算正确
        - 月份边界处理
        - 年份边界处理
        - 负数天数支持
        """
        base_date = date(2024, 1, 20)
        
        test_cases = [
            (10, date(2024, 1, 30)),
            (15, date(2024, 2, 4)),   # 跨月
            (346, date(2024, 12, 31)), # 跨年
            (-10, date(2024, 1, 10)),
            (-20, date(2023, 12, 31)), # 跨年向前
            (0, date(2024, 1, 20))     # 零天
        ]
        
        for days, expected in test_cases:
            result = datetime_utils.add_days(base_date, days)
            assert result == expected, f"Failed for adding {days} days"
    
    def test_add_months(self, datetime_utils: DateTimeUtils):
        """
        测试添加月份
        
        验证：
        - 月份计算正确
        - 年份边界处理
        - 月末日期处理
        - 负数月份支持
        """
        base_date = date(2024, 1, 31)
        
        test_cases = [
            (1, date(2024, 2, 29)),   # 闰年2月
            (2, date(2024, 3, 31)),
            (11, date(2024, 12, 31)), # 跨年
            (13, date(2025, 2, 28)),  # 跨年+月末处理
            (-1, date(2023, 12, 31)),
            (0, date(2024, 1, 31))
        ]
        
        for months, expected in test_cases:
            result = datetime_utils.add_months(base_date, months)
            assert result == expected, f"Failed for adding {months} months"
    
    def test_add_years(self, datetime_utils: DateTimeUtils):
        """
        测试添加年份
        
        验证：
        - 年份计算正确
        - 闰年处理
        - 2月29日特殊处理
        - 负数年份支持
        """
        test_cases = [
            (date(2024, 2, 29), 1, date(2025, 2, 28)),  # 闰年到平年
            (date(2023, 2, 28), 1, date(2024, 2, 28)),  # 平年到闰年
            (date(2024, 1, 20), 5, date(2029, 1, 20)),
            (date(2024, 1, 20), -2, date(2022, 1, 20)),
            (date(2024, 1, 20), 0, date(2024, 1, 20))
        ]
        
        for base_date, years, expected in test_cases:
            result = datetime_utils.add_years(base_date, years)
            assert result == expected, f"Failed for adding {years} years to {base_date}"
    
    def test_days_between(self, datetime_utils: DateTimeUtils):
        """
        测试计算日期间隔
        
        验证：
        - 日期间隔计算正确
        - 负间隔处理
        - 同一日期处理
        - 跨年间隔
        """
        test_cases = [
            (date(2024, 1, 20), date(2024, 1, 25), 5),
            (date(2024, 1, 25), date(2024, 1, 20), -5),
            (date(2024, 1, 20), date(2024, 1, 20), 0),
            (date(2024, 1, 1), date(2024, 12, 31), 365),  # 闰年
            (date(2023, 12, 31), date(2024, 1, 1), 1)
        ]
        
        for start_date, end_date, expected in test_cases:
            result = datetime_utils.days_between(start_date, end_date)
            assert result == expected, f"Failed for {start_date} to {end_date}"
    
    def test_weeks_between(self, datetime_utils: DateTimeUtils):
        """
        测试计算周间隔
        
        验证：
        - 周间隔计算正确
        - 不完整周处理
        - 精确模式和近似模式
        """
        test_cases = [
            (date(2024, 1, 1), date(2024, 1, 8), 1),    # 正好一周
            (date(2024, 1, 1), date(2024, 1, 10), 1),   # 9天，1周多
            (date(2024, 1, 1), date(2024, 1, 15), 2),   # 2周
            (date(2024, 1, 1), date(2024, 1, 4), 0),    # 不足一周
        ]
        
        for start_date, end_date, expected in test_cases:
            result = datetime_utils.weeks_between(start_date, end_date)
            assert result == expected, f"Failed for {start_date} to {end_date}"
    
    def test_months_between(self, datetime_utils: DateTimeUtils):
        """
        测试计算月间隔
        
        验证：
        - 月间隔计算正确
        - 不完整月处理
        - 跨年计算
        """
        test_cases = [
            (date(2024, 1, 1), date(2024, 2, 1), 1),
            (date(2024, 1, 1), date(2024, 3, 1), 2),
            (date(2024, 1, 1), date(2025, 1, 1), 12),
            (date(2024, 1, 15), date(2024, 2, 10), 0),  # 不足一月
            (date(2024, 1, 1), date(2024, 1, 31), 0)    # 同月
        ]
        
        for start_date, end_date, expected in test_cases:
            result = datetime_utils.months_between(start_date, end_date)
            assert result == expected, f"Failed for {start_date} to {end_date}"
    
    def test_get_age(self, datetime_utils: DateTimeUtils):
        """
        测试计算年龄
        
        验证：
        - 年龄计算正确
        - 生日边界处理
        - 闰年生日处理
        """
        today = date(2024, 1, 20)
        
        test_cases = [
            (date(2000, 1, 20), 24),  # 正好生日
            (date(2000, 1, 19), 24),  # 生日已过
            (date(2000, 1, 21), 23),  # 生日未到
            (date(2000, 2, 29), 23),  # 闰年生日，今年未到
            (date(1990, 12, 31), 33)  # 跨年
        ]
        
        for birth_date, expected in test_cases:
            result = datetime_utils.get_age(birth_date, today)
            assert result == expected, f"Failed for birth date {birth_date}"


class TestBusinessDays:
    """
    测试工作日处理功能
    
    包含工作日计算、节假日处理、营业时间等测试
    """
    
    @pytest.fixture
    def datetime_utils(self):
        """
        创建日期时间工具实例
        """
        return DateTimeUtils()
    
    def test_is_weekday(self, datetime_utils: DateTimeUtils):
        """
        测试工作日判断
        
        验证：
        - 工作日正确识别
        - 周末正确识别
        - 边界日期处理
        """
        test_cases = [
            (date(2024, 1, 22), True),   # 周一
            (date(2024, 1, 23), True),   # 周二
            (date(2024, 1, 24), True),   # 周三
            (date(2024, 1, 25), True),   # 周四
            (date(2024, 1, 26), True),   # 周五
            (date(2024, 1, 27), False),  # 周六
            (date(2024, 1, 28), False),  # 周日
        ]
        
        for test_date, expected in test_cases:
            result = datetime_utils.is_weekday(test_date)
            assert result == expected, f"Failed for {test_date} ({test_date.strftime('%A')})"
    
    def test_is_weekend(self, datetime_utils: DateTimeUtils):
        """
        测试周末判断
        
        验证：
        - 周末正确识别
        - 工作日正确排除
        """
        test_cases = [
            (date(2024, 1, 27), True),   # 周六
            (date(2024, 1, 28), True),   # 周日
            (date(2024, 1, 22), False),  # 周一
            (date(2024, 1, 26), False),  # 周五
        ]
        
        for test_date, expected in test_cases:
            result = datetime_utils.is_weekend(test_date)
            assert result == expected, f"Failed for {test_date}"
    
    def test_add_business_days(self, datetime_utils: DateTimeUtils):
        """
        测试添加工作日
        
        验证：
        - 工作日计算正确
        - 周末跳过
        - 节假日处理
        """
        # 从周五开始
        start_date = date(2024, 1, 26)  # 周五
        
        test_cases = [
            (1, date(2024, 1, 29)),  # 下周一
            (2, date(2024, 1, 30)),  # 下周二
            (5, date(2024, 2, 2)),   # 下周五
            (0, date(2024, 1, 26)),  # 零天
        ]
        
        for days, expected in test_cases:
            result = datetime_utils.add_business_days(start_date, days)
            assert result == expected, f"Failed for adding {days} business days"
    
    def test_business_days_between(self, datetime_utils: DateTimeUtils):
        """
        测试计算工作日间隔
        
        验证：
        - 工作日间隔计算
        - 周末排除
        - 跨周计算
        """
        test_cases = [
            (date(2024, 1, 22), date(2024, 1, 26), 4),  # 周一到周五
            (date(2024, 1, 26), date(2024, 1, 29), 1),  # 周五到下周一
            (date(2024, 1, 27), date(2024, 1, 28), 0),  # 周末
            (date(2024, 1, 22), date(2024, 2, 2), 10),  # 两周
        ]
        
        for start_date, end_date, expected in test_cases:
            result = datetime_utils.business_days_between(start_date, end_date)
            assert result == expected, f"Failed for {start_date} to {end_date}"
    
    def test_is_holiday(self, datetime_utils: DateTimeUtils):
        """
        测试节假日判断
        
        验证：
        - 法定节假日识别
        - 自定义节假日支持
        - 年份变化处理
        """
        # 模拟节假日列表
        holidays = [
            date(2024, 1, 1),   # 元旦
            date(2024, 5, 1),   # 劳动节
            date(2024, 10, 1),  # 国庆节
        ]
        
        with patch.object(datetime_utils, '_get_holidays') as mock_holidays:
            mock_holidays.return_value = holidays
            
            # 测试节假日
            assert datetime_utils.is_holiday(date(2024, 1, 1)) is True
            assert datetime_utils.is_holiday(date(2024, 5, 1)) is True
            
            # 测试非节假日
            assert datetime_utils.is_holiday(date(2024, 1, 2)) is False
            assert datetime_utils.is_holiday(date(2024, 6, 1)) is False
    
    def test_next_business_day(self, datetime_utils: DateTimeUtils):
        """
        测试获取下一个工作日
        
        验证：
        - 下一工作日计算
        - 周末跳过
        - 节假日跳过
        """
        test_cases = [
            (date(2024, 1, 24), date(2024, 1, 25)),  # 周三到周四
            (date(2024, 1, 26), date(2024, 1, 29)),  # 周五到下周一
            (date(2024, 1, 27), date(2024, 1, 29)),  # 周六到下周一
            (date(2024, 1, 28), date(2024, 1, 29)),  # 周日到下周一
        ]
        
        for input_date, expected in test_cases:
            result = datetime_utils.next_business_day(input_date)
            assert result == expected, f"Failed for {input_date}"
    
    def test_previous_business_day(self, datetime_utils: DateTimeUtils):
        """
        测试获取上一个工作日
        
        验证：
        - 上一工作日计算
        - 周末跳过
        - 节假日跳过
        """
        test_cases = [
            (date(2024, 1, 25), date(2024, 1, 24)),  # 周四到周三
            (date(2024, 1, 29), date(2024, 1, 26)),  # 周一到上周五
            (date(2024, 1, 28), date(2024, 1, 26)),  # 周日到上周五
            (date(2024, 1, 27), date(2024, 1, 26)),  # 周六到上周五
        ]
        
        for input_date, expected in test_cases:
            result = datetime_utils.previous_business_day(input_date)
            assert result == expected, f"Failed for {input_date}"


class TestDateValidation:
    """
    测试日期验证功能
    
    包含日期有效性检查、范围验证、格式校验等测试
    """
    
    @pytest.fixture
    def datetime_utils(self):
        """
        创建日期时间工具实例
        """
        return DateTimeUtils()
    
    def test_is_valid_date(self, datetime_utils: DateTimeUtils):
        """
        测试日期有效性验证
        
        验证：
        - 有效日期识别
        - 无效日期检测
        - 闰年处理
        - 边界值处理
        """
        valid_dates = [
            (2024, 1, 20),
            (2024, 2, 29),   # 闰年
            (2024, 12, 31),
            (2000, 2, 29),   # 世纪闰年
        ]
        
        invalid_dates = [
            (2023, 2, 29),   # 非闰年
            (2024, 13, 1),   # 无效月份
            (2024, 1, 32),   # 无效日期
            (2024, 4, 31),   # 4月没有31日
            (2024, 0, 1),    # 月份为0
            (2024, 1, 0),    # 日期为0
        ]
        
        for year, month, day in valid_dates:
            assert datetime_utils.is_valid_date(year, month, day), f"Should be valid: {year}-{month}-{day}"
        
        for year, month, day in invalid_dates:
            assert not datetime_utils.is_valid_date(year, month, day), f"Should be invalid: {year}-{month}-{day}"
    
    def test_is_leap_year(self, datetime_utils: DateTimeUtils):
        """
        测试闰年判断
        
        验证：
        - 闰年正确识别
        - 世纪年处理
        - 边界年份
        """
        leap_years = [2000, 2004, 2008, 2012, 2016, 2020, 2024]
        non_leap_years = [1900, 2001, 2002, 2003, 2100, 2200, 2300]
        
        for year in leap_years:
            assert datetime_utils.is_leap_year(year), f"Should be leap year: {year}"
        
        for year in non_leap_years:
            assert not datetime_utils.is_leap_year(year), f"Should not be leap year: {year}"
    
    def test_validate_date_range(self, datetime_utils: DateTimeUtils):
        """
        测试日期范围验证
        
        验证：
        - 范围内日期通过
        - 范围外日期拒绝
        - 边界日期处理
        """
        start_date = date(2024, 1, 1)
        end_date = date(2024, 12, 31)
        
        valid_dates = [
            date(2024, 1, 1),   # 起始日期
            date(2024, 6, 15),  # 中间日期
            date(2024, 12, 31), # 结束日期
        ]
        
        invalid_dates = [
            date(2023, 12, 31), # 早于起始
            date(2025, 1, 1),   # 晚于结束
        ]
        
        for test_date in valid_dates:
            assert datetime_utils.validate_date_range(test_date, start_date, end_date), f"Should be in range: {test_date}"
        
        for test_date in invalid_dates:
            assert not datetime_utils.validate_date_range(test_date, start_date, end_date), f"Should be out of range: {test_date}"
    
    def test_validate_time_format(self, datetime_utils: DateTimeUtils):
        """
        测试时间格式验证
        
        验证：
        - 有效时间格式
        - 无效时间格式
        - 24小时制支持
        - 12小时制支持
        """
        valid_times = [
            "12:30:45",
            "00:00:00",
            "23:59:59",
            "12:30",
            "9:30 AM",
            "11:45 PM"
        ]
        
        invalid_times = [
            "25:00:00",  # 无效小时
            "12:60:00",  # 无效分钟
            "12:30:60",  # 无效秒
            "12:30:45:123",  # 格式错误
            "invalid",
            ""
        ]
        
        for time_str in valid_times:
            assert datetime_utils.validate_time_format(time_str), f"Should be valid time: {time_str}"
        
        for time_str in invalid_times:
            assert not datetime_utils.validate_time_format(time_str), f"Should be invalid time: {time_str}"
    
    def test_normalize_date(self, datetime_utils: DateTimeUtils):
        """
        测试日期标准化
        
        验证：
        - 日期标准化正确
        - 时间部分处理
        - 时区信息处理
        """
        test_cases = [
            (datetime(2024, 1, 20, 15, 30, 45), date(2024, 1, 20)),
            (date(2024, 1, 20), date(2024, 1, 20)),
        ]
        
        for input_date, expected in test_cases:
            result = datetime_utils.normalize_date(input_date)
            assert result == expected, f"Failed for {input_date}"
    
    def test_get_date_boundaries(self, datetime_utils: DateTimeUtils):
        """
        测试获取日期边界
        
        验证：
        - 日期开始时间
        - 日期结束时间
        - 时区处理
        """
        test_date = date(2024, 1, 20)
        
        start, end = datetime_utils.get_date_boundaries(test_date)
        
        assert start == datetime(2024, 1, 20, 0, 0, 0)
        assert end == datetime(2024, 1, 20, 23, 59, 59, 999999)
        
        # 验证时间范围
        assert start < end
        assert start.date() == test_date
        assert end.date() == test_date


if __name__ == "__main__":
    pytest.main([__file__])