# -*- coding: utf-8 -*-
"""
游戏对比 PK 模块
两游戏多维度对比分析 + LLM 总结
"""

import json
import time
import logging
from typing import Optional, Any

logger = logging.getLogger(__name__)


class GameComparator:
    """游戏对比分析器

    对比维度：
    1. 价格 — 官方价对比 + 哪个更便宜
    2. 在线人数 — 当前实时在线对比
    3. 好评率 — 玩家满意度对比
    4. 好评维度 — 玩家夸什么（各取 TOP5）
    5. 差评短板 — 玩家骂什么（含严重程度 + 是否通病）
    6. LLM 总结 — AI 综合评语 + "选谁"建议
    """

    COMPARISON_PROMPT = """你是资深游戏评测。对比两款游戏，分析各自适合的玩家群。

游戏A: {game_a}
游戏B: {game_b}

数据:
- 价格: A={price_a}, B={price_b} | 好评率: A={rate_a}%, B={rate_b}% | 在线: A={players_a}, B={players_b}
- 玩家夸A: {praises_a}
- 玩家骂A: {complaints_a}
- 玩家夸B: {praises_b}
- 玩家骂B: {complaints_b}

返回JSON:
{{
    "summary": "100字对比",
    "type_a": "A的核心受众(6字)",
    "recommend_a": "推荐A理由(30字)",
    "type_b": "B的核心受众(6字)",
    "recommend_b": "推荐B理由(30字)",
    "budget_pick": "预算优先(20字)",
    "quality_pick": "品质优先(20字)",
    "praise_a_desc": {{"玩法":"8字","画面":"8字"}} (每个方面都要有),
    "praise_b_desc": {{"玩法":"8字"}} (每个方面都要有),
    "complaint_a_desc": {{"剧情":"8字"}} (每个方面都要有),
    "complaint_b_desc": {{"优化":"8字"}} (每个方面都要有),
    "winner_by_dimension": {{"price":"A/B","popularity":"A/B","rating":"A/B"}},
    "suggestion": "20字"
}}
只返回JSON。"""

    def __init__(self, config):
        """初始化对比器

        Args:
            config: Config 对象
        """
        self.config = config
        self._client = None

    def _get_client(self):
        """获取 LLM 客户端"""
        if self._client is not None:
            return self._client

        try:
            from openai import OpenAI
            self._client = OpenAI(
                api_key=self.config.llm_api_key,
                base_url=self.config.llm_base_url,
                timeout=60,
            )
            return self._client
        except Exception:
            return None

    def _call_llm(self, prompt: str, max_retries: int = 3) -> Optional[str]:
        """调用 LLM（带重试）"""
        client = self._get_client()
        if client is None:
            return None

        for attempt in range(max_retries):
            try:
                response = client.chat.completions.create(
                    model=self.config.llm_model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.5,
                    timeout=120,
                )
                return response.choices[0].message.content
            except Exception as e:
                wait = 2 ** attempt
                logger.warning(f"LLM 调用失败 (attempt {attempt + 1}): {e}")
                time.sleep(wait)

        return None

    # ------------------------------------------------------------------
    # 主对比流程
    # ------------------------------------------------------------------

    def compare(
        self,
        appid1: int,
        appid2: int,
        steam_api: Any,
        extractor: Any,
        browser_api: Any = None,
    ) -> dict:
        """对两款游戏进行全面对比

        Args:
            appid1: 游戏A的 AppID
            appid2: 游戏B的 AppID
            steam_api: SteamAPI 实例
            extractor: ReviewExtractor 实例

        Returns:
            结构化对比结果 dict
        """
        # 拉取两款游戏的基本信息和评论
        detail_a = steam_api.get_game_detail(appid1)
        detail_b = steam_api.get_game_detail(appid2)

        if not detail_a or not detail_b:
            missing = []
            if not detail_a:
                missing.append(f"AppID {appid1}")
            if not detail_b:
                missing.append(f"AppID {appid2}")
            return {"error": f"无法获取游戏信息: {', '.join(missing)}"}

        players_a = steam_api.get_player_count(appid1)
        players_b = steam_api.get_player_count(appid2)

        # 评论优先浏览器（真实数据），降级 API
        reviews_a = []
        reviews_b = []
        if browser_api:
            try:
                reviews_a = browser_api.get_reviews(appid1, count=50)
                reviews_b = browser_api.get_reviews(appid2, count=50)
            except Exception:
                pass
        if not reviews_a:
            reviews_a = steam_api.get_reviews(appid1, language="schinese", count=50)
        if not reviews_b:
            reviews_b = steam_api.get_reviews(appid2, language="schinese", count=50)

        extraction_a = extractor.extract_reviews(reviews_a)
        extraction_b = extractor.extract_reviews(reviews_b)

        # 如果评论为空但有评价总数，用 75% 粗估（避免 LLM 判为 0 分）
        if extraction_a["sentiment"]["positive"] == 0 and detail_a.get("recommendation_count", 0) > 0:
            extraction_a["sentiment"]["positive"] = 75.0
        if extraction_b["sentiment"]["positive"] == 0 and detail_b.get("recommendation_count", 0) > 0:
            extraction_b["sentiment"]["positive"] = 75.0

        # 构建对比数据
        result = {
            "game_a": {
                "appid": appid1,
                "name": detail_a["name"],
                "price": detail_a["price_current"],
                "discount": detail_a.get("discount", 0),
                "player_count": players_a,
                "rating": extraction_a["sentiment"]["positive"],
                "genres": detail_a.get("genres", []),
                "header_image": detail_a.get("header_image", ""),
            },
            "game_b": {
                "appid": appid2,
                "name": detail_b["name"],
                "price": detail_b["price_current"],
                "discount": detail_b.get("discount", 0),
                "player_count": players_b,
                "rating": extraction_b["sentiment"]["positive"],
                "genres": detail_b.get("genres", []),
                "header_image": detail_b.get("header_image", ""),
            },
            "price_comparison": self._compare_price(detail_a, detail_b),
            "player_comparison": self._compare_players(players_a, players_b),
            "rating_comparison": self._compare_ratings(
                extraction_a["sentiment"], extraction_b["sentiment"]
            ),
            "praises_a": extraction_a.get("praises", [])[:5],
            "praises_b": extraction_b.get("praises", [])[:5],
            "complaints_a": extraction_a.get("complaints", [])[:5],
            "complaints_b": extraction_b.get("complaints", [])[:5],
            "llm_verdict": {},
        }

        # LLM 综合评语
        if self.config.is_llm_configured():
            result["llm_verdict"] = self._generate_verdict(
                detail_a["name"], detail_b["name"],
                detail_a["price_current"], detail_b["price_current"],
                extraction_a["sentiment"]["positive"],
                extraction_b["sentiment"]["positive"],
                players_a, players_b,
                extraction_a.get("praises", []),
                extraction_b.get("praises", []),
                extraction_a.get("complaints", []),
                extraction_b.get("complaints", []),
            )
        else:
            # 无 LLM 时根据数据自动生成结论
            result["llm_verdict"] = self._auto_verdict(result)

        return result

    # ------------------------------------------------------------------
    # 各维度对比
    # ------------------------------------------------------------------

    @staticmethod
    def _compare_price(detail_a: dict, detail_b: dict) -> dict:
        """价格对比"""
        def parse_price(p: str) -> float:
            """从 '¥ 268.00' 或 '免费' 中解析数字"""
            if "免费" in p:
                return 0.0
            try:
                return float(p.replace("¥", "").replace(",", "").strip())
            except (ValueError, AttributeError):
                return 999999.0

        p_a = parse_price(detail_a.get("price_current", "未知"))
        p_b = parse_price(detail_b.get("price_current", "未知"))

        if p_a == p_b:
            winner = "平手"
        else:
            winner = "A" if p_a < p_b else "B"

        return {
            "price_a": detail_a.get("price_current", "未知"),
            "price_b": detail_b.get("price_current", "未知"),
            "cheaper": winner,
            "diff": f"¥ {abs(p_a - p_b):.2f}" if p_a != p_b else "价格相同",
        }

    @staticmethod
    def _compare_players(pa: int, pb: int) -> dict:
        """在线人数对比"""
        if pa == pb:
            winner = "平手"
        else:
            winner = "A" if pa > pb else "B"

        return {
            "players_a": pa,
            "players_b": pb,
            "ratio": round(pa / pb, 2) if pb > 0 else float("inf"),
            "winner": winner,
        }

    @staticmethod
    def _compare_ratings(sa: dict, sb: dict) -> dict:
        """好评率对比"""
        ra = sa.get("positive", 0)
        rb = sb.get("positive", 0)

        if ra == rb:
            winner = "平手"
        else:
            winner = "A" if ra > rb else "B"

        return {
            "rate_a": ra,
            "rate_b": rb,
            "diff": round(abs(ra - rb), 1),
            "winner": winner,
        }

    def _generate_verdict(
        self,
        name_a: str, name_b: str,
        price_a: str, price_b: str,
        rate_a: float, rate_b: float,
        players_a: int, players_b: int,
        praises_a: list, praises_b: list,
        complaints_a: list, complaints_b: list,
    ) -> dict:
        """Step 6: LLM 生成综合对比总结"""
        prompt = self.COMPARISON_PROMPT.format(
            game_a=name_a, game_b=name_b,
            price_a=price_a, price_b=price_b,
            rate_a=rate_a, rate_b=rate_b,
            players_a=players_a, players_b=players_b,
            praises_a=json.dumps([p["aspect"] for p in praises_a[:3]], ensure_ascii=False),
            praises_b=json.dumps([p["aspect"] for p in praises_b[:3]], ensure_ascii=False),
            complaints_a=json.dumps([c["aspect"] for c in complaints_a[:3]], ensure_ascii=False),
            complaints_b=json.dumps([c["aspect"] for c in complaints_b[:3]], ensure_ascii=False),
        )

        result_text = self._call_llm(prompt)
        if result_text is None:
            return {"error": "LLM 调用失败"}

        try:
            cleaned = result_text.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1]
                if cleaned.endswith("```"):
                    cleaned = cleaned[:-3]
            return json.loads(cleaned)
        except json.JSONDecodeError:
            return {"raw_summary": result_text, "note": "JSON 解析失败"}

    @staticmethod
    def _auto_verdict(result: dict) -> dict:
        """无 LLM 时根据数据自动生成结论"""
        # 简单规则：比较价格 + 好评率
        price_winner = result["price_comparison"]["cheaper"]
        rating_winner = result["rating_comparison"]["winner"]
        player_winner = result["player_comparison"]["winner"]

        # 投票制
        votes = {"A": 0, "B": 0}
        for w in [price_winner, rating_winner, player_winner]:
            if w in votes:
                votes[w] += 1

        if votes["A"] > votes["B"]:
            verdict = "A"
        elif votes["B"] > votes["A"]:
            verdict = "B"
        else:
            verdict = "平手"

        name_a = result['game_a']['name']
        name_b = result['game_b']['name']
        return {
            "summary": f"综合对比：{name_a} vs {name_b}。价格{'A更便宜' if price_winner=='A' else 'B更便宜' if price_winner=='B' else '相同'}，好评率{'A更高' if rating_winner=='A' else 'B更高' if rating_winner=='B' else '持平'}，在线{'A更多' if player_winner=='A' else 'B更多' if player_winner=='B' else '持平'}。",
            "type_a": name_a[:6] + "玩家",
            "recommend_a": f"{name_a}在{price_winner == 'A' and '价格、' or ''}{rating_winner == 'A' and '口碑、' or ''}{player_winner == 'A' and '人气' or ''}方面占优",
            "type_b": name_b[:6] + "玩家",
            "recommend_b": f"{name_b}在{price_winner == 'B' and '价格、' or ''}{rating_winner == 'B' and '口碑、' or ''}{player_winner == 'B' and '人气' or ''}方面占优",
            "budget_pick": f"预算优先选{'A' if price_winner=='A' else 'B'}",
            "quality_pick": f"品质优先选{'A' if rating_winner=='A' else 'B'}",
            "winner_by_dimension": {"price": price_winner, "popularity": player_winner, "rating": rating_winner},
            "praise_a_desc": {}, "praise_b_desc": {},
            "complaint_a_desc": {}, "complaint_b_desc": {},
            "suggestion": f"{'A更值得入手' if verdict=='A' else 'B更值得入手' if verdict=='B' else '两款均可'}",
        }
