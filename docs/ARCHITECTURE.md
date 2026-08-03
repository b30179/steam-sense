# SteamSense 架构与技术原理

## 技术栈

| 层级 | 技术 | 用途 |
|------|------|------|
| 语言 | Python 3.11+ | 全部后端逻辑 |
| Web框架 | Flask | API服务 + 前端托管 |
| AI/LLM | DeepSeek (OpenAI兼容) | 评论分析、推荐、文案生成 |
| 数据源 | Steam公开API | 搜索/详情/评论/在线 |
| 前端 | HTML5+CSS3+JS | 暗黑主题SPA |
| HTTP | requests+Cookie注入 | Steam API调用 |
| 代理 | Clash | 国内访问Steam |

## 系统架构

```
用户浏览器 → Flask app.py → 7个API端点
                ├── src/config.py      LLM配置
                ├── src/steam_api.py   Steam数据 (双Session: 代理/直连)
                ├── src/browser_api.py Cookie注入 (绕过403)
                ├── src/extractor.py   LLM评论分析 (30条→维度提取)
                ├── src/recommender.py 4阶段推荐流水线
                ├── src/compare.py     多维对比引擎
                ├── src/reco.py        博主推荐语
                └── src/visualizer.py  纯HTML报告
```

## 三功能数据流

### 1. 单游戏分析
```
搜索游戏 → 获取详情+在线+评论 → LLM提取亮点短板
    → LLM生成推荐语 → 同类游戏发现 → HTML报告
```

### 2. AI推荐 (4阶段)
```
用户描述 → LLM偏好提取 → LLM扩展搜索词(关联游戏名)
    → Steam搜索+DLC过滤 → LLM打分(0-100)+理由
    → 过滤低分 → Top6展示
```

### 3. 对比PK
```
两款游戏 → 并行获取数据 → LLM分维度对比
    → 分玩家推荐(剧情派/玩法派/预算/品质)
```

## 关键技术决策

| 决策 | 原因 |
|------|------|
| Cookie注入 | 代理IP被评论API 403，Cookie证明真实用户 |
| 双Session | store需代理(被墙), stats直连(更快) |
| LLM降级 | LLM不可用时voted_up粗分析 |
| 移除Plotly | 内联图表~3MB，改为纯HTML卡片 |
| 搜索扩展 | "热门FPS"→搜CSGO/使命召唤/战地 |
| DLC过滤 | 关键字+类别双重过滤 |
