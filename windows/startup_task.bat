@echo off
cd /d "%~dp0"
echo.
echo ============================================
echo    Athan System - Auto-Start Setup
echo ============================================
echo.

REM Check if running as administrator
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: This script must be run as Administrator
    echo Right-click and select "Run as administrator"
    pause
    exit /b 1
)

REM Get current directory
set CURRENT_DIR=%~dp0

echo Creating startup task for Athan System...
echo.

REM Create a batch file that will run the app
echo @echo off > "%CURRENT_DIR%start_athan.bat"
echo cd /d "%CURRENT_DIR%" >> "%CURRENT_DIR%start_athan.bat"
echo call venv\Scripts\activate.bat >> "%CURRENT_DIR%start_athan.bat"
echo python athan_controller.py >> "%CURRENT_DIR%start_athan.bat"

REM Create Windows Task Scheduler entry
schtasks /create /tn "AthanSystem" /tr "\"%CURRENT_DIR%start_athan.bat\"" /sc onstart /ru SYSTEM /f

if %errorlevel% neq 0 (
    echo ERROR: Failed to create startup task
    pause
    exit /b 1
)

echo.
echo Task created successfully!
echo.

REM Start the app now
echo Starting Athan System...
start /min cmd /c "\"%CURRENT_DIR%start_athan.bat\""

echo.
echo ============================================
echo    Auto-Start Setup Complete!
echo ============================================
echo.
echo The Athan System will now start automatically when Windows boots
echo.
echo Management commands:
echo - Remove auto-start:  schtasks /delete /tn "AthanSystem" /f
echo - Check status:       schtasks /query /tn "AthanSystem"
echo - Manual start:       start.bat
echo.
echo Web interface: http://localhost:8080
echo.
pause