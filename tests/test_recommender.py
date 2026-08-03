# -*- coding: utf-8 -*-
"""recommender.py 单元测试 — 测试推荐引擎流水线"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.config import Config
from src.recommender import GameRecommender


def test_init():
    """测试推荐器初始化"""
    cfg = Config()
    rec = GameRecommender(cfg)
    assert rec is not None
    assert rec.config == cfg


def test_extract_preferences_no_llm():
    """测试偏好提取 — 无论 LLM 是否配置，均应返回有效 dict"""
    cfg = Config()
    rec = GameRecommender(cfg)
    prefs = rec._extract_preferences("我想找一个类似黑神话的国产动作游戏，难度低，100以内")
    # LLM 已配置时返回结构化 JSON，未配置时返回 raw_description
    assert isinstance(prefs, dict)
    assert len(prefs) > 0


def test_search_candidates():
    """测试候选搜索（使用 mock Steam API）"""
    cfg = Config()

    # Mock Steam API
    class MockSteamAPI:
        def search_games(self, query, limit=5):
            return [
                {"appid": 1001, "name": f"{query}游戏1"},
                {"appid": 1002, "name": f"{query}游戏2"},
            ]

        def get_game_detail(self, appid):
            return {
                "appid": appid, "name": f"游戏{appid}",
                "price_current": "¥ 68.00", "description": "测试游戏",
                "discount": 0,
            }

    rec = GameRecommender(cfg)
    prefs = {"genre_preference": "动作", "reference_games": ["黑神话"]}
    candidates = rec._search_candidates(prefs, MockSteamAPI())

    assert len(candidates) >= 2
    for c in candidates:
        assert "appid" in c
        assert "name" in c
        assert "price" in c


def test_recommend_no_llm():
    """测试完整推荐流程（无 LLM）"""
    cfg = Config()
    rec = GameRecommender(cfg)

    class MockSteamAPI:
        def search_games(self, query, limit=5):
            return [
                {"appid": 1001, "name": f"{query} 1"},
                {"appid": 1002, "name": f"{query} 2"},
            ]

        def get_game_detail(self, appid):
            return {
                "appid": appid, "name": f"游戏{appid}",
                "price_current": "免费" if appid == 1001 else "¥ 98.00",
                "description": "不错",
            }

    result = rec.recommend("我要免费的动作游戏", MockSteamAPI(), top_n=3)
    assert "preferences" in result
    assert "recommendations" in result
    assert len(result["recommendations"]) <= 3


def test_merge_scores():
    """测试打分合并排序"""
    cfg = Config()
    rec = GameRecommender(cfg)

    candidates = [
        {"appid": 1, "name": "游戏A", "price": "¥ 100"},
        {"appid": 2, "name": "游戏B", "price": "¥ 50"},
        {"appid": 3, "name": "游戏C", "price": "免费"},
    ]

    scored = [
        {"name": "游戏A", "score": 60, "reason": "还行"},
        {"name": "游戏C", "score": 95, "reason": "完美匹配"},
        {"name": "游戏B", "score": 80, "reason": "不错"},
    ]

    result = rec._merge_scores(candidates, scored, top_n=2)
    assert len(result) == 2
    assert result[0]["score"] >= result[1]["score"]  # 降序
    assert result[0]["name"] == "游戏C"  # 最高分在前
