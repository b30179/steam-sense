@echo off
chcp 65001 >nul
title SteamSense 一键启动

echo.
echo ╔══════════════════════════════════════════╗
echo ║     🎮 SteamSense 游戏智能雷达         ║
echo ║       一键安装 & 启动脚本              ║
echo ╚══════════════════════════════════════════╝
echo.

:: 1. Check Python
echo [1/5] 检测 Python...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ 未找到 Python，请先安装 Python 3.11+
    echo    下载: https://www.python.org/downloads/
    pause
    exit /b 1
)
for /f "tokens=2" %%v in ('python --version 2^>^&1') do echo ✅ Python %%v

:: 2. Install dependencies
echo.
echo [2/5] 安装依赖...
pip install -r requirements.txt -q
if %errorlevel% neq 0 (
    echo ❌ 依赖安装失败，请检查网络连接
    pause
    exit /b 1
)
echo ✅ 依赖就绪

:: 3. Check/create .env
echo.
echo [3/5] 检查配置文件...
if not exist .env (
    echo ⚠️  未找到 .env，正在创建...
    echo.

    :: LLM Key
    set /p LLM_KEY="    DeepSeek API Key (https://platform.deepseek.com 获取): "
    if "%LLM_KEY%"=="" set LLM_KEY=sk-your-api-key-here
    echo LLM_API_KEY=%LLM_KEY%> .env

    :: LLM Model
    set /p LLM_MODEL="    LLM 模型名 [deepseek-chat]: "
    if "%LLM_MODEL%"=="" set LLM_MODEL=deepseek-chat
    echo LLM_BASE_URL=https://api.deepseek.com/v1>> .env
    echo LLM_MODEL=%LLM_MODEL%>> .env

    :: Steam Cookie
    echo.
    echo    📌 Steam 登录 Cookie（可选，填了能看真实评论）
    echo    获取: 浏览器登录 store.steampowered.com → F12 → Application
    echo    → Cookies → steamLoginSecure → 复制 Value
    set /p STEAM_COOKIE="    粘贴 steamLoginSecure 值 (回车跳过): "
    echo STEAM_COOKIE=%STEAM_COOKIE%>> .env

    :: Proxy
    echo.
    echo    📌 代理地址（国内访问 Steam 需要）
    set /p PROXY="    代理地址 [http://127.0.0.1:7890]: "
    if "%PROXY%"=="" set PROXY=http://127.0.0.1:7890

    echo ✅ .env 已创建
) else (
    echo ✅ .env 已存在
    set PROXY=http://127.0.0.1:7890
)

:: 4. Quick test
echo.
echo [4/5] 快速自检...
python -c "from src.config import Config; c=Config(); print('    LLM:', c.llm_model, '| 已配置:', c.is_llm_configured())" 2>nul
if %errorlevel% neq 0 (
    echo ⚠️  自检未通过，但可能不影响使用
) else (
    echo ✅ 自检通过
)

:: 5. Start
echo.
echo [5/5] 启动服务...
echo.
echo ╔══════════════════════════════════════════╗
echo ║  🚀 SteamSense 启动中...               ║
echo ║  浏览器打开: http://127.0.0.1:8501     ║
echo ║  按 Ctrl+C 停止                        ║
echo ╚══════════════════════════════════════════╝
echo.

python app.py --port 8501
pause
