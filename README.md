# SteamSense · 游戏智能雷达

输入自然语言偏好，查看游戏推荐、单款分析和两款对比。实时模式使用 Steam 数据，模型负责提取评论维度、整理偏好并解释推荐理由。

[看推荐结果](https://b30179.github.io/steam-sense/#recommend) · [看单款分析](https://b30179.github.io/steam-sense/#analyze) · [看两款对比](https://b30179.github.io/steam-sense/#compare) · [离线体验](#离线体验) · [界面展示](#界面展示) · [实时运行](#实时运行) · [实现与测试](#实现与测试)

[![SteamSense 离线演示，参考作品和候选分开](docs/showcase/offline-recommendation.png)](docs/showcase/offline-recommendation.png)

<sub>离线演示实拍。P5R 单列为参考基准，候选展示匹配理由。</sub>

## 从一句偏好到选游戏

以「找一款类似 P5R 的剧情 JRPG」为例。推荐页把 P5R 单列为参考作品，并分开展示「剧情 JRPG、回合制、日程管理」这组偏好和候选理由。

| 候选 | 怎么选 |
| --- | --- |
| **女神异闻录 3 Reload** | 想保留相近的回合制战斗、日程安排和同伴养成，可以先看这款。 |
| **暗喻幻想：ReFantazio** | 想保留回合制和日程规划，又想换成奇幻题材，可以看这款。 |

示例结果使用固定数据，匹配分数用于演示界面。 [打开推荐样例](https://b30179.github.io/steam-sense/#recommend) · [直接对比两款游戏](https://b30179.github.io/steam-sense/#compare)

## 离线体验

下载仓库 ZIP 或克隆源码，在浏览器中打开 `frontend/index.html`。选择「看推荐样例」「看单游戏分析」或「看双游戏对比」。这条路径使用固定示例数据，无须运行 Python、登录 Steam 或配置模型 Key。

1. **推荐问题。** 从「找一款类似 P5R 的剧情 JRPG」开始。界面将参考作品、偏好和候选理由分开显示。
2. **分析候选。** 展开一个示例，查看叙事、队伍养成与战斗节奏等维度。
3. **对比决策。** 比较两款候选适合什么样的玩家。示例分数仅用于演示界面。

[离线入口文件](frontend/index.html) · [演示数据](frontend/demo-data.js)

## 界面展示

| 单游戏分析 | 双游戏对比 |
| --- | --- |
| [![单游戏分析效果图](效果图/单游戏分析1.png)](效果图/单游戏分析1.png) | [![双游戏对比效果图](效果图/对比PK1.png)](效果图/对比PK1.png) |

[更多分析截图](效果图/单游戏分析2.png) · [更多对比截图](效果图/对比PK2.png) · [全部效果图](效果图/)

## 实时运行

准备 Python 3.11 和可访问的 Steam 网络。要生成模型分析与推荐理由，在本地 `.env` 中配置 `LLM_API_KEY`，按服务商填写 `LLM_BASE_URL` 和 `LLM_MODEL`。

```bash
python -m pip install -r requirements.txt
python app.py
```

浏览器打开 `http://127.0.0.1:8501`。Steam 可用数据受网络、区域和游戏影响。

## 实现与测试

| 问题 | 实现 |
| --- | --- |
| 怎么把一句游戏偏好变成候选？ | 提取玩法、题材与预算等信号，扩展为 Steam 搜索词，过滤 DLC 等候选，再打分解释。 |
| 怎么避免只展示总分？ | 单游戏报告整理评论维度，对比页并列展示两款游戏的优缺点和适合人群。 |
| 怎么快速展示项目？ | 同一个前端可以读取固定样例，也可以在 Flask 服务启动后读取实时 API。 |

```bash
python -m pytest -q
```

[技术架构](docs/ARCHITECTURE.md) · [实施计划](IMPLEMENTATION_PLAN.md) · [单元测试](tests/)
