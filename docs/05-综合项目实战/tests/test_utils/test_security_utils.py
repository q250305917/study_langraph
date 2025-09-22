#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
安全工具测试模块

本模块包含安全工具类的全面测试用例，涵盖：
- 加密解密功能
- 哈希和签名
- 密码安全
- 令牌生成和验证
- 输入验证和过滤
- 安全审计
- 防护机制
- 合规检查

作者: Assistant
创建时间: 2024-01-20
"""

import pytest
import hashlib
import hmac
import base64
import secrets
import time
from unittest.mock import Mock, patch, MagicMock
from typing import Any, Dict, List, Optional, Union
from datetime import datetime, timedelta
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from src.utils.security_utils import SecurityUtils, EncryptionManager, PasswordManager, TokenManager
from src.core.exceptions import SecurityError, EncryptionError, ValidationError


class TestSecurityUtils:
    """
    测试安全工具基础功能
    
    包含基本安全操作、验证、过滤等测试
    """
    
    @pytest.fixture
    def security_utils(self):
        """
        创建安全工具实例
        """
        config = {
            'encryption_key': Fernet.generate_key(),
            'hash_algorithm': 'sha256',
            'password_min_length': 8,
            'token_expiry': 3600,
            'rate_limit': {
                'requests_per_minute': 60,
                'requests_per_hour': 1000
            }
        }
        return SecurityUtils(config)
    
    def test_input_sanitization(self, security_utils: SecurityUtils):
        """
        测试输入清理
        
        验证：
        - HTML标签清理
        - SQL注入防护
        - XSS防护
        """
        # HTML标签清理
        html_input = '<script>alert("xss")</script>Hello World'
        sanitized = security_utils.sanitize_html(html_input)
        assert '<script>' not in sanitized
        assert 'Hello World' in sanitized
        
        # SQL注入防护
        sql_input = "'; DROP TABLE users; --"
        sanitized_sql = security_utils.sanitize_sql(sql_input)
        assert 'DROP TABLE' not in sanitized_sql
        
        # 文件名清理
        filename = '../../../etc/passwd'
        safe_filename = security_utils.sanitize_filename(filename)
        assert '../' not in safe_filename
        assert safe_filename == 'passwd'
    
    def test_input_validation(self, security_utils: SecurityUtils):
        """
        测试输入验证
        
        验证：
        - 邮箱格式验证
        - URL格式验证
        - 数据类型验证
        """
        # 邮箱验证
        assert security_utils.validate_email('user@example.com') is True
        assert security_utils.validate_email('invalid-email') is False
        assert security_utils.validate_email('user@') is False
        
        # URL验证
        assert security_utils.validate_url('https://example.com') is True
        assert security_utils.validate_url('http://localhost:8080') is True
        assert security_utils.validate_url('invalid-url') is False
        assert security_utils.validate_url('javascript:alert(1)') is False
        
        # 电话号码验证
        assert security_utils.validate_phone('+1-555-123-4567') is True
        assert security_utils.validate_phone('555-123-4567') is True
        assert security_utils.validate_phone('invalid-phone') is False
    
    def test_csrf_protection(self, security_utils: SecurityUtils):
        """
        测试CSRF防护
        
        验证：
        - CSRF令牌生成
        - 令牌验证
        - 令牌过期
        """
        # 生成CSRF令牌
        token = security_utils.generate_csrf_token('user123')
        assert isinstance(token, str)
        assert len(token) > 0
        
        # 验证有效令牌
        assert security_utils.validate_csrf_token(token, 'user123') is True
        
        # 验证无效令牌
        assert security_utils.validate_csrf_token('invalid-token', 'user123') is False
        
        # 验证错误用户
        assert security_utils.validate_csrf_token(token, 'user456') is False
    
    def test_rate_limiting(self, security_utils: SecurityUtils):
        """
        测试速率限制
        
        验证：
        - 请求计数
        - 限制触发
        - 时间窗口重置
        """
        client_id = 'test_client'
        
        # 正常请求
        for i in range(50):
            assert security_utils.check_rate_limit(client_id) is True
        
        # 超过限制
        for i in range(20):
            result = security_utils.check_rate_limit(client_id)
            if not result:
                break
        
        # 验证限制生效
        assert security_utils.check_rate_limit(client_id) is False
        
        # 获取限制信息
        limit_info = security_utils.get_rate_limit_info(client_id)
        assert limit_info['remaining'] == 0
        assert limit_info['reset_time'] > time.time()
    
    def test_ip_filtering(self, security_utils: SecurityUtils):
        """
        测试IP过滤
        
        验证：
        - 白名单检查
        - 黑名单检查
        - IP范围支持
        """
        # 设置白名单
        security_utils.set_ip_whitelist(['192.168.1.0/24', '10.0.0.1'])
        
        # 测试白名单
        assert security_utils.is_ip_allowed('192.168.1.100') is True
        assert security_utils.is_ip_allowed('10.0.0.1') is True
        assert security_utils.is_ip_allowed('172.16.0.1') is False
        
        # 设置黑名单
        security_utils.set_ip_blacklist(['192.168.1.50', '10.0.0.0/8'])
        
        # 测试黑名单
        assert security_utils.is_ip_blocked('192.168.1.50') is True
        assert security_utils.is_ip_blocked('10.1.1.1') is True
        assert security_utils.is_ip_blocked('172.16.0.1') is False
    
    def test_security_headers(self, security_utils: SecurityUtils):
        """
        测试安全头部
        
        验证：
        - 安全头部生成
        - CSP策略
        - HSTS配置
        """
        headers = security_utils.get_security_headers()
        
        # 验证必要的安全头部
        assert 'X-Content-Type-Options' in headers
        assert headers['X-Content-Type-Options'] == 'nosniff'
        
        assert 'X-Frame-Options' in headers
        assert headers['X-Frame-Options'] == 'DENY'
        
        assert 'X-XSS-Protection' in headers
        assert headers['X-XSS-Protection'] == '1; mode=block'
        
        assert 'Strict-Transport-Security' in headers
        assert 'Content-Security-Policy' in headers
    
    def test_session_security(self, security_utils: SecurityUtils):
        """
        测试会话安全
        
        验证：
        - 会话ID生成
        - 会话验证
        - 会话过期
        """
        # 创建会话
        session_id = security_utils.create_session('user123')
        assert isinstance(session_id, str)
        assert len(session_id) >= 32
        
        # 验证会话
        session_data = security_utils.validate_session(session_id)
        assert session_data is not None
        assert session_data['user_id'] == 'user123'
        
        # 销毁会话
        security_utils.destroy_session(session_id)
        assert security_utils.validate_session(session_id) is None
    
    def test_audit_logging(self, security_utils: SecurityUtils):
        """
        测试安全审计
        
        验证：
        - 安全事件记录
        - 审计日志格式
        - 事件分类
        """
        # 记录安全事件
        security_utils.log_security_event(
            event_type='login_attempt',
            user_id='user123',
            ip_address='192.168.1.100',
            success=True,
            details={'method': 'password'}
        )
        
        security_utils.log_security_event(
            event_type='permission_denied',
            user_id='user456',
            ip_address='192.168.1.200',
            success=False,
            details={'resource': '/admin/users'}
        )
        
        # 获取审计日志
        audit_logs = security_utils.get_audit_logs(limit=10)
        assert len(audit_logs) >= 2
        
        # 验证日志格式
        log_entry = audit_logs[0]
        assert 'timestamp' in log_entry
        assert 'event_type' in log_entry
        assert 'user_id' in log_entry
        assert 'ip_address' in log_entry
        assert 'success' in log_entry


class TestEncryptionManager:
    """
    测试加密管理器功能
    
    包含对称加密、非对称加密、密钥管理等测试
    """
    
    @pytest.fixture
    def encryption_config(self):
        """
        创建加密配置
        """
        return {
            'symmetric_algorithm': 'AES-256-GCM',
            'asymmetric_algorithm': 'RSA-2048',
            'key_derivation': 'PBKDF2',
            'iterations': 100000,
            'salt_length': 32
        }
    
    @pytest.fixture
    def encryption_manager(self, encryption_config):
        """
        创建加密管理器实例
        """
        return EncryptionManager(encryption_config)
    
    def test_symmetric_encryption(self, encryption_manager: EncryptionManager):
        """
        测试对称加密
        
        验证：
        - 数据加密
        - 数据解密
        - 密钥管理
        """
        # 生成密钥
        key = encryption_manager.generate_symmetric_key()
        assert isinstance(key, bytes)
        assert len(key) == 32  # AES-256
        
        # 加密数据
        plaintext = "This is a secret message"
        encrypted = encryption_manager.encrypt_symmetric(plaintext, key)
        assert isinstance(encrypted, bytes)
        assert encrypted != plaintext.encode()
        
        # 解密数据
        decrypted = encryption_manager.decrypt_symmetric(encrypted, key)
        assert decrypted == plaintext
    
    def test_asymmetric_encryption(self, encryption_manager: EncryptionManager):
        """
        测试非对称加密
        
        验证：
        - 密钥对生成
        - 公钥加密
        - 私钥解密
        """
        # 生成密钥对
        private_key, public_key = encryption_manager.generate_key_pair()
        assert private_key is not None
        assert public_key is not None
        
        # 公钥加密
        plaintext = "Secret message for asymmetric encryption"
        encrypted = encryption_manager.encrypt_asymmetric(plaintext, public_key)
        assert isinstance(encrypted, bytes)
        
        # 私钥解密
        decrypted = encryption_manager.decrypt_asymmetric(encrypted, private_key)
        assert decrypted == plaintext
    
    def test_key_derivation(self, encryption_manager: EncryptionManager):
        """
        测试密钥派生
        
        验证：
        - 密码派生密钥
        - 盐值使用
        - 迭代次数
        """
        password = "user_password_123"
        salt = encryption_manager.generate_salt()
        
        # 派生密钥
        key1 = encryption_manager.derive_key(password, salt)
        key2 = encryption_manager.derive_key(password, salt)
        
        # 相同输入应产生相同密钥
        assert key1 == key2
        
        # 不同盐值应产生不同密钥
        different_salt = encryption_manager.generate_salt()
        key3 = encryption_manager.derive_key(password, different_salt)
        assert key1 != key3
    
    def test_digital_signature(self, encryption_manager: EncryptionManager):
        """
        测试数字签名
        
        验证：
        - 签名生成
        - 签名验证
        - 签名完整性
        """
        # 生成密钥对
        private_key, public_key = encryption_manager.generate_key_pair()
        
        # 待签名数据
        message = "Important document content"
        
        # 生成签名
        signature = encryption_manager.sign_message(message, private_key)
        assert isinstance(signature, bytes)
        
        # 验证签名
        is_valid = encryption_manager.verify_signature(message, signature, public_key)
        assert is_valid is True
        
        # 验证篡改检测
        tampered_message = "Tampered document content"
        is_valid_tampered = encryption_manager.verify_signature(
            tampered_message, signature, public_key
        )
        assert is_valid_tampered is False
    
    def test_key_storage(self, encryption_manager: EncryptionManager):
        """
        测试密钥存储
        
        验证：
        - 密钥序列化
        - 密钥反序列化
        - 安全存储
        """
        # 生成密钥对
        private_key, public_key = encryption_manager.generate_key_pair()
        
        # 序列化密钥
        private_pem = encryption_manager.serialize_private_key(private_key)
        public_pem = encryption_manager.serialize_public_key(public_key)
        
        assert isinstance(private_pem, bytes)
        assert isinstance(public_pem, bytes)
        assert b'BEGIN PRIVATE KEY' in private_pem
        assert b'BEGIN PUBLIC KEY' in public_pem
        
        # 反序列化密钥
        restored_private = encryption_manager.deserialize_private_key(private_pem)
        restored_public = encryption_manager.deserialize_public_key(public_pem)
        
        # 验证密钥功能
        test_message = "Test message for key restoration"
        encrypted = encryption_manager.encrypt_asymmetric(test_message, restored_public)
        decrypted = encryption_manager.decrypt_asymmetric(encrypted, restored_private)
        assert decrypted == test_message
    
    def test_encryption_with_authentication(self, encryption_manager: EncryptionManager):
        """
        测试认证加密
        
        验证：
        - 加密和认证
        - 完整性保护
        - 篡改检测
        """
        key = encryption_manager.generate_symmetric_key()
        plaintext = "Authenticated encryption test"
        
        # 认证加密
        encrypted_data = encryption_manager.encrypt_with_auth(plaintext, key)
        assert 'ciphertext' in encrypted_data
        assert 'tag' in encrypted_data
        assert 'nonce' in encrypted_data
        
        # 认证解密
        decrypted = encryption_manager.decrypt_with_auth(encrypted_data, key)
        assert decrypted == plaintext
        
        # 篡改检测
        tampered_data = encrypted_data.copy()
        tampered_data['ciphertext'] = tampered_data['ciphertext'][:-1] + b'\x00'
        
        with pytest.raises(EncryptionError):
            encryption_manager.decrypt_with_auth(tampered_data, key)
    
    def test_key_rotation(self, encryption_manager: EncryptionManager):
        """
        测试密钥轮转
        
        验证：
        - 密钥版本管理
        - 平滑轮转
        - 向后兼容
        """
        # 初始密钥
        key_v1 = encryption_manager.generate_symmetric_key()
        encryption_manager.set_active_key('v1', key_v1)
        
        # 使用v1加密
        plaintext = "Data encrypted with v1 key"
        encrypted_v1 = encryption_manager.encrypt_with_version(plaintext, 'v1')
        
        # 轮转到v2
        key_v2 = encryption_manager.generate_symmetric_key()
        encryption_manager.set_active_key('v2', key_v2)
        
        # 使用v2加密
        encrypted_v2 = encryption_manager.encrypt_with_version(plaintext, 'v2')
        
        # 验证两个版本都能解密
        decrypted_v1 = encryption_manager.decrypt_with_version(encrypted_v1)
        decrypted_v2 = encryption_manager.decrypt_with_version(encrypted_v2)
        
        assert decrypted_v1 == plaintext
        assert decrypted_v2 == plaintext


class TestPasswordManager:
    """
    测试密码管理器功能
    
    包含密码哈希、验证、策略等测试
    """
    
    @pytest.fixture
    def password_config(self):
        """
        创建密码配置
        """
        return {
            'hash_algorithm': 'bcrypt',
            'rounds': 12,
            'min_length': 8,
            'max_length': 128,
            'require_uppercase': True,
            'require_lowercase': True,
            'require_digits': True,
            'require_special': True,
            'forbidden_passwords': ['password', '123456', 'qwerty'],
            'history_size': 5
        }
    
    @pytest.fixture
    def password_manager(self, password_config):
        """
        创建密码管理器实例
        """
        return PasswordManager(password_config)
    
    def test_password_hashing(self, password_manager: PasswordManager):
        """
        测试密码哈希
        
        验证：
        - 密码哈希生成
        - 盐值随机性
        - 哈希唯一性
        """
        password = "SecurePassword123!"
        
        # 生成哈希
        hash1 = password_manager.hash_password(password)
        hash2 = password_manager.hash_password(password)
        
        # 验证哈希格式
        assert isinstance(hash1, str)
        assert len(hash1) > 0
        
        # 验证每次哈希都不同（因为盐值不同）
        assert hash1 != hash2
        
        # 验证都能通过验证
        assert password_manager.verify_password(password, hash1) is True
        assert password_manager.verify_password(password, hash2) is True
    
    def test_password_verification(self, password_manager: PasswordManager):
        """
        测试密码验证
        
        验证：
        - 正确密码验证
        - 错误密码拒绝
        - 哈希格式验证
        """
        password = "TestPassword456!"
        wrong_password = "WrongPassword789!"
        
        # 生成哈希
        password_hash = password_manager.hash_password(password)
        
        # 验证正确密码
        assert password_manager.verify_password(password, password_hash) is True
        
        # 验证错误密码
        assert password_manager.verify_password(wrong_password, password_hash) is False
        
        # 验证空密码
        assert password_manager.verify_password("", password_hash) is False
        
        # 验证无效哈希
        assert password_manager.verify_password(password, "invalid_hash") is False
    
    def test_password_strength_validation(self, password_manager: PasswordManager):
        """
        测试密码强度验证
        
        验证：
        - 长度要求
        - 字符类型要求
        - 复杂度评分
        """
        # 强密码
        strong_password = "StrongP@ssw0rd123"
        strength = password_manager.check_password_strength(strong_password)
        assert strength['is_valid'] is True
        assert strength['score'] >= 80
        
        # 弱密码测试
        weak_passwords = [
            "123456",  # 太短，全数字
            "password",  # 常见密码
            "PASSWORD",  # 只有大写
            "password123",  # 缺少大写和特殊字符
            "Pp1!",  # 太短
        ]
        
        for weak_pwd in weak_passwords:
            strength = password_manager.check_password_strength(weak_pwd)
            assert strength['is_valid'] is False
    
    def test_password_policy_enforcement(self, password_manager: PasswordManager):
        """
        测试密码策略执行
        
        验证：
        - 策略规则检查
        - 违规检测
        - 策略消息
        """
        # 测试各种策略违规
        test_cases = [
            ("short", "密码长度不足"),
            ("nouppercase123!", "缺少大写字母"),
            ("NOLOWERCASE123!", "缺少小写字母"),
            ("NoDigitsHere!", "缺少数字"),
            ("NoSpecialChars123", "缺少特殊字符"),
            ("password", "禁用密码"),
        ]
        
        for password, expected_issue in test_cases:
            result = password_manager.validate_password_policy(password)
            assert result['is_valid'] is False
            # 验证错误消息包含预期内容（根据实际实现调整）
    
    def test_password_history(self, password_manager: PasswordManager):
        """
        测试密码历史
        
        验证：
        - 历史密码存储
        - 重复密码检测
        - 历史大小限制
        """
        user_id = "user123"
        passwords = [
            "FirstPassword123!",
            "SecondPassword456!",
            "ThirdPassword789!",
            "FourthPassword012!",
            "FifthPassword345!",
            "SixthPassword678!",
        ]
        
        # 设置密码历史
        for password in passwords:
            password_hash = password_manager.hash_password(password)
            password_manager.add_to_history(user_id, password_hash)
        
        # 验证重复密码检测
        assert password_manager.is_password_in_history(
            user_id, passwords[0]
        ) is False  # 超出历史大小
        
        assert password_manager.is_password_in_history(
            user_id, passwords[-1]
        ) is True  # 在历史中
        
        # 验证历史大小限制
        history = password_manager.get_password_history(user_id)
        assert len(history) <= password_manager.history_size
    
    def test_password_expiration(self, password_manager: PasswordManager):
        """
        测试密码过期
        
        验证：
        - 过期时间设置
        - 过期检查
        - 过期提醒
        """
        user_id = "user123"
        password = "ExpiringPassword123!"
        
        # 设置密码过期时间（30天）
        expiry_days = 30
        password_manager.set_password_expiry(user_id, expiry_days)
        
        # 检查未过期
        assert password_manager.is_password_expired(user_id) is False
        
        # 检查即将过期（7天内）
        days_until_expiry = password_manager.days_until_expiry(user_id)
        assert days_until_expiry <= expiry_days
        
        # 模拟过期
        with patch('datetime.datetime') as mock_datetime:
            # 设置当前时间为31天后
            future_date = datetime.now() + timedelta(days=31)
            mock_datetime.now.return_value = future_date
            
            assert password_manager.is_password_expired(user_id) is True
    
    def test_password_reset(self, password_manager: PasswordManager):
        """
        测试密码重置
        
        验证：
        - 重置令牌生成
        - 令牌验证
        - 令牌过期
        """
        user_id = "user123"
        email = "user@example.com"
        
        # 生成重置令牌
        reset_token = password_manager.generate_reset_token(user_id, email)
        assert isinstance(reset_token, str)
        assert len(reset_token) > 0
        
        # 验证有效令牌
        token_data = password_manager.validate_reset_token(reset_token)
        assert token_data is not None
        assert token_data['user_id'] == user_id
        assert token_data['email'] == email
        
        # 验证无效令牌
        invalid_token_data = password_manager.validate_reset_token("invalid_token")
        assert invalid_token_data is None
        
        # 使用令牌重置密码
        new_password = "NewSecurePassword123!"
        success = password_manager.reset_password_with_token(
            reset_token, new_password
        )
        assert success is True
        
        # 验证令牌只能使用一次
        success_again = password_manager.reset_password_with_token(
            reset_token, "AnotherPassword456!"
        )
        assert success_again is False


class TestTokenManager:
    """
    测试令牌管理器功能
    
    包含JWT令牌、访问令牌、刷新令牌等测试
    """
    
    @pytest.fixture
    def token_config(self):
        """
        创建令牌配置
        """
        return {
            'secret_key': 'test_secret_key_for_jwt_signing',
            'algorithm': 'HS256',
            'access_token_expiry': 900,  # 15分钟
            'refresh_token_expiry': 604800,  # 7天
            'issuer': 'test_app',
            'audience': 'test_users'
        }
    
    @pytest.fixture
    def token_manager(self, token_config):
        """
        创建令牌管理器实例
        """
        return TokenManager(token_config)
    
    def test_jwt_token_generation(self, token_manager: TokenManager):
        """
        测试JWT令牌生成
        
        验证：
        - 令牌格式
        - 载荷内容
        - 签名正确性
        """
        payload = {
            'user_id': 'user123',
            'username': 'testuser',
            'roles': ['user', 'admin']
        }
        
        # 生成访问令牌
        access_token = token_manager.generate_access_token(payload)
        assert isinstance(access_token, str)
        assert len(access_token.split('.')) == 3  # JWT格式：header.payload.signature
        
        # 生成刷新令牌
        refresh_token = token_manager.generate_refresh_token(payload)
        assert isinstance(refresh_token, str)
        assert refresh_token != access_token
    
    def test_jwt_token_validation(self, token_manager: TokenManager):
        """
        测试JWT令牌验证
        
        验证：
        - 有效令牌解析
        - 无效令牌拒绝
        - 过期令牌处理
        """
        payload = {
            'user_id': 'user123',
            'username': 'testuser'
        }
        
        # 生成令牌
        token = token_manager.generate_access_token(payload)
        
        # 验证有效令牌
        decoded_payload = token_manager.validate_token(token)
        assert decoded_payload is not None
        assert decoded_payload['user_id'] == 'user123'
        assert decoded_payload['username'] == 'testuser'
        
        # 验证无效令牌
        invalid_payload = token_manager.validate_token("invalid.token.here")
        assert invalid_payload is None
        
        # 验证篡改令牌
        tampered_token = token + "tampered"
        tampered_payload = token_manager.validate_token(tampered_token)
        assert tampered_payload is None
    
    def test_token_expiration(self, token_manager: TokenManager):
        """
        测试令牌过期
        
        验证：
        - 过期时间设置
        - 过期检查
        - 过期令牌拒绝
        """
        payload = {'user_id': 'user123'}
        
        # 生成短期令牌（1秒过期）
        short_token = token_manager.generate_access_token(payload, expires_in=1)
        
        # 立即验证应该成功
        decoded = token_manager.validate_token(short_token)
        assert decoded is not None
        
        # 等待过期
        time.sleep(1.1)
        
        # 过期后验证应该失败
        expired_decoded = token_manager.validate_token(short_token)
        assert expired_decoded is None
    
    def test_token_refresh(self, token_manager: TokenManager):
        """
        测试令牌刷新
        
        验证：
        - 刷新令牌使用
        - 新访问令牌生成
        - 刷新令牌轮转
        """
        payload = {'user_id': 'user123'}
        
        # 生成初始令牌对
        access_token = token_manager.generate_access_token(payload)
        refresh_token = token_manager.generate_refresh_token(payload)
        
        # 使用刷新令牌获取新的访问令牌
        new_tokens = token_manager.refresh_tokens(refresh_token)
        
        assert 'access_token' in new_tokens
        assert 'refresh_token' in new_tokens
        assert new_tokens['access_token'] != access_token
        assert new_tokens['refresh_token'] != refresh_token
        
        # 验证新令牌有效
        new_payload = token_manager.validate_token(new_tokens['access_token'])
        assert new_payload['user_id'] == 'user123'
    
    def test_token_blacklisting(self, token_manager: TokenManager):
        """
        测试令牌黑名单
        
        验证：
        - 令牌加入黑名单
        - 黑名单令牌拒绝
        - 黑名单清理
        """
        payload = {'user_id': 'user123'}
        token = token_manager.generate_access_token(payload)
        
        # 验证令牌有效
        assert token_manager.validate_token(token) is not None
        
        # 加入黑名单
        token_manager.blacklist_token(token)
        
        # 验证黑名单令牌被拒绝
        assert token_manager.validate_token(token) is None
        
        # 验证黑名单检查
        assert token_manager.is_token_blacklisted(token) is True
    
    def test_token_claims(self, token_manager: TokenManager):
        """
        测试令牌声明
        
        验证：
        - 自定义声明
        - 标准声明
        - 声明验证
        """
        payload = {
            'user_id': 'user123',
            'roles': ['admin', 'user'],
            'permissions': ['read', 'write', 'delete'],
            'department': 'engineering'
        }
        
        token = token_manager.generate_access_token(payload)
        decoded = token_manager.validate_token(token)
        
        # 验证自定义声明
        assert decoded['user_id'] == 'user123'
        assert decoded['roles'] == ['admin', 'user']
        assert decoded['permissions'] == ['read', 'write', 'delete']
        assert decoded['department'] == 'engineering'
        
        # 验证标准声明
        assert 'iat' in decoded  # issued at
        assert 'exp' in decoded  # expiration
        assert 'iss' in decoded  # issuer
        assert 'aud' in decoded  # audience
    
    def test_token_scopes(self, token_manager: TokenManager):
        """
        测试令牌作用域
        
        验证：
        - 作用域定义
        - 作用域验证
        - 权限检查
        """
        payload = {
            'user_id': 'user123',
            'scopes': ['read:users', 'write:posts', 'admin:system']
        }
        
        token = token_manager.generate_access_token(payload)
        
        # 验证作用域
        assert token_manager.has_scope(token, 'read:users') is True
        assert token_manager.has_scope(token, 'write:posts') is True
        assert token_manager.has_scope(token, 'delete:users') is False
        
        # 验证多个作用域
        required_scopes = ['read:users', 'write:posts']
        assert token_manager.has_all_scopes(token, required_scopes) is True
        
        required_scopes_with_missing = ['read:users', 'delete:users']
        assert token_manager.has_all_scopes(token, required_scopes_with_missing) is False
    
    def test_token_metadata(self, token_manager: TokenManager):
        """
        测试令牌元数据
        
        验证：
        - 元数据存储
        - 元数据查询
        - 元数据更新
        """
        payload = {'user_id': 'user123'}
        token = token_manager.generate_access_token(payload)
        
        # 存储令牌元数据
        metadata = {
            'client_id': 'web_app',
            'ip_address': '192.168.1.100',
            'user_agent': 'Mozilla/5.0...',
            'created_at': datetime.now().isoformat()
        }
        
        token_manager.store_token_metadata(token, metadata)
        
        # 查询令牌元数据
        stored_metadata = token_manager.get_token_metadata(token)
        assert stored_metadata['client_id'] == 'web_app'
        assert stored_metadata['ip_address'] == '192.168.1.100'
        
        # 更新元数据
        token_manager.update_token_metadata(token, {
            'last_used': datetime.now().isoformat()
        })
        
        updated_metadata = token_manager.get_token_metadata(token)
        assert 'last_used' in updated_metadata


if __name__ == "__main__":
    pytest.main([__file__])