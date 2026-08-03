# -*- coding: utf-8 -*-
"""visualizer.py 单元测试 — 测试 HTML 报告生成"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.visualizer import Visualizer

MOCK_GAME_DETAIL = {
    "appid": 730,
    "name": "Counter-Strike 2",
    "description": "全球最热门的战术FPS游戏",
    "genres": ["动作", "FPS", "多人"],
    "price_current": "免费",
    "price_original": "免费",
    "discount": 0,
    "release_date": "2012-08-21",
    "recommendation_count": 8000000,
    "header_image": "",
}

MOCK_DISCOUNT_DETAIL = {
    **MOCK_GAME_DETAIL,
    "name": "折扣游戏",
    "price_current": "¥ 198.00",
    "price_original": "¥ 398.00",
    "discount": 50,
}

MOCK_EXTRACTION = {
    "praises": [
        {"aspect": "画面", "quote": "画面太美了", "count": 25},
        {"aspect": "玩法", "quote": "玩不腻", "count": 20},
        {"aspect": "音乐", "quote": "配乐优秀", "count": 15},
    ],
    "complaints": [
        {"aspect": "优化", "quote": "优化很差", "count": 12, "severity": "高频"},
        {"aspect": "服务器", "quote": "老是掉线", "count": 8, "severity": "偶发"},
    ],
    "sentiment": {"positive": 80.5, "negative": 15.2, "neutral": 4.3},
}

MOCK_REVIEWS = [
    {"text": "画面太棒了，玩法很吸引人，已经玩了200小时", "voted_up": True, "timestamp": 1},
    {"text": "优化很差，3070都卡，服务器也不稳定", "voted_up": False, "timestamp": 2},
    {"text": "中规中矩，对得起价格", "voted_up": True, "timestamp": 3},
]

MOCK_COMPARISON = {
    "game_a": {
        "name": "游戏A", "price": "¥ 268.00", "discount": 0,
        "player_count": 300000, "rating": 85.0,
    },
    "game_b": {
        "name": "游戏B", "price": "免费", "discount": 0,
        "player_count": 500000, "rating": 72.0,
    },
    "price_comparison": {
        "price_a": "¥ 268.00", "price_b": "免费",
        "cheaper": "B", "diff": "¥ 268.00",
    },
    "player_comparison": {
        "players_a": 300000, "players_b": 500000,
        "ratio": 0.6, "winner": "B",
    },
    "rating_comparison": {
        "rate_a": 85.0, "rate_b": 72.0,
        "diff": 13.0, "winner": "A",
    },
    "praises_a": [{"aspect": "画面", "count": 20}],
    "praises_b": [{"aspect": "免费", "count": 30}],
    "complaints_a": [{"aspect": "价格", "count": 15, "severity": "高频"}],
    "complaints_b": [{"aspect": "外挂", "count": 10, "severity": "高频"}],
    "llm_verdict": {
        "verdict": "A",
        "summary": "游戏A在好评率和品质上更胜一筹，虽然价格更高但物有所值。",
        "winner_by_dimension": {
            "price": "B", "popularity": "B", "rating": "A", "stability": "A"
        },
        "suggestion": "预算充足推荐游戏A，追求免费选游戏B",
    },
}


def test_generate_analysis_report():
    """测试单游戏分析报告生成"""
    html = Visualizer.generate_analysis_report(
        MOCK_GAME_DETAIL, MOCK_EXTRACTION, MOCK_REVIEWS, player_count=500000
    )

    assert isinstance(html, str)
    assert "<!DOCTYPE html>" in html
    assert "Counter-Strike 2" in html
    assert "免费游戏" in html
    assert "亮点" in html
    assert "短板" in html


def test_generate_analysis_report_with_discount():
    """测试有折扣的游戏报告"""
    html = Visualizer.generate_analysis_report(
        MOCK_DISCOUNT_DETAIL, MOCK_EXTRACTION, MOCK_REVIEWS, player_count=10000
    )

    assert "¥ 198.00" in html
    assert "¥ 398.00" in html
    assert "-50%" in html


def test_generate_compare_report():
    """测试对比 PK 报告生成"""
    html = Visualizer.generate_compare_report(MOCK_COMPARISON)

    assert isinstance(html, str)
    assert "<!DOCTYPE html>" in html
    assert "游戏A" in html
    assert "游戏B" in html
    assert "VS" in html
    assert "对比" in html
    assert "亮点" in html or "VS" in html


def test_reports_are_self_contained():
    """测试 HTML 报告是自包含的"""
    html = Visualizer.generate_analysis_report(
        MOCK_GAME_DETAIL, MOCK_EXTRACTION, MOCK_REVIEWS
    )
    assert "</html>" in html
    assert "SteamSense" in html.lower() or "SteamSense" in html


def test_reports_handle_empty_data():
    """测试空数据处理"""
    empty_extraction = {
        "praises": [], "complaints": [],
        "sentiment": {"positive": 0, "negative": 0, "neutral": 0},
    }
    html = Visualizer.generate_analysis_report(
        MOCK_GAME_DETAIL, empty_extraction, [], player_count=0
    )
    assert isinstance(html, str)
    assert len(html) > 0
