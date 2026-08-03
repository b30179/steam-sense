# -*- coding: utf-8 -*-
"""
可视化与 HTML 报告模块
生成自包含的交互式 HTML 报告（plotly 图表 + 美观样式）
"""

from typing import Optional


class Visualizer:
    """可视化报告生成器

    为游戏分析结果生成完整的交互式 HTML 报告。
    包含：基本信息卡、价格面板、好评率仪表盘、维度对比图、评论云、对比表等。
    """

    # ------------------------------------------------------------------
    # 深色主题 CSS
    # ------------------------------------------------------------------

    BASE_CSS = """
    * { margin: 0; padding: 0; box-sizing: border-box; }
    body {
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC",
                     "Microsoft YaHei", sans-serif;
        background: linear-gradient(135deg, #0f0f23 0%, #1a1a2e 50%, #16213e 100%);
        color: #e0e0e0;
        max-width: 1100px;
        margin: 0 auto;
        padding: 24px;
        line-height: 1.6;
    }
    h1 { font-size: 32px; background: linear-gradient(90deg, #a78bfa, #22d3ee); -webkit-background-clip: text; -webkit-text-fill-color: transparent; background-clip: text; }
    h2 { font-size: 22px; color: #a78bfa; margin: 32px 0 16px; padding-bottom: 8px; border-bottom: 2px solid #2a2a4a; }
    h3 { font-size: 18px; color: #c4b5fd; margin: 20px 0 10px; }

    .header-section {
        display: flex; gap: 24px; align-items: flex-start;
        margin-bottom: 24px; flex-wrap: wrap;
    }
    .header-section img {
        width: 460px; border-radius: 12px; border: 2px solid #333;
    }
    .game-meta { flex: 1; min-width: 280px; }
    .game-meta p { color: #aaa; margin: 4px 0; }

    .info-cards {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
        gap: 16px;
        margin: 24px 0;
    }
    .card {
        background: rgba(26, 26, 46, 0.8);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(167, 139, 250, 0.2);
        border-radius: 12px;
        padding: 20px;
        transition: transform 0.2s, border-color 0.2s;
    }
    .card:hover {
        transform: translateY(-2px);
        border-color: rgba(167, 139, 250, 0.6);
    }
    .card .label {
        font-size: 12px; color: #888; text-transform: uppercase;
        letter-spacing: 1px; margin-bottom: 6px;
    }
    .card .value { font-size: 28px; font-weight: bold; }
    .card .value.green { color: #4ade80; }
    .card .value.red { color: #f87171; }
    .card .value.purple { color: #a78bfa; }
    .card .value.cyan { color: #22d3ee; }

    .price-free { color: #4ade80; font-size: 32px; font-weight: bold; }
    .price-current { color: #f87171; font-size: 32px; font-weight: bold; }
    .price-original { color: #666; text-decoration: line-through; font-size: 18px; margin-left: 8px; }
    .discount-badge {
        background: linear-gradient(135deg, #4ade80, #22d3ee);
        color: #000; padding: 4px 10px; border-radius: 6px;
        font-weight: bold; font-size: 14px; margin-left: 8px;
    }

    .dimension-list { list-style: none; }
    .dimension-list li {
        display: flex; justify-content: space-between; align-items: center;
        padding: 10px 14px; margin: 6px 0; border-radius: 8px;
    }
    .praise-item { background: rgba(74, 222, 128, 0.08); border-left: 3px solid #4ade80; }
    .complaint-item { background: rgba(248, 113, 113, 0.08); border-left: 3px solid #f87171; }
    .count-badge {
        padding: 2px 8px; border-radius: 20px; font-size: 12px; font-weight: 600;
    }
    .count-badge.green { background: #4ade80; color: #000; }
    .count-badge.red { background: #f87171; color: #000; }
    .count-badge.cyan { background: #22d3ee; color: #000; }
    .severity-badge {
        padding: 2px 6px; border-radius: 4px; font-size: 11px; margin-left: 6px;
    }
    .severity-badge.high { background: #dc2626; color: #fff; }
    .severity-badge.medium { background: #fbbf24; color: #000; }

    .review-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
    .review-card {
    transition: all 0.25s;
        padding: 14px; border-radius: 8px; font-size: 14px; line-height: 1.7;
        background: rgba(26, 26, 46, 0.6);
    }
    .review-card.positive { border-left: 4px solid #4ade80; border-radius: 10px; }
    .review-card.positive:hover { border-left-width: 6px; background: rgba(74,222,128,0.08); }
    .review-card.negative { border-left: 4px solid #f87171; border-radius: 10px; }
    .review-card.negative:hover { border-left-width: 6px; background: rgba(248,113,113,0.08); }
    .review-card .tag {
        font-size: 11px; padding: 2px 8px; border-radius: 4px;
        margin-bottom: 6px; display: inline-block;
    }
    .review-card .tag.good { background: #4ade80; color: #000; }
    .review-card .tag.bad { background: #f87171; color: #000; }

    .chart-container {
.chart-container:hover { border-color: rgba(167,139,250,0.35); }

    border: 1px solid rgba(167,139,250,0.1);
    transition: border-color 0.3s;
        background: rgba(26, 26, 46, 0.5);
        border-radius: 12px; padding: 16px; margin: 16px 0;
        border: 1px solid #2a2a4a;
    }

    .vs-header {
        display: flex; align-items: center; justify-content: center;
        gap: 20px; margin: 24px 0;
    }
    .vs-header .game-name {
        font-size: 24px; font-weight: bold; color: #a78bfa;
    }
    .vs-badge {
        font-size: 36px; font-weight: 900;
        background: linear-gradient(135deg, #a78bfa, #f87171);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent;
        background-clip: text;
    }
    .verdict-box {
        background: linear-gradient(135deg, rgba(167, 139, 250, 0.15), rgba(34, 211, 238, 0.1));
        border: 1px solid rgba(167, 139, 250, 0.3);
        border-radius: 12px; padding: 20px; margin: 20px 0;
    }
    .verdict-box .verdict-title { color: #a78bfa; font-size: 18px; font-weight: bold; }

    footer {
        text-align: center; color: #444; margin-top: 48px;
        padding: 20px; font-size: 12px; border-top: 1px solid #222;
    }

    @media (max-width: 768px) {
        .review-grid { grid-template-columns: 1fr; }
        .header-section { flex-direction: column; }
        .header-section img { width: 100%; }
        .info-cards { grid-template-columns: 1fr; }
    }
    """

    # ------------------------------------------------------------------
    # 报告生成
    # ------------------------------------------------------------------

    @staticmethod
    def generate_analysis_report(
        game_detail: dict,
        extraction: dict,
        reviews: list[dict],
        player_count: int = 0,
        summary: Optional[dict] = None,
        recommendation: str = "",
        similar_games: list = None,
    ) -> str:
        """生成单游戏分析 HTML 报告

        Args:
            game_detail: SteamAPI.get_game_detail 的返回
            extraction: ReviewExtractor.extract_reviews 的返回
            reviews: 评论列表
            player_count: 在线人数
            summary: 评论摘要（可选）

        Returns:
            完整 HTML 字符串
        """
        name = game_detail.get("name", "Unknown Game")
        price = game_detail.get("price_current", "未知")
        discount = game_detail.get("discount", 0)
        genres = ", ".join(game_detail.get("genres", []))
        sentiment = extraction.get("sentiment", {})
        pos_rate = sentiment.get("positive", 0)
        praises = extraction.get("praises", [])[:5]
        complaints = extraction.get("complaints", [])[:5]

        # 价格 HTML
        if price == "免费":
            price_block = '<span class="price-free">🆓 免费游戏</span>'
        elif discount > 0:
            price_block = f"""
            <span class="price-current">💰 {price}</span>
            <span class="price-original">{game_detail.get("price_original", "")}</span>
            <span class="discount-badge">-{discount}%</span>"""
        else:
            price_block = f'<span class="price-current">💰 {price}</span>'

        # 评论卡片
        pos_reviews = [r for r in reviews if r.get("voted_up", True)][:3]
        neg_reviews = [r for r in reviews if not r.get("voted_up", True)][:3]

        pos_cards = "".join(
            f'<div class="review-card positive"><span class="tag good">推荐</span><p>{r["text"][:250]}</p></div>'
            for r in pos_reviews
        ) or '<p style="color:#666">暂无好评</p>'

        neg_cards = "".join(
            f'<div class="review-card negative"><span class="tag bad">不推荐</span><p>{r["text"][:250]}</p></div>'
            for r in neg_reviews
        ) or '<p style="color:#666">暂无差评</p>'

        _ed = {}  # empty dict for f-string default

        similar_html = ""
        if similar_games:
            items = []
            for g in similar_games[:8]:
                n = g.get("name","").replace('"','&quot;').replace("'","&#39;")
                a = g.get("appid",0)
                p = g.get("price","未知")
                img = g.get("header_image","")
                pc = "#4ade80" if p == "免费" else "#f87171"
                item = '<div onclick="document.getElementById(&#39;search-input&#39;).value=&#39;'+n+'&#39;;analyzeGame('+str(a)+',&#39;'+n+'&#39;)" style="background:rgba(26,26,46,0.6);border:1px solid rgba(167,139,250,0.15);border-radius:10px;padding:10px;text-align:center;cursor:pointer;transition:all .2s" onmouseover="this.style.borderColor=&#39;rgba(167,139,250,0.5)&#39;" onmouseout="this.style.borderColor=&#39;rgba(167,139,250,0.15)&#39;"><img src="'+img+'" style="width:100%;border-radius:6px;aspect-ratio:16/9;object-fit:cover;margin-bottom:4px" onerror="this.style.display=&#39;none&#39;"><div style="font-size:12px;color:#e0e0e0;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">'+n+'</div><div style="font-size:11px;color:'+pc+';margin-top:2px">'+p+'</div></div>'
                items.append(item)
            similar_html = "<h2>🤝 同类游戏</h2><div style='display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:10px;margin:12px 0'>" + "".join(items) + "</div>"

        return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{name} - SteamSense 分析报告</title>
<style>{Visualizer.BASE_CSS}</style>
</head>
<body>

<div class="header-section">
    <img src="{game_detail.get('header_image', '')}" alt="{name}"
         onerror="this.style.display='none'">
    <div class="game-meta">
        <h1>{name}</h1>
        <p>📂 {genres}</p>
        <div style="background:rgba(167,139,250,0.08);border:1px solid rgba(167,139,250,0.2);border-radius:10px;padding:16px 20px;margin-top:14px;line-height:1.9;color:#c4b5fd;font-size:15px">📖 {game_detail.get("description","")}</div>
        <p>📅 发行日期: {game_detail.get('release_date', '未知')}</p>
        <p>📝 累计评价: {game_detail.get('recommendation_count', 0):,}</p>
    </div>
</div>

<div class="info-cards">
    <div class="card">
        <div class="label">💰 国区价格</div>
        <div class="value">{price_block}</div>
    </div>
    <div class="card">
        <div class="label">👥 当前在线</div>
        <div class="value cyan">{player_count:,}</div>
    </div>
    <div class="card">
        <div class="label">⭐ 玩家好评率</div>
        <div class="value" style="color:{'#4ade80' if pos_rate >= 70 else ('#fbbf24' if pos_rate >= 40 else '#f87171')}">{pos_rate}%</div>
    </div>
    <div class="card">
        <div class="label">📝 样本评论</div>
        <div class="value purple">{len(reviews)}</div>
    </div>
</div>

<!-- 推荐语 -->
{'' if not recommendation else f'''
<div style="background:linear-gradient(135deg,rgba(167,139,250,0.1),rgba(34,211,238,0.05));border:1px solid rgba(167,139,250,0.25);border-radius:14px;padding:20px 24px;margin:20px 0">
<div style="font-size:14px;color:#a78bfa;margin-bottom:8px">🎙️ 博主推荐</div>
<p style="font-size:16px;color:#e0e0e0;line-height:1.9;margin:0">{recommendation}</p>
</div>
'''}

<!-- 玩家怎么说：亮点 vs 短板 -->
<h2>🎮 玩家怎么说</h2>
<div style="display:grid;grid-template-columns:1fr 1fr;gap:20px;margin:16px 0">
    <div>
        <h3 style="color:#4ade80;margin-bottom:12px">👍 亮点 TOP5</h3>
        {''.join(f'<div style="background:rgba(74,222,128,0.06);border-left:3px solid #4ade80;border-radius:0 8px 8px 0;padding:12px 16px;margin:8px 0"><div style="font-weight:600;color:#e0e0e0;font-size:15px">{p["aspect"]}</div><div style="color:#888;font-size:13px;margin-top:3px">{p.get("quote","")}</div></div>' for p in praises[:5])}
        {'' if praises else '<p style="color:#666">暂无数据</p>'}
    </div>
    <div>
        <h3 style="color:#f87171;margin-bottom:12px">👎 短板 TOP5</h3>
        {''.join(f'<div style="background:rgba(248,113,113,0.06);border-left:3px solid #f87171;border-radius:0 8px 8px 0;padding:12px 16px;margin:8px 0"><div style="font-weight:600;color:#e0e0e0;font-size:15px">{c["aspect"]}</div><div style="color:#888;font-size:13px;margin-top:3px">{c.get("quote","")}</div></div>' for c in complaints[:5])}
        {'' if complaints else '<p style="color:#666">暂无数据</p>'}
    </div>
</div>

<h2>💬 典型评论</h2>
<div class="review-grid">
    <div><h3 style="color:#4ade80">👍 推荐评论</h3>{pos_cards}</div>
    <div><h3 style="color:#f87171">👎 批评评论</h3>{neg_cards}</div>
</div>

<div style="text-align:center;margin:24px 0">
<button onclick="window.print()" style="padding:10px 28px;background:linear-gradient(135deg,#a78bfa,#7c3aed);color:#fff;border:none;border-radius:8px;font-size:15px;font-weight:700;cursor:pointer">📥 导出 PDF</button>
</div>

{similar_html}</div>
<footer>🚀 SteamSense · 数据来源 Steam 公开 API · 生成时间 {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M')}</footer>

</body>
</html>"""

    # ------------------------------------------------------------------
    # 对比报告
    # ------------------------------------------------------------------

    @staticmethod
    def generate_compare_report(comparison: dict) -> str:
        """生成对比 PK HTML 报告

        Args:
            comparison: GameComparator.compare 的返回值

        Returns:
            完整 HTML 字符串
        """
        plotly_cdn = ""

        ga = comparison.get("game_a", {})
        gb = comparison.get("game_b", {})
        verdict = comparison.get("llm_verdict", {})

        # 雷达图：价格 / 好评率 / 在线人数 / 折扣归一化
        # 注意：价格和折扣越低越好，所以需要反转

        def price_to_score(p: str) -> float:
            if "免费" in p:
                return 100
            try:
                val = float(p.replace("¥", "").replace(",", "").strip())
                return max(0, 100 - val / 3)
            except (ValueError, AttributeError):
                return 50

        price_score_a = price_to_score(ga.get("price", "¥ 100"))
        price_score_b = price_to_score(gb.get("price", "¥ 100"))

        max_players = max(ga.get("player_count", 1), gb.get("player_count", 1), 1)
        player_score_a = round(ga.get("player_count", 0) / max_players * 100, 1)
        player_score_b = round(gb.get("player_count", 0) / max_players * 100, 1)

        radar_html = ""

        # 结论卡片
        verdict_html = ""
        if verdict:
            verdict_html = f"""
            <div style="background:linear-gradient(135deg,rgba(167,139,250,0.1),rgba(34,211,238,0.05));border:1px solid rgba(167,139,250,0.25);border-radius:14px;padding:24px;margin-bottom:24px">
                <div style="font-size:16px;color:#a78bfa;font-weight:700;margin-bottom:14px">🤖 AI 综合评语</div>
                <p style="color:#ccc;line-height:1.9;margin:0 0 14px 0">{verdict.get('summary', '')}</p>
                <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:16px">
                    <div style="background:rgba(167,139,250,0.08);border-radius:8px;padding:12px">
                        <div style="font-size:12px;color:#a78bfa;margin-bottom:4px">🎯 {verdict.get('type_a', '适合A的玩家')}</div>
                        <div style="color:#ccc;font-size:14px">{verdict.get('recommend_a', '')}</div>
                    </div>
                    <div style="background:rgba(34,211,238,0.06);border-radius:8px;padding:12px">
                        <div style="font-size:12px;color:#22d3ee;margin-bottom:4px">🎯 {verdict.get('type_b', '适合B的玩家')}</div>
                        <div style="color:#ccc;font-size:14px">{verdict.get('recommend_b', '')}</div>
                    </div>
                </div>
                <div style="display:flex;gap:12px;margin-top:12px">
                    <div style="flex:1;background:rgba(74,222,128,0.06);border-radius:8px;padding:10px 14px">
                        <span style="color:#4ade80;font-size:12px">💰 预算优先</span>
                        <span style="color:#ccc;font-size:14px;margin-left:8px">{verdict.get('budget_pick', '')}</span>
                    </div>
                    <div style="flex:1;background:rgba(167,139,250,0.06);border-radius:8px;padding:10px 14px">
                        <span style="color:#a78bfa;font-size:12px">⭐ 品质优先</span>
                        <span style="color:#ccc;font-size:14px;margin-left:8px">{verdict.get('quality_pick', '')}</span>
                    </div>
                </div>
            </div>"""

        # 对比表格
        price_comp = comparison.get("price_comparison", {})
        player_comp = comparison.get("player_comparison", {})
        rating_comp = comparison.get("rating_comparison", {})

        comparison_table = f"""
        <div style="overflow-x:auto;margin:20px 0">
        <table style="width:100%;border-collapse:collapse;background:rgba(26,26,46,0.6);border-radius:12px;overflow:hidden">
        <tr style="background:rgba(167,139,250,0.1)">
            <th style="padding:14px;text-align:left;color:#aaa">维度</th>
            <th style="padding:14px;text-align:center;color:#a78bfa">{ga.get('name', '游戏A')}</th>
            <th style="padding:14px;text-align:center;color:#22d3ee">{gb.get('name', '游戏B')}</th>
            <th style="padding:14px;text-align:center;color:#fbbf24">优势方</th>
        </tr>
        <tr style="border-bottom:1px solid #2a2a4a">
            <td style="padding:12px 14px">💰 价格</td>
            <td style="padding:12px 14px;text-align:center;{'color:#4ade80' if price_comp.get('cheaper')=='A' else ''}">{price_comp.get('price_a', '')}</td>
            <td style="padding:12px 14px;text-align:center;{'color:#4ade80' if price_comp.get('cheaper')=='B' else ''}">{price_comp.get('price_b', '')}</td>
            <td style="padding:12px 14px;text-align:center;font-weight:bold">{price_comp.get('cheaper', '')}</td>
        </tr>
        <tr style="border-bottom:1px solid #2a2a4a">
            <td style="padding:12px 14px">⭐ 好评率</td>
            <td style="padding:12px 14px;text-align:center">{rating_comp.get('rate_a', 0)}%</td>
            <td style="padding:12px 14px;text-align:center">{rating_comp.get('rate_b', 0)}%</td>
            <td style="padding:12px 14px;text-align:center;font-weight:bold">{rating_comp.get('winner', '')}</td>
        </tr>
        <tr style="border-bottom:1px solid #2a2a4a">
            <td style="padding:12px 14px">👥 在线人数</td>
            <td style="padding:12px 14px;text-align:center">{player_comp.get('players_a', 0):,}</td>
            <td style="padding:12px 14px;text-align:center">{player_comp.get('players_b', 0):,}</td>
            <td style="padding:12px 14px;text-align:center;font-weight:bold">{player_comp.get('winner', '')}</td>
        </tr>
        </table>
        </div>"""

        _ed = {}  # empty dict for f-string default

        return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{ga.get('name','游戏A')} vs {gb.get('name','游戏B')} - SteamSense 对比</title>
<style>{Visualizer.BASE_CSS}</style>
{plotly_cdn}
</head>
<body>

<div class="vs-header">
    <div style="text-align:center">
        <img src="{ga.get('header_image', '')}" style="width:200px;height:94px;object-fit:cover;border-radius:8px;margin-bottom:8px" onerror="this.style.display='none'">
        <div class="game-name">{ga.get('name', '游戏A')}</div>
    </div>
    <span class="vs-badge">VS</span>
    <div style="text-align:center">
        <img src="{gb.get('header_image', '')}" style="width:200px;height:94px;object-fit:cover;border-radius:8px;margin-bottom:8px" onerror="this.style.display='none'">
        <div class="game-name">{gb.get('name', '游戏B')}</div>
    </div>
</div>

{verdict_html}

<h2>📋 关键指标对比</h2>
{comparison_table}

<h2 style="margin-top:24px">🎮 玩家评价对比</h2>
<div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:16px">
    <div style="background:rgba(26,26,46,0.6);border-radius:12px;padding:18px;border:1px solid rgba(74,222,128,0.15)">
        <h3 style="color:#4ade80;margin:0 0 14px 0;font-size:16px">👍 {ga.get('name', '游戏A')} 亮点</h3>
        {''.join(f'<div style="display:flex;justify-content:space-between;align-items:center;padding:9px 12px;margin:4px 0;background:rgba(74,222,128,{0.04+0.03*_i});border-radius:8px;border-left:3px solid rgba(74,222,128,{0.3+0.15*_i})"><span style="font-weight:600;color:#e0e0e0;font-size:14px">{p["aspect"]}</span><span style="color:#999;font-size:12px;max-width:55%">{verdict.get("praise_a_desc",_ed).get(p["aspect"],"")}</span></div>' for _i,p in enumerate(comparison.get('praises_a', [])[:5]))}
    </div>
    <div style="background:rgba(26,26,46,0.6);border-radius:12px;padding:18px;border:1px solid rgba(74,222,128,0.15)">
        <h3 style="color:#4ade80;margin:0 0 14px 0;font-size:16px">👍 {gb.get('name', '游戏B')} 亮点</h3>
        {''.join(f'<div style="display:flex;justify-content:space-between;align-items:center;padding:9px 12px;margin:4px 0;background:rgba(74,222,128,{0.04+0.03*_i});border-radius:8px;border-left:3px solid rgba(74,222,128,{0.3+0.15*_i})"><span style="font-weight:600;color:#e0e0e0;font-size:14px">{p["aspect"]}</span><span style="color:#999;font-size:12px;max-width:55%">{verdict.get("praise_b_desc",_ed).get(p["aspect"],"")}</span></div>' for _i,p in enumerate(comparison.get('praises_b', [])[:5]))}
    </div>
</div>
<div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">
    <div style="background:rgba(26,26,46,0.6);border-radius:12px;padding:18px;border:1px solid rgba(248,113,113,0.15)">
        <h3 style="color:#f87171;margin:0 0 14px 0;font-size:16px">👎 {ga.get('name', '游戏A')} 短板</h3>
        {''.join(f'<div style="display:flex;justify-content:space-between;align-items:center;padding:9px 12px;margin:4px 0;background:rgba(248,113,113,{0.04+0.03*_i});border-radius:8px;border-left:3px solid rgba(248,113,113,{0.3+0.15*_i})"><span style="font-weight:600;color:#e0e0e0;font-size:14px">{c["aspect"]}</span><span style="color:#999;font-size:12px;max-width:55%">{verdict.get("complaint_a_desc",_ed).get(c["aspect"],"")}</span></div>' for _i,c in enumerate(comparison.get('complaints_a', [])[:5]))}
    </div>
    <div style="background:rgba(26,26,46,0.6);border-radius:12px;padding:18px;border:1px solid rgba(248,113,113,0.15)">
        <h3 style="color:#f87171;margin:0 0 14px 0;font-size:16px">👎 {gb.get('name', '游戏B')} 短板</h3>
        {''.join(f'<div style="display:flex;justify-content:space-between;align-items:center;padding:9px 12px;margin:4px 0;background:rgba(248,113,113,{0.04+0.03*_i});border-radius:8px;border-left:3px solid rgba(248,113,113,{0.3+0.15*_i})"><span style="font-weight:600;color:#e0e0e0;font-size:14px">{c["aspect"]}</span><span style="color:#999;font-size:12px;max-width:55%">{verdict.get("complaint_b_desc",_ed).get(c["aspect"],"")}</span></div>' for _i,c in enumerate(comparison.get('complaints_b', [])[:5]))}
    </div>
</div>

<footer>🚀 SteamSense · 数据来源 Steam 公开 API · 生成时间 {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M')}</footer>

</body>
</html>"""
