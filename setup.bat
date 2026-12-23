@echo off
setlocal
cd /d "%~dp0"
echo Job Board setup
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo Python was not found.
    echo Install Python 3.12 or newer from https://www.python.org/downloads/
    echo During install, check "Add python.exe to PATH", then run setup again.
    pause
    exit /b 1
)

python -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)"
if errorlevel 1 (
    echo Python 3.12 or newer is required.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating environment...
    python -m venv .venv
    if errorlevel 1 (
        echo Could not create the environment.
        pause
        exit /b 1
    )
)

echo Installing packages...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo Package installation failed. Check the messages above.
    pause
    exit /b 1
)

echo.
echo Setup complete. Double-click start_job_board.bat to run the job board.
pause