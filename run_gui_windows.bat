@echo off
setlocal
cd /d "%~dp0"
where pythonw >nul 2>nul
if errorlevel 1 (
    echo Python was not found. Install Python 3.9 or newer and enable it in PATH.
    echo Then double-click this file again.
    pause
    exit /b 1
)
start "Unity Project Doctor" pythonw -m unity_project_doctor.gui
endlocal
