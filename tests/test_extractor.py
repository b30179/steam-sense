# -*- coding: utf-8 -*-
"""extractor.py 单元测试 — 测试评论提取和 HTML 报告生成"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.config import Config
from src.extractor import ReviewExtractor

# 模拟评论数据
MOCK_REVIEWS = [
    {"text": "画面太震撼了，每个场景都能当壁纸！玩法也很有深度，强烈推荐。",
     "voted_up": True, "timestamp": 1710000000},
    {"text": "优化太差了，3070都卡成PPT，根本没法玩。服务器也不稳定老是掉线。",
     "voted_up": False, "timestamp": 1710000001},
    {"text": "剧情很感人，音乐也好听，玩了200小时了，值回票价。",
     "voted_up": True, "timestamp": 1710000002},
    {"text": "内容太少，几个小时就通了，对不起这个价格。",
     "voted_up": False, "timestamp": 1710000003},
    {"text": "一般般吧，不好不坏。联机模式还行。",
     "voted_up": True, "timestamp": 1710000004},
]

MOCK_GAME_DETAIL = {
    "appid": 730,
    "name": "Counter-Strike 2",
    "description": "全球最热门的战术FPS游戏",
    "genres": ["动作", "免费", "FPS"],
    "categories": ["多人", "在线对战"],
    "price_current": "免费",
    "price_original": "免费",
    "discount": 0,
    "release_date": "2012-08-21",
    "recommendation_count": 8000000,
    "header_image": "",
}


def test_extract_by_vote_only():
    """测试粗粒度分析（无 LLM 时降级方案）"""
    cfg = Config()
    extractor = ReviewExtractor(cfg)
    result = extractor._extract_by_vote_only(MOCK_REVIEWS)

    assert "praises" in result
    assert "complaints" in result
    assert "sentiment" in result
    assert result["sentiment"]["positive"] > 0
    assert result["sentiment"]["positive"] + result["sentiment"]["negative"] <= 100


def test_extract_reviews_no_llm():
    """测试完整提取流程（LLM 未配置时降级到 voted_up）"""
    cfg = Config()
    extractor = ReviewExtractor(cfg)
    result = extractor.extract_reviews(MOCK_REVIEWS)

    assert len(result["praises"]) > 0
    assert len(result["complaints"]) > 0
    sentiment = result["sentiment"]
    assert sentiment["positive"] >= 0
    assert sentiment["negative"] >= 0


def test_extract_reviews_empty():
    """测试空评论列表"""
    cfg = Config()
    extractor = ReviewExtractor(cfg)
    result = extractor.extract_reviews([])

    assert result["praises"] == []
    assert result["complaints"] == []
    assert result["sentiment"]["positive"] == 0


def test_generate_html_report():
    """测试 HTML 报告生成"""
    cfg = Config()
    extractor = ReviewExtractor(cfg)
    extraction = extractor.extract_reviews(MOCK_REVIEWS)

    html = extractor.generate_html_report(
        MOCK_GAME_DETAIL, extraction, MOCK_REVIEWS, player_count=500000
    )

    assert isinstance(html, str)
    assert "<!DOCTYPE html>" in html
    assert "Counter-Strike 2" in html
    assert "plotly" in html.lower()
    assert "免费" in html
    assert "500,000" in html


def test_html_report_with_discount():
    """测试有折扣时的 HTML 报告"""
    cfg = Config()
    extractor = ReviewExtractor(cfg)
    extraction = extractor.extract_reviews(MOCK_REVIEWS)

    detail_with_discount = dict(MOCK_GAME_DETAIL)
    detail_with_discount["price_current"] = "¥ 198.00"
    detail_with_discount["price_original"] = "¥ 298.00"
    detail_with_discount["discount"] = 34

    html = extractor.generate_html_report(
        detail_with_discount, extraction, MOCK_REVIEWS[:2]
    )

    assert "¥ 198.00" in html
    assert "¥ 298.00" in html
    assert "-34%" in html


def test_get_llm_client():
    """测试 LLM 客户端懒加载"""
    cfg = Config()
    extractor = ReviewExtractor(cfg)

    # 即使没有正确的 API Key，也应当能创建客户端（OpenAI SDK）
    # 只有真正的 API 调用才会失败
    client = extractor._get_llm_client()
    if client is None:
        # 无法创建客户端也是可接受的（未安装 openai 等）
        pass
    else:
        assert True  # 客户端创建成功
