# 🎮 SteamSense — 游戏智能雷达

Steam 游戏深度分析 + AI 推荐 + 对比 PK，基于真实玩家评论。

## 🚀 一键启动

**双击 `setup.bat`** — 自动安装依赖 → 引导配置 → 启动服务。

```bash
pip install -r requirements.txt
python app.py
# → http://127.0.0.1:8501
```

## ⚙️ 配置 (.env)

| 变量 | 说明 |
|------|------|
| LLM_API_KEY | DeepSeek API Key |
| LLM_MODEL | 默认 deepseek-chat |
| STEAM_COOKIE | 浏览器 F12 复制（填了可看真实评论） |

国内需代理（默认 127.0.0.1:7890）。

## 🎯 功能

| 功能 | 说明 |
|------|------|
| 🔍 单游戏分析 | 价格/在线/好评率 + LLM 博主推荐 |
| 🤖 AI 推荐 | 自然语言 → 搜索扩展 → 严格打分 |
| ⚔️ 对比 PK | 封面/指标/维度优势 + 分玩家推荐 |
