@echo off
setlocal
cd /d "%~dp0"

echo Starting Model Platform MVP...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1"

if errorlevel 1 (
  echo.
  echo Startup failed. Check the error above.
  pause
  exit /b 1
)

echo.
echo Open http://127.0.0.1:5173/ in your browser.
pause
