@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
title Reading Download Diagnostic

where py >nul 2>&1
if %errorlevel%==0 ( set "PYEXE=py" ) else ( set "PYEXE=python" )

%PYEXE% -c "import importlib.util as u,sys; m=['playwright','requests','fitz','dotenv']; sys.exit(0 if all(u.find_spec(x) for x in m) else 1)" 2>nul
if not %errorlevel%==0 (
    echo Installing required components, please wait...
    %PYEXE% -m pip install -r requirements.txt
    %PYEXE% -m playwright install chromium
)

%PYEXE% diagnose_readings.py
