# -*- coding: utf-8 -*-
"""compare.py 单元测试 — 测试两游戏对比"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.config import Config
from src.compare import GameComparator


def test_init():
    """测试对比器初始化"""
    cfg = Config()
    comp = GameComparator(cfg)
    assert comp is not None


def test_compare_price():
    """测试价格对比逻辑"""
    detail_a = {"price_current": "¥ 268.00"}
    detail_b = {"price_current": "¥ 198.00"}
    result = GameComparator._compare_price(detail_a, detail_b)

    assert result["cheaper"] == "B"
    assert result["price_a"] == "¥ 268.00"
    assert result["price_b"] == "¥ 198.00"


def test_compare_price_free():
    """测试免费游戏价格对比"""
    result = GameComparator._compare_price(
        {"price_current": "免费"}, {"price_current": "¥ 198.00"}
    )
    assert result["cheaper"] == "A"


def test_compare_price_equal():
    """测试价格相同"""
    result = GameComparator._compare_price(
        {"price_current": "¥ 100.00"}, {"price_current": "¥ 100.00"}
    )
    assert result["cheaper"] == "平手"


def test_compare_players():
    """测试在线人数对比"""
    result = GameComparator._compare_players(500000, 200000)
    assert result["winner"] == "A"
    assert result["ratio"] == 2.5


def test_compare_ratings():
    """测试好评率对比"""
    result = GameComparator._compare_ratings(
        {"positive": 85.5}, {"positive": 72.3}
    )
    assert result["winner"] == "A"
    assert result["diff"] == 13.2


def test_auto_verdict():
    """测试自动结论生成（无 LLM）"""
    result = {
        "game_a": {"name": "游戏A"},
        "game_b": {"name": "游戏B"},
        "price_comparison": {"cheaper": "A"},
        "player_comparison": {"winner": "A"},
        "rating_comparison": {"winner": "B"},
    }
    verdict = GameComparator._auto_verdict(result)
    assert "summary" in verdict
    assert "suggestion" in verdict
    assert "type_a" in verdict or "recommend_a" in verdict


def test_compare_full_with_mock():
    """测试完整对比流程（mock 数据，无 LLM）"""
    class MockSteamAPI:
        def get_game_detail(self, appid):
            return {
                "appid": appid, "name": f"游戏{appid}",
                "price_current": "¥ 98.00" if appid == 1 else "免费",
                "description": "很不错", "genres": ["动作"],
                "discount": 0, "release_date": "2023-01-01",
                "recommendation_count": 10000, "header_image": "",
            }

        def get_player_count(self, appid):
            return 100000 if appid == 1 else 500000

        def get_reviews(self, appid, **kwargs):
            return [
                {"text": "好玩！", "voted_up": True, "timestamp": 1},
                {"text": "一般", "voted_up": False, "timestamp": 2},
            ]

    class MockExtractor:
        def extract_reviews(self, reviews):
            return {
                "praises": [{"aspect": "画面", "quote": "不错", "count": 10}],
                "complaints": [{"aspect": "优化", "quote": "卡", "count": 5, "severity": "偶发"}],
                "sentiment": {"positive": 70.0, "negative": 30.0, "neutral": 0},
            }

    cfg = Config()
    comp = GameComparator(cfg)
    result = comp.compare(1, 2, MockSteamAPI(), MockExtractor())

    assert "error" not in result
    assert "game_a" in result
    assert "game_b" in result
    assert "price_comparison" in result
    assert "player_comparison" in result
    assert "llm_verdict" in result
