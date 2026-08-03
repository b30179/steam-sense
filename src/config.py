# -*- coding: utf-8 -*-
"""
SteamSense 配置管理模块
从 .env 文件加载 LLM 配置，提供合理的默认值
"""

import os
from dotenv import load_dotenv

# 加载项目根目录下的 .env 文件
load_dotenv()


class Config:
    """全局配置类，从环境变量读取 LLM 和 Steam API 配置"""

    def __init__(self):
        # LLM 配置 — 支持 OpenAI 兼容接口（DeepSeek / Kimi / OpenAI 等）
        self.llm_api_key: str = os.getenv("LLM_API_KEY", "")
        self.llm_base_url: str = os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1")
        self.llm_model: str = os.getenv("LLM_MODEL", "deepseek-chat")

        # Steam API 配置 — 全公开，无需 Key
        self.steam_store_api: str = "https://store.steampowered.com/api"
        self.steam_stats_api: str = "https://api.steampowered.com/ISteamUserStats"

        # Steam 登录 Cookies — 用于绕过评论 API 的 IP 反爬
        # 从浏览器 F12 → Application → Cookies → store.steampowered.com
        self.steam_cookie: str = os.getenv("STEAM_COOKIE", "")
        self.steam_session_id: str = os.getenv("STEAM_SESSION_ID", "")
        self.steam_birthtime: str = os.getenv("STEAM_BIRTHTIME", "")

        # 请求配置
        self.request_timeout: int = 15  # HTTP 请求超时（秒）
        self.llm_max_retries: int = 3   # LLM 调用最大重试次数

    def is_llm_configured(self) -> bool:
        """检查 LLM 是否已配置 API Key"""
        return bool(self.llm_api_key) and self.llm_api_key != "sk-your-api-key-here"

    def to_dict(self) -> dict:
        """返回配置摘要（隐藏敏感信息）"""
        return {
            "llm_model": self.llm_model,
            "llm_base_url": self.llm_base_url,
            "llm_configured": self.is_llm_configured(),
        }
