# -*- coding: utf-8 -*-
"""
评论结构化提取引擎
基于 langextract / OpenAI SDK 对 Steam 评论进行批量情感和维度分析
"""

import json
import time
import logging
from collections import Counter
from typing import Optional

from src.config import Config

logger = logging.getLogger(__name__)


class ReviewExtractor:
    """评论结构化提取器

    使用 LLM 对评论进行批量分析，提取：
    - 好评维度（画面、玩法、剧情、音乐等）
    - 差评维度（优化、Bug、价格、服务器等）
    - 情感倾向统计
    """

    # 提取 prompt 模板
    EXTRACT_PROMPT = """你是一个游戏评论分析专家。请分析以下玩家评论，提取关键信息。

对每条评论进行分类：
1. sentiment: 情感 (positive/negative/neutral)
2. praise_aspects: 好评涉及的方面（画面/玩法/剧情/音乐/手感/价格/创意），如果没有则为空列表
3. complaint_aspects: 差评涉及的方面（优化/Bug/服务器/价格/平衡性/内容量/运营），如果没有则为空列表
4. key_quote: 最能代表玩家观点的原文引用（15字以内）

请以 JSON 数组格式返回，每条评论一个对象。
只返回 JSON 数组，不要有其他文本。"""

    def __init__(self, config: Config):
        """初始化提取器

        Args:
            config: 全局配置对象（含 LLM 配置）
        """
        self.config = config
        self._client = None

    # ------------------------------------------------------------------
    # LLM 客户端懒加载
    # ------------------------------------------------------------------

    def _get_llm_client(self):
        """获取 OpenAI 兼容客户端"""
        if self._client is not None:
            return self._client
        from openai import OpenAI
        self._client = OpenAI(
            api_key=self.config.llm_api_key,
            base_url=self.config.llm_base_url,
            timeout=60,
        )
        logger.info(f"LLM client: {self.config.llm_model}")
        return self._client

    # ------------------------------------------------------------------
    # LLM 调用（含重试）
    # ------------------------------------------------------------------

    def _call_llm(self, prompt: str, text: str, max_retries: int = 3) -> Optional[str]:
        """调用 LLM，带指数退避重试"""
        client = self._get_llm_client()
        if client is None:
            return None

        for attempt in range(max_retries):
            try:
                # 统一走 OpenAI SDK（langextract v1.6 的 Extractor 类已移除）
                response = client.chat.completions.create(
                    model=self.config.llm_model,
                    messages=[
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": text},
                    ],
                    temperature=0.3,
                    timeout=120,
                )
                return response.choices[0].message.content

            except Exception as e:
                wait = 2 ** attempt
                logger.warning(f"LLM 调用失败 (attempt {attempt + 1}/{max_retries}): {e}，{wait}s 后重试")
                time.sleep(wait)

        logger.error(f"LLM 调用全部 {max_retries} 次重试均失败")
        return None

    # ------------------------------------------------------------------
    # 核心：批量评论提取
    # ------------------------------------------------------------------

    def extract_reviews(self, reviews: list[dict]) -> dict:
        """对评论列表进行结构化情感/维度提取

        Args:
            reviews: [{"text": str, "voted_up": bool, "timestamp": int}, ...]

        Returns:
            {
                "praises": [{"aspect": str, "quote": str, "count": int}, ...],
                "complaints": [{"aspect": str, "quote": str, "count": int, "severity": str}, ...],
                "sentiment": {"positive": float, "negative": float, "neutral": float}
            }
        """
        if not reviews:
            return {
                "praises": [],
                "complaints": [],
                "sentiment": {"positive": 0, "negative": 0, "neutral": 0},
            }

        # 如果没有 LLM 配置，使用基于 voted_up 字段的粗粒度分析
        if not self.config.is_llm_configured():
            logger.info("LLM 未配置，使用 voted_up 字段进行粗粒度分析")
            return self._extract_by_vote_only(reviews)

        # 有 LLM 时的细粒度分析
        return self._extract_with_llm(reviews)

    def _extract_by_vote_only(self, reviews: list[dict]) -> dict:
        """仅基于 voted_up 字段的粗粒度分析（LLM 不可用时的降级方案）"""
        total = len(reviews)
        pos_count = sum(1 for r in reviews if r.get("voted_up", True))
        neg_count = total - pos_count

        return {
            "praises": [
                {"aspect": "综合好评", "quote": "玩家推荐此游戏", "count": pos_count}
            ],
            "complaints": [
                {"aspect": "综合差评", "quote": "玩家不推荐此游戏", "count": neg_count,
                 "severity": "高频" if neg_count > total * 0.3 else "偶发"}
            ],
            "sentiment": {
                "positive": round(pos_count / total * 100, 1) if total else 0,
                "negative": round(neg_count / total * 100, 1) if total else 0,
                "neutral": 0,
            },
        }

    def _extract_with_llm(self, reviews: list[dict]) -> dict:
        """使用 LLM 进行细粒度评论分析"""
        # 拼接评论文本（最多处理 50 条，避免 token 超限）
        sample = reviews[:50]
        text_lines = [f"[{i}] {r['text'][:200]}" for i, r in enumerate(sample)]
        combined_text = "\n".join(text_lines)

        result_text = self._call_llm(self.EXTRACT_PROMPT, combined_text)

        if result_text is None:
            # LLM 失败，降级
            return self._extract_by_vote_only(reviews)

        # 解析 LLM 返回的 JSON
        try:
            # 清理可能的 markdown 代码块包装
            cleaned = result_text.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1]
                if cleaned.endswith("```"):
                    cleaned = cleaned[:-3]
            extractions = json.loads(cleaned)
            if not isinstance(extractions, list):
                extractions = []
        except json.JSONDecodeError:
            logger.warning("LLM 返回 JSON 解析失败，降级到粗粒度分析")
            return self._extract_by_vote_only(reviews)

        # 汇总统计
        praise_counter = Counter()
        complaint_counter = Counter()
        praise_quotes = {}
        complaint_quotes = {}

        pos_count = 0
        neg_count = 0
        neu_count = 0

        for ext in extractions:
            sentiment = ext.get("sentiment", "neutral")
            if sentiment == "positive":
                pos_count += 1
            elif sentiment == "negative":
                neg_count += 1
            else:
                neu_count += 1

            for aspect in ext.get("praise_aspects", []):
                praise_counter[aspect] += 1
                if aspect not in praise_quotes:
                    praise_quotes[aspect] = ext.get("key_quote", "")

            for aspect in ext.get("complaint_aspects", []):
                complaint_counter[aspect] += 1
                if aspect not in complaint_quotes:
                    complaint_quotes[aspect] = ext.get("key_quote", "")

        total = pos_count + neg_count + neu_count

        # 构建输出
        praises = [
            {
                "aspect": aspect,
                "quote": praise_quotes.get(aspect, ""),
                "count": count,
            }
            for aspect, count in praise_counter.most_common(10)
        ]

        complaints = [
            {
                "aspect": aspect,
                "quote": complaint_quotes.get(aspect, ""),
                "count": count,
                "severity": "高频" if count > len(sample) * 0.15 else "偶发",
            }
            for aspect, count in complaint_counter.most_common(10)
        ]

        return {
            "praises": praises[:5],
            "complaints": complaints[:5],
            "sentiment": {
                "positive": round(pos_count / total * 100, 1) if total else 0,
                "negative": round(neg_count / total * 100, 1) if total else 0,
                "neutral": round(neu_count / total * 100, 1) if total else 0,
            },
        }

    # ------------------------------------------------------------------
    # HTML 报告生成
    # ------------------------------------------------------------------

    def generate_html_report(
        self,
        game_detail: dict,
        extraction: dict,
        reviews: list[dict],
        player_count: int = 0,
    ) -> str:
        """生成自包含的交互式 HTML 分析报告

        Args:
            game_detail: get_game_detail() 的返回值
            extraction: extract_reviews() 的返回值
            reviews: 评论列表
            player_count: 当前在线人数

        Returns:
            完整的 HTML 字符串（含 plotly 图表和 CSS 样式）
        """
        import plotly.graph_objects as go
        from plotly.subplots import make_subplots

        # 创建图表
        fig = make_subplots(
            rows=1, cols=2,
            subplot_titles=("好评维度分布", "差评维度分布"),
            specs=[[{"type": "bar"}, {"type": "bar"}]],
        )

        # 好评柱状图
        praises = extraction.get("praises", [])
        if praises:
            fig.add_trace(
                go.Bar(
                    x=[p["count"] for p in praises],
                    y=[p["aspect"] for p in praises],
                    orientation="h",
                    marker_color="#4ade80",
                    name="好评",
                    text=[p["count"] for p in praises],
                    textposition="outside",
                ),
                row=1, col=1,
            )

        # 差评柱状图
        complaints = extraction.get("complaints", [])
        if complaints:
            fig.add_trace(
                go.Bar(
                    x=[c["count"] for c in complaints],
                    y=[c["aspect"] for c in complaints],
                    orientation="h",
                    marker_color="#f87171",
                    name="差评",
                    text=[f"{c['count']} ({c['severity']})" for c in complaints],
                    textposition="outside",
                ),
                row=1, col=2,
            )

        fig.update_layout(
            height=400,
            showlegend=False,
            paper_bgcolor="#1a1a2e",
            plot_bgcolor="#1a1a2e",
            font=dict(color="#e0e0e0"),
            margin=dict(l=20, r=20, t=40, b=20),
        )

        # 好评率仪表盘
        sentiment = extraction.get("sentiment", {})
        pos_rate = sentiment.get("positive", 0)

        gauge = go.Figure(go.Indicator(
            mode="gauge+number",
            value=pos_rate,
            title={"text": f"好评率", "font": {"color": "#e0e0e0"}},
            number={"suffix": "%", "font": {"color": "#4ade80"}},
            gauge={
                "axis": {"range": [0, 100], "tickcolor": "#e0e0e0"},
                "bar": {"color": "#4ade80"},
                "steps": [
                    {"range": [0, 40], "color": "rgba(248,113,113,0.3)"},
                    {"range": [40, 70], "color": "rgba(251,191,36,0.3)"},
                    {"range": [70, 100], "color": "rgba(74,222,128,0.3)"},
                ],
                "bgcolor": "#16213e",
            },
        ))
        gauge.update_layout(
            height=250,
            paper_bgcolor="#1a1a2e",
            font=dict(color="#e0e0e0"),
        )

        # 嵌入 plotly JS
        chart_html = fig.to_html(full_html=False, include_plotlyjs="cdn")
        gauge_html = gauge.to_html(full_html=False, include_plotlyjs=False)

        # 好评/差评评论卡片
        positive_reviews = [r for r in reviews if r.get("voted_up", True)][:3]
        negative_reviews = [r for r in reviews if not r.get("voted_up", True)][:3]

        pos_cards = "".join(
            f'<div class="review-card positive"><p>{r["text"][:200]}</p></div>'
            for r in positive_reviews
        )
        neg_cards = "".join(
            f'<div class="review-card negative"><p>{r["text"][:200]}</p></div>'
            for r in negative_reviews
        )

        # 价格显示
        price_html = f'<span class="price-current">{game_detail.get("price_current", "未知")}</span>'
        if game_detail.get("discount", 0) > 0:
            price_html = (
                f'<span class="price-current discount">{game_detail["price_current"]}</span> '
                f'<span class="price-original">{game_detail["price_original"]}</span> '
                f'<span class="discount-badge">-{game_detail["discount"]}%</span>'
            )

        genres_html = ", ".join(game_detail.get("genres", []))

        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{game_detail.get("name", "游戏")} - SteamSense 分析报告</title>
<script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
<style>
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #0f0f23; color: #e0e0e0;
    max-width: 1000px; margin: 0 auto; padding: 20px;
}}
h1 {{ font-size: 28px; color: #a78bfa; margin-bottom: 5px; }}
h2 {{ font-size: 20px; color: #a78bfa; margin: 30px 0 15px; border-bottom: 1px solid #333; padding-bottom: 8px; }}
.header {{ display: flex; gap: 20px; margin-bottom: 20px; }}
.header img {{ width: 460px; border-radius: 8px; }}
.info-cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; margin: 20px 0; }}
.card {{
    background: #1a1a2e; border-radius: 10px; padding: 16px;
    border: 1px solid #2a2a4a;
}}
.card .label {{ font-size: 12px; color: #888; text-transform: uppercase; }}
.card .value {{ font-size: 24px; font-weight: bold; margin-top: 4px; }}
.card .value.green {{ color: #4ade80; }}
.card .value.red {{ color: #f87171; }}
.card .value.purple {{ color: #a78bfa; }}
.price-current {{ color: #f87171; font-size: 28px; font-weight: bold; }}
.price-original {{ color: #888; text-decoration: line-through; font-size: 18px; }}
.discount-badge {{ background: #4ade80; color: #000; padding: 2px 8px; border-radius: 4px; font-weight: bold; }}
.price-free {{ color: #4ade80; font-size: 28px; font-weight: bold; }}
.review-cards {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
.review-card {{ padding: 12px; border-radius: 8px; font-size: 14px; line-height: 1.6; }}
.review-card.positive {{ border-left: 3px solid #4ade80; background: rgba(74,222,128,0.1); }}
.review-card.negative {{ border-left: 3px solid #f87171; background: rgba(248,113,113,0.1); }}
.chart-container {{ margin: 20px 0; }}
.praise-list, .complaint-list {{ list-style: none; }}
.praise-list li, .complaint-list li {{
    padding: 8px 12px; margin: 4px 0; border-radius: 6px;
    display: flex; justify-content: space-between;
}}
.praise-list li {{ background: rgba(74,222,128,0.1); border-left: 3px solid #4ade80; }}
.complaint-list li {{ background: rgba(248,113,113,0.1); border-left: 3px solid #f87171; }}
.badge {{ font-size: 12px; padding: 2px 6px; border-radius: 4px; }}
.badge.green {{ background: #4ade80; color: #000; }}
.badge.red {{ background: #f87171; color: #000; }}
.badge.yellow {{ background: #fbbf24; color: #000; }}
footer {{ text-align: center; color: #555; margin-top: 40px; font-size: 12px; }}
</style>
</head>
<body>

<h1>🎮 {game_detail.get("name", "游戏")}</h1>
<p style="color:#888;margin-bottom:12px;">{genres_html}</p>

<div class="header">
    <img src="{game_detail.get("header_image", "")}" alt="{game_detail.get("name", "")}"
         onerror="this.style.display='none'">
</div>

<div class="info-cards">
    <div class="card">
        <div class="label">💰 价格</div>
        <div class="value">{price_html}</div>
    </div>
    <div class="card">
        <div class="label">👥 当前在线</div>
        <div class="value purple">{player_count:,}</div>
    </div>
    <div class="card">
        <div class="label">📅 发行日期</div>
        <div class="value" style="font-size:18px">{game_detail.get("release_date", "未知")}</div>
    </div>
    <div class="card">
        <div class="label">📝 评价总数</div>
        <div class="value" style="font-size:18px">{game_detail.get("recommendation_count", 0):,}</div>
    </div>
</div>

<h2>📊 好评率</h2>
<div class="chart-container">{gauge_html}</div>

<h2>📈 评论维度分析</h2>
<div class="chart-container">{chart_html}</div>

<h2>👍 好评维度 TOP</h2>
<ul class="praise-list">
{''.join(f'<li><span>{p["aspect"]}</span><span class="badge green">{p["count"]}次</span></li>' for p in praises)}
</ul>

<h2>👎 差评短板</h2>
<ul class="complaint-list">
{''.join(f'<li><span>{c["aspect"]}</span><span class="badge red">{c["count"]}次 · {c["severity"]}</span></li>' for c in complaints)}
</ul>

<h2>💬 典型评论</h2>
<div class="review-cards">
    <div>
        <h3 style="color:#4ade80;margin-bottom:8px;">👍 好评</h3>
        {pos_cards or '<p style="color:#888">暂无好评样本</p>'}
    </div>
    <div>
        <h3 style="color:#f87171;margin-bottom:8px;">👎 差评</h3>
        {neg_cards or '<p style="color:#888">暂无差评样本</p>'}
    </div>
</div>

<footer>
    SteamSense · 数据来源 Steam 公开 API · 生成时间 {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M')}
</footer>

</body>
</html>"""
        return html
