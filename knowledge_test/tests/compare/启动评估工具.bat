@echo off
cd /d "%~dp0"
title 文档复杂度评估工具

echo =========================================================
echo 文档复杂度评估工具
echo =========================================================
echo.

REM 检查Python是否安装
python --version >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Python 未安装或未添加到系统PATH
    echo 请安装Python 3.8+ 并添加到系统PATH
    pause
    exit /b 1
)

REM 启动应用
echo 启动应用...
python start_evaluator.py

if %ERRORLEVEL% neq 0 (
    echo.
    echo [ERROR] 应用启动失败
    echo 尝试运行维护脚本修复问题...
    python maintenance.py
    echo.
    echo 如果问题仍然存在，请检查：
    echo 1. Python版本是否为3.8+
    echo 2. 是否安装了所有依赖: pip install -r requirements.txt
    echo 3. 检查.env文件配置
    pause
)