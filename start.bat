@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title StudyMate

echo ============================================================
echo   StudyMate - start
echo ============================================================

if exist ".venv\Scripts\python.exe" (
    set PY=.venv\Scripts\python.exe
    echo [ OK ] using venv .venv
) else (
    set PY=python
    echo [WARN] .venv not found, using system Python. Run install.bat first.
)

"%PY%" -c "import fastapi, uvicorn, playwright" 2>nul
if errorlevel 1 (
    echo [FAIL] dependencies missing. Please run install.bat first.
    pause
    exit /b 1
)

"%PY%" -c "import socket,sys; s=socket.socket(); s.settimeout(1); sys.exit(0 if s.connect_ex(('127.0.0.1',8760))==0 else 1)" 2>nul
if not errorlevel 1 (
    echo [WARN] port 8760 is already in use - StudyMate may already be running.
    echo        Opening panel: http://127.0.0.1:8760
    start "" http://127.0.0.1:8760
    pause
    exit /b 0
)

echo [ OK ] dependencies ok
echo [....] starting panel at http://127.0.0.1:8760
echo        Browser will open automatically. Close this window or run stop.bat to stop.
echo.

"%PY%" main.py web
pause
