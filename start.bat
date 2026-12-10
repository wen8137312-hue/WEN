@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ============================================
echo   StudyMate 启动
echo ============================================
echo 提示：首次使用需要先点“启动调试浏览器”，并在弹出的 Edge 里手动登录学习通。
echo.

start "" http://127.0.0.1:8760
python main.py web
pause
