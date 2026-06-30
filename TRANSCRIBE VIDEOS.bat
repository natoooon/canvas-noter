@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
title Transcribe Videos

echo ============================================
echo        VIDEO TRANSCRIBER
echo ============================================
echo.
echo This turns lecture videos into text transcripts.
echo.
echo HOW TO USE:
echo   1. Download a lecture with your Canvas Assistant extension
echo   2. Put the video file into the "VIDEOS TO TRANSCRIBE" folder
echo      (it's in this same folder)
echo   3. Leave this running - it transcribes every video it finds
echo.

where py >nul 2>&1
if %errorlevel%==0 ( set "PYEXE=py" ) else ( set "PYEXE=python" )

%PYEXE% -c "import importlib.util as u,sys; m=['faster_whisper','rich','dotenv']; sys.exit(0 if all(u.find_spec(x) for x in m) else 1)" 2>nul
if not %errorlevel%==0 (
    echo First-time setup - installing required components. Please wait...
    echo.
    %PYEXE% -m pip install -r requirements.txt
    echo.
)

echo Starting...
echo.

%PYEXE% transcribe_videos.py

echo.
echo ============================================
echo  Done. Transcripts are saved next to each video.
echo ============================================
pause
