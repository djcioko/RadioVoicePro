@echo off
title RadioVoicePro
cd /d "%~dp0"
echo Starting RadioVoicePro...
python main.py
if errorlevel 1 (
    echo.
    echo If Python is not found, try: py main.py
    pause
)
