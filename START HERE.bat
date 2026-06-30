@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
title Canvas Auto-Noter

echo ============================================
echo        CANVAS AUTO-NOTER
echo ============================================
echo.

where py >nul 2>&1
if %errorlevel%==0 ( set "PYEXE=py" ) else ( set "PYEXE=python" )

%PYEXE% -c "import importlib.util as u,sys; m=['playwright','faster_whisper','yt_dlp','fitz','markdownify','rich','click','requests','bs4','dotenv','browser_cookie3']; sys.exit(0 if all(u.find_spec(x) for x in m) else 1)" 2>nul
if not %errorlevel%==0 (
    echo First-time setup - installing required components.
    echo This can take a few minutes. Please wait...
    echo.
    %PYEXE% -m pip install -r requirements.txt
    %PYEXE% -m playwright install chromium
    echo.
    echo Setup complete.
    echo.
)

if not exist ".env" (
    (
        echo CANVAS_URL=https://canvas.auckland.ac.nz
        echo ANTHROPIC_API_KEY=not_needed
        echo OUTPUT_DIR=./notes
        echo WHISPER_MODEL=small
        echo AUTH_METHOD=playwright
        echo BROWSER=chrome
    )> .env
)

echo --------------------------------------------
echo A browser window will open in a moment.
echo   1. Log into Canvas in that window.
echo   2. Come back here and press Enter.
echo --------------------------------------------
echo.
echo Starting...
echo.

%PYEXE% main.py --auth playwright

echo.
echo ============================================
echo  All done. Your files are in the 'notes' folder.
echo ============================================
pause
