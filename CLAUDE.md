# Claude Code 实施指令 · SteamSense 游戏智能雷达

---

## 项目概述

构建一个 Steam 游戏智能分析系统，集成：
- Steam 公开 API（游戏数据、价格、评论、在线人数）
- langextract（Google 的结构化提取库）
- LLM（用于评论分析、游戏推荐、对比总结）

## 项目位置

```
D:\ZM\FDE\steam-sense\
```

已有文件：`README.md`、`requirements.txt`（streamlit, requests, langextract, openai, plotly, wordcloud, jieba）

---

## ⚠️ 重要规则

1. 先跑 `pip install -r requirements.txt` 确保依赖齐全
2. 每一步完成后写测试验证
3. 不要用 Docker
4. 所有 Python 文件加 `# -*- coding: utf-8 -*-` 和中文注释
5. 配置通过 `.env` 文件 + `python-dotenv` 加载：
   ```
   LLM_API_KEY=xxx
   LLM_BASE_URL=https://api.deepseek.com/v1
   LLM_MODEL=deepseek-chat
   ```
6. 保证 `app.py` 可以直接 `streamlit run` 启动

---

## 技术知识库（已调研，直接使用）

### Steam API（全部免费、公开、无需 Key）

```python
# 1. 搜索游戏
GET https://store.steampowered.com/api/storesearch/?term={关键词}&l=schinese
# 返回: items[].id (appid), items[].name

# 2. 游戏详情 + 中国区价格
GET https://store.steampowered.com/api/appdetails?appids={appid}&cc=cn&l=schinese
# 返回: data.name, data.short_description, data.genres, data.categories,
#       data.price_overview.final_formatted (如 "¥ 268.00"),
#       data.price_overview.initial_formatted, data.price_overview.discount_percent,
#       data.recommendations.total, data.release_date.date

# 3. 当前在线人数
GET https://api.steampowered.com/ISteamUserStats/GetNumberOfCurrentPlayers/v1/?appid={appid}
# 返回: response.player_count (整数)

# 4. 玩家评论
GET https://store.steampowered.com/appreviews/{appid}?json=1&language=schinese&num_per_page=100&cursor=*
# 参数: language=schinese(简体中文)/english/all
#       review_type=positive/negative/all  
#       num_per_page=20~100
#       cursor=* (首页) 或上一次返回的 cursor
# 返回: reviews[].review (评论文本), reviews[].voted_up (是否好评),
#       reviews[].timestamp_created, query_summary.total_reviews/positive/negative
```

### langextract 用法

```python
import langextract as lx
from langextract import GeminiConfig

# 配置（支持 deepseek/kimi/openai 等 OpenAI 兼容接口）
config = lx.GeminiConfig(
    api_key="xxx",
    model="gemini-2.0-flash-lite"  # 或用 openai 模式
)
# 如果要用 OpenAI 兼容接口，看 langextract 是否支持 OpenAI 配置

# 定义提取任务
prompt = "Extract game reviews: classify as praise/complaint, identify aspect (gameplay/visuals/story/performance/price), extract exact quote from review"

examples = [lx.data.ExampleData(text=..., extractions=[lx.data.Extraction(...)])]

extractor = lx.Extractor(config)
result = extractor.extract(text=reviews_text, prompt=prompt, examples=examples)
result.to_html("report.html")  # 交互式 HTML
```

---

## Phase 1: 核心后端

### 文件 1: `src/config.py`

```python
# 配置管理：从 .env 加载 LLM 配置
# 类: Config
# - llm_api_key, llm_base_url, llm_model
# - 从环境变量读取，有合理的默认值
```

### 文件 2: `src/steam_api.py`

```python
# Steam API 封装类
class SteamAPI:
    def search_games(query: str, limit: int = 10) -> list[dict]
        # 搜索游戏，返回 [{appid, name, 小图url}]
    
    def get_game_detail(appid: int) -> dict
        # 获取详情，返回 {name, description, genres, price_current, 
        #   price_original, discount, release_date, recommendation_count}
        # 价格单位：人民币（因为 cc=cn）
        # 如果是免费游戏，price_current = "免费"
    
    def get_player_count(appid: int) -> int
        # 当前在线人数
    
    def get_reviews(appid: int, language: str = "schinese", 
                    review_type: str = "all", count: int = 100) -> list[dict]
        # 拉取评论，返回 [{text, voted_up(bool), timestamp}]
        # 自动处理分页（cursor 翻页），直到拉够 count 条
```

### 文件 3: `src/extractor.py`

```python
# langextract 封装
class ReviewExtractor:
    def __init__(self, config: Config):
        # 初始化 langextract，配置 LLM
        # 注意：langextract 默认用 Gemini，但你的 API 可能是 OpenAI 兼容的
        # 需要研究 langextract 如何配置 OpenAI 兼容 endpoint
        # 如果 langextract 不支持，fallback: 直接用 openai SDK 做结构化提取
    
    def extract_reviews(reviews: list[dict]) -> dict
        # 输入: 原始评论列表
        # 输出: {
        #   "praises": [{"aspect": "画面", "quote": "原文", "count": 出现次数}],
        #   "complaints": [{"aspect": "优化", "quote": "原文", "count": 出现次数, "severity": "高频/偶发"}],
        #   "sentiment": {"positive": 百分比, "negative": 百分比, "neutral": 百分比}
        # }
        # 实现：把评论拼成文本 → langextract 批量提取 → 统计汇总
    
    def generate_html_report(game_detail: dict, extraction: dict, reviews: list[dict]) -> str
        # 生成交互式 HTML 报告
        # 包含：游戏基本信息、价格、在线人数、好评率、好评/差评维度分布
        # 关键词云、典型评论高亮
```

### 文件 4: `src/recommender.py`

```python
class GameRecommender:
    def recommend(user_description: str, steam_api: SteamAPI, llm_client) -> dict
        # 输入: "我想找一个像黑神话的国产动作游戏，难度低，100以内，能联机"
        # 
        # Step 1: LLM 提取用户偏好 → {genre, mechanics, max_price, multiplayer, style, reference_games}
        # Step 2: 用 reference_games 在 Steam 搜相关游戏，拉取一批候选
        # Step 3: LLM 对每个候选打分（0-100），按匹配度排序
        # Step 4: LLM 为每款推荐生成推荐理由
        #
        # 返回: {
        #   "preferences": {提取的用户偏好},
        #   "recommendations": [
        #     {"appid": xxx, "name": "永劫无间", "score": 92, "reason": "免费武侠吃鸡...", "price": "免费"},
        #   ]
        # }
```

### 文件 5: `src/compare.py`

```python
class GameComparator:
    def compare(appid1: int, appid2: int, steam_api: SteamAPI, extractor: ReviewExtractor, llm_client) -> dict
        # 两游戏对比
        # 
        # 对比维度:
        # 1. 价格（官方价 + 哪个更便宜）
        # 2. 在线人数
        # 3. 好评率
        # 4. 玩家夸什么（praise top5）
        # 5. 玩家骂什么（complaint top5 + 严重程度 + 是否通病）
        # 6. LLM 生成对比总结 + "选谁"建议
        #
        # 返回结构化对比数据 + HTML 报告
```

### 文件 6: `app.py` (Streamlit 入口)

```
三个 Tab 布局:
┌──────────────────────────────────────────┐
│  🎮 SteamSense 游戏智能雷达               │
│  [单游戏分析] [AI推荐] [对比PK] [关于]     │
├──────────────────────────────────────────┤
│                                          │
│  Tab 1: 单游戏分析                        │
│    [搜索游戏名...] → 选游戏 → [分析!]      │
│    展示：价格/在线/好评率 + 评论分析图表     │
│    [导出 HTML 报告]                       │
│                                          │
│  Tab 2: AI 推荐                           │
│    [描述你想玩的游戏...] → [推荐!]          │
│    展示：偏好提取 + 推荐列表 + 理由         │
│                                          │
│  Tab 3: 对比 PK                           │
│    [游戏A] vs [游戏B] → [对比!]            │
│    展示：六维对比表 + 短板警告 + 建议        │
│                                          │
└──────────────────────────────────────────┘
```

---

## 实施顺序

按文件顺序执行，每完成一个文件就跑测试验证：

1. `src/config.py`
2. `src/steam_api.py` → 写 `tests/test_steam_api.py`
3. `src/extractor.py` → 写 `tests/test_extractor.py`
4. `src/recommender.py`
5. `src/compare.py`
6. `app.py`

---

## 注意事项

1. **langextract 可能只支持 Gemini**：如果发现不支持 OpenAI 兼容接口，不要慌！改用 openai SDK 直接做结构化提取（用 function calling 或 structured output），效果一样。

2. **HTML 报告用 plotly**：生成自包含的 HTML，可以嵌入图表

3. **Steam API 不需要任何 Key**，放心调用

4. **LLM 调用要有重试机制**：网络问题/限流时自动重试 3 次

5. **价格始终显示人民币 ¥**

6. **评论分析要同时拉取好评和差评**：分别分析，对比展示
