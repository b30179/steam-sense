# -*- coding: utf-8 -*-
"""config.py 单元测试"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.config import Config


def test_config_defaults():
    """测试默认配置读取"""
    cfg = Config()
    assert cfg.llm_base_url == "https://api.deepseek.com/v1"
    assert cfg.llm_model in ("deepseek-chat", "deepseek-v4-flash")  # 用户可自定义 model
    assert cfg.request_timeout == 15
    assert cfg.llm_max_retries == 3


def test_config_is_llm_configured():
    """测试 LLM 配置检测"""
    cfg = Config()
    # 默认 .env 中是占位符 key，应返回 False
    if cfg.llm_api_key == "sk-your-api-key-here":
        assert cfg.is_llm_configured() is False
    else:
        assert cfg.is_llm_configured() is True


def test_config_to_dict():
    """测试配置摘要不泄露 API Key"""
    cfg = Config()
    d = cfg.to_dict()
    assert "llm_api_key" not in d
    assert "llm_model" in d
    assert "llm_configured" in d
