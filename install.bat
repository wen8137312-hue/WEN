@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ============================================
echo   StudyMate 安装脚本
echo ============================================

where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 未找到 python，请先安装 Python 3.12+ 并勾选 Add to PATH
    pause
    exit /b 1
)

echo [1/2] 升级 pip ...
python -m pip install --upgrade pip

echo [2/2] 安装依赖 ...
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo [失败] 依赖安装失败，请检查网络。
    echo        国内可加镜像：python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
    pause
    exit /b 1
)

echo.
echo 安装完成。请运行 start.bat 启动。
pause
