# -*- coding: utf-8 -*-
"""
Steam API 封装模块
所有 Steam 公开 API 的调用封装 — 无需 Key，全部免费
"""

import time
import requests
from typing import Optional


class SteamAPI:
    """Steam 公开 API 封装类

    提供游戏搜索、详情获取、在线人数查询、玩家评论拉取等功能。
    所有接口均为公开免费，无需 API Key。

    国内网络说明：
    - store.steampowered.com 被 GFW 墙，需要通过代理访问
    - api.steampowered.com 未被墙，可直连
    """

    STORE_API = "https://store.steampowered.com/api"
    STATS_API = "https://api.steampowered.com/ISteamUserStats"

    DEFAULT_PROXY = "http://127.0.0.1:7890"  # Clash 默认代理地址

    def __init__(
        self,
        timeout: int = 15,
        proxy: str | None = None,  # None=使用默认代理, ""=不用代理
        steam_cookie: str = "",    # steamLoginSecure
        steam_session_id: str = "",  # sessionid
        steam_birthtime: str = "",   # birthtime（Steam 年龄验证）
    ):
        """初始化 Steam API 客户端

        Args:
            timeout: HTTP 请求超时秒数
            proxy: 代理地址（仅用于 store.steampowered.com）。
                   默认使用 Clash 代理 http://127.0.0.1:7890。
            steam_cookie: steamLoginSecure cookie 值
            steam_session_id: sessionid cookie 值
            steam_birthtime: birthtime cookie 值（年龄验证用）
        """
        self.timeout = timeout

        # 解析代理设置
        if proxy is None:
            self._store_proxy = {"https": self.DEFAULT_PROXY}
        elif proxy == "":
            self._store_proxy = None
        else:
            self._store_proxy = {"https": proxy}

        # store.steampowered.com 走代理（被 GFW 墙）
        self._store_session = requests.Session()
        self._store_session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept": "application/json, text/plain, */*",
            "Referer": "https://store.steampowered.com/",
        })
        if self._store_proxy:
            self._store_session.proxies.update(self._store_proxy)

        # 注入 Steam 登录 Cookies
        cookie_count = 0
        for name, value in [
            ("steamLoginSecure", steam_cookie),
            ("sessionid", steam_session_id),
            ("birthtime", steam_birthtime),
        ]:
            if value:
                self._store_session.cookies.set(name, value, domain="store.steampowered.com")
                cookie_count += 1
        if cookie_count > 0:
            print(f"[SteamAPI] 已注入 {cookie_count} 个 Steam Cookie")

        # api.steampowered.com 直连（未被墙）
        self._stats_session = requests.Session()
        self._stats_session.headers.update({
            "User-Agent": "SteamSense/1.0 (Game Analysis Tool)",
        })

    # ------------------------------------------------------------------
    # 1. 搜索游戏
    # ------------------------------------------------------------------

    def search_games(self, query: str, limit: int = 10) -> list[dict]:
        """搜索 Steam 游戏

        Steam 的 /api/storesearch 已废弃，改用搜索建议 + 搜索页面 HTML 解析。

        Args:
            query: 搜索关键词（支持中文）
            limit: 返回结果数量上限

        Returns:
            [{"appid": int, "name": str, "logo": str}, ...]
        """
        import re

        results = []

        # 方案1: 搜索建议接口（返回少量精准结果，速度最快）
        try:
            suggest_url = "https://store.steampowered.com/search/suggest"
            suggest_params = {"term": query, "f": "games", "l": "schinese", "cc": "cn"}
            resp = self._store_session.get(
                suggest_url, params=suggest_params, timeout=self.timeout
            )
            resp.raise_for_status()
            html = resp.text

            # 从 data-ds-appid 和 match_name 中提取
            appids = re.findall(r'data-ds-appid="(\d+)"', html)
            names = re.findall(r'<div class="match_name">([^<]+)</div>', html)
            imgs = re.findall(r'<img src="([^"]+)"', html)

            for i in range(min(len(appids), len(names), limit)):
                results.append({
                    "appid": int(appids[i]),
                    "name": names[i].strip(),
                    "logo": imgs[i] if i < len(imgs) else "",
                })
        except Exception as e:
            print(f"[SteamAPI] suggest 搜索失败: {e}")

        # 方案2: 如果 suggest 结果不够，用搜索页面补充
        if len(results) < limit:
            try:
                search_url = "https://store.steampowered.com/search/"
                search_params = {"term": query, "l": "schinese", "cc": "cn"}
                resp = self._store_session.get(
                    search_url, params=search_params,
                    timeout=self.timeout + 10,
                )
                resp.raise_for_status()
                html = resp.text

                appids = re.findall(r'data-ds-appid="(\d+)"', html)
                names = re.findall(r'<span class="title">([^<]+)</span>', html)
                imgs = re.findall(r'<img src="([^"]+)" class=".*?search_capsule', html)
                if not imgs:
                    imgs = re.findall(
                        r'<img src="(https://shared\.(?:cloudflare-steam|akamaihd)\.net/steam/apps/\d+/[^"]+)"',
                        html,
                    )

                seen = {r["appid"] for r in results}
                for i in range(min(len(appids), len(names))):
                    aid = int(appids[i])
                    if aid not in seen and len(results) < limit:
                        seen.add(aid)
                        results.append({
                            "appid": aid,
                            "name": names[i].strip(),
                            "logo": imgs[i] if i < len(imgs) else "",
                        })
            except Exception as e:
                print(f"[SteamAPI] search 页面搜索失败: {e}")

        return results[:limit]

    # ------------------------------------------------------------------
    # 2. 游戏详情 + 中国区价格
    # ------------------------------------------------------------------

    def get_game_detail(self, appid: int) -> Optional[dict]:
        """获取游戏详情（含中国区价格）

        Args:
            appid: Steam App ID

        Returns:
            {
                "appid": int, "name": str, "description": str,
                "genres": [str], "categories": [str],
                "price_current": str,   # 如 "¥ 268.00" 或 "免费"
                "price_original": str,
                "discount": int,        # 折扣百分比，0 表示无折扣
                "release_date": str,
                "recommendation_count": int,
                "header_image": str,
            }
            失败返回 None
        """
        url = f"{self.STORE_API}/appdetails"
        params = {"appids": appid, "cc": "cn", "l": "schinese"}

        try:
            resp = self._store_session.get(url, params=params, timeout=self.timeout)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            print(f"[SteamAPI] 获取游戏详情失败 (appid={appid}): {e}")
            return None

        game_data = data.get(str(appid), {})
        if not game_data.get("success"):
            return None

        info = game_data["data"]

        # 解析价格（免费游戏没有 price_overview 字段）
        price_current = "免费"
        price_original = "免费"
        discount = 0

        price_info = info.get("price_overview")
        if price_info:
            price_current = price_info.get("final_formatted", "未知")
            price_original = price_info.get("initial_formatted", price_current)
            discount = price_info.get("discount_percent", 0)

        # 解析类型
        genres = [g.get("description", "") for g in info.get("genres", [])]
        categories = [c.get("description", "") for c in info.get("categories", [])]

        # 解析推荐数
        recommendations = info.get("recommendations", {})
        rec_count = recommendations.get("total", 0) if recommendations else 0

        # 解析发行日期
        release_date = info.get("release_date", {})
        release_str = release_date.get("date", "未知") if release_date else "未知"

        return {
            "appid": appid,
            "name": info.get("name", ""),
            "description": info.get("short_description", ""),
            "genres": genres,
            "categories": categories,
            "price_current": price_current,
            "price_original": price_original,
            "discount": discount,
            "release_date": release_str,
            "recommendation_count": rec_count,
            "header_image": info.get("header_image", ""),
        }

    # ------------------------------------------------------------------
    # 3. 当前在线人数
    # ------------------------------------------------------------------

    def get_player_count(self, appid: int) -> int:
        """获取游戏当前在线人数

        先尝试直连 api.steampowered.com，失败则走代理重试。

        Args:
            appid: Steam App ID

        Returns:
            在线玩家数量（整数），失败返回 0
        """
        url = f"{self.STATS_API}/GetNumberOfCurrentPlayers/v1/"
        params = {"appid": appid}

        # 依次尝试: 直连 → 代理
        for session, label in [
            (self._stats_session, "直连"),
            (self._store_session, "代理"),
        ]:
            try:
                resp = session.get(url, params=params, timeout=self.timeout)
                resp.raise_for_status()
                data = resp.json()
                return data.get("response", {}).get("player_count", 0)
            except Exception as e:
                print(f"[SteamAPI] 获取在线人数失败-{label} (appid={appid}): {e}")

        return 0

    # ------------------------------------------------------------------
    # 4. 玩家评论（支持分页）
    # ------------------------------------------------------------------

    def get_reviews(
        self,
        appid: int,
        language: str = "schinese",
        review_type: str = "all",
        count: int = 100,
    ) -> list[dict]:
        """拉取玩家评论，自动处理分页翻页

        Args:
            appid: Steam App ID
            language: 评论语言 schinese(简中) / english / all
            review_type: positive / negative / all
            count: 需要拉取的评论总数

        Returns:
            [{"text": str, "voted_up": bool, "timestamp": int}, ...]
        """
        url = f"{self.STORE_API}/appreviews/{appid}"
        reviews = []
        cursor = "*"
        per_page = min(count, 100)  # Steam 限制单页最多 100 条

        while len(reviews) < count:
            params = {
                "json": "1",
                "language": language,
                "review_type": review_type,
                "num_per_page": per_page,
                "cursor": cursor,
            }

            try:
                resp = self._store_session.get(url, params=params, timeout=self.timeout)
                resp.raise_for_status()
                data = resp.json()
            except Exception as e:
                print(f"[SteamAPI] 获取评论失败 (appid={appid}, cursor={cursor}): {e}")
                break

            batch = data.get("reviews", [])
            if not batch:
                break  # 没有更多评论了

            for r in batch:
                reviews.append({
                    "text": r.get("review", ""),
                    "voted_up": r.get("voted_up", True),
                    "timestamp": r.get("timestamp_created", 0),
                })

            # 获取下一页 cursor
            cursor = data.get("cursor", "")
            if not cursor:
                break

            # 礼貌延迟，避免触发频率限制
            time.sleep(0.3)

        return reviews[:count]

    # ------------------------------------------------------------------
    # 辅助方法
    # ------------------------------------------------------------------

    def get_review_summary(self, appid: int, language: str = "schinese") -> dict:
        """获取评论摘要（好评/差评/总数统计）

        优先使用 API，被代理 IP 403 时降级为解析商店 HTML 页面。

        Returns:
            {"total": int, "positive": int, "negative": int}
        """
        import re

        # 方案1: API 方式
        url = f"{self.STORE_API}/appreviews/{appid}"
        params = {
            "json": "1",
            "language": language,
            "num_per_page": 1,
            "cursor": "*",
        }

        try:
            resp = self._store_session.get(url, params=params, timeout=self.timeout)
            if resp.status_code == 200:
                data = resp.json()
                summary = data.get("query_summary", {})
                return {
                    "total": summary.get("total_reviews", 0),
                    "positive": summary.get("total_positive", 0),
                    "negative": summary.get("total_negative", 0),
                }
        except Exception:
            pass

        # 方案2: 解析商店 HTML 页面中的内联数据降级
        try:
            store_url = f"https://store.steampowered.com/app/{appid}/"
            resp = self._store_session.get(
                store_url, timeout=self.timeout + 10,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
            )
            resp.raise_for_status()
            html = resp.text

            # 内联 HTML 属性: review_summary_num_reviews" value="2581032"
            total_match = re.search(
                r'review_summary_num_reviews\s*"\s*value="(\d[\d,]*)"', html
            )
            pos_match = re.search(
                r'review_summary_num_positive_reviews\s*"\s*value="(\d[\d,]*)"', html
            )

            total = int(total_match.group(1).replace(",", "")) if total_match else 0
            positive = int(pos_match.group(1).replace(",", "")) if pos_match else 0

            if total > 0:
                negative = total - positive
                return {"total": total, "positive": positive, "negative": negative}
        except Exception as e:
            print(f"[SteamAPI] HTML 评论摘要解析也失败 (appid={appid}): {e}")

        return {"total": 0, "positive": 0, "negative": 0}
