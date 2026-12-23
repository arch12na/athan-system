@echo off
title Athan System
echo.
echo ============================================
echo    Starting Athan System
echo ============================================
echo.

REM Check if virtual environment exists
if not exist "venv\Scripts\activate.bat" (
    echo ERROR: Virtual environment not found
    echo Please run install.bat first
    pause
    exit /b 1
)

REM Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate.bat

REM Check if Python dependencies are installed
python -c "import flask, pychromecast, pytz, apscheduler, yt_dlp" >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Dependencies not installed
    echo Please run install.bat first
    pause
    exit /b 1
)

REM Get local IP address
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4 Address"') do (
    set LOCAL_IP=%%a
    goto :found_ip
)
:found_ip
set LOCAL_IP=%LOCAL_IP: =%

echo.
echo Ready to start!
echo.
echo Web Interface: http://%LOCAL_IP%:8080
echo Local Access:  http://localhost:8080
echo.
echo Press Ctrl+C to stop the server
echo.

REM Start the application
python athan_controller.py

pause