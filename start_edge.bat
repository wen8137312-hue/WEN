@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo 以调试模式启动 Edge（独立用户目录，需你手动登录学习通）
python main.py edge
pause
