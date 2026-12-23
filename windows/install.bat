@echo off
cd /d "%~dp0"
echo.
echo ============================================
echo    Athan System - Windows Installation
echo ============================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.8 or newer from https://python.org
    echo Make sure to check "Add Python to PATH" during installation
    pause
    exit /b 1
)

echo Found Python installation
python --version

REM Create virtual environment
echo.
echo Creating virtual environment...
python -m venv venv
if %errorlevel% neq 0 (
    echo ERROR: Failed to create virtual environment
    pause
    exit /b 1
)

REM Activate virtual environment and install dependencies
echo.
echo Installing dependencies...
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt

if %errorlevel% neq 0 (
    echo ERROR: Failed to install dependencies
    echo Make sure you have internet connection
    pause
    exit /b 1
)

REM Create necessary directories
echo.
echo Creating directories...
if not exist "static\audio" mkdir static\audio
if not exist "logs" mkdir logs

echo.
echo ============================================
echo    Installation Complete!
echo ============================================
echo.
echo To start the Athan System:
echo 1. Double-click 'start.bat'
echo 2. Or run: python athan_controller.py
echo.
echo Web interface will be available at:
echo http://localhost:8080
echo.
echo Make sure your Google Home/Chromecast is on the same network!
echo.
pause