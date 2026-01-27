@echo off
echo ========================================
echo  LeetCode Tracker Backend
echo ========================================
echo.

REM Check if .env exists
if not exist .env (
    echo ERROR: .env file not found!
    echo.
    echo Please create a .env file with your API keys.
    echo You can copy .env.example and fill in your values:
    echo   copy .env.example .env
    echo.
    pause
    exit /b 1
)

REM Check if virtual environment exists
if not exist venv (
    echo Creating virtual environment...
    python -m venv venv
    echo.
)

REM Activate virtual environment
call venv\Scripts\activate.bat

REM Check if requirements are installed
pip show flask >nul 2>&1
if errorlevel 1 (
    echo Installing dependencies...
    pip install -r requirements.txt
    echo.
)

REM Start the Flask server
echo Starting Flask server on http://localhost:5000
echo Press Ctrl+C to stop
echo.
python app.py
