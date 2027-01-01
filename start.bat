@echo off
title EchoChat

rem Go to the folder this file is in
cd /d "%~dp0"

echo Starting EchoChat. Keep this window open while you use it.
echo.

rem Keep checking until the backend answers, then open the page
start "" /min cmd /c "curl -s -o nul --retry 30 --retry-delay 1 --retry-connrefused http://127.0.0.1:8000 && start http://127.0.0.1:8000"

rem Start the backend
".venv\Scripts\python.exe" -m uvicorn main:app --reload

rem If the backend stops, keep the window open so you can read why
pause
