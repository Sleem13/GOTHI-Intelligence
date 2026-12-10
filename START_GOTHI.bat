@echo off
setlocal
REM GOTHI Intelligence - Double-Click Windows Launcher
REM Launches scripts\start_local.ps1 from this repository root without modifying Git state.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start_local.ps1" %*
set EXIT_CODE=%ERRORLEVEL%
if not "%EXIT_CODE%"=="0" (
    echo.
    echo GOTHI Intelligence launcher exited with code %EXIT_CODE%.
    pause
)
exit /b %EXIT_CODE%
