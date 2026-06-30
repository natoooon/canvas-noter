@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
title Canvas Noter - Website

echo ============================================
echo        CANVAS NOTER - WEBSITE
echo ============================================
echo.

rem Pick a working Python. The 'py' launcher avoids the broken Microsoft
rem Store stub that breaks plain 'python' on many Windows machines.
where py >nul 2>&1
if %errorlevel%==0 ( set "PYEXE=py" ) else ( set "PYEXE=python" )

rem Self-healing: make sure every required package is installed for THIS python.
%PYEXE% -c "import importlib.util as u,sys; m=['flask','playwright','faster_whisper','yt_dlp','fitz','markdownify','rich','click','requests','bs4','dotenv','browser_cookie3']; sys.exit(0 if all(u.find_spec(x) for x in m) else 1)" 2>nul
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

rem Shut down any leftover Noter from a previous run (frees the port)
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":5000 " ^| findstr "LISTENING"') do taskkill /F /PID %%a >nul 2>&1

echo Opening the website in your browser...
echo.
echo KEEP THIS BLACK WINDOW OPEN while you use the website.
echo When you're finished, close this window to shut the website down.
echo.

%PYEXE% web_app.py

pause
