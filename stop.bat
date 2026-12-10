@echo off
chcp 65001 >nul
cd /d "%~dp0"
title StudyMate - Stop

echo ============================================================
echo   StudyMate - stop services
echo ============================================================
echo.

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\stop_services.ps1"
set RC=%ERRORLEVEL%

echo.
echo Note: this script does NOT close your Edge browser.
echo       Close the debug Edge window manually if needed.
echo ============================================================
if not "%RC%"=="0" echo [WARN] stop finished with errors, see messages above.
pause
