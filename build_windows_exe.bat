@echo off
setlocal
cd /d "%~dp0"
echo Installing PyInstaller (one-time setup)...
python -m pip install --upgrade pyinstaller
if errorlevel 1 goto :error
python -m PyInstaller --noconfirm --clean --onefile --windowed --name UnityProjectDoctor launch_gui.py
if errorlevel 1 goto :error
echo.
echo Build complete: dist\UnityProjectDoctor.exe
echo Test the executable on Windows before sharing it.
pause
exit /b 0
:error
echo.
echo Build failed. Check the error above.
pause
exit /b 1
