# -*- coding: utf-8 -*-
"""
AI 游戏推荐模块
基于 LLM 的自然语言游戏推荐引擎
"""

import json
import time
import logging
from typing import Optional, Any

logger = logging.getLogger(__name__)


class GameRecommender:
    """AI 游戏推荐引擎

    四阶段流水线：
    1. LLM 提取用户偏好（类型、玩法、价格、联机等）
    2. Steam 搜索候选游戏
    3. LLM 为每个候选打分排序
    4. LLM 生成推荐理由
    """

    PREFERENCE_PROMPT = """你是游戏推荐专家。精确提取用户偏好，返回JSON。

字段：
- genre_preference: 游戏类型
- mechanics: 玩法和具体需求（如 5v5、大逃杀、开放世界、回合制）。将用户的所有具体要求都列出来
- max_price: 预算上限（人民币数字，无则null）
- multiplayer: 是否联机（true/false/null）
- style: 美术风格
- reference_games: 用户提到的参考游戏名
- difficulty: 难度偏好（高/中/低/null）

用户描述："""

    SCORING_PROMPT = """你是严格的游戏推荐评估器。根据用户偏好给候选打分（0-100）。

规则：
- 未发售/占位/概念页面：0分
- DLC、原声带、美术集、制作工具：0分
- 核心玩法模式必须严格匹配（如用户要5v5，大型战场/大逃杀/单人都不符，直接扣30分）
- 模式+风格+题材全部匹配：80+
- 类型沾边核心不符：20-40
- 只返回前6个最匹配的
- 每个候选用25-40字说明：哪里匹配、哪里不匹配

用户偏好：{preferences}

候选列表：
{candidates}

返回：[{{"name":"游戏名","score":85,"reason":"25-40字的详细匹配理由"}}]
只返回JSON。"""

    def __init__(self, config):
        """初始化推荐引擎

        Args:
            config: Config 对象
        """
        self.config = config
        self._client = None

    def _get_client(self):
        """获取 LLM 客户端（与 extractor 共用模式）"""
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
                    temperature=0.4,
                    timeout=120,
                )
                return response.choices[0].message.content
            except Exception as e:
                wait = 2 ** attempt
                logger.warning(f"LLM 调用失败 (attempt {attempt + 1}): {e}")
                time.sleep(wait)

        return None

    # ------------------------------------------------------------------
    # 主推荐流程
    # ------------------------------------------------------------------

    def recommend(
        self,
        user_description: str,
        steam_api: Any,
        top_n: int = 5,
    ) -> dict:
        """根据用户描述推荐游戏

        Args:
            user_description: 自然语言描述，如 "我想找一个像黑神话的国产动作游戏，难度低，100以内"
            steam_api: SteamAPI 实例
            top_n: 最终返回的推荐数量

        Returns:
            {
                "preferences": {提取出的偏好},
                "recommendations": [
                    {"appid": int, "name": str, "score": int, "reason": str, "price": str}
                ]
            }
        """
        result = {
            "preferences": {},
            "recommendations": [],
        }

        # Step 1: 提取用户偏好
        preferences = self._extract_preferences(user_description)
        result["preferences"] = preferences

        # Step 2: 搜索候选游戏
        candidates = self._search_candidates(preferences, steam_api)
        if not candidates:
            return result

        # Step 3 & 4: 打分 + 生成理由
        if self.config.is_llm_configured():
            scored = self._score_candidates(preferences, candidates)
            final = self._merge_scores(candidates, scored, top_n)
            # 过滤低分（<40 的不推荐）
            final = [f for f in final if f.get("score", 0) >= 40]
        else:
            # 无 LLM 时按 Steam 搜索结果顺序返回
            final = [
                {
                    "appid": c["appid"],
                    "name": c["name"],
                    "score": 0,
                    "reason": "-- LLM 未配置，无法生成理由 --",
                    "price": c.get("price", "未知"),
                }
                for c in candidates[:top_n]
            ]

        result["recommendations"] = final
        return result

    def _extract_preferences(self, description: str) -> dict:
        """Step 1: LLM 提取用户偏好"""
        if not self.config.is_llm_configured():
            return {
                "raw_description": description,
                "reference_games": [],
                "note": "LLM 未配置，仅做关键词搜索",
            }

        result_text = self._call_llm(self.PREFERENCE_PROMPT + description)
        if result_text is None:
            return {"raw_description": description, "error": "LLM 调用失败"}

        try:
            cleaned = result_text.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1]
                if cleaned.endswith("```"):
                    cleaned = cleaned[:-3]
            return json.loads(cleaned)
        except json.JSONDecodeError:
            return {"raw_text": result_text, "note": "JSON 解析失败，使用原始结果"}

    SEARCH_EXPAND_PROMPT = """你是游戏搜索专家。用户要找类似 {ref_games} 的游戏，偏好类型 {genre}。

请列出 8-12 个 Steam 搜索关键词（每行一个，不要编号）：
1. 用户提到的参考游戏名
2. 该类型最热门的游戏名（如 FPS→CSGO、使命召唤、战地、Apex；RPG→巫师3、上古卷轴、最终幻想）
3. 知名游戏系列名
4. 核心玩法关键词

只返回关键词列表。"""

    def _search_candidates(self, preferences: dict, steam_api: Any) -> list[dict]:
        """Step 2: LLM 扩展搜索词 → Steam 搜索 → 过滤"""
        candidates = []
        seen = set()

        ref_games = preferences.get("reference_games") or []
        genre = preferences.get("genre_preference", "")
        mechanics = preferences.get("mechanics") or []

        # 基础搜索词
        search_terms = list(ref_games)
        if genre:
            search_terms.append(genre)
        for m in mechanics[:2]:
            search_terms.append(m)

        # LLM 扩展搜索词（参考游戏为空也能扩展）
        if self.config.is_llm_configured():
            ref_str = ", ".join(ref_games) if ref_games else "无"
            prompt = self.SEARCH_EXPAND_PROMPT.format(
                ref_games=ref_str, genre=genre
            )
            result = self._call_llm(prompt)
            if result:
                extra = [line.strip() for line in result.split("\n")
                         if line.strip() and len(line.strip()) < 30]
                search_terms.extend(extra[:6])

        # 已知未发售/占位游戏（Steam 上有虚假列表）
        fake_games = {
            "女神异闻录６", "Persona 6", "GTA 6", "Half-Life 3",
            "战地风云 6", "战地风云™ 6", "Battlefield 6",
            "使命召唤®：现代战争® 4", "Call of Duty: Modern Warfare 4",
            "Counter-Strike 3", "CS3",
        }

        # DLC/工具排除
        skip_keywords = ["DLC", "Soundtrack", "OST", "Artbook", "Guide",
                         "Demo", "Creator", "Pack", "组合", "服装",
                         "道具", "BGM", "工具", "Maker", "Editor"]

        for term in search_terms:
            if not term:
                continue
            results = steam_api.search_games(term, limit=15)
            for r in results:
                if r["appid"] not in seen:
                    seen.add(r["appid"])
                    name = r["name"]
                    if any(kw.lower() in name.lower() for kw in skip_keywords):
                        continue
                    if name in fake_games:
                        continue
                    detail = steam_api.get_game_detail(r["appid"])
                    if not detail:
                        continue
                    cats = " ".join(detail.get("categories", []))
                    if any(kw in cats for kw in ["可下载内容", "Downloadable Content"]):
                        continue
                    candidates.append({
                        "appid": r["appid"],
                        "name": name,
                        "description": detail.get("description", ""),
                        "price": detail.get("price_current", "未知"),
                        "header_image": detail.get("header_image", ""),
                        "genres": detail.get("genres", []),
                    })

        return candidates

    def _score_candidates(self, preferences: dict, candidates: list[dict]) -> list[dict]:
        """Step 3: LLM 打分"""
        candidate_text = "\n".join(
            f"- {c['name']} (AppID: {c['appid']}): {c.get('description', '')[:100]} [价格: {c.get('price', '未知')}]"
            for c in candidates
        )

        prompt = self.SCORING_PROMPT.format(
            preferences=json.dumps(preferences, ensure_ascii=False),
            candidates=candidate_text,
        )

        result_text = self._call_llm(prompt)
        if result_text is None:
            return []

        try:
            cleaned = result_text.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1]
                if cleaned.endswith("```"):
                    cleaned = cleaned[:-3]
            return json.loads(cleaned)
        except json.JSONDecodeError:
            return []

    def _merge_scores(
        self,
        candidates: list[dict],
        scored: list[dict],
        top_n: int,
    ) -> list[dict]:
        """合并打分结果，按分数排序"""
        # 建立名称→候选的映射
        name_map = {c["name"]: c for c in candidates}

        merged = []
        for s in scored:
            name = s.get("name", "")
            candidate = name_map.get(name, {})
            merged.append({
                "appid": candidate.get("appid", 0),
                "name": name,
                "score": s.get("score", 0),
                "reason": s.get("reason", ""),
                "price": candidate.get("price", "未知"),
                "header_image": candidate.get("header_image", ""),
                "description": candidate.get("description", ""),
                "genres": candidate.get("genres", []),
            })

        # 按分数降序
        merged.sort(key=lambda x: x["score"], reverse=True)
        return merged[:top_n]
