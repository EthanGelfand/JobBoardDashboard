@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    call setup.bat
    if errorlevel 1 exit /b 1
)

echo Starting Job Board. Your browser will open shortly.
echo To stop the server, close this window.
".venv\Scripts\python.exe" server.py
pause