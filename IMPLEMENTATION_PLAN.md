# SteamSense 完整实施计划

你是我的 AI 开发助手，请按以下计划逐步实施本项目的全部代码。

---

## 一、背景

构建一个 Steam 游戏智能分析系统，功能包括：
1. 单游戏深度分析（价格/在线人数/好评率/评论情感提取）
2. AI 游戏推荐（自然语言描述→智能匹配游戏）
3. 两游戏对比PK（含短板/差评维度对比）

技术栈：Python + langextract + Steam API + LLM

---

## 二、实施流程（严格按顺序）

### Step 1: 初始化环境
```bash
cd D:\ZM\FDE\steam-sense
pip install -r requirements.txt
```

### Step 2: 实现后端核心（6个源文件）

按以下顺序逐个文件实现，每完成一个就写测试验证：

| 顺序 | 文件 | 功能 |
|:--:|------|------|
| 1 | `src/config.py` | 从 .env 加载 LLM API Key/Base URL/Model |
| 2 | `src/steam_api.py` | Steam API 封装（搜索/详情/评论/在线人数） |
| 3 | `src/extractor.py` | langextract 评论结构化提取引擎 |
| 4 | `src/recommender.py` | LLM 游戏推荐（意图理解→候选搜索→打分排序→生成理由） |
| 5 | `src/compare.py` | 两游戏对比（价格/好评率/好评维度/差评短板/LLM总结） |
| 6 | `src/visualizer.py` | HTML 报告生成（plotly图表+交互式评论高亮） |

每个文件的详细规格见 CLAUDE.md。

### Step 3: 后端自测完成后再做前端

⚠️ **不要边写后端边做前端！** 后端所有功能跑通、测试通过后，再进入 Step 4。

### Step 4: 前端 —— 用桌面版 Open Design 生成

⚠️ **先读 `OPEN_DESIGN_GUIDE.md` 获取 MCP 配置和集成步骤。**

#### 4a. 添加 MCP 配置

将 `OPEN_DESIGN_GUIDE.md` 中的 MCP 配置加入 Claude Code 的 MCP 配置文件，重启 Claude Code 使配置生效。

#### 4b. 创建 OD 项目并生成三个页面

用 MCP 工具 `open-design__create_project` 和 `open-design__start_run` 逐个生成：

**页面1：游戏分析页**
```
prompt: 设计游戏分析页面，暗黑主题+紫色青色霓虹。组件：搜索栏、游戏信息卡(名称/封面/类型/发行日)、价格面板(现价红色/原价划线/折扣)、实时在线人数、好评率进度条、好评/差评维度对比条形图、评论卡片(好评绿框/差评红框)、导出按钮。响应式。
```

**页面2：AI推荐页**
```
prompt: 设计AI游戏推荐页面，暗黑+发光效果。组件：大输入框带placeholder示例、发光提交按钮、加载脉冲动画、偏好标签(可编辑)、推荐卡片列表(封面/游戏名/匹配度环形图/价格/推荐理由)、卡片hover放大。
```

**页面3：对比PK页**
```
prompt: 设计游戏对比PK页面，暗黑主题VS布局。组件：左右搜索框+中间霓虹VS标志、价格对比表(便宜高亮绿)、好评率对比、雷达图占位区、差评短板对比(红色警告卡+严重程度)、底部AI综合评语(打字机动画)、移动端上下布局。
```

#### 4c. 拉取产物并集成

`open-design__get_artifact` 拉取生成的 HTML，保存到 `frontend/` 目录，分析 DOM 结构找出数据注入点，用 Flask 做后端 API 对接。

### Step 5: 整合 app.py

如果 OD 生成的是纯 HTML 前端：
- 用 Flask 做后端 API（`/api/search`, `/api/analyze`, `/api/recommend`, `/api/compare`）
- 前端 HTML 通过 fetch 调用后端 API

如果 OD 前端不可用（daemon 起不来）：
- Fallback 到 Streamlit：用 `src/ui.py` 分离界面代码，`app.py` 做入口
- 三个 Tab：单游戏分析、AI推荐、对比PK

---

## 三、关键约束

1. **价格始终显示人民币 ¥**（Steam API 用 `cc=cn`）
2. **Steam API 不需要任何 Key**
3. **LLM 调用要有重试机制**（3次，指数退避）
4. **所有文件加 `# -*- coding: utf-8 -*-`**
5. **不要用 Docker**
6. **后端优先，前端在后**

---

## 四、完成后输出

1. 列出所有创建的文件及其行数
2. 运行 `pytest tests/ -v` 的结果
3. 启动说明（如何运行 app.py）
