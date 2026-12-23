@echo off
echo.
echo ============================================
echo    Creating Desktop Shortcuts
echo ============================================
echo.

set CURRENT_DIR=%~dp0
set DESKTOP_DIR=%USERPROFILE%\Desktop

echo Creating shortcuts on desktop...

REM Create shortcut for starting Athan System
powershell -Command "$WshShell = New-Object -comObject WScript.Shell; $Shortcut = $WshShell.CreateShortcut('%DESKTOP_DIR%\Athan System.lnk'); $Shortcut.TargetPath = '%CURRENT_DIR%start.bat'; $Shortcut.WorkingDirectory = '%CURRENT_DIR%'; $Shortcut.IconLocation = '%CURRENT_DIR%static\athansystem.png'; $Shortcut.Description = 'Start Athan System'; $Shortcut.Save()"

REM Create shortcut for web interface
powershell -Command "$WshShell = New-Object -comObject WScript.Shell; $Shortcut = $WshShell.CreateShortcut('%DESKTOP_DIR%\Athan System Web.lnk'); $Shortcut.TargetPath = 'http://localhost:8080'; $Shortcut.IconLocation = '%CURRENT_DIR%static\athansystem.png'; $Shortcut.Description = 'Open Athan System Web Interface'; $Shortcut.Save()"

echo.
echo ✅ Desktop shortcuts created:
echo    - "Athan System" - Start the application
echo    - "Athan System Web" - Open web interface
echo.
echo You can also pin these shortcuts to your taskbar or Start menu.
echo.
pause