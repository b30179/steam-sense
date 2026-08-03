# SteamSense 速查卡 (3分钟讲解用)

## 一句话定位
用AI帮Steam玩家分析游戏口碑、智能推荐、对比决策

## 三功能
| 功能 | 做什么 | 核心原理 |
|------|--------|----------|
| 单游戏分析 | 搜游戏→看口碑→AI推荐语 | LLM从30条评论提取亮点/短板维度 |
| AI推荐 | 自然语言→匹配游戏 | LLM扩展搜索词→Steam搜索→严格打分 |
| 对比PK | 两游戏横向对比 | AI分玩家推荐(剧情派/玩法派/预算/品质) |

## 技术亮点
1. **Cookie注入** — 绕过Steam对代理IP的403封禁
2. **LLM搜索扩展** — "热门FPS"自动搜CSGO、使命召唤、战地
3. **多层降级** — LLM/代理/Cookie任意失效都不崩
4. **DLC过滤** — 关键字+分类双重过滤假游戏

## 技术栈
Python · Flask · DeepSeek LLM · Steam API · HTML/CSS/JS

## 目录结构
```
src/config.py      配置管理
src/steam_api.py   Steam数据(双Session)
src/browser_api.py Cookie注入
src/extractor.py   LLM评论分析
src/recommender.py AI推荐引擎
src/compare.py     对比引擎
src/visualizer.py  HTML报告
src/reco.py        博主推荐语
app.py              Flask主入口
frontend/index.html 前端UI
tests/             35个单元测试
```
