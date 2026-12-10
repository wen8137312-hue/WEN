@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"
title StudyMate - Install

echo ============================================================
echo   StudyMate installer
echo   check Python - create venv - install deps - self test
echo ============================================================
echo.

rem ---- 0. reuse existing venv if it works ----
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import sys" >nul 2>nul
    if not errorlevel 1 (
        echo [ OK ] using existing venv .venv
        goto :deps
    )
)

rem ---- 1. detect a REAL python (skip Microsoft Store stub alias) ----
set PYCMD=
py -3 -c "import sys" >nul 2>nul
if not errorlevel 1 set PYCMD=py -3

if not defined PYCMD (
    python -c "import sys" >nul 2>nul
    if not errorlevel 1 set PYCMD=python
)

if not defined PYCMD (
    python3 -c "import sys" >nul 2>nul
    if not errorlevel 1 set PYCMD=python3
)

if not defined PYCMD (
    echo [FAIL] no usable Python found.
    echo.
    echo   The "python" command on this machine points to the Microsoft Store
    echo   stub, which does nothing. Please install Python 3.10+ properly:
    echo.
    echo     1^) download from https://www.python.org/downloads/windows/
    echo     2^) during install CHECK "Add python.exe to PATH"
    echo     3^) or disable the Store alias: Settings -^> Apps -^> Advanced app settings
    echo        -^> App execution aliases -^> turn off python.exe / python3.exe
    echo.
    pause
    exit /b 1
)

for /f "delims=" %%v in ('%PYCMD% -c "import sys;print(sys.version.split()[0])"') do set PYVER=%%v
echo [ OK ] Python %PYVER%   (command: %PYCMD%)

echo [....] creating venv .venv ...
%PYCMD% -m venv .venv
if errorlevel 1 (
    echo [FAIL] failed to create venv. Python installation may be incomplete.
    pause
    exit /b 1
)
echo [ OK ] venv created

:deps
set PY=.venv\Scripts\python.exe
"%PY%" -c "import sys;print('[ OK ] venv Python ' + sys.version.split()[0])"

echo [....] installing dependencies (1-3 minutes on first run) ...
"%PY%" -m pip install --upgrade pip -q
"%PY%" -m pip install -r requirements.txt -q
if errorlevel 1 (
    echo.
    echo [FAIL] dependency installation failed. Try a mirror:
    echo        .venv\Scripts\python.exe -m pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/
    pause
    exit /b 1
)
echo [ OK ] dependencies installed

rem This project connects to your local Edge via CDP, so no Chromium download is needed.
"%PY%" -c "import playwright" 2>nul
if errorlevel 1 (
    echo [WARN] playwright import failed. Try: .venv\Scripts\python.exe -m pip install playwright
) else (
    echo [ OK ] playwright ready (uses local Edge, no browser download)
)

echo.
echo ------------------------------------------------------------
echo   environment self check
echo ------------------------------------------------------------
"%PY%" scripts\setup_check.py --fix-db

echo.
echo ============================================================
echo   install finished
echo ------------------------------------------------------------
echo   next steps:
echo     1) double click start.bat  (panel opens automatically)
echo     2) click "launch debug browser" and log in to Chaoxing manually
echo     3) for AI analysis: copy .env.example to .env and set DEEPSEEK_API_KEY
echo ============================================================
pause
