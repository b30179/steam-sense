# -*- coding: utf-8 -*-
"""
SteamSense 主应用入口
支持两种运行模式：
  - Flask 模式 (默认): python app.py → Flask API + 前端 HTML
  - Streamlit 模式: streamlit run app.py
"""

import sys
import os

# 确保项目根目录在 sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.config import Config
from src.steam_api import SteamAPI
from src.extractor import ReviewExtractor
from src.recommender import GameRecommender
from src.compare import GameComparator
from src.visualizer import Visualizer
from src.browser_api import SteamBrowserAPI
from src.reco import generate_recommendation


# =====================================================================
# 全局初始化
# =====================================================================

cfg = Config()
steam_api = SteamAPI(
    timeout=cfg.request_timeout,
    steam_cookie=cfg.steam_cookie,
    steam_session_id=cfg.steam_session_id,
    steam_birthtime=cfg.steam_birthtime,
)
browser_api = SteamBrowserAPI()
extractor = ReviewExtractor(cfg)
recommender = GameRecommender(cfg)
comparator = GameComparator(cfg)
visualizer = Visualizer()

print(f"[SteamSense] LLM: {cfg.llm_model} | API: {cfg.llm_base_url}")
print(f"[SteamSense] LLM 已配置: {cfg.is_llm_configured()}")


# =====================================================================
# Flask 模式
# =====================================================================

def create_flask_app():
    """创建 Flask 应用（含 API 路由 + 前端静态文件服务）"""
    from flask import Flask, request, jsonify, send_from_directory, render_template_string

    app = Flask(__name__, static_folder="frontend", static_url_path="/static")

    # ------------------------------------------------------------------
    # API: 搜索游戏
    # ------------------------------------------------------------------
    @app.route("/api/search")
    def api_search():
        q = request.args.get("q", "")
        if not q:
            return jsonify({"error": "缺少 q 参数"}), 400
        results = steam_api.search_games(q, limit=10)
        return jsonify(results)

    # ------------------------------------------------------------------
    # API: 游戏分析
    # ------------------------------------------------------------------
    @app.route("/api/analyze")
    def api_analyze():
        appid = request.args.get("appid", type=int)
        if not appid:
            return jsonify({"error": "缺少 appid 参数"}), 400

        # 获取所有数据
        detail = steam_api.get_game_detail(appid)
        if not detail:
            return jsonify({"error": f"无法获取游戏 {appid} 的信息"}), 404

        players = steam_api.get_player_count(appid)
        summary = steam_api.get_review_summary(appid)

        # 只拉少量评论用于快速分析
        reviews_pos = steam_api.get_reviews(appid, review_type="positive", count=30)
        reviews_neg = steam_api.get_reviews(appid, review_type="negative", count=20)
        reviews_all = reviews_pos + reviews_neg

        extraction = extractor.extract_reviews(reviews_all)

        return jsonify({
            "detail": detail,
            "player_count": players,
            "review_summary": summary,
            "extraction": extraction,
            "reviews": reviews_all[:10],  # 前端只需要前 10 条
            "review_count": len(reviews_all),
        })

    # ------------------------------------------------------------------
    # API: 生成 HTML 报告
    # ------------------------------------------------------------------
    @app.route("/api/report")
    def api_report():
        appid = request.args.get("appid", type=int)
        if not appid:
            return jsonify({"error": "缺少 appid 参数"}), 400

        detail = steam_api.get_game_detail(appid)
        if not detail:
            return jsonify({"error": f"无法获取游戏 {appid} 的信息"}), 404

        players = steam_api.get_player_count(appid)

        # 评论拉取 — 优先走浏览器（真实登录态），失败则降级
        reviews_all = []
        try:
            reviews_all = browser_api.get_reviews(appid, count=50)
        except Exception as e:
            print(f"[BrowserAPI] 评论抓取失败: {e}")

        if not reviews_all:
            # 浏览器也失败 → 尝试 API（大概率 403）
            reviews_all = steam_api.get_reviews(appid, language="schinese", count=50)

        if reviews_all:
            extraction = extractor.extract_reviews(reviews_all)
        else:
            # 没有任何评论数据 → 展示评价总数 + 限制说明
            total = detail.get("recommendation_count", 0)
            extraction = {
                "praises": [
                    {"aspect": "Steam 评价", "quote": f"共计 {total:,} 条玩家评价", "count": total}
                ] if total > 0 else [],
                "complaints": [
                    {"aspect": "提示", "quote": "关闭 Edge 后重试可获取真实评论 & LLM 分析",
                     "count": 0, "severity": "偶发"}
                ],
                "sentiment": {"positive": 0, "negative": 0, "neutral": 0},
            }
            reviews_all = [
                {"text": f"关闭所有 Edge 窗口后刷新页面，即可获取真实评论和 LLM 分析。\n（评价总数: {total:,}）",
                 "voted_up": True, "timestamp": 0},
            ]

        # LLM 博主风推荐语
        recommendation = ""
        if detail:
            try:
                recommendation = generate_recommendation(cfg, detail, extraction)
            except Exception as e:
                print(f"[Reco] 推荐生成失败: {e}")

        # 同类游戏发现
        similar = []
        try:
            rec_result = recommender.recommend(
                f"类似{detail.get('name','')}的游戏", steam_api, top_n=8
            )
            similar = [
                {"appid": r["appid"], "name": r["name"],
                 "price": r.get("price",""), "header_image": r.get("header_image","")}
                for r in rec_result.get("recommendations", [])[:8]
                if r["appid"] != appid
            ]
        except Exception:
            pass

        html = visualizer.generate_analysis_report(
            detail, extraction, reviews_all,
            player_count=players,
            recommendation=recommendation,
            similar_games=similar or None,
        )
        return html

    # ------------------------------------------------------------------
    # API: AI 推荐
    # ------------------------------------------------------------------
    @app.route("/api/recommend", methods=["POST"])
    def api_recommend():
        data = request.get_json(silent=True) or {}
        description = data.get("description", "")
        if not description:
            return jsonify({"error": "缺少 description 参数"}), 400

        result = recommender.recommend(description, steam_api, top_n=6)
        return jsonify(result)

    # ------------------------------------------------------------------
    # API: 对比 PK
    # ------------------------------------------------------------------
    @app.route("/api/compare")
    def api_compare():
        appid1 = request.args.get("appid1", type=int)
        appid2 = request.args.get("appid2", type=int)
        if not appid1 or not appid2:
            return jsonify({"error": "缺少 appid1/appid2 参数"}), 400

        result = comparator.compare(appid1, appid2, steam_api, extractor, browser_api)
        return jsonify(result)

    # ------------------------------------------------------------------
    # API: 对比 HTML 报告
    # ------------------------------------------------------------------
    @app.route("/api/compare-report")
    def api_compare_report():
        appid1 = request.args.get("appid1", type=int)
        appid2 = request.args.get("appid2", type=int)
        if not appid1 or not appid2:
            return jsonify({"error": "缺少 appid1/appid2 参数"}), 400

        result = comparator.compare(appid1, appid2, steam_api, extractor, browser_api)
        if "error" in result:
            return jsonify(result), 400

        html = visualizer.generate_compare_report(result)
        return html

    # ------------------------------------------------------------------
    # API: 健康检查
    # ------------------------------------------------------------------
    @app.route("/api/health")
    def api_health():
        return jsonify({
            "status": "ok",
            "llm_configured": cfg.is_llm_configured(),
            "config": cfg.to_dict(),
        })

    # ------------------------------------------------------------------
    # 前端页面路由
    # ------------------------------------------------------------------
    @app.route("/")
    def index():
        """首页 — 优先使用 OD 生成的前端 HTML"""
        try:
            with open(os.path.join("frontend", "index.html"), "r", encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return render_template_string(FALLBACK_INDEX)

    @app.route("/analyze")
    @app.route("/recommend")
    @app.route("/compare")
    def spa_fallback():
        """SPA 回退：对任何前端路由返回 index.html"""
        try:
            with open(os.path.join("frontend", "index.html"), "r", encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return render_template_string(FALLBACK_INDEX)

    return app


# ------------------------------------------------------------------
# 降级首页（OD 前端不可用时使用）
# ------------------------------------------------------------------

FALLBACK_INDEX = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>SteamSense · 游戏智能雷达</title>
<style>
* { margin:0; padding:0; box-sizing:border-box; }
body {
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif;
    background: linear-gradient(135deg, #0f0f23 0%, #1a1a2e 50%, #16213e 100%);
    color: #e0e0e0; min-height: 100vh;
}
.container { max-width: 900px; margin: 0 auto; padding: 40px 20px; }
h1 {
    font-size: 42px; text-align: center; margin-bottom: 8px;
    background: linear-gradient(90deg, #a78bfa, #22d3ee);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    background-clip: text;
}
.subtitle { text-align: center; color: #666; margin-bottom: 40px; }
.tabs { display: flex; gap: 4px; margin-bottom: 24px; justify-content: center; }
.tab-btn {
    padding: 10px 24px; border: 1px solid #333; background: #1a1a2e;
    color: #aaa; border-radius: 8px 8px 0 0; cursor: pointer;
    font-size: 14px; transition: all 0.2s;
}
.tab-btn:hover { border-color: #a78bfa; color: #a78bfa; }
.tab-btn.active { background: #a78bfa; color: #000; border-color: #a78bfa; font-weight: bold; }
.card {
    background: rgba(26,26,46,0.8); border: 1px solid #2a2a4a;
    border-radius: 12px; padding: 24px; margin-bottom: 16px;
}
input, textarea {
    width: 100%; padding: 12px 16px; background: #0f0f23;
    border: 1px solid #333; border-radius: 8px; color: #e0e0e0;
    font-size: 16px; margin-bottom: 12px;
}
input:focus, textarea:focus { outline: none; border-color: #a78bfa; }
button {
    padding: 12px 32px; background: linear-gradient(135deg, #a78bfa, #7c3aed);
    color: #fff; border: none; border-radius: 8px; font-size: 16px; cursor: pointer;
    font-weight: bold; transition: opacity 0.2s;
}
button:hover { opacity: 0.9; }
.result { margin-top: 20px; }
.panel { display: none; }
.panel.active { display: block; }
.game-item {
    padding: 8px 12px; background: rgba(167,139,250,0.05); border-radius: 6px;
    margin: 4px 0; cursor: pointer; transition: background 0.2s;
}
.game-item:hover { background: rgba(167,139,250,0.15); }
.info-row { display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid #1a1a2e; }
footer { text-align: center; color: #444; margin-top: 40px; font-size: 12px; }
</style>
</head>
<body>
<div class="container">
    <h1>🎮 SteamSense</h1>
    <p class="subtitle">游戏智能雷达 — Steam 数据分析 + AI 洞察</p>

    <div class="tabs">
        <button class="tab-btn active" onclick="switchTab('analyze')">🔍 单游戏分析</button>
        <button class="tab-btn" onclick="switchTab('recommend')">🤖 AI 推荐</button>
        <button class="tab-btn" onclick="switchTab('compare')">⚔️ 对比 PK</button>
    </div>

    <!-- Tab 1: 单游戏分析 -->
    <div id="panel-analyze" class="panel active">
        <div class="card">
            <input type="text" id="search-input" placeholder="输入游戏名称搜索..." onkeyup="debounceSearch()">
            <div id="search-results"></div>
        </div>
        <div id="analyze-result" class="result"></div>
    </div>

    <!-- Tab 2: AI 推荐 -->
    <div id="panel-recommend" class="panel">
        <div class="card">
            <textarea id="rec-input" rows="3" placeholder="描述你想玩的游戏：&#10;例如：我想找一个像黑神话的国产动作游戏，难度低，100以内，能联机"></textarea>
            <button onclick="doRecommend()">🚀 AI 推荐</button>
        </div>
        <div id="recommend-result" class="result"></div>
    </div>

    <!-- Tab 3: 对比 PK -->
    <div id="panel-compare" class="panel">
        <div class="card">
            <div style="display:flex;gap:12px;align-items:center">
                <div style="flex:1">
                    <input type="text" id="compare-a-input" placeholder="游戏A 名称..." onkeyup="debounceSearchA()">
                    <div id="search-results-a"></div>
                </div>
                <span style="font-size:24px;color:#a78bfa">VS</span>
                <div style="flex:1">
                    <input type="text" id="compare-b-input" placeholder="游戏B 名称..." onkeyup="debounceSearchB()">
                    <div id="search-results-b"></div>
                </div>
            </div>
            <button onclick="doCompare()" style="margin-top:12px">⚔️ 开始对比</button>
        </div>
        <div id="compare-result" class="result"></div>
    </div>

    <footer>🚀 SteamSense · Steam 公开 API · 无 Key 调用</footer>
</div>

<script>
// Tab 切换
function switchTab(name) {
    document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.getElementById('panel-' + name).classList.add('active');
    event.target.classList.add('active');
}

// 搜索防抖
let searchTimer;
function debounceSearch() {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(searchGames, 300);
}
async function searchGames() {
    const q = document.getElementById('search-input').value;
    if (q.length < 2) { document.getElementById('search-results').innerHTML = ''; return; }
    try {
        const res = await fetch('/api/search?q=' + encodeURIComponent(q));
        const data = await res.json();
        document.getElementById('search-results').innerHTML = data.map(g =>
            `<div class="game-item" onclick="analyzeGame(${g.appid}, '${g.name.replace(/'/g, "\\'")}')">
                🎮 ${g.name} (AppID: ${g.appid})
            </div>`
        ).join('');
    } catch(e) { console.error(e); }
}

// 分析游戏
async function analyzeGame(appid, name) {
    document.getElementById('search-results').innerHTML = '';
    document.getElementById('search-input').value = name;
    document.getElementById('analyze-result').innerHTML = '<p style="color:#a78bfa">⏳ 正在分析中...</p>';
    try {
        const res = await fetch('/api/report?appid=' + appid);
        const html = await res.text();
        document.getElementById('analyze-result').innerHTML = html;
    } catch(e) {
        document.getElementById('analyze-result').innerHTML = '<p style="color:#f87171">分析失败: ' + e + '</p>';
    }
}

// 推荐
async function doRecommend() {
    const desc = document.getElementById('rec-input').value;
    if (!desc) return;
    document.getElementById('recommend-result').innerHTML = '<p style="color:#a78bfa">⏳ AI 正在为你推荐...</p>';
    try {
        const res = await fetch('/api/recommend', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({description: desc})
        });
        const data = await res.json();
        const prefs = data.preferences || {};
        document.getElementById('recommend-result').innerHTML = `
            <div class="card">
                <h3 style="color:#a78bfa">🎯 偏好解析</h3>
                <pre style="color:#aaa;white-space:pre-wrap">${JSON.stringify(prefs, null, 2)}</pre>
            </div>
            <h3 style="color:#a78bfa">📋 推荐结果</h3>
            ${(data.recommendations || []).map(r => `
                <div class="card">
                    <div style="display:flex;justify-content:space-between;align-items:center">
                        <strong style="font-size:18px;color:#a78bfa">${r.name}</strong>
                        <span style="color:#22d3ee">💰 ${r.price || '未知'}</span>
                    </div>
                    <p style="color:#aaa;margin:8px 0">${r.reason || ''}</p>
                    <progress value="${r.score}" max="100" style="width:100%;accent-color:#a78bfa"></progress>
                    <span style="color:#888;font-size:12px">匹配度: ${r.score}/100</span>
                </div>
            `).join('')}
        `;
    } catch(e) {
        document.getElementById('recommend-result').innerHTML = '<p style="color:#f87171">推荐失败: ' + e + '</p>';
    }
}

// 对比搜索 (A)
let searchTimerA;
function debounceSearchA() { clearTimeout(searchTimerA); searchTimerA = setTimeout(searchGamesA, 300); }
async function searchGamesA() {
    const q = document.getElementById('compare-a-input').value;
    if (q.length < 2) { document.getElementById('search-results-a').innerHTML = ''; return; }
    const res = await fetch('/api/search?q=' + encodeURIComponent(q));
    const data = await res.json();
    document.getElementById('search-results-a').innerHTML = data.map(g =>
        `<div class="game-item" onclick="selectA(${g.appid}, '${g.name.replace(/'/g, "\\'")}')">${g.name}</div>`
    ).join('');
}

// 对比搜索 (B)
let searchTimerB;
function debounceSearchB() { clearTimeout(searchTimerB); searchTimerB = setTimeout(searchGamesB, 300); }
async function searchGamesB() {
    const q = document.getElementById('compare-b-input').value;
    if (q.length < 2) { document.getElementById('search-results-b').innerHTML = ''; return; }
    const res = await fetch('/api/search?q=' + encodeURIComponent(q));
    const data = await res.json();
    document.getElementById('search-results-b').innerHTML = data.map(g =>
        `<div class="game-item" onclick="selectB(${g.appid}, '${g.name.replace(/'/g, "\\'")}')">${g.name}</div>`
    ).join('');
}

let selectedA = null, selectedB = null;
function selectA(id, name) { selectedA = id; document.getElementById('compare-a-input').value = name; document.getElementById('search-results-a').innerHTML = ''; }
function selectB(id, name) { selectedB = id; document.getElementById('compare-b-input').value = name; document.getElementById('search-results-b').innerHTML = ''; }

async function doCompare() {
    if (!selectedA || !selectedB) { alert('请先选择两款游戏'); return; }
    document.getElementById('compare-result').innerHTML = '<p style="color:#a78bfa">⏳ 对比中...</p>';
    try {
        const res = await fetch('/api/compare-report?appid1=' + selectedA + '&appid2=' + selectedB);
        const html = await res.text();
        document.getElementById('compare-result').innerHTML = html;
    } catch(e) {
        document.getElementById('compare-result').innerHTML = '<p style="color:#f87171">对比失败: ' + e + '</p>';
    }
}
</script>
</body>
</html>"""


# =====================================================================
# Streamlit 模式
# =====================================================================

def run_streamlit():
    """Streamlit 界面（当 OD 前端不可用时的降级方案）"""
    import streamlit as st

    # 页面配置
    st.set_page_config(
        page_title="SteamSense · 游戏智能雷达",
        page_icon="🎮",
        layout="wide",
        initial_sidebar_state="collapsed",
    )

    # 自定义 CSS 暗黑主题
    st.markdown("""
    <style>
    .stApp { background: linear-gradient(135deg, #0f0f23 0%, #1a1a2e 50%, #16213e 100%); }
    .stTabs [data-baseweb="tab"] {
        background: transparent; color: #a78bfa; font-weight: bold;
    }
    .stTabs [aria-selected="true"] {
        background: rgba(167,139,250,0.15) !important;
    }
    h1, h2, h3 { color: #a78bfa !important; }
    .stProgress > div > div { background: linear-gradient(90deg, #a78bfa, #22d3ee); }
    </style>
    """, unsafe_allow_html=True)

    st.title("🎮 SteamSense · 游戏智能雷达")

    # 侧边栏状态
    with st.sidebar:
        st.markdown("### ⚙️ 系统状态")
        st.write(f"LLM: {cfg.llm_model}")
        st.write(f"API: {'✅ 已配置' if cfg.is_llm_configured() else '⚠️ 未配置'}")

    tab1, tab2, tab3 = st.tabs(["🔍 单游戏分析", "🤖 AI 推荐", "⚔️ 对比 PK"])

    # ------------------------------------------------------------------
    # Tab 1: 单游戏分析
    # ------------------------------------------------------------------
    with tab1:
        query = st.text_input("搜索游戏名称", placeholder="例如：黑神话、永劫无间...", key="search")

        if query:
            results = steam_api.search_games(query, limit=10)
            if not results:
                st.warning("未找到游戏（Steam 商店 API 可能被墙）")
            else:
                game_names = {f"{r['name']} (AppID: {r['appid']})": r["appid"] for r in results}
                selected = st.selectbox("选择游戏", list(game_names.keys()))

                if st.button("🔍 分析!", type="primary"):
                    appid = game_names[selected]
                    with st.spinner("正在获取游戏数据..."):
                        detail = steam_api.get_game_detail(appid)
                        if not detail:
                            st.error("无法获取游戏详情（网络问题或 AppID 无效）")
                        else:
                            players = steam_api.get_player_count(appid)
                            reviews_all = steam_api.get_reviews(appid, language="schinese", count=50)
                            extraction = extractor.extract_reviews(reviews_all)

                            # 基本信息
                            col1, col2, col3, col4 = st.columns(4)
                            col1.metric("💰 国区价格", detail.get("price_current", "未知"))
                            col2.metric("👥 当前在线", f"{players:,}")
                            col3.metric("⭐ 好评率", f"{extraction['sentiment']['positive']}%")
                            col4.metric("📝 样本评论", len(reviews_all))

                            # 好评/差评维度
                            st.subheader("📈 评论维度分析")
                            c1, c2 = st.columns(2)
                            with c1:
                                st.markdown("#### 👍 亮点")
                                for p in extraction.get("praises", [])[:5]:
                                    st.write(f"- **{p['aspect']}**: {p['count']}次提及 — _{p.get('quote', '')}_")
                            with c2:
                                st.markdown("#### 👎 短板")
                                for c in extraction.get("complaints", [])[:5]:
                                    st.write(f"- **{c['aspect']}**: {c['count']}次 · `{c.get('severity', '')}`")

                            # HTML 报告导出
                            html = visualizer.generate_analysis_report(
                                detail, extraction, reviews_all, player_count=players
                            )
                            st.download_button(
                                "📥 导出 HTML 报告",
                                data=html,
                                file_name=f"{detail['name']}_SteamSense报告.html",
                                mime="text/html",
                            )

    # ------------------------------------------------------------------
    # Tab 2: AI 推荐
    # ------------------------------------------------------------------
    with tab2:
        description = st.text_area(
            "描述你想玩的游戏",
            placeholder="例如：我想找一个像黑神话的国产动作游戏，难度低，100以内，能联机",
            height=100,
        )

        if st.button("🚀 AI 推荐", type="primary") and description:
            with st.spinner("AI 正在分析你的偏好..."):
                result = recommender.recommend(description, steam_api, top_n=5)

            prefs = result.get("preferences", {})
            st.markdown("### 🎯 偏好解析")
            st.json(prefs)

            st.markdown("### 📋 推荐结果")
            for r in result.get("recommendations", []):
                with st.container():
                    c1, c2 = st.columns([4, 1])
                    c1.markdown(f"#### {r['name']}")
                    c2.metric("匹配度", f"{r.get('score', 0)}")
                    st.caption(f"💰 {r.get('price', '未知')}")
                    st.write(r.get("reason", "无理由"))
                    st.progress(r.get("score", 0) / 100)
                    st.divider()

    # ------------------------------------------------------------------
    # Tab 3: 对比 PK
    # ------------------------------------------------------------------
    with tab3:
        c1, c2 = st.columns(2)

        with c1:
            st.markdown("### 🅰️ 游戏 A")
            qa = st.text_input("搜索", key="qa", placeholder="搜索游戏A...")
            selected_a = None
            if qa:
                ra = steam_api.search_games(qa, limit=5)
                if ra:
                    names_a = {f"{r['name']} (ID:{r['appid']})": r["appid"] for r in ra}
                    sel = st.selectbox("选择游戏A", list(names_a.keys()), key="sa")
                    selected_a = names_a.get(sel)

        with c2:
            st.markdown("### 🅱️ 游戏 B")
            qb = st.text_input("搜索", key="qb", placeholder="搜索游戏B...")
            selected_b = None
            if qb:
                rb = steam_api.search_games(qb, limit=5)
                if rb:
                    names_b = {f"{r['name']} (ID:{r['appid']})": r["appid"] for r in rb}
                    sel = st.selectbox("选择游戏B", list(names_b.keys()), key="sb")
                    selected_b = names_b.get(sel)

        if selected_a and selected_b and st.button("⚔️ 开始对比", type="primary"):
            with st.spinner("正在对比分析..."):
                result = comparator.compare(selected_a, selected_b, steam_api, extractor)

            if "error" in result:
                st.error(result["error"])
            else:
                # 对比表
                vs_col1, vs_col2, vs_col3 = st.columns(3)
                vs_col1.metric("💰 价格A", result["game_a"]["price"])
                vs_col2.metric("⚖️ 便宜方", result["price_comparison"]["cheaper"])
                vs_col3.metric("💰 价格B", result["game_b"]["price"])

                vs_col1.metric("⭐ 好评率A", f"{result['game_a']['rating']}%")
                vs_col2.metric("📊 差距", f"{result['rating_comparison']['diff']}%")
                vs_col3.metric("⭐ 好评率B", f"{result['game_b']['rating']}%")

                # LLM 结论
                verdict = result.get("llm_verdict", {})
                if verdict:
                    st.markdown(f"### 🏆 AI 综合评语: {verdict.get('verdict', 'N/A')}")
                    st.write(verdict.get("summary", ""))
                    if verdict.get("suggestion"):
                        st.info(f"💡 {verdict['suggestion']}")

                # HTML 报告导出
                html = visualizer.generate_compare_report(result)
                st.download_button(
                    "📥 导出对比报告",
                    data=html,
                    file_name=f"{result['game_a']['name']}_vs_{result['game_b']['name']}.html",
                    mime="text/html",
                )


# =====================================================================
# 入口
# =====================================================================

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="SteamSense 游戏智能雷达")
    parser.add_argument("--mode", choices=["flask", "streamlit"], default="flask",
                        help="运行模式 (默认: flask)")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址")
    parser.add_argument("--port", type=int, default=8501, help="监听端口")
    parser.add_argument("--debug", action="store_true", help="调试模式")
    args = parser.parse_args()

    if args.mode == "streamlit":
        # Streamlit 模式: streamlit run app.py 时会自动调用 run_streamlit()
        run_streamlit()
    else:
        # Flask 模式
        app = create_flask_app()
        print(f"[SteamSense] Flask 启动: http://{args.host}:{args.port}")
        app.run(host=args.host, port=args.port, debug=args.debug)
